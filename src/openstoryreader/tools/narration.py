"""Generate, review and publish narration cues for an imported book."""
import argparse
import asyncio
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import wave

import pymupdf as fitz

from ..book_packages import BOOK_ID, file_hash, read_package
from .ctc_align import _intro_text, align_with_ctc, ctc_available
from .narration_text import transcript, words
from .segment_align import align_segments
from .anchor_align import align_anchored, clean_page_text, clean_sentences, secondary_model
from ..reading_pages import page_halves, render_book_page, _render_lock
from ..vocabulary import scenes
from .import_book import probe_audio


def write_json(path, data):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                     delete=False) as file:
        temp = Path(file.name)
        json.dump(data, file, ensure_ascii=False, indent=2)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def tessdata():
    paths = [Path.home()/'.openstoryreader/tessdata']
    if os.getenv('TESSDATA_PREFIX'):
        paths.insert(0, Path(os.environ['TESSDATA_PREFIX']))
    paths.extend(Path(p) for p in ('/usr/share/tesseract-ocr/5/tessdata',
                                   '/usr/share/tessdata', '/opt/homebrew/share/tessdata',
                                   '/usr/local/share/tessdata'))
    return next((p for p in paths if (p/'eng.traineddata').is_file()), None)


async def extract_text(book, ocr='auto'):
    engine = None
    data = tessdata()
    if ocr == 'auto':
        ocr = 'windows' if sys.platform == 'win32' else 'tesseract'
        if ocr == 'windows':
            try:
                from winrt.windows.globalization import Language
                from winrt.windows.media.ocr import OcrEngine
                engine = OcrEngine.try_create_from_language(Language('en-US'))
            except (ImportError, OSError, RuntimeError):
                pass
            if engine is None:
                ocr = 'tesseract'
    result = []
    with fitz.open(book['folder'] / book['pdf']) as pdf:
        for route, _ in book['readingPages']:
            _, number, *part = route.split('/')
            n = int(number)
            page = pdf[n - 1]
            clip = page_halves(page.rect, book, n)[int(part[0])] if part else page.rect
            text = page.get_text(clip=clip, sort=True).strip()
            source = 'pdf'
            if not words(text) and ocr == 'tesseract':
                if not data:
                    raise ValueError('请安装 Tesseract 英文数据 eng.traineddata，或选择 Windows OCR。')
                pix = page.get_pixmap(clip=clip, dpi=180)
                with fitz.open('pdf', pix.pdfocr_tobytes(language='eng', tessdata=str(data))) as recognized:
                    text = recognized[0].get_text(sort=True).strip()
                source = 'ocr-tesseract'
            elif not words(text):
                from winrt.windows.globalization import Language
                from winrt.windows.graphics.imaging import BitmapDecoder
                from winrt.windows.media.ocr import OcrEngine
                from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

                if engine is None:
                    engine = OcrEngine.try_create_from_language(Language('en-US'))
                    if engine is None:
                        raise ValueError('Windows English OCR language is unavailable')
                stream = InMemoryRandomAccessStream()
                writer = DataWriter(stream.get_output_stream_at(0))
                try:
                    writer.write_bytes(page.get_pixmap(clip=clip, dpi=180).tobytes('png'))
                    await writer.store_async()
                    decoder = await BitmapDecoder.create_async(stream)
                    text = (await engine.recognize_async(await decoder.get_software_bitmap_async())).text
                finally:
                    writer.close()
                    stream.close()
                source = 'ocr-windows'
            result.append((route, text, source))
    return result


def generate(book, audio, model, progress=lambda message: None, ocr='auto', device='cpu'):
    if book['language'].split('-')[0].lower() != 'en':
        raise ValueError('目前仅支持英文朗读。')
    use_ctc = ctc_available()
    if not use_ctc and not model.is_file():
        raise ValueError('未找到模型。请先下载高精度强制对齐模型或 Whisper GGML 模型。')
    progress('提取单页文字，扫描页使用英文 OCR')
    with _render_lock:
        texts = asyncio.run(extract_text(book, ocr))
    cleaned = []
    ctc_inputs = []
    pre_story = []
    pending = []
    for route, text, source in texts:
        has_story = False
        sentences = []
        if words(text):
            _, number, *part = route.split('/')
            scene_data = scenes(render_book_page(
                book, book['folder'] / book['pdf'], int(number), *(int(p) for p in part), lookup='scene'))
            sentences = clean_sentences([s['text'] for s in scene_data.get('sentences', [])],
                                        book.get('title', ''), book.get('level', ''))
            title_c = ''.join(words(book.get('title', '')))
            if sentences and not any(item[3] for item in ctc_inputs) and title_c and \
                    all(''.join(words(s)) == title_c for s in sentences):
                sentences = []
        if sentences:
            text = ' '.join(sentences)
            has_story = True
        elif words(text):
            stripped = clean_page_text(text, book.get('title', ''), book.get('level', ''))
            if not any(item[3] for item in ctc_inputs):
                pre_story.append(text)
            if len(words(stripped)) >= 2:
                pending.append((len(ctc_inputs), stripped))
        cleaned.append((route, text, source))
        ctc_inputs.append((route, text, source, has_story))
    # Pages without clean sentences (credits, glossaries, OCR scans) count as story only when they sit between
    # story pages, or - for books with no clean sentences at all - when they contain real sentences.
    story_at = [i for i, item in enumerate(ctc_inputs) if item[3]]
    for index, stripped in pending:
        interior = story_at and story_at[0] < index < story_at[-1]
        scanned = not story_at and re.search(r'[.!?]', stripped)
        if interior or scanned:
            route, _, source, _ = ctc_inputs[index]
            ctc_inputs[index] = (route, stripped, source, True)
            cleaned[index] = (route, stripped, source)
    hints = {}
    ctc_rows = None
    if use_ctc and model.is_file():
        try:
            intro = _intro_text(book, pre_story)
            rows = align_anchored(ctc_inputs, audio, model, device, transcribe, progress, intro=intro,
                                  second_model=secondary_model(model))
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
            rows = None
        if rows is not None and any(r['candidateSeconds'] is not None for r in rows):
            return rows
    if use_ctc:
        progress('高精度强制对齐各页文本与音频 · CTC')
        try:
            ctc_rows = align_with_ctc(book, ctc_inputs, audio)
        except Exception:
            ctc_rows = None
        if ctc_rows:
            hints = {r['route']: r['candidateSeconds'] for r in ctc_rows if r['candidateSeconds'] is not None}
    if model.is_file():
        progress('按停顿切分朗读并逐段识别 · 匹配各页')
        rows = align_segments(ctc_inputs, audio, model, device, transcribe, hints, progress)
        if rows is not None:
            return rows
    if ctc_rows is not None:
        return ctc_rows
    if not model.is_file():
        raise ValueError('该绘本篇幅较长，请先下载 Whisper GGML 模型以完成对齐。')
    progress('正在本机转写朗读音频')
    spoken, times, starts, backend = transcribe(audio, model, device)
    progress('匹配各页开头与录音停顿 · ' + backend)
    return align(cleaned, spoken, times, starts)


def whisper_cli(home=None):
    base = Path(home) if home is not None else Path.home() / '.openstoryreader'
    exe = 'whisper-cli.exe' if sys.platform == 'win32' else 'whisper-cli'
    local = base / 'bin' / exe
    if local.is_file() and not local.is_symlink():
        return local
    found = shutil.which('whisper-cli')
    return Path(found) if found else None


def _ffmpeg_has_whisper():
    try:
        res = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, timeout=8)
        return not res.returncode and bool(re.search(rb'\bwhisper\s+A->A', getattr(res, 'stdout', b'') or b''))
    except (OSError, subprocess.SubprocessError):
        return False


def _transcribe_cli(cli, audio, model, device):
    gpu = device == 'gpu'
    with tempfile.TemporaryDirectory() as work:
        cmd = [str(cli), '-m', str(model.resolve()), '-l', 'en', '-osrt', '-of', 'audio', '-f', str(audio.resolve())]
        if not gpu:
            cmd.append('-ng')
        run = subprocess.run(cmd, cwd=work, capture_output=True)
        srt = Path(work) / 'audio.srt'
        if run.returncode or not srt.exists():
            raise ValueError('whisper-cli 转写失败，请检查模型格式和音频。')
        spoken, times = transcript(srt)
    starts = []
    if shutil.which('ffmpeg'):
        try:
            probe = subprocess.run([
                'ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-loglevel', 'info',
                '-protocol_whitelist', 'file', '-f', 'wav' if audio.suffix.lower() == '.wav' else 'mp3',
                '-i', str(audio.resolve()),
                '-af', 'silencedetect=n=-42dB:d=0.32', '-f', 'null', '-',
            ], capture_output=True, timeout=60)
            starts = [float(t) for t in re.findall(rb'silence_end: ([0-9.]+)', probe.stderr or b'')]
        except (OSError, subprocess.SubprocessError):
            pass
    if not spoken:
        raise ValueError('未识别到英文朗读。')
    return spoken, times, starts, 'GPU (whisper-cli)' if gpu else 'CPU (whisper-cli)'


_PYWHISPER_LOCK = threading.Lock()
_PYWHISPER_MODELS = {}


def _read_wav_mono_16k(path):
    import numpy as np
    with wave.open(str(path), 'rb') as wf:
        if wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == 16000:
            return np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2').astype(np.float32) / 32768.0
    return None


def _transcribe_pywhispercpp(audio, model, device):
    from pywhispercpp.model import Model
    from .ctc_align import _decode_audio_and_starts

    key = str(Path(model).resolve())
    with _PYWHISPER_LOCK:
        engine = _PYWHISPER_MODELS.get(key)
        if engine is None:
            engine = Model(key, print_realtime=False, print_progress=False, redirect_whispercpp_logs_to=None)
            _PYWHISPER_MODELS[key] = engine
    pcm = _read_wav_mono_16k(audio) if audio.suffix.lower() == '.wav' else None
    starts = []
    if pcm is None:
        pcm, starts = _decode_audio_and_starts(audio)
    with _PYWHISPER_LOCK:
        segs = engine.transcribe(pcm, language='en')
    spoken, times = [], []
    for seg in segs:
        tokens = words(seg.text)
        if not tokens:
            continue
        t0, t1 = max(0.0, seg.t0 / 100.0), max(seg.t0 / 100.0, seg.t1 / 100.0)
        for k, token in enumerate(tokens):
            spoken.append(token)
            times.append(t0 + (t1 - t0) * k / len(tokens))
    if not spoken:
        raise ValueError('未识别到英文朗读。')
    return spoken, times, starts, 'CPU (pywhispercpp)'


def transcribe(audio, model, device):
    cli = whisper_cli()
    if cli and not _ffmpeg_has_whisper():
        return _transcribe_cli(cli, audio, model, device)
    if not _ffmpeg_has_whisper() and importlib.util.find_spec('pywhispercpp') is not None:
        return _transcribe_pywhispercpp(audio, model, device)
    gpu = device == 'gpu'
    fmt = 'wav' if audio.suffix.lower() == '.wav' else 'mp3'
    with tempfile.TemporaryDirectory() as work:
        shutil.copyfile(model, Path(work) / 'whisper.bin')
        run = subprocess.run([
            'ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-loglevel', 'debug' if gpu else 'info', '-protocol_whitelist', 'file', '-f', fmt, '-i', str(audio.resolve()),
            '-af', f'silencedetect=n=-42dB:d=0.32,whisper=model=whisper.bin:language=en:queue=60:use_gpu={str(gpu).lower()}:destination=audio.srt:format=srt',
            '-f', 'null', '-',
        ], cwd=work, capture_output=True)
        if run.returncode or not (Path(work) / 'audio.srt').exists():
            raise ValueError('转写失败，请检查 FFmpeg 的 whisper 滤镜、模型格式及音频。')
        backend = 'CPU'
        if gpu:
            match = re.search(rb'whisper_backend_init_gpu: using (\S+) backend', run.stderr)
            if not match or match[1].lower().startswith(b'cpu'):
                raise ValueError('未能确认 GPU 后端，请切换 CPU 或更换支持 GPU 的 FFmpeg。')
            backend = match[1].decode(errors='replace')
        spoken, times = transcript(Path(work) / 'audio.srt')
        starts = [float(t) for t in re.findall(rb'silence_end: ([0-9.]+)', run.stderr)]
    if not spoken:
        raise ValueError('未识别到英文朗读。')
    return spoken, times, starts, backend


def align(texts, spoken, times, starts):
    matched = []
    cursor = 0
    for page_index, (route, text, source) in enumerate(texts):
        opening = words(text)[:12]
        size = len(opening)
        hits = []
        if size >= 2:
            for i in range(cursor, len(spoken) - size + 1):
                errors = sum(a != b for a, b in zip(opening, spoken[i:i+size]))
                if errors <= size // 6:
                    hits.append((errors, i))
        # A unique following opener bounds ambiguous repeats on this page.
        if len(hits) > 1 and page_index + 1 < len(texts):
            following = words(texts[page_index + 1][1])[:12]
            if len(following) >= 2 and following != opening:
                anchors = [i for i in range(cursor, len(spoken)-len(following)+1)
                           if spoken[i:i+len(following)] == following]
                if len(anchors) == 1:
                    hits = [(errors, i) for errors, i in hits if i+size <= anchors[0]]
        hits.sort()
        index = None
        if hits and (len(hits) == 1 or hits[0][0] < hits[1][0]):
            index = hits[0][1]
            cursor = index + size
        matched.append((route, source, opening, size, index))

    # Detect contiguous matched runs whose linear Whisper timestamps drifted across multiple silence bursts.
    burst_map = {}
    if starts:
        run = []
        for pos, item in enumerate(matched):
            if item[4] is not None:
                run.append((pos, item[4]))
            if (item[4] is None or pos == len(matched) - 1) and len(run) >= 2:
                low = times[run[0][1]] - 0.5
                high = times[run[-1][1]] + 3.5
                # Bound upper end by the next matched item if any
                for nxt_pos in range(run[-1][0] + 1, len(matched)):
                    if matched[nxt_pos][4] is not None:
                        high = min(high, times[matched[nxt_pos][4]] - 0.2)
                        break
                seg_starts = [round(t, 3) for t in starts if low <= t <= high]
                if len(seg_starts) == len(run) and any(abs(times[idx] - s) > 0.55 for (_, idx), s in zip(run, seg_starts)):
                    for (r_pos, _), s in zip(run, seg_starts):
                        burst_map[r_pos] = s
                run = []
            elif item[4] is None:
                run = []

    result = []
    previous = -1
    for pos, (route, source, opening, size, index) in enumerate(matched):
        candidate = None
        if index is not None:
            if pos in burst_map and burst_map[pos] > previous:
                candidate = previous = burst_map[pos]
            else:
                time = times[index]
                onset = min(starts, key=lambda t: abs(time-t), default=time)
                if abs(time-onset) <= .55 and onset > previous:
                    time = onset
                if round(time, 3) > previous:
                    candidate = previous = round(time, 3)
        result.append(dict(route=route, textSource=source, opening=' '.join(opening),
                           candidateSeconds=candidate,
                           transcriptContext=' '.join(spoken[max(0, index - 6):index + size + 6])
                           if index is not None else '',
                           status='pending', seconds=None))
    return result


def checked_cues(rows, audio):
    if any(r['status'] not in {'confirmed', 'unread', 'unresolved'} for r in rows):
        raise ValueError('还有页面待复核，请逐页确认、标记未朗读或存疑。')
    cues = {r['route']: r['seconds'] for r in rows if r['status'] == 'confirmed'}
    duration = probe_audio(audio)
    times = list(cues.values())
    if (not times or any(type(t) not in (float, int) or not math.isfinite(t) or not 0 <= t < duration
                         for t in times) or times != sorted(set(times))):
        raise ValueError('至少确认一页，时间须严格递增且在录音时长内。')
    return cues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('book_id')
    parser.add_argument('action', choices=('generate', 'review', 'publish'))
    parser.add_argument('--model', type=Path, default=Path(tempfile.gettempdir()) / 'openstoryreader-whisper.bin')
    args = parser.parse_args()
    if not re.fullmatch(BOOK_ID, args.book_id):
        parser.error('Expected an imported book ID such as STORY-0001')
    shelf = (args.root / 'books').resolve()
    folder = (shelf / args.book_id).resolve()
    if folder.parent != shelf:
        parser.error('Book folder must be inside books/')
    report = args.root / 'reports' / f'{args.book_id}-narration.json'
    try:
        book = read_package(folder)
        if book['id'] != args.book_id or not book['audio']:
            raise ValueError('Expected an imported book with narration.mp3')
        audio = folder / book['audio']
        hashes = dict(pdfSha256=file_hash(folder / book['pdf']), audioSha256=file_hash(audio))
        if args.action == 'generate':
            if report.exists():
                raise ValueError(f'Review report already exists: {report}')
            rows = generate(book, audio, args.model)
            if hashes != dict(pdfSha256=file_hash(folder / book['pdf']), audioSha256=file_hash(audio)):
                raise ValueError('Media changed during generation')
            report.parent.mkdir(parents=True, exist_ok=True)
            write_json(report, dict(bookId=book['id'], **hashes, pages=rows))
            print(f"{sum(r['candidateSeconds'] is not None for r in rows)}/{len(rows)} candidates | {report}")
            return
        data = json.loads(report.read_text(encoding='utf-8-sig'))
        if data['bookId'] != book['id'] or any(data[k] != v for k, v in hashes.items()):
            raise ValueError('Review report does not match this book and narration')
        rows = data['pages']
        if [r['route'] for r in rows] != [r for r, _ in book['readingPages']]:
            raise ValueError('Review routes must match reading order')
        if args.action == 'review':
            for row in rows:
                print(row['route'], row['status'], row['candidateSeconds'], row.get('opening', ''))
            print(report)
            return
        cues = checked_cues(rows, audio)
        if hashes != dict(pdfSha256=file_hash(folder / book['pdf']), audioSha256=file_hash(audio)):
            raise ValueError('Media changed during review')
        ends = {r['route']: r['endSeconds'] for r in rows
                if r.get('endSeconds') and r['status'] == 'confirmed' and r['seconds'] == r.get('candidateSeconds')
                and r['endSeconds'] > r['seconds']}
        payload = dict(**hashes, cues=cues)
        if ends:
            payload['ends'] = ends
        if any('verified' in r for r in rows):
            payload['verified'] = [r['route'] for r in rows
                                   if r['status'] == 'confirmed'
                                   and (r.get('verified') or r['seconds'] != r.get('candidateSeconds'))]
        write_json(folder / 'page-cues.json', payload)
        print(f'Published {len(cues)} cues | {folder / "page-cues.json"}')
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()

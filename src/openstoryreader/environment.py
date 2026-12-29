"""Local processing preferences. Only server-discovered models can be selected."""
import asyncio
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import pymupdf as fitz
import psutil

from .model_download import download
from .reading_pages import _render_lock
from .tools.ctc_align import ctc_available, ctc_model_ready, ctc_pkg_available
from .tools.narration import extract_text, transcribe, write_json, tessdata, whisper_cli
from .voice import KOKORO_VOICES, kokoro_available, kokoro_installed_pkg, kokoro_model_ready

HOME = Path.home() / '.openstoryreader'


def output(*cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=8)
        if not result.returncode:
            return result.stdout.decode(errors='replace').strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ''


def models(server):
    candidates = {'default': HOME / 'whisper.bin'}
    candidates.update({p.name: p for p in sorted((HOME/'models').glob('*.bin')) if not p.is_symlink()})
    if server.override:
        candidates['cli'] = server.override
    result = {}
    for key, path in candidates.items():
        try:
            with path.open('rb') as stream:
                if stream.read(4) == b'lmgg':
                    result[key] = path
        except OSError:
            continue
    return result


def initialize(server):
    server.preferences = server.config.with_name('processing.json')
    server.override = None
    try:
        data = json.loads(server.preferences.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    server.ocr = data.get('ocr') if data.get('ocr') in ('windows','tesseract') else 'auto'
    server.device = 'gpu' if data.get('device') == 'gpu' else 'cpu'
    server.model = models(server).get(str(data.get('model')), HOME/'whisper.bin')
    tts_voice = data.get('ttsVoice', 'af_heart')
    server.tts_voice = tts_voice if tts_voice in KOKORO_VOICES else 'af_heart'


def detect():
    cpu = platform.processor() or platform.machine()
    if sys.platform == 'win32':
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
            cpu = winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()
    gpu = output('nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader')
    if not gpu and sys.platform == 'win32':
        gpu = output('powershell.exe','-NoProfile','-Command','(Get-CimInstance Win32_VideoController).Name')
    elif not gpu and sys.platform == 'darwin':
        gpu = ' / '.join(re.findall(r'Chipset Model: (.+)', output('system_profiler','SPDisplaysDataType')))
    elif not gpu:
        gpu = ' / '.join(line for line in output('lspci').splitlines() if re.search('VGA|3D controller', line))
    filters = output('ffmpeg','-hide_banner','-filters')
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine
        windows = OcrEngine.try_create_from_language(Language('en-US')) is not None
    except (ImportError, OSError, RuntimeError):
        windows = False
    return dict(system=platform.system()+' '+platform.release()+' · '+platform.machine(),
                cpu=cpu+' · '+str(psutil.cpu_count())+' 线程',
                memory=round(psutil.virtual_memory().total/2**30,1),
                gpu=gpu or '未检测到，仍可实测后端', pdf=fitz.VersionBind,
                windows=windows, tesseract=bool(tessdata()),
                ffmpeg=bool(filters), whisper=bool(re.search(r'\bwhisper\s+A->A', filters)) or importlib.util.find_spec('pywhispercpp') is not None,
                whisperCli=bool(whisper_cli(HOME)),
                canDownloadWhisperCli=sys.platform == 'win32' and platform.machine().lower() in ('amd64', 'x86_64'),
                ffprobe=bool(output('ffprobe','-version')),
                kokoroPkg=kokoro_installed_pkg(),
                kokoroModel=kokoro_model_ready(),
                kokoroReady=kokoro_available(),
                ctcPkg=ctc_pkg_available(),
                ctcModel=ctc_model_ready(HOME),
                ctcReady=ctc_available(HOME),
                ttsVoices={k: label for k, (_, label) in KOKORO_VOICES.items()})


def benchmark(server, model, ocr, device):
    sample = server.demo / 'books/DEMO-0002'
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        with _render_lock, fitz.open(sample/'book.pdf') as pdf, fitz.open() as scan:
            for sheet in pdf:
                rect = sheet.rect
                scan.new_page(width=rect.width, height=rect.height).insert_image(
                    rect, stream=sheet.get_pixmap().tobytes())
            scan.save(folder/'book.pdf')
            book = dict(folder=folder, pdf='book.pdf', layout='horizontal',
                        readingPages=[(f'page/{n}/{p}', None) for n in (1,2) for p in (0,1)])
            start = perf_counter()
            texts = asyncio.run(extract_text(book, ocr))
            ocr_time = perf_counter()-start
    start = perf_counter()
    spoken, _, _, backend = transcribe(sample/'narration.mp3', model, device)
    return dict(ocrSeconds=round(ocr_time,3), audioSeconds=round(perf_counter()-start,3),
                backend=backend, text=[t for _,t,_ in texts], speech=' '.join(spoken))


def model_label(path):
    name = path.name
    if name == 'whisper.bin' and path.stat().st_size == 147964211:
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha1').hexdigest() == '137c40403d78fd54d454da0f9bd998f78703390c':
                name = 'Base.en · ' + name
    return f'{name} · {path.stat().st_size/2**20:.1f} MiB'


def environment(server, action, form):
    if action in ('model-install','model-status'):
        return download(server, HOME, action, form)
    available = models(server)
    if action == 'environment':
        return dict(info=detect(), ocr=server.ocr, device=server.device,
                    ttsVoice=getattr(server, 'tts_voice', 'af_heart'),
                    selected=next((k for k,v in available.items() if v==server.model), ''),
                    models={k:model_label(p) for k,p in available.items()})
    key = form.get('model','')
    device = form.get('device')
    ocr = form.get('ocr')
    if ((available or key) and key not in available) or device not in ('cpu','gpu') or ocr not in ('auto','windows','tesseract'):
        raise ValueError('无效设置，请刷新模型列表。')
    model = available.get(key, HOME/'whisper.bin')
    if action == 'benchmark' or device == 'gpu':
        if not key:
            raise ValueError('请先配置本地 GGML 模型。')
        if server.job.get('running'):
            raise ValueError('正在处理绘本，请稍后再测试。')
        if action == 'benchmark':
            return benchmark(server, model, ocr, device)
        transcribe(server.demo/'books/DEMO-0002/narration.mp3', model, device)
    server.preferences.parent.mkdir(parents=True, exist_ok=True)
    saved_key = key
    if key == 'cli':
        saved_key = next((k for k,v in available.items() if k!='cli' and v==model), 'default')
    tts_voice = form.get('ttsVoice') or getattr(server, 'tts_voice', 'af_heart')
    if tts_voice not in KOKORO_VOICES:
        tts_voice = 'af_heart'
    write_json(server.preferences, dict(model=saved_key, device=device, ocr=ocr, ttsVoice=tts_voice))
    server.model, server.device, server.ocr, server.tts_voice = model, device, ocr, tts_voice
    return dict(saved=True)

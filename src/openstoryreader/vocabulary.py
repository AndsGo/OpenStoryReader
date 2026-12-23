"""Offline glosses and word boxes in the coordinate system of the displayed sheet."""
import asyncio
from contextlib import closing
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading

import pymupdf as fitz


_DICT_LOCK = threading.Lock()
_DICT_READY_DIGEST = None


def _tsv_path():
    return Path(__file__).with_name('english.tsv')


def _db_path():
    root = os.getenv('OSR_DICT_CACHE')
    folder = Path(root) if root else Path.home() / '.openstoryreader'
    return folder / 'dict.sqlite3'


def _tsv_digest(path):
    hasher = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def _build_sqlite(tsv_path, db_path, digest):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_name(f'{db_path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    rows = []
    with tsv_path.open(encoding='utf-8') as stream:
        for line in stream:
            line = line.rstrip('\r\n')
            if not line or '\t' not in line:
                continue
            parts = line.split('\t')
            if len(parts) >= 4:
                rows.append((parts[0], parts[1], parts[2].replace('\\n', '\n'), parts[3].replace('\\n', '\n')))
            elif len(parts) == 2:
                rows.append((parts[0], '', '', parts[1].replace('\\n', '\n')))
    try:
        conn = sqlite3.connect(tmp_path)
        try:
            with conn:
                conn.execute('PRAGMA journal_mode=OFF')
                conn.execute('PRAGMA synchronous=OFF')
                conn.execute('CREATE TABLE entries (word TEXT PRIMARY KEY, ipa TEXT NOT NULL, en TEXT NOT NULL, zh TEXT NOT NULL) WITHOUT ROWID')
                conn.execute('CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID')
                conn.executemany('INSERT OR REPLACE INTO entries VALUES (?,?,?,?)', rows)
                conn.execute("INSERT INTO meta VALUES ('tsv_sha256', ?)", (digest,))
        finally:
            conn.close()
        os.replace(tmp_path, db_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _ensure_db():
    global _DICT_READY_DIGEST
    tsv_path = _tsv_path()
    db_path = _db_path()
    digest = _tsv_digest(tsv_path)
    if _DICT_READY_DIGEST != digest or not db_path.exists():
        with _DICT_LOCK:
            if _DICT_READY_DIGEST != digest or not db_path.exists():
                rebuild = True
                if db_path.exists():
                    try:
                        with closing(sqlite3.connect(f'{db_path.as_uri()}?mode=ro', uri=True)) as check:
                            row = check.execute("SELECT value FROM meta WHERE key='tsv_sha256'").fetchone()
                            rebuild = not row or row[0] != digest
                    except sqlite3.Error:
                        rebuild = True
                if rebuild:
                    _build_sqlite(tsv_path, db_path, digest)
                _DICT_READY_DIGEST = digest
    return db_path


def _query_entry(conn, word):
    return conn.execute('SELECT word, ipa, en, zh FROM entries WHERE word=?', (word,)).fetchone()


def lookup(word):
    term = (word or '').strip().lower()
    if not term:
        return None
    db_path = _ensure_db()
    with closing(sqlite3.connect(f'{db_path.as_uri()}?mode=ro', uri=True)) as conn:
        row = _query_entry(conn, term)
        if not row and term.endswith("'s"):
            row = _query_entry(conn, term[:-2])
        if not row:
            return None
        matched, ipa, en, zh = row
        if zh and zh.isascii() and not en:
            target = _query_entry(conn, zh)
            if target:
                matched, t_ipa, en, zh = target
                ipa = ipa or t_ipa
    return dict(word=matched, ipa=ipa, en=en, zh=zh)


def meaning(word):
    entry = lookup(word)
    if not entry:
        return ''
    return entry['zh'] or entry['en']


def dictation_words(boxes):
    # Use only recognized dictionary words, dropping publishing credits and stray OCR fragments.
    excluded = {'copyright', 'illustrated', 'illustrator', 'written', 'published', 'publisher',
                'photographs', 'photography', 'reserved', 'isbn', 'www', 'level', 'author'}
    tokens = [box[0].lower() for box in boxes]
    text = ' '.join(tokens)
    if any(marker in text for marker in ('photo credits', 'all rights reserved', 'word count',
                                         'this book belongs to', 'creative commons', 'translated by',
                                         'this story originates', 'illustration credits')):
        return []
    for marker in ('written by', 'illustrated by', 'adapted by', 'retold by'):
        text = text.partition(marker)[0]
    text = re.sub(r'\bleveled book [a-z]{1,2}\b|\benglish level\b', '', text)
    return [word for word in dict.fromkeys(text.split())
            if word not in excluded and 2 <= len(word) <= 20 and meaning(word)]


async def windows_boxes(pix):
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = OcrEngine.try_create_from_language(Language('en-US'))
    if not engine:
        return []
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream.get_output_stream_at(0))
    try:
        writer.write_bytes(pix.tobytes('png'))
        await writer.store_async()
        decoder = await BitmapDecoder.create_async(stream)
        result = await engine.recognize_async(await decoder.get_software_bitmap_async())
        boxes = []
        for line in result.lines:
            for word in line.words:
                r = word.bounding_rect
                boxes.append((word.text, fitz.Rect(r.x, r.y, r.x+r.width, r.y+r.height)))
        return boxes
    finally:
        writer.close()
        stream.close()


def normalize(items, clip, scene=False):
    boxes = []
    for raw, rect in items:
        raw = raw.replace("’", "'").replace("“", '"').replace("”", '"')
        word = raw.strip(".,!?;:()[]{}\"'“”‘…—-")
        if len(word) > 48 or not re.fullmatch("[a-zA-Z]+(?:'[a-zA-Z]+)?", word):
            if not scene or not re.search(r'\w', raw):
                continue
        if not clip.contains((rect.tl + rect.br) / 2):
            continue
        if scene and raw.isdigit() and (rect.y0-clip.y0)/clip.height > .9:
            continue
        rect &= clip
        if not rect.is_empty:
            boxes.append([raw if scene else word, (rect.x0-clip.x0)/clip.width, (rect.y0-clip.y0)/clip.height,
                          rect.width/clip.width, rect.height/clip.height])
    return boxes


def page_words(sheet, clip, scan, scene=False):
    def text_boxes(page, area):
        return normalize(((w[4], fitz.Rect(w[:4]) * page.rotation_matrix)
                          for w in page.get_text('words', sort=True)), area, scene)

    boxes = text_boxes(sheet, clip)
    if boxes or not scan:
        return boxes
    from .tools.narration import tessdata
    scale = min(3, 1500 / max(clip.width, clip.height))
    pix = sheet.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip)
    if sys.platform == 'win32':
        try:
            boxes = normalize(asyncio.run(windows_boxes(pix)), fitz.Rect(0, 0, pix.width, pix.height), scene)
        except (ImportError, OSError, RuntimeError):
            pass
    if not boxes and (data := tessdata()):
        try:
            with fitz.open('pdf', pix.pdfocr_tobytes(language='eng', tessdata=str(data))) as doc:
                boxes = text_boxes(doc[0], doc[0].rect)
        except RuntimeError:
            pass
    return boxes


def scenes(boxes):
    """Keep punctuation and original coordinates. Reject credits and incomplete fragments."""
    tokens = [b[0].strip(".,!?;:()[]{}\"'“”‘…—-").lower() for b in boxes]
    candidates = set(dictation_words([[w] for w in tokens]))
    sentences = []
    start = 0
    for end, box in enumerate(boxes, 1):
        if not re.search(r'[.!?]["\x27)]*$', box[0]):
            continue
        words = tokens[start:end]
        text = ' '.join(b[0] for b in boxes[start:end])
        offset, start = start, end
        if not (2 <= len(words) <= 28 and len(text) <= 200 and
                re.fullmatch(r"""[A-Za-z ,.!?;:'"()-]+""", text) and
                all(re.fullmatch("[a-z]+(?:'[a-z]+)?", w) for w in words) and
                candidates.intersection(words)):
            continue
        content = [w for w in dict.fromkeys(words) if w in candidates and w not in
                   'the is are was were and for with without that this they not you have would can we it to of in on at he she his her my'.split()]
        if not content:
            content = [w for w in words if w in candidates]
        sentences.append(dict(text=text, start=offset, end=end, targets=content,
                              key=hashlib.sha256(text.encode()).hexdigest()[:16],
                              whole=offset == 0 and (end == len(boxes) or
                                    ('level' in tokens[end:] and all(b[2] > .88 for b in boxes[end:])))))
    return dict(boxes=boxes, tokens=tokens, sentences=sentences)

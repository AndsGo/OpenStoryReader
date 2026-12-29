"""Read and validate manifest-based book packages."""
from contextlib import closing
import hashlib
import json
import math
import re
import sqlite3
from functools import lru_cache
from threading import Lock

import pymupdf as fitz

BOOK_ID = r'[A-Z][A-Z0-9]{1,23}-[0-9]{4,}'
PACKAGE_ID = rf'(?:{BOOK_ID}|[A-Z]{{1,2}}-(?:extra-)?[0-9]{{2,3}})'
LAYOUTS = {'single', 'vertical', 'horizontal'}

_cache_lock = Lock()
_cache_path = None
_cache_db = None
_cache_schema = """
CREATE TABLE IF NOT EXISTS files(
 path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime INTEGER NOT NULL,
 sha256 TEXT, pages INTEGER);
"""


def set_cache(path):
    """Enable persistent (path, size, mtime_ns) -> (sha256, pages) cache."""
    global _cache_path
    with _cache_lock:
        if _cache_path != path:
            _cache_path = path
            _package_hash.cache_clear()


def _cache_get(path, size, mtime):
    with _cache_lock:
        target = _cache_path
        if not target:
            return None
        try:
            if _cache_db is not None:
                row = _cache_db.execute(
                    'SELECT size, mtime, sha256, pages FROM files WHERE path=?', (str(path),)
                ).fetchone()
            else:
                with closing(sqlite3.connect(target, timeout=5)) as db:
                    row = db.execute(
                        'SELECT size, mtime, sha256, pages FROM files WHERE path=?', (str(path),)
                    ).fetchone()
            if row and row[0] == size and row[1] == mtime:
                return row[2], row[3]
        except sqlite3.Error:
            pass
    return None


def _cache_put(path, size, mtime, sha256=None, pages=None):
    sql = '''INSERT INTO files(path, size, mtime, sha256, pages) VALUES (?,?,?,?,?)
             ON CONFLICT(path) DO UPDATE SET
               size=excluded.size,
               mtime=excluded.mtime,
               sha256=CASE WHEN files.size=excluded.size AND files.mtime=excluded.mtime
                           THEN COALESCE(excluded.sha256, files.sha256)
                           ELSE excluded.sha256 END,
               pages=CASE WHEN files.size=excluded.size AND files.mtime=excluded.mtime
                          THEN COALESCE(excluded.pages, files.pages)
                          ELSE excluded.pages END'''
    params = (str(path), size, mtime, sha256, pages)
    with _cache_lock:
        target = _cache_path
        if not target:
            return
        try:
            if _cache_db is not None:
                _cache_db.execute(sql, params)
                return
            target.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(target, timeout=5)) as db, db:
                db.execute(_cache_schema)
                db.execute(sql, params)
        except (OSError, sqlite3.Error):
            pass


def file_hash(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


@lru_cache(maxsize=8192)
def _package_hash(path, size, modified, changed):
    cached = _cache_get(path, size, modified)
    if cached and cached[0]:
        return cached[0]
    digest = file_hash(path)
    _cache_put(path, size, modified, sha256=digest)
    return digest


def _media_hash(path):
    stat = path.stat()
    return _package_hash(path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def _pdf_page_count(pdf):
    stat = pdf.stat()
    cached = _cache_get(pdf, stat.st_size, stat.st_mtime_ns)
    if cached and cached[1] is not None and cached[1] > 0:
        return cached[1]
    with fitz.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):
            raise ValueError('Expected a readable, unencrypted PDF')
        page_count = len(doc)
    _cache_put(pdf, stat.st_size, stat.st_mtime_ns, pages=page_count)
    return page_count

def read_package(folder):
    def read_json(name):
        path = folder / name
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError(f'{name} points outside the package')
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict):
            raise ValueError(f'{name} must contain a JSON object')
        return data

    book = read_json('book.json')
    for key in ('id', 'title', 'series', 'language', 'edition', 'source'):
        if not isinstance(book.get(key), str) or not book[key].strip():
            raise ValueError(f'Missing or invalid {key}')
    if not re.fullmatch(PACKAGE_ID, book['id']):
        raise ValueError('Expected a book ID such as STORY-0001')
    if not isinstance(book.get('layout'), str) or book['layout'] not in LAYOUTS or book.get('pdf') != 'book.pdf':
        raise ValueError('Expected book.pdf and layout single, vertical or horizontal')
    if 'level' in book and (not isinstance(book['level'], str) or not book['level'].strip()):
        raise ValueError('Invalid level')
    pdf = folder / 'book.pdf'
    audio = folder / 'narration.mp3'
    for path in (pdf, audio):
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError(f'{path.name} points outside the package')
    if audio.exists() and (not audio.is_file() or not audio.stat().st_size):
        raise ValueError('Invalid narration.mp3')
    if audio.is_file() and book.get('audioSource') not in {'original', 'video', 'synthetic'}:
        raise ValueError('Set audioSource to original, video or synthetic')
    page_count = _pdf_page_count(pdf)
    layouts = book.get('pageLayouts', {})
    if not isinstance(layouts, dict) or any(
        not k.isascii() or not k.isdecimal() or not 1 <= int(k) <= page_count
        or k != str(int(k)) or not isinstance(v, str) or v not in LAYOUTS
        for k, v in layouts.items()
    ):
        raise ValueError('Invalid pageLayouts override')
    routes = [
        f'page/{i}{part}'
        for i in range(1, page_count + 1)
        for part in (('',) if layouts.get(str(i), book['layout']) == 'single' else ('/0', '/1'))
    ]
    if 'readingOrder' in book:
        order = book['readingOrder']
        if not isinstance(order, list) or len(order) != len(routes) or set(order) != set(routes):
            raise ValueError('readingOrder must list each reading page exactly once')
        routes = order
    cues = {}
    ends = {}
    verified = None
    if (folder / 'page-cues.json').exists():
        timing = read_json('page-cues.json')
        if (not audio.is_file() or timing.get('pdfSha256') != _media_hash(pdf)
                or timing.get('audioSha256') != _media_hash(audio)):
            raise ValueError('Page cues do not match the PDF and narration hashes')
        cues = timing['cues']
        if not isinstance(cues, dict) or not cues.keys() <= set(routes):
            raise ValueError('Unknown reading-page route in cues')
        times = [cues[r] for r in routes if cues.get(r) is not None]
        if any(type(t) not in (int, float) or not math.isfinite(t) or t < 0 for t in times):
            raise ValueError('Invalid cue time')
        if times != sorted(set(times)):
            raise ValueError('Cue times must increase in reading order')
        raw_ends = timing.get('ends')
        if isinstance(raw_ends, dict):
            for route, end in raw_ends.items():
                start = cues.get(route)
                if (route in routes and start is not None and type(end) in (int, float)
                        and math.isfinite(end) and end > start):
                    ends[route] = end
        raw_verified = timing.get('verified')
        if isinstance(raw_verified, list):
            verified = [r for r in routes if r in raw_verified and cues.get(r) is not None]
    return book | dict(folder=folder, _manifest=book, revision=file_hash(folder / "book.json"), pdfPages=page_count, audio=audio.name if audio.is_file() else None,
                       audioDurationSeconds=book.get('audioDurationSeconds'), level=book.get('level', book['series']),
                       readingPages=[[r, cues.get(r)] for r in routes], pageEnds=ends, pageVerified=verified)


def discover_packages(root):
    global _cache_db
    opened = None
    with _cache_lock:
        if _cache_path and _cache_db is None:
            try:
                _cache_path.parent.mkdir(parents=True, exist_ok=True)
                opened = sqlite3.connect(_cache_path, timeout=5, check_same_thread=False)
                opened.execute('PRAGMA synchronous=NORMAL')
                opened.execute(_cache_schema)
                opened.commit()
                _cache_db = opened
            except (OSError, sqlite3.Error):
                if opened:
                    opened.close()
                opened = None
    try:
        for manifest in sorted((root / 'books').glob('*/book.json')):
            if manifest.parent.name.startswith('.'):
                continue
            try:
                if not manifest.resolve().is_relative_to((root / 'books').resolve()):
                    raise ValueError('Package points outside books/')
                book = read_package(manifest.parent)
                if book['id'] != manifest.parent.name:
                    raise ValueError('Folder name must match book ID')
                yield book
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
                print(f'Skipped {manifest}: {error}', flush=True)
    finally:
        if opened is not None:
            with _cache_lock:
                _cache_db = None
            try:
                opened.commit()
            except sqlite3.Error:
                pass
            opened.close()

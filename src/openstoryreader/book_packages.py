"""Read and validate manifest-based book packages."""
import hashlib
import json
import math
import re
from functools import lru_cache

import pymupdf as fitz

BOOK_ID = r'[A-Z][A-Z0-9]{1,23}-[0-9]{4,}'
PACKAGE_ID = rf'(?:{BOOK_ID}|[A-Z]{{1,2}}-(?:extra-)?[0-9]{{2,3}})'
LAYOUTS = {'single', 'vertical', 'horizontal'}


def file_hash(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


@lru_cache(maxsize=8192)
def _package_hash(path, size, modified, changed):
    return file_hash(path)


def _media_hash(path):
    stat = path.stat()
    return _package_hash(path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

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
    with fitz.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):
            raise ValueError('Expected a readable, unencrypted PDF')
        page_count = len(doc)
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
    return book | dict(folder=folder, _manifest=book, revision=file_hash(folder / "book.json"), pdfPages=page_count, audio=audio.name if audio.is_file() else None,
                       audioDurationSeconds=book.get('audioDurationSeconds'), level=book.get('level', book['series']),
                       readingPages=[[r, cues.get(r)] for r in routes])


def discover_packages(root):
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

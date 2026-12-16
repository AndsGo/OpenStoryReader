"""Import staged books, generate page-audio review reports and publish approved cues."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys

from ..book_packages import BOOK_ID, file_hash, read_package
import re


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


@contextmanager
def batch_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    lock = root / '.batch-import.lock'
    with lock.open('x'):
        pass
    try:
        yield
    finally:
        lock.unlink()


def run_tool(name, root, *args):
    subprocess.run([sys.executable, '-m', 'openstoryreader.tools.' + name,
                    '--root', str(root), *args], check=True)


def process(root, staged, key, publish):
    target = root / 'books' / key
    report = root / 'reports' / f'{key}-narration.json'
    timing = target / 'page-cues.json'
    if target.exists():
        book = read_package(target)
        if book['id'] != key:
            raise ValueError(f'{key}: published manifest ID does not match')
        if staged:
            for name in ('book.pdf', 'narration.mp3'):
                source, published = staged / name, target / name
                if source.exists() != published.exists() or (
                    source.exists() and file_hash(source) != file_hash(published)
                ):
                    raise ValueError(f'{key}: staged {name} differs from the shelf')
    if timing.exists():
        return 'published; preserved'
    if not target.exists():
        run_tool('import_book', root, staged.name, '--check')
        run_tool('import_book', root, staged.name)
    if publish:
        if not report.is_file():
            return 'no review report'
        run_tool('narration', root, key, 'publish')
        return 'published'
    if report.exists():
        return 'review report preserved'
    if not staged or not (staged / 'page-audio.json').is_file():
        return 'on shelf; use narration.py generate for a whole-track transcript'

    from .page_audio import candidates

    book = read_package(target)
    audio = target / 'narration.mp3'
    pdf = target / 'book.pdf'
    hashes = dict(pdfSha256=file_hash(pdf), audioSha256=file_hash(audio))
    rows = candidates(book, staged)
    if hashes != dict(pdfSha256=file_hash(pdf), audioSha256=file_hash(audio)):
        raise ValueError(f'{key}: media changed during alignment')
    report.parent.mkdir(exist_ok=True)
    # Exclusive create also protects a report prepared by the single-book tool.
    with report.open('x', encoding='utf-8') as file:
        json.dump(dict(bookId=key, **hashes, pages=rows), file, indent=2)
    return f'{sum(row["candidateSeconds"] is not None for row in rows)}/{len(rows)} candidates; review pending'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--series', required=True)
    parser.add_argument('--level')
    parser.add_argument('--publish', action='store_true', help='Publish existing reviewed reports')
    args = parser.parse_args()
    root = args.root.resolve()
    failures = 0
    with batch_lock(root):
        books = {}
        staging = {}
        for folder in ('books', 'inbox'):
            for file in sorted((root / folder).glob('*/book.json')):
                if file.parent.name.startswith('.'):
                    continue
                book = read(file)
                if book['series'] != args.series or (args.level and book.get('level') != args.level):
                    continue
                key = book['id']
                if not re.fullmatch(BOOK_ID, key) or (folder == 'books' and file.parent.name != key):
                    raise ValueError(f'Invalid book ID or folder: {file}')
                books[key] = None
                if folder == 'inbox':
                    if key in staging:
                        raise ValueError(f'Multiple staged folders for {key}')
                    staging[key] = file.parent
        if not books:
            parser.error('No books match the selected series and level')
        for key in books:
            try:
                print(f'{key}: {process(root, staging.get(key), key, args.publish)}', flush=True)
            except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.CalledProcessError) as error:
                failures += 1
                print(f'{key}: {error}', file=sys.stderr)
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())

"""Validate and publish one staged book."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from ..book_packages import BOOK_ID, file_hash, read_package


def probe_audio(path):
    try:
        probe = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration,format_name',
             '-of', 'json', '-protocol_whitelist', 'file', str(path)], capture_output=True, check=True, timeout=30)
    except FileNotFoundError:
        raise ValueError('导入 MP3 需要安装 FFmpeg 并将 ffprobe 加入 PATH。')
    except subprocess.SubprocessError:
        raise ValueError('无法读取 MP3。')
    info = json.loads(probe.stdout)['format']
    duration = float(info.get('duration', 0))
    if info['format_name'] != 'mp3' or duration <= 0:
        raise ValueError('Expected a playable MP3')
    return duration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('staged', help='Folder name inside inbox/')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    inbox = (args.root / 'inbox').resolve()
    staged = (inbox / args.staged).resolve()
    if staged.parent != inbox:
        parser.error('Select one folder inside inbox/')
    try:
        book = read_package(staged)
        if not re.fullmatch(BOOK_ID, book['id']):
            raise ValueError('Use a new-series ID such as STORY-0001 for inbox imports')
        names = ['book.json', 'book.pdf']
        if book['audio']:
            names.append(book['audio'])
            duration = probe_audio(staged / book['audio'])
            if any(t is not None and t >= duration for _, t in book['readingPages']):
                raise ValueError('Cue lies outside the narration')
        if (staged / 'page-cues.json').exists():
            names.append('page-cues.json')
        shelf = args.root / 'books'
        target = shelf / book['id']
        if target.exists():
            existing = {n for n in names + ['narration.mp3', 'page-cues.json'] if (target / n).is_file()}
            if existing == set(names) and all(file_hash(staged / n) == file_hash(target / n) for n in names):
                print(f"Already on shelf: {book['id']}")
                return
            raise ValueError(f"Book ID already exists: {book['id']}")
        print(f"{book['id']} | {book['pdfPages']} PDF pages | {len(book['readingPages'])} reading pages")
        if args.check:
            return
        shelf.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.import-', dir=shelf) as temp:
            package = Path(temp) / book['id']
            package.mkdir()
            for name in names:
                shutil.copy2(staged / name, package / name)
            read_package(package)
            package.rename(target)
        print(f"Published: {target}")
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()

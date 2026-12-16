"""Build or verify the offline dependency source companion without running downloads."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'packaging/upstream.json'
ARCHIVE = ROOT / 'dist/upstream-source.zip'


def inventory():
    rows = json.loads(LOCK.read_bytes())
    versions = {name.lower(): version for name, version, *_ in rows}
    for file in ('windows.txt', 'runtime.txt'):
        for line in (LOCK.parent / file).read_text().splitlines():
            name, version = line.split('==')
            if versions.get(name.lower()) != version:
                raise ValueError(f'Unmatched dependency {line}')
    if versions['mupdf'] != versions['pymupdf']:
        raise ValueError('Review native MuPDF version')
    return rows


def verify():
    with ZipFile(ARCHIVE) as bundle:
        if bundle.read(LOCK.name) != LOCK.read_bytes():
            raise ValueError('Outdated source manifest')
        if sorted(bundle.namelist()) != sorted([LOCK.name] + [row[2] for row in inventory()]):
            raise ValueError('Unexpected source files')
        for _, _, name, _, digest in inventory():
            with bundle.open(name) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    raise ValueError(f'Bad source hash for {name}')


def build(download):
    cache = ARCHIVE.parent / 'upstream'
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ARCHIVE.parent) as tmp:
        result = Path(tmp) / ARCHIVE.name
        with ZipFile(result, 'w') as bundle:
            bundle.write(LOCK, LOCK.name)
            for _, _, name, url, digest in inventory():
                path = cache / name
                if not path.exists() and download:
                    import shutil
                    with urlopen(url, timeout=180) as response, (Path(tmp)/name).open('wb') as output:
                        shutil.copyfileobj(response, output)
                    path = Path(tmp)/name
                with path.open('rb') as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                        raise ValueError(f'Bad source hash for {name}')
                if path.parent != cache:
                    path = path.replace(cache/name)
                bundle.write(path, name)
        result.replace(ARCHIVE)
    verify()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true', help='Fetch missing files from pinned upstream URLs')
    build(parser.parse_args().download)
    print('Verified upstream source archives:', len(inventory()))

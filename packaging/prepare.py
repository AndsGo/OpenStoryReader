"""Prepare only reviewed project files. Never archive the working directory."""
import argparse
import hashlib
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'src/openstoryreader'


def prepare():
    names = (ROOT / 'packaging/source.txt').read_text().splitlines()
    assets = {}
    for line in (ROOT / 'packaging/assets.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        assets[name] = digest
    # PyInstaller copies this directory recursively, including ignored files.
    static = PACKAGE / 'static'
    listed = {n for n in names if n.startswith('src/openstoryreader/static/')}
    if {p.relative_to(ROOT).as_posix() for p in static.rglob('*') if p.is_file()} != listed:
        raise SystemExit('Unreviewed or missing web files')
    examples = PACKAGE / 'examples'
    if {p.relative_to(ROOT).as_posix() for p in examples.rglob('*') if p.is_file()} != assets.keys():
        raise SystemExit('Unreviewed or missing sample files')
    if not assets.keys() <= set(names):
        raise SystemExit('Sample missing from source inventory')
    for line in (ROOT / 'packaging/media.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        if name not in names:
            raise SystemExit(f'Missing presentation asset {name}')
        assets[name] = digest
    release = PACKAGE / 'release'
    release.mkdir(exist_ok=True)
    with ZipFile(release / 'source.zip', 'w', ZIP_DEFLATED) as archive:
        for name in names:
            path = ROOT / name
            if path.resolve() != path or not path.is_file() or not path.is_relative_to(ROOT) or '..' in path.parts:
                raise SystemExit(f'Invalid release input {name}')
            data = path.read_bytes()
            if name in assets:
                if hashlib.sha256(data).hexdigest() != assets[name]:
                    raise SystemExit(f'Unreviewed asset change {name}')
            else:
                data.decode('utf-8')
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    for name in ('LICENSE', 'PRIVACY.md', 'SECURITY.md', 'NOTICE.md'):
        copyfile(ROOT / name, release / name)


def check_public_source():
    rights = (ROOT / 'docs/rights.md').read_text(encoding='utf-8')
    section = rights.partition('## 源码与 Docker 配方 / Source and recipes')[2].split('\n## ')[0]
    missing = []
    for item in ('样书授权 / Rights approval', '依赖清单 / Dependency inventory',
                 '渠道选择 / Reporting plan'):
        if not any(line.startswith('- [x] ' + item + ' —') for line in section.splitlines()):
            missing.append(item)
    manifests = (ROOT / 'packaging' / name for name in ('assets.sha256', 'media.sha256'))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in manifests)).hexdigest()
    if f'  Approved manifests SHA-256 = {digest}' not in section.splitlines():
        missing.append('Review changed sample or presentation manifests')
    if missing:
        raise SystemExit('Pending public source review: ' + ', '.join(missing))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--public-source', action='store_true', help='Require recorded source approvals')
    if parser.parse_args().public_source:
        check_public_source()
    prepare()

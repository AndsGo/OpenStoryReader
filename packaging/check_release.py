"""Check local release archives and write SHA-256 checksums."""
import hashlib
import json
from upstream import ARCHIVE, verify
from native import microsoft
from pathlib import Path
import tomllib
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
dist = root / 'dist'
version = tomllib.loads((root/'pyproject.toml').read_text())['project']['version']
source = dist/'source.zip'
windows = dist/f'OpenStoryReader-{version}-win-x64.zip'
wheel = dist/f'openstoryreader-{version}-py3-none-any.whl'
verify()
files = [source, windows, wheel, ARCHIVE, dist/'python-sbom.json']
expected = set((root/'packaging/source.txt').read_text().splitlines())
samples = {n.split('examples/',1)[1] for n in expected if '/examples/' in n}
assets = {name.split('examples/',1)[1]:digest for digest, name in (
    line.split('  ') for line in (root/'packaging/assets.sha256').read_text().splitlines())}
if set(assets) != samples:
    raise SystemExit('Missing asset digest')
sbom = json.loads((dist/'python-sbom.json').read_bytes())
locked = {line.lower() for line in (root/'packaging/windows.txt').read_text().splitlines()}
if {c['name'].lower()+'=='+c['version'] for c in sbom['components']} != locked:
    raise SystemExit('SBOM does not match Windows lock')
files.extend([dist/'docker-packages.tsv', dist/'docker-notices.zip', dist/'docker-image.txt'])
with ZipFile(dist/'docker-notices.zip') as notices:
    if notices.testzip() or notices.read('image.txt') != (dist/'docker-image.txt').read_bytes():
        raise SystemExit('Wrong Docker image identity or damaged notices')
    if notices.read('docker-packages.tsv') != (dist/'docker-packages.tsv').read_bytes():
        raise SystemExit('Stale Docker package list')
for path in (source, windows, wheel):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if archive.testzip() or len(names) != len(set(names)):
            raise SystemExit(f'Damaged or duplicate entries in {path.name}')
        if path == source:
            if set(names) != expected or any(archive.read(n) != (root/n).read_bytes() for n in names):
                raise SystemExit('Stale source bundle')
        else:
            embedded = [n for n in names if n.endswith('/release/source.zip')]
            if len(embedded) != 1 or archive.read(embedded[0]) != source.read_bytes():
                raise SystemExit('Missing or stale embedded source')
        if {n.split('examples/',1)[1] for n in names if '/examples/' in n and not n.endswith('/')} != samples:
            raise SystemExit('Unexpected sample inventory')
        for n in names:
            if '/examples/' in n and not n.endswith('/'):
                if hashlib.sha256(archive.read(n)).hexdigest() != assets[n.split('examples/',1)[1]]:
                    raise SystemExit(f'Unreviewed asset in {path.name}: {n}')
        if path != source:
            prefix = ('OpenStoryReader/_internal/' if path == windows else '') + 'openstoryreader/static/'
            web = {n.removeprefix('src/openstoryreader/static/') for n in expected
                   if n.startswith('src/openstoryreader/static/') and (path == windows or not n.endswith('.ico'))}
            if {n[len(prefix):] for n in names if n.startswith(prefix) and not n.endswith('/')} != web:
                raise SystemExit(f'Unexpected web files in {path.name}')
            for name in web:
                if archive.read(prefix + name) != (root/'src/openstoryreader/static'/name).read_bytes():
                    raise SystemExit(f'Stale web file in {path.name}: {name}')
        if path == windows:
            for doc in ('LICENSE', 'NOTICE.md', 'PRIVACY.md', 'SECURITY.md'):
                if archive.read('OpenStoryReader/' + doc) != (root/doc).read_bytes():
                    raise SystemExit(f'Wrong top-level Windows {doc}')
            if archive.read('OpenStoryReader/StartReader.cmd') != (root/'packaging/StartReader.cmd').read_bytes():
                raise SystemExit('Wrong startup helper')
            from offline import offline_html
            if archive.read('OpenStoryReader/ReadSamples.html') != offline_html():
                raise SystemExit('Unexpected offline examples')
            prefix = 'OpenStoryReader/_internal/'
            native = {n.removeprefix(prefix):hashlib.sha256(archive.read(n)).hexdigest()
                      for n in names if n.lower().endswith(('.dll','.pyd'))}
            listed = {file:sha for sha,file,_ in (line.split('  ') for line in
                      archive.read('OpenStoryReader/native.sha256').decode().splitlines())}
            if not listed or native != listed or any(microsoft(Path(n).name) for n in native):
                raise SystemExit('Unexpected Windows native component')
            for item in (root/'packaging/windows.txt').read_text().splitlines():
                package = item.split('==')[0].lower().replace('-', '_')
                if not any(n.startswith(f'OpenStoryReader/licenses/{package}/') for n in names):
                    raise SystemExit(f'Missing notice for {package}')
            for file in (root/'packaging/licenses').glob('*.txt'):
                if archive.read('OpenStoryReader/licenses/native/' + file.name) != file.read_bytes():
                    raise SystemExit('Wrong native notice')
        if path != source:
            for doc in ('SECURITY.md', 'NOTICE.md', 'LICENSE', 'PRIVACY.md'):
                if archive.read(embedded[0].removesuffix('source.zip') + doc) != (root/doc).read_bytes():
                    raise SystemExit(f'Wrong packaged {doc}')
        for n in names:
            if n.endswith(('.sqlite3','.db','.pem','.key','.env','family-password.txt')) or (
                    n.endswith(('.pdf','.mp3','.mp4')) and '/examples/' not in n):
                raise SystemExit(f'Private file in archive: {n}')
        print(path.name, len(names), 'entries checked')
(dist/'SHA256SUMS').write_text(''.join(
    f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in files), encoding='ascii')

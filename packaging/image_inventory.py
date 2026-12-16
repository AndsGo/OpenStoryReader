"""Extract notices and source coordinates from the actual local Linux image."""
from pathlib import Path
from io import BytesIO
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

image = sys.argv[1]
dist = Path(__file__).resolve().parents[1]/'dist'
dist.mkdir(exist_ok=True)
identity = subprocess.check_output(['docker','image','inspect',image,'--format','{{.Id}}']).decode().strip()


def run(*args):
    return subprocess.check_output(['docker','run','--rm','--network','none','--read-only',
                                    '--entrypoint',args[0],identity,*args[1:]])


packages = run('dpkg-query','-W','-f=' + r'${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n')
(dist/'docker-packages.tsv').write_bytes(packages)
rows = [line.split('\t') for line in packages.decode().splitlines()]
sources = sorted({(name,version) for _,_,name,version in rows})
index = ''.join(f'{n}\t{v}\thttps://snapshot.debian.org/package/{n}/{v.replace(":", "%3A")}/\n'
                for n,v in sources)
notices = run('python','-c',"""
import io, sys, zipfile
from pathlib import Path
buffer = io.BytesIO()
with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(Path('/usr/share/doc').glob('*/copyright')):
        z.writestr(p.parent.name+'/copyright',p.read_bytes())
    for p in sorted(Path('/usr/share/common-licenses').iterdir()):
        z.writestr('common-licenses/'+p.name,p.read_bytes())
    for p in Path('/usr/local/lib').rglob('*'):
        if p.is_file() and p.name.lower().startswith(('license','copying','notice')):
            z.writestr(str(p.relative_to('/usr/local')),p.read_bytes())
sys.stdout.buffer.write(buffer.getvalue())
""")
with ZipFile(BytesIO(notices)) as src, ZipFile(dist/'docker-notices.zip','w',ZIP_DEFLATED) as out:
    for name, *_ in rows:
        if not src.read(name.split(':')[0]+'/copyright').strip():
            raise ValueError(name)
    for name in src.namelist():
        out.writestr(name,src.read(name))
    out.writestr('docker-packages.tsv',packages)
    out.writestr('source-index.tsv',index)
    out.writestr('image.txt',identity+'\n')
    out.writestr('python.txt',run('python','-m','pip','list','--disable-pip-version-check','--no-cache-dir'))
(dist/'docker-image.txt').write_bytes((identity+'\n').encode('ascii'))
print(identity,len(rows),'packages,',len(sources),'source versions. Index only, not a source mirror.')

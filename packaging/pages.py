"""Build the public demo into an empty directory using only the three project books."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

from make_samples import BOOKS, synth
from openstoryreader.book_packages import read_package
from openstoryreader.reading_pages import render_book_page

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / 'src/openstoryreader'


def build(out):
    out.mkdir(parents=True, exist_ok=False)
    say = synth()
    stories = []
    for n, (title, _, lines) in enumerate(BOOKS, 1):
        folder = PACKAGE / 'examples/books' / f'DEMO-{n:04}'
        book = read_package(folder)
        pages = book['readingPages']
        pcm = bytearray()
        cues = []
        for i, ((route, _), line) in enumerate(zip(pages, lines, strict=True)):
            image = render_book_page(book, folder/'book.pdf',
                                     *map(int, route.split('/')[1:]))
            (out / f'{n}-{i}.jpg').write_bytes(image)
            cues.append(round(len(pcm) / 44100, 3))
            pcm.extend(say(line))
            pcm.extend(bytes(22050))
        subprocess.run(['ffmpeg','-v','error','-f','s16le','-ar','22050','-ac','1','-i','pipe:0',
                        '-map_metadata','-1','-c:a','libmp3lame','-b:a','64k','-bitexact',
                        str(out / f'{n}.mp3')], input=pcm, check=True)
        stories.append(dict(id=n, title=title, lines=lines, cues=cues))
    shutil.copyfile(PACKAGE/'static/icon.svg', out/'icon.svg')
    language = (PACKAGE/'static/language.js').read_text('utf8')
    template = (HERE/'pages.html').read_text(encoding='utf8')
    ver = tomllib.loads((HERE.parent / 'pyproject.toml').read_text('utf8'))['project']['version']
    (out/'index.html').write_text(
        template.replace('/*LANGUAGE*/', language)
        .replace('/*BOOKS*/', json.dumps(stories))
        .replace('__VERSION__', ver),
        encoding='utf8', newline=chr(10))
    (out/'.nojekyll').touch()


if __name__ == '__main__':
    build(Path(sys.argv[1]))

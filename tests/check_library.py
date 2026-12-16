"""Read-only HTTP regression for an external, fully narrated library."""
import argparse
import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

from openstoryreader.http import create_server, Reader


def check(root, expected):
    with create_server(root) as server:
        Reader.log_request = lambda *args: None
        Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}'

        def get(route, headers=None):
            with urlopen(Request(base + route, headers=headers or {}), timeout=30) as response:
                return response.read()

        items = json.loads(get('/catalog'))
        assert len(items) == expected, len(items)
        timed = 0
        sampled = set()
        for item in items:
            key = item['id']
            folder = root / 'books' / key
            route = f'/book/{key}/'
            pages = json.loads(get(route + 'reading-pages'))
            cues = json.loads((folder / 'page-cues.json').read_text('utf-8-sig'))['cues']
            assert pages == server.books[key]['readingPages'], key
            assert all(cues.get(r) == t for r, t in pages), key
            assert item['hasAudio'] and item['hasReadingCues'], key
            timed += sum(t is not None for _, t in pages)
            with (folder / 'narration.mp3').open('rb') as audio:
                assert get(route + 'audio', {'Range': 'bytes=0-511'}) == audio.read(512), key
            level = (item['series'], item['level'])
            if level not in sampled:
                for r, _ in (pages[0], pages[len(pages)//2], pages[-1]):
                    assert get(route + r).startswith(b'\xff\xd8'), key
                sampled.add(level)
        server.shutdown()
        print(len(items), 'books,', timed, 'cues,', len(sampled), 'shelves sampled')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('expected', type=int)
    args = parser.parse_args()
    check(args.root, args.expected)

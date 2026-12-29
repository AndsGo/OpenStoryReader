from access_helpers import wait_until
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from zipfile import ZipFile


from openstoryreader.book_packages import read_package
from openstoryreader.http import DEMO, create_server


class Books(unittest.TestCase):
    def test_order_and_cues(self):
        for i, layout, order, count in [
            (1, 'single', ['1', '2', '3'], 3),
            (2, 'horizontal', ['1/0', '1/1', '2/0', '2/1'], 3),
            (3, 'vertical', ['1/0', '1/1', '2/0', '2/1'], 0),
        ]:
            book = read_package(DEMO / 'books' / f'DEMO-{i:04}')
            self.assertEqual(book['layout'], layout)
            self.assertEqual([r for r, _ in book['readingPages']], ['page/' + r for r in order])
            self.assertEqual(sum(t is not None for _, t in book['readingPages']), count)

    def test_import_and_repeat(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for key in ('DEMO-0001', 'DEMO-0003'):
                folder = root / 'inbox' / key
                shutil.copytree(DEMO / 'books' / key, folder)
                cmd = [sys.executable, '-m', 'openstoryreader.tools.import_book', '--root', tmp, key]
                subprocess.run(cmd + ['--check'], check=True)
                self.assertFalse((root / 'books' / key).exists())
                subprocess.run(cmd, check=True)
                subprocess.run(cmd, check=True)
                self.assertEqual(read_package(root / 'books' / key)['id'], key)

    def test_invalid_package(self):
        from urllib.request import urlopen
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'books/DEMO-0001'
            shutil.copytree(DEMO / 'books/DEMO-0001', folder)
            timing = folder / 'page-cues.json'
            data = json.loads(timing.read_text())
            data['ends'] = {'page/1': 1.2, 'page/2': 0.1, 'page/99': 5.0}
            data['verified'] = ['page/1', 'page/3']
            timing.write_text(json.dumps(data))
            loaded = read_package(folder)
            self.assertEqual(loaded['pageEnds'], {'page/1': 1.2})
            self.assertEqual(loaded['pageVerified'], ['page/1', 'page/3'])
            with create_server(root, config=root / 'cfg.json') as server:
                Thread(target=server.serve_forever, daemon=True).start()
                with urlopen(f'http://127.0.0.1:{server.server_port}/book/DEMO-0001/reading-pages', timeout=5) as resp:
                    rows = json.loads(resp.read())
                self.assertEqual(rows[0][2:], [1.2, True])
                self.assertEqual(rows[1][2:], [None, False])
                self.assertEqual(rows[2][2:], [None, True])
                server.shutdown()
            data['cues']['page/2'] = 0
            timing.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'increase'):
                read_package(folder)
            (folder / 'narration.mp3').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'hashes'):
                read_package(folder)

    @unittest.skipUnless(os.getenv('GITHUB_ACTIONS') == 'true' and sys.platform == 'linux',
                         'Docker release check on GitHub Linux runners')
    def test_docker_dictation(self):
        subprocess.run(['docker','compose','config','--quiet'], check=True)
        subprocess.run(['docker','build','-t','osr:verify','.'], check=True, timeout=480)
        script = """
from openstoryreader.http import create_server, DEMO
from threading import Thread
from urllib.request import urlopen
from pathlib import Path
import hashlib, json
from io import BytesIO
from zipfile import ZipFile
with create_server(DEMO,config=Path('/tmp/library.json')) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    def get(route):
        with urlopen(f'http://127.0.0.1:{server.server_port}/'+route,timeout=10) as response:
            return response.read()
    assert b'bookDictation' in get('') and b'sceneOpen' not in get('')
    assert b'storyDictation' in get('scene.js')
    assert b'original(' in get('dictation.js')
    route = server.books['DEMO-0002']['readingPages'][0][0]
    assert len(json.loads(get('book/DEMO-0002/scene/'+route))['sentences']) == 2
    assert get('book/DEMO-0002/sentence/0/'+route).startswith(b'RIFF')
    with ZipFile(BytesIO(get('source.zip'))) as archive:
        print(hashlib.sha256(b''.join(archive.read(n) for n in archive.namelist())).hexdigest())
    server.shutdown()
"""
        digest = subprocess.check_output(['docker','run','--rm','--network','none',
                                          '--entrypoint','python','osr:verify','-c',script],
                                         text=True, timeout=45).strip()
        with ZipFile('src/openstoryreader/release/source.zip') as archive:
            expected = hashlib.sha256(b''.join(archive.read(n) for n in archive.namelist())).hexdigest()
        self.assertEqual(digest, expected)

    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        with TemporaryDirectory() as tmp, create_server(DEMO, config=Path(tmp)/'library.json') as server, sync_playwright() as pw, ExitStack() as cleanup:
            Thread(target=server.serve_forever, daemon=True).start()
            cleanup.callback(server.shutdown)
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            page = browser.new_page(locale='en-US')
            base = f'http://127.0.0.1:{server.server_port}'
            page.goto(base)
            icon = page.request.get(base + '/icon.svg')
            self.assertEqual(icon.headers['content-type'], 'image/svg+xml')
            self.assertIn(b'<svg', icon.body())
            expect(page.locator('link[rel=icon]')).to_have_attribute('href', '/icon.svg')
            expect(page.locator('#level option')).to_have_count(4)
            expect(page.locator('#levelChips button')).to_have_count(4)
            page.set_viewport_size({'width':1366,'height':768})
            expect(page.locator('.book')).to_have_count(3)
            page.locator('#levelChips button').nth(1).click()
            expect(page.locator('.book')).to_have_count(1)
            page.fill('#search', 'night')
            expect(page.locator('.book')).to_contain_text('Paper Harbour · 2')
            page.fill('#search', '')
            expect(page.locator('.book')).to_have_count(1)
            for i in range(3):
                page.select_option('#level', index=i+1)
                page.locator('.book').click()
                key = f'DEMO-{i+1:04}'
                book = server.books[key]
                pages = book['readingPages']
                def visible(n):
                    expect(page.locator('#counter')).to_have_text(f'{n} / {len(pages)}')
                    expect(page.locator('#page')).to_have_attribute('src', f'/book/{key}/{pages[n-1][0]}')
                    wait_until(page, '() => document.querySelector("#page").naturalWidth > 0')
                visible(1)
                if i < 2:
                    expect(page.locator('#status')).to_contain_text('synthetic')
                    for width, height in [(375,667),(844,390),(1280,720),(1366,768)]:
                        page.set_viewport_size(dict(width=width,height=height))
                        expect(page.locator('#listen')).to_be_in_viewport(ratio=1)
                    page.click('#listen')
                    visible(2)
                    visible(3)
                    if i == 1:
                        page.click('#next')
                        visible(4)
                        expect(page.locator('#auto')).not_to_be_checked()
                        page.check('#auto')
                        visible(3)
                else:
                    expect(page.locator('#listen')).to_be_disabled()
                    for n in (2, 3, 4):
                        page.click('#next')
                        visible(n)
                    page.click('#prev')
                    visible(3)
                page.click('#back')
            # Continuous group reading & practice handoff across all 3 sample books
            page.select_option('#level', '')
            expect(page.locator('#startGroup')).to_be_visible()
            page.click('#startGroup')
            expect(page.locator('#groupBar')).to_be_visible()
            expect(page.locator('#groupPos')).to_have_text('Book 1 / 3 in group')
            expect(page.locator('#prevBook')).to_be_disabled()
            page.click('#nextBook')
            expect(page.locator('#groupPos')).to_have_text('Book 2 / 3 in group')
            expect(page.locator('#title')).to_contain_text('The Night Train')
            page.click('#prevBook')
            expect(page.locator('#groupPos')).to_have_text('Book 1 / 3 in group')
            page.click('#back')
            page.click('#startGroupPractice')
            expect(page.locator('#practiceDialog')).to_be_visible()
            expect(page.locator('#practiceNextBook')).to_be_hidden()
            page.click('#practiceNext')
            page.click('#practiceNext')
            expect(page.locator('#practiceNextBook')).to_be_visible()
            page.click('#practiceNextBook')
            expect(page.locator('#practiceDialog')).to_be_visible()
            expect(page.locator('#title')).to_contain_text('The Night Train')
            expect(page.locator('#practiceTitle')).to_contain_text('1 / 4')
            page.click('#exitPractice')
            browser.close()


if __name__ == '__main__':
    unittest.main()

from access_helpers import setup_parent
from contextlib import closing, ExitStack
from io import BytesIO
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright

from openstoryreader.http import DEMO, create_server
from openstoryreader.learning import sync
from openstoryreader.parent import parent


class Parent(unittest.TestCase):
    def test_legacy_and_recovery(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'learning.sqlite3'
            load = dict(scope='demo', action='load')
            pid = sync(path, 'demo', load)['children'][0]['id']
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('DROP TABLE scenes')
                db.execute('DROP TABLE dictation')
                db.execute('DROP TABLE practice')
                db.execute('DROP TABLE vocabulary')
                db.execute('DROP TABLE goals')
                db.execute('DROP TABLE daily')
                db.execute("""UPDATE profiles SET listened=91, days='["Mon Dec 14 2026"]'""")
            legacy = path.read_bytes()
            child = sync(path, 'demo', load)['children'][0]
            self.assertEqual(child['daily'], {})
            self.assertEqual(child['listened'], 91)
            def read(seq, day):
                return sync(path, 'demo', dict(scope='demo', action='read', client='a'*32, seq=seq,
                    id=pid, book='DEMO-0001', entry=dict(route='page/1', seen=['page/1','page/2'],
                    page=1, total=2, last=1), days=[], elapsed=3, day=day))
            read(1, '2026-12-15')
            read(1, '2026-12-15')
            read(2, '2026-12-15')
            read(3, '2026-12-16')
            self.assertEqual(sync(path, 'demo', load)['children'][0]['daily'],
                             {'2026-12-15':dict(pages=1, seconds=6), '2026-12-16':dict(pages=1, seconds=3)})
            def upload(action, digest=''):
                return parent(path, 'demo', action, dict(digest=digest), dict(database=BytesIO(legacy)))
            with self.assertRaises(ValueError):
                upload('restore', 'wrong')
            result = upload('restore', upload('preview')['digest'])
            self.assertEqual(sync(path, 'demo', load)['children'][0], child)
            with self.assertRaises(ValueError):
                read(4, '2026-12-16')
            with closing(sqlite3.connect(result['saved'])) as db:
                self.assertEqual(db.execute('SELECT listened FROM profiles').fetchone()[0], 100)

    def test_dashboard(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            urls = []
            for password in (None, 'test-password-123456'):
                server = stack.enter_context(create_server(DEMO, config=Path(tmp)/'settings.json',
                                                           password=password, bind='127.0.0.1'))
                Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                urls.append(f'http://127.0.0.1:{server.server_port}')
            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            stack.callback(browser.close)
            page = browser.new_page(locale='en-US')
            page.set_default_timeout(6000)
            page.goto(urls[0])
            setup_parent(page)
            page.click('.book')
            page.click('#next')
            page.click('#back')
            expect(page.locator('#syncState')).to_have_text('Synced')
            page.click('#openPlan')
            expect(page.locator('#todayPlan')).to_contain_text('Reading streak · 1 day')
            def goal(pages):
                page.click('#goalSettings summary')
                page.fill('[name=pages]', str(pages))
                page.click('#goalForm button')
                expect(page.locator('#goalSettings form')).to_be_hidden()
            goal(2)
            expect(page.locator('#calendar .met')).to_have_count(1)
            expect(page.locator('#weekReport')).to_contain_text('Goals met 1 · 2 pages')
            page.click('#prevWeek')
            expect(page.locator('#weekReport')).to_contain_text('Days read 0')
            page.click('#nextWeek')
            page.click('#backupSettings summary')
            with page.expect_download() as download:
                page.click('#downloadDB')
            goal(9)
            page.set_input_files('#dbFile', dict(name='bad.db', mimeType='application/octet-stream', buffer=b'bad'))
            expect(page.locator('#dbPreview')).to_contain_text('unchanged')
            expect(page.locator('#restoreDB')).to_be_hidden()
            page.set_input_files('#dbFile', download.value.path())
            expect(page.locator('#dbPreview')).to_contain_text('1 progress record')
            page.on('dialog', lambda d:d.accept())
            with page.expect_navigation():
                page.click('#restoreDB')
            page.click('#openPlan')
            expect(page.locator('#todayPlan')).to_contain_text('2 / 2 pages')
            phone = browser.new_page(locale='en-US', viewport=dict(width=360,height=780),
                                     http_credentials=dict(username='family',password=password))
            phone.goto(urls[1])
            phone.click('#openPlan')
            expect(phone.locator('#goalSettings')).to_be_hidden()
            expect(phone.locator('#backupSettings')).to_be_hidden()
            expect(phone.locator('#todayPlan')).to_contain_text('2 / 2 pages')
            self.assertTrue(phone.eval_on_selector('#planDialog','el=>el.scrollWidth<=el.clientWidth'))
            for action in ['goal','backup','preview','restore']:
                self.assertEqual(phone.evaluate("a=>fetch('/'+a,{method:'POST'}).then(r=>r.status)",action),403)

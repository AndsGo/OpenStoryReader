from contextlib import closing, ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright, expect

from access_helpers import setup_parent, wait_until
from openstoryreader.access import access
from openstoryreader.http import DEMO, create_server
from openstoryreader.learning import sync
from openstoryreader.parent import parent


class Practice(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.home/'learning.sqlite3'

    def test_database(self):
        def load():
            return sync(self.path, 'demo', dict(scope='demo', action='load'))['children']
        pid = load()[0]['id']
        def change(seq, action, **fields):
            return sync(self.path, 'demo', dict(scope='demo', action=action, client='b'*32, seq=seq, **fields))
        change(1, 'word', id=pid, word='sail', status='known')
        change(2, 'add', id='a'*32, name='Max')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TABLE scenes')
            db.execute('DROP TABLE dictation')
            db.execute('DROP TABLE practice')
        old = self.path.read_bytes()
        self.assertEqual(load()[0]['practice'], [])
        self.assertEqual(load()[0]['vocabulary'], {'sail':1})
        for seq in (3, 3, 4):
            change(seq, 'practice', id=pid, day='2026-12-17', book='DEMO-0002', page=2)
        current = self.path.read_bytes()
        first, second = load()
        self.assertEqual(first['practice'], [('2026-12-17', 'DEMO-0002', 2, 2)])
        self.assertEqual(second['practice'], [])
        self.assertEqual(first['listened'], 0)
        with self.assertRaises(ValueError):
            change(5, 'practice', id=pid, day='2026-12-17', book='DEMO-0002', page=0)
        for raw, expected in [(old, []), (current, first['practice'])]:
            def upload(action, digest=''):
                return parent(self.path, 'demo', action, dict(digest=digest), dict(database=BytesIO(raw)))
            upload('restore', upload('preview')['digest'])
            self.assertEqual(load()[0]['practice'], expected)
        with self.assertRaises(PermissionError):
            access(self.path, 'demo', False, {}, dict(action='recording', enabled=True), portal=True)
        access(self.path, 'demo', False, {}, dict(action='setup', pin='123456'))
        with self.assertRaises(PermissionError):
            access(self.path, 'demo', False, {}, dict(action='recording', enabled=True))

    def reader(self):
        stack = self.enterContext(ExitStack())
        server = stack.enter_context(create_server(DEMO, config=self.home/'library.json'))
        Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'),
            args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        stack.callback(browser.close)
        page = browser.new_page(locale='en-US', viewport=dict(width=390, height=844), has_touch=True)
        page.set_default_timeout(8000)
        self.errors, self.posts = [], []
        page.on('pageerror', lambda error:self.errors.append(str(error)))
        page.on('request', lambda r:self.posts.append(r) if r.method=='POST' else None)
        page.add_init_script("""const Constructor=Audio;
            window.players=[];
            window.Audio=class extends Constructor { constructor(){super(); players.push(this); } };
            const capture=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
            window.tracks=[];
            navigator.mediaDevices.getUserMedia=async options=>{
              const stream=await capture(options);
              tracks.push(...stream.getTracks());
              return stream;
            };""")
        page.goto(f'http://127.0.0.1:{server.server_port}')
        setup_parent(page)
        page.click('#permissions')
        expect(page.locator('#allowRecording')).not_to_be_checked()
        with page.expect_response(lambda r:r.url.endswith('/access') and '"recording"' in (r.request.post_data or '')):
            page.check('#allowRecording')
        page.click('#closeAccess')
        page.select_option('#level', index=2)
        page.click('.book')
        page.click('#openPractice')
        expect(page.locator('#record')).to_be_enabled()
        return page

    def test_record_compare(self):
        page = self.reader()
        page.click('#practiceNext')
        expect(page.locator('#practiceTitle')).to_contain_text('2 / 4')
        self.assertFalse(page.evaluate('tracks.length'))
        page.tap('#record')
        expect(page.locator('#record')).to_have_text('Stop recording')
        page.wait_for_timeout(850)
        page.click('#record')
        expect(page.locator('#compare')).to_be_enabled()
        self.assertTrue(page.evaluate('tracks.every(t=>t.readyState==="ended")'))
        page.click('#compare')
        wait_until(page, '()=>players.some(a=>!a.paused && a.currentTime>=2.44 && a.currentTime<4.78)')
        wait_until(page, "()=>players.some(a=>a.src.startsWith('blob:') && a.currentTime>0)")
        ref = page.evaluate("players.find(a=>a.src.endsWith('/audio')).currentTime")
        self.assertAlmostEqual(ref, 4.78, delta=.20)
        expect(page.locator('#counter')).to_have_text('2 / 4')
        wait_until(page, "()=>players.some(a=>a.src.startsWith('blob:') && a.ended)")
        page.click('#replay')
        wait_until(page, "()=>players.some(a=>a.src.startsWith('blob:') && !a.paused && a.currentTime>0)")
        page.click('#erase')
        expect(page.locator('#replay')).to_be_disabled()
        self.assertFalse(page.evaluate("players.some(a=>a.src.startsWith('blob:'))"))
        page.click('#finishPractice')
        page.click('#back')
        expect(page.locator('#syncState')).to_have_text('Synced')
        page.reload()
        page.click('#statsButton')
        expect(page.locator('#practiceHistory')).to_contain_text('The Night Train · Page 2 · 1 total')
        events = []
        for req in self.posts:
            self.assertTrue(req.url.endswith(('/learning','/access')), req.url)
            data = json.loads(req.post_data)
            if data['action']=='practice':
                events.append(data)
                self.assertLessEqual(set(data),set('scope role epoch id action book page day client seq'.split()))
        self.assertEqual(len(events),1)
        self.assertEqual(self.errors, [])

    def test_background(self):
        page = self.reader()
        page.click('#record')
        expect(page.locator('#record')).to_have_text('Stop recording')
        page.evaluate("""()=>{
            Object.defineProperty(document,'hidden',{value:true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        expect(page.locator('#practiceDialog')).to_be_hidden()
        self.assertTrue(page.evaluate('tracks.every(t=>t.readyState==="ended")'))
        self.assertFalse(page.evaluate("players.some(a=>a.src.startsWith('blob:'))"))
        self.assertEqual(self.errors, [])

    def test_revocation(self):
        page = self.reader()
        page.click('#record')
        expect(page.locator('#record')).to_have_text('Stop recording')
        page.evaluate("""async()=>fetch('/access',{method:'POST',
            headers:{...permissions.headers(),'X-Reader':'access','Content-Type':'application/json'},
            body:JSON.stringify({scope:state.scope,action:'recording',enabled:false})})""")
        expect(page.locator('#recordHint')).to_contain_text('Recording is off', timeout=8000)
        self.assertTrue(page.evaluate('tracks.every(t=>t.readyState==="ended")'))
        expect(page.locator('#replay')).to_be_disabled()
        expect(page.locator('#record')).to_be_disabled()
        self.assertEqual(self.errors, [])

    def test_privacy(self):
        page = self.reader()
        page.click('#record')
        expect(page.locator('#record')).to_have_text('Stop recording')
        page.click('#practiceNext')
        self.assertTrue(page.evaluate('tracks.every(t=>t.readyState==="ended")'))
        expect(page.locator('#replay')).to_be_disabled()
        page.click('#practiceNext')
        page.click('#practiceNext')
        expect(page.locator('#reference')).to_be_disabled()
        page.evaluate("()=>{navigator.mediaDevices.getUserMedia=()=>Promise.reject(new Error('denied'))}")
        page.click('#record')
        expect(page.locator('#practiceStatus')).to_contain_text('Cannot record')
        page.keyboard.press('Escape')
        page.click('#back')
        page.click('#permissions')
        with page.expect_response(lambda r:r.url.endswith('/access') and '"recording"' in (r.request.post_data or '')):
            page.uncheck('#allowRecording')
        page.click('#closeAccess')
        page.select_option('#level', index=3)
        page.click('.book')
        page.click('#openPractice')
        expect(page.locator('#recordHint')).to_contain_text('Recording is off')
        expect(page.locator('#record')).to_be_disabled()
        expect(page.locator('#reference')).to_be_disabled()
        page.click('#finishPractice')
        page.click('#back')
        expect(page.locator('#syncState')).to_have_text('Synced')
        self.assertEqual(self.errors, [])

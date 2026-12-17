from access_helpers import wait_until
from tempfile import TemporaryDirectory
from pathlib import Path
import base64
from contextlib import ExitStack
import os
import secrets
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright, expect

from openstoryreader.http import DEMO, create_server


def auth(password):
    return {'Authorization': 'Basic ' + base64.b64encode(('family:'+password).encode()).decode()}


def verify_mobile(base, password=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        for width, height in [(360, 800), (768, 1024)]:
            page = browser.new_page(viewport=dict(width=width, height=height),
                                    has_touch=True, is_mobile=True,
                                    http_credentials=dict(username='family', password=password) if password else None)
            page.goto(base)
            expect(page.locator('#level option')).to_have_count(4)
            if password:
                expect(page.locator('#family')).to_be_visible()
                for button in ('newBook','environment','switch'):
                    expect(page.locator('#'+button)).to_be_hidden()
            def fits():
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            fits()
            page.select_option('#level', index=2)
            page.locator('.book').tap()
            # The second device resumes the first device's untimed back page.
            if width == 768:
                expect(page.locator('#counter')).to_have_text('4 / 4')
                page.locator('#restart').tap()
            expect(page.locator('#counter')).to_have_text('1 / 4')
            if password:
                expect(page.locator('#align')).to_be_hidden()
            fits()
            wait_until(page, "() => document.querySelector('#page').naturalWidth > 0")
            session = page.context.new_cdp_session(page)
            box = page.locator('#page').bounding_box()
            for step in ('touchStart', 'touchMove', 'touchEnd'):
                x = box['x'] + box['width'] * (.8 if step=='touchStart' else .2)
                points = [] if step=='touchEnd' else [dict(x=x, y=box['y']+box['height']/2)]
                session.send('Input.dispatchTouchEvent', dict(type=step, touchPoints=points))
            expect(page.locator('#counter')).to_have_text('2 / 4')
            page.locator('#prev').tap()
            page.locator('#listen').tap()
            expect(page.locator('#counter')).to_have_text('2 / 4')
            expect(page.locator('#counter')).to_have_text('3 / 4')
            page.set_viewport_size(dict(width=height, height=width))
            fits()
            page.locator('#next').tap()
            expect(page.locator('#counter')).to_have_text('4 / 4')
            page.locator('#back').tap()
            expect(page.locator('#syncState')).to_have_text('Synced')
            page.close()
        browser.close()


class Family(unittest.TestCase):
    def setUp(self):
        self.password = secrets.token_urlsafe(18)
        stack = self.enterContext(ExitStack())
        server = stack.enter_context(create_server(DEMO, config=Path(stack.enter_context(TemporaryDirectory()))/'library.json', password=self.password, bind='127.0.0.1'))
        Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_port}'

    def test_auth(self):
        with self.assertRaises(ValueError):
            create_server(DEMO, password='short')
        headers = auth(self.password)
        for path in ('/', '/scene.js', '/book/DEMO-0001/scene/page/1', '/book/DEMO-0001/sentence/0/page/1', '/dictation.js', '/language.js', '/story.js', '/library', '/catalog', '/pronounce/train', '/meaning/train',
                     '/book/DEMO-0001/words/page/1', '/studio.js', '/book/DEMO-0001/audio',
                     '/book/DEMO-0001/page/1', '/book/DEMO-0001/reading-pages'):
            for bad in ({}, auth('wrong')):
                with self.assertRaises(HTTPError) as caught:
                    urlopen(Request(self.base + path, headers=bad))
                self.assertEqual(caught.exception.code, 401)
        with urlopen(Request(self.base + '/book/DEMO-0001/audio',
                             headers=headers | {'Range':'bytes=0-127'})) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(len(response.read()), 128)
        for route in ('publish','environment','import','edit','select','preferences'):
            with self.assertRaises(HTTPError) as caught:
                urlopen(Request(self.base+'/'+route, data=b'', headers=headers | {
                    'Origin':self.base, 'X-Reader':'manage'}))
            self.assertEqual(caught.exception.code, 403)

    def test_privacy_headers(self):
        with urlopen(Request(self.base, headers=auth(self.password))) as response:
            policy = response.headers['Content-Security-Policy']
            self.assertIn("default-src 'self'", policy)
            self.assertIn("frame-ancestors 'none'", policy)
            self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertNotIn(b'<script>', response.read())
        for route in ('/license', '/privacy', '/security', '/notices'):
            with urlopen(Request(self.base + route, headers=auth(self.password))) as response:
                self.assertGreater(len(response.read()), 100)

    def test_mobile(self):
        verify_mobile(self.base, self.password)

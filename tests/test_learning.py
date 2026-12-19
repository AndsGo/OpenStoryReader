from access_helpers import click_manage
from access_helpers import wait_until
from access_helpers import setup_parent
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import ExitStack
import os
import secrets
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright, expect
from openstoryreader.http import DEMO, create_server


def verify_learning(base, password=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        context = browser.new_context(locale='en-US', viewport=dict(width=390, height=844), has_touch=True,
                                http_credentials=dict(username='family', password=password) if password else None)
        page = context.new_page()
        page.set_default_timeout(6000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(base)
        expect(page.locator('#level option')).to_have_count(4)
        setup_parent(page)
        click_manage(page, '#profiles')
        page.fill('#nickname', 'Lily')
        page.click('#renameProfile')
        page.select_option('#level', index=2)
        page.click('.book')
        page.click('#favorite')
        page.select_option('#speed', '1.5')
        page.click('#next')
        page.click('#listen')
        wait_until(page, "() => document.querySelector('#audio').currentTime > 2.85")
        page.click('#listen')
        saved = page.locator('#audio').evaluate('a=>a.currentTime')
        page.click('#back')
        page.select_option('#level', index=3)
        page.click('.book')
        page.click('#next')
        page.click('#back')
        expect(page.locator('#syncState')).to_have_text('Synced')
        page.reload()
        page.click('[data-view=recent]')
        expect(page.locator('.book')).to_have_count(2)
        expect(page.locator('.book').first).to_contain_text('Lantern Steps')
        page.locator('.book').first.click()
        expect(page.locator('#counter')).to_have_text('2 / 4')
        expect(page.locator('#repeat')).to_be_hidden()
        page.click('#back')
        page.click('[data-view=favorites]')
        expect(page.locator('.book')).to_have_count(1)
        page.click('.book')
        expect(page.locator('#counter')).to_have_text('2 / 4')
        expect(page.locator('#speed')).to_have_value('1.5')
        wait_until(page, "() => document.querySelector('#audio').readyState>=1 && !document.querySelector('#audio').seeking")
        actual = page.locator('#audio').evaluate('a=>[a.currentTime,a.playbackRate]')
        assert abs(actual[0]-saved) < .15 and actual[1]==1.5, (saved,actual)
        page.click('#restart')
        expect(page.locator('#counter')).to_have_text('1 / 4')
        page.click('#back')
        click_manage(page, '#profiles')
        page.fill('#nickname', 'Max')
        page.click('#addProfile')
        for view in ('recent','favorites'):
            page.click('[data-view='+view+']')
            expect(page.locator('.book')).to_have_count(0)
        page.click('#statsButton')
        expect(page.locator('#metrics strong')).to_have_text(['0','0','0','0 min 0 sec','0','0'])
        page.click('#closeStats')
        page.click('[data-view=all]')
        page.select_option('#level', index=2)
        page.click('.book')
        expect(page.locator('#speed')).to_have_value('1')
        expect(page.locator('#favorite')).to_have_attribute('aria-pressed','false')
        page.click('#back')
        page.select_option('#profile', index=0)
        page.click('#statsButton')
        expect(page.locator('#statsTitle')).to_contain_text('Lily')
        expect(page.locator('#metrics strong').nth(1)).to_have_text('2')
        expect(page.locator('#metrics strong').nth(2)).to_have_text('4')
        page.click('#closeStats')
        page.click('[data-view=favorites]')
        page.click('.book')
        page.click('#favorite')
        page.click('#back')
        expect(page.locator('.book')).to_have_count(0)
        other = page.context.new_page()
        other.goto(base)
        expect(other.locator('#profile option')).to_have_count(2)
        page.select_option('#profile', index=1)
        click_manage(page, '#profiles')
        page.once('dialog', lambda d: d.accept())
        page.click('#removeProfile')
        expect(page.locator('#profile option')).to_have_count(1)
        other.select_option('#profile', index=1)
        expect(other.locator('#storageWarning')).to_contain_text('Another device or tab')
        other.reload()
        expect(other.locator('#profile option')).to_have_count(1)
        assert not errors, errors
        browser.close()


class Learning(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.password = secrets.token_urlsafe(18)
        server = stack.enter_context(create_server(DEMO, config=Path(stack.enter_context(TemporaryDirectory()))/'library.json', password=self.password, bind='127.0.0.1'))
        Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_port}'

    def test_profiles(self):
        with TemporaryDirectory() as tmp, create_server(DEMO, config=Path(tmp)/'settings.json') as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                verify_learning(f'http://127.0.0.1:{server.server_port}')
            finally:
                server.shutdown()

    def test_repeat(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            p = browser.new_page(locale='en-US', http_credentials=dict(username='family',password=self.password))
            p.set_default_timeout(6000)
            p.goto(self.base)
            p.select_option('#level', index=2)
            p.click('.book')
            p.select_option('#speed','2')
            p.evaluate("""() => {
              window.seeks = 0;
              document.querySelector('#audio').addEventListener('seeked',()=>window.seeks++);
            }""")
            p.click('#repeat')
            wait_until(p, '() => seeks >= 3')
            expect(p.locator('#counter')).to_have_text('1 / 4')
            p.click('#next')
            expect(p.locator('#repeat')).to_have_attribute('aria-pressed','false')
            p.click('#next')
            p.click('#repeat')
            wait_until(p, "() => !document.querySelector('#audio').seeking")
            p.evaluate('window.seeks=0')
            wait_until(p, '() => seeks >= 2')
            expect(p.locator('#counter')).to_have_text('3 / 4')
            p.click('#next')
            expect(p.locator('#repeat')).to_be_disabled()
            p.click('#back')
            p.click('#statsButton')
            duration = p.locator('#metrics strong').nth(3).inner_text()
            assert 2 <= int(duration.split()[2]) <= 7, duration
            browser.close()

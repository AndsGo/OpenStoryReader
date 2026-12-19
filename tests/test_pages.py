"""Exercise the built Pages demo or a specified public deployment."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from access_helpers import wait_until
from playwright.sync_api import expect, sync_playwright


class Pages(unittest.TestCase):
    def test_stories(self):
        url = os.getenv('OSR_DEMO_URL')
        if not url:
            root = Path(self.enterContext(TemporaryDirectory())) / 'site'
            subprocess.run([sys.executable, 'packaging/pages.py', root], check=True)
            self.assertEqual(len(list(root.glob('*.jpg'))), 11)
            self.assertEqual(len(list(root.glob('*.mp3'))), 3)
            url = (root / 'index.html').as_uri()
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        self.addCleanup(browser.close)
        page = browser.new_page(locale='en-US')
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        cards = page.locator('#cards button')
        expect(cards).to_have_count(3)
        expect(page.locator('html')).to_have_attribute('lang','en')
        expect(page.locator('#play')).to_have_text('▶ Play')
        with page.expect_navigation():
            page.select_option('header .language','zh-CN')
        page.reload()
        expect(page.locator('html')).to_have_attribute('lang','zh-CN')
        expect(page.locator('#play')).to_have_text('▶ 播放')
        with page.expect_navigation():
            page.select_option('header .language','en')
        for i, (w, h, total) in enumerate([(1366,768,3), (390,844,4), (768,1024,4)]):
            page.set_viewport_size(dict(width=w, height=h))
            cards.nth(i).click()
            expect(page.locator('#play')).to_be_in_viewport(ratio=1)
            page.click('#play')
            for n in range(total):
                expect(page.locator('#count')).to_have_text(f'{n+1} / {total}', timeout=12000)
                expect(page.locator('#picture')).to_have_attribute('src', f'{i+1}-{n}.jpg')
                wait_until(page, 'document.querySelector("#picture").naturalWidth > 0')
            wait_until(page, 'document.querySelector("audio").ended')
            page.click('#prev')
            expect(page.locator('#count')).to_have_text(f'{total-1} / {total}')
            page.click('#next')
            page.click('#back')
            self.assertTrue(page.locator('audio').evaluate('a=>a.paused'))
        page.set_viewport_size(dict(width=844,height=390))
        cards.first.click()
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
        expect(page.locator('#play')).to_be_in_viewport(ratio=1)
        page.select_option('#speed','1.5')
        page.click('#loop')
        page.click('#play')
        wait_until(page, 'document.querySelector("audio").currentTime>1')
        wait_until(page, 'document.querySelector("audio").currentTime<0.8')
        expect(page.locator('#count')).to_have_text('1 / 3')
        page.click('#loop')
        expect(page.locator('#count')).to_have_text('2 / 3')
        self.assertEqual(errors, [])

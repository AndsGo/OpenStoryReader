"""Local story activities share existing pages and never submit children's answers."""
from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright

from access_helpers import wait_until
from openstoryreader.http import DEMO, create_server


class Story(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        home = Path(stack.enter_context(TemporaryDirectory()))
        server = stack.enter_context(create_server(DEMO, config=home/'library.json'))
        Thread(target=server.serve_forever,daemon=True).start()
        stack.callback(server.shutdown)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        stack.callback(browser.close)
        self.page = page = browser.new_page(locale='en-US', viewport=dict(width=390,height=844),has_touch=True)
        page.set_default_timeout(6000)
        self.errors = []
        page.on('pageerror',lambda error:self.errors.append(str(error)))
        page.add_init_script("""window.mic=0;
            navigator.mediaDevices.getUserMedia=()=>{window.mic++;throw Error('Unexpected recording')};""")
        page.goto(f'http://127.0.0.1:{server.server_port}')
        expect(page.locator('#level option')).to_have_count(4)

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(self.page.evaluate('window.mic'),0)

    def open(self, level):
        self.page.select_option('#level', index=level)
        self.page.locator('.book').tap()
        self.page.tap('#openStory')
        expect(self.page.locator('#storyHelp')).to_be_enabled()

    def test_language(self):
        p = self.page
        expect(p.locator('html')).to_have_attribute('lang','en')
        expect(p.locator('#openStory')).to_have_text('Story activities')
        expect(p.locator('#search')).to_have_attribute('placeholder','Search all levels by ID or title')
        self.assertEqual(p.evaluate('serverText("家庭密码至少需要 12 个字符。")'),'Family password must contain at least 12 characters.')
        zh = self.page.context.browser.new_page(locale='zh-CN')
        try:
            zh.goto(self.page.url)
            expect(zh.locator('html')).to_have_attribute('lang','zh-CN')
        finally:
            zh.close()
        with p.expect_navigation():
            p.select_option('header .language','zh-CN')
        p.reload()
        expect(p.locator('html')).to_have_attribute('lang','zh-CN')
        expect(p.locator('#openStory')).to_have_text('故事互动')
        expect(p.locator('#search')).to_have_attribute('placeholder','跨级搜索编号或书名')
        self.open(2)
        p.locator('#storyChoices').get_by_text('Red',exact=True).click()
        expect(p.locator('#storyReply')).to_contain_text('答对了')
        p.click('#exitStory')
        p.click('#back')
        with p.expect_navigation():
            p.select_option('header .language','en')
        expect(p.locator('#syncState')).to_have_text('Synced')
        expect(p.locator('#level')).to_have_attribute('aria-label','Choose a level')
        expect(p.locator('#shelf')).to_contain_text('The Night Train')

    def test_all_sample_pages(self):
        p = self.page
        for level, keys in enumerate([['By boat','The wind','A friend'],
                                      ['Red','A light','Home','Good night!'],
                                      ['One','Glow','Dance','Show the way home']],1):
            self.open(level)
            for i,key in enumerate(keys):
                if i:
                    p.click('#storyNext')
                expect(p.locator('#storyPage')).to_have_text(f'{i+1} / {len(keys)}')
                expect(p.locator('#storyChoices button')).to_have_count(3)
                self.assertEqual(p.locator('#storyImage').evaluate('img=>img.src'),p.locator('#page').evaluate('img=>img.src'))
                p.locator('#storyChoices').get_by_text(key,exact=True).click()
                expect(p.locator('#storyReply')).to_contain_text('Correct!')
            expect(p.locator('#storyNext')).to_be_disabled()
            p.click('#exitStory')
            p.click('#back')

    def test_talk_and_build(self):
        p = self.page
        p.select_option('#level',index=2)
        p.locator('.book').tap()
        p.click('#listen')
        wait_until(p,"()=>!document.querySelector('#audio').paused")
        expect(p.locator('#syncState')).to_have_text('Synced')
        with p.expect_response(lambda r:r.url.endswith('/learning') and r.request.post_data_json.get('action')=='read') as progress:
            p.tap('#openStory')
        self.assertNotIn('answer',progress.value.request.post_data_json)
        expect(p.locator('#storyChoices button')).to_have_count(3)
        self.assertTrue(p.evaluate("document.querySelector('#audio').paused"))
        expect(p.locator('#syncState')).to_have_text('Synced')
        requests = []
        p.on('request',lambda r:requests.append(r.url))
        stored = p.evaluate('JSON.stringify([localStorage,sessionStorage])')
        def choose(text):
            p.locator('#storyChoices').get_by_text(text,exact=True).tap()
        choose('Green')
        expect(p.locator('#storyReply')).to_contain_text('Look again')
        choose('Red')
        p.tap('#storyMore')
        choose('I see it in the picture')
        expect(p.locator('#storyReply')).to_contain_text('I see')
        p.tap('#storyMore')
        choose('I have an idea')
        expect(p.locator('#storyQuestion')).to_have_text('What makes you think so?')
        p.tap('#storyHelp')
        expect(p.locator('#storyReply')).to_contain_text('because')
        p.tap('#storyMore')
        choose('train.')
        expect(p.locator('#storyReply')).to_contain_text('Try again')
        for token in ['A','red','train.']:
            choose(token)
        expect(p.locator('#storyReply')).to_contain_text('Well done!')
        p.tap('#storyMore')
        choose('I think …')
        expect(p.locator('#storyReply')).to_contain_text('I think')
        p.tap('#storyMore')
        expect(p.locator('#storyDialog')).to_be_hidden()
        expect(p.locator('#storyReply')).to_be_empty()
        self.assertEqual(p.evaluate('JSON.stringify([localStorage,sessionStorage])'),stored)
        self.assertEqual(requests,[])
        p.click('#listen')
        expect(p.locator('#counter')).to_have_text('2 / 4')

    def test_imported_pages(self):
        p = self.page
        pages = [['ignored@example.invalid','two','cats','blue','sky'],
                 ['we','swim','today'], ['tree'], ['<script>','private@example.invalid','12345']]
        def words(route):
            n = int(route.request.url.split('/')[-2])-1
            half = int(route.request.url.split('/')[-1])
            route.fulfill(json=[[word,.1,.1,.1,.1] for word in pages[2*n+half]])
        p.route('**/words/page/*/*',words)
        self.open(2)
        for i,key in enumerate(['two','swim','tree','I’m not sure']):
            if i:
                p.click('#storyNext')
            loc = p.locator('#storyChoices').get_by_text(key,exact=True)
            expect(loc).to_be_visible()
            self.assertNotIn('@',p.locator('#storyBody').inner_text())
            loc.click()
            expect(p.locator('#storyReply')).not_to_be_empty()
        p.keyboard.press('Escape')
        expect(p.locator('#storyDialog')).to_be_hidden()
        p.tap('#openStory')
        p.evaluate("""()=>{
            Object.defineProperty(document,'hidden',{value:true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        expect(p.locator('#storyDialog')).to_be_hidden()

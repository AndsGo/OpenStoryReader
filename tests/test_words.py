from contextlib import closing, ExitStack
from io import BytesIO
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
import wave

from playwright.sync_api import sync_playwright, expect
import pymupdf as fitz

from access_helpers import wait_until
from openstoryreader.http import DEMO, create_server
from openstoryreader.learning import sync
from openstoryreader.parent import parent
from openstoryreader.reading_pages import render_book_page
from openstoryreader.vocabulary import dictation_words, meaning
from openstoryreader.voice import pronounce


class Words(unittest.TestCase):
    def test_boxes(self):
        with create_server(DEMO) as server:
            for book in server.books.values():
                for route, _ in book['readingPages']:
                    boxes = render_book_page(book, book['folder']/book['pdf'],
                                             *map(int, route.split('/')[1:]), lookup='words')
                    self.assertTrue(boxes)
                    for word, x, y, w, h in boxes:
                        self.assertTrue(meaning(word.lower()), word)
                        self.assertTrue(0 <= x < x+w <= 1.001 and 0 <= y < y+h <= 1.001)
        self.assertTrue(meaning('walked'))
        self.assertFalse(meaning('qzxqzx'))
        with wave.open(BytesIO(pronounce('sail'))) as wav:
            self.assertGreater(wav.getnframes(), 3000)
            self.assertGreater(max(wav.readframes(wav.getnframes())), 0)
        with TemporaryDirectory() as tmp, fitz.open() as doc:
            page = doc.new_page(width=400, height=600)
            page.insert_text((30, 60), 'upper')
            page.insert_text((350, 540), 'lower', rotate=180)
            file = Path(tmp)/'test.pdf'
            doc.save(file)
            lower = render_book_page(dict(layout='vertical', migration=True), file, 1, 1, lookup='words')
            self.assertEqual([b[0] for b in lower], ['lower'])
            self.assertLess(lower[0][1], .3)
            self.assertLess(lower[0][2], .3)

    @unittest.skipUnless(os.getenv('OSR_TEST_MODEL'), 'Requires a local English OCR engine')
    def test_scan(self):
        with TemporaryDirectory() as tmp, fitz.open(DEMO/'books/DEMO-0001/book.pdf') as pdf, fitz.open() as doc:
            page = doc.new_page(width=pdf[0].rect.width, height=pdf[0].rect.height)
            page.insert_image(page.rect, pixmap=pdf[0].get_pixmap())
            file = Path(tmp)/'scan.pdf'
            doc.save(file)
            self.assertFalse(render_book_page({}, file, 1, lookup='words'))
            boxes = render_book_page({}, file, 1, lookup='scan')
            self.assertIn('sail', [b[0].lower() for b in boxes])
            self.assertIn('sail', dictation_words(boxes))

    def test_previous_backup(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'learning.sqlite3'
            def children():
                return sync(path, 'demo', dict(scope='demo', action='load'))['children']
            pid = children()[0]['id']
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('DROP TABLE scenes')
                db.execute('DROP TABLE dictation')
                db.execute('DROP TABLE practice')
                db.execute('DROP TABLE vocabulary')
                db.execute('UPDATE profiles SET listened=42')
            previous = path.read_bytes()
            self.assertEqual(children()[0]['listened'], 42)
            def change(seq, **data):
                sync(path, 'demo', dict(scope='demo', client='c'*32, seq=seq, **data))
            change(1, action='add', id='a'*32, name='Ada')
            change(2, action='word', id=pid, word='train', status='known')
            self.assertEqual([c['vocabulary'] for c in children()], [{'train':1}, {}])
            current = path.read_bytes()
            with self.assertRaises(ValueError):
                change(3, action='word', id=pid, word='../bad', status='new')
            def restore(raw):
                def upload(action, digest=''):
                    return parent(path, 'demo', action, dict(digest=digest), dict(database=BytesIO(raw)))
                upload('restore', upload('preview')['digest'])
            restore(previous)
            self.assertEqual(children()[0]['vocabulary'], {})
            self.assertEqual(children()[0]['listened'], 42)
            restore(current)
            self.assertEqual(children()[0]['vocabulary'], {'train':1})

    def test_reader(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            server = stack.enter_context(create_server(DEMO, config=Path(tmp)/'library.json'))
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            stack.callback(browser.close)
            page = browser.new_page(locale='en-US', viewport=dict(width=390,height=844), has_touch=True)
            page.set_default_timeout(8000)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.add_init_script("""const Original=Audio;
                window.Audio=class extends Original {
                    constructor(){ super(); this.addEventListener('play',()=>{
                        if (this.src.includes('/pronounce/')) window.wordVoice=this;
                    }); }
                };""")
            page.goto(f'http://127.0.0.1:{server.server_port}')
            expect(page.locator('#level option')).to_have_count(4)
            page.select_option('#level', index=2)
            page.locator('.book').tap()
            page.locator('#listen').tap()
            page.locator('[aria-label="Pronounce train"]').tap()
            expect(page.locator('#ipa')).to_contain_text('/trein/')
            expect(page.locator('#gloss')).to_contain_text('public transport')
            page.click('#glossToggle')
            expect(page.locator('#glossSecondary')).to_contain_text('火车')
            wait_until(page, "() => window.wordVoice?.currentTime > 0 && document.querySelector('#audio').paused")
            page.click('#saveWord')
            page.click('#closeWords')
            page.click('#next')
            expect(page.locator('[aria-label="Pronounce train"]')).to_have_count(0)
            green_btn = page.locator('[aria-label="Pronounce green"]')
            expect(green_btn).to_be_visible()
            page.evaluate("() => { language = 'zh-CN'; }")
            green_btn.tap()
            expect(page.locator('#ipa')).to_contain_text('/gri:n/')
            expect(page.locator('#gloss')).to_contain_text('绿')
            page.click('#glossToggle')
            expect(page.locator('#glossSecondary')).to_contain_text('green color')
            page.evaluate("() => { language = 'en'; }")
            page.click('#closeWords')
            page.click('#back')
            expect(page.locator('#syncState')).to_have_text('Synced')
            page.reload()
            expect(page.locator('#level option')).to_have_count(4)
            page.click('#notebook')
            page.click('#wordList .primary')
            expect(page.locator('#gloss')).to_be_hidden()
            page.click('#reveal')
            page.click('#practiceAgain')
            expect(page.locator('#wordList')).to_contain_text('To review 1')
            page.click('#wordList .primary')
            page.click('#reveal')
            page.click('#known')
            expect(page.locator('#wordList')).to_contain_text('Mastered 1')
            page.click('#closeWords')
            expect(page.locator('#syncState')).to_have_text('Synced')
            page.reload()
            expect(page.locator('#level option')).to_have_count(4)
            page.click('#notebook')
            page.get_by_text('✓ train', exact=True).click()
            page.click('#saveWord')
            page.click('#returnWords')
            expect(page.locator('#wordList')).to_contain_text('To review 0 · Mastered 0')
            expect(page.locator('#syncState')).to_have_text('Synced')
            self.assertEqual(errors, [])

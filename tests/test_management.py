from access_helpers import wait_until
from access_helpers import setup_parent
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import pymupdf as fitz
from playwright.sync_api import sync_playwright, expect

from openstoryreader.http import create_server, DEMO
from openstoryreader.manage import inspect_pdf

SAMPLES = DEMO / 'books'


class Management(unittest.TestCase):
    def test_layouts(self):
        with TemporaryDirectory() as tmp, fitz.open() as mixed:
            for i in (1, 2, 3):
                with fitz.open(SAMPLES / f'DEMO-{i:04}' / 'book.pdf') as doc:
                    mixed.insert_pdf(doc, from_page=0, to_page=0)
            pdf = Path(tmp) / 'mixed.pdf'
            mixed.save(pdf)
            self.assertEqual(inspect_pdf(pdf), ['single', 'horizontal', 'vertical'])

    def test_web_management(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            config = Path(tmp) / 'settings.json'
            root = Path(tmp) / '测试书库'
            root.mkdir()
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            page = browser.new_page()
            page.set_default_timeout(8000)
            with create_server(config=config) as server:
                Thread(target=server.serve_forever, daemon=True).start()
                base = f'http://127.0.0.1:{server.server_port}'
                page.goto(base)
                expect(page.locator('#pinDialog')).to_be_visible()
                expect(page.locator('#pinTitle')).to_have_text('Create a parent PIN')
                with page.expect_navigation():
                    page.select_option('#pinDialog .language','zh-CN')
                expect(page.locator('#pinTitle')).to_have_text('首次设置家长 PIN')
                with page.expect_navigation():
                    page.select_option('#pinDialog .language','en')
                page.click('#cancelPin')
                expect(page.locator('.book')).to_have_count(3)
                expect(page.locator('#error')).to_be_empty()
                setup_parent(page)
                expect(page.locator('#picker')).to_be_visible()
                self.assertEqual(page.request.post(base+'/select').status, 403)
                with patch('openstoryreader.manage.choose_folder', return_value=str(root)):
                    page.click('#browse')
                    expect(page.locator('#location')).to_have_value(str(root))
                page.click('#use')
                expect(page.locator('#libraryName')).to_have_text(root.name)
                page.click('#newBook')
                sample = SAMPLES / 'DEMO-0002'
                page.set_input_files('#files', dict(name='bad.pdf', mimeType='application/pdf',
                                                   buffer=b'invalid'))
                expect(page.locator('#problem')).to_contain_text('not a PDF')
                page.set_input_files('#files', [sample/'book.pdf', sample/'narration.mp3'])
                page.evaluate("""() => {
                    const dt = new DataTransfer();
                    for (const f of document.querySelector('#files').files) dt.items.add(f);
                    document.querySelector('#drop').dispatchEvent(new DragEvent('drop',{dataTransfer:dt}));
                }""")
                expect(page.locator('#summary')).to_contain_text('side by side 2')
                page.fill('#nameInput', 'Two Birds')
                page.fill('#seriesInput', 'Garden')
                page.fill('#levelInput', 'A')
                page.select_option('[name=audioSource]', 'synthetic')
                page.click('#save')
                expect(page.locator('.book')).to_contain_text('Two Birds')
                folder = next((root/'books').iterdir())
                self.assertEqual((folder/'narration.mp3').read_bytes(), (sample/'narration.mp3').read_bytes())
                page.click('.book')
                expect(page.locator('#counter')).to_have_text('1 / 4')
                page.click('#listen')
                wait_until(page, "() => document.querySelector('#audio').currentTime > 0")
                page.click('#edit')
                page.fill('#nameInput', 'Two Friends')
                page.fill('#seriesInput', 'Spring')
                page.fill('#levelInput', 'B')
                page.click('#save')
                expect(page.locator('#title')).to_contain_text('Two Friends')
                page.click('#back')
                expect(page.locator('#level option')).to_have_text('Spring · B')
                page.click('#newBook')
                page.set_input_files('#files', dict(name='other.pdf', mimeType='application/pdf',
                                                   buffer=(sample/'book.pdf').read_bytes()))
                expect(page.locator('#problem')).to_contain_text('PDF already exists')
                expect(page.locator('#save')).to_be_disabled()
                page.set_input_files('#files', SAMPLES/'DEMO-0003/book.pdf')
                expect(page.locator('#summary')).to_contain_text('stacked 2')
                page.fill('#nameInput','Two Friends')
                page.select_option('#layout', 'single')
                page.once('dialog', lambda dialog: dialog.dismiss())
                page.click('#save')
                expect(page.locator('#save')).to_be_enabled()
                self.assertEqual(len(server.books), 1)
                page.fill('#nameInput','Seeds')
                page.click('#save')
                expect(page.locator('.book')).to_have_count(2)
                page.locator('.book').filter(has_text='Seeds').click()
                expect(page.locator('#counter')).to_have_text('1 / 2')
                expect(page.locator('#listen')).to_be_disabled()
                browser.close()
                server.shutdown()
            with create_server(config=config) as restarted:
                self.assertFalse(restarted.setup)
                self.assertEqual(restarted.root, root.resolve())
                self.assertEqual(len(restarted.books), 2)
                self.assertEqual(restarted.books[folder.name]['title'], 'Two Friends')

    def test_invalid_audio_and_stale_library(self):
        from openstoryreader.manage import manage
        from werkzeug.datastructures import FileStorage
        from io import BytesIO
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'books').mkdir()
            with create_server(root, config=root / 'config.json') as server:
                form = dict(title='Test', series='Demo', generation=server.generation)
                pdf = (SAMPLES/'DEMO-0001/book.pdf').read_bytes()
                files = dict(pdf=FileStorage(BytesIO(pdf)), audio=FileStorage(BytesIO(b'invalid')))
                with self.assertRaisesRegex(ValueError, 'MP3'):
                    manage(server, 'import', form, files)
                self.assertFalse(list((root / 'books').iterdir()))
                manage(server, 'select', dict(**form, path=str(root)), {})
                with self.assertRaisesRegex(ValueError, '切换'):
                    manage(server, 'import', form, files)

    def test_edit_preserves_cues(self):
        from openstoryreader.manage import manage
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'books/DEMO-0001'
            shutil.copytree(SAMPLES / folder.name, folder)
            with create_server(Path(tmp)) as server:
                book = server.books[folder.name]
                before = (folder/'page-cues.json').read_bytes()
                fields = dict(id=folder.name, title='Updated', series='Demo',
                              revision=book['revision'], generation=server.generation)
                manage(server, 'edit', fields, {})
                self.assertEqual(before, (folder/'page-cues.json').read_bytes())
                self.assertNotIn('level', json.loads((folder/'book.json').read_text()))
                with self.assertRaises(ValueError):
                    manage(server, 'edit', fields, {})

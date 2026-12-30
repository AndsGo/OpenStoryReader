from access_helpers import click_manage, click_book_menu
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
            page = browser.new_page(locale='en-US')
            page.set_default_timeout(8000)
            with create_server(config=config) as server:
                Thread(target=server.serve_forever, daemon=True).start()
                base = f'http://127.0.0.1:{server.server_port}'
                page.goto(base)
                # First run opens directly in a writable default library.
                expect(page.locator('#picker')).to_be_hidden()
                expect(page.locator('.book')).to_have_count(3)
                expect(page.locator('#manageMenu')).to_be_visible()
                expect(page.locator('#error')).to_be_empty()
                setup_parent(page)
                click_manage(page, '#switch')
                expect(page.locator('#picker')).to_be_visible()
                self.assertEqual(page.request.post(base+'/select').status, 403)
                with patch('openstoryreader.manage.choose_folder', return_value=str(root)):
                    page.click('#browse')
                    expect(page.locator('#location')).to_have_value(str(root))
                page.click('#use')
                expect(page.locator('#libraryName')).to_have_text(root.name)
                click_manage(page, '#newBook')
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
                click_book_menu(page, '#edit')
                page.fill('#nameInput', 'Two Friends')
                page.fill('#seriesInput', 'Spring')
                page.fill('#levelInput', 'B')
                page.click('#save')
                expect(page.locator('#title')).to_contain_text('Two Friends')
                page.click('#back')
                expect(page.locator('#level option')).to_have_text('Spring · B')
                click_manage(page, '#newBook')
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
                page.click('#back')
                # Continue reading card appears for the most recently opened book
                expect(page.locator('#continueCard')).to_be_visible()
                expect(page.locator('#continueTitle')).to_have_text('Seeds')
                page.click('#continueBtn')
                expect(page.locator('#title')).to_contain_text('Seeds')
                # Delete book from Edit details
                click_book_menu(page, '#edit')
                page.once('dialog', lambda d: d.accept())
                page.click('#deleteBook')
                expect(page.locator('.book')).to_have_count(1)
                self.assertEqual(len(server.books), 1)
                browser.close()
                server.shutdown()
            with create_server(config=config) as restarted:
                self.assertFalse(restarted.setup)
                self.assertEqual(restarted.root, root.resolve())
                self.assertEqual(len(restarted.books), 1)
                self.assertEqual(restarted.books[folder.name]['title'], 'Two Friends')

    def test_invalid_audio_and_stale_library(self):
        from openstoryreader.manage import manage
        from werkzeug.datastructures import FileStorage
        from io import BytesIO
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'books').mkdir(parents=True)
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

    def test_mp3_probe_fallback_without_ffprobe(self):
        from openstoryreader.tools.import_book import probe_audio
        mp3 = SAMPLES / 'DEMO-0001/narration.mp3'
        with patch('openstoryreader.tools.import_book.subprocess.run', side_effect=FileNotFoundError):
            duration = probe_audio(mp3)
            self.assertGreater(duration, 4.5)
            self.assertLess(duration, 6.0)
            with TemporaryDirectory() as tmp:
                bad = Path(tmp) / 'bad.mp3'
                bad.write_bytes(b'not an mp3')
                with self.assertRaisesRegex(ValueError, 'MP3'):
                    probe_audio(bad)

    def test_persistent_hash_cache(self):
        from openstoryreader import book_packages as bp
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / 'cache.sqlite3'
            bp.set_cache(cache)
            try:
                first = list(bp.discover_packages(DEMO))
                self.assertEqual(len(first), 3)
                self.assertTrue(cache.is_file())
                bp._package_hash.cache_clear()
                with patch.object(bp, 'file_hash', wraps=bp.file_hash) as hashed:
                    second = list(bp.discover_packages(DEMO))
                    self.assertEqual(len(second), 3)
                    # Only book.json revisions are hashed; PDF/MP3 come from SQLite cache.
                    self.assertEqual(hashed.call_count, 3)
            finally:
                bp.set_cache(None)

    def test_batch_import(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp) / 'lib'
            (root / 'books').mkdir(parents=True)
            staging = Path(tmp) / 'drop'
            staging.mkdir()
            shutil.copy2(SAMPLES / 'DEMO-0001/book.pdf', staging / 'Alpha.pdf')
            shutil.copy2(SAMPLES / 'DEMO-0001/narration.mp3', staging / 'alpha.mp3')
            shutil.copy2(SAMPLES / 'DEMO-0003/book.pdf', staging / 'Beta.pdf')
            with create_server(root, config=Path(tmp) / 'cfg.json') as server:
                Thread(target=server.serve_forever, daemon=True).start()
                browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
                page = browser.new_page(locale='en-US')
                page.set_default_timeout(8000)
                page.goto(f'http://127.0.0.1:{server.server_port}')
                click_manage(page, '#newBook')
                page.set_input_files('#files', [staging / 'Alpha.pdf', staging / 'alpha.mp3', staging / 'Beta.pdf'])
                expect(page.locator('#batchList')).to_contain_text('♪ Alpha')
                expect(page.locator('#batchList')).to_contain_text('□ Beta')
                expect(page.locator('#save')).to_contain_text('Batch import 2 books')
                page.click('#save')
                expect(page.locator('#editor')).to_be_hidden()
                expect(page.locator('.book')).to_have_count(2)
                by_title = {b['title']: b for b in server.books.values()}
                self.assertIsNotNone(by_title['Alpha']['audio'])
                self.assertIsNone(by_title['Beta']['audio'])
                browser.close()
                server.shutdown()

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

    def test_organize_and_batch_actions(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp) / 'lib'
            shutil.copytree(SAMPLES / 'DEMO-0001', root / 'books/DEMO-0001')
            shutil.copytree(SAMPLES / 'DEMO-0002', root / 'books/DEMO-0002')
            with create_server(root, config=Path(tmp) / 'cfg.json') as server:
                Thread(target=server.serve_forever, daemon=True).start()
                browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
                page = browser.new_page(locale='en-US')
                page.set_default_timeout(8000)
                page.goto(f'http://127.0.0.1:{server.server_port}')
                expect(page.locator('#organizeBtn')).to_have_count(0)
                click_manage(page, '#organizeMenuBtn')
                expect(page.locator('#bulkBar')).to_be_visible()
                page.click('#bulkSelectAll')
                expect(page.locator('#bulkCount')).to_have_text('2 selected')
                page.click('#bulkEditBtn')
                page.fill('#batchSeriesInput', 'UnifiedSeries')
                page.fill('#batchLevelInput', 'L1')
                page.click('#saveBatchEdit')
                expect(page.locator('#batchEditDialog')).to_be_hidden()
                self.assertTrue(all(b['series'] == 'UnifiedSeries' and b['level'] == 'L1' for b in server.books.values()))
                page.click('#bulkDeleteBtn')
                expect(page.locator('#batchDeleteDialog')).to_be_visible()
                page.click('#confirmBatchDelete')
                expect(page.locator('#batchDeleteDialog')).to_be_hidden()
                expect(page.locator('.book')).to_have_count(0)
                self.assertEqual(len(server.books), 0)
                browser.close()
                server.shutdown()

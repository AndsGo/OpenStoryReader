from access_helpers import click_manage
from contextlib import ExitStack
import hashlib
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect

from access_helpers import setup_parent
from openstoryreader.http import create_server, DEMO
from openstoryreader.model_download import download, install


class Wizard(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch('openstoryreader.environment.HOME', self.home))
        self.blob = b'lmgg' + bytes(100)
        sizes = {'base.en': (len(self.blob), hashlib.sha256(self.blob).hexdigest())}
        self.enterContext(patch('openstoryreader.model_download.MODELS', sizes))

    def test_download_validation(self):
        target = self.home/'ggml-base.en.bin'
        def run(payload):
            job = dict(name='base.en', received=0, running=True)
            with patch('openstoryreader.model_download.urlopen', return_value=BytesIO(payload)) as fetch:
                install(target, job)
            self.assertFalse(job['running'])
            return job, fetch
        for invalid in [self.blob[:-1], self.blob + b'x', bytes(len(self.blob))]:
            self.assertIn('error', run(invalid)[0])
            self.assertEqual(list(self.home.iterdir()), [])
        self.assertNotIn('error', run(self.blob)[0])
        run(b'')[1].assert_not_called()
        target.write_bytes(b'personal')
        self.assertIn('error', run(self.blob)[0])
        self.assertEqual(target.read_bytes(), b'personal')
        with self.assertRaises(ValueError):
            download(self, self.home, 'model-install', dict(name='../custom'))
        ocr_blob = b'tess-fast-data'
        with patch('openstoryreader.model_download.TESSDATA_ENG',
                   (len(ocr_blob), hashlib.sha256(ocr_blob).hexdigest())):
            job = dict(name='tessdata-eng', received=0, running=True)
            ocr_target = self.home / 'eng.traineddata'
            with patch('openstoryreader.model_download.urlopen', return_value=BytesIO(ocr_blob)):
                install(ocr_target, job)
            self.assertNotIn('error', job)
            self.assertEqual(ocr_target.read_bytes(), ocr_blob)
        from zipfile import ZipFile
        zbuf = BytesIO()
        with ZipFile(zbuf, 'w') as zf:
            zf.writestr('Release/whisper-cli.exe', b'MZ-cli')
            zf.writestr('Release/ggml-cpu-x64.dll', b'MZ-cpu')
            zf.writestr('Release/llama.dll', b'MZ-skip')
        zbytes = zbuf.getvalue()
        with patch('openstoryreader.model_download.WHISPER_CLI_WIN_X64',
                   (len(zbytes), hashlib.sha256(zbytes).hexdigest(), 'https://example.invalid/w.zip')):
            bin_dir = self.home / 'bin'
            bin_dir.mkdir()
            cli_target = bin_dir / 'whisper-cli.exe'
            job = dict(name='whisper-cli', received=0, running=True)
            with patch('openstoryreader.model_download.urlopen', return_value=BytesIO(zbytes)):
                install(cli_target, job)
            self.assertNotIn('error', job)
            self.assertEqual(cli_target.read_bytes(), b'MZ-cli')
            self.assertEqual((bin_dir / 'ggml-cpu-x64.dll').read_bytes(), b'MZ-cpu')
            self.assertFalse((bin_dir / 'llama.dll').exists())

    def test_install_from_import(self):
        root = self.home/'library'
        (root/'books').mkdir(parents=True)
        with create_server(root, config=self.home/'library.json') as server, ExitStack() as stack:
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            fetch = stack.enter_context(patch('openstoryreader.model_download.urlopen',
                                               side_effect=[OSError(), BytesIO(self.blob)]))
            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            stack.callback(browser.close)
            page = browser.new_page(locale='en-US', viewport=dict(width=390,height=844))
            page.goto(f'http://127.0.0.1:{server.server_port}')
            setup_parent(page)
            click_manage(page, '#newBook')
            sample = DEMO/'books/DEMO-0002'
            page.set_input_files('#files', sample/'book.pdf')
            expect(page.locator('#summary')).to_contain_text('side by side 2')
            expect(page.locator('#makeBook')).to_be_hidden()
            page.set_input_files('#files', sample/'narration.mp3')
            expect(page.locator('#preflight')).to_contain_text('English Whisper model',timeout=30000)
            fetch.assert_not_called()
            page.click('#configureImport')
            page.click('#installModel')
            expect(page.locator('#downloadStatus')).to_contain_text('failed')
            page.click('#installModel')
            expect(page.locator('#downloadStatus')).to_contain_text('verified')
            expect(page.locator('#model')).to_have_value('ggml-base.en.bin')
            page.click('#apply')
            expect(page.locator('#envStatus')).to_contain_text('Saved')
            with page.expect_response('**/environment') as refresh:
                page.click('#closeSettings')
            self.assertTrue(refresh.value.ok)
            self.assertEqual(refresh.value.json()['selected'], 'ggml-base.en.bin')
            expect(page.locator('#settings')).to_be_hidden()
            expect(page.locator('#preflight')).to_contain_text('OCR',timeout=30000)
            self.assertEqual(server.model.read_bytes(), self.blob)
            page.click('#removeTrack')
            expect(page.locator('#makeBook')).to_be_hidden()
            expect(page.locator('#save')).to_be_enabled()

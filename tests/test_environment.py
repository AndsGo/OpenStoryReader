from access_helpers import click_manage
from access_helpers import setup_parent
from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect

from openstoryreader.environment import environment
from openstoryreader.http import create_server, DEMO
from openstoryreader.tools.narration import transcribe


class Environment(unittest.TestCase):
    def test_validation(self):
        with TemporaryDirectory() as tmp, patch('openstoryreader.environment.HOME', Path(tmp)):
            root = Path(tmp)
            (root/'models').mkdir()
            (root/'models/bad.bin').write_bytes(b'bad')
            config = root/'library.json'
            with create_server(DEMO, config=config) as server:
                options = dict(ocr='auto', device='cpu', model='../secret')
                with self.assertRaises(ValueError):
                    environment(server, 'preferences', options)
                options['model'] = 'bad.bin'
                with self.assertRaises(ValueError):
                    environment(server, 'preferences', options)
                options['model'] = ''
                environment(server, 'preferences', options)
                options['device'] = 'gpu'
                with self.assertRaises(ValueError):
                    environment(server, 'preferences', options)
                self.assertEqual(server.device, 'cpu')

    def test_cpu_fallback_is_not_gpu(self):
        def fake(*args, **kwargs):
            (Path(kwargs['cwd'])/'audio.srt').touch()
            return type('Run', (), dict(returncode=0, stderr=b'GPU device found, using CPU'))
        with patch('openstoryreader.tools.narration.whisper_cli', return_value=None), \
                patch('openstoryreader.tools.narration.subprocess.run', fake):
            with self.assertRaisesRegex(ValueError, 'GPU'):
                transcribe(Path('demo.mp3'), Path(__file__), 'gpu')

    def test_whisper_cli_fallback(self):
        def fake_cli(cmd, **kwargs):
            if str(cmd[0]).endswith('whisper-cli'):
                (Path(kwargs['cwd']) / 'audio.srt').write_text(
                    '1\n00:00:00,200 --> 00:00:01,000\nA red train\n', encoding='utf-8'
                )
                return type('Run', (), dict(returncode=0, stderr=b'', stdout=b''))
            return type('Run', (), dict(returncode=0, stderr=b'silence_end: 0.25\n', stdout=b''))
        with patch('openstoryreader.tools.narration.whisper_cli', return_value=Path('/fake/whisper-cli')), \
                patch('openstoryreader.tools.narration._ffmpeg_has_whisper', return_value=False), \
                patch('openstoryreader.tools.narration.subprocess.run', fake_cli):
            spoken, times, starts, backend = transcribe(Path('demo.mp3'), Path(__file__), 'cpu')
            self.assertEqual(spoken, ['a', 'red', 'train'])
            self.assertIn('whisper-cli', backend)

    def test_settings(self):
        self.browser(False)

    @unittest.skipUnless(os.getenv('OSR_TEST_GPU'), 'Requires GPU, Tiny.en, Tesseract and FFmpeg whisper')
    def test_real_gpu(self):
        self.browser(True)

    def browser(self, gpu):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            config = Path(tmp)/'library.json'
            with create_server(DEMO, config=config) as server, ExitStack() as stack:
                Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
                page = browser.new_page(locale='en-US')
                page.goto(f'http://127.0.0.1:{server.server_port}')
                setup_parent(page)
                click_manage(page, '#environment')
                expect(page.locator('#hardware')).to_contain_text('PyMuPDF', timeout=30000)
                if gpu:
                    page.select_option('#engine', 'tesseract')
                    page.select_option('#model', 'ggml-tiny.en.bin')
                    page.select_option('#device', 'gpu')
                    page.click('#bench')
                    expect(page.locator('#results')).to_contain_text('A red train', timeout=30000)
                    expect(page.locator('#results')).not_to_contain_text('CPU')
                    expect(page.locator('#results')).to_contain_text('what can you see')
                page.click('#apply')
                expect(page.locator('#envStatus')).to_contain_text('Saved', timeout=30000)
                page.click('#closeSettings')
                browser.close()
            with create_server(DEMO, config=config) as restored:
                self.assertEqual(restored.device, 'gpu' if gpu else 'cpu')
                if gpu:
                    self.assertEqual(restored.ocr, 'tesseract')
                    self.assertEqual(restored.model.name, 'ggml-tiny.en.bin')

from access_helpers import click_manage
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from openstoryreader.http import DEMO, create_server
from openstoryreader.tools.pack import (
    export_books,
    import_archive,
    main as pack_main,
    sanitize_manifest,
    validate_archive,
    validate_folder,
)

SAMPLES = DEMO / 'books'


class BookPack(unittest.TestCase):
    def test_sanitize_and_strict_validate(self):
        clean = sanitize_manifest({
            'id': 'A-01', 'title': 'Pond', 'series': 'RAZ',
            'source': r'01_分级资料\01_A级\Pond.pdf',
            'migration': 'raz', 'originalPdf': 'a.pdf', 'originalAudio': 'a.mp3',
        })
        self.assertTrue(clean['autoRotate'])
        self.assertEqual(clean['source'], 'Community package')
        for k in ('migration', 'originalPdf', 'originalAudio'):
            self.assertNotIn(k, clean)

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'DEMO-0001'
            shutil.copytree(SAMPLES / 'DEMO-0001', folder)
            ok, errs, _ = validate_folder(folder, strict=True)
            self.assertTrue(ok, errs)
            manifest = json.loads((folder / 'book.json').read_text(encoding='utf-8'))
            manifest['migration'] = 'raz'
            manifest['originalPdf'] = 'local/a.pdf'
            manifest['source'] = r'C:\private\book.pdf'
            (folder / 'book.json').write_text(json.dumps(manifest), encoding='utf-8')
            ok_loose, _, warns = validate_folder(folder, strict=False)
            self.assertTrue(ok_loose)
            self.assertGreaterEqual(len(warns), 2)
            ok_strict, errs_strict, _ = validate_folder(folder, strict=True)
            self.assertFalse(ok_strict)
            self.assertTrue(any('migration' in e for e in errs_strict))

    def test_export_import_full_and_cues_recipe(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            full_zip = root / 'demo.osr.zip'
            cues_zip = root / 'demo.osr-cues.zip'

            # Full export from DEMO
            res = export_books([SAMPLES / 'DEMO-0001', SAMPLES / 'DEMO-0002'], full_zip)
            self.assertEqual(res['count'], 2)
            ok, errs, _ = validate_archive(full_zip, strict=True)
            self.assertTrue(ok, errs)

            # Import full pack into fresh library; second import skips duplicates
            target = root / 'lib1'
            imp1 = import_archive(full_zip, target)
            self.assertEqual(sorted(imp1['imported']), ['DEMO-0001', 'DEMO-0002'])
            self.assertEqual(imp1['errors'], [])
            imp2 = import_archive(full_zip, target)
            self.assertEqual(imp2['imported'], [])
            self.assertEqual(len(imp2['skipped']), 2)

            # Cues-only export contains no PDF or MP3
            res_cues = export_books([SAMPLES / 'DEMO-0001', SAMPLES / 'DEMO-0003'], cues_zip, cues_only=True)
            self.assertEqual(res_cues['books'], ['DEMO-0001'])
            self.assertEqual(res_cues['skipped'], ['DEMO-0003'])
            with ZipFile(cues_zip) as zf:
                names = set(zf.namelist())
                self.assertEqual(names, {'books/DEMO-0001/book.json', 'books/DEMO-0001/page-cues.json'})
            ok_c, errs_c, _ = validate_archive(cues_zip, strict=True)
            self.assertTrue(ok_c, errs_c)

            # Remove cues from target DEMO-0001, then apply media-free cues recipe
            (target / 'books/DEMO-0001/page-cues.json').unlink()
            applied = import_archive(cues_zip, target)
            self.assertEqual(applied['cuesApplied'], ['DEMO-0001'])
            self.assertTrue((target / 'books/DEMO-0001/page-cues.json').is_file())

            # Path-traversal zip is rejected
            bad_zip = root / 'evil.zip'
            with ZipFile(bad_zip, 'w') as zf:
                zf.writestr('../escape/book.json', '{}')
            with self.assertRaises(ValueError):
                import_archive(bad_zip, target)

            # CLI smoke
            self.assertEqual(pack_main(['validate', str(full_zip)]), 0)
            cli_out = root / 'cli.osr.zip'
            self.assertEqual(pack_main(['export', str(target), '--out', str(cli_out), '--id', 'DEMO-0001']), 0)
            self.assertTrue(cli_out.is_file())

    def test_web_export_and_import_pack(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp) / 'lib'
            (root / 'books').mkdir(parents=True)
            pack_path = Path(tmp) / 'sample.osr.zip'
            export_books([SAMPLES / 'DEMO-0001'], pack_path)

            server = stack.enter_context(create_server(root, config=Path(tmp) / 'cfg.json'))
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            base = f'http://127.0.0.1:{server.server_port}'

            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            stack.callback(browser.close)
            page = browser.new_page(locale='en-US')
            page.set_default_timeout(8000)
            page.goto(base)

            # Drag/select .osr.zip in #editor
            click_manage(page, '#newBook')
            page.set_input_files('#files', pack_path)
            expect(page.locator('#editor')).to_be_hidden()
            expect(page.locator('.book')).to_have_count(1)
            expect(page.locator('.book')).to_contain_text('Pip Sets Sail')

            # Shelf one-click export dialog (full and cues-only)
            click_manage(page, '#exportGroupBtn')
            expect(page.locator('#exportDialog')).to_be_visible()
            with page.expect_download() as dl_full:
                page.click('#exportGroupFull')
            self.assertTrue(dl_full.value.suggested_filename.endswith('.osr.zip'))
            with page.expect_download() as dl_cues:
                page.click('#exportGroupCues')
            self.assertTrue(dl_cues.value.suggested_filename.endswith('.osr-cues.zip'))
            page.click('#closeExport')

            # Export full and cues-only over HTTP
            with urlopen(base + '/export/DEMO-0001') as r:
                self.assertEqual(r.headers['Content-Type'], 'application/zip')
                self.assertIn('DEMO-0001.osr.zip', r.headers['Content-Disposition'])
                raw_full = r.read()
            with urlopen(base + '/export/DEMO-0001?mode=cues') as r:
                self.assertIn('DEMO-0001.osr-cues.zip', r.headers['Content-Disposition'])
                raw_cues = r.read()
            self.assertGreater(len(raw_full), len(raw_cues))

            # Shared read-only server blocks /export
            shared = stack.enter_context(
                create_server(DEMO, config=Path(tmp) / 's.json', password='shared-test-password', bind='127.0.0.1')
            )
            Thread(target=shared.serve_forever, daemon=True).start()
            stack.callback(shared.shutdown)
            import base64
            hdr = {'Authorization': 'Basic ' + base64.b64encode(b'family:shared-test-password').decode()}
            with self.assertRaises(HTTPError) as caught:
                urlopen(Request(f'http://127.0.0.1:{shared.server_port}/export/DEMO-0001', headers=hdr))
            self.assertEqual(caught.exception.code, 403)

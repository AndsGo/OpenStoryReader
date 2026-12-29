from access_helpers import click_manage, click_book_menu
from access_helpers import wait_until
from access_helpers import setup_parent
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

import pymupdf as fitz
from playwright.sync_api import sync_playwright, expect

from openstoryreader.http import create_server, DEMO
from openstoryreader.manage import manage
from openstoryreader.tools.ctc_align import _ctc_viterbi, _intro_text, normalize_for_ctc
from openstoryreader.tools.narration import align

SAMPLE = DEMO / 'books/DEMO-0002'


class Studio(unittest.TestCase):
    def test_ambiguous_and_anchored(self):
        text = [('a', 'Look at my red toy car.', 'pdf')]
        speech = 'look at my new toy car look at my blue toy car'.split()
        times = [i/3 for i in range(len(speech))]
        self.assertIsNone(align(text, speech, times, [])[0]['candidateSeconds'])
        text.append(('b', 'Look at my blue toy car.', 'ocr'))
        rows = align(text, speech, times, [2.21])
        self.assertEqual([r['candidateSeconds'] for r in rows], [0, 2.21])
        self.assertTrue(all(r['status']=='pending' for r in rows))

    def test_ctc_normalization_and_intro(self):
        vocab = {'<pad>': 0, '|': 4, 'O': 5, 'N': 6, 'E': 7, 'B': 8, 'D': 9}
        toks = normalize_for_ctc('1 bed.', vocab)
        self.assertEqual(toks, [5, 6, 7, 4, 8, 7, 9])
        intro = _intro_text({'level': 'aa'}, ['LEVELED BOOK AA Farm Animals Written by Cheryl Ryan www.readinga-z.com'])
        self.assertEqual(intro, 'Farm Animals Written by Cheryl Ryan')

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Requires numpy')
    def test_ctc_viterbi(self):
        import numpy as np
        vocab = {'<pad>': 0, '|': 4, 'O': 5, 'N': 6, 'E': 7, 'B': 8, 'D': 9}
        toks = normalize_for_ctc('1 bed.', vocab)
        emission = np.full((12, 10), -10.0, dtype=np.float32)
        for t in range(12):
            emission[t, 0] = -0.1
        for t, tid in [(2, 5), (3, 6), (4, 7), (5, 4), (7, 8), (8, 7), (9, 9)]:
            emission[t, tid] = -0.05
            emission[t, 0] = -5.0
        frames = _ctc_viterbi(emission, toks, blank_id=0)
        self.assertEqual(frames[0], 2)
        self.assertEqual(frames[4], 7)

    def test_anchor_alignment_parts(self):
        from openstoryreader.tools.anchor_align import align_words, clean_page_text, page_anchors, says_page
        # Extra narration before, between and after the printed pages is skipped.
        ref = 'the dog the pig the cow'.split()
        hyp = 'farm animals written by cheryl music the dogs the pig sound the cow connections writing and art'.split()
        matched = align_words(ref, hyp)
        self.assertEqual([hyp[matched[k]] for k in sorted(matched)], ['the', 'dogs', 'the', 'pig', 'the', 'cow'])
        times = [(i, i + 1) for i in range(len(hyp))]
        anchors = page_anchors([['the', 'dog'], ['the', 'pig'], ['the', 'cow']], matched, times, list(range(len(hyp))))
        self.assertEqual([a[0] for a in anchors], [6, 8, 11])
        # Verification: homophones pass, wrong pages, outros and silence fail.
        self.assertTrue(says_page(['bat', 'friends'], ['that', 'friends']))
        self.assertTrue(says_page(['the', 'fox'], ['music', 'the', 'fox', 'music']))
        self.assertTrue(says_page(['the', 'singing'], ['music', 'the', 'singing']))
        self.assertTrue(says_page(['eight', 'chairs'], ['eight', 'jeres']))
        self.assertTrue(says_page(['this', 'cupboard'], ['this', 'covered']))
        self.assertTrue(says_page(['the', 'ticket'], ['then', 'take', 'it']))
        self.assertFalse(says_page(['on', 'the', 'bike'], ['on', 'the', 'bye']))
        self.assertFalse(says_page(['the', 'cat'], ['the', 'bat']))
        self.assertFalse(says_page(['the', 'ostrich'], ['choose', 'your', 'favorite', 'animal', 'from', 'this', 'book']))
        self.assertFalse(says_page(['the', 'rabbit'], ['the', 'rabbit', 'connections', 'writing', 'and', 'art']))
        self.assertFalse(says_page(['bird', 'friends'], ['monkey', 'friends']))
        self.assertFalse(says_page(['the', 'food'], []))
        # Credits, footers and title lines are not page text.
        raw = 'This is small.\nThese Are Opposites • Level aa\nwww.readinga-z.com\nWritten by Katie'
        self.assertEqual(clean_page_text(raw, 'These Are Opposites', 'aa'), 'This is small.')

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Requires numpy')
    def test_star_viterbi_skips_unprinted_speech(self):
        import numpy as np
        from openstoryreader.tools.anchor_align import viterbi_star
        # Tokens: 0 blank, 1 'a', 2 'b', 3 'x' (unprinted narration).
        frames = [0, 3, 3, 3, 3, 0, 1, 1, 0, 3, 3, 3, 0, 2, 2, 0, 3, 3]
        emission = np.full((len(frames), 4), -8.0, dtype=np.float32)
        for t, token in enumerate(frames):
            emission[t, token] = -0.05
        spans = viterbi_star(emission, [[1], [2]], [(0, 17), (0, 17)], blank=0, star_penalty=1.0)
        self.assertEqual(spans, [(6, 7), (13, 14)])
        from openstoryreader.tools.anchor_align import relax_span
        pcm = np.zeros(16000 * 4, dtype=np.float32)
        pcm[int(1.0 * 16000):int(1.8 * 16000)] = 0.08  # vowel
        pcm[int(1.88 * 16000):int(1.98 * 16000)] = 0.03  # plosive release after 80ms stop closure
        s, e = relax_span(pcm, 1.08, 1.80, 0.2, 3.5)
        self.assertLessEqual(s, 0.94)
        self.assertGreaterEqual(e, 2.12)

    def test_pywhispercpp_transcribe_fallback(self):
        import types
        from unittest.mock import patch
        import numpy as np
        from openstoryreader.tools.narration import _PYWHISPER_MODELS, transcribe
        with TemporaryDirectory() as tmp:
            wav = Path(tmp) / 'clip.wav'
            import wave
            with wave.open(str(wav), 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(np.zeros(1600, dtype='<i2').tobytes())
            model = Path(tmp) / 'ggml-tiny.en.bin'
            model.write_bytes(b'lmgg')

            class FakeSeg:
                t0, t1, text = 0, 120, 'Her hug.'

            class FakeModel:
                def __init__(self, *a, **kw):
                    pass

                def transcribe(self, pcm, language='en'):
                    return [FakeSeg()]

            fake_mod = types.ModuleType('pywhispercpp')
            fake_sub = types.ModuleType('pywhispercpp.model')
            fake_sub.Model = FakeModel
            fake_mod.model = fake_sub
            _PYWHISPER_MODELS.clear()
            try:
                with patch.dict('sys.modules', {'pywhispercpp': fake_mod, 'pywhispercpp.model': fake_sub}), \
                     patch('openstoryreader.tools.narration.whisper_cli', return_value=None), \
                     patch('openstoryreader.tools.narration._ffmpeg_has_whisper', return_value=False), \
                     patch('importlib.util.find_spec', side_effect=lambda n: object() if n == 'pywhispercpp' else None):
                    spoken, times, _, backend = transcribe(wav, model, 'cpu')
                    self.assertEqual(spoken, ['her', 'hug'])
                    self.assertEqual(times, [0.0, 0.6])
                    self.assertEqual(backend, 'CPU (pywhispercpp)')
            finally:
                _PYWHISPER_MODELS.clear()

    def test_segment_alignment_skips_extra_narration(self):
        from openstoryreader.tools.segment_align import fill_gaps, match_pages, opening_score
        pages = [['the', 'dog'], ['the', 'pig'], ['the', 'cow']]
        # Intro narration, music, then the three pages, then an outro that is not printed in the book.
        heard = [['plains', 'animals'], ['written', 'by'], ['the', 'dogs'], ['music', 'the', 'pig', 'music'],
                 ['the', 'cow'], ['choose', 'your', 'favorite', 'animal']]
        self.assertGreater(opening_score(['the', 'pig'], heard[3]), 0.9)
        matched, _ = match_pages(pages, heard)
        self.assertEqual(matched, {0: 2, 1: 3, 2: 4})
        # A page the recognizer missed is recovered when the free segment count is exact.
        heard[2] = ['you']
        matched, _ = match_pages(pages, heard)
        self.assertEqual(sorted(matched), [1, 2])
        segments = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6)]
        filled = fill_gaps({0: 2, 2: 4}, 3, segments, {}, ['a', 'b', 'c'])
        self.assertEqual(filled, {0: 2, 1: 3, 2: 4})
        hinted = fill_gaps({1: 3, 2: 4}, 3, segments, {'a': 2.1}, ['a', 'b', 'c'])
        self.assertEqual(hinted[0], 2)

    def test_short_sentences_multi_burst_alignment(self):
        text = [('p1', 'The dog.', 'pdf'), ('p2', 'The pig.', 'pdf'), ('p3', 'The cow.', 'pdf')]
        speech = 'the dog the pig the cow'.split()
        # Simulated Whisper linear drift across one merged subtitle (7.2s .. 16.2s)
        times = [7.2, 8.7, 10.2, 11.7, 13.2, 14.7]
        starts = [10.09, 13.37, 16.37]
        rows = align(text, speech, times, starts)
        self.assertEqual([r['candidateSeconds'] for r in rows], starts)

    def test_guarded_publish(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root/'books'/SAMPLE.name
            shutil.copytree(SAMPLE, folder)
            timing = folder/'page-cues.json'
            before = timing.read_bytes()
            with create_server(root) as server:
                def send(action, **values):
                    return manage(server, action, dict(id=SAMPLE.name, generation=server.generation, **values), {})
                data = send('manual')
                rows = data['pages']
                def save(action):
                    return send(action, version=data['version'], edits=json.dumps(rows))
                with self.assertRaisesRegex(ValueError, '待复核'):
                    save('publish')
                rows[-1]['status'] = 'unresolved'
                for number in [0, 1000, -1]:
                    rows[1]['seconds'] = number
                    with self.assertRaises(ValueError):
                        save('publish')
                self.assertEqual(timing.read_bytes(), before)
                rows[1]['seconds'] = 2.22
                saved = save('save-review')
                with self.assertRaisesRegex(ValueError, '草稿已更新'):
                    save('publish')
                data = saved
                send('edit', title='New title', series='Updated', revision=server.books[SAMPLE.name]['revision'])
                data = save('publish')
                self.assertEqual(next((root/'reports').glob('*backup*')).read_bytes(), before)
                self.assertEqual(server.books[SAMPLE.name]['readingPages'][1][1], 2.22)
                timing.write_bytes(before)
                with self.assertRaisesRegex(ValueError, '不能覆盖'):
                    save('publish')
                self.assertEqual(timing.read_bytes(), before)

    def test_manual_browser(self):
        self.browser_flow(False)

    @unittest.skipUnless(os.getenv('OSR_TEST_MODEL'), 'Requires local Whisper, FFmpeg whisper and Windows OCR')
    def test_real_ocr_whisper(self):
        self.browser_flow(True)

    @unittest.skipUnless(os.getenv('OSR_TEST_GPU') and os.getenv('OSR_TEST_MODEL'), 'Requires GPU and Tesseract')
    def test_gpu_alignment(self):
        self.browser_flow(True, True)

    def browser_flow(self, real, gpu=False):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp)
            (root/'books').mkdir()
            pdf = SAMPLE/'book.pdf'
            if real:
                with fitz.open(pdf) as doc, fitz.open() as out:
                    for sheet in doc:
                        rect = sheet.rect
                        page = out.new_page(width=rect.width, height=rect.height)
                        page.insert_image(rect, stream=sheet.get_pixmap().tobytes())
                    pdf = root/'scan.pdf'
                    out.save(pdf)
            with create_server(root, config=root/'settings/library.json') as server, ExitStack() as cleanup:
                if gpu:
                    server.ocr, server.device = 'tesseract', 'gpu'
                if real:
                    server.model = Path(os.environ['OSR_TEST_MODEL'])
                Thread(target=server.serve_forever, daemon=True).start()
                cleanup.callback(server.shutdown)
                browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
                page = browser.new_page(locale='en-US')
                page.goto(f'http://127.0.0.1:{server.server_port}')
                setup_parent(page)
                click_manage(page, '#newBook')
                page.set_input_files('#files', [pdf, SAMPLE/'narration.mp3'])
                expect(page.locator('#summary')).to_contain_text('side by side 2')
                page.fill('#seriesInput', 'Birds')
                page.select_option('[name=audioSource]', 'synthetic')
                expect(page.locator('#preflight')).to_contain_text('OCR', timeout=30000)
                expect(page.locator('#summary')).to_contain_text('Alignment needs OCR' if real else 'No OCR needed')
                page.click('#makeBook')
                expect(page.locator('#studio')).to_be_visible()
                page.click('#generate' if real else '#manual')
                expect(page.locator('#workspace')).to_be_visible(timeout=90000)
                if real:
                    expect(page.locator('#opening')).to_contain_text('OCR-TESSERACT' if gpu else 'OCR')
                    expect(page.locator('#context')).to_contain_text('what can you see')
                expect(page.locator('#publish')).to_be_disabled()
                page.click('#later')
                page.click('#pendingPage')
                expect(page.locator('#jump')).to_have_value('2')
                page.select_option('#jump', index=0)
                page.click('#preview')
                wait_until(page, "() => document.querySelector('#track').currentTime > 0")
                for i, t in enumerate([0, 2.44, 4.78]):
                    if real:
                        self.assertAlmostEqual(float(page.input_value('#stamp')), t, delta=.12)
                    page.fill('#stamp', str(t))
                    if i == 1:
                        page.click('#plus')
                        page.click('#minus')
                    page.click('#confirmTime')
                page.click('#unread')
                expect(page.locator('#publish')).to_be_enabled()
                page.click('#saveDraft')
                expect(page.locator('#reviewNote')).to_contain_text('Draft saved')
                page.click('#exitReview')
                click_book_menu(page, '#align')
                expect(page.locator('#reviewNote')).to_contain_text('Confirmed 3')
                page.click('#publish')
                expect(page.locator('#status')).to_contain_text('Published 3')
                page.click('#listen')
                expect(page.locator('#counter')).to_have_text('2 / 4')
                expect(page.locator('#counter')).to_have_text('3 / 4')
                page.click('#next')
                expect(page.locator('#counter')).to_have_text('4 / 4')
                browser.close()
            with create_server(root) as again:
                pages = next(iter(again.books.values()))['readingPages']
                self.assertEqual([t for _,t in pages], [0,2.44,4.78,None])

    def test_batch_align(self):
        import json, time
        from unittest.mock import patch
        from openstoryreader.studio import batch_align
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'books/DEMO-0001'
            shutil.copytree(DEMO / 'books/DEMO-0001', folder)
            (folder / 'page-cues.json').unlink()
            with create_server(root, config=root / 'cfg.json') as server:
                fake_rows = [dict(route=r, textSource='pdf', opening='hi', candidateSeconds=0.5 * i,
                                  transcriptContext='hi', status='pending', seconds=None)
                             for i, (r, _) in enumerate(server.books['DEMO-0001']['readingPages'])]
                with patch('openstoryreader.studio.generate', return_value=fake_rows):
                    started = batch_align(server, 'batch-align', dict(ids=json.dumps(['DEMO-0001'])))
                    self.assertTrue(started['running'])
                    for _ in range(40):
                        st = batch_align(server, 'batch-align-status', {})
                        if not st['running']:
                            break
                        time.sleep(0.05)
                    self.assertFalse(st['running'])
                    self.assertEqual(st['ok'], ['DEMO-0001'])
                    self.assertTrue((root / 'reports/DEMO-0001-studio.json').is_file())
                    again = batch_align(server, 'batch-align', dict(ids=json.dumps(['DEMO-0001'])))
                    self.assertFalse(again['running'])
                    self.assertEqual(again['total'], 0)

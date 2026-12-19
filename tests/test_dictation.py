"""Word dictation, from local audio to private per-reader review."""
from contextlib import closing
from io import BytesIO
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright

from openstoryreader.http import create_server, DEMO
from openstoryreader.learning import sync
from openstoryreader.parent import parent
from openstoryreader.vocabulary import dictation_words, scenes


class Dictation(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.home/'learning.sqlite3'

    def test_extraction(self):
        words = ['Green', 'green', 'Copyright', 'TRAIN', 'qzxqzx', 'a', 'illustrated', 'book']
        self.assertEqual(dictation_words([[w] for w in words]), ['green', 'train', 'book'])
        self.assertEqual(dictation_words([['Photo'], ['Credits'], ['train']]), [])
        self.assertEqual(dictation_words([['train'], ['Written'], ['by'], ['Rose']]), ['train'])
        self.assertEqual(dictation_words([['circle']]), ['circle'])

    def test_upgrade_and_restore(self):
        def load():
            return sync(self.path, 'demo', dict(action='load', scope='demo'))['children']
        pid = load()[0]['id']
        def change(seq, action='dictation', **fields):
            sync(self.path, 'demo', dict(scope='demo', action=action, client='b'*32, seq=seq, **fields))
        change(1, 'word', id=pid, word='green', status='known')
        change(2, 'add', id='a'*32, name='Sam')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TABLE scenes')
            db.execute('DROP TABLE dictation')
        old = self.path.read_bytes()
        self.assertEqual(load()[0]['missed'], {})
        for seq, result in [(3,'missed'),(3,'missed'),(4,'hint')]:
            change(seq, id=pid, word='green', result=result)
        self.assertEqual(load()[0]['missed'], {'green':1})
        self.assertEqual(load()[1]['missed'], {})
        current = self.path.read_bytes()
        change(5, id=pid, word='green', result='correct')
        self.assertEqual(load()[0]['missed'], {})
        for word, result in [('green','invalid'),('not a word','correct')]:
            with self.assertRaises(ValueError):
                change(6, id=pid, word=word, result=result)
        for raw, missed in [(current,{'green':1}),(old,{})]:
            def upload(action, digest=''):
                return parent(self.path, 'demo', action, dict(digest=digest), dict(database=BytesIO(raw)))
            upload('restore', upload('preview')['digest'])
            self.assertEqual(load()[0]['missed'], missed)
            self.assertEqual(load()[0]['vocabulary'], {'green':1})

    def test_browser(self):
        server = self.enterContext(create_server(DEMO, config=self.home/'library.json'))
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        self.addCleanup(browser.close)
        base = f'http://127.0.0.1:{server.server_port}'
        p = browser.new_page(locale='en-US', viewport=dict(width=375,height=730),has_touch=True)
        p.set_default_timeout(8000)
        errors, sent = [], []
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:sent.append(r.url+(r.post_data or '')))
        p.goto(base)
        p.click('#openDictation')
        expect(p.locator('#dictStart')).to_be_disabled()
        p.click('#dictClose')
        p.select_option('#level',index=2)
        p.click('.book')
        p.click('#listen')
        p.click('#bookDictation')
        expect(p.locator('#dictSource')).to_have_value('page')
        p.select_option('#dictSource','book')
        expect(p.locator('#dictPool')).to_contain_text('Available items · 6')
        self.assertTrue(p.locator('#audio').evaluate('a=>a.paused'))
        p.select_option('#dictSource','page')
        expect(p.locator('#dictPool')).to_contain_text('Available items · 2')
        p.click('#dictStart')
        expect(p.locator('#sceneImage')).to_be_visible()
        expect(p.locator('#sceneMasks i')).to_have_count(1)
        target = 'what' if p.inner_text('#sceneLine').startswith('____') else 'see'
        with p.expect_response(lambda r:'/pronounce/' in r.url) as voice:
            p.get_by_text('Synthetic word',exact=True).click()
        self.assertTrue(voice.value.body().startswith(b'RIFF'))
        self.assertEqual(voice.value.url.split('/')[-1],target)
        expect(p.locator('#dictChoices button')).to_have_count(4)
        p.locator('#dictChoices').get_by_text(target,exact=True).tap()
        expect(p.locator('#dictFeedback')).to_contain_text('Correct')
        p.click('#dictNext')
        expect(p.locator('#dictNumber')).to_have_text('2 / 2')
        p.click('#dictClose')
        p.click('#next')
        p.click('[aria-label="Pronounce green"]')
        p.click('#saveWord')
        p.click('#closeWords')
        p.click('#back')
        expect(p.locator('#syncState')).to_have_text('Synced')
        p.click('#notebook')
        p.get_by_text('Practice saved words',exact=True).click()
        p.select_option('#dictMode','type')
        p.click('#dictStart')
        expect(p.locator('#sceneImage')).to_be_visible()
        expect(p.locator('#sceneInfo')).to_contain_text('Matching page')
        expect(p.locator('#sceneLine')).to_have_text('A ____ light.')
        p.click('#dictSlow')
        p.fill('#dictTyped','grenenprivate')
        p.press('#dictTyped','Enter')
        expect(p.locator('#dictFeedback')).not_to_contain_text('green')
        p.press('#dictTyped','Enter')
        expect(p.locator('#dictFeedback')).to_contain_text('green')
        p.click('#dictNext')
        expect(p.locator('#dictScore')).to_contain_text('0 / 1')
        p.click('#dictRetry')
        p.click('#dictHint')
        p.fill('#dictTyped','GREEN')
        p.click('#dictCheck')
        expect(p.locator('#dictFeedback')).to_contain_text('Correct with a hint')
        p.click('#dictClose')
        expect(p.locator('#syncState')).to_have_text('Synced')
        self.assertNotIn('grenenprivate', ''.join(sent))
        self.assertNotIn(b'grenenprivate',self.path.read_bytes())
        q = browser.new_page(locale='en-US', viewport=dict(width=320,height=640))
        q.goto(base)
        with q.expect_navigation():
            q.select_option('header .language','zh-CN')
        q.click('#openDictation')
        expect(q.locator('#dictTitle')).to_have_text('听写练习')
        expect(q.locator('#dictSource')).to_have_value('review')
        q.select_option('#dictMode','tiles')
        q.click('#dictStart')
        self.assertTrue(q.locator('#dictation').evaluate('el=>el.scrollWidth<=el.clientWidth'))
        expect(q.locator('#sceneImage')).to_be_visible()
        expect(q.locator('#sceneMasks i')).to_have_count(1)
        q.locator('#dictChoices button').first.click()
        q.click('#dictUndo')
        for letter in 'green':
            q.locator('#dictChoices button:enabled').filter(has_text=letter).first.click()
        q.click('#dictCheck')
        expect(q.locator('#dictFeedback')).to_contain_text('答对了')
        q.click('#dictNext')
        expect(q.locator('#dictScore')).to_contain_text('1 / 1')
        q.click('#dictClose')
        expect(q.locator('#syncState')).to_have_text('已同步')
        p.reload()
        p.click('#openDictation')
        p.select_option('#dictSource','review')
        expect(p.locator('#dictStart')).to_be_disabled()
        p.select_option('#dictSource','saved')
        p.click('#dictStart')
        p.click('#dictSkip')
        expect(p.locator('#dictFeedback')).to_contain_text('Correct spelling')
        p.click('#dictNext')
        expect(p.locator('#dictList')).to_have_text('green')
        p.click('#dictClose')
        expect(p.locator('#syncState')).to_have_text('Synced')
        p.evaluate("learning.logDictation('train','missed');learning.mark('unmatchedword','new')")
        expect(p.locator('#syncState')).to_have_text('Synced')
        p.reload()
        p.click('#openDictation')
        p.select_option('#dictSource','saved')
        expect(p.locator('#dictPool')).to_contain_text('Kept without a matching page · 1')
        self.assertTrue(p.evaluate("Object.hasOwn(learning.vocabulary(),'unmatchedword')"))
        p.select_option('#dictSource','review')
        p.select_option('#dictMode','type')
        p.click('#dictStart')
        expect(p.locator('#sceneImage')).to_be_visible()
        expect(p.locator('#sceneLine')).to_have_text('A ____ light.')
        p.fill('#dictTyped','green')
        p.click('#dictCheck')
        p.click('#dictNext')
        expect(p.locator('#sceneLine')).to_have_text('A red ____.')
        p.fill('#dictTyped','train')
        p.click('#dictCheck')
        p.click('#dictClose')
        expect(p.locator('#syncState')).to_have_text('Synced')
        p.reload()
        p.click('#openDictation')
        p.select_option('#dictSource','review')
        expect(p.locator('#dictPool')).to_have_text('Nothing to review yet.')
        self.assertEqual(errors, [])

    def test_scene_extraction(self):
        def extract(text):
            return scenes([[w,0,.4,.2,.1] for w in text.split()])['sentences']
        self.assertEqual(extract('The train has 3 wheels.'), [])
        self.assertEqual(extract('Without bees we'), [])
        self.assertEqual(extract('All rights reserved.'), [])
        repeat = extract('The dog runs. The dog runs.')
        self.assertEqual([s['start'] for s in repeat], [0,3])
        self.assertFalse(any(s['whole'] for s in repeat))
        self.assertTrue(extract('Pip sets sail.')[0]['whole'])

    def test_scene_restore(self):
        def load():
            return sync(self.path, 'demo', dict(scope='demo', action='load'))['children'][0]
        pid = load()['id']
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TABLE scenes')
        old = self.path.read_bytes()
        scene = ['DEMO-0001','page/1',0,'f'*16,'sail']

        def change(seq, result, row):
            sync(self.path, 'demo', dict(scope='demo', action='dictation', client='d'*32,
                                         seq=seq, id=pid, result=result, scene=row))
        change(1, 'hint', scene)
        current = self.path.read_bytes()
        change(2, 'correct', scene)
        self.assertEqual(load()['scenes'], [])
        with self.assertRaises(ValueError):
            change(3, 'missed', scene[:-1]+['private response'])
        for raw, pending in [(current,[tuple(scene)]),(old,[])]:
            def upload(action, digest=''):
                return parent(self.path, 'demo', action, dict(digest=digest), dict(database=BytesIO(raw)))
            upload('restore', upload('preview')['digest'])
            self.assertEqual(load()['scenes'], pending)

    def test_story_dictation(self):
        server = self.enterContext(create_server(DEMO, config=self.home/'library.json'))
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        self.addCleanup(browser.close)
        base = f'http://127.0.0.1:{server.server_port}'
        p = browser.new_page(locale='en-US', viewport=dict(width=375,height=760))
        p.set_default_timeout(9000)
        sent, errors = [], []
        p.on('request',lambda r:sent.append(r.url+(r.post_data or '')))
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(base)
        expect(p.locator('#sceneOpen')).to_have_count(0)
        expect(p.locator('#practice button').filter(has_text='Dictation')).to_have_count(1)
        p.select_option('#level',index=1)
        p.click('.book')
        p.click('#bookDictation')
        self.assertEqual(p.evaluate("""storyDictation.questions([
            {s:{targets:['bees','apples']}},{s:{targets:['bees','carrots']}}],false).map(x=>x.target)"""),
            ['apples','carrots'])
        self.assertTrue(p.evaluate("""storyDictation.compare('the red train','the train')"""))
        self.assertTrue(p.evaluate("""storyDictation.compare('train the','the train')"""))
        expect(p.locator('#dictTitle')).to_have_text('Dictation')
        p.select_option('#dictMode','sentence')
        p.click('#dictStart')
        expect(p.locator('#sceneMasks i')).to_have_count(3)
        expect(p.locator('#sceneLine')).to_be_hidden()
        expect(p.locator('#sceneInfo')).to_contain_text('Synthetic narration')
        self.assertTrue(p.locator('#dictation').evaluate('el=>el.scrollWidth<=el.clientWidth'))
        p.fill('#dictTyped','myprivateinput')
        p.press('#dictTyped','Enter')
        expect(p.locator('#dictFeedback')).to_contain_text('Check spelling')
        p.fill('#dictTyped','Pip sets')
        p.press('#dictTyped','Enter')
        expect(p.locator('#dictFeedback mark')).to_have_text('sail')
        expect(p.locator('#sceneLine')).to_have_text('Pip sets sail.')
        p.click('#dictClose')
        p.click('#back')
        expect(p.locator('#syncState')).to_have_text('Synced')
        self.assertNotIn('myprivateinput',''.join(sent))
        self.assertNotIn(b'myprivateinput',self.path.read_bytes())
        p.reload()
        p.click('#openDictation')
        expect(p.locator('#dictSource')).to_have_value('review')
        p.click('#dictStart')
        p.fill('#dictTyped','PIP  sets sail!')
        p.press('#dictTyped','Enter')
        expect(p.locator('#dictFeedback')).to_contain_text('Correct')
        p.click('#dictClose')
        expect(p.locator('#syncState')).to_have_text('Synced')
        p.reload()
        p.select_option('#level',index=2)
        p.click('.book')
        p.click('#bookDictation')
        p.select_option('#dictSource','review')
        expect(p.locator('#dictPool')).to_have_text('Nothing to review yet.')
        p.select_option('#dictSource','page')
        p.select_option('#dictMode','choose')
        p.click('#dictStart')
        expect(p.locator('#sceneImage')).to_be_visible()
        expect(p.locator('#sceneLine mark')).to_contain_text('____')
        expect(p.locator('#dictChoices button')).to_have_count(4)
        p.click('#dictSkip')
        p.click('#dictClose')
        p.click('#back')
        expect(p.locator('#syncState')).to_have_text('Synced')
        with p.expect_navigation():
            p.select_option('header .language','zh-CN')
        p.click('#openDictation')
        expect(p.locator('#dictTitle')).to_have_text('听写练习')
        p.select_option('#dictMode','tiles')
        p.click('#dictStart')
        word = p.locator('#dictChoices').inner_text().replace('\n','')
        target = 'what' if 'w' in word else 'see'
        for letter in target:
            p.locator('#dictChoices button:enabled').filter(has_text=letter).first.click()
        p.click('#dictCheck')
        expect(p.locator('#dictFeedback')).to_contain_text('答对了')
        self.assertEqual(errors, [])

    def test_page_audio_and_image_failure(self):
        server = self.enterContext(create_server(DEMO, config=self.home/'library.json'))
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        self.addCleanup(browser.close)
        p = browser.new_page(locale='en-US')
        p.set_default_timeout(8000)
        p.goto(f'http://127.0.0.1:{server.server_port}')
        p.select_option('#level',index=3)
        p.click('.book')
        p.click('#bookDictation')
        with p.expect_response(lambda r:'/sentence/' in r.url) as response:
            p.click('#dictStart')
        self.assertTrue(response.value.body().startswith(b'RIFF'))
        expect(p.locator('#sceneInfo')).to_contain_text('Synthetic narration')
        p.click('#dictClose')
        p.route('**/book/DEMO-0003/page/**', lambda route:route.abort())
        p.click('#bookDictation')
        p.click('#dictStart')
        expect(p.locator('#dictPool')).to_contain_text('Image unavailable')
        expect(p.locator('#dictInput')).to_be_hidden()
        p.click('#dictClose')
        # Known one-second pause between two sentences, then a track without gaps.
        cuts=p.evaluate("""async () => {
          const samples=new Float32Array(16000*5).fill(.1);
          samples.fill(0,16000*2,16000*3);
          const old=window.OfflineAudioContext;
          window.OfflineAudioContext=class {
            async decodeAudioData(){return {sampleRate:16000,getChannelData:()=>samples}}
          };
          const item={id:'one',audio:'/book/DEMO-0001/audio',clip:{from:0,to:5},n:0,
            data:{sentences:[{start:0,end:3},{start:3,end:6}],boxes:[]}};
          const first=await storyDictation.original(item);
          item.n=1;
          const last=await storyDictation.original(item);
          const word=await storyDictation.original({...item,target:'green'});
          samples.fill(.1);
          const whole=await storyDictation.original(item);
          window.OfflineAudioContext=old;
          return [first.to,last.from,whole,word];
        }""")
        self.assertAlmostEqual(cuts[0],2.5,delta=.03)
        self.assertEqual(cuts[0],cuts[1])
        self.assertEqual(cuts[2],{'from':0,'to':5})
        self.assertEqual(cuts[3],{'from':0,'to':5})

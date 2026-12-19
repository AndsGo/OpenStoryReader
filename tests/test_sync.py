from access_helpers import click_manage
from access_helpers import wait_until
from access_helpers import setup_parent
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright, expect
from openstoryreader.http import DEMO, create_server
from openstoryreader.learning import sync


def entry(page):
    return dict(route=f'page/{page}', page=page, total=3, seen=[f'page/{page}'],
                position=1.8, last=123, favorite=True, auto=True)


def verify_devices(local, shared, password):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        devices = []
        for size in [(1280,800),(390,844),(768,1024)]:
            context = browser.new_context(locale='en-US', viewport=dict(width=size[0],height=size[1]),
                                          http_credentials=dict(username='family',password=password))
            p = context.new_page()
            p.set_default_timeout(8000)
            p.goto(shared if devices else local)
            expect(p.locator('#level option')).to_have_count(4)
            devices.append(p)
        pc, phone, tablet = devices
        setup_parent(pc)
        legacy = dict(current=0, children=[dict(name='Mia',speed=.75,days=['Mon Dec 14 2026'],
                      listened=91,books={'DEMO-0001':entry(2)})])
        pc.evaluate("""async data=>{
          const lib=await (await fetch('/library')).json();
          localStorage.setItem('osr.learning.v1.'+lib.scope, JSON.stringify(data));
        }""",legacy)
        pc.reload()
        pc.once('dialog',lambda d:d.accept())
        pc.click('#migrate')
        expect(pc.locator('#profile option:checked')).to_have_text('Mia')
        click_manage(pc, '#profiles')
        with pc.expect_download() as saved:
            pc.click('#downloadLegacy')
        assert json.loads(saved.value.path().read_text())==legacy
        pc.click('#closeProfile')
        click_manage(pc, '#profiles')
        pc.once('dialog', lambda d:d.accept())
        pc.set_input_files('#legacyFile',saved.value.path())
        expect(pc.locator('#storageWarning')).to_contain_text('No duplicates added')
        expect(phone.locator('#profiles')).to_be_hidden()
        phone.click('#syncNow')
        expect(phone.locator('#profile option')).to_have_count(2)
        phone.select_option('#profile',label='Mia')
        phone.click('[data-view=favorites]')
        phone.click('.book')
        expect(phone.locator('#counter')).to_have_text('2 / 3')
        expect(phone.locator('#speed')).to_have_value('0.75')
        wait_until(phone, "() => Math.abs(document.querySelector('#audio').currentTime-1.8)<.12")
        phone.click('[aria-label="Pronounce wind"]')
        phone.click('#saveWord')
        phone.click('#closeWords')
        phone.click('#openPractice')
        phone.click('#finishPractice')
        phone.click('#favorite')
        phone.click('#next')
        phone.click('#back')
        expect(phone.locator('#syncState')).to_have_text('Synced')
        tablet.click('#syncNow')
        expect(tablet.locator('#profile option')).to_have_count(2)
        tablet.select_option('#profile',label='Mia')
        tablet.click('#notebook')
        expect(tablet.locator('#wordList')).to_contain_text('wind')
        tablet.click('#closeWords')
        tablet.click('[data-view=favorites]')
        expect(tablet.locator('.book')).to_have_count(0)
        tablet.click('[data-view=recent]')
        tablet.click('.book')
        expect(tablet.locator('#counter')).to_have_text('3 / 3')
        tablet.click('#back')
        tablet.click('#statsButton')
        expect(tablet.locator('#practiceTotal')).to_contain_text('1 total')
        tablet.click('#practiceTotal')
        expect(tablet.locator('#practiceHistory')).to_contain_text('Pip Sets Sail · Page 2 · 1 total')
        expect(tablet.locator('#metrics strong').nth(2)).to_have_text('2')
        expect(tablet.locator('#metrics strong').nth(3)).to_have_text('1 min 31 sec')
        pc.reload()
        expect(pc.locator('#profile option:checked')).to_have_text('Mia')
        pc.click('[data-view=recent]')
        expect(pc.locator('.book')).to_contain_text('3 / 3')
        browser.close()


class Sync(unittest.TestCase):
    def test_devices(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            password = secrets.token_urlsafe(20)
            urls = []
            config = Path(tmp)/'settings.json'
            for secret in [None,password]:
                server = stack.enter_context(create_server(DEMO, config=config, password=secret,bind='127.0.0.1'))
                Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                urls.append(f'http://127.0.0.1:{server.server_port}')
            for url, expected in zip(urls,[403,401]):
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(url+'/learning',data=b'{}'))
                self.assertEqual(error.exception.code,expected)
            verify_devices(*urls,password)
            with sqlite3.connect(server.database) as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(db.execute('SELECT COUNT(*) FROM imports').fetchone()[0],1)
            db.close()

    def test_conflict_and_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'learning.sqlite3'
            def send(scope='library',action='load',**fields):
                return sync(path,scope,dict(scope=scope,action=action,**fields))
            pid = send()['children'][0]['id']
            def update(seq, page, **kw):
                return send(action='read', id=pid, client='a'*32, seq=seq,
                            book='DEMO-0001', entry=entry(page), elapsed=3, days=['today'], **kw)
            a = update(1,1)
            b = update(2,3,base=a['last'])
            self.assertEqual(b,update(2,3,base=a['last']))
            self.assertTrue(update(3,2,base=a['last'])['stale'])
            current = send()['children'][0]
            self.assertEqual(current['listened'],9)
            self.assertEqual(current['books']['DEMO-0001']['page'],3)
            self.assertEqual(len(current['books']['DEMO-0001']['seen']),3)
            self.assertFalse(send('other')['children'][0]['books'])
            with self.assertRaises((ValueError, KeyError)):
                send(action='migrate', client='b'*32,seq=1,children=[current,{}])
            self.assertEqual(len(send()['children']),1)
            send(action='migrate',client='b'*32,seq=1,children=[current])
            self.assertEqual(send()['children'][1]['name'],'小读者 · 2')

from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from access_helpers import setup_parent
from openstoryreader.http import DEMO, create_portal, create_server


def verify_portal(admin, shared, password):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
        credentials = dict(username='family', password=password)
        pc = browser.new_page(locale='en-US', http_credentials=credentials)
        phone = browser.new_page(locale='en-US', http_credentials=credentials, viewport=dict(width=390, height=844))
        pc.set_default_timeout(8000)
        phone.set_default_timeout(8000)
        response = pc.goto(admin)
        assert '<section id="library" hidden>' in response.text()
        expect(pc.locator('#unlock')).to_be_visible()
        expect(pc.locator('#library')).to_be_hidden()
        assert pc.evaluate("""()=>fetch('/learning',{method:'POST',headers:{'X-Reader':'learning',
            'Content-Type':'application/json'},body:JSON.stringify({scope:state.scope,action:'load'})})
            .then(r=>r.status)""") == 403
        setup_parent(pc)
        expect(pc.locator('#mediaShelf')).to_be_hidden()
        for action in ('select','publish','preferences','import'):
            assert pc.evaluate("""a=>fetch('/'+a,{method:'POST',headers:{...permissions.headers(),
                'X-Reader':'manage'}}).then(r=>r.status)""",action) == 403
        pc.click('#profiles')
        pc.fill('#nickname','June')
        pc.click('#addProfile')
        expect(pc.locator('#syncState')).to_have_text('Synced')
        pc.click('#permissions')
        with pc.expect_response('**/access'):
            pc.check('#approval')
        phone.goto(shared)
        expect(phone.locator('#blocked')).to_be_visible()
        pc.click('#refreshDevices')
        with pc.expect_response('**/access'):
            pc.select_option('#devices select',label='Only June')
        pc.click('#closeAccess')
        phone.click('#retryAccess')
        expect(phone.locator('#profile option')).to_have_text(['June'])
        phone.locator('.book').first.click()
        phone.click('#back')
        expect(phone.locator('#syncState')).to_have_text('Synced')
        pc.click('#openPlan')

        def set_goal(n):
            pc.click('#goalSettings summary')
            pc.fill('[name=pages]',str(n))
            pc.click('#goalForm button')
            expect(pc.locator('#goalSettings form')).to_be_hidden()
            expect(pc.locator('#todayPlan')).to_contain_text(f'1 / {n} pages')

        set_goal(3)
        pc.click('#backupSettings summary')
        with pc.expect_download() as download:
            pc.click('#downloadDB')
        set_goal(8)
        pc.set_input_files('#dbFile',download.value.path())
        expect(pc.locator('#dbPreview')).to_contain_text('2 profiles')
        pc.on('dialog',lambda d:d.accept())
        with pc.expect_navigation():
            pc.click('#restoreDB')
        phone.reload()
        expect(phone.locator('#profile option')).to_have_text(['June'])
        phone.click('#openPlan')
        expect(phone.locator('#todayPlan')).to_contain_text('1 / 3 pages')
        expect(phone.locator('#backupSettings')).to_be_hidden()
        assert phone.evaluate("""()=>fetch('/backup',{method:'POST',headers:{'X-Reader':'manage'}})
            .then(r=>r.status)""") == 403
        with pc.expect_navigation():
            pc.click('#lock')
        expect(pc.locator('#unlock')).to_be_visible()
        expect(pc.locator('#unlock')).to_have_text('Unlock parent mode')
        expect(pc.locator('#library')).to_be_hidden()
        browser.close()


class Portal(unittest.TestCase):
    def test_parent_listener(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            password = 'portal-test-password'
            reader = stack.enter_context(create_server(DEMO, config=Path(tmp)/'library.json',
                                                        password=password, bind='127.0.0.1'))
            portal = stack.enter_context(create_portal(reader, 0))
            for server in (reader, portal):
                Thread(target=server.serve_forever,daemon=True).start()
                stack.callback(server.shutdown)
            admin = f'http://127.0.0.1:{portal.server_port}'
            with self.assertRaises(HTTPError) as caught:
                urlopen(admin)
            self.assertEqual(caught.exception.code,401)
            verify_portal(admin, f'http://127.0.0.1:{reader.server_port}', password)
            self.assertEqual(len(list((Path(tmp)/'backups').glob('*.sqlite3'))),1)

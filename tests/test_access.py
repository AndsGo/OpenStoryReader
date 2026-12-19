from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from access_helpers import setup_parent
from openstoryreader.access import access
from openstoryreader.http import DEMO, create_server


class Access(unittest.TestCase):
    def test_pin_and_expiry(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'learning.sqlite3'
            def call(action, secret='', **fields):
                return access(path, 'demo', False, {'X-Parent':secret}, dict(action=action, **fields))
            with patch('openstoryreader.access.time.time', return_value=100):
                # Optional PIN on local loopback; portal stays locked until PIN is set.
                self.assertEqual(call('status')['role'], 'parent')
                self.assertTrue(call('status')['setup'])
                self.assertEqual(access(path, 'demo', False, {}, dict(action='status'), portal=True)['role'], 'all')
                secret = call('setup', pin='123456')['secret']
                self.assertIn('error', call('setup', pin='111111'))
                self.assertEqual(call('status', secret)['role'], 'parent')
                new = call('change', pin='123456', newPin='234567')['secret']
                self.assertEqual(call('status', secret)['role'], 'all')
                for _ in range(5):
                    self.assertIn('error', call('unlock', pin='123456'))
                self.assertIn('error', call('unlock', pin='234567'))
            with patch('openstoryreader.access.time.time', return_value=701):
                self.assertEqual(call('status', new)['role'], 'all')
                self.assertIn('secret', call('unlock', pin='234567'))
            self.assertNotIn(b'234567', path.with_name('access.sqlite3').read_bytes())

    def test_child_and_devices(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            urls = []
            password = 'family-test-password'
            for auth in (None, password):
                server = stack.enter_context(create_server(DEMO, config=Path(tmp)/'library.json',
                                                           password=auth, bind='127.0.0.1'))
                Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                urls.append(f'http://127.0.0.1:{server.server_port}')
            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'))
            stack.callback(browser.close)
            pc = browser.new_page(locale='en-US')
            phone = browser.new_page(locale='en-US', http_credentials=dict(username='family', password=password))
            pc.set_default_timeout(7000)
            phone.set_default_timeout(7000)
            pc.goto(urls[0])
            setup_parent(pc)
            pc.click('#profiles')
            pc.fill('#nickname','Mia')
            pc.click('#addProfile')
            expect(pc.locator('#syncState')).to_have_text('Synced')
            ids = pc.evaluate('learning.readers().map(c=>c.id)')
            pc.click('#permissions')
            with pc.expect_response('**/access'):
                pc.check('#approval')
            phone.goto(urls[1])
            expect(phone.locator('#blocked')).to_be_visible()
            pc.click('#refreshDevices')
            with pc.expect_response('**/access'):
                pc.select_option('#devices select',ids[1])
            phone.click('#retryAccess')
            expect(phone.locator('#profile option')).to_have_text(['Mia'])
            def attempt(page, action, pid):
                return page.evaluate("""([action,id])=>fetch('/learning',{method:'POST',
                    headers:{...permissions.headers(),'X-Reader':'learning','Content-Type':'application/json'},
                    body:JSON.stringify({scope:state.scope,action,id})}).then(r=>r.status)""", [action,pid])
            self.assertEqual(attempt(phone,'read',ids[0]),403)
            self.assertEqual(attempt(phone,'word',ids[0]),403)
            self.assertEqual(attempt(phone,'practice',ids[0]),403)
            self.assertEqual(attempt(phone,'dictation',ids[0]),403)
            self.assertEqual(attempt(phone,'remove',ids[1]),403)
            phone.click('.book')
            phone.click('#back')
            expect(phone.locator('#syncState')).to_have_text('Synced')
            with pc.expect_response('**/access'):
                pc.select_option('#devices select','blocked')
            self.assertEqual(attempt(phone,'load',ids[1]),403)
            pc.click('#closeAccess')
            with pc.expect_navigation():
                pc.click('#lock')
            expect(pc.locator('#unlock')).to_have_text('Unlock parent mode')
            expect(pc.locator('#profiles')).to_be_hidden()
            for action in ('add','remove','rename','migrate'):
                self.assertEqual(attempt(pc,action,ids[0]),403)
            for action in ('goal','backup','restore','preview','preferences','select'):
                self.assertEqual(pc.evaluate("""a=>fetch('/'+a,{method:'POST',
                    headers:{'X-Reader':'manage'}}).then(r=>r.status)""",action),403)
            pc.click('#unlock')
            pc.fill('#pin','555555')
            pc.click('#submitPin')
            expect(pc.locator('#pinError')).to_contain_text('Incorrect')
            pc.fill('#pin','123456')
            pc.click('#submitPin')
            expect(pc.locator('#lock')).to_be_visible()

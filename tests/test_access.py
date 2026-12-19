from access_helpers import click_manage
from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright

from access_helpers import setup_parent
from openstoryreader.access import access
from openstoryreader.http import DEMO, create_server


class Access(unittest.TestCase):
    def test_local_and_shared_permissions(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'learning.sqlite3'
            self.assertEqual(access(path, 'demo', False, {}, dict(action='status'))['role'], 'parent')
            self.assertTrue(access(path, 'demo', False, {}, dict(action='recording', enabled=True))['recording'])
            self.assertFalse(access(path, 'demo', False, {}, dict(action='recording', enabled=False))['recording'])
            with self.assertRaises(PermissionError):
                access(path, 'demo', True, {}, dict(action='status'))
            with self.assertRaises(PermissionError):
                access(path, 'demo', True, {'X-Device': 'a' * 64}, dict(action='recording', enabled=True))
            device = access(path, 'demo', True, {'X-Device': 'a' * 64}, dict(action='status'))
            self.assertEqual(device['role'], 'all')
            self.assertEqual(len(device['code']), 10)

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
            click_manage(pc, '#profiles')
            pc.fill('#nickname', 'Mia')
            pc.click('#addProfile')
            expect(pc.locator('#syncState')).to_have_text('Synced')
            ids = pc.evaluate('learning.readers().map(c=>c.id)')
            click_manage(pc, '#permissions')
            with pc.expect_response('**/access'):
                pc.check('#approval')
            phone.goto(urls[1])
            expect(phone.locator('#blocked')).to_be_visible()
            pc.click('#refreshDevices')
            with pc.expect_response('**/access'):
                pc.select_option('#devices select', ids[1])
            phone.click('#retryAccess')
            expect(phone.locator('#profile option')).to_have_text(['Mia'])

            def attempt(page, action, pid):
                return page.evaluate("""([action,id])=>fetch('/learning',{method:'POST',
                    headers:{...permissions.headers(),'X-Reader':'learning','Content-Type':'application/json'},
                    body:JSON.stringify({scope:state.scope,action,id})}).then(r=>r.status)""", [action, pid])

            self.assertEqual(attempt(phone, 'read', ids[0]), 403)
            self.assertEqual(attempt(phone, 'word', ids[0]), 403)
            self.assertEqual(attempt(phone, 'practice', ids[0]), 403)
            self.assertEqual(attempt(phone, 'dictation', ids[0]), 403)
            self.assertEqual(attempt(phone, 'remove', ids[1]), 403)
            phone.click('.book')
            phone.click('#back')
            expect(phone.locator('#syncState')).to_have_text('Synced')
            with pc.expect_response('**/access'):
                pc.select_option('#devices select', 'blocked')
            self.assertEqual(attempt(phone, 'load', ids[1]), 403)
            pc.click('#closeAccess')

from access_helpers import auth_headers, click_manage, setup_parent
"""Exercise the authenticated TLS reader without installing a test CA on the host."""
import base64
from contextlib import ExitStack, redirect_stdout
from hashlib import sha256
from http.client import HTTPSConnection
from io import StringIO
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from playwright.sync_api import expect, sync_playwright

from access_helpers import setup_parent, wait_until
from openstoryreader.http import DEMO, create_portal, create_server, library_scope
from openstoryreader.lan_cert import issue


class HTTPS(unittest.TestCase):
    def setUp(self):
        self.stack = self.enterContext(ExitStack())
        home = Path(self.stack.enter_context(TemporaryDirectory()))
        self.folder = home/'tls'
        self.address = '192.168.17.21'
        self.password = secrets.token_urlsafe(24)
        with redirect_stdout(StringIO()):
            issue(self.address, self.folder)
        self.cert = self.folder/'reader.pem'
        self.key = self.folder/'reader.key'
        self.ca = self.folder/'home-ca.crt'
        self.reader = self.stack.enter_context(create_server(DEMO, config=home/'library.json',
            password=self.password, bind='127.0.0.1', cert=self.cert, key=self.key))
        self.portal = self.stack.enter_context(create_portal(self.reader, 0))
        for server in (self.reader, self.portal):
            Thread(target=server.serve_forever, daemon=True).start()
            self.stack.callback(server.shutdown)

    def test_certificate(self):
        with self.assertRaises(FileExistsError):
            issue(self.address, self.folder)
        with self.assertRaises(ValueError):
            issue('0.0.0.0', self.folder/'invalid')
        self.assertEqual(set(p.name for p in self.folder.iterdir()), {'reader.pem','reader.key','home-ca.crt'})
        with self.assertRaises(ValueError):
            create_server(DEMO, password=self.password, cert=self.cert)
        with self.assertRaises(ssl.SSLError):
            create_server(DEMO, password=self.password, cert=self.ca, key=self.key)
        context = ssl.create_default_context(cafile=str(self.ca))
        target = self.reader.server_address
        for ctx, host in ((context, '192.168.17.22'), (ssl.create_default_context(), self.address)):
            with socket.create_connection(target, timeout=4) as conn:
                with self.assertRaises(ssl.SSLCertVerificationError):
                    ctx.wrap_socket(conn, server_hostname=host)
        with socket.create_connection(target, timeout=4) as sock:
            with context.wrap_socket(sock, server_hostname=self.address) as stream:
                self.assertIn(stream.version(), ('TLSv1.2','TLSv1.3'))
                request = HTTPSConnection(self.address, target[1], context=context)
                request.sock = stream
                request.request('GET', '/')
                self.assertEqual(request.getresponse().status, 401)
        for origin, expected in [('http',403), ('https',200)]:
            with socket.create_connection(target, timeout=4) as sock:
                with context.wrap_socket(sock, server_hostname=self.address) as stream:
                    request = HTTPSConnection(self.address, target[1], context=context)
                    request.sock = stream
                    headers = {'Authorization':'Basic '+base64.b64encode(('family:'+self.password).encode()).decode(),
                               'X-Reader':'access', 'X-Device':'a'*64, 'X-Forwarded-Proto':'http',
                               'Origin':f'{origin}://{self.address}:{target[1]}'}
                    request.request('POST','/access',json.dumps(dict(scope=library_scope(self.reader))),headers)
                    self.assertEqual(request.getresponse().status, expected)

    def test_mobile_recording(self):
        # Pin only this ephemeral server key in this browser. Chain and IP are tested above.
        server = x509.load_pem_x509_certificate(self.cert.read_bytes())
        der = server.public_key().public_bytes(serialization.Encoding.DER,
                                                serialization.PublicFormat.SubjectPublicKeyInfo)
        pin = base64.b64encode(sha256(der).digest()).decode()
        pw = self.stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel=os.getenv('OSR_BROWSER'), args=[
            '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
            '--ignore-certificate-errors-spki-list='+pin, '--no-proxy-server',
            '--host-resolver-rules=MAP '+self.address+' 127.0.0.1'])
        self.stack.callback(browser.close)
        hdrs = auth_headers(self.password)
        parent = browser.new_page(locale='en-US', extra_http_headers=hdrs)
        parent.goto(f'http://127.0.0.1:{self.portal.server_port}')
        setup_parent(parent)
        click_manage(parent, '#permissions')
        with parent.expect_response(lambda r:r.url.endswith('/access') and '"recording"' in (r.request.post_data or '')):
            parent.check('#allowRecording')
        for i, (width,height) in enumerate(((390,844),(768,1024)),1):
            page = browser.new_page(locale='en-US', extra_http_headers=hdrs, is_mobile=True, has_touch=True,
                                    viewport=dict(width=width,height=height))
            page.set_default_timeout(10000)
            posts, errors = [], []
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:posts.append(r) if r.method=='POST' else None)
            page.add_init_script("""const Original=Audio;
                window.players=[];
                window.Audio=class extends Original {constructor(){super();players.push(this)}};""")
            page.goto(f'https://{self.address}:{self.reader.server_port}')
            self.assertTrue(page.evaluate('window.isSecureContext'))
            expect(page.locator('#family')).to_be_visible()
            page.select_option('#level',index=2)
            page.locator('.book').tap()
            page.tap('#openPractice')
            expect(page.locator('#recordHint')).to_contain_text('HTTPS')
            expect(page.locator('#practiceCount')).to_have_text(f'Completed {i-1} total')
            page.tap('#record')
            expect(page.locator('#record')).to_have_text('Stop recording')
            page.wait_for_timeout(900)
            page.tap('#record')
            page.tap('#replay')
            wait_until(page, "()=>players.some(a=>a.src.startsWith('blob:') && a.currentTime>0)")
            page.tap('#compare')
            wait_until(page, "()=>players.some(a=>a.src.startsWith('https:') && !a.paused && a.currentTime>0)")
            wait_until(page, "()=>players.some(a=>a.src.startsWith('blob:') && !a.paused && a.currentTime>0)")
            page.tap('#finishPractice')
            self.assertFalse(page.evaluate("players.some(a=>a.src.startsWith('blob:'))"))
            page.tap('#back')
            expect(page.locator('#syncState')).to_have_text('Synced')
            for request in posts:
                self.assertTrue(request.url.startswith('https:') and request.url.endswith(('/learning','/access')))
                self.assertIsInstance(json.loads(request.post_data),dict)
            self.assertFalse(errors,errors)
            page.close()

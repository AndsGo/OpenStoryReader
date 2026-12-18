from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import base64
import getpass
import hmac
import hashlib
import ipaddress
import os
import sqlite3
import ssl
import socket
import sys
import webbrowser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from threading import Lock, Thread
from uuid import uuid4

from werkzeug.formparser import parse_form_data
from werkzeug.exceptions import HTTPException

from .manage import manage
from .learning import sync
from .access import access
from .parent import parent
from .environment import initialize
from .reading_pages import render_book_page
from .vocabulary import meaning, dictation_words, scenes
from .voice import pronounce
from .book_packages import PACKAGE_ID, discover_packages

STATIC = Path(__file__).resolve().parent / "static"
DEMO = STATIC.parent / "examples"


def catalog(books):
    for book in books.values():
        pages = book['readingPages']
        yield {'levelSet': 'level' in book['_manifest']} | {key: book.get(key) for key in (
            'revision', 'id', 'title', 'series', 'level', 'pdfPages', 'audioDurationSeconds', 'audioSource'
        )} | dict(hasAudio=bool(book['audio']), hasReadingCues=any(t is not None for _, t in pages),
                 coverPage=pages[0][0], syntheticPages=book.get('syntheticPages', []), cues=None)


def media(book, key):
    folder = book['folder'].resolve()
    if not book[key]:
        raise FileNotFoundError(key)
    path = (folder / book[key]).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise FileNotFoundError(path)
    return path


def library_scope(server):
    identity = 'demo' if server.root == DEMO else os.getenv('OSR_LIBRARY_ID') or str(server.root)
    return hashlib.sha256(identity.encode()).hexdigest()[:24]


class ReaderServer(ThreadingHTTPServer):
    tls = None

    def get_request(self):
        connection, address = super().get_request()
        if self.tls:
            # Defer negotiation to the worker so slow clients cannot block accept().
            connection = self.tls.wrap_socket(connection, server_side=True, do_handshake_on_connect=False)
        return connection, address


class Reader(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Default request and error logs include device addresses and reading history.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(60)

    def handle(self):
        if self.server.tls:
            try:
                self.connection.settimeout(10)
                self.connection.do_handshake()
            except OSError:
                return
            self.connection.settimeout(60)
        super().handle()

    def end_headers(self):
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "media-src 'self' blob:; img-src 'self' data: blob:; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'self'")
        self.send_header('Referrer-Policy', 'no-referrer')
        microphone = '()' if self.server.portal else '(self)'
        self.send_header('Permissions-Policy', f'camera=(), microphone={microphone}, geolocation=()')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        super().end_headers()

    def same_origin(self):
        scheme = 'https' if self.server.tls else 'http'
        host = self.headers.get('Host')
        return host and self.headers.get('Origin') == f'{scheme}://{host}'

    def authorized(self):
        if self.server.portal and not re.fullmatch(r'(localhost|127\.0\.0\.1)(:[0-9]+)?', self.headers.get('Host', '')):
            self.send_error(403)
            return False
        if self.server.auth is None:
            if self.headers.get('Host') in {f'{h}:{self.server.server_port}' for h in ('localhost','127.0.0.1')}:
                return True
            self.send_error(403)
            return False
        client = ipaddress.ip_address(self.client_address[0])
        if not (client.is_private or client.is_loopback):
            self.send_error(403)
            return False
        if hmac.compare_digest(self.headers.get('Authorization', '').encode(), self.server.auth):
            return True
        self.send_response(401)
        self.send_header('WWW-Authenticate', 'Basic realm="OpenStoryReader", charset="UTF-8"')
        self.send_header('Content-Length', '0')
        self.end_headers()
        return False

    def send_bytes(self, data, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reply(self, data):
        self.send_bytes(json.dumps(data).encode(), 'application/json')

    def rights(self, data=None):
        return access(self.server.database, library_scope(self.server), self.server.shared,
                      self.headers, data)

    def permissions(self):
        if not self.authorized():
            return
        if not self.same_origin() or self.headers.get('X-Reader') != 'access':
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2048:
                return self.send_error(400)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                return self.send_error(400)
            with self.server.lock:
                if data.get('scope') != library_scope(self.server):
                    return self.send_error(409)
                result = self.rights(data)
        except PermissionError:
            return self.send_error(403)
        except (ValueError, TypeError, KeyError, RecursionError):
            return self.send_error(400)
        except (OSError, sqlite3.Error):
            return self.send_error(503)
        self.reply(result)

    def learning(self):
        if not self.authorized():
            return
        if (not self.same_origin()
                or self.headers.get('X-Reader') != 'learning'
                or self.headers.get_content_type() != 'application/json'):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 12*1024**2:
                return self.send_error(413)
            data = json.loads(self.rfile.read(size))
            with self.server.lock:
                scope = library_scope(self.server)
                if not isinstance(data, dict) or data.get('scope') != scope:
                    return self.send_error(409)
                role = self.rights()['role']
                if self.server.portal and role != 'parent':
                    return self.send_error(403)
                if role == 'blocked' or (role != 'parent' and data.get('action') not in ('read', 'load', 'word', 'practice', 'dictation')):
                    return self.send_error(403)
                limited = role not in ('parent', 'all')
                if limited and data.get('action') in ('read', 'word', 'practice', 'dictation') and data.get('id') != role:
                    return self.send_error(403)
                if data.get('role') != role:
                    data.pop('revision', None)
                result = sync(self.server.database, scope, data)
                if data.get('action') == 'load':
                    result['role'] = role
                    if limited and 'children' in result:
                        result['children'] = [c for c in result['children'] if c['id'] == role]
                        if not result['children']:
                            return self.send_error(403)
        except PermissionError:
            return self.send_error(403)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return self.send_error(400)
        except (sqlite3.Error, OSError):
            return self.send_error(503)
        self.reply(result)

    def do_POST(self):
        if self.path == '/access':
            return self.permissions()
        if self.path == '/learning':
            return self.learning()
        if self.server.shared:
            return self.send_error(403)
        if not self.authorized():
            return
        action = self.path.lstrip('/')
        learning_action = action in ('goal', 'backup', 'preview', 'restore')
        if self.server.portal and not learning_action:
            return self.send_error(403)
        if not self.same_origin() or self.headers.get('X-Reader') != 'manage':
            return self.send_error(403)
        try:
            if self.rights()['role'] != 'parent':
                return self.send_error(403)
            env = {'wsgi.input': self.rfile, 'REQUEST_METHOD': 'POST',
                   'CONTENT_LENGTH': self.headers.get('Content-Length', '0'),
                   'CONTENT_TYPE': self.headers.get('Content-Type', '')}
            _, form, files = parse_form_data(env, max_content_length=512*1024**2,
                                              max_form_memory_size=1024**2, max_form_parts=20)
            try:
                with self.server.lock:
                    if self.rights()['role'] != 'parent':
                        return self.send_error(403)
                    if learning_action:
                        if form.get('generation') != self.server.generation:
                            raise ValueError('书库已切换，请刷新网页。')
                        response = parent(self.server.database, library_scope(self.server), action, form, files)
                    else:
                        response = manage(self.server, action, form, files)
            finally:
                for _, file in files.items(multi=True):
                    file.close()
        except HTTPException:
            response = dict(error='上传过大或格式错误，单次请求上限 512 MiB。')
        except (sqlite3.Error, ValueError, RuntimeError, OSError, KeyError, TypeError, RecursionError) as exc:
            response = dict(error=str(exc) or '请检查文件格式和目录权限。')
        self.reply(response)

    def do_GET(self):
        if not self.authorized():
            return
        path = urlsplit(self.path).path
        if path == '/':
            html = (STATIC / 'index.html').read_text('utf8')
            if self.server.portal:
                html = html.replace('<section id="library">', '<section id="library" hidden>')
            if not (STATIC.parent / 'release/source.zip').is_file():
                html = html.replace('<a href="/source.zip" download>下载项目源码</a> · ', '')
            return self.send_bytes(html.encode(), 'text/html; charset=utf-8')
        if path == '/library':
            with self.server.lock:
                root = self.server.root
                scope = library_scope(self.server)
                if self.server.shared:
                    return self.reply(dict(setup=False, demo=True, readOnly=True, name='家庭书库', scope=scope))
                return self.reply(dict(setup=self.server.setup, portal=self.server.portal, demo=root == DEMO, scope=scope,
                                       name=root.name, generation=self.server.generation))
        if path in ('/license', '/privacy', '/security', '/notices', '/source.zip'):
            name = {'/security':'SECURITY.md', '/notices':'NOTICE.md', '/license':'LICENSE', '/privacy':'PRIVACY.md', '/source.zip':'source.zip'}[path]
            file = STATIC.parent / 'release' / name
            if not file.is_file() and name != 'source.zip':
                file = STATIC.parents[2] / name
            if not file.is_file():
                return self.send_error(404)
            mime = 'application/zip' if name == 'source.zip' else 'text/plain; charset=utf-8'
            return self.send_bytes(file.read_bytes(), mime)
        if path == '/icon.svg':
            return self.send_bytes((STATIC / 'icon.svg').read_bytes(), 'image/svg+xml')
        if path in ('/scene.js', '/dictation.js', '/language.js', '/story.js', '/practice.js', '/words.js', '/reader.js', '/start.js', '/studio.js', '/learning.js', '/plan.js', '/access.js'):
            return self.send_bytes((STATIC / path[1:]).read_bytes(), 'text/javascript; charset=utf-8')
        if self.server.portal:
            return self.send_error(403)
        lookup = re.fullmatch(r"/meaning/([a-z']{1,48})", path)
        speech = re.fullmatch(r"/pronounce/([a-z']{1,48})", path)
        if speech:
            try:
                return self.send_bytes(pronounce(speech[1]), 'audio/wav')
            except (ImportError, OSError, ValueError):
                return self.send_error(503)
        if lookup:
            return self.reply(meaning(lookup[1]))
        if path == '/catalog':
            with self.server.lock:
                public = list(catalog(self.server.books))
            return self.send_bytes(json.dumps(public, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')
        match = re.fullmatch(rf'/book/({PACKAGE_ID})/(audio|reading-pages|(?:(?:words|scan|dictation|scene|sentence/[0-9]{{1,3}})/)?page/(\d+)(?:/([01]))?)', path)
        book = self.server.books.get(match[1]) if match else None
        if not book:
            return self.send_error(404)
        try:
            if match[2] == 'reading-pages':
                return self.send_bytes(json.dumps(book['readingPages']).encode(), 'application/json')
            if match[3]:
                page = int(match[3])
                if not 1 <= page <= book['pdfPages']:
                    return self.send_error(404)
                part = int(match[4]) if match[4] is not None else None
                if match[2].startswith(('scene/', 'sentence/')):
                    data = scenes(render_book_page(book, media(book, 'pdf'), page, part, lookup='scene'))
                    if match[2].startswith('scene/'):
                        return self.reply(data)
                    try:
                        sentence = data['sentences'][int(match[2].split('/')[1])]
                    except IndexError:
                        return self.send_error(404)
                    try:
                        return self.send_bytes(pronounce(sentence['text']), 'audio/wav')
                    except (ImportError, OSError, ValueError):
                        return self.send_error(503)
                if match[2].startswith('dictation/'):
                    boxes = render_book_page(book, media(book, 'pdf'), page, part, lookup='scan')
                    return self.reply(dictation_words(boxes))
                if match[2].startswith(('words/', 'scan/')):
                    return self.reply(render_book_page(book, media(book, 'pdf'), page, part, lookup=match[2].split("/")[0]))
                return self.send_bytes(render_book_page(book, media(book, 'pdf'), page, part), 'image/jpeg')
            return self.serve_audio(media(book, 'audio'))
        except FileNotFoundError:
            return self.send_error(404)
        except ConnectionError:
            pass

    def serve_audio(self, path):
        size = path.stat().st_size
        start, end = 0, size - 1
        header = self.headers.get('Range')
        if header:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', header)
            if match and match[1]:
                start = int(match[1])
                end = min(end, int(match[2])) if match[2] else end
            elif match and match[2]:
                start = max(0, size - int(match[2]))
            else:
                start = size
            if not 0 <= start <= end:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.end_headers()
                return
        self.send_response(206 if header else 200)
        self.send_header('Content-Type', 'audio/mpeg')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1))
        if header:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        with path.open('rb') as file:
            file.seek(start)
            remaining = end - start + 1
            while remaining:
                block = file.read(min(65536, remaining))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)


def create_server(root=None, port=0, config=None, password=None, bind=None, cert=None, key=None):
    tls = None
    if cert or key:
        if not (password and cert and key):
            raise ValueError('HTTPS requires --share, --tls-cert and --tls-key together')
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(cert, key, password=lambda: b'')
    if password is not None and len(password.strip()) < 12:
        raise ValueError('家庭密码至少需要 12 个字符。')
    config = config or Path.home() / '.openstoryreader' / 'library.json'
    if root is None and config.is_file():
        try:
            saved = Path(json.loads(config.read_text(encoding='utf-8')))
            if (saved / 'books').is_dir():
                root = saved
        except (ValueError, TypeError, OSError):
            pass
    setup = root is None
    root = (root or DEMO).resolve()
    books = {book['id']: book for book in discover_packages(root.resolve())}
    address = (bind or '0.0.0.0') if password else '127.0.0.1'
    server = ReaderServer((address, port), Reader)
    server.tls = tls
    server.auth = b'Basic ' + base64.b64encode(('family:' + password).encode()) if password else None
    server.shared = password is not None
    server.portal = False
    server.job = {}
    server.lock = Lock()
    server.config = config
    server.database = config.with_name("learning.sqlite3")
    initialize(server)
    server.setup = setup
    server.generation = uuid4().hex
    server.root = root
    server.demo = DEMO
    server.books = books
    return server


def create_portal(reader, port):
    """The container publishes this listener only on the host loopback interface."""
    if not reader.shared:
        raise ValueError('Parent portal requires an authenticated family reader')
    portal = ReaderServer((reader.server_address[0], port), Reader)
    portal.portal = True
    portal.shared = False
    portal.setup = False
    portal.auth = reader.auth
    portal.root = reader.root
    portal.lock = reader.lock
    portal.database = reader.database
    portal.generation = uuid4().hex
    return portal


def main():
    parser = argparse.ArgumentParser(description='OpenStoryReader')
    parser.add_argument('--root', type=Path, help='Library containing books/')
    parser.add_argument('--model', type=Path, help='Local Whisper GGML model')
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--parent-port', type=int, help='Docker parent portal, publish on host loopback only')
    parser.add_argument('--share', action='store_true', help='Shared learning, read-only books, login as family')
    parser.add_argument('--tls-cert', type=Path, help='Family HTTPS certificate chain (PEM)')
    parser.add_argument('--tls-key', type=Path, help='Family HTTPS private key (PEM)')
    parser.add_argument('--password-file', type=Path, help='UTF-8 file for --share')
    parser.add_argument('--no-browser', action='store_true', help='Do not open the bundled browser shortcut')
    args = parser.parse_args()
    password = None
    if (args.tls_cert or args.tls_key) and not (args.share and args.tls_cert and args.tls_key):
        parser.error('Use --share with both --tls-cert and --tls-key')
    if args.parent_port is not None and (not args.share or not 1 <= args.parent_port <= 65535
                                         or args.parent_port == args.port):
        parser.error('--parent-port requires --share and a separate TCP port')
    if args.password_file and not args.share:
        parser.error('--password-file requires --share')
    if args.share:
        if not args.root:
            parser.error('--share requires an explicit --root')
        if args.password_file:
            password = args.password_file.read_text(encoding='utf-8-sig').rstrip('\r\n')
        else:
            password = os.getenv('OSR_PASSWORD')
            if not password and sys.stdin.isatty():
                password = getpass.getpass('Family password (12+ characters): ')
        if not password or len(password.strip()) < 12 or '\n' in password or '\r' in password:
            parser.error('Use one password of at least 12 characters')
    if args.root and not (args.root / 'books').is_dir():
        parser.error('Library must contain books/')
    try:
        reader = create_server(args.root, args.port, password=password, cert=args.tls_cert, key=args.tls_key)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with reader as server:
        if os.getenv('OSR_DATA_DIR'):
            server.database = Path(os.environ['OSR_DATA_DIR']).resolve() / 'learning.sqlite3'
        if args.model:
            server.model = server.override = args.model.resolve()
        scheme = 'https' if server.tls else 'http'
        url = f'{scheme}://127.0.0.1:{server.server_port}'
        if server.tls:
            print(f'HTTPS only · port {server.server_port} · use the address on your certificate', flush=True)
        else:
            print(f'{url} ({len(server.books)} books)', flush=True)
        if args.share:
            if not server.tls:
                print('HTTP is unencrypted. For LAN recording use --tls-cert and --tls-key.', flush=True)
            print('Books read-only, learning sync enabled. Login: family. Trusted networks only.', flush=True)
            try:
                for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                    addr = ipaddress.ip_address(ip)
                    if addr.is_private and not addr.is_loopback:
                        print(f'LAN: {scheme}://{ip}:{server.server_port}', flush=True)
            except OSError:
                pass
        elif getattr(sys, 'frozen', False) and not args.no_browser:
            webbrowser.open(url)
        if args.parent_port:
            with create_portal(server, args.parent_port) as portal:
                Thread(target=portal.serve_forever, daemon=True).start()
                try:
                    server.serve_forever()
                finally:
                    portal.shutdown()
        else:
            server.serve_forever()

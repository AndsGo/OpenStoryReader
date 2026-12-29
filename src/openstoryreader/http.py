from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import base64
import getpass
import hmac
import hashlib
from importlib.metadata import PackageNotFoundError, version as pkg_version
from io import BytesIO
import ipaddress
import os
import secrets
import shutil
import sqlite3
import ssl
import socket
import sys
from tempfile import SpooledTemporaryFile
import webbrowser
import json
from pathlib import Path
import re
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request as UrlRequest, urlopen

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
from .vocabulary import lookup as lookup_word, meaning, dictation_words, scenes
from .voice import KOKORO_VOICES, pronounce
from .book_packages import PACKAGE_ID, discover_packages, set_cache
from .qr import to_svg as qr_svg
from .tools.pack import export_books
from .tray import start_tray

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
    share_server = None
    share_password = None
    share_tls = False
    cookie_secret = None
    pair_tokens = None

    def get_request(self):
        connection, address = super().get_request()
        if self.tls:
            # Defer negotiation to the worker so slow clients cannot block accept().
            connection = self.tls.wrap_socket(connection, server_side=True, do_handshake_on_connect=False)
        return connection, address

    def server_close(self):
        stop_share(self)
        super().server_close()


def _cookie_value(server):
    if not (server.auth and server.cookie_secret):
        return None
    return hmac.new(server.cookie_secret.encode(), server.auth, 'sha256').hexdigest()


def _make_pair_token(server, ttl=600):
    now = time.monotonic()
    tokens = server.pair_tokens
    for k in [k for k, exp in tokens.items() if exp <= now]:
        tokens.pop(k, None)
    for k, exp in tokens.items():
        if exp - now > 120:
            return k
    tok = secrets.token_urlsafe(24)
    tokens[tok] = now + ttl
    return tok


def lan_addresses():
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('10.255.255.255', 1))
            primary = probe.getsockname()[0]
            addr = ipaddress.ip_address(primary)
            if addr.is_private and not addr.is_loopback:
                found.append(primary)
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            addr = ipaddress.ip_address(ip)
            if addr.is_private and not addr.is_loopback and ip not in found:
                found.append(ip)
    except OSError:
        pass
    return found


def share_status(server):
    sub = server.share_server
    if not sub:
        tls_dir = server.config.parent / 'tls'
        has_tls = (tls_dir / 'reader.pem').is_file() and (tls_dir / 'reader.key').is_file()
        return dict(active=False, hasTls=has_tls)
    scheme = 'https' if server.share_tls else 'http'
    port = sub.server_port
    ips = lan_addresses()
    urls = [f'{scheme}://{ip}:{port}/' for ip in ips] or [f'{scheme}://127.0.0.1:{port}/']
    token = _make_pair_token(sub)
    return dict(
        active=True,
        port=port,
        tls=server.share_tls,
        username='family',
        password=server.share_password,
        urls=urls,
        pairUrls={u: f'{u}pair/{token}' for u in urls},
        qrs={u: qr_svg(f'{u}pair/{token}') for u in urls},
    )


def start_share(server, form):
    if server.share_server:
        return share_status(server)
    raw = (form.get('password') or '').strip()
    if raw:
        if len(raw) < 12 or '\n' in raw or '\r' in raw:
            raise ValueError('家庭密码至少需要 12 个字符。')
        password = raw
    else:
        password = secrets.token_urlsafe(9)
    tls_dir = server.config.parent / 'tls'
    cert = tls_dir / 'reader.pem' if (tls_dir / 'reader.pem').is_file() else None
    key = tls_dir / 'reader.key' if (tls_dir / 'reader.key').is_file() else None
    if not (cert and key):
        cert = key = None
    requested = form.get('port', '').strip()
    ports = [int(requested)] if requested.isdigit() and 0 <= int(requested) <= 65535 else [*range(8767, 8780), 0]
    sub = None
    last_err = None
    for port in ports:
        if port == server.server_port:
            continue
        try:
            sub = create_server(
                server.root, port=port, config=server.config,
                password=password, bind='0.0.0.0', cert=cert, key=key,
                books=server.books,
            )
            break
        except OSError as exc:
            last_err = exc
    if sub is None:
        raise ValueError(f'无法启动局域网共享：{last_err}')
    sub.database = server.database
    Thread(target=sub.serve_forever, daemon=True).start()
    server.share_server = sub
    server.share_password = password
    server.share_tls = bool(cert and key)
    return share_status(server)


def current_version():
    try:
        return pkg_version('openstoryreader')
    except PackageNotFoundError:
        return '1.9.4'


def _parse_ver(text):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', (text or '').strip())
    return tuple(map(int, m.groups())) if m else None


def check_update():
    cur = current_version()
    req = UrlRequest(
        'https://api.github.com/repos/AndsGo/OpenStoryReader/releases/latest',
        headers={'User-Agent': f'OpenStoryReader/{cur}'},
    )
    try:
        with urlopen(req, timeout=10) as resp:
            if not resp.url.startswith('https://'):
                raise ValueError('下载地址无效。')
            data = json.loads(resp.read(2_000_000))
    except OSError:
        raise ValueError('无法连接 GitHub 检查更新，请稍后再试。')
    tag = str(data.get('tag_name', '')).strip()
    latest = tag.lstrip('v')
    if data.get('draft') or data.get('prerelease') or not _parse_ver(latest):
        return dict(current=cur, latest=cur, hasUpdate=False, url='https://github.com/AndsGo/OpenStoryReader/releases')
    cur_t = _parse_ver(cur) or (0, 0, 0)
    has_update = _parse_ver(latest) > cur_t
    url = str(data.get('html_url', ''))
    if not url.startswith('https://github.com/AndsGo/OpenStoryReader/'):
        url = 'https://github.com/AndsGo/OpenStoryReader/releases/latest'
    return dict(current=cur, latest=latest, hasUpdate=has_update, url=url)


def stop_share(server):
    sub = getattr(server, 'share_server', None)
    server.share_server = None
    server.share_password = None
    server.share_tls = False
    if sub is not None:
        try:
            sub.shutdown()
        except OSError:
            pass
        try:
            sub.server_close()
        except OSError:
            pass
    return dict(active=False)


class Reader(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Default request and error logs include device addresses and reading history.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(60)
        self.cache_control = 'no-store'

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
        self.send_header('Cache-Control', getattr(self, 'cache_control', 'no-store'))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        super().end_headers()

    def same_origin(self):
        scheme = 'https' if self.server.tls else 'http'
        host = self.headers.get('Host')
        return host and self.headers.get('Origin') == f'{scheme}://{host}'

    def _has_auth(self):
        if hmac.compare_digest(self.headers.get('Authorization', '').encode(), self.server.auth):
            return True
        expected = _cookie_value(self.server)
        if expected:
            for part in self.headers.get('Cookie', '').split(';'):
                k, _, v = part.strip().partition('=')
                if k == 'osr_family' and hmac.compare_digest(v, expected):
                    return True
        return False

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
        if self._has_auth():
            return True
        self.send_response(401)
        self.send_header('WWW-Authenticate', 'Basic realm="OpenStoryReader", charset="UTF-8"')
        self.send_header('Content-Length', '0')
        self.end_headers()
        return False

    def send_bytes(self, data, mime, cache=None):
        self.cache_control = cache or 'no-store'
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reply(self, data):
        self.send_bytes(json.dumps(data).encode(), 'application/json')

    def rights(self, data=None):
        return access(self.server.database, library_scope(self.server), self.server.shared,
                      self.headers, data, portal=self.server.portal)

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

    def login(self):
        if self.server.auth is None:
            return self.send_error(404)
        client = ipaddress.ip_address(self.client_address[0])
        if not (client.is_private or client.is_loopback):
            return self.send_error(403)
        if self.server.portal and not re.fullmatch(r'(localhost|127\.0\.0\.1)(:[0-9]+)?', self.headers.get('Host', '')):
            return self.send_error(403)
        if not self.same_origin():
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                return self.send_error(400)
            raw = self.rfile.read(size)
            if self.headers.get_content_type() == 'application/json':
                data = json.loads(raw)
                username = str(data.get('username', ''))
                password = str(data.get('password', ''))
            else:
                parsed = parse_qs(raw.decode('utf-8'), keep_blank_values=True)
                username = parsed.get('username', [''])[0]
                password = parsed.get('password', [''])[0]
        except (ValueError, UnicodeDecodeError, AttributeError):
            return self.send_error(400)
        candidate = b'Basic ' + base64.b64encode((username + ':' + password).encode())
        if not hmac.compare_digest(candidate, self.server.auth):
            payload = json.dumps({'error': 'Invalid credentials'}).encode()
            self.cache_control = 'no-store'
            self.send_response(401)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            return self.wfile.write(payload)
        val = _cookie_value(self.server)
        flags = 'Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000' + ('; Secure' if self.server.tls else '')
        payload = json.dumps({'ok': True}).encode()
        self.cache_control = 'no-store'
        self.send_response(200)
        self.send_header('Set-Cookie', f'osr_family={val}; {flags}')
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        if self.path == '/login':
            return self.login()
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
        share_action = action in ('share-status', 'share-start', 'share-stop')
        if self.server.portal and not learning_action:
            return self.send_error(403)
        if not self.same_origin() or self.headers.get('X-Reader') != 'manage':
            return self.send_error(403)
        if action == 'export-pack':
            try:
                if self.rights()['role'] != 'parent':
                    return self.send_error(403)
                env = {'wsgi.input': self.rfile, 'REQUEST_METHOD': 'POST',
                       'CONTENT_LENGTH': self.headers.get('Content-Length', '0'),
                       'CONTENT_TYPE': self.headers.get('Content-Type', '')}
                _, form, _ = parse_form_data(env, max_content_length=4 * 1024**2,
                                             max_form_memory_size=4 * 1024**2, max_form_parts=10)
                with self.server.lock:
                    if form.get('generation') != self.server.generation:
                        raise ValueError('书库已切换，请刷新网页。')
                    ids = json.loads(form.get('ids', '[]'))
                    if not isinstance(ids, list) or not ids:
                        raise ValueError('没有可导出的绘本。')
                    folders = [self.server.books[i]['folder'] for i in ids if isinstance(i, str) and i in self.server.books]
                if not folders:
                    raise ValueError('没有可导出的绘本。')
                cues_only = form.get('mode') == 'cues'
                stem = re.sub(r'[^A-Za-z0-9._-]+', '-', (form.get('name') or 'books').strip()).strip('.-') or 'books'
                suffix = '.osr-cues.zip' if cues_only else '.osr.zip'
                with SpooledTemporaryFile(max_size=16 * 1024 * 1024) as buf:
                    export_books(folders, buf, cues_only=cues_only)
                    size = buf.tell()
                    buf.seek(0)
                    self.cache_control = 'no-store'
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/zip')
                    self.send_header('Content-Disposition', f'attachment; filename="{stem}{suffix}"')
                    self.send_header('Content-Length', str(size))
                    self.end_headers()
                    while chunk := buf.read(65536):
                        self.wfile.write(chunk)
                return
            except (ValueError, OSError, sqlite3.Error, HTTPException) as exc:
                return self.reply(dict(error=str(exc) or '导出失败。'))
        if action == 'check-update':
            try:
                if self.rights()['role'] != 'parent':
                    return self.send_error(403)
                response = check_update()
            except (ValueError, OSError, sqlite3.Error) as exc:
                response = dict(error=str(exc) or '检查更新失败。')
            return self.reply(response)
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
                    if share_action:
                        if form.get('generation') != self.server.generation:
                            raise ValueError('书库已切换，请刷新网页。')
                        if action == 'share-status':
                            response = share_status(self.server)
                        elif action == 'share-start':
                            response = start_share(self.server, form)
                        else:
                            response = stop_share(self.server)
                    elif learning_action:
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
        path = urlsplit(self.path).path
        pair = re.fullmatch(r'/pair/([A-Za-z0-9_-]{20,64})', path)
        if pair and self.server.auth is not None and self.server.pair_tokens:
            client = ipaddress.ip_address(self.client_address[0])
            if not (client.is_private or client.is_loopback):
                return self.send_error(403)
            now = time.monotonic()
            matched = any(
                hmac.compare_digest(pair[1], tok) and exp > now
                for tok, exp in list(self.server.pair_tokens.items())
            )
            if not matched:
                return self.send_error(403)
            val = _cookie_value(self.server)
            flags = 'Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000' + ('; Secure' if self.server.tls else '')
            self.cache_control = 'no-store'
            self.send_response(302)
            self.send_header('Set-Cookie', f'osr_family={val}; {flags}')
            self.send_header('Location', '/')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if path in ('/icon.svg', '/app.css', '/login.js') and self.server.auth is not None:
            client = ipaddress.ip_address(self.client_address[0])
            if not (client.is_private or client.is_loopback):
                return self.send_error(403)
            if path == '/icon.svg':
                return self.send_bytes((STATIC / 'icon.svg').read_bytes(), 'image/svg+xml', cache='private, max-age=3600')
            if path == '/app.css':
                return self.send_bytes((STATIC / 'app.css').read_bytes(), 'text/css; charset=utf-8')
            return self.send_bytes((STATIC / 'login.js').read_bytes(), 'text/javascript; charset=utf-8')
        if (path == '/' and self.server.auth is not None
                and 'text/html' in self.headers.get('Accept', '') and not self._has_auth()):
            client = ipaddress.ip_address(self.client_address[0])
            if not (client.is_private or client.is_loopback):
                return self.send_error(403)
            if self.server.portal and not re.fullmatch(r'(localhost|127\.0\.0\.1)(:[0-9]+)?', self.headers.get('Host', '')):
                return self.send_error(403)
            return self.send_bytes((STATIC / 'login.html').read_bytes(), 'text/html; charset=utf-8')
        if not self.authorized():
            return
        if path == '/':
            html = (STATIC / 'index.html').read_text('utf8').replace('__VERSION__', current_version())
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
            return self.send_bytes((STATIC / 'icon.svg').read_bytes(), 'image/svg+xml', cache='private, max-age=3600')
        if path == '/app.css':
            return self.send_bytes((STATIC / 'app.css').read_bytes(), 'text/css; charset=utf-8')
        if path in ('/scene.js', '/dictation.js', '/language.js', '/story.js', '/practice.js', '/words.js', '/reader.js', '/start.js', '/studio.js', '/learning.js', '/plan.js', '/access.js'):
            return self.send_bytes((STATIC / path[1:]).read_bytes(), 'text/javascript; charset=utf-8')
        if self.server.portal:
            return self.send_error(403)
        lookup = re.fullmatch(r"/meaning/([a-z']{1,48})", path)
        speech = re.fullmatch(r"/pronounce/([a-z']{1,48})", path)
        if speech:
            try:
                qvoice = parse_qs(urlsplit(self.path).query).get('voice', [None])[0]
                v = qvoice if qvoice in KOKORO_VOICES else getattr(self.server, 'tts_voice', 'af_heart')
                return self.send_bytes(pronounce(speech[1], voice=v), 'audio/wav')
            except (ImportError, OSError, ValueError):
                return self.send_error(503)
        if lookup:
            return self.reply(lookup_word(lookup[1]) or {})
        if path == '/catalog':
            with self.server.lock:
                public = list(catalog(self.server.books))
            return self.send_bytes(json.dumps(public, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')
        exp = re.fullmatch(rf'/export/({PACKAGE_ID})', path)
        if exp:
            if self.server.shared or self.server.portal:
                return self.send_error(403)
            with self.server.lock:
                target = self.server.books.get(exp[1])
            if not target:
                return self.send_error(404)
            cues_only = parse_qs(urlsplit(self.path).query).get('mode') == ['cues']
            buf = BytesIO()
            try:
                export_books([target['folder']], buf, cues_only=cues_only)
            except (OSError, ValueError) as exc:
                return self.send_error(400, str(exc))
            data = buf.getvalue()
            suffix = '.osr-cues.zip' if cues_only else '.osr.zip'
            self.cache_control = 'no-store'
            self.send_response(200)
            self.send_header('Content-Type', 'application/zip')
            self.send_header('Content-Disposition', f'attachment; filename="{target["id"]}{suffix}"')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        match = re.fullmatch(rf'/book/({PACKAGE_ID})/(audio|reading-pages|(?:(?:words|scan|dictation|scene|sentence/[0-9]{{1,3}})/)?page/(\d+)(?:/([01]))?)', path)
        book = self.server.books.get(match[1]) if match else None
        if not book:
            return self.send_error(404)
        try:
            if match[2] == 'reading-pages':
                ends = book.get('pageEnds') or {}
                checked = book.get('pageVerified')
                checked = None if checked is None else set(checked)
                pages = []
                for r, t in book['readingPages']:
                    item = [r, t]
                    if r in ends or checked is not None:
                        item.append(ends.get(r))
                    if checked is not None:
                        item.append(r in checked)
                    pages.append(item)
                return self.send_bytes(json.dumps(pages).encode(), 'application/json')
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
                        v = getattr(self.server, 'tts_voice', 'af_heart')
                        return self.send_bytes(pronounce(sentence['text'], voice=v), 'audio/wav')
                    except (ImportError, OSError, ValueError):
                        return self.send_error(503)
                if match[2].startswith('dictation/'):
                    boxes = render_book_page(book, media(book, 'pdf'), page, part, lookup='scan')
                    return self.reply(dictation_words(boxes))
                if match[2].startswith(('words/', 'scan/')):
                    return self.reply(render_book_page(book, media(book, 'pdf'), page, part, lookup=match[2].split("/")[0]))
                return self.send_bytes(render_book_page(book, media(book, 'pdf'), page, part), 'image/jpeg', cache='private, max-age=3600')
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


def create_server(root=None, port=0, config=None, password=None, bind=None, cert=None, key=None, books=None):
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
    setup = False
    if root is None and password is None:
        default = config.with_name('library')
        try:
            if not (default / 'books').is_dir() and (not default.exists() or not any(default.iterdir())):
                default.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(DEMO / 'books', default / 'books')
            if (default / 'books').is_dir():
                root = default
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text(json.dumps(str(default.resolve()), ensure_ascii=False) + '\n', encoding='utf-8')
        except OSError:
            pass
    if root is None:
        setup = True
    root = (root or DEMO).resolve()
    set_cache(config.with_name('cache.sqlite3'))
    if books is None:
        books = {book['id']: book for book in discover_packages(root.resolve())}
    address = (bind or '0.0.0.0') if password else '127.0.0.1'
    server = ReaderServer((address, port), Reader)
    server.tls = tls
    server.auth = b'Basic ' + base64.b64encode(('family:' + password).encode()) if password else None
    server.cookie_secret = secrets.token_hex(32) if password else None
    server.pair_tokens = {} if password else None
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
    parser.add_argument('--tray', action='store_true', help='Show Windows system tray icon')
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
        stop_tray = lambda: None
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
        else:
            if getattr(sys, 'frozen', False) and not args.no_browser:
                webbrowser.open(url)
            if sys.platform == 'win32' and (args.tray or getattr(sys, 'frozen', False)) and not args.no_browser:
                stop_tray = start_tray(url, server.shutdown)
        try:
            if args.parent_port:
                with create_portal(server, args.parent_port) as portal:
                    Thread(target=portal.serve_forever, daemon=True).start()
                    try:
                        server.serve_forever()
                    finally:
                        portal.shutdown()
            else:
                server.serve_forever()
        finally:
            stop_tray()

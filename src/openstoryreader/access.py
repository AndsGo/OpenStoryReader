"""Parent sessions and browser permissions are independent of learning backups."""
from contextlib import closing
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS pin(salt BLOB, digest BLOB, attempts INTEGER, retry REAL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires REAL);
CREATE TABLE IF NOT EXISTS recording(scope TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS approval(scope TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS devices(scope TEXT, device TEXT, label TEXT, role TEXT,
 PRIMARY KEY(scope,device));
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(pin, salt):
    return hashlib.pbkdf2_hmac('sha256', pin.encode(), salt, 600000)


def access(path, scope, shared, headers, data=None, portal=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    token = digest(headers.get('X-Parent', ''))
    now = time.time()
    action = (data or {}).get('action', 'status')
    with closing(sqlite3.connect(path.with_name('access.sqlite3'), timeout=8)) as db, db:
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        recording = bool(db.execute('SELECT 1 FROM recording WHERE scope=?', (scope,)).fetchone())
        if shared:
            if action != 'status':
                raise PermissionError
            key = headers.get('X-Device', '')
            if not re.fullmatch('[0-9a-f]{64}', key):
                raise PermissionError
            device = digest(key)
            default = 'blocked' if db.execute('SELECT 1 FROM approval WHERE scope=?', (scope,)).fetchone() else 'all'
            db.execute('INSERT OR IGNORE INTO devices VALUES (?,?,?,?)',
                       (scope, device, headers.get('User-Agent', '')[:150], default))
            role = db.execute('SELECT role FROM devices WHERE scope=? AND device=?', (scope, device)).fetchone()[0]
            return dict(role=role, code=device[:10], recording=recording and role != 'blocked')
        stored = db.execute('SELECT * FROM pin').fetchone()
        expiry = db.execute('SELECT expires FROM sessions WHERE token=? AND expires>?', (token, now)).fetchone()
        if action == 'lock':
            db.execute('DELETE FROM sessions')
            return {}
        if action in ('setup', 'unlock', 'change'):
            pin = data.get('pin')
            if not isinstance(pin, str) or not re.fullmatch('[0-9]{6,12}', pin):
                return dict(error='请输入 6 至 12 位数字。')
            if action == 'setup' and stored or action != 'setup' and not stored:
                return dict(error='设置已变更，请刷新。')
            if stored:
                salt, expected, attempts, retry = stored
                if now < retry:
                    return dict(error='尝试次数过多，请稍后再试。')
                if not hmac.compare_digest(derive(pin, salt), expected):
                    attempts += 1
                    db.execute('UPDATE pin SET attempts=?, retry=?',
                               (attempts % 5, now + 60 if attempts >= 5 else 0))
                    return dict(error='PIN 不正确。' if attempts < 5 else '请在 60 秒后重试。')
                db.execute('UPDATE pin SET attempts=0,retry=0')
            if action != 'unlock':
                if action == 'change':
                    pin = data.get('newPin')
                    if not isinstance(pin, str) or not re.fullmatch('[0-9]{6,12}', pin):
                        return dict(error='新 PIN 需为 6 至 12 位数字。')
                salt = secrets.token_bytes(16)
                db.execute('DELETE FROM pin')
                db.execute('INSERT INTO pin VALUES (?,?,0,0)', (salt, derive(pin, salt)))
                db.execute('DELETE FROM sessions')
            secret = secrets.token_hex(32)
            db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
            db.execute('INSERT INTO sessions VALUES (?,?)', (digest(secret), now+600))
            return dict(secret=secret)
        if not expiry and (stored or portal):
            if action != 'status':
                raise PermissionError
            return dict(role='all', setup=not stored, recording=recording)
        if action == 'recording':
            recording = data['enabled'] is True
            if recording:
                db.execute('INSERT OR IGNORE INTO recording VALUES (?)', (scope,))
            else:
                db.execute('DELETE FROM recording WHERE scope=?', (scope,))
        if action == 'approval':
            if data['required'] is True:
                db.execute('INSERT OR IGNORE INTO approval VALUES (?)', (scope,))
            else:
                db.execute('DELETE FROM approval WHERE scope=?', (scope,))
        if action == 'assign':
            role = data['role']
            if role not in ('all', 'blocked'):
                with closing(sqlite3.connect(path)) as library:
                    if not library.execute('SELECT 1 FROM profiles WHERE scope=? AND id=?', (scope, role)).fetchone():
                        raise ValueError
            db.execute('UPDATE devices SET role=? WHERE scope=? AND device=?', (role, scope, data['device']))
        result = dict(role='parent', recording=recording)
        if expiry:
            result['remaining'] = expiry[0]-now
        else:
            result['setup'] = True
        if action in ('list', 'assign', 'approval'):
            result['required'] = bool(db.execute('SELECT 1 FROM approval WHERE scope=?', (scope,)).fetchone())
            result['devices'] = db.execute('SELECT device,label,role FROM devices WHERE scope=?', (scope,)).fetchall()
        return result

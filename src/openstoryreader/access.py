"""Browser device permissions and recording toggles (stored separately from learning backups)."""
from contextlib import closing
import hashlib
import re
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS recording(scope TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS approval(scope TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS devices(scope TEXT, device TEXT, label TEXT, role TEXT,
 PRIMARY KEY(scope,device));
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def access(path, scope, shared, headers, data=None, portal=False):
    path.parent.mkdir(parents=True, exist_ok=True)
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
        if action == 'recording':
            recording = data['enabled'] is True
            if recording:
                db.execute('INSERT OR IGNORE INTO recording VALUES (?)', (scope,))
            else:
                db.execute('DELETE FROM recording WHERE scope=?', (scope,))
        elif action == 'approval':
            if data['required'] is True:
                db.execute('INSERT OR IGNORE INTO approval VALUES (?)', (scope,))
            else:
                db.execute('DELETE FROM approval WHERE scope=?', (scope,))
        elif action == 'assign':
            role = data['role']
            if role not in ('all', 'blocked'):
                with closing(sqlite3.connect(path)) as library:
                    if not library.execute('SELECT 1 FROM profiles WHERE scope=? AND id=?', (scope, role)).fetchone():
                        raise ValueError
            db.execute('UPDATE devices SET role=? WHERE scope=? AND device=?', (role, scope, data['device']))
        elif action not in ('status', 'list'):
            raise ValueError
        result = dict(role='parent', recording=recording)
        if action in ('list', 'assign', 'approval'):
            result['required'] = bool(db.execute('SELECT 1 FROM approval WHERE scope=?', (scope,)).fetchone())
            result['devices'] = db.execute('SELECT device,label,role FROM devices WHERE scope=?', (scope,)).fetchall()
        return result

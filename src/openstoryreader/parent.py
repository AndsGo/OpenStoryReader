"""Local-only learning plans and whole-database snapshots."""
import base64
from contextlib import closing
from datetime import date, datetime
import hashlib
import json
import re
import sqlite3
from uuid import uuid4

from .learning import check_scene, check_practice, check_word, clean_entry, days, nickname, number, require, speed

TABLES = ('libraries', 'profiles', 'progress', 'imports', 'clients', 'daily', 'goals', 'vocabulary', 'practice', 'dictation', 'scenes')


def schema(db):
    return dict(db.execute("SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL"))


def validate(source, db):
    source.execute('PRAGMA trusted_schema=OFF')
    source.execute('PRAGMA query_only=ON')
    expected = schema(db)
    actual = schema(source)
    v15 = {k: v for k, v in expected.items() if k != 'scenes'}
    v14 = {k: v for k, v in v15.items() if k != 'dictation'}
    v12 = {k: v for k, v in v14.items() if k != 'practice'}
    previous = {k: v for k, v in v12.items() if k != 'vocabulary'}
    legacy = {k: v for k, v in previous.items() if k not in ('daily', 'goals')}
    require(actual in (expected, v15, v14, v12, previous, legacy))
    require(source.execute('PRAGMA quick_check').fetchone() == ('ok',))
    require(not source.execute('PRAGMA foreign_key_check').fetchone())
    libraries = dict(source.execute('SELECT * FROM libraries'))
    require(libraries and all(isinstance(k, str) and type(v) is int and 0 <= v < 2**53
                              for k, v in libraries.items()))
    scopes = set()
    for pid, scope, name, rate, seconds, dates in source.execute('SELECT * FROM profiles'):
        require(re.fullmatch('[a-f0-9]{32}', pid))
        scopes.add(scope)
        nickname(name)
        speed(rate)
        number(seconds)
        days(json.loads(dates))
    require(scopes == libraries.keys())
    for pid, book, entry in source.execute('SELECT * FROM progress'):
        require(pid)
        clean_entry(book, json.loads(entry))
    for scope, client, seq, result in source.execute('SELECT * FROM clients'):
        require(scope in scopes and type(seq) is int and isinstance(json.loads(result), dict))
    if 'scenes' in actual:
        for pid, *scene in source.execute('SELECT * FROM scenes'):
            require(pid)
            check_scene(*scene)
    if 'dictation' in actual:
        for pid, word, attempts, mistakes, pending in source.execute('SELECT * FROM dictation'):
            check_word(word)
            require(pid and type(attempts) is type(mistakes) is int and 0 <= mistakes <= attempts < 2**53
                    and attempts > 0 and pending in (0, 1))
    if 'practice' in actual:
        for pid, day, book, page, times in source.execute('SELECT * FROM practice'):
            require(pid)
            check_practice(day, book, page, times)
    if 'vocabulary' in actual:
        for pid, word, known in source.execute('SELECT * FROM vocabulary'):
            check_word(word)
            require(pid and known in (0, 1))
    if 'daily' in actual:
        for pid, day, book, routes, seconds in source.execute('SELECT * FROM daily'):
            date.fromisoformat(day)
            seen = json.loads(routes)
            require(pid and isinstance(seen, list) and seen)
            clean_entry(book, dict(seen=seen, route=seen[0], page=1, total=1, last=0))
            number(seconds)
        for pid, day, pages, minutes in source.execute('SELECT * FROM goals'):
            date.fromisoformat(day)
            require(pid and type(pages) is type(minutes) is int and 0 <= pages <= 9999 and 0 <= minutes <= 1440)
    return actual


def parent(path, scope, action, form, files):
    with closing(sqlite3.connect(path, timeout=8)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        epoch = db.execute('PRAGMA user_version').fetchone()[0]
        if action == 'goal':
            require(int(form['epoch']) == epoch)
            pid = form['id']
            require(db.execute('SELECT 1 FROM profiles WHERE scope=? AND id=?', (scope, pid)).fetchone())
            day = date.fromisoformat(form['day']).isoformat()
            pages, minutes = int(form['pages']), int(form['minutes'])
            require(0 <= pages <= 9999 and 0 <= minutes <= 1440)
            db.execute('INSERT OR REPLACE INTO goals VALUES (?,?,?,?)', (pid, day, pages, minutes))
            db.execute('UPDATE libraries SET revision=revision+1 WHERE scope=?', (scope,))
            return {}
        if not hasattr(db, 'serialize'):
            raise ValueError('此 Python 未提供 SQLite 快照功能。')
        if action == 'backup':
            return dict(content=base64.b64encode(db.serialize()).decode())
        raw = files['database'].read()
        digest = hashlib.sha256(raw).hexdigest()
        with closing(sqlite3.connect(':memory:')) as source:
            source.deserialize(raw)
            tables = validate(source, db)
            if action == 'preview':
                return dict(digest=digest, current=bool(source.execute(
                    'SELECT 1 FROM libraries WHERE scope=?', (scope,)).fetchone()),
                    counts=[source.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in TABLES[:3]])
            require(action == 'restore' and digest == form['digest'])
            folder = path.parent / 'backups'
            folder.mkdir(exist_ok=True)
            saved = folder / (datetime.now().strftime('%Y%m%d-%H%M%S-') + uuid4().hex[:8] + '.sqlite3')
            with saved.open('xb') as backup:
                backup.write(db.serialize())
            # Only copy rows into our own schema, never execute uploaded DDL.
            for table in reversed(TABLES):
                db.execute(f'DELETE FROM {table}')
            for table in TABLES:
                if table in tables:
                    rows = source.execute(f'SELECT * FROM {table} ORDER BY rowid')
                    params = ','.join('?' for _ in rows.description)
                    db.executemany(f'INSERT INTO {table} VALUES ({params})', rows)
            db.execute(f'PRAGMA user_version={epoch + 1}')
            return dict(saved=str(saved))

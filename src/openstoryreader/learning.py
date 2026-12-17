"""Family learning data lives outside the media library."""
from contextlib import closing
from datetime import date
import hashlib
import json
import math
import re
import sqlite3
import time
from uuid import uuid4

from .book_packages import PACKAGE_ID

SCHEMA = """
CREATE TABLE IF NOT EXISTS libraries(scope TEXT PRIMARY KEY, revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(
 id TEXT PRIMARY KEY, scope TEXT NOT NULL, name TEXT NOT NULL, speed REAL DEFAULT 1,
 listened REAL DEFAULT 0, days TEXT DEFAULT '[]', UNIQUE(scope,name));
CREATE TABLE IF NOT EXISTS progress(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, book TEXT, entry TEXT,
 PRIMARY KEY(profile,book));
CREATE TABLE IF NOT EXISTS dictation(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, word TEXT, attempts INTEGER, mistakes INTEGER,
 pending INTEGER, PRIMARY KEY(profile,word));
CREATE TABLE IF NOT EXISTS scenes(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, book TEXT, route TEXT, sentence INTEGER,
 fingerprint TEXT, target TEXT, PRIMARY KEY(profile,book,route,sentence,fingerprint,target));
CREATE TABLE IF NOT EXISTS practice(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, day TEXT, book TEXT, page INTEGER, times INTEGER,
 PRIMARY KEY(profile,day,book,page));
CREATE TABLE IF NOT EXISTS vocabulary(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, word TEXT, known INTEGER NOT NULL,
 PRIMARY KEY(profile,word));
CREATE TABLE IF NOT EXISTS imports(scope TEXT, digest TEXT, PRIMARY KEY(scope,digest));
CREATE TABLE IF NOT EXISTS clients(scope TEXT, client TEXT, seq INTEGER, result TEXT, PRIMARY KEY(scope,client));
CREATE TABLE IF NOT EXISTS goals(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, day TEXT, pages INTEGER, minutes INTEGER,
 PRIMARY KEY(profile,day));
CREATE TABLE IF NOT EXISTS daily(
 profile TEXT REFERENCES profiles(id) ON DELETE CASCADE, day TEXT, book TEXT, routes TEXT, seconds REAL,
 PRIMARY KEY(profile,day,book));
"""


def require(condition):
    if not condition:
        raise ValueError('学习记录格式不正确。')


def nickname(name):
    require(isinstance(name, str) and 0 < len(name.strip()) <= 24)
    return name.strip()


def number(n):
    require(type(n) in (float, int) and 0 <= n <= 1e16 and math.isfinite(n))
    return n


def speed(value):
    require(number(value) in (.5, .75, 1, 1.25, 1.5, 2))
    return value


def days(values):
    require(isinstance(values, list) and all(isinstance(v, str) and 0 < len(v) <= 40 for v in values))
    return list(dict.fromkeys(values))


def clean_entry(key, entry):
    require(isinstance(key, str) and re.fullmatch(PACKAGE_ID, key) and isinstance(entry, dict))
    seen = entry['seen']
    require(isinstance(seen, list) and all(isinstance(v, str) and re.fullmatch(r'page/\d+(/[01])?', v) for v in seen))
    require(entry['route'] in seen and type(entry['page']) is int and type(entry['total']) is int
            and 1 <= entry['page'] <= entry['total'])
    return dict(route=entry['route'], page=entry['page'], total=entry['total'],
                seen=list(dict.fromkeys(seen)), auto=entry.get('auto') is not False,
                last=number(entry['last']), position=number(entry.get('position', 0)),
                favorite=entry.get('favorite') is True)


def check_word(word):
    require(isinstance(word, str) and len(word) <= 48 and re.fullmatch("[a-z]+(?:'[a-z]+)?", word))


def check_scene(book, route, sentence, fingerprint, target):
    require(isinstance(book, str) and re.fullmatch(PACKAGE_ID, book))
    require(isinstance(route, str) and re.fullmatch(r'page/[1-9][0-9]{0,6}(/[01])?', route))
    require(type(sentence) is int and 0 <= sentence <= 999)
    require(isinstance(fingerprint, str) and re.fullmatch('[0-9a-f]{16}', fingerprint))
    if target != '':
        check_word(target)


def check_practice(day, book, page, times):
    require(date.fromisoformat(day).isoformat() == day)
    require(isinstance(book, str) and re.fullmatch(PACKAGE_ID, book))
    require(type(page) is int and 1 <= page <= 1000000 and type(times) is int and 1 <= times < 2**53)


def snapshot(db, scope):
    children = []
    for pid, name, rate, duration, dates in db.execute(
            'SELECT id,name,speed,listened,days FROM profiles WHERE scope=? ORDER BY rowid', (scope,)):
        books = {k: json.loads(v) for k, v in db.execute(
            'SELECT book,entry FROM progress WHERE profile=?', (pid,))}
        goals = {day: [pages, minutes] for day, pages, minutes in db.execute(
            'SELECT day,pages,minutes FROM goals WHERE profile=?', (pid,))}
        daily = {}
        for day, routes, seconds in db.execute('SELECT day,routes,seconds FROM daily WHERE profile=?', (pid,)):
            totals = daily.setdefault(day, dict(pages=0, seconds=0))
            totals['pages'] += len(json.loads(routes))
            totals['seconds'] += seconds
        vocabulary = dict(db.execute('SELECT word,known FROM vocabulary WHERE profile=? ORDER BY rowid DESC', (pid,)))
        practice = list(db.execute('SELECT day,book,page,times FROM practice WHERE profile=? ORDER BY day DESC, rowid DESC', (pid,)))
        missed = dict(db.execute('SELECT word,mistakes FROM dictation WHERE profile=? AND pending=1 ORDER BY mistakes DESC', (pid,)))
        scenes = list(db.execute('SELECT book,route,sentence,fingerprint,target FROM scenes WHERE profile=? ORDER BY rowid', (pid,)))
        children.append(dict(id=pid, scenes=scenes, missed=missed, practice=practice, vocabulary=vocabulary, daily=daily, goals=goals, name=name, speed=rate, listened=duration, days=json.loads(dates), books=books))
    return children


def migrate(db, scope, legacy):
    require(isinstance(legacy, list) and 0 < len(legacy) <= 200)
    digest = hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest()
    if not db.execute('INSERT OR IGNORE INTO imports VALUES (?,?)', (scope, digest)).rowcount:
        return dict(duplicate=True)
    names = {r[0] for r in db.execute('SELECT name FROM profiles WHERE scope=?', (scope,))}
    ids = []
    for item in legacy:
        require(isinstance(item, dict) and isinstance(item['books'], dict))
        name = original = nickname(item['name'])
        suffix = 1
        while name in names:
            suffix += 1
            name = original[:18] + ' · ' + str(suffix)
        names.add(name)
        pid = uuid4().hex
        ids.append(pid)
        db.execute('INSERT INTO profiles VALUES (?,?,?,?,?,?)',
                   (pid, scope, name, speed(item['speed']), number(item['listened']), json.dumps(days(item['days']))))
        for key, value in item['books'].items():
            db.execute('INSERT INTO progress VALUES (?,?,?)', (pid, key, json.dumps(clean_entry(key, value))))
    return dict(imported=ids)


def change(db, scope, request):
    action = request['action']
    if action == 'migrate':
        return migrate(db, scope, request['children'])
    pid = request['id']
    require(isinstance(pid, str) and re.fullmatch('[a-f0-9]{32}', pid))
    if action == 'add':
        db.execute('INSERT INTO profiles(id,scope,name) VALUES (?,?,?)', (pid, scope, nickname(request['name'])))
        return {}
    row = db.execute('SELECT days FROM profiles WHERE scope=? AND id=?', (scope, pid)).fetchone()
    if not row:
        raise ValueError('该档案已删除，请刷新。')
    if action == 'rename':
        db.execute('UPDATE profiles SET name=? WHERE id=?', (nickname(request['name']), pid))
    elif action == 'remove':
        if db.execute('SELECT COUNT(*) FROM profiles WHERE scope=?', (scope,)).fetchone()[0] <= 1:
            raise ValueError('至少保留一个读者。')
        db.execute('DELETE FROM profiles WHERE id=?', (pid,))
    elif action == 'dictation' and 'scene' in request:
        scene = request['scene']
        require(isinstance(scene, list) and len(scene) == 5)
        check_scene(*scene)
        require(request['result'] in ('missed', 'hint', 'correct'))
        if request['result'] == 'correct':
            db.execute('DELETE FROM scenes WHERE profile=? AND book=? AND route=? AND sentence=? AND fingerprint=? AND target=?',
                       (pid, *scene))
        else:
            db.execute('INSERT OR IGNORE INTO scenes VALUES (?,?,?,?,?,?)', (pid, *scene))
    elif action == 'dictation':
        word, result = request['word'], request['result']
        check_word(word)
        require(result in ('correct', 'missed', 'hint'))
        db.execute('''INSERT INTO dictation VALUES (?,?,1,?,?)
                      ON CONFLICT(profile,word) DO UPDATE SET attempts=attempts+1,
                      mistakes=mistakes+excluded.mistakes, pending=excluded.pending''',
                   (pid, word, int(result == 'missed'), int(result != 'correct')))
    elif action == 'practice':
        day, key, page = request['day'], request['book'], request['page']
        check_practice(day, key, page, 1)
        db.execute('INSERT INTO practice VALUES (?,?,?,?,1) ON CONFLICT(profile,day,book,page) DO UPDATE SET times=times+1',
                   (pid, day, key, page))
    elif action == 'word':
        word, status = request['word'], request['status']
        check_word(word)
        require(status in ('remove', 'new', 'known'))
        if status == 'remove':
            db.execute('DELETE FROM vocabulary WHERE profile=? AND word=?', (pid, word))
        else:
            db.execute('INSERT INTO vocabulary VALUES (?,?,?) ON CONFLICT(profile,word) DO UPDATE SET known=excluded.known',
                       (pid, word, int(status == 'known')))
    elif action == 'read':
        key = request['book']
        entry = clean_entry(key, request['entry'])
        if 'day' in request:
            day = date.fromisoformat(request['day']).isoformat()
            prior = db.execute('SELECT routes,seconds FROM daily WHERE profile=? AND day=? AND book=?',
                               (pid, day, key)).fetchone()
            routes, seconds = (json.loads(prior[0]), prior[1]) if prior else ([], 0)
            if entry['route'] not in routes:
                routes.append(entry['route'])
            db.execute('INSERT OR REPLACE INTO daily VALUES (?,?,?,?,?)',
                       (pid, day, key, json.dumps(routes), seconds + number(request['elapsed'])))
        old = db.execute('SELECT entry FROM progress WHERE profile=? AND book=?', (pid, key)).fetchone()
        if old:
            previous = json.loads(old[0])
            entry['seen'] = list(dict.fromkeys(previous['seen'] + entry['seen']))
            if not request.get('starChanged'):
                entry['favorite'] = previous['favorite']
            if request.get('base') != previous['last']:
                entry = previous | dict(seen=entry['seen'], favorite=entry['favorite'])
                stale = True
            else:
                stale = False
        else:
            stale = False
        if not stale:
            entry['last'] = max(time.time_ns()/1e6, (previous['last']+.001) if old else 0)
        db.execute('INSERT OR REPLACE INTO progress VALUES (?,?,?)', (pid,key,json.dumps(entry)))
        if 'speed' in request:
            db.execute('UPDATE profiles SET speed=? WHERE id=?', (speed(request['speed']),pid))
        dates = days(json.loads(row[0]) + days(request['days']))
        db.execute('UPDATE profiles SET listened=listened+?, days=? WHERE id=?',
                   (number(request['elapsed']),json.dumps(dates),pid))
        return dict(last=entry['last'], stale=stale)
    else:
        raise ValueError('未知学习操作。')
    return {}


def sync(path, scope, request):
    require(isinstance(request, dict) and request.get('scope') == scope)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=8)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        if db.execute('INSERT OR IGNORE INTO libraries VALUES (?,0)', (scope,)).rowcount:
            db.execute('INSERT INTO profiles(id,scope,name) VALUES (?,?,?)', (uuid4().hex,scope,'小读者'))
        revision = db.execute('SELECT revision FROM libraries WHERE scope=?', (scope,)).fetchone()[0]
        epoch = db.execute('PRAGMA user_version').fetchone()[0]
        if request['action'] == 'load':
            if request.get('revision') == revision and request.get('epoch') == epoch:
                return dict(revision=revision)
            return dict(epoch=epoch, revision=revision, children=snapshot(db, scope))
        require(request.get('epoch', 0) == epoch)
        client, seq = request['client'], request['seq']
        require(isinstance(client,str) and re.fullmatch('[a-f0-9]{32}',client) and type(seq) is int and 0<seq<2**53)
        previous = db.execute('SELECT seq,result FROM clients WHERE scope=? AND client=?', (scope,client)).fetchone()
        if previous and previous[0] >= seq:
            require(previous[0] == seq)
            return json.loads(previous[1])
        try:
            result = change(db, scope, request)
        except sqlite3.IntegrityError:
            raise ValueError('同名档案已存在，请换个昵称。')
        db.execute('INSERT OR REPLACE INTO clients VALUES (?,?,?,?)', (scope,client,seq,json.dumps(result)))
        db.execute('UPDATE libraries SET revision=revision+1 WHERE scope=?', (scope,))
        return result

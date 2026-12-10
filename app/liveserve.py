"""Live link (docs/live-link.md; the owner, 10 Dec 2026: only when Skyrim is started from Skyforge, the DLL ships with
Skyforge, off until switched on).

SkyforgeLink.dll (link/, C++, CommonLibSSE-NG; GPL-3.0-or-later like the library it links, Skyforge itself stays CC
BY-NC: the two only talk over 127.0.0.1) is an SKSE plugin. Play lays it into the game's Data for that one run, with
SkyforgeLink.json beside it {port, key}; the key is made new for every run. The DLL connects OUT to Skyforge's own
server: it long-polls GET /api/live/next for commands and posts what happened to POST /api/live/report. Without the
json (a game not started by Skyforge) it does nothing. Every command runs on the game's own thread.

Step 0 (this file's first version): hello / bye from the game, commands 'notify' {text} (the game's corner message)
and 'console' {line} (one console line). The page and tests send them with POST /api/live/send.

Part of the server (server.py binds it at start: `S` is server.py). Routes run outside the editing lock: the game's
long poll waits here up to WAIT_MAX seconds and must never hold up the page."""
import json
import os
import secrets
import shutil
import threading
import time

import home

S = None
DLL = 'SkyforgeLink.dll'
CONF = 'SkyforgeLink.json'
SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'link', DLL)
WAIT_MAX = 25.0          # (seconds one long poll may wait for a command)
GONE_AFTER = 40.0        # (no poll for this long: not linked)
KINDS = ('notify', 'console')
PORT = 8781              # (the port Skyforge really listens on: server.main sets it)

_cv = threading.Condition()
LIVE = {'key': None, 'queue': [], 'next_id': 1, 'seen': 0.0, 'game': None, 'done': {}, 'log': []}


def bind(server):
    global S
    S = server
    import playtest
    playtest.LIVE_LAY = lay


# ------------------------------------------------------------------ the switch (Preferences › Live link)
def _settings():
    try:
        with open(home.SETTINGS, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def is_on():
    return bool(_settings().get('live_on'))


def turn(on):
    s = _settings()
    s['live_on'] = bool(on)
    home.write_json(home.SETTINGS, s)
    return status()


def status(q=None):
    """GET /api/live: {on, shipped (the DLL is in this Skyforge), linked, game {version, pid}, seen (seconds ago)}."""
    with _cv:
        seen = LIVE['seen']
        linked = bool(LIVE['key']) and seen and time.time() - seen < GONE_AFTER
        return {'on': is_on(), 'shipped': os.path.isfile(SHIPPED), 'linked': bool(linked),
                'game': LIVE['game'] if linked else None,
                'seen': round(time.time() - seen, 1) if seen else None, 'log': LIVE['log'][-20:]}


def _note(text):
    LIVE['log'].append({'t': time.time(), 'text': text})
    del LIVE['log'][:-100]


# ------------------------------------------------------------------ Play lays it in
def lay(folder):
    """Put the DLL and a new key file into <folder>\\SKSE\\Plugins (a Data folder, or Play's staging folder that becomes
    one). Returns the paths made (Play takes them away again), [] when the link is off or not shipped. Never writes over a
    file of that name that isn't Skyforge's own (a key file it made is recognised by its 'skyforge' mark)."""
    if not is_on() or not os.path.isfile(SHIPPED):
        return []
    port = PORT
    where = os.path.join(folder, 'SKSE', 'Plugins')
    dll, conf = os.path.join(where, DLL), os.path.join(where, CONF)
    for p in (dll, conf):
        if os.path.exists(p) and not _ours(p):
            raise ValueError('%s is already in %s and isn\'t Skyforge\'s: the live link stays off for this game.'
                             % (os.path.basename(p), where))
    os.makedirs(where, exist_ok=True)
    key = secrets.token_hex(16)
    made = [p for p in (dll, conf) if not os.path.exists(p)]
    shutil.copy2(SHIPPED, dll)
    home.write_json(conf, {'skyforge': 1, 'port': port, 'key': key})
    with _cv:
        LIVE.update(key=key, queue=[], seen=0.0, game=None, done={})
        _note('Laid into the game for this run.')
    return made


def _ours(path):
    if path.lower().endswith('.json'):
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f).get('skyforge') == 1
        except (OSError, ValueError):
            return False
    try:
        with open(path, 'rb') as f:
            return b'SkyforgeLink by Skyforge' in f.read()        # (a mark the DLL carries: link/src/main.cpp)
    except OSError:
        return False


# ------------------------------------------------------------------ the game's side
def _check(key):
    if not key or not LIVE['key'] or not secrets.compare_digest(str(key), LIVE['key']):
        raise PermissionError('Not this game\'s key.')


def next_commands(q):
    """GET /api/live/next?key=&wait=: the commands waiting (oldest first), waiting up to `wait` seconds for one."""
    wait = min(max(float(q.get('wait') or 0), 0.0), WAIT_MAX)
    end = time.time() + wait
    with _cv:
        _check(q.get('key'))
        LIVE['seen'] = time.time()
        while not LIVE['queue'] and time.time() < end:
            _cv.wait(end - time.time())
            if LIVE['key'] != q.get('key'):
                return {'run': [], 'stop': True}
        run, LIVE['queue'] = LIVE['queue'], []
        LIVE['seen'] = time.time()
        return {'run': run, 'stop': False}


def report(body):
    """POST /api/live/report {key, kind: hello {game, skse, pid} | done {id, ok, error?, result?} | bye}."""
    with _cv:
        _check(body.get('key'))
        LIVE['seen'] = time.time()
        kind = body.get('kind')
        if kind == 'hello':
            LIVE['game'] = {'version': body.get('game'), 'skse': body.get('skse'), 'pid': body.get('pid')}
            _note('Game linked (Skyrim %s).' % (body.get('game') or '?'))
            _queue({'kind': 'notify', 'text': 'Skyforge linked'})
        elif kind == 'done':
            LIVE['done'][int(body.get('id') or 0)] = {'ok': bool(body.get('ok')), 'error': body.get('error'),
                                                     'result': body.get('result')}
            if not body.get('ok'):
                _note('The game couldn\'t do #%s: %s' % (body.get('id'), body.get('error') or 'no reason given'))
            _cv.notify_all()
        elif kind == 'bye':
            LIVE['seen'] = 0.0
            _note('The game closed the link.')
        return {'ok': True}


def _queue(cmd):
    cmd = dict(cmd, id=LIVE['next_id'])
    LIVE['next_id'] += 1
    LIVE['queue'].append(cmd)
    _cv.notify_all()
    return cmd['id']


def send(body):
    """POST /api/live/send {kind: notify {text} | console {line}, wait?}: queued for the game; with wait (seconds, at
    most 10) the answer waits for the game's report."""
    kind = body.get('kind')
    if kind not in KINDS:
        raise ValueError('Unknown live command "%s".' % kind)
    if kind == 'notify' and not str(body.get('text') or '').strip():
        raise ValueError('A message needs its text.')
    if kind == 'console' and not str(body.get('line') or '').strip():
        raise ValueError('A console command needs its line.')
    cmd = {'kind': kind, 'text': str(body.get('text') or '')[:400], 'line': str(body.get('line') or '')[:400]}
    with _cv:
        if not status()['linked']:
            raise ValueError('The game isn\'t linked: start it with Play, with the live link on.')
        n = _queue(cmd)
        end = time.time() + min(float(body.get('wait') or 0), 10.0)
        while n not in LIVE['done'] and time.time() < end:
            _cv.wait(end - time.time())
        return {'id': n, 'done': LIVE['done'].get(n)}


GET = {'/api/live': status, '/api/live/next': next_commands}
POST = {'/api/live/report': report, '/api/live/send': send, '/api/live': lambda b: turn(b.get('on'))}

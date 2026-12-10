"""Live link (docs/live-link.md; the owner, 10 Dec 2026: only when Skyrim is started from Skyforge, the DLL ships with
Skyforge, off until switched on).

SkyforgeLink.dll (link/, C++, CommonLibSSE-NG; GPL-3.0-or-later like the library it links, Skyforge itself stays CC
BY-NC: the two only talk over 127.0.0.1) is an SKSE plugin. Play lays it into the game's Data for that one run, with
SkyforgeLink.json beside it {port, key}; the key is made new for every run. The DLL connects OUT to Skyforge's own
server: it long-polls GET /api/live/next for commands and posts what happened to POST /api/live/report. Without the
json (a game not started by Skyforge) it does nothing. Every command runs on the game's own thread.

Step 0: hello / bye from the game, commands 'notify' {text} (the game's corner message) and 'console' {line} (one
console line). The page and tests send them with POST /api/live/send.

Step 1 (placed things live): after every change (server.keep_recovery, wrapped here) the game's placed references
whose state differs from what the game shows are sent as one 'refs' command: [{plugin, id, p [x, y, z, rx, ry, rz
radians], s, removed, show}]. SENT holds what the game shows for each reference Skyforge has touched; it starts at
Play time as the unsaved edits then (the play plugin carries them). A reference taken out of the edits (Undo, the
Changes panel's x) goes back to the load order's own state.

Step 2 (things placed since Save, '+' keys of ED.new): one placed after Play goes as a 'refs' entry with 'place' (its
base and cell by file + form ID; the DLL makes the reference there and remembers it by its '+' key); moved, turned or
scaled, an ordinary entry by key; taken away (deleted, or its placing undone) an entry with 'gone'. Those placed before
Play are in the play plugin: playtest.PLAY_MADE gives each one's form ID there, so they're found by that. A thing whose
base is a record made since Save ('+R') or that stands in a place of one's own ('+C') shows at the next Play.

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
BATCH = 200              # (references a 'refs' command carries at most)
PORT = 8781              # (the port Skyforge really listens on: server.main sets it)

_cv = threading.Condition()
LIVE = {'key': None, 'queue': [], 'next_id': 1, 'seen': 0.0, 'game': None, 'done': {}, 'log': []}
SENT = {}                # {ref key: (p, s, removed)}: what the game shows now, for the references touched
NEW = {}                 # {'+' key: {'snap': (p, s, base, cell), 'play': form ID in the play plugin or None}}: the things
                         # placed since Save the game has now
LATER = set()            # ('+' keys said to show at the next Play)
PLAYED = {}              # {'+' key: (play plugin form ID, base, cell)}: what the play plugin made, for an Undo that
                         # brings one back


def bind(server):
    global S
    S = server
    import playtest
    playtest.LIVE_LAY = lay


def follow():
    """Called at the end of server.py, once keep_recovery exists: every change ends in it, by the page, agents and
    tools alike, so it's the one place to follow them all."""
    if not getattr(S.keep_recovery, '_live', False):
        kept = S.keep_recovery

        def keep_recovery(*a, **k):
            r = kept(*a, **k)
            try:
                changed()
            except Exception as e:              # (the link never stands in the way of an edit)
                _note('Couldn\'t follow that change: %s' % e)
            return r
        keep_recovery._live = True
        S.keep_recovery = keep_recovery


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
def lay(folder, dirs=None):
    """Put the DLL and a new key file into <folder>\\SKSE\\Plugins (a Data folder, or Play's staging folder that becomes
    one). Returns the paths made (Play takes them away again), [] when the link is off or not shipped. Never writes over a
    file of that name that isn't Skyforge's own (a key file it made is recognised by its 'skyforge' mark). Folders it
    had to make go into `dirs`, deepest first, for Play to take away again once empty."""
    if not is_on() or not os.path.isfile(SHIPPED):
        return []
    port = PORT
    where = os.path.join(folder, 'SKSE', 'Plugins')
    dll, conf = os.path.join(where, DLL), os.path.join(where, CONF)
    for p in (dll, conf):
        if os.path.exists(p) and not _ours(p):
            raise ValueError('%s is already in %s and isn\'t Skyforge\'s: the live link stays off for this game.'
                             % (os.path.basename(p), where))
    new_dirs = []
    d = where
    while not os.path.isdir(d):
        new_dirs.append(d)
        d = os.path.dirname(d)
    os.makedirs(where, exist_ok=True)
    if dirs is not None:
        dirs.extend(new_dirs)
    key = secrets.token_hex(16)
    made = [p for p in (dll, conf) if not os.path.exists(p)]
    shutil.copy2(SHIPPED, dll)
    home.write_json(conf, {'skyforge': 1, 'port': port, 'key': key})
    with _cv:
        LIVE.update(key=key, queue=[], seen=0.0, game=None, done={})
        SENT.clear()
        SENT.update(_shown_at_play())
        NEW.clear()
        PLAYED.clear()
        LATER.clear()
        ids = _play_made()
        ed = getattr(S, 'ED', None) if S else None
        for k, v in (ed.new.items() if ed else ()):
            if k in ids and v:
                sn = _snap_new(v)
                NEW[k] = {'snap': sn, 'play': ids[k]}
                PLAYED[k] = (ids[k], sn[2], sn[3])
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
            missing = (body.get('result') or {}).get('missing') if isinstance(body.get('result'), dict) else None
            if missing:
                _note('Not in the game (not loaded, or another load order): %s' % ', '.join(missing[:5]))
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


# ------------------------------------------------------------------ step 1: placed things follow the edits
def _snap(st):
    return (tuple(round(float(v), 4) for v in st['p']), round(float(st.get('s', 1.0)), 4), bool(st.get('removed')))


def _shown_at_play():
    """What the play plugin makes the game show: the unsaved edits of the game's own references at Play time."""
    ed = getattr(S, 'ED', None) if S else None
    return {k: _snap(v) for k, v in (ed.refs.items() if ed else ()) if not k.startswith('+') and v and 'p' in v}


def _form(key):
    """'Skyrim.esm:01A26F' -> ('Skyrim.esm', 0x01A26F)."""
    plugin, _, fid = key.rpartition(':')
    return plugin, int(fid, 16)


def _play_made():
    import playtest
    return dict(playtest.PLAY_MADE)


def _play_plugin():
    import playtest
    return playtest.PLAY_PLUGIN


def _snap_new(st):
    return (tuple(round(float(v), 4) for v in st['p']), round(float(st.get('s', 1.0)), 4), st.get('base'), st.get('cell'))


def _placeable(sn):
    base, cell = sn[2], sn[3]
    return bool(base and cell) and not base.startswith('+') and not cell.startswith('+') and ':' in base and ':' in cell


def _new_changes():
    """Entries for the things placed since Save (step 2)."""
    ed = S.ED
    out, later = [], 0
    for key in set(ed.new) | set(NEW):
        st = ed.new.get(key)
        rec = NEW.get(key)
        if st is None or 'p' not in st:
            if rec:
                e = {'key': key, 'gone': True}
                if rec['play']:
                    e.update(plugin=_play_plugin(), id=rec['play'])
                out.append(e)
                NEW.pop(key, None)
            continue
        sn = _snap_new(st)
        if rec and rec['snap'] == sn:
            continue
        if rec and rec['snap'][2:] != sn[2:]:         # (another base or place: the old one goes, the new one comes)
            e = {'key': key, 'gone': True}
            if rec['play']:
                e.update(plugin=_play_plugin(), id=rec['play'])
            out.append(e)
            NEW.pop(key, None)
            rec = None
        if rec is None:
            played = PLAYED.get(key)
            if played and played[1:] == sn[2:]:       # (the play plugin's own, brought back by an Undo)
                out.append({'key': key, 'plugin': _play_plugin(), 'id': played[0], 'p': list(sn[0]), 's': sn[1],
                            'removed': False, 'show': True})
                NEW[key] = {'snap': sn, 'play': played[0]}
                continue
            if not _placeable(sn):
                if key not in LATER:              # (said once a thing, not at every change)
                    LATER.add(key)
                    later += 1
                continue
            bp, bid = _form(sn[2])
            cp, cid = _form(sn[3])
            out.append({'key': key, 'place': True, 'base': {'plugin': bp, 'id': bid}, 'cell': {'plugin': cp, 'id': cid},
                        'p': list(sn[0]), 's': sn[1]})
            NEW[key] = {'snap': sn, 'play': None}
            continue
        e = {'key': key, 'p': list(sn[0]), 's': sn[1], 'removed': False, 'show': False}
        if rec['play']:
            e.update(plugin=_play_plugin(), id=rec['play'])
        out.append(e)
        rec['snap'] = sn
    if later:
        _note('%d placed thing%s will show at the next Play (a record or a place made since Save).'
              % (later, '' if later == 1 else 's'))
    return out


def changed():
    """After a change: the references whose state differs from what the game shows, sent in 'refs' commands."""
    if not status()['linked']:
        return 0
    ed = S.ED
    out = []
    for key in set(ed.refs) | set(SENT):
        if key.startswith('+'):
            continue
        st = ed.refs.get(key)
        if st is None or 'p' not in st:
            try:
                st = S._game_state(key)          # (out of the edits: back to the load order's own)
            except (KeyError, ValueError, TypeError):
                continue
        now = _snap(st)
        was = SENT.get(key)
        if was is None and key not in ed.refs:
            continue
        if now == was:
            continue
        plugin, fid = _form(key)
        out.append({'key': key, 'plugin': plugin, 'id': fid, 'p': list(now[0]), 's': now[1], 'removed': now[2],
                    'show': bool(was and was[2] and not now[2])})
        if key in ed.refs:
            SENT[key] = now
        else:
            SENT.pop(key, None)
    out += _new_changes()
    with _cv:
        for i in range(0, len(out), BATCH):
            _queue({'kind': 'refs', 'refs': out[i:i + BATCH]})
    return len(out)


GET = {'/api/live': status, '/api/live/next': next_commands}
POST = {'/api/live/report': report, '/api/live/send': send, '/api/live': lambda b: turn(b.get('on'))}

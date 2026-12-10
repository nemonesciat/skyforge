"""Lines that stay editable (10 Dec 2026; the owner, after a terrain-tools video: "draw a road and the terrain fills
in to match it", and change it later).

Every Road along a line (road, path, bench) and every drawn River is kept: its points and settings, and every key it
changed with that key's full state before and after (ground as heights, things as their place). Re-lay takes the old
line back and lays the new one, one Undo, but only while nothing else has changed what it changed (otherwise it says
what and asks first). Take back alone restores the ground and removes what it placed. Kept per plugin in
home/lines/<plugin>.json (Skyforge's own folder, never Data); Save's new keys for placed things follow.

River: the Land card's river shape along the drawn points (its bed carved, banks brought down to it, each cell's water
set as the game's highland rivers have it), over the cells the line crosses plus one (at most 12 x 12)."""
import copy
import json
import math
import os
import time

import home
import outside

S = None
_LINES = {'name': None, 'lines': {}}
TOL_H = 8.5            # (ground heights: Save keeps them on 8-unit steps; within this the ground is as the line left it)
TOL_P = 0.05


class LineError(ValueError):
    pass


def bind(server):
    global S
    S = server
    import roadserve
    import slopeserve
    if not getattr(roadserve.POST['/api/road'], 'kept_line', False):      # (bound once: tests bind again)
        road, bench = roadserve.POST['/api/road'], slopeserve.POST['/api/ground/path']
        _ORIG.update(road=road, bench=bench)
        roadserve.POST['/api/road'] = lambda b: _kept(b, 'road', _ORIG['road'])
        slopeserve.POST['/api/ground/path'] = lambda b: _kept(b, 'bench', _ORIG['bench'])
        roadserve.POST['/api/road'].kept_line = slopeserve.POST['/api/ground/path'].kept_line = True
    if getattr(server.save, 'kept_line', False):
        return
    _save, _save_as = server.save, server.save_as

    def save(b):
        r = _save(b)
        after_save(r.get('things') if isinstance(r, dict) else None)
        return r

    def save_as(b):
        r = _save_as(b)
        after_save(r.get('things') if isinstance(r, dict) else None)
        return r
    save.kept_line = save_as.kept_line = True
    save.__wrapped__, save_as.__wrapped__ = _save, _save_as      # (inspect.unwrap finds the Save underneath)
    server.save, server.save_as = save, save_as


_ORIG = {}


# ---------- the store ----------
def _plugin():
    return S.ACTIVE or S.NEW_NAME or ''


def _path():
    return os.path.join(home.HOME, 'lines', _plugin() + '.json')


def _lines():
    if _LINES['name'] != _plugin():
        _LINES['name'], _LINES['lines'] = _plugin(), {}
        try:
            with open(_path(), encoding='utf-8') as f:
                _LINES['lines'] = json.load(f)
        except (OSError, ValueError):
            pass
    return _LINES['lines']


def _keep():
    if not _plugin():
        return
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    home.write_json(_path(), _lines())


# ---------- full states, before and after ----------
def _cell_xy(cellkey):
    if cellkey.startswith('+C'):
        w, xy = cellkey.split('|')
        x, y = (int(v) for v in xy.split(','))
        return w, x, y
    fid = S.GD.from_key(cellkey)
    x, y = S.GD.cell_grid(fid)
    return S.GD.key(S.GD.ext_cells[fid]), x, y


def _land_of(c):
    L = c['land']
    return {'h': [round(float(v), 2) for v in L['h']], 'c': L.get('c'), 'q': L['q'], 'hide': int(L.get('hide') or 0) & 0xF}


def _game_land(cellkey):
    """A game cell's ground as the load order has it (no unsaved edit laid over)."""
    w, x, y = _cell_xy(cellkey)
    got = outside.cells(S.GD, S.GD.from_key(w), [(x, y)], lambda c: [])
    return _land_of(got[0]) if got and got[0].get('land') else None


def _now(key):
    """A key's full state now: ground as heights (unsaved edit, else the load order's), a placed thing as its state."""
    if key.startswith('#'):
        e = S.ED.get(key)
        if e is not None:
            return copy.deepcopy(e)
        return None if key[1:].startswith('+C') else _game_land(key[1:])
    if key[:1] in '@~%$':
        return copy.deepcopy(S.ED.get(key))
    if key[:1] == '+' or ':' in key:
        try:
            return copy.deepcopy(S._ref_state(key))
        except (KeyError, ValueError, TypeError):
            return None
    return copy.deepcopy(S.ED.get(key))


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if 'h' in a and 'h' in b:
        return len(a['h']) == len(b['h']) and max(abs(x - y) for x, y in zip(a['h'], b['h'])) <= TOL_H
    if 'p' in a and 'p' in b:
        return bool(a.get('removed')) == bool(b.get('removed')) and \
            max(abs(x - y) for x, y in zip(a['p'], b['p'])) <= TOL_P and a.get('base') == b.get('base')
    return a == b


def _kept(body, kind, run, label=None):
    """Runs a line's own route and keeps the line (not for a preview)."""
    if body.get('preview') or body.get('_relay'):
        return run(body)
    n = len(S.ED.undo)
    got = run(body)
    if len(S.ED.undo) == n:
        return got
    lab, before_ed = S.ED.undo[-1]
    keys = list(before_ed)
    before = {}
    for k in keys:
        b = before_ed[k]
        if b is None and k.startswith('#'):
            b = None if k[1:].startswith('+C') else _game_land(k[1:])
        elif b is None and k[:1] not in '+@~%$' and ':' in k:
            b = copy.deepcopy(S._game_state(k)) if hasattr(S, '_game_state') else None
        before[k] = copy.deepcopy(b)
    lid = body.get('_id') or 'L%d' % int(time.time() * 1000)
    pts = [list(p) if isinstance(p, (list, tuple)) else p for p in body.get('points') or body.get('pts') or []]
    settings = {k: v for k, v in body.items() if k not in ('points', 'pts', 'preview', '_id', 'world', 'label')}
    _lines()[lid] = {'id': lid, 'kind': kind if kind != 'road' else body.get('kind', 'road'), 'world': body.get('world'),
                     'points': pts, 'settings': settings, 'label': lab, 'when': time.time(),
                     'placed': [k for k in keys if k.startswith('+') and before[k] is None and not k.startswith('+C')],
                     'before': before, 'after': {k: _now(k) for k in keys}}
    _keep()
    if isinstance(got, dict):
        got['line'] = lid
    return got


# ---------- River: the Land card's river along the points ----------
def river(body):
    """POST /api/line/river {world, points: [[x, y], ...], depth (180), width (1024), preview}: a river carved along
    the line (the Land card's river shape), its cells' water set; kept as a line. One Undo."""
    import landserve
    pts = [[float(p[0]), float(p[1])] for p in body.get('points') or []]
    if len(pts) < 2:
        raise LineError('A river needs two points or more.')
    size = S.GD.CELL_SIZE
    cx = [math.floor(p[0] / size) for p in pts]
    cy = [math.floor(p[1] / size) for p in pts]
    x0, y0, x1, y1 = min(cx) - 1, min(cy) - 1, max(cx) + 1, max(cy) + 1
    if (x1 - x0 + 1) * (y1 - y0 + 1) > 144:
        raise LineError('A river line reaches over at most 12 x 12 cells: draw it in parts.')
    shape = {'kind': 'river', 'pts': pts, 'depth': float(body.get('depth') or 180), 'width': float(body.get('width') or 1024)}
    sub = {'world': body['world'], 'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 'mode': 'shapes', 'shapes': [shape],
           'textures': True, 'preview': bool(body.get('preview')),
           'label': body.get('label') or 'River along a line (%.1f cells)' % (_length(pts) / size)}
    if body.get('preview') or body.get('_relay'):
        return landserve.make(sub)
    return _kept(dict(body, kind='river'), 'river', lambda b: landserve.make(sub))


def _length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


# ---------- the list, re-lay, take back ----------
def _state(line):
    """'kept' (nothing else changed what it made), 'changed' (n keys changed since), or 'gone' (taken back)."""
    after = line['after']
    if line.get('placed') and all(_now(k) is None for k in line['placed']):
        return 'gone', 0
    changed = [k for k, v in after.items() if not _same(_now(k), v)]
    return ('changed', len(changed)) if changed else ('kept', 0)


def lines_list(q):
    """GET /api/lines ?world=: the plugin's kept lines (newest first) with whether each is as it left things."""
    out = []
    for ln in sorted(_lines().values(), key=lambda l: -l['when']):
        if q.get('world') and ln.get('world') != q['world']:
            continue
        st, n = _state(ln)
        out.append({'id': ln['id'], 'kind': ln['kind'], 'label': ln['label'], 'points': ln['points'],
                    'settings': ln['settings'], 'state': st, 'changed': n, 'when': ln['when'],
                    'length': round(_length([p for p in ln['points'] if isinstance(p, list)]))})
    return {'lines': out}


def _restore(line, force):
    st, n = _state(line)
    if st == 'gone':
        raise LineError('That line was taken back already.')
    if st == 'changed' and not force:
        raise LineError('%d of the things this line changed were changed again since: taking it back would undo '
                        'those too.' % n)
    changes = {}
    for k, b in line['before'].items():
        if k in line['placed']:
            changes[k] = None if k.startswith('+') else dict(S._ref_state(k), removed=True)
        elif k.startswith('#') and b is not None and not k[1:].startswith('+C'):
            g = _game_land(k[1:])
            changes[k] = None if g is not None and _same(g, b) else b
        elif b is not None and ':' in k and k[:1] not in '+#@~%$' and hasattr(S, '_game_state'):
            # (a game thing back as the game has it: no longer a change, as Undo would leave it)
            try:
                g = S._game_state(k)
            except (KeyError, ValueError, TypeError):
                g = None
            changes[k] = None if g is not None and _same(g, b) else b
        else:
            changes[k] = b
    return changes


def take_back(body):
    """POST /api/line/remove {id, force}: the ground as it was before the line, what it placed removed. One Undo."""
    line = _lines().get(body.get('id'))
    if not line:
        raise LineError('No such line.')
    changes = _restore(line, body.get('force'))
    S.ED.apply('Took back: ' + line['label'], changes)
    _lines().pop(line['id'], None)
    _keep()
    return {'edits': S.ED.summary(), 'changed_cells': _cells_of(changes)}


def relay(body):
    """POST /api/line/relay {id, points, settings (changes to it), force}: the old line taken back and the new one
    laid in its place, one Undo; kept under the same id."""
    line = _lines().get(body.get('id'))
    if not line:
        raise LineError('No such line.')
    changes = _restore(line, body.get('force'))
    n = len(S.ED.undo)
    S.ED.apply('Re-lay (taking back)', changes)
    sub = dict(line['settings'], **(body.get('settings') or {}))
    sub.update(world=line['world'], points=body.get('points') or line['points'], _id=line['id'])
    try:
        if line['kind'] == 'river':
            got = river(dict(sub, _relay=False))
        elif line['kind'] == 'bench':
            got = _kept(sub, 'bench', _ORIG['bench'])
        else:
            got = _kept(sub, 'road', _ORIG['road'])
    except Exception:
        S.ED.do_undo()
        S.ED.redo.clear()
        raise
    if len(S.ED.undo) == n + 2:
        S.ED.merge_last(2, 'Re-laid: ' + _lines()[line['id']]['label'])
    if S.ED.undo[-1][0].startswith('Re-laid: '):
        _lines()[line['id']]['label'] = S.ED.undo[-1][0][len('Re-laid: '):]
    _keep()
    got = got if isinstance(got, dict) else {}
    got['edits'] = S.ED.summary()
    got['changed_cells'] = [list(c) for c in sorted(set(map(tuple, got.get('changed_cells') or [])) |
                                                     set(map(tuple, _cells_of(changes))))]
    return got


def forget(body):
    """POST /api/line/forget {id}: the line no longer kept (what it made stays as it is)."""
    _lines().pop(body.get('id'), None)
    _keep()
    return {'ok': True}


def _cells_of(changes):
    out = []
    for k in changes:
        if k.startswith('#'):
            try:
                _w, x, y = _cell_xy(k[1:])
                out.append([x, y])
            except (KeyError, ValueError, TypeError):
                pass
    return out


def after_save(things):
    """Save gave the plugin's new things keys of their own: the lines follow them."""
    if not things:
        return
    hit = False
    for ln in _lines().values():
        for part in ('before', 'after'):
            for old, new in list(things.items()):
                if old in ln[part]:
                    ln[part][new] = ln[part].pop(old)
                    hit = True
        if any(k in things for k in ln['placed']):
            ln['placed'] = [things.get(k, k) for k in ln['placed']]
            hit = True
    if hit:
        _keep()


GET = {'/api/lines': lines_list}
POST = {'/api/line/river': river, '/api/line/relay': relay, '/api/line/remove': take_back, '/api/line/forget': forget}

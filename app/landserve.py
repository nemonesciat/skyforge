"""The server's side of land generation and shaping (landlearn.py learns, landgen.py makes): what's learnt and how far
learning has got, the regions to be like, a rectangle's ground for the Land card's map, and Make / Preview.

Learning runs as its own low-priority process (landlearn.py <job>), once a load order, kept in cache/. A Make is
worked out outside the server's lock (it can take seconds) from the ground as it was asked, then laid on as one Undo:
the cells' ground, the things standing on it moved up or down with it, the new things. If anything changed meanwhile,
it is worked out again inside the lock."""
import copy
import json
import os
import subprocess
import sys

import home
import land
import landgen
import landlearn

S = None            # server.py, as it runs
_LEARN = {'proc': None, 'data': None, 'name': None}


def bind(server):
    global S
    S = server


# ---------- learning ----------

def _skip():
    return S.ACTIVE or S.NEW_NAME


def _files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'landlearn-job.json'), os.path.join(folder, 'landlearn-status.json')


def learn_status(q=None):
    """{state: none | running | ready | error, done, total, what}."""
    folder, _job, status = _files()
    if os.path.isfile(os.path.join(folder, landlearn.cache_name(S.GD, _skip()))):
        return {'state': 'ready'}
    p = _LEARN['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        st = dict(_LEARN.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _LEARN['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'Learning stopped (code %s).' % p.returncode}
    return st


def learn_start(body=None):
    st = learn_status()
    if st['state'] == 'ready' or (st['state'] == 'running' and _LEARN['proc'] is not None and _LEARN['proc'].poll() is None):
        return st
    folder, job, status = _files()
    os.makedirs(folder, exist_ok=True)
    lo = getattr(S, 'LOADOUT', None)
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': _skip(),
                   'mo2': [lo.instance.folder, lo.profile] if lo else None, 'out': folder, 'status': status,
                   'limit': (body or {}).get('limit')}, fh)
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _LEARN['last'] = None
    _LEARN['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'landlearn.py'), job],
                                      creationflags=flags, stdout=subprocess.DEVNULL,
                                      stderr=open(os.path.join(folder, 'landlearn-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'}


def learnt():
    """What was learnt (read once, kept), or None."""
    folder = _files()[0]
    name = landlearn.cache_name(S.GD, _skip())
    if _LEARN['name'] != name:
        _LEARN['data'] = landlearn.cached(S.GD, folder, _skip())
        _LEARN['name'] = name if _LEARN['data'] is not None else None
    return _LEARN['data']


def regions(q=None):
    """The regions to be like: [{key, name, edid, cells, things, trees, rocks, plants, rough, tex}], most cells first."""
    got = learnt()
    if not got:
        return {'state': learn_status()['state'], 'regions': []}
    out = []
    for k, r in got['regions'].items():
        tex = {}
        for b in r['tex'].values():
            for t, v in b.items():
                tex[t] = tex.get(t, 0) + v
        top = [S.GD.edid(S.GD.from_key(t)) for t, _v in sorted(tex.items(), key=lambda kv: -kv[1])[:3] if S.GD.from_key(t) in S.GD.forms]
        fam = r.get('families', {})
        out.append({'key': k, 'name': landlearn.region_name(r['edid']), 'edid': r['edid'], 'cells': r['cells'], 'things': len(r['things']),
                    'trees': fam.get('tree', {}).get('per_cell', 0), 'rocks': fam.get('rock', {}).get('per_cell', 0),
                    'plants': fam.get('plant', {}).get('per_cell', 0), 'tex': top,
                    'rough': dict((str(l), v) for l, v in r['rough'] if l in (512, 4096, 32768)),
                    'over_water': r.get('over_water', [0, 0, 0])[2] if r.get('over_water') else 0})
    out.sort(key=lambda r: -r['cells'])
    return {'state': 'ready', 'regions': out}


# ---------- the rectangle ----------

def _rect(b):
    x0, y0, x1, y1 = (int(b[k]) for k in ('x0', 'y0', 'x1', 'y1'))
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def area_view(q):
    """The rectangle's ground for the card's map: heights every 4 points (8 a cell, north up), the water, which cells
    have ground, the level a new ground would start from and what's standing there."""
    world = q['world']
    x0, y0, x1, y1 = _rect(q)
    if (x1 - x0 + 1) * (y1 - y0 + 1) > landgen.MAX_CELLS:
        raise ValueError('At most %d cells at once.' % landgen.MAX_CELLS)
    xys = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    with S._lock:
        got = S.world_cells(world, xys, things=True)
    n = 8
    W, H = (x1 - x0 + 1) * n + 1, (y1 - y0 + 1) * n + 1
    hs = [None] * (W * H)
    have, things, waters = [], 0, []
    for c in got:
        if not c.get('land') or not c.get('cell'):
            continue
        have.append([c['x'], c['y']])
        if c.get('water') is not None:
            waters.append(c['water'])
        things += sum(1 for t in c.get('things') or [] if t.get('state') != 'removed')
        h = c['land']['h']
        for r in range(0, 33, 4):
            for k in range(0, 33, 4):
                gx, gy = (c['x'] - x0) * n + k // 4, (c['y'] - y0) * n + r // 4
                hs[(H - 1 - gy) * W + gx] = round(h[r * 33 + k])
    known = [v for v in hs if v is not None]
    return {'w': W, 'h': H, 'heights': hs, 'cells': have, 'things': things, 'water': min(waters) if waters else None,
            'mean': round(sum(known) / len(known), 1) if known else 0.0, 'own': world.startswith('+C'),
            'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1}


def _area(world, rect, like):
    """landgen.make's area: the cells (under the lock), the region and what it needs of the load order."""
    GD = S.GD
    x0, y0, x1, y1 = rect
    xys = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    cells = {}
    waters = []
    for c in S.world_cells(world, xys, things=True):
        if not c.get('land') or not c.get('cell'):
            continue
        things = []
        for t in c.get('things') or []:
            if t.get('marker'):
                continue
            things.append({'key': t['key'], 'p': list(t['p']), 'state': t.get('state'), 'fx': t.get('fx'),
                           'grows': landlearn.grows(t.get('type'), (t.get('model') or '')[7:] if (t.get('model') or '').lower().startswith('meshes') else t.get('model'))})
        cells[(c['x'], c['y'])] = {'cell': c['cell'], 'land': copy.deepcopy(c['land']), 'water': c.get('water'),
                                   'things': things}
        if c.get('water') is not None:
            waters.append(c['water'])
    got = learnt()
    region = got['regions'].get(like) if got and like else None
    tex_cache = {}

    def tex_of(key):
        try:
            return land.texture_of_fid(GD, GD.from_key(key), tex_cache) or land.DEFAULT_TEXTURE
        except (KeyError, ValueError):
            return land.DEFAULT_TEXTURE
    road = None
    if region and region.get('road'):
        road = next((k for k in region['road'] if GD.from_key(k) in GD.forms), None)
    if not road:
        by = {GD.edid(f).lower(): f for f, (_i, r) in GD.forms.items() if r.tag == 'LTEX'}
        road = next((GD.key(by[e]) for e in ('ldirtpath01', 'ldirt02', 'ldirt01') if e in by), None)
    return {'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 'cells': cells, 'region': region,
            'models': got['models'] if got else {}, 'have': lambda k: GD.from_key(k) in GD.forms, 'tex_of': tex_of,
            'road_tex': road, 'water': min(waters) if waters else None}


def _stamp():
    ED = S.ED
    return (id(ED), len(ED.undo), len(ED.redo), ED.undo[-1][0] if ED.undo else None, ED.next)


LABEL = {'new': 'Make land', 'fit': 'Fit to %s', 'shapes': 'Land shapes'}


def make(body):
    """Make (or with preview: only work out) land over a rectangle: one Undo."""
    world = body['world']
    rect = _rect(body)
    if body.get('mode', 'new') == 'new' and not world.startswith('+C'):
        raise ValueError('New ground is for worldspaces of your own: in the game\'s, use Fit or Shapes.')
    with S._lock:
        stamp = _stamp()
        area = _area(world, rect, body.get('like'))
    got = landgen.make(body, area)
    if body.get('preview'):
        return {'report': got['report'], 'cells': [{'x': x, 'y': y, 'cell': area['cells'][(x, y)]['cell'], 'land': L}
                                                   for (x, y), L in got['cells'].items()],
                'items': [{'base': it['base'], 'p': it['p'], 's': it['s']} for it in got['items'][:6000]]}
    with S._lock:
        if _stamp() != stamp:                   # (something changed while it was worked out: again, as it is now)
            area = _area(world, rect, body.get('like'))
            got = landgen.make(body, area)
        changes = {}
        for xy, L in got['cells'].items():
            changes['#' + area['cells'][xy]['cell']] = L
        for m in got['moves']:
            changes[m['key']] = dict(S._ref_state(m['key']), p=m['p'])
        grid = None if world.startswith('+C') else S.GD.grid(S.GD.from_key(world))
        added = 0
        for it in got['items']:
            if world.startswith('+C'):
                cell = '%s|%d,%d' % (world, it['x'], it['y'])
            else:
                c = grid.get((it['x'], it['y']))
                if c is None:
                    continue
                cell = S.GD.key(c)
            changes[S.ED.new_key()] = {'base': it['base'], 'cell': cell, 'p': it['p'], 's': it['s']}
            added += 1
        mode = body.get('mode', 'new')
        region = area.get('region')
        label = LABEL[mode] % (landlearn.region_name(region['edid']) if region else '') if mode == 'fit' else LABEL[mode]
        label += ' (%d cells%s)' % (len(got['cells']), ', %d things' % added if added else '')
        got['report']['navmesh_moved'] = S.nav_follow_ground(changes)     # (navmeshes follow the ground: same Undo)
        S.ED.apply(label, changes)
        S.keep_recovery()
        got['report']['scattered'] = added
        return {'report': got['report'], 'edits': S.ED.summary(), 'label': label}


def feet_check(body):
    """Things in a rectangle whose foot floats over the ground or which are buried whole: {checked, floating, buried,
    keys} (the models learnt; others are not judged)."""
    world = body['world']
    rect = _rect(body)
    got = learnt()
    models = got['models'] if got else {}
    with S._lock:
        area = _area(world, rect, None)
        shapes = {}
        for (x, y), c in area['cells'].items():
            for t in c['things']:
                if t.get('state') == 'removed':
                    continue
                shapes[t['key']] = t
        G = landgen.Grid(*rect)
        for (x, y), c in area['cells'].items():
            h = c['land']['h']
            bi, bj = (x - rect[0]) * 32, (y - rect[1]) * 32
            for r in range(33):
                row = (bj + r) * G.nx + bi
                G.h[row:row + 33] = h[r * 33:(r + 1) * 33]
        out = {'checked': 0, 'floating': 0, 'buried': 0, 'keys': []}
        for key in shapes:
            e = S.ED.get(key) if key.startswith('+') else None
            try:
                state = S._ref_state(key)
                base = e['base'] if e else S.GD.key(S._base_of(key))
                model = S.GD.describe(S._base_fid(base))[3]
            except (KeyError, ValueError, AttributeError):
                continue
            shape = models.get(landlearn._norm(model))
            if not shape:
                continue
            out['checked'] += 1
            why = landgen.feet(G.at, shape, state['p'], state['s'])
            if why:
                out['floating' if why == 'float' else 'buried'] += 1
                out['keys'].append(key)
        return out


GET = {'/api/landgen/learn': learn_status, '/api/landgen/regions': regions, '/api/landgen/area': area_view}
FREE = {'/api/landgen/make': make, '/api/landgen/feet': feet_check, '/api/landgen/learn': learn_start}

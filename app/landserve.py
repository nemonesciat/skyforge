"""The server's side of land generation and shaping (landlearn.py learns, landgen.py makes): what's learnt and how far
learning has got, the regions to be like, a rectangle's ground for the Land card's map, and Make / Preview.

Learning runs as its own low-priority process (landlearn.py <job>), once a load order, kept in cache/. A Make is
worked out outside the server's lock (it can take seconds) from the ground as it was asked, then laid on as one Undo:
the cells' ground, the things standing on it moved up or down with it, the new things. If anything changed meanwhile,
it is worked out again inside the lock."""
import copy
import json
import math
import os
import re
import struct
import subprocess
import sys

import home
import hostos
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
    hostos.need_memory('land', "Learning the game's land")         # (measured needs: hostos.NEEDS_MB)
    folder, job, status = _files()
    os.makedirs(folder, exist_ok=True)
    lo = getattr(S, 'LOADOUT', None)
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': _skip(),
                   'mo2': lo.spec() if lo else None, 'out': folder, 'status': status,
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
    roads, built = [], []           # (the game's road pieces and buildings, for maps that draw on the land: New town)
    for c in got:
        if not c.get('land') or not c.get('cell'):
            continue
        have.append([c['x'], c['y']])
        if c.get('water') is not None:
            waters.append(c['water'])
        things += sum(1 for t in c.get('things') or [] if t.get('state') != 'removed')
        for t in c.get('things') or []:
            if t.get('state') == 'removed' or t.get('marker'):
                continue
            m = landlearn._norm(t.get('model'))
            if m.startswith('landscape\\roads\\'):
                roads.append([round(t['p'][0]), round(t['p'][1])])
            elif m.startswith('architecture\\') and t.get('type') == 'STAT':
                built.append([round(t['p'][0]), round(t['p'][1])])
        h = c['land']['h']
        for r in range(0, 33, 4):
            for k in range(0, 33, 4):
                gx, gy = (c['x'] - x0) * n + k // 4, (c['y'] - y0) * n + r // 4
                hs[(H - 1 - gy) * W + gx] = round(h[r * 33 + k])
    known = [v for v in hs if v is not None]
    return {'w': W, 'h': H, 'heights': hs, 'cells': have, 'things': things, 'water': min(waters) if waters else None,
            'mean': round(sum(known) / len(known), 1) if known else 0.0, 'own': world.startswith('+C'),
            'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 'roads': roads, 'built': built[:4000], 'parent': _parent_name(world)}


def _parent_name(world):
    """The world whose ground this one shows (a walled city's: Whiterun's is Tamriel), by name, or None."""
    if world.startswith('+C'):
        return None
    try:
        w = S.GD.from_key(world)
        p = S.GD.parent_world(w, 1)
        return (S.GD.name(p) or S.GD.edid(p)) if p is not None else None
    except (KeyError, ValueError):
        return None


BUILT = ('architecture\\', 'dungeons\\', 'landscape\\roads\\')    # (models whose ground the Land card keeps)


def _child_built(world, cells):
    """What's built in the walled cities that show this world's ground (Whiterun's city stands on Tamriel's ground in
    the cells it borrows): their pieces go in each cell's 'kept' list, so reshaping Tamriel there keeps the ground
    under the city too. Only the ground is kept; these things aren't moved or cleared."""
    if world.startswith('+C'):
        return
    GD = S.GD
    try:
        wfid = GD.from_key(world)
    except (KeyError, ValueError):
        return
    kids = [w for w in GD.worlds() if w != wfid and GD.parent_world(w, 1) == wfid]
    for w in kids:
        grid = GD.grid(w)
        for xy, c in cells.items():
            cc = grid.get(xy)
            if cc is None or cc in GD.land:
                continue
            for t in S.cell_things(cc):
                model = landlearn._norm(t.get('model'))
                if t.get('marker') or t.get('fx') or not model.startswith(BUILT):
                    continue
                ob = S._obnd(t.get('bkey')) if t.get('bkey') else None
                r = min(3000.0, 0.5 * math.hypot(ob[3] - ob[0], ob[4] - ob[1]) * (t.get('s') or 1.0)) if ob else 128.0
                c.setdefault('kept', []).append({'p': list(t['p']), 'r': round(r, 1), 'built': True})


def _city_cell(world, ck):
    """A walled city's own cell: in a world that borrows its parent's ground (Whiterun's, Tamriel's), a cell with
    ground of its own is the city inside the walls; the Land card keeps it whole."""
    if not ck or world.startswith('+C') or '|' in str(ck):
        return False
    try:
        GD = S.GD
        return GD.parent_world(GD.from_key(world), 1) is not None and GD.from_key(ck) in GD.land
    except (KeyError, ValueError):
        return False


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
            model = landlearn._norm(t.get('model'))
            # (what's built: its ground is kept when the Land card reshapes round it; a tester's Fit over Whiterun
            # moved the city's ground -900..+990 round its houses, walls and streets, 6 Dec 2026)
            built = model.startswith(BUILT) and not t.get('fx') and t.get('state') != 'removed'
            r = 0.0
            if built:
                ob = S._obnd(t.get('bkey')) if t.get('bkey') else None
                r = min(3000.0, 0.5 * math.hypot(ob[3] - ob[0], ob[4] - ob[1]) * (t.get('s') or 1.0)) if ob else 128.0
            things.append({'key': t['key'], 'p': list(t['p']), 's': t.get('s') or 1.0, 'state': t.get('state'),
                           'fx': t.get('fx'), 'actor': t.get('actor'), 'grows': landlearn.grows(t.get('type'), model),
                           'model': model, 'road': model.startswith('landscape\\roads\\'), 'base': t.get('bkey'),
                           'built': built, 'r': round(r, 1)})
        cells[(c['x'], c['y'])] = {'cell': c['cell'], 'land': copy.deepcopy(c['land']), 'water': c.get('water'),
                                   'things': things, 'city': _city_cell(world, c['cell'])}
        if c.get('water') is not None:
            waters.append(c['water'])
    _child_built(world, cells)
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
            'road_tex': road, 'water': min(waters) if waters else None, 'road_keys': _road_keys()}


_FOOT = {'gd': None, 'shapes': {}, 'roads': None}
FOOT_SPACING = 64.0         # (a footprint's points this far apart)
FOOT_HIGH = 300.0           # (only what is this near the model's foot: a house's walls, not its eaves)


def _foot_cache():
    if _FOOT['gd'] is not S.GD:
        _FOOT.update(gd=S.GD, shapes={}, roads=None)
    return _FOOT


def _road_keys():
    """The landscape textures that are roads or paths (by their editor IDs: LRoad..., LDirtPath..., cobbles)."""
    GD = S.GD
    F = _foot_cache()
    if F['roads'] is None:
        import re
        pat = re.compile(r'road|path|cobble', re.I)
        F['roads'] = {GD.key(f) for f, (_i, r) in GD.forms.items() if r.tag == 'LTEX' and pat.search(GD.edid(f) or '')}
    return F['roads']


def _plan(model):
    """A model's plan in its own frame: its triangles laid on a grid FOOT_SPACING across, each square's lowest and
    highest point [(x, y, zlo, zhi)], or None if it can't be read. Each model once a load."""
    shapes = _foot_cache()['shapes']
    if model in shapes:
        return shapes[model]
    got = None
    try:
        import nif
        data = S.GD.read_file('meshes\\' + model)
        lo, hi = {}, {}
        S_ = FOOT_SPACING

        def put(k, z):
            if k in lo:
                if z < lo[k]:
                    lo[k] = z
                elif z > hi[k]:
                    hi[k] = z
            else:
                lo[k] = hi[k] = z
        for sh in nif.mesh_from_nif(data, max_verts=60000):
            if sh.get('alpha') == 'fx':
                continue
            P, I = sh['p'], sh.get('i') or []
            for v in range(0, len(P) - 2, 3):
                put((int(P[v] // S_), int(P[v + 1] // S_)), P[v + 2])
            for t in range(0, len(I) - 2, 3):
                ia, ib, ic = 3 * I[t], 3 * I[t + 1], 3 * I[t + 2]
                ax, ay, az = P[ia], P[ia + 1], P[ia + 2]
                bx, by, bz = P[ib], P[ib + 1], P[ib + 2]
                cx, cy, cz = P[ic], P[ic + 1], P[ic + 2]
                i0, i1 = int(min(ax, bx, cx) // S_), int(max(ax, bx, cx) // S_)
                j0, j1 = int(min(ay, by, cy) // S_), int(max(ay, by, cy) // S_)
                if i1 - i0 < 2 and j1 - j0 < 2:
                    continue                # (small: its corners have it)
                d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(d) < 1e-6:
                    continue                # (seen edge on: its corners have it)
                for i in range(i0, i1 + 1):
                    x = (i + 0.5) * S_
                    for j in range(j0, j1 + 1):
                        y = (j + 0.5) * S_
                        u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
                        v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
                        if u < -0.02 or v < -0.02 or u + v > 1.02:
                            continue
                        put((i, j), az * u + bz * v + cz * (1 - u - v))
        if lo:
            got = [((i + 0.5) * S_, (j + 0.5) * S_, lo[(i, j)], hi[(i, j)]) for (i, j) in lo]
    except Exception:
        got = None
    shapes[model] = got
    return got


def _feet_if(body, area):
    """Make's area with footprints when Make will scatter things (they keep clear of them)."""
    if body.get('scatter', body.get('mode', 'new') != 'shapes') and float(body.get('things', 1.0)) > 0 and area.get('region') and \
            (body.get('mode', 'new') != 'shapes' or body.get('shapes')):
        return footprints(area)
    return area


def footprints(area):
    """Each standing thing that doesn't grow gets foot3d: its plan placed as it stands, [(x, y, zlo, zhi)] (the
    ground decides later which of it covers the ground). Worked out outside the lock (archives are read through
    memory maps)."""
    for c in area['cells'].values():
        for t in c['things']:
            if t.get('grows') or t.get('fx') or t.get('actor') or t.get('state') == 'removed' or not t.get('model'):
                continue
            plan = _plan(t['model'])
            if not plan:
                continue
            lo = landlearn.place_pts([(x, y, zl) for x, y, zl, _zh in plan], t['p'], t['s'])
            hi = landlearn.place_pts([(x, y, zh) for x, y, _zl, zh in plan], t['p'], t['s'])
            t['foot3d'] = [(l[0], l[1], min(l[2], h[2]), max(l[2], h[2])) for l, h in zip(lo, hi)]
    return area


def _stamp():
    ED = S.ED
    return (id(ED), len(ED.undo), len(ED.redo), ED.undo[-1][0] if ED.undo else None, ED.next)


LABEL = {'new': 'Make land', 'fit': 'Fit to %s', 'shapes': 'Land shapes'}


def make(body):
    """Make (or with preview: only work out) land over a rectangle: one Undo.
    Body: {world: "Skyrim.esm:00003C" (a worldspace key; own worlds '+C…'), x0, y0, x1, y1: cells (at most 12 x 12;
    the rectangle's edge never changes), mode: "shapes" (only the shapes, the ground round them kept) | "fit" (the
    region's roughness over the shape there, game worlds) | "new" (own worlds only), like: a region key (GET
    /api/landgen/regions), shapes: [{kind: "hill" | "mountain", at: [x, y], r: 2048, height: 1000 (over the rim; a
    second hill near one stacks)}, {kind: "plateau", at: [x, y], r | pts: [[x, y], ...] (3+), height: 600 (from the
    ground round it)}, {kind: "valley", pts: [[x, y], [x, y]], width: 2048, depth: 600}, {kind: "river" | "road",
    pts: [...]}, {kind: "lake", at: [x, y], r}], rough: 1.0, seed, scatter: true (trees, rocks as the region has them;
    default off for shapes), things: 1.0 (how many), textures: true, preview: true (work it out only, nothing changed).
    Example: {"world": "Skyrim.esm:00003C", "x0": 2, "y0": -13, "x1": 4, "y1": -11, "mode": "shapes",
    "shapes": [{"kind": "hill", "at": [12450, -49500], "r": 1500, "height": 400}]}. The report says what each shape
    made, what floats or is buried, and roads_moved when road pieces went up or down with the ground."""
    world = body['world']
    rect = _rect(body)
    if body.get('mode', 'new') == 'new' and not world.startswith('+C'):
        raise ValueError('New ground is for worldspaces of your own: in the game\'s, use Fit or Shapes.')
    with S._lock:
        stamp = _stamp()
        area = _area(world, rect, body.get('like'))
    got = landgen.make(body, _feet_if(body, area))
    floods = got['report'].get('floods')
    if floods:
        # (said, not refused, on the Land card: its own shapes are the user's call. Agents' shape_land refuses these)
        worst = max(floods.items(), key=lambda kv: kv[1]['ground_under'])
        got['report'].setdefault('warnings', []).append(
            'A cell holds one water height: in cell %s the water would also cover ground outside the %s (%d points, %d '
            'things standing there). Put it lower down to keep that dry.' % (
                worst[0], 'lake' if any(sh.get('kind') == 'lake' for sh in body.get('shapes') or []) else 'river',
                worst[1]['ground_under'], worst[1]['things_under']))
    if body.get('preview'):
        return {'report': got['report'], 'cells': [{'x': x, 'y': y, 'cell': area['cells'][(x, y)]['cell'], 'land': L}
                                                   for (x, y), L in got['cells'].items()],
                'items': [{'base': it['base'], 'p': it['p'], 's': it['s']} for it in got['items'][:6000]]}
    with S._lock:
        if _stamp() != stamp:                   # (something changed while it was worked out: again, as it is now)
            area = _area(world, rect, body.get('like'))
            got = landgen.make(body, _feet_if(body, area))
        changes = {}
        for xy, L in got['cells'].items():
            changes['#' + area['cells'][xy]['cell']] = L
        for m in got['moves']:
            changes[m['key']] = dict(S._ref_state(m['key']), p=m['p'])
        # (a river or lake above the sea: the cells it crosses get its water height, as the game's highland rivers)
        wfid = None if world.startswith('+C') else S.GD.from_key(world)
        for xy, lv in (got.get('water') or {}).items():
            ck = area['cells'][xy]['cell']
            if '|' in str(ck):
                continue
            keys = [ck]
            # (a walled city's cell that shows its parent's ground (Whiterun's outside its walls shows Tamriel's): Save
            # changes the parent's ground there too, so the parent's cell gets the water as well, or Tamriel would
            # show the river as a dry trench)
            if wfid is not None and S.GD.from_key(ck) not in S.GD.land:
                pc = S.GD.land_cell(wfid, xy[0], xy[1])
                if pc is not None and S.GD.key(pc) != ck:
                    keys.append(S.GD.key(pc))
            for k in keys:
                ci = dict(changes.get('@' + k) or S.ED.cellinfo.get('@' + k) or {})
                props = dict(ci.get('props') or {})
                props['water'] = lv
                props['has_water'] = True
                ci['props'] = props
                changes['@' + k] = ci
        if got.get('water'):
            got['report']['water_cells'] = len(got['water'])
        made = _new_things(world, got['items'] + (got.get('water_tiles') or []))
        changes.update(made)
        added = len(made)
        mode = body.get('mode', 'new')
        region = area.get('region')
        label = LABEL[mode] % (landlearn.region_name(region['edid']) if region else '') if mode == 'fit' else LABEL[mode]
        label += ' (%d cells%s)' % (len(got['cells']), ', %d things' % added if added else '')
        got['report']['navmesh_moved'] = S.nav_follow_ground(changes)     # (navmeshes follow the ground: same Undo)
        S.ED.apply(label, changes)
        S.keep_recovery()
        got['report']['scattered'] = added
        # (roads follow the ground they're on: a hill on a road lifts the road with it, and nothing had said so; an
        # agent's barrow hill raised the Helgen road by 500, 4 Dec 2026)
        names = {t['key']: str(t.get('base') or '') for c in area['cells'].values() for t in c.get('things') or []}
        roads = [m['key'] for m in got['moves'] if any(w in names.get(m['key'], '').lower() for w in ('road', 'bridge'))]
        if roads:
            got['report']['roads_moved'] = len(roads)
            got['report'].setdefault('warnings', []).append(
                '%d road pieces moved with the ground: a road through here now climbs and dips. Undo, then shape the '
                'land off the road.' % len(roads))
        if not world.startswith('+C'):
            try:                                # (beyond the world's border: the player can't go there until let)
                got['report']['beyond_border'] = len(_cells_outside(S.GD.from_key(world), rect))
            except (KeyError, ValueError):
                pass
        return {'report': got['report'], 'edits': S.ED.summary(), 'label': label}


_HERE = {}


def region_here(world, x, y):
    """The learnt region a cell of the game's world is in (its weather region, as learning chose it), or None."""
    got = learnt()
    if not got or world.startswith('+C'):
        return None
    GD = S.GD
    k = (id(GD), world)
    if k not in _HERE:
        by_cell, _regs = landlearn.climate_regions(GD, GD.from_key(world))
        _HERE[k] = {GD.cell_grid(c): GD.key(r) for c, r in by_cell.items()}
    r = _HERE[k].get((x, y))
    return r if r in got['regions'] else None


def region_at(q):
    """GET /api/landgen/here?world=&x=&y=: {key, name} of the region a point is in, or {}."""
    x, y = int(float(q['x']) // 4096), int(float(q['y']) // 4096)
    r = region_here(q['world'], x, y)
    if not r:
        return {}
    return {'key': r, 'name': landlearn.region_name(learnt()['regions'][r]['edid'])}


def _fill_rect(body):
    if body.get('kind') == 'brush':
        R = float(body.get('r') or 768)
        xs = [p[0] for p in body.get('pts') or [[0, 0]]]
        ys = [p[1] for p in body.get('pts') or [[0, 0]]]
        return (int((min(xs) - R) // 4096), int((min(ys) - R) // 4096), int((max(xs) + R) // 4096), int((max(ys) + R) // 4096))
    return _rect(body)


def scatter(body):
    """Region scatter (POST /api/landgen/scatter): the region's trees, rocks and plants over a brush stroke {kind:
    brush, pts, r} or a rectangle of cells {kind: cells, x0, y0, x1, y1} on the ground as it is; like = a region's
    key or 'here' (the one the area's middle cell is in). preview: only work it out. One Undo."""
    world = body['world']
    rect = _fill_rect(body)
    if (rect[2] - rect[0] + 1) * (rect[3] - rect[1] + 1) > landgen.MAX_CELLS:
        raise ValueError('At most %d cells at once.' % landgen.MAX_CELLS)
    like = body.get('like')
    with S._lock:
        if like == 'here':
            like = region_here(world, (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
            if not like:
                raise ValueError("This place isn't in a region learnt from the game: pick the region it should be like.")
        stamp = _stamp()
        area = _area(world, rect, like)
    if not area['cells']:
        raise ValueError("There's no ground there to scatter on.")
    got = landgen.fill(body, footprints(area))
    rep = got['report']
    if body.get('preview'):
        return {'report': rep, 'like': like,
                'items': [{'base': it['base'], 'p': it['p'], 's': it['s']} for it in got['items'][:6000]]}
    with S._lock:
        if _stamp() != stamp:               # (something changed while it was worked out: again, as it is now)
            area = _area(world, rect, like)
            got = landgen.fill(body, footprints(area))
            rep = got['report']
        changes = _new_things(world, got['items'])
        label = 'Scatter %s (%d things)' % (rep['name'], len(changes))
        rep['scattered'] = len(changes)
        if not changes:
            return {'report': rep, 'label': label, 'edits': S.ED.summary(), 'like': like, 'keys': []}
        S.ED.apply(label, changes)
        S.keep_recovery()
        return {'report': rep, 'label': label, 'edits': S.ED.summary(), 'like': like, 'keys': list(changes)}


def _new_things(world, items):
    """New references for scattered things, each in the cell it stands in: {key: state}."""
    grid = None if world.startswith('+C') else S.GD.grid(S.GD.from_key(world))
    changes = {}
    for it in items:
        if world.startswith('+C'):
            cell = '%s|%d,%d' % (world, it['x'], it['y'])
        else:
            c = grid.get((it['x'], it['y']))
            if c is None:
                continue
            cell = S.GD.key(c)
        changes[S.ED.new_key()] = {'base': it['base'], 'cell': cell, 'p': it['p'], 's': it['s']}
    return changes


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


# ---------- the border ("You cannot go that way") ----------
# A border region (REGN with record flag 0x40) keeps the player inside its areas. Tamriel's is BorderRegionSkyrim, one
# outline of 173 points (y up to ~169,850). Land made beyond it can't be walked on. The game's own way past it is
# Dawnguard's for Castle Volkihar: a border region of its own (DLC1BorderRegionSkyrim) whose area covers the new
# ground and overlaps Skyrim's, listed by the cells there (87 cells only it, 60 both). Found by a coding agent's island
# north of Winterhold, 4 Dec 2026.

BORDER_FLAG = 0x40


def _border_regions(world):
    """[(key, areas)] of the world's border regions as they are now: the load order's (unsaved changes laid over) and
    the new ones of these edits."""
    import schema
    import tes4
    gd = S.GD
    out = []
    for f, (i, rec) in gd.forms.items():
        if rec.tag != 'REGN' or not rec.flags & BORDER_FLAG:
            continue
        fields = list(tes4.iter_subrecords(gd.plugins[i].data(rec)))
        w = dict(fields).get('WNAM')
        if not w or gd.to_global(i, struct.unpack_from('<I', w)[0]) != world:
            continue
        key = gd.key(f)
        e = S.ED.records.get('%' + key) or {}
        out.append((key, e['_areas'] if e.get('_areas') is not None else schema.regn_areas(fields)))
    for k, e in S.ED.records.items():
        if e.get('_type') == 'REGN' and e.get('_border') and e.get('_world') == S.GD.key(world) and e.get('_areas'):
            out.append((k[1:], e['_areas']))
    return out


def _inside(x, y, pts):
    n, hit = len(pts), False
    for k in range(n):
        (ax, ay), (bx, by) = pts[k], pts[(k + 1) % n]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def _cells_outside(world, rect):
    """The grid cells of the rectangle with a point (corners, middle) no border region's area holds."""
    areas = [a['points'] for _k, aa in _border_regions(world) for a in aa if len(a['points']) >= 3]
    x0, y0, x1, y1 = rect
    out = []
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            pts = [(x * 4096 + dx, y * 4096 + dy) for dx in (16, 2048, 4080) for dy in (16, 2048, 4080)]
            if any(not any(_inside(px, py, a) for a in areas) for px, py in pts):
                out.append((x, y))
    return out


def border_view(q):
    """GET /api/border?world=&x0=&y0=&x1=&y1=: {regions: [{key, edid, areas}], outside: [[x, y]...] cells of the
    rectangle the player can't reach (beyond every border region)}."""
    world = S.GD.from_key(q['world'])
    with S._lock:
        regs = _border_regions(world)
        out = _cells_outside(world, _rect(q)) if 'x0' in q else []
    edid = lambda k: (S.ED.records.get('%' + k) or {}).get('EDID') or S.GD.edid(S.GD.from_key(k))
    return {'regions': [{'key': k, 'edid': edid(k), 'areas': len(a), 'mine': k == (_own_border(world) or ('', ''))[0]}
                        for k, a in regs], 'outside': [list(c) for c in out]}


def _own_border(world):
    """(record key, edits key) of the plugin's own border region for the world: a new one of these edits, or one the
    active file has saved (it made it: its editor ID is the plugin's '<stem>BorderRegion…'). None if there's none."""
    wkey = S.GD.key(world)
    for k, e in S.ED.records.items():
        if e.get('_type') == 'REGN' and e.get('_border') and e.get('_world') == wkey:
            return k[1:], k
    stem = re.sub(r'[^A-Za-z0-9]', '', os.path.splitext(S.ACTIVE or '')[0]).lower()
    name = (S.ACTIVE or '').lower()
    act = next((i for i, n in enumerate(S.GD.names) if n.lower() == name), None) if name else None
    if act is None or not stem:
        return None
    for k, _areas in _border_regions(world):
        if k.startswith('+R'):
            continue
        f = S.GD.from_key(k)
        if S.GD.forms[f][0] == act and (S.GD.edid(f) or '').lower().startswith(stem + 'borderregion'):
            return k, '%' + k
    return None


def border_open(body):
    """POST /api/border/open {world, x0, y0, x1, y1}: the player may go over the rectangle: an area round it with
    `margin` cells of sea all round (default 2, inside the world's bounds), and as far again as `reach` (default 2
    cells) toward the world's middle, so it meets the world's border and the sea between can be crossed) in the plugin's own border region (made once, a copy of the world's biggest, as Dawnguard's), and
    every game cell there listing that region. One Undo. Nothing to do when it's all inside already."""
    import cellprops
    if body['world'].startswith('+C'):
        raise ValueError('A worldspace of your own has no border region: you can go anywhere in it.')
    rect = _rect(body)
    with S._lock:
        world = S.GD.from_key(body['world'])
        regs = _border_regions(world)
        if not regs:
            raise ValueError('%s has no border region: nothing stops the player there.' % S.GD.edid(world))
        outside = _cells_outside(world, rect)
        if not outside:
            return {'done': False, 'why': 'The player can already go everywhere there.'}
        x0, y0, x1, y1 = rect
        reach = int(body.get('reach', 2))
        # (open sea all round, `margin` cells: the area ending at the land's last cell left a wall just off the shore,
        # met swimming round a coding agent's island, 4 Dec 2026), kept inside the world's own bounds (NAM0 / NAM9)
        margin = int(body.get('margin', 2))
        x0, y0, x1, y1 = x0 - margin, y0 - margin, x1 + margin, y1 + margin
        wf = S.GD.fields(world)
        if wf.get('NAM0') and wf.get('NAM9'):
            lo, hi = struct.unpack('<2f', wf['NAM0'][:8]), struct.unpack('<2f', wf['NAM9'][:8])
            x0, y0 = max(x0, int(lo[0] // 4096)), max(y0, int(lo[1] // 4096))
            x1, y1 = min(x1, int(hi[0] // 4096) - 1), min(y1, int(hi[1] // 4096) - 1)
        # (stretched toward the middle of the world's main border, so the new area overlaps it)
        main_key, main = max(regs, key=lambda r: sum(len(a['points']) for a in r[1]))
        mp = [p for a in main for p in a['points']]
        mx, my = sum(p[0] for p in mp) / len(mp), sum(p[1] for p in mp) / len(mp)
        cx, cy = (x0 + x1 + 1) * 2048, (y0 + y1 + 1) * 2048
        if abs(cx - mx) >= abs(cy - my):
            x0, x1 = (x0 - reach, x1) if cx > mx else (x0, x1 + reach)
        else:
            y0, y1 = (y0 - reach, y1) if cy > my else (y0, y1 + reach)
        area = {'edge': 0, 'points': [[x0 * 4096, y0 * 4096], [(x1 + 1) * 4096, y0 * 4096],
                                       [(x1 + 1) * 4096, (y1 + 1) * 4096], [x0 * 4096, (y1 + 1) * 4096]]}
        stem = re.sub(r'[^A-Za-z0-9]', '', os.path.splitext(S.ACTIVE or S.NEW_NAME or 'Mod')[0]) or 'Mod'
        own = _own_border(world)
        changes = {}
        if own:
            rkey, mine = own
            e = dict(S.ED.records.get(mine) or {})
            e['_areas'] = list(dict(regs)[rkey]) + [area]
        else:
            edid = stem + 'BorderRegion'
            n = 1
            while S._edid_taken(edid):
                n += 1
                edid = '%sBorderRegion%d' % (stem, n)
            rkey = S.ED.new_record_key()
            mine = '%' + rkey
            e = {'_from': main_key, '_type': 'REGN', 'EDID': edid, '_border': True, '_world': body['world'],
                 '_areas': [area]}
        changes[mine] = e
        grid = S.GD.grid(world)
        listed = 0
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                c = grid.get((x, y))
                if c is None:
                    continue
                ck = S.GD.key(c)
                now = cellprops.current(S.GD, S.ED, ck)
                if rkey in now['regions']:
                    continue
                ci = dict(S.ED.cellinfo.get('@' + ck) or {})
                props = dict(ci.get('props') or {})
                props['regions'] = list(now['regions']) + [rkey]
                ci['props'] = props
                changes['@' + ck] = ci
                listed += 1
        S.ED.apply('Let the player go there (%d cells)' % len(outside), changes)
        S.keep_recovery()
        edid = e.get('EDID') or S.GD.edid(S.GD.from_key(rkey))
        return {'done': True, 'region': rkey, 'edid': edid, 'outside_before': len(outside), 'cells_listed': listed,
                'area': area, 'edits': S.ED.summary()}


GET = {'/api/landgen/learn': learn_status, '/api/landgen/regions': regions, '/api/landgen/area': area_view,
       '/api/landgen/here': region_at, '/api/border': border_view}
FREE = {'/api/landgen/make': make, '/api/landgen/feet': feet_check, '/api/landgen/learn': learn_start,
        '/api/landgen/scatter': scatter, '/api/border/open': border_open}

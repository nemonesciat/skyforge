"""A whole world of one's own dressed with trees, plants and rocks as the game's regions are (a height-map world, 6 Dec 2026:
"set trees and plants and rocks, textures, etc, make it look good").

Skyrim's regions hold 25-45 things a cell, so a dressed world of ~8,500 land cells is ~300,000 placed things: far too
many for the unsaved edits (rewritten into recovery.json after every change; FOLab's Waikiki taught that one huge file
saved on every edit costs seconds an edit). So, as relief.py keeps a world's heights, the things live in a file of their
own beside the work (home/worlds/<id>.things) and the place holds only its id ('dress'). A file is never changed once
made: dressing again makes a new one (Undo puts the old id back).

Each thing has a key of its own, '+D<file id>|x,y#n' (the n-th thing of cell x, y of that file), so it is selected,
moved, deleted and given properties like any placed thing: the change goes into the edits (Edits.dress) and wins over
the file; deleted = {'removed': True}. A key of a file the world no longer uses (dressed again) is left alone.

The file: b'SFTH', a uint32 header length, the header (JSON: bases (record keys), cells, count, made), then the cell
index (int16 x, int16 y, uint32 first, uint32 count; cells in order), then the things (REC: uint16 base, float32
x y z, int16 rx ry (1/10,000 radian), uint16 rz (a whole turn in 65,536), uint16 scale (1/1,000)), cell by cell.

Placing: by height bands as relief.paint ([{region, from, to, fade, density, wade}], heights over the sea), each band
scattering as that region does (landgen.region_scatter: its things' slope preferences, spacing, groves, scale, each
seated by its model's foot), in tiles of TILE x TILE cells with a cell's margin of ground round them so slopes and feet
are right at the edges; a palette replaces a family of the region's things by one's own (the data plugin's trees).
Kept off: water deeper than a band wades, road textures, what already stands there (its footprint), rectangles kept
for towns. Standard library; numpy, when there, only finds the dry tiles faster."""
import json
import math
import os
import random
import struct
import time

import home
import relief

MAGIC = b'SFTH'
REC = struct.Struct('<H3fhhHH')
CELLREC = struct.Struct('<hhII')
ON_GROUND = 48.0                # (a thing's origin higher than this over the ground under it isn't standing on it)
WADE_SLACK = 16.0               # (how much deeper than its band wades a thing's spot may be: the ground's own steps)
TILE = 4                        # (cells a side a piece is worked out in; with a cell's margin round it)
ROT = 10000.0
TURN = 65536.0 / (2 * math.pi)
_CACHE = {}


def path_of(did):
    if not did or any(ch in str(did) for ch in '\\/:.|#'):
        raise ValueError('Not a world dressing: %r' % did)
    return os.path.join(relief.folder(), '%s.things' % did)


def new_id():
    did = time.strftime('d%Y%m%d%H%M%S')
    n = 0
    while os.path.exists(path_of(did if not n else '%s%d' % (did, n))):
        n += 1
    return did if not n else '%s%d' % (did, n)


# ---------- keys ----------

def key_of(did, x, y, n):
    return '+D%s|%d,%d#%d' % (did, x, y, n)


def parse(key):
    """(file id, x, y, n) of a dressed thing's key, or None."""
    if not isinstance(key, str) or not key.startswith('+D') or '|' not in key or '#' not in key:
        return None
    try:
        did, rest = key[2:].split('|', 1)
        xy, n = rest.split('#', 1)
        x, y = xy.split(',')
        return did, int(x), int(y), int(n)
    except ValueError:
        return None


def world_of(ed, did):
    """The place key of the world of one's own using this dressing, or None."""
    for k, pl in ed.places.items():
        if pl.get('kind') == 'world' and pl.get('dress') == did:
            return k
    return None


# ---------- the file ----------

class Dressing:
    def __init__(self, head, index, data):
        self.head = head
        self.bases = head['bases']
        self.index = index              # {(x, y): (first, count)}
        self.data = data
        self.count = len(data) // REC.size

    def cell(self, x, y):
        """[(n, base key, p, s)] of cell x, y."""
        got = self.index.get((x, y))
        if not got:
            return []
        first, count = got
        out = []
        for n, rec in enumerate(REC.iter_unpack(self.data[first * REC.size:(first + count) * REC.size])):
            out.append((n, self.bases[rec[0]], unpack_p(rec), rec[7] / 1000.0))
        return out

    def one(self, x, y, n):
        got = self.index.get((x, y))
        if not got or not 0 <= n < got[1]:
            return None
        rec = REC.unpack_from(self.data, (got[0] + n) * REC.size)
        return self.bases[rec[0]], unpack_p(rec), rec[7] / 1000.0

    def records(self):
        """Every thing: (x, y, n, base index, raw record) in file order (for Save and LOD: no decoding asked)."""
        for (x, y), (first, count) in sorted(self.index.items(), key=lambda kv: kv[1][0]):
            for n in range(count):
                yield x, y, n, (first + n) * REC.size


def unpack_p(rec):
    return [rec[1], rec[2], rec[3], rec[4] / ROT, rec[5] / ROT, rec[6] / TURN]


def pack(bi, p, s):
    rz = int(round((p[5] % (2 * math.pi)) * TURN)) % 65536
    clamp = lambda v: max(-32767, min(32767, int(round(v * ROT))))
    return REC.pack(bi, p[0], p[1], p[2], clamp(p[3]), clamp(p[4]), rz, max(1, min(65535, int(round(s * 1000)))))


def write(did, head, cells):
    """cells {(x, y): [(base index, p, s)]}; head holds 'bases'. Returns the path."""
    os.makedirs(relief.folder(), exist_ok=True)
    order = sorted(cells, key=lambda c: (c[1], c[0]))
    index, body, first = [], [], 0
    for xy in order:
        things = cells[xy]
        if not things:
            continue
        index.append(CELLREC.pack(xy[0], xy[1], first, len(things)))
        body.extend(pack(bi, p, s) for bi, p, s in things)
        first += len(things)
    head = dict(head, cells=len(index), count=first)
    hb = json.dumps(head).encode('utf-8')
    p = path_of(did)
    with open(p + '.part', 'wb') as f:
        f.write(MAGIC + struct.pack('<I', len(hb)) + hb)
        f.write(b''.join(index))
        f.write(b''.join(body))
    home.replace(p + '.part', p)
    _CACHE.pop(did, None)
    return p


def load(did):
    got = _CACHE.get(did)
    if got is not None:
        return got
    p = path_of(did)
    if not os.path.exists(p):
        raise ValueError('The things of this world are missing (%s).' % p)
    with open(p, 'rb') as f:
        raw = f.read()
    if raw[:4] != MAGIC:
        raise ValueError('%s is not a world dressing.' % p)
    n = struct.unpack_from('<I', raw, 4)[0]
    head = json.loads(raw[8:8 + n].decode('utf-8'))
    at = 8 + n
    index = {}
    for k in range(head['cells']):
        x, y, first, count = CELLREC.unpack_from(raw, at + k * CELLREC.size)
        index[(x, y)] = (first, count)
    at += head['cells'] * CELLREC.size
    got = Dressing(head, index, raw[at:at + head['count'] * REC.size])
    _CACHE[did] = got
    return got


# ---------- the edits laid over the file ----------

def file_state(ed, key):
    """A dressed thing as its file has it: {base, cell, p, s} (KeyError when there's no such thing)."""
    got = parse(key)
    if not got:
        raise KeyError(key)
    did, x, y, n = got
    w = world_of(ed, did)
    if w is None:
        raise KeyError('%s is gone (its world was dressed again, or undone)' % key)
    one = load(did).one(x, y, n)
    if one is None:
        raise KeyError(key)
    return {'base': one[0], 'cell': '%s|%d,%d' % (w, x, y), 'p': list(one[1]), 's': one[2]}


def state(ed, key):
    """A dressed thing's whole state now: the edits' (moved, deleted, given properties) over the file's."""
    cur = getattr(ed, 'dress', {}).get(key)
    if cur is not None:
        return dict(cur)
    return file_state(ed, key)


def _overrides(ed, did):
    pre = '+D%s|' % did
    return {k: v for k, v in getattr(ed, 'dress', {}).items() if k.startswith(pre)}


def cell_things(ed, wkey, pl, x, y):
    """[(key, state)] of a cell of a dressed world as it should be drawn and saved: the file's things less those the
    edits changed, and those the edits put in this cell (moved here, or changed where they were)."""
    did = pl.get('dress')
    if not did:
        return []
    over = _overrides(ed, did)
    ck = '%s|%d,%d' % (wkey, x, y)
    out = []
    for n, base, p, s in load(did).cell(x, y):
        k = key_of(did, x, y, n)
        if k not in over:
            out.append((k, {'base': base, 'cell': ck, 'p': p, 's': s}))
    for k, v in over.items():
        if v.get('cell') == ck and not v.get('removed'):
            out.append((k, dict(v)))
    return out


def every(ed, wkey, pl):
    """Every dressed thing of a world now: (key, base key, p, s) (far-off objects, counts). The file's untouched ones
    first, then the changed ones."""
    did = pl.get('dress')
    if not did:
        return
    over = _overrides(ed, did)
    d = load(did)
    for x, y, n, at in d.records():
        k = key_of(did, x, y, n)
        if k in over:
            continue
        rec = REC.unpack_from(d.data, at)
        yield k, d.bases[rec[0]], unpack_p(rec), rec[7] / 1000.0
    for k, v in over.items():
        if not v.get('removed') and str(v.get('cell', '')).startswith(wkey + '|'):
            yield k, v['base'], list(v['p']), v.get('s', 1.0)


# ---------- palettes: one's own things in place of a family of the region's ----------

def palette_entry(v):
    """A palette's value: a weight, or {weight (or share), scale: [lo, hi] or "lo-hi", family: tree | rock | plant}."""
    if isinstance(v, dict):
        w = float(v.get('weight', v.get('share', 1.0)))
        sc = v.get('scale')
        if isinstance(sc, str):
            sc = [float(x) for x in sc.replace(' ', '').split('-')[:2]]
        if sc is not None:
            sc = [float(x) for x in (sc if isinstance(sc, (list, tuple)) else [sc, sc])]
            if len(sc) == 1:
                sc = sc * 2
            if not 0.05 <= min(sc) <= max(sc) <= 20:
                raise ValueError('A palette scale is a range like [0.8, 1.3] (0.05 to 20).')
        placing(v), count_range(v.get('count')) if v.get('hang') else None, \
            depth_range(v.get('depth')) if v.get('place') == 'water' else None
        fam = v.get('family')
        if fam not in (None, 'tree', 'rock', 'plant'):
            raise ValueError('A palette family is tree, rock or plant.')
        return w, sc, fam
    return float(v), None, None


def placing(v):
    """How a palette's thing is placed: 'with' (one at the foot of each of another), 'hang' (a few in each of another's
    crown), 'span' (from one of another to the next), 'water' (on the water's face), or 'ground' (by share)."""
    if not isinstance(v, dict):
        return 'ground'
    for k in ('with', 'hang', 'span'):
        if v.get(k):
            return k
    pl = v.get('place') or 'ground'
    if pl not in ('ground', 'water'):
        raise ValueError('A palette place is ground or water.')
    return pl


def count_range(v):
    """How many hang in each (hang): n, [lo, hi] or "lo-hi"; 1 to 3 when not said."""
    if v is None:
        return (1, 3)
    if isinstance(v, str):
        v = v.replace(' ', '').split('-')
    v = [int(x) for x in (v if isinstance(v, (list, tuple)) else [v, v])][:2]
    v = v * 2 if len(v) == 1 else v
    if not 0 <= v[0] <= v[1] <= 12:
        raise ValueError('A hang count is 0 to 12 a tree, e.g. [1, 3].')
    return (v[0], v[1])


def depth_range(v):
    """How deep the water may be under what floats on it: [lo, hi] or "lo-hi"; 20 to 300 when not said."""
    if v is None:
        return (20.0, 300.0)
    if isinstance(v, str):
        v = v.replace(' ', '').split('-')
    v = [float(x) for x in (v if isinstance(v, (list, tuple)) else [0, v])][:2]
    if len(v) < 2 or not 0 <= v[0] <= v[1]:
        raise ValueError('A water depth is a range like [20, 300].')
    return (v[0], v[1])


def with_palette(region, models, palette, mode, things_of, wall=None):
    """A copy of a learnt region whose things include a palette's. palette {base key: weight or {weight, scale,
    family}} (palette_entry); things_of(key) -> {model, family, type, shape} of a base. mode 'replace': for each
    family the palette has, the region's things of that family give way, the palette's sharing their number a cell by
    weight; 'all': all the region's things give way, the palette's sharing the region's whole number a cell by weight
    (shares of everything placed, trees, rocks and plants together); 'add': the palette's added, a weight being things
    a cell. Each palette thing grows where the region's own of its family grow (their slopes and wetness), as deep
    and as far apart (rocks at least 0.6 of their own reach); sized within its scale range when it has one (giants), else round 1. Returns (region, models)."""
    if not palette:
        return region, models
    if mode not in ('replace', 'all', 'add'):
        raise ValueError('palette_mode is replace, all or add.')
    region = dict(region)
    orig = dict(region.get('things') or {})
    things = dict(orig)
    models = dict(models)
    mine = {}
    for key, v in palette.items():
        w, sc, fam = palette_entry(v)
        t = things_of(key)
        if not t or not t.get('shape') or not t['shape'].get('foot'):
            raise ValueError('%s has no model Skyforge can seat on the ground (no mesh, or one it can\'t read).' % key)
        mine[key] = dict(t, weight=w, range=sc, family=fam or t['family'])
        models[t['model']] = t['shape']
    fams = {}
    for k, t in orig.items():
        fams.setdefault(t['family'], []).append(t)
    nb = len(region.get('slopes') or [1.0])
    everything = sum(t['per_cell'] for t in orig.values()) or \
        sum(f.get('per_cell', 0.0) for f in (region.get('families') or {}).values()) or 1.0
    if mode == 'all':
        things = {}
    wall = wall or sum(t['weight'] for t in mine.values()) or 1.0
    for fam in sorted({t['family'] for t in mine.values()}):
        own = fams.get(fam) or []
        total = sum(t['per_cell'] for t in own) or (region.get('families') or {}).get(fam, {}).get('per_cell', 0.0) or 1.0
        n = sum(float(t['n']) for t in own)
        if own and n > 0:
            slope = [sum(t['slope'][b] for t in own if b < len(t['slope'])) / n
                     for b in range(max(len(t['slope']) for t in own))]
            wet = [sum(t['wet'][w] for t in own) / n for w in range(3)]
            wsum = sum(t['per_cell'] for t in own) or 1.0
            avg = lambda f, d=0.0: sum((t.get(f) or d) * t['per_cell'] for t in own) / wsum
            depth, near, lean = avg('depth'), avg('near', 200.0), avg('lean')
            sd = sum((t['scale'][1] if t.get('scale') else 0.1) * t['per_cell'] for t in own) / wsum
        else:
            slope = list(region.get('slopes') or [1.0 / nb] * nb)
            wet, depth, near, lean, sd = [0.0, 0.2, 1.0], 8.0, 200.0, 0.0, 0.1
        if mode == 'replace':
            for k in [k for k, t in things.items() if t['family'] == fam]:
                del things[k]
        ws = [t for t in mine.values() if t['family'] == fam]
        wtot = sum(t['weight'] for t in ws) or 1.0
        for t in ws:
            per = t['weight'] if mode == 'add' else everything * t['weight'] / wall if mode == 'all' else \
                total * t['weight'] / wtot
            if t['range']:
                lo, hi = t['range']
                scale = [round((lo + hi) / 2.0, 3), round((hi - lo) / 4.0, 3)]
            else:
                scale = [1.0, round(min(0.25, sd), 3)]
            N = 1000.0
            gap = near * scale[0]
            if fam == 'rock':           # (rocks no nearer than their own reach: a mountain cliff isn't a pebble)
                gap = max(gap, 0.6 * float(t['shape'].get('r') or 0.0) * scale[0])
            things[t['key']] = {'n': N, 'cells': 1, 'per_cell': round(per, 3), 'type': t.get('type'), 'family': fam,
                                'model': t['model'], 'slope': [v * N for v in slope], 'relief': [], 'wet': [v * N for v in wet],
                                'scale': scale, 'depth': depth, 'lean': lean, 'near': round(gap, 1),
                                'float': 0, 'buried': 0, 'edid': t.get('edid', ''), 'palette': True}
    region['things'] = things
    fam_tot = {}
    for t in things.values():
        fam_tot[t['family']] = fam_tot.get(t['family'], 0.0) + t['per_cell']
    region['families'] = {f: dict((region.get('families') or {}).get(f) or {'clump': 1.0}, per_cell=round(v, 2))
                          for f, v in fam_tot.items()}
    return region, models


# ---------- dressing ----------

def band_weight(over, b):
    lo, hi, fade = float(b.get('from', -1e9)), float(b.get('to', 1e9)), max(1.0, float(b.get('fade', 500)))
    if over < lo:
        return max(0.0, 1 - (lo - over) / fade)
    if over > hi:
        return max(0.0, 1 - (over - hi) / fade)
    return 1.0


def _tiles(r):
    out = []
    for ty in range(r.y0, r.y0 + r.rows, TILE):
        for tx in range(r.x0, r.x0 + r.cols, TILE):
            out.append((tx, ty, min(tx + TILE - 1, r.x0 + r.cols - 1), min(ty + TILE - 1, r.y0 + r.rows - 1)))
    return out


def _cell_tops(r):
    """{(x, y): the highest point of the cell} from the heights file (numpy when there)."""
    try:
        import numpy as np
        a = np.frombuffer(r.h, dtype=np.float32).reshape(r.rows * 32 + 1, r.width)
        out = {}
        for j in range(r.rows):
            band = a[j * 32:j * 32 + 33]
            tops = [float(band[:, i * 32:i * 32 + 33].max()) for i in range(r.cols)]
            for i, t in enumerate(tops):
                out[(r.x0 + i, r.y0 + j)] = t
        return out
    except ImportError:
        return {(x, y): max(r.cell(x, y)) for x in range(r.x0, r.x0 + r.cols) for y in range(r.y0, r.y0 + r.rows)}


def land_tiles(r, water, wade):
    """The tiles with some ground over water - wade."""
    if water is None:
        return _tiles(r)
    tops = _cell_tops(r)
    lim = water - wade
    return [t for t in _tiles(r) if any(tops.get((x, y), -1e9) > lim for x in range(t[0], t[2] + 1)
                                        for y in range(t[1], t[3] + 1))]


def dress(r, water, bands, snap, keep_out=(), seed=0, progress=None, tiles=None, road_tex=None):
    """The things of a whole world (or of `tiles`, for a preview). r: relief.Relief; water: the sea's height or None;
    bands: [{name, region, models, from, to, fade, density, wade}] (heights over the sea); snap: what the edits have
    there {land: {(x, y): land.decode's shape} (ground brushed by hand), things: {(x, y): [thing]} (landserve._area's
    shape, with foot3d where known)}; keep_out [[x0, y0, x1, y1]] in game units; road_tex: (keys, shares, w, n,
    road key indexes) of the painted ground (relief.textures) or None.
    Returns {cells: {(x, y): [(base key, p, s, band)]}, counts, seconds}."""
    import landgen
    import landlearn as LL
    t0 = time.time()
    sea = water if water is not None else 0.0
    max_wade = max([float(b.get('wade') or 0) for b in bands] or [0.0])
    todo = tiles if tiles is not None else land_tiles(r, water, max_wade)
    out = {}
    done_items = {}                 # {(x, y): [(px, py)]}: what earlier tiles put there, kept clear of
    counts = {'bands': [{'name': b.get('name'), 'things': 0, 'families': {}} for b in bands], 'bases': {}, 'tiles': len(todo),
              'too_deep': 0, 'companions_missed': 0}
    PT = landgen.PT
    for ti, (tx0, ty0, tx1, ty1) in enumerate(todo):
        if progress:
            progress(ti, len(todo), 'Cells %d,%d to %d,%d' % (tx0, ty0, tx1, ty1))
        rng = random.Random(seed * 1000003 + (tx0 - r.x0) * 7919 + (ty0 - r.y0))
        gx0, gy0 = max(r.x0, tx0 - 1), max(r.y0, ty0 - 1)
        gx1, gy1 = min(r.x0 + r.cols - 1, tx1 + 1), min(r.y0 + r.rows - 1, ty1 + 1)
        G = landgen.Grid(gx0, gy0, gx1, gy1)
        nx, ny = G.nx, G.ny
        c0 = (gx0 - r.x0) * 32
        for j in range(ny):
            at = ((gy0 - r.y0) * 32 + j) * r.width + c0
            G.h[j * nx:(j + 1) * nx] = r.h[at:at + nx]
        cells = {}
        for x in range(gx0, gx1 + 1):
            for y in range(gy0, gy1 + 1):
                L = snap['land'].get((x, y))
                if L and L.get('h'):
                    bi, bj = (x - gx0) * 32, (y - gy0) * 32
                    for rr in range(33):
                        G.h[(bj + rr) * nx + bi:(bj + rr) * nx + bi + 33] = L['h'][rr * 33:(rr + 1) * 33]
                cells[(x, y)] = {'things': snap['things'].get((x, y)) or [], 'land': {'hide': (L or {}).get('hide', 0)}}
        N = nx * ny
        # (points: only this tile's own, each cell's south-west 32 x 32: the north and east edge are the next tile's)
        own = bytearray(N)
        i_lo, i_hi = (tx0 - gx0) * 32, (tx1 + 1 - gx0) * 32
        j_lo, j_hi = (ty0 - gy0) * 32, (ty1 + 1 - gy0) * 32
        for j in range(j_lo, j_hi):
            own[j * nx + i_lo:j * nx + i_hi] = b'\x01' * (i_hi - i_lo)
        # (roads: painted road textures, and road meshes and buildings by their footprints, as region scatter)
        road = [0.0] * N
        if road_tex:
            keys, data, w, n_, ridx = road_tex
            plane = w * n_
            for j in range(j_lo, j_hi):
                row = ((gy0 - r.y0) * 32 + j) * w + c0
                for i in range(i_lo, i_hi):
                    if sum(data[k * plane + row + i] for k in ridx) > 96:
                        road[j * nx + i] = 1.0
        for (x, y), L in snap['land'].items():
            if gx0 <= x <= gx1 and gy0 <= y <= gy1 and L.get('q') and snap.get('road_keys'):
                bi, bj = (x - gx0) * 32, (y - gy0) * 32
                for rr in range(33):
                    for kk in range(33):
                        if LL.top_texture(L, rr, kk) in snap['road_keys']:
                            road[(bj + rr) * nx + bi + kk] = 1.0
        area = {'cells': cells}
        existing, blocked, _have = landgen.standing(G, area)
        for (x, y) in cells:
            for px, py in done_items.get((x, y), ()):
                existing.append((px, py, 64.0))
        for k0, l0, k1, l1 in keep_out or ():
            a0, a1 = min(k0, k1), max(k0, k1)
            b0, b1 = min(l0, l1), max(l0, l1)
            for j in range(max(0, int(math.floor(b0 / PT)) - G.Y0), min(ny - 1, int(math.ceil(b1 / PT)) - G.Y0) + 1):
                for i in range(max(0, int(math.floor(a0 / PT)) - G.X0), min(nx - 1, int(math.ceil(a1 / PT)) - G.X0) + 1):
                    blocked[j * nx + i] = 1
        for bn, b in enumerate(bands):
            wade = float(b.get('wade') or 0)
            for c in cells.values():
                c['water'] = None if water is None else water - wade
            inside = [0] * N
            any_in = False
            for n in range(N):
                if not own[n]:
                    continue
                wgt = band_weight(G.h[n] - sea, b)
                if wgt >= 1 or (wgt > 0 and rng.random() < wgt):
                    inside[n] = 1
                    any_in = True
            if not any_in:
                continue
            area_b = {'cells': cells, 'models': b['models'], 'have': b.get('have') or (lambda k: True)}
            got = landgen.region_scatter(G, area_b, b['region'], inside, rng, float(b.get('density', 1.0)),
                                         road_mask=road, existing=existing, blocked=blocked, clump_seed=seed + bn * 101)
            bc = counts['bands'][bn]
            trees = []                  # (what this band put here that lianas may be strung between)
            for it in got['items']:
                xy = (it['x'], it['y'])
                if not (r.x0 <= xy[0] < r.x0 + r.cols and r.y0 <= xy[1] < r.y0 + r.rows):
                    continue                # (nudged past the world's edge: no cell there to stand in)
                if water is not None and too_deep(water - grid_ground(G, it['p'][0], it['p'][1]), wade):
                    counts['too_deep'] += 1     # (nudged off its point into deeper water than the band wades)
                    continue
                out.setdefault(xy, []).append((it['base'], it['p'], it['s'], bn))
                existing.append((it['p'][0], it['p'][1], 64.0))
                done_items.setdefault(xy, []).append((it['p'][0], it['p'][1]))
                bc['things'] += 1
                bc['families'][it['family']] = bc['families'].get(it['family'], 0) + 1
                counts['bases'][it['base']] = counts['bases'].get(it['base'], 0) + 1
                for choices, crange in (b.get('companions') or {}).get(it['base'], ()):
                    ck, cshape = rng.choice(choices)
                    got_c = _companion(G, it['p'], ck, cshape, crange, rng, landgen)
                    if got_c is None:
                        counts['companions_missed'] += 1
                        continue
                    _put(out, xy, (ck, got_c[0], got_c[1], bn), bc, 'with', counts)
                hangs = (b.get('hangs') or {}).get(it['base'])
                if hangs:
                    tshape = _shape_of(b, it['base'])
                    for choices, crange, (nlo, nhi) in hangs:
                        for _k in range(rng.randint(nlo, nhi)):
                            ck, cshape = rng.choice(choices)
                            got_h = hang(grid_ground, G, it['p'], it['s'], tshape, cshape, crange, rng)
                            hxy = None if got_h is None else \
                                (int(math.floor(got_h[0][0] / 4096.0)), int(math.floor(got_h[0][1] / 4096.0)))
                            if hxy and r.x0 <= hxy[0] < r.x0 + r.cols and r.y0 <= hxy[1] < r.y0 + r.rows:
                                _put(out, hxy, (ck, got_h[0], got_h[1], bn), bc, 'hang', counts)
                if b.get('spans'):
                    trees.append((it['base'], it['p'], it['s'], xy))
            for choices, crange, targets, chance in b.get('spans') or ():
                for ck, q, s, xy in strings(trees, targets, choices, crange, chance, rng, lambda k: _shape_of(b, k),
                                         lambda x, y: grid_ground(G, x, y)):
                    _put(out, xy, (ck, q, s, bn), bc, 'span', counts)
            for ck, cshape, crange, rate, dr in b.get('floats') or ():
                for q, s, xy in floating(G, r, water, sea, b, (tx0, ty0, tx1, ty1), ck, cshape, crange, rate, dr,
                                         blocked, existing, rng):
                    _put(out, xy, (ck, q, s, bn), bc, 'water', counts)
        # (what earlier tiles put more than a tile's width away is never near again)
        for xy in [xy for xy in done_items if xy[1] < ty0 - 1]:
            del done_items[xy]
        time.sleep(0)               # (the editor's other requests get their turn)
    counts['things'] = sum(len(v) for v in out.values())
    counts['seconds'] = round(time.time() - t0, 1)
    return {'cells': out, 'counts': counts}


def _companion(G, p, key, shape, rng_scale, rng, landgen):
    """A thing placed with another (a giant tree's roots at its foot): at the same spot, turned at random, sized within
    its range, seated by its own foot. (p, s), or None when it would float or be buried there."""
    lo, hi = rng_scale or (1.0, 1.0)
    s = round(rng.uniform(lo, hi), 3)
    rz = rng.uniform(0, 2 * math.pi)
    height = (shape['hi'] - shape['lo']) * s
    z = landgen.seat(G, shape, p[0], p[1], 0.0, 0.0, rz, s, max(2.0, min(16.0, height * 0.1)))
    q = [round(p[0], 2), round(p[1], 2), round(z, 2), 0.0, 0.0, round(rz, 4)]
    if landgen.feet(G.at, shape, q, s) is not None:
        return None
    return q, s


def _put(out, xy, thing, bc, how, counts):
    out.setdefault(xy, []).append(thing)
    bc['things'] += 1
    bc['families'][how] = bc['families'].get(how, 0) + 1
    counts['bases'][thing[0]] = counts['bases'].get(thing[0], 0) + 1


def _shape_of(b, base):
    t = (b['region'].get('things') or {}).get(base)
    return b['models'].get(t['model']) if t else None


def hang(ground, G, p, s, tshape, shape, rng_scale, rng):
    """A thing hung in another's crown (Spanish moss from a branch: its origin is its top): out from the trunk by a
    quarter to two thirds of the crown's reach, half to five sixths of the way up, turned at random. (p, s), or None
    when it would reach the ground there."""
    if not tshape:
        return None
    lo, hi = rng_scale or (1.0, 1.0)
    hs = round(rng.uniform(lo, hi), 3)
    a = rng.uniform(0, 2 * math.pi)
    reach = rng.uniform(0.25, 0.67) * tshape['r'] * s
    x, y = p[0] + math.cos(a) * reach, p[1] + math.sin(a) * reach
    z = p[2] + rng.uniform(0.5, 0.83) * tshape['hi'] * s
    g = ground(G, x, y)
    if not hung(z, shape, hs, g):
        return None
    return [round(x, 2), round(y, 2), round(z, 2), 0.0, 0.0, round(rng.uniform(0, 2 * math.pi), 4)], hs


def hung(z, shape, s, g):
    """Whether a thing at z hangs clear of the ground g (so the water rule, for what stands, won't take it for that)."""
    return z + min(shape['lo'], 0.0) * s > g + ON_GROUND + 16


def strings(trees, targets, choices, rng_scale, chance, rng, shape_of, ground=None):
    """Things strung from one tree to the next (lianas: drawn from the origin along +x, the model's reach long): from a
    share `chance` of the trees of `targets`, to the nearest other such tree it can span, turned to face it and
    scaled to reach it, at a height both trunks have; each one of `choices` [(key, shape)] at random.
    [(key, p, s, cell)]."""
    lo, hi = rng_scale or (0.6, 1.5)
    mine = [t for t in trees if t[0] in targets]
    out, used = [], set()
    for n, (ba, pa, sa, xy) in enumerate(mine):
        if rng.random() >= chance:
            continue
        key, shape = rng.choice(choices)
        L = shape['r'] or 1.0
        best = None
        for m, (bb, pb, sb, _xy) in enumerate(mine):
            if m == n or (min(n, m), max(n, m)) in used:
                continue
            d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
            if lo * L <= d <= hi * L and (best is None or d < best[0]):
                best = (d, m, pb, bb, sb)
        if best is None:
            continue
        d, m, pb, bb, sb = best
        sha, shb = shape_of(ba), shape_of(bb)
        if not sha or not shb:
            continue
        used.add((min(n, m), max(n, m)))
        top = min(sha['hi'] * sa + pa[2], shb['hi'] * sb + pb[2])
        base = max(pa[2], pb[2])
        if top - base < 200:
            continue
        z = base + (top - base) * rng.uniform(0.35, 0.6)
        if ground and not hung(z, shape, d / L, min(ground(pa[0], pa[1]), ground(pb[0], pb[1]),
                                                       ground((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2))):
            continue
        rz = -math.atan2(pb[1] - pa[1], pb[0] - pa[0])    # (the model's +x turned to the other tree: R = Rz(-rz))
        out.append((key, [round(pa[0], 2), round(pa[1], 2), round(z, 2), 0.0, 0.0, round(rz % (2 * math.pi), 4)],
                    round(d / L, 3), xy))
    return out


def floating(G, r, water, sea, b, tile, key, shape, rng_scale, rate, depth_range, blocked, existing, rng):
    """Things on the water (lily pads): `rate` a cell of water between depth_range deep, inside the band, kept off
    what is blocked and what stands in the water, as far apart as they are wide. [(p, s, cell)]."""
    if water is None or rate <= 0:
        return []
    tx0, ty0, tx1, ty1 = tile
    dlo, dhi = depth_range
    lo, hi = rng_scale or (0.8, 1.2)
    PT = 128.0
    nx = G.nx
    cell = 256.0
    near = {}
    for x, y, rr in existing:
        near.setdefault((int(x // cell), int(y // cell)), []).append((x, y, rr))
    out = []
    for cx in range(tx0, tx1 + 1):
        for cy in range(ty0, ty1 + 1):
            tries = int(rate) + (1 if rng.random() < rate - int(rate) else 0)
            for _t in range(tries):
                x, y = (cx + rng.random()) * 4096.0, (cy + rng.random()) * 4096.0
                g = grid_ground(G, x, y)
                depth = water - g
                if not dlo <= depth <= dhi:
                    continue
                w = band_weight(g - sea, b)
                if w <= 0 or (w < 1 and rng.random() >= w):
                    continue
                i, j = int(round(x / PT)) - G.X0, int(round(y / PT)) - G.Y0
                if not (0 <= i < nx and 0 <= j < G.ny) or blocked[j * nx + i]:
                    continue
                s = round(rng.uniform(lo, hi), 3)
                rad = max(32.0, shape['r'] * s * 0.8)
                kx, ky = int(x // cell), int(y // cell)
                if any(math.hypot(ox - x, oy - y) < max(rad, orr)
                       for ax in (kx - 1, kx, kx + 1) for ay in (ky - 1, ky, ky + 1) for ox, oy, orr in near.get((ax, ay), ())):
                    continue
                near.setdefault((kx, ky), []).append((x, y, rad))
                out.append(([round(x, 2), round(y, 2), round(water, 2), 0.0, 0.0, round(rng.uniform(0, 2 * math.pi), 4)],
                            s, (cx, cy)))
    return out


def tri(get, fx, fy):
    """The ground between four points as the game draws it: two triangles a square (relief.Relief.at's). get(i, j):
    the height of point i, j; fx, fy: where, in points."""
    i, j = math.floor(fx), math.floor(fy)
    u, v = fx - i, fy - j
    h00, h10, h01, h11 = get(i, j), get(i + 1, j), get(i, j + 1), get(i + 1, j + 1)
    if u + v <= 1:
        return h00 + (h10 - h00) * u + (h01 - h00) * v
    return h11 + (h01 - h11) * (1 - u) + (h10 - h11) * (1 - v)


def grid_ground(G, x, y):
    """The ground at x, y of a landgen.Grid, as the game draws it (the one depth measure: placing and checking)."""
    return tri(G.get, x / 128.0 - G.X0, y / 128.0 - G.Y0)


def cell_ground(h, cx, cy, x, y):
    """The ground at x, y of a cell's 33 x 33 heights (cell cx, cy), as the game draws it."""
    fx = min(32.0, max(0.0, x / 128.0 - cx * 32))
    fy = min(32.0, max(0.0, y / 128.0 - cy * 32))
    return tri(lambda i, j: h[min(32, j) * 33 + min(32, i)], fx, fy)


def too_deep(depth, allowed):
    """The one water rule: deeper than what may wade there, give or take the ground's own steps."""
    return depth > allowed + WADE_SLACK


def on_ground(z, low, g, water):
    """Whether a thing at height z, its model's lowest point `low` (scaled) under its origin, stands on the ground g
    (the water rule is for those): not floating on the water (lily pads) nor hung in the air (moss in a crown, lianas
    between trunks)."""
    return z < water - 1 and z + min(0.0, low) <= g + ON_GROUND


def wade_at(over, bands):
    """How deep in water things may stand at ground this high over the sea: the most any band there wades."""
    return max([float(b.get('wade') or 0) for b in bands if band_weight(over, b) > 0] or [0.0])


def check(things, ground_at, water, bands, lo_of=None):
    """Dressed things standing in water: {checked, in_water (within what their bands wade), too_deep: [(key, depth,
    allowed)]}. things: (key, base, p, s); ground_at(x, y); lo_of(base): its model's lowest point (0 not known).
    Only what stands on the ground is checked: not what floats on the water or hangs in the air (on_ground)."""
    out = {'checked': 0, 'in_water': 0, 'too_deep': []}
    if water is None:
        return out
    for k, base, p, s in things:
        g = ground_at(p[0], p[1])
        if g is None:
            continue
        out['checked'] += 1
        depth = water - g
        if depth <= 0 or not on_ground(p[2], (lo_of(base) if lo_of else 0.0) * s, g, water):
            continue
        allowed = wade_at(g - water, bands)
        if too_deep(depth, allowed):
            out['too_deep'].append((k, round(depth), allowed))
        else:
            out['in_water'] += 1
    return out


def save(did, cells, made):
    """The made things written as a dressing file: {base key: index} in order of first use."""
    bases, idx, packed = [], {}, {}
    for xy, things in cells.items():
        rows = []
        for base, p, s, _band in things:
            if base not in idx:
                idx[base] = len(bases)
                bases.append(base)
            rows.append((idx[base], p, s))
        packed[xy] = rows
    if len(bases) > 65535:
        raise ValueError('More than 65,535 kinds of thing in one dressing.')
    return write(did, {'bases': bases, 'made': made}, packed)

"""What the game's own land teaches the land generator (after Morrowind Workshop's surveys: counting and geometry, no
AI, nothing online). Read once a load order, as its own low-priority process, kept in cache/ as JSON; the plugin being
made is left out, so Skyforge never learns its own land back.

A region here is a climate region: a REGN with weather (RDAT 3) that cells of a big worldspace name in their XCLR
(Tamriel's WeatherReach, WeatherPineForest, WeatherTundra, WeatherCoast, WeatherSnow...; a cell under several is
filed under the smallest). For each, measured over its cells' ground (LAND, as the winning file has it):

  heights   percentiles of the ground, and of the ground over the cell's water
  slopes    how much of the ground is how steep (SLOPES, degrees)
  rough     roughness at several scales: the root-mean-square height difference between points LAGS apart
  skew      how lopsided the ground is round its own surroundings (RELIEF): + sharp tops and wide floors, - the reverse
  tex       which landscape texture (LTEX) shows on top at points of each kind: slope band x relief band x wet
            (under water / shore / dry), counted
  road      the textures under the landscape\\roads meshes
  things    what grows and lies there (trees, flora, landscape statics but cliffs, mountains, roads): how many a cell,
            on which slopes and reliefs, wet or dry, their sizes, how far apart, how deep the foot sits in the ground
            (judged by the model's foot, not its origin: Skyrim's trees stand on origins up the trunk; MWWS's lesson),
            how much they lean with the slope; and each model's foot and height, to seat new ones the same way
  objects   the region's own object list (RDOT), when it has one

noise() then fits a noise recipe (octave amplitudes and a ridge mix) to each region's roughness and skew, so the
generator's ground has the region's look at every scale."""
import bisect
import home
import json
import math
import os
import random
import re
import struct
import sys
import time

if __name__ == '__main__':          # (run by the server as its own process: the bundled Python adds no script folder)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import land  # noqa: E402
import tes4  # noqa: E402

VERSION = 1
CELL = 4096.0
SLOPES = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60]      # (band edges, degrees: 12 bands)
RELIEF = [-250, -60, 60, 250]                             # (band edges: height over the mean round it: 5 bands)
REACH = 8                                                 # (relief: the 3 x 3 points this many points apart)
SHORE = 150.0                                             # (up to this over the water: shore)
LAGS = [1, 2, 4, 8, 16, 32, 64, 128, 256]                 # (points apart: 128 .. 32,768 units)
GROWS = ('TREE', 'FLOR')
NOT_GROWING = re.compile(r'mountain|cliff|road|bridge|wall|glacier|iceberg|waterfall|fort|ruin|dock|lod|marker|fx')
MIN_REGION = 20                                           # (cells a region needs to be learnt)
MIN_THING = 4                                             # (placements a base needs to be kept)
FOOT_PTS = 24

NAMES = {'WeatherFallForest': 'Rift', 'WeatherVolcanicTundra': 'Volcanic tundra', 'WeatherTundraMarsh': 'Marsh',
         'WeatherHighHrothgar': 'High Hrothgar', 'WeatherPineForest': 'Pine forest', 'WeatherReach': 'Reach'}


def slope_band(deg):
    return bisect.bisect_right(SLOPES, deg)


def relief_band(r):
    return bisect.bisect_right(RELIEF, r)


def wet_band(h, water):
    if water is None:
        return 2
    return 0 if h < water else 1 if h < water + SHORE else 2


def tex_bin(deg, relief, wet):
    return (slope_band(deg) * 5 + relief_band(relief)) * 3 + wet


def region_name(edid):
    if edid in NAMES:
        return NAMES[edid]
    s = re.sub(r'^(DLC\d*)?(Weather|Region)', '', edid, flags=re.I) or edid
    s = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', s).strip()
    return s[:1].upper() + s[1:].lower()


def _norm(m):
    m = (m or '').lower().replace('/', '\\')
    return m[7:] if m.startswith('meshes\\') else m


def family(btype, model):
    m = _norm(model)
    if btype == 'TREE' or '\\trees\\' in m or m.startswith('landscape\\trees'):
        return 'tree'
    if 'rock' in m or 'boulder' in m or 'stone' in m:
        return 'rock'
    return 'plant'


def grows(btype, model):
    """A thing of the land: trees, flora, and the landscape folder's statics that aren't land forms themselves."""
    m = _norm(model)
    if btype in GROWS:
        return bool(m)
    return btype in ('STAT', 'MSTT') and m.startswith('landscape\\') and not NOT_GROWING.search(m)


def rot(rx, ry, rz):
    """A placed thing's turn as a matrix (as server._rot / survey._rot: R = Rx(-rx) . Ry(-ry) . Rz(-rz))."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rxm = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    rym = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rzm = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    mul = lambda m, n: tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(rxm, rym), rzm)


def place_pts(pts, p, s):
    """Model points (x, y, z) where a thing at p = [x, y, z, rx, ry, rz] with scale s puts them."""
    R = rot(p[3], p[4], p[5])
    out = []
    for x, y, z in pts:
        out.append((p[0] + s * (R[0][0] * x + R[0][1] * y + R[0][2] * z),
                    p[1] + s * (R[1][0] * x + R[1][1] * y + R[1][2] * z),
                    p[2] + s * (R[2][0] * x + R[2][1] * y + R[2][2] * z)))
    return out


# ---------- models: the foot (its lowest points) and how tall ----------

def model_shape(gd, model, cache):
    """{lo, hi, r, foot: [[x, y, z]...]} of a model in its own frame, or None if it can't be read."""
    m = _norm(model)
    if m in cache:
        return cache[m]
    got = None
    try:
        import nif
        data = gd.read_file('meshes\\' + m)
        if data:
            pts = []
            for sh in nif.mesh_from_nif(data, max_verts=60000):
                if sh.get('alpha') == 'fx':
                    continue
                p = sh['p']
                pts += [(p[k], p[k + 1], p[k + 2]) for k in range(0, len(p), 3)]
            if pts:
                lo = min(v[2] for v in pts)
                hi = max(v[2] for v in pts)
                band = lo + max(4.0, min(12.0, (hi - lo) * 0.01))     # (the very foot: a trunk's base, a rock's underside)
                foot = [v for v in pts if v[2] <= band]
                foot = _spread(foot, FOOT_PTS)
                got = {'lo': round(lo, 1), 'hi': round(hi, 1), 'r': round(max(math.hypot(v[0], v[1]) for v in pts), 1),
                       'foot': [[round(c, 1) for c in v] for v in foot]}
    except Exception:
        got = None
    cache[m] = got
    return got


def _spread(pts, n):
    """At most n points that keep the shape's reach: the outermost in eight directions first, then evenly."""
    if len(pts) <= n:
        return pts
    keep = []
    for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        keep.append(max(pts, key=lambda v: v[0] * ax + v[1] * ay))
    step = len(pts) / (n - len(keep))
    keep += [pts[int(k * step)] for k in range(n - len(keep))]
    return keep


# ---------- the ground, across cells ----------

class Ground:
    """A worldspace's heights as one grid of points 128 apart (an edge point is the same point in both cells)."""

    def __init__(self):
        self.cells = {}         # (x, y) -> 1089 heights
        self.water = {}         # (x, y) -> water level or None

    def point(self, gx, gy):
        cx, cy, k, r = gx // 32, gy // 32, gx % 32, gy % 32
        h = self.cells.get((cx, cy))
        if h is None:
            # (an edge point of a cell with no neighbour there: the cell's own last row or column)
            if k == 0 and r == 0:
                h, k, r = self.cells.get((cx - 1, cy - 1)), 32, 32
            elif k == 0:
                h, k = self.cells.get((cx - 1, cy)), 32
            elif r == 0:
                h, r = self.cells.get((cx, cy - 1)), 32
            if h is None:
                return None
        return h[r * 33 + k]

    def at(self, x, y):
        """Height at a world position (between the points: as the game draws the two triangles, near enough)."""
        fx, fy = x / 128.0, y / 128.0
        gx, gy = math.floor(fx), math.floor(fy)
        tx, ty = fx - gx, fy - gy
        a, b, c, d = self.point(gx, gy), self.point(gx + 1, gy), self.point(gx, gy + 1), self.point(gx + 1, gy + 1)
        if a is None or b is None or c is None or d is None:
            return a
        return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty

    def slope(self, gx, gy):
        """Degrees, from the points either side."""
        c = self.point(gx, gy)
        if c is None:
            return 0.0
        e, w, n, s = self.point(gx + 1, gy), self.point(gx - 1, gy), self.point(gx, gy + 1), self.point(gx, gy - 1)
        dx = ((e if e is not None else c) - (w if w is not None else c)) / (128.0 * ((e is not None) + (w is not None) or 1))
        dy = ((n if n is not None else c) - (s if s is not None else c)) / (128.0 * ((n is not None) + (s is not None) or 1))
        return math.degrees(math.atan(math.hypot(dx, dy)))

    def relief(self, gx, gy):
        c = self.point(gx, gy)
        if c is None:
            return 0.0
        got = [v for v in (self.point(gx + i, gy + j) for i in (-REACH, 0, REACH) for j in (-REACH, 0, REACH)) if v is not None]
        return c - sum(got) / len(got)


def climate_regions(gd, world):
    """{cell: region form} for a worldspace's grid cells, and {region: cells}: the weather regions they name."""
    weather = {}

    def has_weather(r):
        if r not in weather:
            ok = False
            try:
                i, rec = gd.forms[r]
                if rec.tag == 'REGN':
                    ok = any(t == 'RDAT' and len(d) >= 4 and struct.unpack_from('<I', d)[0] == 3
                             for t, d in tes4.iter_subrecords(gd.plugins[i].data(rec)))
            except KeyError:
                ok = False
            weather[r] = ok
        return weather[r]
    named, count = {}, {}
    for xy, c in gd.grid(world).items():
        x = gd.fields(c).get('XCLR')
        if not x:
            continue
        i = gd.forms[c][0]
        regs = [r for r in (gd.to_global(i, struct.unpack_from('<I', x, 4 * k)[0]) for k in range(len(x) // 4)) if has_weather(r)]
        if regs:
            named[c] = regs
            for r in regs:
                count[r] = count.get(r, 0) + 1
    big = max(MIN_REGION, len(gd.grid(world)) // 100)      # (the small ones, a town's or a tower's weather, aren't climates)
    by_cell = {}
    for c, regs in named.items():
        regs = [r for r in regs if count[r] >= big]
        if regs:
            by_cell[c] = min(regs, key=lambda r: count[r])
    cells = {}
    for c, r in by_cell.items():
        cells.setdefault(r, []).append(c)
    return by_cell, {r: v for r, v in cells.items() if len(v) >= MIN_REGION}


def region_objects(gd, r):
    """The region's own object list (RDOT): [(base form, density)]."""
    out = []
    try:
        i, rec = gd.forms[r]
        for t, d in tes4.iter_subrecords(gd.plugins[i].data(rec)):
            if t == 'RDOT':
                for k in range(len(d) // 52):
                    fid, = struct.unpack_from('<I', d, k * 52)
                    dens, = struct.unpack_from('<f', d, k * 52 + 8)
                    out.append((gd.to_global(i, fid), round(dens, 3)))
    except (KeyError, struct.error):
        pass
    return out


def _pct(vals, ps):
    if not vals:
        return [0.0] * len(ps)
    s = sorted(vals)
    return [round(s[min(len(s) - 1, int(p / 100.0 * len(s)))], 1) for p in ps]


def _median(vals):
    return _pct(vals, [50])[0] if vals else 0.0


class _Acc:
    def __init__(self):
        self.cells = 0
        self.hs = []
        self.over = []
        self.slopes = [0] * (len(SLOPES) + 1)
        self.sq = [[0.0, 0] for _ in LAGS]
        self.rel = [0.0, 0.0, 0.0, 0]     # (sum, sum of squares, sum of cubes, n)
        self.tex = {}
        self.road = {}
        self.things = {}
        self.fam = {'tree': [], 'rock': [], 'plant': []}
        self.worlds = set()
        self.mine = set()


# ---------- the survey ----------

def run(gd, skip_plugin=None, progress=None, limit=None):
    """Measure the land of every big worldspace of the load order (but what plugin skip_plugin makes).
    progress(done, total, what)."""
    t0 = time.time()
    skip = None
    if skip_plugin:
        names = [p.lower() for p in gd.names]
        skip = names.index(skip_plugin.lower()) if skip_plugin.lower() in names else None
    texcache, shapes, described = {}, {}, {}
    jobs = []
    for w in gd.worlds():
        if (w >> 24) == skip or len(gd.grid(w)) < 200:
            continue
        by_cell, regs = climate_regions(gd, w)
        if regs:
            jobs.append((w, by_cell, regs))
    total = sum(sum(len(v) for v in regs.values()) for _w, _b, regs in jobs)
    if limit:
        total = min(total, limit)
    done = 0
    accs = {}
    for w, by_cell, regs in jobs:
        import outside
        G = Ground()
        grid = gd.grid(w)
        want = {c for v in regs.values() for c in v}
        for (x, y), c in grid.items():
            entry = gd.land_at(w, x, y)
            if not entry or entry[0] == skip:
                continue
            vh = gd.plugins[entry[0]].fields(entry[1]).get('VHGT')
            if vh and len(vh) >= 4 + 1089:
                G.cells[(x, y)] = land.heights_of(vh)
                G.water[(x, y)] = outside.water_of(gd, w, c)
        for r, cells in regs.items():
            A = accs.setdefault(r, _Acc())
            A.worlds.add(w)
            A.mine = {gd.cell_grid(c) for c in cells}
            for c in cells:
                if limit and done >= limit:
                    break
                xy = gd.cell_grid(c)
                if xy not in G.cells:
                    continue
                _measure_cell(gd, w, c, xy, G, A, texcache, shapes, skip, described)
                done += 1
                if progress and done % 20 == 0:
                    progress(done, total, gd.edid(r))
    out = {'version': VERSION, 'cells': done, 'regions': {}, 'models': {}, 'seconds': 0}
    for r, A in accs.items():
        if not A.cells or (A.cells < MIN_REGION and not limit):
            continue
        out['regions'][gd.key(r)] = _finish(gd, r, A, out['models'], shapes)
    if progress:
        progress(done, total, 'Fitting the noise to each region')
    for k, reg in out['regions'].items():
        reg['noise'] = noise_fit(reg['rough'], reg['skew'])
    out['seconds'] = round(time.time() - t0, 1)
    if progress:
        progress(total, total, 'done')
    return out


def _measure_cell(gd, w, c, xy, G, A, texcache, shapes, skip, described):
    x, y = xy
    h = G.cells[xy]
    water = G.water.get(xy)
    A.cells += 1
    gx0, gy0 = x * 32, y * 32
    # heights, slopes, relief, roughness: every 4th point
    for r in range(0, 32, 4):
        for k in range(0, 32, 4):
            v = h[r * 33 + k]
            A.hs.append(round(v))
            if water is not None and v > water:
                A.over.append(round(v - water))
            gx, gy = gx0 + k, gy0 + r
            A.slopes[slope_band(G.slope(gx, gy))] += 1
            rv = G.relief(gx, gy)
            A.rel[0] += rv
            A.rel[1] += rv * rv
            A.rel[2] += rv * rv * rv
            A.rel[3] += 1
            if r % 8 == 0 and k % 8 == 0:
                for n, lag in enumerate(LAGS):
                    for ox, oy in ((lag, 0), (0, lag)):
                        # (both ends in the region: its own roughness, not the step to the next region's mountains)
                        if ((gx + ox) // 32, (gy + oy) // 32) not in A.mine:
                            continue
                        o = G.point(gx + ox, gy + oy)
                        if o is not None:
                            A.sq[n][0] += (o - v) ** 2
                            A.sq[n][1] += 1
    # textures: every other point
    entry = gd.land_at(w, x, y)
    try:
        L = land.decode(gd, entry, texcache)
    except Exception:
        L = None
    if L is not None:
        for r in range(0, 33, 2):
            for k in range(0, 33, 2):
                t = top_texture(L, r, k)
                if not t:
                    continue
                v = h[r * 33 + k]
                b = tex_bin(G.slope(gx0 + k, gy0 + r), G.relief(gx0 + k, gy0 + r), wet_band(v, water))
                got = A.tex.setdefault(b, {})
                got[t] = got.get(t, 0) + 1
    # what grows and lies there
    fam_n = {'tree': 0, 'rock': 0, 'plant': 0}
    placed = []
    for ref in gd.refs(c):
        if ref['ref'] >> 24 == skip or not ref['pos'] or ref['base'] not in gd.forms:
            continue
        got = described.get(ref['base'])
        if got is None:
            btype, _e, _n, model = gd.describe(ref['base'])
            got = described[ref['base']] = (btype, _norm(model))
        btype, m = got
        if m.startswith('landscape\\roads\\') and L is not None:
            sh = model_shape(gd, m, shapes)
            if sh:
                p = list(ref['pos']) + list(ref['rot'])
                for fx, fy, _fz in place_pts([(a, b, 0) for a, b, _z in sh['foot']], p, ref['scale']):
                    lk, lr = round((fx - x * CELL) / 128), round((fy - y * CELL) / 128)
                    if 0 <= lk <= 32 and 0 <= lr <= 32:
                        t = top_texture(L, lr, lk)
                        if t:
                            A.road[t] = A.road.get(t, 0) + 1
            continue
        if not grows(btype, m):
            continue
        sh = model_shape(gd, m, shapes)
        if not sh:
            continue
        p = list(ref['pos']) + list(ref['rot'])
        s = ref['scale']
        foot = place_pts(sh['foot'], p, s)
        gs = [G.at(fx, fy) for fx, fy, _z in foot]
        if any(g is None for g in gs):
            continue
        depth = -max(fz - g for (_fx, _fy, fz), g in zip(foot, gs))       # (how deep its highest foot point is)
        gz = G.at(p[0], p[1])
        top = p[2] + s * sh['hi'] - gz
        gx, gy = round(p[0] / 128.0), round(p[1] / 128.0)
        sl = G.slope(gx, gy)
        tilt = math.degrees(math.acos(max(-1.0, min(1.0, math.cos(p[3]) * math.cos(p[4])))))
        key = gd.key(ref['base'])
        e = A.things.get(key)
        if e is None:
            e = A.things[key] = {'n': 0, 'cells': set(), 'slope': [0] * (len(SLOPES) + 1), 'relief': [0] * 5,
                                 'wet': [0, 0, 0], 'scale': [], 'depth': [], 'lean': [], 'near': [], 'model': m,
                                 'type': btype, 'family': family(btype, m), 'float': 0, 'buried': 0}
        e['n'] += 1
        e['cells'].add(c)
        e['slope'][slope_band(sl)] += 1
        e['relief'][relief_band(G.relief(gx, gy))] += 1
        e['wet'][wet_band(gz, water)] += 1
        e['scale'].append(s)
        e['depth'].append(depth)
        if sl > 3:
            e['lean'].append(min(2.0, tilt / sl))
        if depth < -8:
            e['float'] += 1
        if top < 0:
            e['buried'] += 1
        fam_n[e['family']] += 1
        placed.append((p[0], p[1], key))
    for f, n in fam_n.items():
        A.fam[f].append(n)
    # how far apart: each thing's nearest neighbour in the cell
    if len(placed) > 1:
        cellsz = 256.0
        hashed = {}
        for n, (px, py, _k) in enumerate(placed):
            hashed.setdefault((int(px // cellsz), int(py // cellsz)), []).append(n)
        for n, (px, py, k) in enumerate(placed):
            best = None
            cx, cy = int(px // cellsz), int(py // cellsz)
            for ring in range(0, 5):
                for i in range(cx - ring, cx + ring + 1):
                    for j in range(cy - ring, cy + ring + 1):
                        if max(abs(i - cx), abs(j - cy)) != ring:
                            continue
                        for m2 in hashed.get((i, j), ()):
                            if m2 != n:
                                d = math.hypot(placed[m2][0] - px, placed[m2][1] - py)
                                best = d if best is None or d < best else best
                if best is not None and best < ring * cellsz:
                    break
            if best is not None:
                A.things[k]['near'].append(best)


def top_texture(L, r, k):
    """The landscape texture showing on top at point (row r, column k) of a cell's ground: the last layer at half
    strength or more, else the quarter's base."""
    q = (1 if k > 16 else 0) + (2 if r > 16 else 0)
    lr, lk = r - (16 if r > 16 else 0), k - (16 if k > 16 else 0)
    quarter = L['q'][q]
    i = lr * 17 + lk
    for layer in reversed(quarter['layers']):
        if layer['a'][i] >= 0.5:
            return layer.get('key')
    return quarter.get('bkey')


def _finish(gd, r, A, models, shapes):
    n = sum(A.slopes) or 1
    rel_n = A.rel[3] or 1
    mean = A.rel[0] / rel_n
    var = max(1e-6, A.rel[1] / rel_n - mean * mean)
    skew = (A.rel[2] / rel_n - 3 * mean * var - mean ** 3) / var ** 1.5
    things = {}
    for key, e in A.things.items():
        if e['n'] < MIN_THING:
            continue
        things[key] = {
            'n': e['n'], 'cells': len(e['cells']), 'per_cell': round(e['n'] / A.cells, 3), 'type': e['type'],
            'family': e['family'], 'model': e['model'], 'slope': e['slope'], 'relief': e['relief'], 'wet': e['wet'],
            'scale': [round(sum(e['scale']) / len(e['scale']), 3), round(_sd(e['scale']), 3)],
            'depth': round(_median(e['depth']), 1), 'lean': round(_median(e['lean']), 2) if len(e['lean']) >= 3 else 0.0,
            'near': round(_median(e['near']), 1) if e['near'] else 0.0, 'float': e['float'], 'buried': e['buried'],
            'edid': gd.edid(gd.from_key(key))}
        if e['model'] not in models and shapes.get(e['model']):
            models[e['model']] = shapes[e['model']]
    tex = {str(b): {t: v for t, v in sorted(got.items(), key=lambda kv: -kv[1]) if v >= max(2, sum(got.values()) * 0.01)}
           for b, got in A.tex.items()}
    fams = {}
    for f, ns in A.fam.items():
        m = sum(ns) / len(ns) if ns else 0.0
        v = sum((x - m) ** 2 for x in ns) / len(ns) if ns else 0.0
        fams[f] = {'per_cell': round(m, 2), 'clump': round(v / m, 2) if m > 0 else 0.0}
    edid = gd.edid(r)
    return {
        'edid': edid, 'name': region_name(edid), 'world': [gd.key(w) for w in sorted(A.worlds)], 'cells': A.cells,
        'heights': _pct(A.hs, [1, 5, 25, 50, 75, 95, 99]), 'over_water': _pct(A.over, [5, 25, 50, 75, 95]),
        'slopes': [round(v / n, 4) for v in A.slopes],
        'rough': [[lag * 128, round(math.sqrt(s / k), 1)] for lag, (s, k) in zip(LAGS, A.sq) if k],
        'skew': round(skew, 3), 'relief_sd': round(math.sqrt(var), 1), 'tex': tex,
        'road': dict(sorted(A.road.items(), key=lambda kv: -kv[1])[:6]),
        'things': things, 'families': fams,
        'objects': [[gd.key(f), d] for f, d in region_objects(gd, r) if f in gd.forms]}


def _sd(v):
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


# ---------- the noise: octaves of gradient noise, fitted to a region's roughness and skew ----------

OCTAVES = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536]     # (wavelengths, units)


class Noise:
    """Gradient (Perlin) noise in [-1, 1]ish, one table a seed; field(x, y) = the sum of octaves with amplitudes,
    each octave bent towards a ridge by `ridge` (+: sharp tops, -: sharp floors)."""

    def __init__(self, seed, amps, ridge=0.0):
        rng = random.Random(seed)
        self.perm = list(range(256))
        rng.shuffle(self.perm)
        self.perm += self.perm
        self.grad = [(math.cos(a), math.sin(a)) for a in (rng.uniform(0, 2 * math.pi) for _ in range(256))]
        self.amps = list(amps)
        self.ridge = ridge
        self.shift = [(rng.uniform(0, 256), rng.uniform(0, 256)) for _ in OCTAVES]

    def one(self, x, y):
        xi, yi = math.floor(x), math.floor(y)
        xf, yf = x - xi, y - yi
        xi &= 255
        yi &= 255
        p, g = self.perm, self.grad
        u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
        v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
        a = g[p[p[xi] + yi]]
        b = g[p[p[xi + 1] + yi]]
        c = g[p[p[xi] + yi + 1]]
        d = g[p[p[xi + 1] + yi + 1]]
        n00 = a[0] * xf + a[1] * yf
        n10 = b[0] * (xf - 1) + b[1] * yf
        n01 = c[0] * xf + c[1] * (yf - 1)
        n11 = d[0] * (xf - 1) + d[1] * (yf - 1)
        x1 = n00 + (n10 - n00) * u
        x2 = n01 + (n11 - n01) * u
        return (x1 + (x2 - x1) * v) * 1.41

    def octave(self, n, x, y):
        L = OCTAVES[n]
        sx, sy = self.shift[n]
        v = self.one(x / L + sx, y / L + sy)
        r = self.ridge
        if r:
            ridged = 1.0 - 2.0 * abs(v) if r > 0 else 2.0 * abs(v) - 1.0
            v = v * (1 - abs(r)) + (ridged - (0.27 if r > 0 else -0.27)) * abs(r)
        return v

    def field(self, x, y):
        return sum(a * self.octave(n, x, y) for n, a in enumerate(self.amps) if a)


def _measure_noise(nz, rng, pairs=500):
    """(roughness at each LAGS, skew of relief) of a noise field, from random points."""
    rough = []
    for lag in LAGS:
        d = lag * 128.0
        s = 0.0
        for _ in range(pairs):
            x, y = rng.uniform(0, 400000), rng.uniform(0, 400000)
            a = rng.uniform(0, 2 * math.pi)
            s += (nz.field(x + math.cos(a) * d, y + math.sin(a) * d) - nz.field(x, y)) ** 2
        rough.append(math.sqrt(s / pairs))
    rel = []
    off = REACH * 128.0
    for _ in range(pairs):
        x, y = rng.uniform(0, 400000), rng.uniform(0, 400000)
        c = nz.field(x, y)
        m = sum(nz.field(x + i * off, y + j * off) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
        rel.append(c - m)
    mean = sum(rel) / len(rel)
    var = max(1e-9, sum((v - mean) ** 2 for v in rel) / len(rel))
    skew = sum((v - mean) ** 3 for v in rel) / len(rel) / var ** 1.5
    return rough, skew


def noise_fit(rough, skew, rounds=5):
    """{amps, ridge} so the noise's roughness at each scale comes near the region's (rough: [[lag, rms]...]) and its
    skew the same way round."""
    want = dict((lag, v) for lag, v in rough)
    target = [want.get(lag * 128, None) for lag in LAGS]
    if not any(target):
        return {'amps': [0.0] * len(OCTAVES), 'ridge': 0.0}
    fill = [t for t in target if t]
    target = [t if t else fill[-1] for t in target]
    # (start: an octave of wavelength L carries what the roughness grows by between L/4 and L)
    amps = []
    for n, L in enumerate(OCTAVES):
        lag = L / 2.0
        at = min(range(len(LAGS)), key=lambda i: abs(LAGS[i] * 128 - lag))
        prev = target[at - 1] if at else 0.0
        amps.append(max(0.0, math.sqrt(max(0.0, target[at] ** 2 - prev ** 2))) * 0.8)
    ridge = 0.0
    rng = random.Random(1)
    best = None
    for ridge_try in (0.0, 0.35, -0.35, 0.7, -0.7):
        a = list(amps)
        for _ in range(rounds):
            got, sk = _measure_noise(Noise(7, a, ridge_try), rng, 160)
            # (each octave scaled by how far off the roughness is at half its wavelength)
            for n, L in enumerate(OCTAVES):
                at = min(range(len(LAGS)), key=lambda i: abs(LAGS[i] * 128 - L / 2.0))
                if got[at] > 0:
                    a[n] *= max(0.5, min(2.0, target[at] / got[at])) ** 0.8
        got, sk = _measure_noise(Noise(7, a, ridge_try), rng, 240)
        err = sum(abs(math.log(max(1e-3, g) / max(1e-3, t))) for g, t in zip(got, target)) / len(target)
        score = err + abs(sk - skew) * 0.25
        if best is None or score < best[0]:
            best = (score, a, ridge_try, err, sk)
    _s, amps, ridge, err, sk = best
    return {'amps': [round(v, 2) for v in amps], 'ridge': ridge, 'err': round(err, 3), 'skew': round(sk, 3)}


# ---------- kept in cache/ ----------

def cache_name(gd, skip_plugin=None):
    import hashlib
    h = hashlib.sha1()
    for name, p in zip(gd.names, gd.plugins):
        if skip_plugin and name.lower() == skip_plugin.lower():
            continue
        try:
            st = os.stat(p.path)
            h.update(('%s|%d|%d;' % (name.lower(), st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.lower().encode('utf-8'))
    h.update(b'v%d' % VERSION)
    return 'landlearn-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    path = os.path.join(folder, cache_name(gd, skip_plugin))
    try:
        with open(path, encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def save(got, path):
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(got, fh, separators=(',', ':'))
    home.replace(path + '.part', path)


def _put(path, **k):
    """How far it has got, for the server to read. On Windows the file can't be replaced while the server has it
    open: tried again a few times, and a progress line that can't be written is skipped (the end state never is)."""
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(dict(k, pid=os.getpid(), when=time.time()), fh)
    final = k.get('state') != 'running'
    for n in range(40 if final else 5):
        try:
            home.replace(path + '.part', path)
            return
        except PermissionError:
            time.sleep(0.05 * (n + 1))
    if final:
        raise PermissionError('Could not write ' + path)


def main(job_path):
    """The survey as its own process: the job file says which plugins to load (and an MO2 profile to read through),
    what to leave out, where to keep the result and where to say how far it has got."""
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    if hasattr(os, 'nice'):
        try:
            os.nice(10)
        except OSError:
            pass
    status = job['status']
    try:
        _put(status, state='running', done=0, total=0, what='Reading the plugins')
        import gamedata
        gd = gamedata.GameData(job['data'], gamedata.job_plugins(job['plugins'], job.get('skip')))   # (never the one being made)
        if job.get('mo2'):
            import datafolders
            gd.view = datafolders.reopen(job['mo2'])   # (an MO2 profile, or extra folders)
        last = [0.0]

        def progress(done, total, what):
            if time.time() - last[0] > 0.5 or done == total:
                last[0] = time.time()
                _put(status, state='running', done=done, total=total, what=what)
        got = run(gd, job.get('skip'), progress, job.get('limit'))
        save(got, os.path.join(job['out'], cache_name(gd, job.get('skip'))))
        _put(status, state='ready', done=got['cells'], total=got['cells'], what='', seconds=got['seconds'])
    except Exception as e:
        import traceback
        traceback.print_exc()
        _put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])

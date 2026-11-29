"""Land generation and shaping: new ground like a region of the game's (landlearn.py measured them), drawn shapes,
textures painted by slope and relief as that region paints them, and its trees, rocks and plants scattered.

make(req, area) works on a rectangle of cells as one grid of points 128 apart (an edge point is one point, so cells
always agree with each other); the points on the rectangle's own edge are never changed, so the cells outside it
agree too. Modes:
  new     new ground: the region's noise (its roughness at every scale and its skew) round a level, blended into the
          ground round the rectangle over its outer cells
  fit     the ground keeps its big shape (anything wider than about 4,000) and takes the region's smaller roughness
  shapes  the ground as it is, only the drawn shapes
Shapes (in order, each on the ground the ones before it left): hill and mountain (a point and a radius: the top
comes out `height` over the ground round its foot), plateau (an outline or a point and radius: a top `height` over
the ground round it), valley (a line: `depth` under its rims), river (a line carved under the world's water with its
banks brought down to it), lake (an outline or a point and radius, under the water), road (a line, smoothed and
graded, flattened across its width and painted with the region's road texture). What every shape came out at is
measured after and said.

Heights come out on the cell's own 8-unit steps (the ones VHGT keeps), so what is drawn is what is saved.
Things are seated by their model's foot (its lowest points, turned and scaled as placed): the highest foot point as
deep in the ground as the region's things of that model are; feet() counts what floats or is buried whole."""
import bisect
import math
import random

import landlearn as LL

PT = 128.0
SIDE = 33
MAX_CELLS = 144             # (12 x 12 cells at once)
MAX_THINGS = 12000
WATER_NONE = None


def smooth(t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t * t * (3 - 2 * t)


class Grid:
    """The rectangle's points: heights h[j * nx + i] for world point (X0 + i, Y0 + j) (in points, 128 units)."""

    def __init__(self, x0, y0, x1, y1):
        self.cx0, self.cy0, self.cx1, self.cy1 = x0, y0, x1, y1
        self.X0, self.Y0 = x0 * 32, y0 * 32
        self.nx, self.ny = (x1 - x0 + 1) * 32 + 1, (y1 - y0 + 1) * 32 + 1
        self.h = [0.0] * (self.nx * self.ny)

    def copy(self):
        g = Grid(self.cx0, self.cy0, self.cx1, self.cy1)
        g.h = list(self.h)
        return g

    def xy(self, n):
        return (self.X0 + n % self.nx) * PT, (self.Y0 + n // self.nx) * PT

    def get(self, i, j):
        i = 0 if i < 0 else self.nx - 1 if i >= self.nx else i
        j = 0 if j < 0 else self.ny - 1 if j >= self.ny else j
        return self.h[j * self.nx + i]

    def at(self, x, y):
        fx, fy = x / PT - self.X0, y / PT - self.Y0
        i, j = math.floor(fx), math.floor(fy)
        tx, ty = fx - i, fy - j
        g = self.get
        return (g(i, j) * (1 - tx) + g(i + 1, j) * tx) * (1 - ty) + (g(i, j + 1) * (1 - tx) + g(i + 1, j + 1) * tx) * ty

    def edge_dist(self, n):
        """Units from point n to the rectangle's edge."""
        i, j = n % self.nx, n // self.nx
        return min(i, self.nx - 1 - i, j, self.ny - 1 - j) * PT

    def slope(self, i, j):
        g = self.get
        dx = (g(i + 1, j) - g(i - 1, j)) / (2 * PT)
        dy = (g(i, j + 1) - g(i, j - 1)) / (2 * PT)
        return math.degrees(math.atan(math.hypot(dx, dy))), dx, dy

    def relief(self, i, j):
        g, R = self.get, LL.REACH
        return g(i, j) - sum(g(i + a, j + b) for a in (-R, 0, R) for b in (-R, 0, R)) / 9.0


def _blur(G, r):
    """The heights averaged over a square 2r+1 points across (edges held), two passes: the big shape."""
    nx, ny = G.nx, G.ny
    h = G.h
    for _pass in range(2):
        tmp = [0.0] * len(h)
        for j in range(ny):
            row = h[j * nx:(j + 1) * nx]
            pre = [0.0]
            for v in row:
                pre.append(pre[-1] + v)
            for i in range(nx):
                a, b = max(0, i - r), min(nx - 1, i + r)
                tmp[j * nx + i] = (pre[b + 1] - pre[a]) / (b - a + 1)
        out = [0.0] * len(h)
        for i in range(nx):
            col = tmp[i::nx]
            pre = [0.0]
            for v in col:
                pre.append(pre[-1] + v)
            for j in range(ny):
                a, b = max(0, j - r), min(ny - 1, j + r)
                out[j * nx + i] = (pre[b + 1] - pre[a]) / (b - a + 1)
        h = out
    return h


def noise_grid(G, nz, octaves):
    """The noise over the grid's points: small octaves at every point, wide ones on a coarser grid between."""
    nx, ny = G.nx, G.ny
    out = [0.0] * (nx * ny)
    X0, Y0 = G.X0 * PT, G.Y0 * PT
    for n in octaves:
        a = nz.amps[n]
        if not a:
            continue
        L = LL.OCTAVES[n]
        step = max(1, int(L / PT / 8))
        if step == 1:
            for j in range(ny):
                y = Y0 + j * PT
                base = j * nx
                for i in range(nx):
                    out[base + i] += a * nz.octave(n, X0 + i * PT, y)
            continue
        cx, cy = (nx - 1) // step + 2, (ny - 1) // step + 2
        coarse = [a * nz.octave(n, X0 + i * step * PT, Y0 + j * step * PT) for j in range(cy) for i in range(cx)]
        for j in range(ny):
            fj, tj = divmod(j, step)
            ty = tj / step
            for i in range(nx):
                fi, ti = divmod(i, step)
                tx = ti / step
                k = fj * cx + fi
                out[j * nx + i] += (coarse[k] * (1 - tx) + coarse[k + 1] * tx) * (1 - ty) + \
                                   (coarse[k + cx] * (1 - tx) + coarse[k + cx + 1] * tx) * ty
    return out


# ---------- shapes ----------

def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - dx * t, py - ay - dy * t), t


def _line_dist(px, py, pts, lens):
    """(distance to the line, how far along it the nearest point is)."""
    best, along = None, 0.0
    for k in range(len(pts) - 1):
        d, t = _seg_dist(px, py, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1])
        if best is None or d < best:
            best, along = d, lens[k] + t * (lens[k + 1] - lens[k])
    return best, along


def _lens(pts):
    out = [0.0]
    for k in range(1, len(pts)):
        out.append(out[-1] + math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]))
    return out


def _point_on(pts, lens, s):
    k = max(0, min(len(pts) - 2, bisect.bisect_right(lens, s) - 1))
    seg = (lens[k + 1] - lens[k]) or 1.0
    t = max(0.0, min(1.0, (s - lens[k]) / seg))
    ax, ay = pts[k]
    bx, by = pts[k + 1]
    return ax + (bx - ax) * t, ay + (by - ay) * t, (bx - ax) / seg, (by - ay) / seg


def _inside(x, y, poly):
    c = False
    n = len(poly)
    for k in range(n):
        ax, ay = poly[k - 1]
        bx, by = poly[k]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / ((by - ay) or 1e-9) + ax:
            c = not c
    return c


def _outline(s):
    """A shape's outline: its points, or a circle round `at` of radius r."""
    if s.get('pts') and len(s['pts']) >= 3:
        return [tuple(p) for p in s['pts']]
    x, y = s['at']
    r = float(s.get('r') or 2048)
    return [(x + math.cos(a) * r, y + math.sin(a) * r) for a in (k * math.pi / 16 for k in range(32))]


def _poly_signed(x, y, poly, lens):
    """Distance to the outline, + inside, - outside."""
    d, _a = _line_dist(x, y, poly + [poly[0]], lens)
    return d if _inside(x, y, poly) else -d


def _near(G, x0, y0, x1, y1):
    """The grid points inside a box (world units)."""
    i0 = max(0, int(math.floor(x0 / PT - G.X0)))
    i1 = min(G.nx - 1, int(math.ceil(x1 / PT - G.X0)))
    j0 = max(0, int(math.floor(y0 / PT - G.Y0)))
    j1 = min(G.ny - 1, int(math.ceil(y1 / PT - G.Y0)))
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            yield j * G.nx + i


def _ring_mean(G, pts):
    vals = [G.at(x, y) for x, y in pts]
    return sum(vals) / len(vals)


def apply_shape(G, s, keep, water, rng, road_mask, wet_mask, region):
    """One drawn shape onto the grid. keep[n]: how much point n may change (0 on the rectangle's edge). Returns what
    it came out at: {kind, asked, made}."""
    kind = s['kind']
    if kind in ('hill', 'mountain'):
        x, y = s['at']
        r = max(256.0, float(s.get('r') or 2048))
        H = float(s.get('height') or 1000)
        ring = [(x + math.cos(a) * r, y + math.sin(a) * r) for a in (k * math.pi / 12 for k in range(24))]
        rim = _ring_mean(G, ring)
        peak = G.at(x, y)
        a = H - (peak - rim)
        nz = LL.Noise(rng.randrange(1 << 30), [0, 0, 0, 0, 0, 0, 0, 0, 0], 0.7)
        for n in _near(G, x - r, y - r, x + r, y + r):
            px, py = G.xy(n)
            d = math.hypot(px - x, py - y)
            if d >= r:
                continue
            prof = (math.cos(math.pi * d / r) + 1) / 2
            if kind == 'mountain':
                # (a sharper peak, with ridges down its sides; nothing added at the top or the foot)
                prof = prof ** 1.6
                ridges = 0.5 * nz.octave(1, px * 2, py * 2) + 0.3 * nz.octave(0, px * 2, py * 2)
                prof += ridges * prof * (1 - prof) * 0.9
            G.h[n] += a * prof * keep[n]
        made = G.at(x, y) - _ring_mean(G, ring)
        return {'kind': kind, 'asked': H, 'made': round(made, 1)}
    if kind == 'plateau':
        poly = _outline(s)
        lens = _lens(poly + [poly[0]])
        H = float(s.get('height') or 600)
        e = max(256.0, abs(H) * 0.6)
        far = 2048.0
        top = _ring_mean(G, _plateau_ring(poly, e * 1.5)) + H
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        mask, inner, widest = [], [], e
        for n in _near(G, min(xs) - far, min(ys) - far, max(xs) + far, max(ys) + far):
            px, py = G.xy(n)
            sd = _poly_signed(px, py, poly, lens)
            # (its sides as wide as the step down (or up) to the ground round it is high: never a cliff)
            en = max(e, min(far, abs(G.h[n] - top) * 0.9))
            if sd < -en:
                continue
            widest = max(widest, en if sd < 0 else e)
            m = (1.0 if sd >= 0 else smooth((sd + en) / en)) * keep[n]
            G.h[n] = G.h[n] * (1 - m) + top * m
            mask.append((n, m))
            if sd > e * 0.5:
                inner.append(n)
        # (measured from the ground round it beyond its sides, as it ends up)
        s['_plateau'] = {'mask': mask, 'inner': inner, 'ring': _plateau_ring(poly, far + 256)}
        return {'kind': kind, 'asked': H, 'made': round(_peak(G, s), 1)}
    pts = [tuple(p) for p in s.get('pts') or []]
    if kind in ('valley', 'river', 'road') and len(pts) < 2:
        raise ValueError('A %s needs a line of two points or more.' % kind)
    if kind == 'valley':
        lens = _lens(pts)
        W = max(256.0, float(s.get('width') or 2048))
        D = float(s.get('depth') or 600)
        rims = []
        for k in range(int(lens[-1] // 512) + 1):
            x, y, dx, dy = _point_on(pts, lens, k * 512.0)
            o = W / 2 + 256
            rims.append((G.at(x - dy * o, y + dx * o) + G.at(x + dy * o, y - dx * o)) / 2)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        centre = []
        for n in _near(G, min(xs) - W, min(ys) - W, max(xs) + W, max(ys) + W):
            px, py = G.xy(n)
            d, along = _line_dist(px, py, pts, lens)
            if d >= W / 2:
                continue
            rim = rims[min(len(rims) - 1, int(along // 512))]
            m = (math.cos(math.pi * d / (W / 2)) + 1) / 2 * keep[n]
            G.h[n] = G.h[n] * (1 - m) + (rim - D) * m
            if d < PT * 0.75:
                centre.append(rim - G.h[n])
        made = sum(centre) / len(centre) if centre else 0.0
        return {'kind': kind, 'asked': D, 'made': round(made, 1)}
    if kind in ('river', 'lake'):
        if water is None:
            raise ValueError('This world has no water: a %s needs a water level (the worldspace\'s Water).' % kind)
        depth = float(s.get('depth') or (180 if kind == 'river' else 400))
        bank = 0.36                                 # (the banks rise one in three away from the water)
        if kind == 'river':
            lens = _lens(pts)
            W = max(128.0, float(s.get('width') or 512))
            dist = lambda px, py: _line_dist(px, py, pts, lens)[0] - W / 2
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            half = W / 2
        else:
            poly = _outline(s)
            plens = _lens(poly + [poly[0]])
            dist = lambda px, py: -_poly_signed(px, py, poly, plens)
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]
            half = max(256.0, min(max(xs) - min(xs), max(ys) - min(ys)) / 2)
        reach = 3000.0
        beds = []
        for n in _near(G, min(xs) - reach - half, min(ys) - reach - half, max(xs) + reach + half, max(ys) + reach + half):
            px, py = G.xy(n)
            d = dist(px, py)
            if d > reach:
                continue
            if d <= 0:
                # (the bed: deepest in the middle)
                f = min(1.0, -d / (half if kind == 'lake' else half)) if half else 1.0
                want = water - 20 - (depth - 20) * math.sqrt(max(0.0, f))
                if G.h[n] > want:           # (only ever deeper: ground already under the water stays)
                    G.h[n] -= (G.h[n] - want) * keep[n]
                    if f > 0.8:
                        beds.append(water - G.h[n])
                wet_mask[n] = 1
            else:
                # (the banks: brought down to the water's slope near it, less and less towards the reach's end)
                want = water + 30 + d * bank
                if G.h[n] > want:
                    G.h[n] -= (G.h[n] - want) * keep[n] * (1 - smooth((d - reach * 0.4) / (reach * 0.6)))
        made = max(beds) if beds else 0.0
        return {'kind': kind, 'asked': depth, 'made': round(made, 1), 'water': water, 'carved': len(beds)}
    if kind == 'road':
        lens = _lens(pts)
        W = max(128.0, float(s.get('width') or 320))
        # (the ground along it, smoothed over 1,500 and kept to a grade of one in eight)
        step = 128.0
        n_s = int(lens[-1] // step) + 1
        prof = [G.at(*_point_on(pts, lens, k * step)[:2]) for k in range(n_s)]
        win = 6
        prof = [sum(prof[max(0, k - win):k + win + 1]) / len(prof[max(0, k - win):k + win + 1]) for k in range(n_s)]
        grade = 0.125 * step
        for k in range(1, n_s):
            prof[k] = max(prof[k - 1] - grade, min(prof[k - 1] + grade, prof[k]))
        for k in range(n_s - 2, -1, -1):
            prof[k] = max(prof[k + 1] - grade, min(prof[k + 1] + grade, prof[k]))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        flat = []
        far = W / 2 + 3000
        for n in _near(G, min(xs) - far, min(ys) - far, max(xs) + far, max(ys) + far):
            px, py = G.xy(n)
            d, along = _line_dist(px, py, pts, lens)
            if d > far:
                continue
            k = min(n_s - 1, int(round(along / step)))
            # (the shoulders as wide as the cut or the fill is high: about 45 degrees, never a cliff)
            sw = max(W, min(3000.0, abs(G.h[n] - prof[k]) * 1.1))
            if d > W / 2 + sw:
                continue
            m = 1.0 if d <= W / 2 else 1 - smooth((d - W / 2) / sw)
            m *= keep[n]
            G.h[n] = G.h[n] * (1 - m) + prof[k] * m
            road_mask[n] = max(road_mask[n], 1.0 if d <= W / 2 else 1 - smooth((d - W / 2) / (W * 0.4)))
            if d <= W / 2 - PT:
                flat.append(abs(G.h[n] - prof[k]))
        return {'kind': kind, 'asked': W, 'made': round(W, 1), 'off': round(max(flat) if flat else 0.0, 1)}
    raise ValueError('There\'s no shape called %s.' % kind)


# ---------- textures ----------

class Painter:
    """Which textures a region shows where (landlearn tex: slope band x relief band x wet), as fractions."""

    def __init__(self, region):
        self.t = {}
        self.by_sw, self.by_s, self.all = {}, {}, {}
        for b, got in (region or {}).get('tex', {}).items():
            b = int(b)
            wet, rest = b % 3, b // 3
            sb = rest // 5
            self.t[b] = got
            for d, k in ((self.by_sw, (sb, wet)), (self.by_s, sb), (self.all, 0)):
                acc = d.setdefault(k, {})
                for tex, v in got.items():
                    acc[tex] = acc.get(tex, 0) + v
        self.cache = {}

    def odds(self, deg, relief, wet):
        b = LL.tex_bin(deg, relief, wet)
        if b in self.cache:
            return self.cache[b]
        got = self.t.get(b)
        sb = b // 15
        if not got or sum(got.values()) < 12:
            got = self.by_sw.get((sb, wet))
        if not got or sum(got.values()) < 12:
            got = self.by_s.get(sb) or self.all.get(0) or {}
        tot = float(sum(got.values())) or 1.0
        out = {k: v / tot for k, v in got.items() if v / tot >= 0.03}
        s = sum(out.values()) or 1.0
        out = {k: v / s for k, v in out.items()}
        self.cache[b] = out
        return out


def quarter_fractions(quarter):
    """Point by point (17 x 17), how much of each texture shows: {key: [289]}, from a quarter's base and layers."""
    out = {}
    for i in range(289):
        left = 1.0
        for layer in reversed(quarter['layers']):
            a = layer['a'][i] * left
            if a > 0:
                out.setdefault(layer['key'], [0.0] * 289)[i] += a
            left -= a
            if left <= 0:
                break
        if left > 0 and quarter.get('bkey'):
            out.setdefault(quarter['bkey'], [0.0] * 289)[i] += left
    return out


def compose(fr, tex_of):
    """A quarter (base + at most land.MAX_LAYERS layers) that shows the fractions fr {key: [289]}: the most shown is
    the base, the rest layers over it from the least shown up; each layer's strength worked back from the top."""
    totals = sorted(((sum(v), k) for k, v in fr.items() if sum(v) > 0.5), reverse=True)
    keys = [k for _t, k in totals][:7]
    if not keys:
        keys = [next(iter(fr))]
    base = keys[0]
    layers = keys[1:][::-1]             # (least first: the strongest layers on top)
    out_layers = [{'key': k, 'tex': tex_of(k), 'a': [0.0] * 289} for k in layers]
    for i in range(289):
        s = sum(fr[k][i] for k in keys) or 1.0
        left = 1.0
        for n in range(len(layers) - 1, -1, -1):
            want = fr[layers[n]][i] / s
            a = 0.0 if left <= 1e-6 else min(1.0, want / left)
            out_layers[n]['a'][i] = round(a, 3)
            left *= (1 - a)
    return {'base': tex_of(base), 'bkey': base, 'layers': [l for l in out_layers if max(l['a']) > 0.02]}


# ---------- things ----------

class Things:
    """A region's things ready to scatter: the bases the load order still has, with the shapes of their models."""

    def __init__(self, region, models, have):
        self.list = []
        sl = region.get('slopes') or [1.0]
        for key, t in (region.get('things') or {}).items():
            shape = models.get(t['model'])
            if not shape or not have(key) or not shape.get('foot'):
                continue
            n = float(t['n']) or 1.0
            if t['wet'][2] / n > 0.5 and (t.get('depth', 0) < -40 or t.get('float', 0) / n > 0.5):
                continue                # (what rests on rocks or other things, not on the ground: barnacles, branch piles)
            n = float(t['n']) or 1.0
            pref = [(t['slope'][b] / n) / max(1e-3, sl[b]) if b < len(sl) else 0.0 for b in range(len(t['slope']))]
            top = max(pref) or 1.0
            self.list.append(dict(t, key=key, shape=shape, pref=[p / top for p in pref],
                                  wetok=[t['wet'][w] / n >= 0.05 for w in range(3)]))
        self.list.sort(key=lambda t: -t['per_cell'])


def seat(G, shape, x, y, rx, ry, rz, s, depth):
    """z for a thing at x, y so its highest foot point is `depth` in the ground (its foot turned and scaled as
    placed)."""
    foot = LL.place_pts(shape['foot'], [x, y, 0.0, rx, ry, rz], s)
    return -depth - max(fz - G.at(fx, fy) for fx, fy, fz in foot)


def feet(at, shape, p, s, tol=8.0):
    """'float' when a foot point stands more than tol over the ground, 'buried' when the whole model is under it,
    else None. at(x, y) is the ground's height."""
    foot = LL.place_pts(shape['foot'], p, s)
    gs = [at(fx, fy) for fx, fy, _z in foot]
    if any(g is None for g in gs):
        return None
    if min(fz - g for (_x, _y, fz), g in zip(foot, gs)) > tol:
        return 'float'
    R = LL.rot(p[3], p[4], p[5])
    top = p[2] + s * shape['hi'] * R[2][2]
    if top < at(p[0], p[1]):
        return 'buried'
    return None


# ---------- making ----------

def _dry_floor(region, water, level):
    """(floor, softness) for new ground like a region whose ground lies well over its water (the Reach, the pine
    forest, the Rift: a quarter of it over 1,000 above), when the level asked is over the water: such a region's noise
    spans tens of thousands of units, and round a level near the water whole basins would sink into the sea. None
    for the coast, the marsh and the like (their ground does lie at the water), or a level under it (a sea asked)."""
    ow = region.get('over_water') or []
    if water is None or len(ow) < 3 or ow[1] <= 1000 or level <= water + 256:
        return None
    return water + 200.0, 384.0                  # (over the shore band: lowland is dry ground, not beach)


def _soft_floor(v, floor, k):
    """v kept over floor: unchanged k over it and above, bending smoothly (slope and all) into it below that, so the
    lowest ground becomes lowland a little over the water, not sea."""
    d = v - floor
    return v if d >= k else floor + k * math.exp((d - k) / k)


def make(req, area):
    """req: {mode, seed, rough, level, things, ground, textures, scatter, shapes}. area: {x0, y0, x1, y1, cells:
    {(x, y): {cell, land, water, things}}, region (learnt, or None), models, have(key), tex_of(key), road_tex}.
    Returns {cells: {(x, y): land}, moves: [{key, p}], items: [{base, p, s, x, y}], report}."""
    x0, y0, x1, y1 = area['x0'], area['y0'], area['x1'], area['y1']
    if (x1 - x0 + 1) * (y1 - y0 + 1) > MAX_CELLS:
        raise ValueError('At most %d cells at once (12 x 12).' % MAX_CELLS)
    cells = area['cells']
    missing = [xy for xy in ((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)) if xy not in cells]
    if missing:
        raise ValueError('Cell %d, %d has no ground to change.' % missing[0])
    mode = req.get('mode', 'new')
    region = area.get('region')
    if mode in ('new', 'fit') and not region:
        raise ValueError('Pick the region it should be like.')
    rng = random.Random(int(req.get('seed') or 0))
    E = Grid(x0, y0, x1, y1)
    for (x, y), c in cells.items():
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        h = c['land']['h']
        bi, bj = (x - x0) * 32, (y - y0) * 32
        for r in range(SIDE):
            row = (bj + r) * E.nx + bi
            E.h[row:row + SIDE] = h[r * SIDE:(r + 1) * SIDE]
    N = len(E.h)
    width = min(E.nx, E.ny) * PT
    fade = min(4096.0, width / 4)
    keep = [smooth(E.edge_dist(n) / fade) for n in range(N)]
    shape_keep = [smooth(E.edge_dist(n) / 512.0) for n in range(N)]
    G = E.copy()
    rough = float(req.get('rough', 1.0))
    report = {'cells': len([1 for (x, y) in cells if x0 <= x <= x1 and y0 <= y <= y1]), 'mode': mode}
    if mode in ('new', 'fit') and req.get('ground', True):
        nr = region['noise']
        nz = LL.Noise(rng.randrange(1 << 30), nr['amps'], nr['ridge'])
        if mode == 'new':
            # (octaves up to twice the rectangle's width: wider ones would only tilt it)
            octs = [n for n, L in enumerate(LL.OCTAVES) if L <= width * 2]
            field = noise_grid(E, nz, octs)
            mean = sum(field) / N
            level = req.get('level')
            level = sum(E.h) / N if level in (None, '') else float(level)
            report['level'] = round(level, 1)
            lift = _dry_floor(region, area.get('water'), level)
            lifted = 0
            for n in range(N):
                w = keep[n]
                v = level + rough * (field[n] - mean)
                if lift and v < lift[0] + lift[1]:
                    lifted += w > 0.5 and v < lift[0]
                    v = _soft_floor(v, *lift)
                G.h[n] = E.h[n] * (1 - w) + v * w
            report['lifted'] = round(lifted / N, 3)
        else:
            big = _blur(E, 16)
            octs = [n for n, L in enumerate(LL.OCTAVES) if L <= 4096]
            field = noise_grid(E, nz, octs)
            for n in range(N):
                w = keep[n]
                fitted = big[n] + rough * field[n] + (E.h[n] - big[n]) * 0.25
                G.h[n] = E.h[n] * (1 - w) + fitted * w
    road_mask = [0.0] * N
    wet_mask = [0] * N
    water = area.get('water')
    report['shapes'] = []
    for s in req.get('shapes') or []:
        report['shapes'].append(apply_shape(G, s, shape_keep, water, rng, road_mask, wet_mask, region))
    settle(G, req.get('shapes') or [], shape_keep)
    _limit_steps(G, E)
    # (onto the 8-unit steps of the ground round it, so the saved ground is exactly this)
    rho = _residue(E)
    for n in range(N):
        if E.edge_dist(n) == 0:
            G.h[n] = E.h[n]
        else:
            G.h[n] = round(rho + 8 * round((G.h[n] - rho) / 8.0), 2)
    for k, s in enumerate(report['shapes']):
        s.update(_remeasure(G, (req.get('shapes') or [])[k], s))
    out_cells = {}
    paint = mode in ('new', 'fit') and req.get('textures', True)
    painter = Painter(region) if region else None
    tex_of = area['tex_of']
    road_tex = area.get('road_tex')
    tex_noise = {}

    def patch(key, x, y):
        nz = tex_noise.get(key)
        if nz is None:
            nz = tex_noise[key] = LL.Noise(hash(key) & 0xFFFFFF ^ int(req.get('seed') or 0), [1.0], 0.0)
        return math.exp(1.4 * nz.one(x / 900.0, y / 900.0))
    changed_tex = 0
    for (x, y), c in cells.items():
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        L = c['land']
        bi, bj = (x - x0) * 32, (y - y0) * 32
        h = [G.h[(bj + r) * E.nx + bi + k] for r in range(SIDE) for k in range(SIDE)]
        cw = c.get('water')
        qs = []
        for q in range(4):
            quarter = L['q'][q]
            qi, qj = bi + (q & 1) * 16, bj + (q >> 1) * 16
            touched = paint or any(road_mask[(qj + r) * E.nx + qi + k] > 0 or
                                   (painter and abs(G.h[(qj + r) * E.nx + qi + k] - E.h[(qj + r) * E.nx + qi + k]) > 100)
                                   for r in range(17) for k in range(17))
            if not touched:
                qs.append(quarter)
                continue
            old = quarter_fractions(quarter)
            fr = {k: list(v) for k, v in old.items()}
            for r in range(17):
                for k in range(17):
                    i = r * 17 + k
                    n = (qj + r) * E.nx + qi + k
                    gi, gj = n % E.nx, n // E.nx
                    mix = 0.0
                    if painter and (paint or abs(G.h[n] - E.h[n]) > 100):
                        mix = keep[n] if paint else min(1.0, abs(G.h[n] - E.h[n]) / 300.0) * shape_keep[n]
                    rm = road_mask[n] if road_tex else 0.0
                    if mix <= 0 and rm <= 0:
                        continue
                    for key in fr:
                        fr[key][i] *= (1 - mix) * (1 - rm)
                    if mix > 0:
                        deg, _dx, _dy = G.slope(gi, gj)
                        px, py = G.xy(n)
                        odds = painter.odds(deg, G.relief(gi, gj), LL.wet_band(G.h[n], cw))
                        ws = {key: v * patch(key, px, py) for key, v in odds.items()}
                        ws = {key: v * v for key, v in ws.items()}
                        tot = sum(ws.values()) or 1.0
                        for key, v in ws.items():
                            fr.setdefault(key, [0.0] * 289)[i] += mix * (1 - rm) * v / tot
                    if rm > 0:
                        fr.setdefault(road_tex, [0.0] * 289)[i] += rm
            qs.append(compose(fr, tex_of))
            changed_tex += 1
        out_cells[(x, y)] = {'h': h, 'c': L.get('c'), 'q': qs, 'hide': int(L.get('hide') or 0)}
    report['quarters_painted'] = changed_tex
    # things standing on the changed ground go up and down with it (as the Ground brush does)
    moves, existing = [], []
    before = 0
    for (x, y), c in cells.items():
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        for t in c.get('things') or []:
            if t.get('state') == 'removed':
                continue
            before += 1
            existing.append((t['p'][0], t['p'][1], 64.0 if t.get('grows') else 250.0))
            if t.get('fx') or not t.get('key'):
                continue
            was, now = E.at(t['p'][0], t['p'][1]), G.at(t['p'][0], t['p'][1])
            if abs(now - was) < 0.5 or abs(t['p'][2] - was) > 200:
                continue
            p = list(t['p'])
            p[2] = round(p[2] + now - was, 2)
            moves.append({'key': t['key'], 'p': p})
    report['before'] = before
    report['moved'] = len(moves)
    items = []
    if mode in ('new', 'fit') and req.get('scatter', True) and float(req.get('things', 1.0)) > 0:
        items = scatter(G, E, area, region, keep, road_mask, wet_mask, existing, rng, float(req.get('things', 1.0)))
    report['scattered'] = len(items)
    fams = {}
    for it in items:
        fams[it['family']] = fams.get(it['family'], 0) + 1
    report['families'] = fams
    report['after'] = before + len(items)
    report['heights'] = [round(min(G.h), 1), round(max(G.h), 1)]
    fl = bu = 0
    for it in items:
        got = feet(G.at, it['shape'], it['p'], it['s'])
        fl += got == 'float'
        bu += got == 'buried'
    report['floating'], report['buried'] = fl, bu
    for it in items:
        it.pop('shape', None)
    return {'cells': out_cells, 'moves': moves, 'items': items, 'report': report}


def _plateau_ring(poly, out):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    ring = []
    for px, py in poly:
        d = math.hypot(px - cx, py - cy) or 1.0
        ring.append((px + (px - cx) / d * out, py + (py - cy) / d * out))
    return ring


def _peak(G, s):
    """How high a hill, mountain or plateau stands over the ground round it now."""
    if s['kind'] == 'plateau':
        P = s.get('_plateau')
        if not P:
            return None
        top = sum(G.h[n] for n in P['inner']) / len(P['inner']) if P['inner'] else G.h[P['mask'][0][0]]
        return top - _ring_mean(G, P['ring'])
    if s['kind'] in ('hill', 'mountain'):
        x, y = s['at']
        r = max(256.0, float(s.get('r') or 2048))
        ring = [(x + math.cos(a) * r, y + math.sin(a) * r) for a in (k * math.pi / 12 for k in range(24))]
        return G.at(x, y) - _ring_mean(G, ring)
    return None


def settle(G, shapes, keep, rounds=3):
    """Shapes drawn later can lower or raise the ground round an earlier hill (a lake beside it, a valley below):
    each hill and mountain is put right again, so it stands as high as asked over the ground round it as it ends up."""
    for _ in range(rounds):
        worst = 0.0
        for s in shapes:
            if s['kind'] not in ('hill', 'mountain', 'plateau'):
                continue
            got = _peak(G, s)
            if got is None:
                continue
            off = float(s.get('height') or (600 if s['kind'] == 'plateau' else 1000)) - got
            worst = max(worst, abs(off))
            if abs(off) < 2:
                continue
            if s['kind'] == 'plateau':
                for n, m in s['_plateau']['mask']:
                    G.h[n] += off * m
                continue
            x, y = s['at']
            r = max(256.0, float(s.get('r') or 2048))
            for n in _near(G, x - r, y - r, x + r, y + r):
                px, py = G.xy(n)
                d = math.hypot(px - x, py - y)
                if d < r:
                    G.h[n] += off * (math.cos(math.pi * d / r) + 1) / 2 * keep[n]
        if worst < 2:
            return


def _limit_steps(G, E, most=984.0, passes=60):
    """No two points next to each other more than `most` apart (VHGT keeps steps of at most 127 x 8 between
    them): where they are, both are drawn together, the rectangle's edge held. A safety net; shapes make no such
    cliffs themselves."""
    nx, ny = G.nx, G.ny
    h = G.h
    fixed = [E.edge_dist(n) == 0 for n in range(len(h))]
    for _ in range(passes):
        bad = 0
        for j in range(ny):
            for i in range(nx):
                n = j * nx + i
                for m in ((n + 1) if i + 1 < nx else None, (n + nx) if j + 1 < ny else None):
                    if m is None:
                        continue
                    d = h[m] - h[n]
                    if abs(d) <= most:
                        continue
                    bad += 1
                    over = (abs(d) - most) * (1 if d > 0 else -1)
                    if fixed[n] and fixed[m]:
                        continue
                    if fixed[n]:
                        h[m] -= over
                    elif fixed[m]:
                        h[n] += over
                    else:
                        h[m] -= over / 2
                        h[n] += over / 2
        if not bad:
            return


def _residue(E):
    """The 8-unit steps the rectangle's edge points are on (its cells' VHGT start, mod 8)."""
    counts = {}
    for n in range(len(E.h)):
        if E.edge_dist(n) == 0:
            r = round(E.h[n] % 8.0, 2) % 8.0
            counts[r] = counts.get(r, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0] if counts else 0.0


def _remeasure(G, s, got):
    """A shape's height measured again once the ground is on its 8-unit steps."""
    kind = s['kind']
    if kind in ('hill', 'mountain', 'plateau'):
        got = _peak(G, s)
        return {'made': round(got, 1)} if got is not None else {}
    return {}


def scatter(G, E, area, region, keep, road_mask, wet_mask, existing, rng, density):
    """The region's things over the new ground, as often as they grow in the region a cell, on the slopes they grow
    on, kept apart as far as they are there, seated by their foot."""
    T = Things(region, area['models'], area['have'])
    if not T.list:
        return []
    x0, y0 = area['x0'] * 4096.0, area['y0'] * 4096.0
    x1, y1 = (area['x1'] + 1) * 4096.0, (area['y1'] + 1) * 4096.0
    ncell = (area['x1'] - area['x0'] + 1) * (area['y1'] - area['y0'] + 1)
    water = {}
    for xy, c in area['cells'].items():
        water[xy] = c.get('water')
    hashed = {}
    HS = 256.0
    for px, py, r in existing:
        hashed.setdefault((int(px // HS), int(py // HS)), []).append((px, py, r))
    total_want = sum(t['per_cell'] for t in T.list) * ncell * density
    if total_want > MAX_THINGS:
        density *= MAX_THINGS / total_want
    clump = {f: LL.Noise(rng.randrange(1 << 30), [1.0], 0.0) for f in ('tree', 'rock', 'plant')}
    fam = region.get('families') or {}
    items = []

    def clear(px, py, r):
        cx, cy = int(px // HS), int(py // HS)
        for i in range(cx - 2, cx + 3):
            for j in range(cy - 2, cy + 3):
                for qx, qy, qr in hashed.get((i, j), ()):
                    if math.hypot(qx - px, qy - py) < max(r, qr):
                        return False
        return True
    for t in T.list:
        want = t['per_cell'] * ncell * density
        n = int(want) + (1 if rng.random() < want - int(want) else 0)
        sh = t['shape']
        spacing = max(48.0, min(600.0, 0.5 * (t.get('near') or 200.0)))
        ck = fam.get(t['family'], {}).get('clump', 1.0)
        cl = min(1.0, max(0.0, (ck - 1.0) / 6.0))       # (how much they keep together: 0 evenly, 1 in groves)
        tries = 0
        placed = 0
        while placed < n and tries < n * 25:
            tries += 1
            px, py = rng.uniform(x0, x1), rng.uniform(y0, y1)
            gi, gj = int(round(px / PT)) - G.X0, int(round(py / PT)) - G.Y0
            k = max(0, min(G.ny - 1, gj)) * G.nx + max(0, min(G.nx - 1, gi))
            if keep[k] < 0.5 or road_mask[k] > 0.1:
                continue
            deg, dx, dy = G.slope(gi, gj)
            sb = LL.slope_band(deg)
            if rng.random() > (t['pref'][sb] if sb < len(t['pref']) else 0.0):
                continue
            z0 = G.h[k]
            w = water.get((int(px // 4096), int(py // 4096)))
            wb = 0 if wet_mask[k] else LL.wet_band(z0, w)
            if not t['wetok'][wb]:
                continue
            if cl and rng.random() > (1 - cl) + cl * smooth(0.5 + 0.9 * clump[t['family']].one(px / 3000.0, py / 3000.0)):
                continue
            if not clear(px, py, spacing):
                continue
            rz = rng.uniform(0, 2 * math.pi)
            lean = t.get('lean') or 0.0
            rx = math.atan(dy) * lean
            ry = -math.atan(dx) * lean
            mean, sd = t['scale']
            s = max(mean * 0.6, min(mean * 1.5, rng.gauss(mean, sd))) if sd else mean
            s = round(max(0.1, s), 3)
            height = (sh['hi'] - sh['lo']) * s
            depth = max(2.0, min(t.get('depth') or 2.0, height * 0.3))
            z = seat(G, sh, px, py, rx, ry, rz, s, depth)
            p = [round(px, 2), round(py, 2), round(z, 2), round(rx, 4), round(ry, 4), round(rz, 4)]
            if feet(G.at, sh, p, s) == 'buried':
                continue                # (too flat for this slope: its foot in the ground would bury it whole)
            hashed.setdefault((int(px // HS), int(py // HS)), []).append((px, py, spacing))
            items.append({'base': t['key'], 'p': p, 's': s, 'x': int(px // 4096), 'y': int(py // 4096),
                          'family': t['family'], 'shape': sh})
            placed += 1
    return items

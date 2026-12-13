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


RIVER_WATER = 'Skyrim.esm:1063A9'       # (Water1024River: the game's placeable river water, 1,024 square)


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


ERODE_STEP = 2.0           # (the most one drop wears in one step, game units)


def erode(G, at, R, rain, rng, keep, scree=True):
    """Rain over a circle (at, radius R): drops run downhill, wear the ground where they speed up and drop what they
    carry where they slow (hydraulic erosion, after Beyer's droplets), then ground steeper than scree lies (35 degrees)
    slumps to its lowest neighbour (thermal). Fades to nothing at the circle's rim and the rectangle's edge (keep).
    Returns (flow {n: drops that passed}, sediment {n: height laid down}, deepest cut)."""
    cx, cy = at
    i0 = max(1, int(math.floor(cx / PT - R / PT)) - G.X0)
    i1 = min(G.nx - 2, int(math.ceil(cx / PT + R / PT)) - G.X0)
    j0 = max(1, int(math.floor(cy / PT - R / PT)) - G.Y0)
    j1 = min(G.ny - 2, int(math.ceil(cy / PT + R / PT)) - G.Y0)
    if i1 <= i0 or j1 <= j0:
        return {}, {}, 0.0
    nx = G.nx
    w = {}
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            n = j * nx + i
            x, y = (G.X0 + i) * PT, (G.Y0 + j) * PT
            d = math.hypot(x - cx, y - cy)
            if d < R and keep[n] > 0:
                w[n] = keep[n] * smooth(min(1.0, (R - d) / (R * 0.3)))
    if not w:
        return {}, {}, 0.0
    SC = 1024.0                              # (heights in kilo-units: a slope of 1 point up per point across reads 0.125)
    h = [v / SC for v in G.h]
    old = list(h)
    flow, sed = {}, {}
    inertia, cap_k, min_cap, dep_k, ero_k, evap, grav, steps = 0.05, 4.0, 0.01, 0.3, 0.3, 0.02, 4.0, 48
    keys = list(w)
    drops = int(len(keys) * max(0.1, min(5.0, rain)))
    def height_grad(px, py):
        ix, iy = int(px), int(py)
        fx, fy = px - ix, py - iy
        n = iy * nx + ix
        a, b, c, d = h[n], h[n + 1], h[n + nx], h[n + nx + 1]
        gx = (b - a) * (1 - fy) + (d - c) * fy
        gy = (c - a) * (1 - fx) + (d - b) * fx
        return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy, gx, gy
    for _ in range(drops):
        n0 = keys[rng.randrange(len(keys))]
        px, py = n0 % nx + rng.random(), n0 // nx + rng.random()
        dx = dy = 0.0
        speed, water_, carry = 1.0, 1.0, 0.0
        for _s in range(steps):
            ix, iy = int(px), int(py)
            if not (i0 <= ix < i1 and j0 <= iy < j1):
                break
            n = iy * nx + ix
            fx, fy = px - ix, py - iy
            hh, gx, gy = height_grad(px, py)
            dx = dx * inertia - gx * (1 - inertia)
            dy = dy * inertia - gy * (1 - inertia)
            ln = math.hypot(dx, dy)
            if ln < 1e-9:
                break
            dx, dy = dx / ln, dy / ln
            px, py = px + dx, py + dy
            if not (i0 <= int(px) < i1 and j0 <= int(py) < j1):
                break
            flow[n] = flow.get(n, 0) + 1
            nh = height_grad(px, py)[0]
            dh = nh - hh
            cap = max(-dh * speed * water_ * cap_k, min_cap)
            corners = ((n, (1 - fx) * (1 - fy)), (n + 1, fx * (1 - fy)), (n + nx, (1 - fx) * fy), (n + nx + 1, fx * fy))
            if carry > cap or dh > 0:
                put = min(dh, carry) if dh > 0 else (carry - cap) * dep_k
                carry -= put
                for m, f in corners:
                    if m in w:
                        h[m] += put * f
                        sed[m] = sed.get(m, 0.0) + put * f * SC
            else:
                take = min((cap - carry) * ero_k, -dh, ERODE_STEP / SC)
                for m, f in corners:
                    if m in w:
                        t = take * f * w[m]
                        h[m] -= t
                        carry += t
            speed = math.sqrt(max(0.0, speed * speed + dh * grav * -1))
            water_ *= (1 - evap)
    # (scree: ground steeper than 35 degrees slumps half its excess to its lowest neighbour, a few passes)
    talus = math.tan(math.radians(35)) * PT / SC
    for _p in range(4 if scree else 0):
        for n in keys:
            low = min((h[n + o], n + o) for o in (1, -1, nx, -nx))
            ex = h[n] - low[0] - talus
            if ex > 0 and low[1] in w:
                mv = ex * 0.25 * w[n]
                h[n] -= mv
                h[low[1]] += mv
    deepest = 0.0
    for n in keys:
        nv = old[n] + (h[n] - old[n]) * w[n]
        G.h[n] = nv * SC
        deepest = max(deepest, (old[n] - nv) * SC)
    return flow, sed, deepest


def _area_textures(E, cells, x0, y0, x1, y1):
    """The rectangle's commonest top texture on steep ground (past 35 degrees) and on flat ground (under 12)."""
    steep, flat = {}, {}
    for (x, y), c in cells.items():
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        bi, bj = (x - x0) * 32, (y - y0) * 32
        for q in range(4):
            fr = quarter_fractions(c['land']['q'][q])
            if not fr:
                continue
            qi, qj = bi + (q & 1) * 16, bj + (q >> 1) * 16
            for r in range(0, 17, 2):
                for k in range(0, 17, 2):
                    i = r * 17 + k
                    top = max(fr, key=lambda t: fr[t][i])
                    deg = E.slope(qi + k, qj + r)[0]
                    if deg > 35:
                        steep[top] = steep.get(top, 0) + 1
                    elif deg < 12:
                        flat[top] = flat.get(top, 0) + 1
    pick = lambda d: max(d, key=d.get) if d else None
    return pick(steep), pick(flat)


def apply_shape(G, s, keep, water, rng, road_mask, wet_mask, region, cell_water=None):
    """One drawn shape onto the grid. keep[n]: how much point n may change (0 on the rectangle's edge). Returns what
    it came out at: {kind, asked, made}."""
    kind = s['kind']
    if kind == 'erode':
        flow, sed, deepest = erode(G, s['at'], max(512.0, float(s.get('r') or 4096)),
                                   float(s.get('rain') or 1.0), rng, keep)
        s['_flow'], s['_sed'] = flow, sed
        med = sorted(flow.values())[len(flow) // 2] if flow else 1
        s['_med'] = max(1, med)
        return {'kind': 'erode', 'asked': float(s.get('rain') or 1.0), 'made': round(deepest, 1),
                'channels': sum(1 for v in flow.values() if v >= 4 * s['_med']), 'settled': sum(1 for v in sed.values() if v >= 8)}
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
        # (water where it's drawn: testers, 6 Dec 2026, a river and a lake by Whiterun dug pits thousands deep with
        # cliff walls: the bed went under the WORLD's water, Tamriel's sea level, far below the plains, and Depth
        # changed nothing up there. Above the sea, as the game's own highland rivers and lakes, the water lies just
        # under the ground where it's drawn: a lake at the lowest point of its shore, a river stepping down cell by
        # cell along its course (each cell holds one water height, XCLW), never uphill; each cell it crosses gets that
        # height (s['_cell_water'], set by landserve in the same Undo). Near the sea, as before.)
        CELL = 4096.0
        if kind == 'river':
            samples = [(_point_on(pts, lens, a)[:2]) for a in [k * 256.0 for k in range(int(lens[-1] // 256) + 1)] + [lens[-1]]]
        else:
            per = sum(math.hypot(poly[(k + 1) % len(poly)][0] - poly[k][0], poly[(k + 1) % len(poly)][1] - poly[k][1]) for k in range(len(poly)))
            samples = []
            for k in range(len(poly)):
                (ax, ay), (bx, by) = poly[k], poly[(k + 1) % len(poly)]
                m = max(1, int(math.hypot(bx - ax, by - ay) // 256))
                samples += [(ax + (bx - ax) * t / m, ay + (by - ay) * t / m) for t in range(m)]
        ground = [G.at(x, y) for x, y in samples]
        highland = cell_water is not None and (water is None or min(ground) > water + 200)
        # (a river above the sea carries water of its own, as the game's highland rivers do: the game's placeable
        # river water in squares along its course, level in each reach and stepping down from one to the next. A cell
        # holds ONE water height, and giving the cells the river's put every lower piece of ground in them under
        # water too: a tester's river by Whiterun, 13 Dec 2026, "the water spills all over the place")
        own = highland and kind == 'river'
        tiles, reach_lv, hop, side = [], [], 0.0, 0.0
        if not highland and water is None:
            raise ValueError('This world has no water: a %s needs a water level (the worldspace\'s Water).' % kind)
        levels = {}                                 # (cell -> its water height)
        if highland and kind == 'lake':
            lv = min(ground) - 24.0
            levels = {'lake': lv}
        elif highland:
            if ground[0] < ground[-1]:              # (it runs downhill: from its higher end)
                pts = pts[::-1]
                lens = _lens(pts)
                samples, ground = samples[::-1], ground[::-1]
            side = W + 128.0                        # (a square of water a little wider than the bed, every quarter
            hop = side / 4                          # square: on a slope it comes down in steps a quarter the height)
            at = [min(lens[-1], k * 256.0) for k in range(len(ground))]
            low, k = float('inf'), 0
            while True:
                a = min(lens[-1], k * hop)
                low = min([low] + [g - 24.0 for g, s_at in zip(ground, at) if abs(s_at - a) <= side / 2])   # (under the ground all along its square; never uphill)
                reach_lv.append(low)
                x, y, tx, ty = _point_on(pts, lens, a)
                tiles.append({'base': RIVER_WATER, 'p': [round(x, 1), round(y, 1), round(low, 1), 0.0, 0.0, round(math.atan2(tx, ty), 4)],
                              's': round(side / 1024.0, 3), 'x': int(x // CELL), 'y': int(y // CELL)})
                if a >= lens[-1]:
                    break
                k += 1

        def level_at(px, py):
            if not highland:
                return water
            if kind == 'lake':
                return levels['lake']
            # (the highest reach whose square lies over this point: its water is the one seen here)
            _d, along = _line_dist(px, py, pts, lens)
            return reach_lv[max(0, min(len(reach_lv) - 1, int(math.floor((along - side / 2) / hop)) + 1))]
        reach = 3000.0 if not highland else min(3000.0, max(512.0, depth * 3))
        beds, wet_cells = [], set()
        for n in _near(G, min(xs) - reach - half, min(ys) - reach - half, max(xs) + reach + half, max(ys) + reach + half):
            px, py = G.xy(n)
            d = dist(px, py)
            if d > reach:
                continue
            lv = level_at(px, py)
            if d <= 0:
                # (the bed: deepest in the middle)
                f = min(1.0, -d / (half if kind == 'lake' else half)) if half else 1.0
                want = lv - 20 - (depth - 20) * math.sqrt(max(0.0, f))
                if G.h[n] > want:           # (only ever deeper: ground already under the water stays)
                    G.h[n] -= (G.h[n] - want) * keep[n]
                    if f > 0.8:
                        beds.append(lv - G.h[n])
                wet_mask[n] = 1
                wet_cells.add((int(px // CELL), int(py // CELL)))
            else:
                # (the banks: brought down to the water's slope near it, less and less towards the reach's end)
                want = lv + 30 + d * bank
                if G.h[n] > want:
                    G.h[n] -= (G.h[n] - want) * keep[n] * (1 - smooth((d - reach * 0.4) / (reach * 0.6)))
                elif own and d < 220 and G.h[n] < lv + 24:
                    G.h[n] += (lv + 24 - G.h[n]) * keep[n]      # (a low bank raised to hold the river's own water)
        made = max(beds) if beds else 0.0
        if own:
            s['_water_tiles'] = tiles
        elif highland:
            s['_cell_water'] = {c: round(levels['lake'], 1) for c in wet_cells}
        shown = (levels['lake'] if kind == 'lake' else min(reach_lv)) if highland else water
        return {'kind': kind, 'asked': depth, 'made': round(made, 1), 'water': round(shown, 1), 'carved': len(beds),
                'own_water': highland, 'water_squares': len(tiles)}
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


BUILT_FEATHER = 384.0       # (built ground kept, the new land blended in over this outside it)


def _keep_built(G, E, cells):
    """The ground under and round what's built (houses, walls, streets, roads, ruins: things the area marks 'built'
    with their radius 'r') is kept as it was, the new land blended into it over BUILT_FEATHER: buildings don't follow
    the ground, so reshaping under them sank or buried a town (a tester's Fit over Whiterun, 6 Dec 2026). Returns how
    many points were kept wholly."""
    keep = {}
    for (cx, cy), c in cells.items():
        if c.get('city'):
            # (a walled city's own cell: kept whole, blended into the land round it)
            reach = BUILT_FEATHER
            i0, i1 = int((cx * 4096 - reach) // PT) - G.X0, int(((cx + 1) * 4096 + reach) // PT) - G.X0
            j0, j1 = int((cy * 4096 - reach) // PT) - G.Y0, int(((cy + 1) * 4096 + reach) // PT) - G.Y0
            for j in range(max(0, j0), min(G.ny - 1, j1) + 1):
                for i in range(max(0, i0), min(G.nx - 1, i1) + 1):
                    px, py = (G.X0 + i) * PT, (G.Y0 + j) * PT
                    d = math.hypot(max(cx * 4096 - px, 0, px - (cx + 1) * 4096), max(cy * 4096 - py, 0, py - (cy + 1) * 4096))
                    w = 1.0 if d <= 0 else 1.0 - smooth(d / BUILT_FEATHER)
                    n = j * G.nx + i
                    if w > keep.get(n, 0.0):
                        keep[n] = w
    for c in cells.values():
        for t in (c.get('things') or []) + (c.get('kept') or []):
            if not t.get('built'):
                continue
            x, y, r = t['p'][0], t['p'][1], float(t.get('r') or 128.0)
            reach = r + BUILT_FEATHER
            i0, i1 = int(math.floor((x - reach) / PT)) - G.X0, int(math.ceil((x + reach) / PT)) - G.X0
            j0, j1 = int(math.floor((y - reach) / PT)) - G.Y0, int(math.ceil((y + reach) / PT)) - G.Y0
            for j in range(max(0, j0), min(G.ny - 1, j1) + 1):
                for i in range(max(0, i0), min(G.nx - 1, i1) + 1):
                    d = math.hypot((G.X0 + i) * PT - x, (G.Y0 + j) * PT - y) - r
                    w = 1.0 if d <= 0 else 1.0 - smooth(d / BUILT_FEATHER)
                    if w > 0:
                        n = j * G.nx + i
                        if w > keep.get(n, 0.0):
                            keep[n] = w
    whole = 0
    for n, w in keep.items():
        G.h[n] = E.h[n] * w + G.h[n] * (1 - w)
        whole += w >= 1.0
    return whole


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
            # (centred, as New ground's is: a region's noise with sharp floors (Tundra's) averages well under nothing,
            # and the whole area sank by it, about 150 there: testers, 6 Dec 2026)
            mean = sum(field) / N
            field = [v - mean for v in field]
            fitted = [big[n] + rough * field[n] + (E.h[n] - big[n]) * 0.25 for n in range(N)]
            # (and kept at the ground's own height: smoothing the big shape lowers a hill and raises a valley, so the
            # area round Whiterun's hill sank and Riverwood's valley rose by 88; the change is levelled out over the
            # area, keep-weighted, so Fit changes the roughness, not the height)
            wsum = sum(keep) or 1.0
            shift = sum(keep[n] * (fitted[n] - E.h[n]) for n in range(N)) / wsum
            for n in range(N):
                w = keep[n]
                G.h[n] = E.h[n] * (1 - w) + (fitted[n] - shift) * w
    road_mask = [0.0] * N
    wet_mask = [0] * N
    water = area.get('water')
    # (each cell's own water, for rivers and lakes above the sea; not for worlds of one's own, whose cells keep the
    # world's water)
    cell_water = None if any('|' in str(c.get('cell')) for c in area['cells'].values()) else \
        {xy: c.get('water') for xy, c in area['cells'].items()}
    report['shapes'] = []
    for s in req.get('shapes') or []:
        report['shapes'].append(apply_shape(G, s, shape_keep, water, rng, road_mask, wet_mask, region, cell_water))
    # (Erode's channels and settled sediment, painted with the area's own steep-ground and flat-ground textures)
    erode_paint = []
    erodes = [s for s in req.get('shapes') or [] if s.get('kind') == 'erode']
    if erodes and req.get('textures', True):
        steep, flat = _area_textures(E, cells, x0, y0, x1, y1)
        flow, sed = {}, {}
        for s in erodes:
            for n, v in (s.get('_flow') or {}).items():
                flow[n] = flow.get(n, 0) + v / s.get('_med', 1)
            for n, v in (s.get('_sed') or {}).items():
                sed[n] = sed.get(n, 0.0) + v
        if steep:
            erode_paint.append(({n: min(1.0, (v - 4) / 8.0) for n, v in flow.items() if v > 4}, steep))
        if flat and flat != steep:
            erode_paint.append(({n: min(1.0, v / 48.0) for n, v in sed.items() if v > 6}, flat))
        report['erode_textures'] = {'channels': steep, 'sediment': flat}
    settle(G, req.get('shapes') or [], shape_keep)
    if req.get('keep_built', True):
        report['kept_built'] = _keep_built(G, E, cells)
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
        # (a point the make didn't change keeps this cell's own height: neighbouring cells needn't agree on their
        # shared edge in the game (a walled city's ground beside the parent's it borrows: up to 1,056 apart round
        # Whiterun), and the grid holds one height a point, so the city's edge had taken Tamriel's)
        h = [G.h[n] if abs(G.h[n] - E.h[n]) > 0.01 else L['h'][r * SIDE + k]
             for r in range(SIDE) for k in range(SIDE) for n in ((bj + r) * E.nx + bi + k,)]
        cw = c.get('water')
        qs = []
        for q in range(4):
            quarter = L['q'][q]
            qi, qj = bi + (q & 1) * 16, bj + (q >> 1) * 16
            touched = paint or any((qj + r) * E.nx + qi + k in m for m, _t in erode_paint
                                   for r in range(17) for k in range(17)) or any(road_mask[(qj + r) * E.nx + qi + k] > 0 or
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
                    for m, t in erode_paint:
                        v = m.get(n, 0.0) * 0.8
                        if v > 0:
                            for key in fr:
                                fr[key][i] *= (1 - v)
                            fr.setdefault(t, [0.0] * 289)[i] += v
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
    if region and req.get('scatter', mode != 'shapes') and float(req.get('things', 1.0)) > 0 and (mode != 'shapes' or req.get('shapes')):
        existing, blocked, _have = standing(G, area)
        inside = None
        if mode == 'shapes':
            # (onto what the shapes made: the ground they changed)
            inside = [1 if abs(G.h[n] - E.h[n]) > 16 and shape_keep[n] >= 0.5 else 0 for n in range(N)]
        items = scatter(G, E, area, region, keep, road_mask, wet_mask, existing, rng, float(req.get('things', 1.0)),
                        inside=inside, blocked=blocked)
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
    # (the water heights rivers and lakes above the sea give the cells they cross: the lowest where two meet)
    water_at = {}
    for s in req.get('shapes') or []:
        for c, lv in (s.get('_cell_water') or {}).items():
            if c in out_cells and (c not in water_at or lv < water_at[c]):
                water_at[c] = lv
    # (never below water the cell has already: a pond in the cell of the river north of Riverwood set its water to
    # -462 under the river's -250, which drains the river in the whole cell (an agent's run, 10 Dec 2026). The cell's
    # own water stays; the flood count below then says what the pond's hollow and the ground round it would do)
    sea = area.get('water')
    for c in list(water_at):
        had = (cells.get(c) or {}).get('water')
        if had is not None and had > water_at[c] and (sea is None or had > sea + 200):
            water_at[c] = had
    # (a cell holds ONE water height: a pond above the sea gives its whole cell that height, so any ground in the
    # cell lower than it outside the pond goes under too. An agent's pond by Riverwood flooded the town's streets,
    # 10 Dec 2026. Counted here, per cell: ground points (128 apart) under the water that aren't the pond's own, and
    # the things standing there; landserve refuses such water unless asked)
    floods = {}
    for c, lv in water_at.items():
        had = (cells.get(c) or {}).get('water')
        if had is not None and sea is not None and had <= sea + 200:
            had = None                          # (the sea's level: nothing in this cell was under water of its own)
        pts, under = 0, []
        for j in range(G.ny):
            for i in range(G.nx):
                n = j * G.nx + i
                px, py = G.xy(n)
                if int(px // 4096) != c[0] or int(py // 4096) != c[1] or wet_mask[n]:
                    continue
                if G.h[n] < lv - 8 and not (had is not None and G.h[n] < had):   # (newly under: not the river's own)
                    pts += 1
                    under.append((px, py))
        if pts >= 6:
            things = 0
            for t in (cells.get(c) or {}).get('things') or []:
                tp = t.get('p') or [0, 0, 0]
                if tp[2] < lv and any(abs(tp[0] - ux) <= 128 and abs(tp[1] - uy) <= 128 for ux, uy in under):
                    things += 1
            floods['%d,%d' % c] = {'level': round(lv, 1), 'ground_under': pts, 'things_under': things}
    if floods:
        report['floods'] = floods
    if water_at:                                # (the water each cell will have: a cell's own water is never lowered)
        report['cell_water'] = {'%d,%d' % c: round(lv, 1) for c, lv in water_at.items()}
    # (a river's own water, only where its bed was dug: ground kept for what's built on it (a road, a ruin, a town) is
    # put back after the shapes, and the squares there would lie under it; said, so the line can be moved)
    tiles, dry = [], 0
    for s in req.get('shapes') or []:
        for t in s.get('_water_tiles') or []:
            x, y, z = t['p'][:3]
            ux, uy = math.sin(t['p'][5]), math.cos(t['p'][5])
            q = t['s'] * 256.0
            if not any(G.at(x + ux * k, y + uy * k) < z - 4 for k in (-q, 0.0, q)):
                dry += 1
            elif (t['x'], t['y']) in out_cells:
                tiles.append(dict(t))
    if dry:
        report.setdefault('warnings', []).append(
            'The river is dry for %d of its %d squares: the ground there is kept as it is for what is built on it (a road, '
            'a ruin, a town). Draw the line round those.' % (dry, dry + len(tiles)))
    return {'cells': out_cells, 'moves': moves, 'items': items, 'report': report, 'water': water_at, 'water_tiles': tiles}


FOOT_NEAR = 300.0            # (a mesh covers the ground where it rises out of it and comes this near it)


def standing(G, area):
    """What already stands in the area, for a scatter to keep clear of and count: [(x, y, r)] for what grows (its
    trunk), blocked[n] for points the rest covers (t['foot3d'], [(x, y, zlo, zhi)] placed: a square of the plan
    covers the ground where the mesh rises out of it there and its lowest part is within FOOT_NEAR of it, so a
    mountain's buried slab, a bridge's deck high over the ground and a tree's crown don't), else a circle of 250;
    road meshes with a wider margin; have {base: count} of what grows there."""
    existing, blocked, have = [], [0] * len(G.h), {}
    for c in area['cells'].values():
        for t in c.get('things') or []:
            if t.get('state') == 'removed' or t.get('fx'):
                continue
            x, y = t['p'][0], t['p'][1]
            if t.get('actor'):
                existing.append((x, y, 64.0))
            elif t.get('grows'):
                existing.append((x, y, 64.0))
                if t.get('base'):
                    have[t['base']] = have.get(t['base'], 0) + 1
            elif t.get('foot3d') is not None:
                pts = []
                for fx, fy, zlo, zhi in t['foot3d']:
                    g = G.at(fx, fy)
                    if zhi > g + 4 and zlo < g + FOOT_NEAR:
                        pts.append((fx, fy))
                mark_blocked(G, blocked, pts, 192.0 if t.get('road') else BLOCK)
            else:
                existing.append((x, y, 250.0))
    return existing, blocked, have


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


def scatter(G, E, area, region, keep, road_mask, wet_mask, existing, rng, density, inside=None, blocked=None):
    """Make's things: the region's over the rectangle (but its blended edge, or only `inside`), as region_scatter
    places them."""
    if inside is None:
        inside = [1 if keep[n] >= 0.5 else 0 for n in range(len(G.h))]
    return region_scatter(G, area, region, inside, rng, density, road_mask=road_mask, wet_mask=wet_mask,
                          existing=existing, blocked=blocked)['items']


# ---------- region scatter: fill an area as the game fills a region ----------
# For each of the region's things, its density at a point of slope band b is the game's: its placements on that band
# over the region's ground on that band, a point being 128 x 128 (per_cell / 1,024 x P(b | thing) / P(b | region)).
# So an area steeper than the region's usual gets fewer of what grows on the flat and more of what grows on slopes,
# as the game's own cells have them. Where each one goes: a random point of the area on a band it grows on (as often
# as it grows there), kept apart from its kind as far as the region keeps them (half the median nearest neighbour),
# gathered in groves by its family's clumping, never under water, on a road, inside the footprint of what already
# stands there or on ground the game hides; seated by its foot at the learnt depth; one that would float or be
# buried whole there is tried elsewhere.

SPREAD_MAX = 6.0            # (a band the region hardly has can't make a thing more than this many times thicker)
BLOCK = 96.0                # (how near the footprint of what stands there a new thing may come)
PER_CELL = 1024.0           # (points a cell: 32 x 32)


def band_rates(t, region_slopes):
    """A thing's placements per point on each slope band (the game's density there)."""
    n = float(t['n']) or 1.0
    out = []
    for b in range(len(t['slope'])):
        sl = region_slopes[b] if b < len(region_slopes) else 0.0
        out.append(0.0 if sl <= 0 else t['per_cell'] / PER_CELL * min(SPREAD_MAX, (t['slope'][b] / n) / sl))
    return out


def area_points(G, area, inside, road_mask=None, wet_mask=None, blocked=None):
    """The points a scatter may use, by slope band: [[(n, wet band)]...]. Left out: outside the area, roads, what
    stands there, under water, ground the game hides, cells without ground."""
    N = len(G.h)
    nb = len(LL.SLOPES) + 1
    water = {xy: c.get('water') for xy, c in area['cells'].items()}
    hidden = {xy: int((c.get('land') or {}).get('hide') or 0) for xy, c in area['cells'].items()}
    by_band = [[] for _ in range(nb)]
    for n in range(N):
        if not inside[n] or (road_mask and road_mask[n] > 0.1) or (blocked and blocked[n]):
            continue
        i, j = n % G.nx, n // G.nx
        px, py = (G.X0 + i) * PT, (G.Y0 + j) * PT
        cx, cy = int(min(px, (G.X0 + G.nx - 1) * PT - 1) // 4096), int(min(py, (G.Y0 + G.ny - 1) * PT - 1) // 4096)
        if (cx, cy) not in water:
            continue
        hq = hidden[(cx, cy)]
        if hq and (hq >> ((1 if px - cx * 4096 >= 2048 else 0) + (2 if py - cy * 4096 >= 2048 else 0))) & 1:
            continue                    # (ground the game doesn't draw: streets stand on it)
        wb = 0 if (wet_mask and wet_mask[n]) else LL.wet_band(G.h[n], water[(cx, cy)])
        if wb == 0:
            continue                    # (never under the water)
        deg, _dx, _dy = G.slope(i, j)
        by_band[LL.slope_band(deg)].append((n, wb))
    return by_band


def region_scatter(G, area, region, inside, rng, density=1.0, road_mask=None, wet_mask=None, existing=None,
                   inside_xy=None, blocked=None, have=None, clump_seed=None):
    """The region's things over the points of G where inside[n] is set. area: {cells: {(x, y): {water, land}},
    models, have(key)}. existing: [(x, y, r)] kept clear of (what grows there: its trunk); blocked[n]: points under
    what stands there (footprints, road meshes). inside_xy(x, y): is a spot in the area (a brush's circles).
    have {base: n}: as many of a base already in the area are taken off what's wanted of it. clump_seed: the groves'
    pattern from this seed rather than from rng (a whole world dressed in pieces: the groves run on across them).
    Returns {items: [{base, p, s, x, y, family, shape}], want: {key: expected}, points, bands: [points a band]}."""
    T = Things(region, area['models'], area['have'])
    nb = len(LL.SLOPES) + 1
    by_band = area_points(G, area, inside, road_mask, wet_mask, blocked)
    pts = sum(len(b) for b in by_band)
    out = {'items': [], 'want': {}, 'points': pts, 'bands': [len(b) for b in by_band]}
    if not T.list or not pts:
        return out
    sl = region.get('slopes') or [1.0 / nb] * nb
    plan = []
    for t in T.list:
        rates = band_rates(t, sl)
        weights = []
        for b in range(nb):
            pool = by_band[b]
            if not pool or b >= len(rates) or not rates[b]:
                weights.append(0.0)
                continue
            ok = len(pool) if all(t['wetok'][1:]) else sum(1 for _n, wb in pool if t['wetok'][wb])
            weights.append(rates[b] * ok * density)
        want = sum(weights)
        if want <= 0:
            continue
        out['want'][t['key']] = want
        there = (have or {}).get(t['key'], 0)
        if there:
            out.setdefault('there', {})[t['key']] = there
            f = max(0.0, want - there) / want
            weights = [x * f for x in weights]
            want *= f
            if want <= 0:
                continue
        plan.append((t, weights, want))
    total = sum(w for _t, _w, w in plan)
    if total > MAX_THINGS:
        plan = [(t, [x * MAX_THINGS / total for x in ws], w * MAX_THINGS / total) for t, ws, w in plan]
    HS = 256.0
    hashed = {}
    for px, py, r in existing or ():
        hashed.setdefault((int(px // HS), int(py // HS)), []).append((px, py, r))
    clump = {f: LL.Noise(rng.randrange(1 << 30) if clump_seed is None else clump_seed * 7919 + k, [1.0], 0.0)
             for k, f in enumerate(('tree', 'rock', 'plant'))}
    fam = region.get('families') or {}

    def clear(px, py, r):
        cx, cy = int(px // HS), int(py // HS)
        reach = 2 + int(r // HS)
        for i in range(cx - reach, cx + reach + 1):
            for j in range(cy - reach, cy + reach + 1):
                for qx, qy, qr in hashed.get((i, j), ()):
                    if math.hypot(qx - px, qy - py) < max(r, qr):
                        return False
        return True
    items = out['items']
    # (the commonest first: the rare fit in round them)
    for t, weights, want in sorted(plan, key=lambda e: -e[2]):
        n_want = int(want) + (1 if rng.random() < want - int(want) else 0)
        if not n_want:
            continue
        sh = t['shape']
        spacing = max(48.0, min(3000.0 if t.get('palette') else 600.0, 0.5 * (t.get('near') or 200.0)))  # (a palette's big rocks: their own reach)
        ck = fam.get(t['family'], {}).get('clump', 1.0)
        cl = min(1.0, max(0.0, (ck - 1.0) / 6.0))       # (how much they keep together: 0 evenly, 1 in groves)
        cum, acc = [], 0.0
        for w in weights:
            acc += w
            cum.append(acc)
        placed = tries = 0
        while placed < n_want and tries < n_want * 30:
            tries += 1
            b = min(nb - 1, bisect.bisect_left(cum, rng.random() * acc))
            pool = by_band[b]
            if not pool:
                continue
            k, wb = pool[rng.randrange(len(pool))]
            if not t['wetok'][wb]:
                continue
            i, j = k % G.nx, k // G.nx
            px = (G.X0 + i) * PT + rng.uniform(-PT / 2, PT / 2)
            py = (G.Y0 + j) * PT + rng.uniform(-PT / 2, PT / 2)
            if inside_xy and not inside_xy(px, py):
                continue
            if cl and rng.random() > (1 - cl) + cl * smooth(0.5 + 0.9 * clump[t['family']].one(px / 3000.0, py / 3000.0)):
                continue
            if not clear(px, py, spacing):
                continue
            deg, dx, dy = G.slope(i, j)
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
            if feet(G.at, sh, p, s) is not None:
                continue                # (it would float or be buried whole here: elsewhere)
            hashed.setdefault((int(px // HS), int(py // HS)), []).append((px, py, spacing))
            items.append({'base': t['key'], 'p': p, 's': s, 'x': int(px // 4096), 'y': int(py // 4096),
                          'family': t['family'], 'shape': sh})
            placed += 1
    return out


def mark_blocked(G, blocked, foot2d, margin=BLOCK):
    """Points of G within margin of any (x, y) of a footprint are taken."""
    for fx, fy in foot2d:
        i0 = int(math.floor((fx - margin) / PT)) - G.X0
        i1 = int(math.ceil((fx + margin) / PT)) - G.X0
        j0 = int(math.floor((fy - margin) / PT)) - G.Y0
        j1 = int(math.ceil((fy + margin) / PT)) - G.Y0
        for j in range(max(0, j0), min(G.ny - 1, j1) + 1):
            for i in range(max(0, i0), min(G.nx - 1, i1) + 1):
                if math.hypot((G.X0 + i) * PT - fx, (G.Y0 + j) * PT - fy) <= margin + PT * 0.5:
                    blocked[j * G.nx + i] = 1


def grid_of(area):
    """The area's rectangle as a Grid of its cells' heights (cells without ground left at 0)."""
    G = Grid(area['x0'], area['y0'], area['x1'], area['y1'])
    for (x, y), c in area['cells'].items():
        h = c['land']['h']
        bi, bj = (x - area['x0']) * 32, (y - area['y0']) * 32
        for r in range(SIDE):
            row = (bj + r) * G.nx + bi
            G.h[row:row + SIDE] = h[r * SIDE:(r + 1) * SIDE]
    return G


def fill(req, area):
    """Region scatter on the ground as it is: req {kind: brush (pts: the stroke's points, r) | cells (the area's
    rectangle), density, seed}; area as make's (cells with land, water and things; things may carry foot2d / road),
    region, models, have(key), road_keys (the landscape textures of roads). Returns {items, report}."""
    region = area.get('region')
    if not region:
        raise ValueError('Pick the region it should be like.')
    rng = random.Random(int(req.get('seed') or 0))
    G = grid_of(area)
    N = len(G.h)
    kind = req.get('kind', 'cells')
    inside_xy = None
    if kind == 'brush':
        R = max(64.0, float(req.get('r') or 768))
        pts = [tuple(p[:2]) for p in req.get('pts') or []]
        if not pts:
            raise ValueError('A brush stroke needs a point.')
        inside = [0] * N
        for n in _union_pts(G, pts, R):
            inside[n] = 1
        HS = R

        def inside_xy(x, y, _h={}):
            if not _h:
                for px, py in pts:
                    _h.setdefault((int(px // HS), int(py // HS)), []).append((px, py))
            cx, cy = int(x // HS), int(y // HS)
            return any(math.hypot(px - x, py - y) <= R for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1)
                       for px, py in _h.get((i, j), ()))
    else:
        # (each cell's 32 x 32 points: the north and east edge are the next cell's)
        inside = [0 if (n % G.nx == G.nx - 1 or n // G.nx == G.ny - 1) else 1 for n in range(N)]
    for n in range(N):
        if not inside[n]:
            continue
        px, py = G.xy(n)
        if (int(min(px, (G.X0 + G.nx - 1) * PT - 1) // 4096), int(min(py, (G.Y0 + G.ny - 1) * PT - 1) // 4096)) not in area['cells']:
            inside[n] = 0
    road = [0.0] * N
    keys = area.get('road_keys') or set()
    if keys:
        for (x, y), c in area['cells'].items():
            L = c['land']
            bi, bj = (x - area['x0']) * 32, (y - area['y0']) * 32
            for r in range(SIDE):
                for k in range(SIDE):
                    if LL.top_texture(L, r, k) in keys:
                        road[(bj + r) * G.nx + bi + k] = 1.0
    existing, blocked, have = standing(G, area)
    # (what of the region's already grows in the area counts towards it: a fill tops the ground up to the region's
    # density rather than adding a whole layer over the game's own)
    if req.get('top_up', True):
        have = {k: v for k, v in have.items()}
        for c in area['cells'].values():
            for t in c.get('things') or []:
                if t.get('grows') and t.get('base') and t.get('state') != 'removed' and not _in_area(G, inside, inside_xy, t['p']):
                    have[t['base']] -= 1
    else:
        have = {}
    got = region_scatter(G, area, region, inside, rng, float(req.get('density', 1.0)), road_mask=road,
                         existing=existing, inside_xy=inside_xy, blocked=blocked, have=have)
    items = got['items']
    fams = {}
    fl = bu = 0
    for it in items:
        fams[it['family']] = fams.get(it['family'], 0) + 1
        why = feet(G.at, it['shape'], it['p'], it['s'])
        fl += why == 'float'
        bu += why == 'buried'
    inside_n = sum(inside)
    report = {'scattered': len(items), 'families': fams, 'floating': fl, 'buried': bu,
              'expected': round(sum(max(0.0, v - got.get('there', {}).get(k, 0)) for k, v in got['want'].items()), 1),
              'density': round(sum(got['want'].values()), 1), 'there': sum(got.get('there', {}).values()),
              'points': got['points'],
              'cells': round(inside_n / PER_CELL, 2), 'roads': sum(1 for n in range(N) if inside[n] and road[n]),
              'covered': sum(1 for n in range(N) if inside[n] and blocked[n]),
              'name': region.get('name') or LL.region_name(region.get('edid', ''))}
    for it in items:
        it.pop('shape', None)
    return {'items': items, 'report': report, 'want': got['want'], 'bands': got['bands']}


def _in_area(G, inside, inside_xy, p):
    i, j = int(round(p[0] / PT)) - G.X0, int(round(p[1] / PT)) - G.Y0
    if not (0 <= i < G.nx and 0 <= j < G.ny) or not inside[j * G.nx + i]:
        return False
    return inside_xy(p[0], p[1]) if inside_xy else True


def _union_pts(G, pts, R):
    """Grid points within R of any of the stroke's points."""
    seen = set()
    for x, y in pts:
        for n in _near(G, x - R, y - R, x + R, y + R):
            if n in seen:
                continue
            px, py = G.xy(n)
            if math.hypot(px - x, py - y) <= R:
                seen.add(n)
    return seen

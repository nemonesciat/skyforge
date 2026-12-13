"""An old paved road of single stones worn into the ground (POST /api/road kind 'stones'): uneven flagstones set along
the line, following the ground, packed close with narrow mud joints, darker and mossy at the joints, sunk, cracked and
missing in patches and more towards the edges where the mud wins; no pieces, no kerbs, no repeating pattern. Batched
into one mesh a cell (a few thousand stones each), with far versions: a strip along the road at the stones' height and
colour.

Made for Black Marsh (11 Dec 2026): the game's kit pieces laid end to end looked to the owner "like toy pieces laid out
on the table like dominoes"; this look was judged at eye level and kept for every Imperial road there.
- Each stone: a Voronoi cell of Poisson-spaced seeds in (along, across) road space, shrunk by a mud joint, a fan top a
  little raised in its middle, a bevel ring 0.9 down and a skirt 16 down into the ground; every corner on the ground.
- Texture places are round each stone's own middle: the game keeps a mesh's texture places as half floats, which step
  by 0.125-0.5 at world-sized values (every stone came out smeared, 11 Dec 2026).
- Far versions: the game's own far-version maker (farmodel) turns scattered stones into spiky fans; a strip along the
  road reads as the road far off.
numpy only (Skyforge fetches it on first use)."""
import math

HW = 175.0                    # (half the paved width)
EDGE = 110.0                  # (how far stones straggle past it)
TEX = 'textures\\landscape\\mountains\\mountainslab01.dds'
NRM = 'textures\\landscape\\mountains\\mountainslab01_n.dds'
PER_SHAPE = 1500              # (stones a shape: 30 triangles each, under the 65,535 a shape holds)
TALL = 28.0                   # (a stone's corners at most this far apart in height: a taller one is split, or left out)
FAR_LEVELS = ((4, 96.0, 5, 3.0), (8, 192.0, 3, 6.0), (16, 384.0, 2, 10.0))   # (level, step along, columns, lift)


def _np():
    try:
        import numpy as np
    except ImportError:
        raise ValueError('A road of stones needs numpy: Skyforge asks to fetch it when you press Preview or Lay.')
    return np


class Frame:
    """(s along, d across) a line -> (x, y); d is to the left of the way the line runs."""

    def __init__(self, line):
        np = _np()
        p = np.asarray(line, float)
        keep = np.concatenate([[True], np.hypot(*np.diff(p, axis=0).T) > 0.5])
        self.p = p[keep]
        seg = np.diff(self.p, axis=0)
        L = np.hypot(seg[:, 0], seg[:, 1])
        self.cum = np.concatenate([[0], np.cumsum(L)])
        t = seg / np.maximum(L, 1e-9)[:, None]
        tp = np.vstack([t[:1], (t[:-1] + t[1:]) / 2, t[-1:]])
        self.t = tp / np.maximum(np.linalg.norm(tp, axis=1), 1e-9)[:, None]
        self.length = float(self.cum[-1])

    def xy(self, s, d):
        np = _np()
        s = np.clip(np.asarray(s, float), 0, self.cum[-1])
        d = np.asarray(d, float)
        k = np.clip(np.searchsorted(self.cum, s) - 1, 0, len(self.p) - 2)
        f = (s - self.cum[k]) / np.maximum(self.cum[k + 1] - self.cum[k], 1e-9)
        c = self.p[k] + (self.p[k + 1] - self.p[k]) * f[..., None]
        t = self.t[k] * (1 - f[..., None]) + self.t[k + 1] * f[..., None]
        t = t / np.maximum(np.linalg.norm(t, axis=-1), 1e-9)[..., None]
        n = np.stack([-t[..., 1], t[..., 0]], -1)
        return c + n * d[..., None]


def _noise(seed, scale):
    np = _np()
    g = np.random.default_rng(seed).random((64, 64))

    def f(x, y):
        x, y = float(x) / scale, float(y) / scale
        x0, y0 = math.floor(x), math.floor(y)
        fx, fy = x - x0, y - y0
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = g[x0 % 64, y0 % 64], g[(x0 + 1) % 64, y0 % 64]
        c, d = g[x0 % 64, (y0 + 1) % 64], g[(x0 + 1) % 64, (y0 + 1) % 64]
        return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy
    return f


def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _seeds(s0, s1, rng, wear):
    """Poisson-disk points in (s, d): big stones in the middle, smaller to the edges."""
    pts, rad, grid = [], [], {}
    cell = 12.0
    want = int((s1 - s0) * (2 * (HW + EDGE)) / 1600) * 3
    span = int(60 // cell) + 1
    for _ in range(want * 12):
        s = rng.uniform(s0, s1)
        d = rng.uniform(-HW - EDGE, HW + EDGE)
        e = abs(d) / HW
        r = (26 + 40 * rng.random() ** 1.6) * (1.0 - 0.35 * sstep(0.5, 1.2, e)) * (0.85 + 0.3 * wear(s, d))
        gx, gy = int(s // cell), int(d // cell)
        ok = True
        for ix in range(gx - span, gx + span + 1):
            for iy in range(gy - span, gy + span + 1):
                for j in grid.get((ix, iy), ()):
                    if (pts[j][0] - s) ** 2 + (pts[j][1] - d) ** 2 < (0.5 * (r + rad[j])) ** 2:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            grid.setdefault((gx, gy), []).append(len(pts))
            pts.append((s, d))
            rad.append(r)
    return pts, rad, grid, cell


def _clip(poly, nx, ny, cx, cy):
    """The part of poly (a list of (x, y)) where ((x, y) - c) . n >= 0."""
    out = []
    k = len(poly)
    for i in range(k):
        a, b = poly[i], poly[(i + 1) % k]
        da = (a[0] - cx) * nx + (a[1] - cy) * ny
        db = (b[0] - cx) * nx + (b[1] - cy) * ny
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            f = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return out


def _cell(i, pts, grid, gcell, reach=150.0):
    """Seed i's Voronoi cell among its neighbours within reach (a box of reach round it, clipped by each halfway line)."""
    s, d = pts[i]
    poly = [(s - 90, d - 90), (s + 90, d - 90), (s + 90, d + 90), (s - 90, d + 90)]
    span = int(reach // gcell) + 1
    gx, gy = int(s // gcell), int(d // gcell)
    for ix in range(gx - span, gx + span + 1):
        for iy in range(gy - span, gy + span + 1):
            for j in grid.get((ix, iy), ()):
                if j == i:
                    continue
                ox, oy = pts[j]
                nx, ny = s - ox, d - oy
                if nx * nx + ny * ny > reach * reach:
                    continue
                poly = _clip(poly, nx, ny, (s + ox) / 2, (d + oy) / 2)
                if len(poly) < 3:
                    return None
    return poly


def stones(line, ground, keep=0.85, seed=1):
    """The stones along a line ([(x, y)], ~64 apart), on ground(x, y) -> z or None. keep: share kept (1 as near a town,
    lower further out). [{'ring', 'top', 'c', 'tint', 'mud', 'warm', 'moss', 'uv'}]."""
    np = _np()
    rng = np.random.default_rng(seed)
    fr = Frame(line)
    big, mid, fine = _noise(seed + 1, 900.0), _noise(seed + 2, 260.0), _noise(seed + 3, 70.0)

    def wear(s, d):
        return float(big(s, d * 0.3))
    pts, rad, grid, gcell = _seeds(-60.0, fr.length + 60.0, rng, wear)
    out = []
    for i, (s, d) in enumerate(pts):
        if not (0.0 <= s <= fr.length):
            continue
        poly = _cell(i, pts, grid, gcell)
        if not poly:
            continue
        e = abs(d) / HW
        rut = math.exp(-((abs(d) - 64) / 22) ** 2)
        m = float(mid(s, d))
        sunk = sstep(0.5, 0.85, m)
        p_gone = (0.015 + 0.95 * sstep(0.85, 1.45, e) + 0.5 * sstep(0.74, 0.92, m) * (0.3 + e) + 0.04 * rut
                  + 0.75 * (1 - keep) ** 1.4 + 0.15 * sstep(0.6, 0.9, wear(s, d)))
        if rng.random() < p_gone:
            continue
        pieces = [poly]
        cx = sum(v[0] for v in poly) / len(poly)
        cy = sum(v[1] for v in poly) / len(poly)
        if rng.random() < 0.10 + 0.15 * e:                  # (cracked in two, now and then three)
            for _ in range(1 + (rng.random() < 0.15)):
                a = rng.uniform(0, math.pi)
                nx, ny = math.cos(a), math.sin(a)
                ox, oy = cx + rng.normal(0, 6), cy + rng.normal(0, 6)
                new = []
                for pc in pieces:
                    for sg in (1, -1):
                        q = _clip(pc, nx * sg, ny * sg, ox + nx * sg * 0.4, oy + ny * sg * 0.4)
                        if len(q) >= 3:
                            new.append(q)
                pieces = new
        for pc in pieces:
            out += _flat(np, pc, s, d, e, rng, fr, ground, keep, fine, 1.0 * rut + 1.2 * sunk, len(pieces) > 1, 2)
    return out


def _flat(np, poly, s, d, e, rng, fr, ground, keep, fine, down, cracked, depth):
    """A stone that lies flat enough: on a slope, one whose corners differ by more than TALL in height is split into
    quarters, smaller stones that follow the slope (twice at most); what still stands tall (over a step or a face) is
    left out. Black Marsh, 11 Dec 2026: stones taking the ground's height at every corner stood up as slabs 470-2,100
    tall where they straddled a step."""
    st = _one(np, poly, s, d, e, rng, fr, ground, keep, fine, down, cracked)
    if st is None:
        return []
    if float(st['top'].max() - st['top'].min()) <= TALL:
        return [st]
    if depth <= 0:
        return []
    cx = sum(v[0] for v in poly) / len(poly)
    cy = sum(v[1] for v in poly) / len(poly)
    out = []
    for sx in (1, -1):
        for q in (_clip(poly, sx, 0.0, cx + sx * 0.4, cy),):
            if len(q) < 3:
                continue
            for sy in (1, -1):
                r = _clip(q, 0.0, sy, cx, cy + sy * 0.4)
                if len(r) >= 3:
                    out += _flat(np, r, s, d, e, rng, fr, ground, keep, fine, down, True, depth - 1)
    return out


def _one(np, poly, s, d, e, rng, fr, ground, keep, fine, down, cracked):
    poly = np.asarray(poly, float)
    cen = poly.mean(axis=0)
    gap = (0.4 + 0.4 * rng.random()) if cracked else (0.6 + 0.9 * rng.random() + 4.0 * sstep(0.75, 1.2, e))
    sh = []
    for v in poly:
        dv = v - cen
        L = math.hypot(dv[0], dv[1])
        sh.append(cen + dv * max(0.2, (L - gap) / max(L, 1e-6)))
    ring = []
    n = len(sh)
    for k in range(n):
        a, b, c = sh[k - 1], sh[k], sh[(k + 1) % n]
        if rng.random() < 0.05 + 0.3 * sstep(0.7, 1.2, e):          # (a chipped corner)
            cut = 0.3 + 0.15 * rng.random()
            ring.append(b + (a - b) * cut)
            ring.append(b + (c - b) * cut)
        else:
            ring.append(b)
    ring = np.array(ring)
    area = 0.5 * abs(np.dot(ring[:, 0], np.roll(ring[:, 1], 1)) - np.dot(ring[:, 1], np.roll(ring[:, 0], 1)))
    if area < 120 or area > 7000 or np.max(np.hypot(*(ring - cen).T)) > 80:
        return None
    wr = fr.xy(ring[:, 0], ring[:, 1])
    wc = fr.xy(np.array([cen[0]]), np.array([cen[1]]))[0]
    gz = [ground(x, y) for x, y in wr]
    gc = ground(wc[0], wc[1])
    if gc is None or any(g is None for g in gz):
        return None
    lift = 1.1 + 1.3 * rng.random() - 4.0 * sstep(0.55, 1.15, e) - 1.2 * float(fine(s, d)) - 2.5 * (1 - keep) - down
    ax, ay = rng.normal(0, 0.03, 2) * (1 + e)               # (tilted a little)
    top = np.array(gz) + lift + (wr[:, 0] - wc[0]) * ax + (wr[:, 1] - wc[1]) * ay
    return {'ring': wr, 'top': top, 'c': (float(wc[0]), float(wc[1]), gc + lift + 0.4 + 0.8 * rng.random()),
            'tint': 0.27 + 0.2 * rng.random(), 'mud': max(rng.random() ** 1.5, min(1.0, down / 2.5)), 'warm': rng.random(),
            'moss': min(1.0, max(0.0, 0.15 + 0.9 * sstep(0.45, 1.1, e) + 0.4 * (float(fine(s + 999, d)) - 0.5)
                                 + 0.3 * (1 - keep))),
            'uv': (rng.random(), rng.random(), rng.uniform(0, 2 * math.pi), rng.uniform(260, 340))}


def _uv(st, x, y):
    ou, ov, a, sc = st['uv']
    ca, sa = math.cos(a), math.sin(a)
    x, y = x - st['c'][0], y - st['c'][1]          # (round the stone's own middle: half floats, see above)
    return (ou + (x * ca - y * sa) / sc, ov + (x * sa + y * ca) / sc)


def _col(st, k):
    """A corner's colour: k 0 top, 1 bevel edge, 2 skirt (darker, muddier, mossier into the joints)."""
    t = st['tint'] * (1.0, 0.72, 0.35)[k]
    w = st['warm']
    r, g, b = t * (1.02 + 0.08 * w), t * (0.97 + 0.03 * w), t * (0.84 - 0.08 * w)
    md = st['mud'] * (0.25, 0.7, 0.9)[k]
    r, g, b = r * (1 - 0.25 * md) + 0.06 * md, g * (1 - 0.32 * md) + 0.045 * md, b * (1 - 0.45 * md) + 0.02 * md
    m = min(1.0, st['moss'] * (0.35, 0.8, 0.6)[k] + (0.0, 0.55, 0.3)[k])
    return (r * (1 - 0.45 * m), g * (1 - 0.12 * m), b * (1 - 0.55 * m), 1.0)


def shape(stones_, origin, tex=TEX, normal=NRM):
    """One nifmake shape for the stones, corners relative to origin."""
    P, UV, I, C = [], [], [], []
    ox, oy, oz = origin

    def add(x, y, z, st, k):
        P.extend((x - ox, y - oy, z - oz))
        UV.extend(_uv(st, x, y))
        C.extend(_col(st, k))
        return len(P) // 3 - 1
    for st in stones_:
        wr, top, c = st['ring'], st['top'], st['c']
        n = len(wr)
        area2 = sum((wr[(j + 1) % n][0] - wr[j][0]) * (wr[(j + 1) % n][1] + wr[j][1]) for j in range(n))
        idx = list(range(n)) if area2 < 0 else list(range(n))[::-1]       # (anticlockwise seen from above)
        ctr = add(c[0], c[1], c[2], st, 0)
        inner, outer, skirt = [], [], []
        for j in idx:
            x, y = wr[j]
            f = max(0.5, 1 - 2.5 / max(1.0, math.hypot(x - c[0], y - c[1])))
            inner.append(add(c[0] + (x - c[0]) * f, c[1] + (y - c[1]) * f, top[j] + 0.25 * (c[2] - top[j]), st, 0))
            outer.append(add(x, y, top[j] - 0.9, st, 1))
            skirt.append(add(x, y, top[j] - 16.0, st, 2))
        for a in range(n):
            b = (a + 1) % n
            I.extend((ctr, inner[a], inner[b]))
            I.extend((inner[a], outer[a], outer[b], inner[a], outer[b], inner[b]))
            I.extend((outer[a], skirt[a], skirt[b], outer[a], skirt[b], outer[b]))
    return {'p': [round(v, 3) for v in P], 'uv': [round(v, 4) for v in UV], 'i': I, 'c': [round(v, 4) for v in C],
            'tex': tex, 'normal': normal, 'gloss': 30.0, 'spec': 0.35}


def by_cell(stones_, size):
    out = {}
    for st in stones_:
        out.setdefault((int(math.floor(st['c'][0] / size)), int(math.floor(st['c'][1] / size))), []).append(st)
    return out


def mesh(name, stones_, origin, tex=TEX, normal=NRM):
    """(nif bytes, shapes) for one cell's stones."""
    import nifmake
    shapes = [shape(stones_[k:k + PER_SHAPE], origin, tex, normal) for k in range(0, len(stones_), PER_SHAPE)]
    data = nifmake.build(name, shapes)
    bad = nifmake.check(data, shapes, ())
    if bad:
        raise ValueError('The stones of %s didn\'t pass the model check: %s' % (name, '; '.join(bad[:3])))
    return data, shapes


def far(name, line, stones_, origin, tex=TEX):
    """Far versions (levels 4, 8, 16: bytes each, or None where too few stones to show): a strip along the line where
    this cell's stones lie, as wide as they lie, at their height (lifted a little more each level, so the coarser far
    ground doesn't cover it) and their mean colour, darker where they're few."""
    np = _np()
    import nifmake
    if not stones_:
        return None
    C = np.array([st['c'] for st in stones_], float)
    K = np.array([_col(st, 0)[:3] for st in stones_], float)
    fr = Frame(line)
    # (each stone's place along and across the line)
    ss = np.linspace(0, fr.length, max(2, int(fr.length / 32) + 1))
    mids = fr.xy(ss, np.zeros(len(ss)))
    S = np.empty(len(C)); D = np.empty(len(C))
    for i, (x, y, _z) in enumerate(C):
        k = int(np.argmin((mids[:, 0] - x) ** 2 + (mids[:, 1] - y) ** 2))
        S[i] = ss[k]
        a = fr.xy(np.array([ss[k]]), np.array([1.0]))[0] - mids[k]
        D[i] = (x - mids[k][0]) * a[0] + (y - mids[k][1]) * a[1]
    s0, s1 = float(S.min()), float(S.max())
    out = []
    for lv, step, cols, lift in FAR_LEVELS:
        n = max(2, int(round((s1 - s0) / step)) + 1)
        rows = []
        for sk in np.linspace(s0, s1, n):
            m = np.abs(S - sk) <= max(step, 300.0) / 2
            if m.sum() < 6:
                rows.append(None)
                continue
            lo, hi = max(float(np.percentile(D[m], 3)), -HW - EDGE), min(float(np.percentile(D[m], 97)), HW + EDGE)
            if hi - lo < 140:
                c_ = (hi + lo) / 2
                lo, hi = c_ - 70, c_ + 70
            cover = min(1.0, m.sum() * 1600.0 / (max(step, 300.0) * (hi - lo)) / 0.8)
            if cover < 0.22:                                # (a worn-out stretch reads as mud far off)
                rows.append(None)
                continue
            col = K[m].mean(0) * (0.7 + 0.3 * cover)
            row = []
            for j, f in enumerate(np.linspace(0, 1, cols)):
                dd = lo + (hi - lo) * f
                near = m & (np.abs(D - dd) < 80)
                z = float(np.percentile(C[near if near.sum() >= 2 else m, 2], 70)) + lift - (3.0 if j in (0, cols - 1) else 0.0)
                x, y = fr.xy(np.array([sk]), np.array([dd]))[0]
                row.append((x, y, z, col))
            rows.append(row)
        P, UV, CC, I = [], [], [], []
        prev = None
        for row in rows:
            if row is None:
                prev = None
                continue
            base = len(P) // 3
            for x, y, z, c in row:
                P += [x - origin[0], y - origin[1], z - origin[2]]
                UV += [(x - origin[0]) / 300.0, (y - origin[1]) / 300.0]          # (local: small, half-float safe)
                CC += [float(c[0]), float(c[1]), float(c[2]), 1.0]
            if prev is not None:
                for j in range(cols - 1):
                    a, b, c2, d2 = prev + j, prev + j + 1, base + j, base + j + 1
                    for t in ((a, c2, b), (b, c2, d2)):
                        p0, p1, p2 = (P[3 * t[0]:3 * t[0] + 3], P[3 * t[1]:3 * t[1] + 3], P[3 * t[2]:3 * t[2] + 3])
                        up = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
                        I += list(t) if up > 0 else [t[0], t[2], t[1]]
            prev = base
        if not I:
            return None
        sh = {'p': [round(v, 2) for v in P], 'uv': [round(v, 4) for v in UV], 'i': I, 'c': CC, 'tex': tex,
              'specular': False}
        out.append(nifmake.build('%s_LOD_%d' % (name, lv), [sh]))
    return out

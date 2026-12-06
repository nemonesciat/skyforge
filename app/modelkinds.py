"""Model Maker's kinds: things to make a model of (a round hut, lily pads, a post, a plank platform), each a set of
sliders (KINDS[kind]['params']) and texture slots, turned into shapes and collision solids for nifmake.build.

Every kind is drawn from its numbers alone (the same numbers and seed make the same model), so a model can be made
again from its recipe ({kind, params, textures}) and changed later. Textures default to the game's own; a slot whose
value is 'painted' is a picture Skyforge paints for it (the lily pads' leaf and flower: the game has no lily pad).

Game units, z up, the model's foot at z 0 (a pad's on the water at z 0); 270 degrees (anticlockwise from +x, seen from
above) is the -y side. Standard library only."""
import math

import nifmake

PAINTED = 'painted'


class KindError(ValueError):
    pass


# ---------- noise: smooth, made from the seed alone ----------

def _hash(seed, *ints):
    h = (int(seed) * 0x9E3779B1) & 0xFFFFFFFF
    for v in ints:
        h ^= (int(v) * 0x85EBCA77) & 0xFFFFFFFF
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    return (h & 0xFFFFFF) / float(0x7FFFFF) - 1.0           # (-1 .. 1)


def _fade(t):
    return t * t * (3 - 2 * t)


def noise1(seed, x, period=None):
    i = math.floor(x)
    t = _fade(x - i)
    a, b = int(i), int(i) + 1
    if period:
        a, b = a % period, b % period
    return _hash(seed, a) * (1 - t) + _hash(seed, b) * t


def noise2(seed, x, y, period_x=None):
    i, j = math.floor(x), math.floor(y)
    tx, ty = _fade(x - i), _fade(y - j)
    a, b = int(i), int(i) + 1
    if period_x:
        a, b = a % period_x, b % period_x
    j = int(j)
    top = _hash(seed, a, j) * (1 - tx) + _hash(seed, b, j) * tx
    bot = _hash(seed, a, j + 1) * (1 - tx) + _hash(seed, b, j + 1) * tx
    return top * (1 - ty) + bot * ty


def rand(seed, *k):
    """0 .. 1, the same for the same seed and k."""
    return (_hash(seed, 7919, *k) + 1.0) / 2.0


# ---------- shape helpers ----------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _area2(a, b, c):
    n = nifmake._cross(_sub(b, a), _sub(c, a))
    return n[0] * n[0] + n[1] * n[1] + n[2] * n[2]


def grid(rows, uvs, tex, skip=None, **look):
    """A surface from rows of corners (each row the same length, rows going 'up' the surface, corners along it going
    'across'): it faces the side across x up (a wall with its corners anticlockwise round and its rows rising faces
    out). uvs: the same layout of (u, v). skip(i, j): leave out the quad from row i, corner j. Triangles with no area
    (a cone's tip) are left out."""
    P, UV, T = [], [], []
    w = len(rows[0])
    for row, urow in zip(rows, uvs):
        if len(row) != w or len(urow) != w:
            raise KindError('a surface\'s rows differ in length')
        for p, uv in zip(row, urow):
            P += [float(p[0]), float(p[1]), float(p[2])]
            UV += [float(uv[0]), float(uv[1])]
    for i in range(len(rows) - 1):
        for j in range(w - 1):
            if skip and skip(i, j):
                continue
            a, b, c, d = i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j
            for t in ((a, b, c), (a, c, d)):
                if _area2(*(P[3 * x:3 * x + 3] for x in t)) > 1e-8:
                    T += t
    shape = {'p': P, 'uv': UV, 'i': T, 'tex': tex}
    shape.update(look)
    return shape


def _frame(t):
    up = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)
    a = nifmake._unit(nifmake._cross(t, up))
    b = nifmake._unit(nifmake._cross(a, t))
    return a, b


def tube(path, radius, tex, sides=8, closed=False, caps=True, uv_round=1.0, uv_along=64.0, **look):
    """A tube along a path of points (a post, a log, a rope round a wall): radius a number or one a point; faces out.
    closed: the path is a loop (a rope band). caps: flat ends on an open tube."""
    n = len(path)
    if n < 2:
        raise KindError('a tube needs two points')
    rs = radius if isinstance(radius, (list, tuple)) else [radius] * n
    rows, uvs = [], []
    run = 0.0
    pts = list(path) + ([path[0]] if closed else [])
    rs = list(rs) + ([rs[0]] if closed else [])
    for k, p in enumerate(pts):
        prv = pts[k - 1] if k > 0 else (path[-1] if closed else p)
        nxt = pts[k + 1] if k + 1 < len(pts) else (pts[1] if closed else p)
        t = nifmake._unit(_sub(nxt, prv))
        a, b = _frame(t)
        if k:
            run += math.sqrt(sum(x * x for x in _sub(p, pts[k - 1])))
        ring, uring = [], []
        for s in range(sides + 1):
            ang = 2 * math.pi * s / sides
            c, si = math.cos(ang), math.sin(ang)
            ring.append(tuple(p[x] + rs[k] * (c * a[x] + si * b[x]) for x in range(3)))
            uring.append((uv_round * s / sides, -run / uv_along))
        rows.append(ring)
        uvs.append(uring)
    # (rows along the path, corners round it: with b = a x t, round goes a -> b, anticlockwise seen from the path's end:
    # across x up = round x along points inward; so the rows are taken the other way round)
    shape = grid([list(reversed(r)) for r in rows], [list(reversed(u)) for u in uvs], tex, **look)
    if caps and not closed:
        for k, sign in ((0, -1), (len(pts) - 1, 1)):
            p = pts[k]
            t = nifmake._unit(_sub(pts[min(k + 1, len(pts) - 1)], pts[max(k - 1, 0)]))
            a, b = _frame(t)
            ring = [tuple(p[x] + rs[k] * (math.cos(2 * math.pi * s / sides) * a[x] + math.sin(2 * math.pi * s / sides) * b[x])
                          for x in range(3)) for s in range(sides)]
            base = len(shape['p']) // 3
            shape['p'] += [float(x) for q in [p] + ring for x in q]
            shape['uv'] += [0.5, 0.5] + [v for s in range(sides) for v in
                                         (0.5 + 0.5 * math.cos(2 * math.pi * s / sides), 0.5 + 0.5 * math.sin(2 * math.pi * s / sides))]
            for s in range(sides):
                i, j = base + 1 + s, base + 1 + (s + 1) % sides
                shape['i'] += [base, j, i] if sign > 0 else [base, i, j]
    return shape


def disc_grid(center, radius_at, z_at, a0, a1, cols, rings, uv_at, tex, **look):
    """A disc (or a slice of one, a0 to a1 degrees) facing up: rings from the middle out; radius_at(a), z_at(f, a) with
    f 0 (middle) .. 1 (rim); uv_at(x, y) from the local corner."""
    rows, uvs = [], []
    for k in range(rings + 1):
        f = k / float(rings)
        row, urow = [], []
        for j in range(cols + 1):
            a = a0 + (a1 - a0) * j / cols
            r = f * radius_at(a)
            x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
            row.append((center[0] + x, center[1] + y, center[2] + z_at(f, a)))
            urow.append(uv_at(x, y))
        rows.append(row)
        uvs.append(urow)
    # (rows going out, corners anticlockwise: across x up = anticlockwise x outward = down; so taken the other way)
    return grid([list(reversed(r)) for r in rows], [list(reversed(u)) for u in uvs], tex, **look)


def _moved(shape, dx, dy, dz, rz=0.0, scale=1.0):
    return nifmake.moved(shape, dx, dy, dz, rz, scale)


def _join_by_look(shapes):
    """Shapes with the same texture and settings made one (fewer draw calls), in the order first seen."""
    groups = {}
    order = []
    for s in shapes:
        k = (s['tex'], s.get('normal'), bool(s.get('alpha')), bool(s.get('double')), s.get('glow'))
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(s)
    return [nifmake.join(groups[k]) if len(groups[k]) > 1 else groups[k][0] for k in order]


# ---------- kinds ----------

def _p(id_, label, lo, hi, value, step=1, unit='', tip=''):
    return {'id': id_, 'label': label, 'min': lo, 'max': hi, 'value': value, 'step': step, 'unit': unit, 'tip': tip}


def _t(id_, label, value, tip=''):
    return {'id': id_, 'label': label, 'value': value, 'tip': tip}


HUT_TEX = {'wall': 'textures\\architecture\\farmhouse\\thatch02.dds',
           'roof': 'textures\\architecture\\farmhouse\\thatch03.dds',
           'wood': 'textures\\architecture\\whiterun\\wrtreedeadbark01.dds',
           'floor': 'textures\\architecture\\whiterun\\wrwoodplanks01.dds',
           'rope': 'textures\\architecture\\farmhouse\\rope01.dds'}


def round_hut(p, tex):
    """A round hut: a lumpy wall of reeds with a framed doorway (posts and a lintel log, wall over the door), posts
    round the outside, rope bands, a thick thatched roof in overlapping tiers with a tied top knot, a plank floor."""
    R, H, T = p['radius'], p['wall_height'], 12.0
    dw = min(p['door_width'], R * 1.1)
    dh = min(p['door_height'], H - 25.0)
    at, rise, eav, lump, seed = p['door_at'], p['roof_rise'], p['eaves'], p['lumpy'], int(p['seed'])
    sides = int(p['sides'])
    half = math.degrees(dw / 2.0 / R)
    g0, g1 = at - half, at + half                      # (the doorway, degrees)
    shapes, solids = [], []
    look = lambda slot: {'normal': tex.get(slot + '_n')}

    def bulge(a, z):
        return lump * (5.0 * noise2(seed, a / 360.0 * sides * 0.7, z / 55.0, None) + 4.0 * math.sin(math.pi * min(1.0, z / H)))

    def top_z(a):
        return H - lump * 5.0 * abs(noise1(seed + 1, a / 360.0 * 13.0, 13))

    # the wall: columns round (the doorway's edges among them), rows up (the door's top among them)
    # (round from the doorway's right edge g1 to its left g0 (+360), then across the doorway itself)
    cols = [g1 + (g0 + 360.0 - g1) * k / sides for k in range(sides + 1)] + [g0 + 360.0 + (g1 - g0) * k / 3.0 for k in (1, 2, 3)]
    zrows = sorted(set([H * k / 6.0 for k in range(6)] + [dh]))

    def wall_rows(r0, row_top=True):
        rows, uvs = [], []
        for z in zrows + [None]:
            row, urow = [], []
            for a in cols:
                zz = top_z(a) if z is None else z
                r = r0 + bulge(a, zz)
                row.append((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), zz))
                urow.append(((a - g1) / 360.0 * 2 * math.pi * R / 128.0, -zz / 128.0))
            rows.append(row)
            uvs.append(urow)
        return rows, uvs

    def skip(i, j):                                     # (the doorway, below the door's top)
        return j >= sides and i < len(zrows) and zrows[i] < dh - 1e-6
    rows, uvs = wall_rows(R)
    shapes.append(grid(rows, uvs, tex['wall'], skip=skip, **look('wall')))
    rows_in, uvs_in = wall_rows(R - T)
    shapes.append(nifmake.flipped(grid(rows_in, uvs_in, tex['wall'], skip=skip, **look('wall'))))
    # (the wall's top, between the two)
    top_o, top_i = rows[-1], rows_in[-1]
    shapes.append(grid([top_o, top_i], [[(u, 0.0) for u, _v in uvs[-1]], [(u, T / 128.0) for u, _v in uvs[-1]]],
                       tex['wall'], **look('wall')))
    # (the doorway's sides and its top)
    for a in (g0, g1):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = [((R - T + bulge(a, z)) * ca, (R - T + bulge(a, z)) * sa, z) for z in (0.0, dh)]
        o = [((R + bulge(a, z)) * ca, (R + bulge(a, z)) * sa, z) for z in (0.0, dh)]
        rws = [[q[0], o[0]], [q[1], o[1]]]
        uv = [[(0, 0), (T / 128.0, 0)], [(0, -dh / 128.0), (T / 128.0, -dh / 128.0)]]
        s = grid(rws, uv, tex['wall'], **look('wall'))
        if a == g0:                                     # (each faces into the doorway)
            s = nifmake.flipped(s)
        shapes.append(s)
    gap_cols = cols[sides:]
    under_o = [((R + bulge(a, dh)) * math.cos(math.radians(a)), (R + bulge(a, dh)) * math.sin(math.radians(a)), dh) for a in gap_cols]
    under_i = [((R - T + bulge(a, dh)) * math.cos(math.radians(a)), (R - T + bulge(a, dh)) * math.sin(math.radians(a)), dh) for a in gap_cols]
    shapes.append(grid([under_i, under_o], [[(k / 3.0, 0) for k in range(len(gap_cols))], [(k / 3.0, T / 128.0) for k in range(len(gap_cols))]],
                       tex['wall'], **look('wall')))

    # door frame: two posts and a lintel log, a little proud of the wall
    rf = R + 5.0
    ends = []
    for a in (g0, g1):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        lean = (rand(seed, 3, int(a)) - 0.5) * 6.0
        shapes.append(tube([(rf * ca, rf * sa, -4.0), (rf * ca + lean * sa, rf * sa - lean * ca, dh + 16.0)], 7.5, tex['wood'],
                           sides=8, uv_along=96.0, **look('wood')))
        ends.append((rf * ca, rf * sa))
    d = (ends[1][0] - ends[0][0], ends[1][1] - ends[0][1])
    ln = math.hypot(*d) or 1.0
    d = (d[0] / ln, d[1] / ln)
    shapes.append(tube([(ends[0][0] - 14 * d[0], ends[0][1] - 14 * d[1], dh + 8.0), (ends[1][0] + 14 * d[0], ends[1][1] + 14 * d[1], dh + 9.5)],
                       7.0, tex['wood'], sides=8, uv_along=96.0, **look('wood')))

    # posts round the outside (none at the doorway)
    n_posts = int(p['posts'])
    for k in range(n_posts):
        a = g1 + (360.0 - (g1 - g0)) * (k + 0.5) / n_posts + (rand(seed, 5, k) - 0.5) * 8.0
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        rr = R + 4.0 + bulge(a, H / 2)
        tilt = (rand(seed, 6, k) - 0.5) * 5.0
        shapes.append(tube([(rr * ca, rr * sa, -6.0), ((rr + 2) * ca - tilt * sa, (rr + 2) * sa + tilt * ca, H + 6.0)],
                           5.5 + rand(seed, 7, k) * 1.5, tex['wood'], sides=7, uv_along=96.0, **look('wood')))

    # rope bands, hugging the wall (open across the doorway below the door's top)
    for k in range(int(p['ropes'])):
        z = H * (0.28 + 0.62 * (k + 1) / (int(p['ropes']) + 1))
        steps = sides
        if z < dh:
            arc = [g1 + (360.0 - (g1 - g0)) * s / steps for s in range(steps + 1)]
        else:
            arc = [g1 + 360.0 * s / steps for s in range(steps)]
        path = [((R + 2.5 + bulge(a, z)) * math.cos(math.radians(a)), (R + 2.5 + bulge(a, z)) * math.sin(math.radians(a)),
                 z + 2.0 * noise1(seed + 9, a / 40.0)) for a in arc]
        shapes.append(tube(path, 2.6, tex['rope'], sides=5, closed=z >= dh, uv_along=32.0, **look('rope')))

    # the roof: a thick thatch in three overlapping tiers, the lowest over the wall's top, a knot at the tip
    s_ = rise / R
    th = 14.0
    tip = H + th + rise
    surf = lambda r: H + th + (R - r) * s_                   # (the roof's top surface over radius r)
    rcols = [360.0 * k / sides for k in range(sides + 1)]
    tiers = [(R + eav, 0.62 * R), (0.70 * R, 0.30 * R), (0.36 * R, 0.0)]
    for n, (r_lo, r_hi) in enumerate(tiers):
        lip = 7.0 if n else 0.0                              # (each tier's eaves stand out over the one below)
        rows, uvs = [], []
        ring_r = [r_lo, r_lo * 0.66 + r_hi * 0.34, r_lo * 0.33 + r_hi * 0.67, r_hi]
        for m, r in enumerate(ring_r):
            row, urow = [], []
            for a in rcols:
                droop = lump * 7.0 * noise1(seed + 20 + n, a / 360.0 * 11.0, 11) if m == 0 else 0.0
                rr = r + (lip if m == 0 else 0.0) + (lump * 6.0 * noise1(seed + 30 + n, a / 360.0 * 9.0, 9) if m == 0 else 0.0)
                rr = max(rr, 0.0)
                z = surf(r) + lump * 3.0 * noise2(seed + 40, a / 360.0 * 14.0, r / 40.0, 14) - abs(droop) + (2.0 if n else 0.0)
                row.append((rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a)), z if r > 0 else tip))
                urow.append((a / 360.0 * 2 * math.pi * max(r_lo, 40.0) / 128.0, -(r_lo - r) * math.hypot(1, s_) / 128.0))
            rows.append(row)
            uvs.append(urow)
        # (rows inward and up the roof, corners anticlockwise: across x up faces out and up)
        shapes.append(grid(rows, uvs, tex['roof'], **look('roof')))
        # its eaves' edge: the thatch's thickness, straight down from the lip
        edge = rows[0]
        low = [(x, y, z - th) for x, y, z in edge]
        shapes.append(grid([low, edge], [[(u, th / 128.0) for u, _v in uvs[0]], [(u, 0.0) for u, _v in uvs[0]]],
                           tex['roof'], **look('roof')))
        if n == 0:
            # (seen from inside: the underside, from the eaves' edge up to the tip)
            urows = [low] + [[(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a)), surf(rr) - th - 1.0) for a in rcols]
                             for rr in (R - T - 1.0, R * 0.5, 0.0)]
            uuv = [[(a / 360.0 * 2 * math.pi * R / 128.0, -k * R / 3 / 128.0) for a in rcols] for k in range(4)]
            shapes.append(nifmake.flipped(grid(urows, uuv, tex['roof'], **look('roof'))))
    # the top knot: a bound bundle and its flared tuft
    kz = tip - 18.0
    shapes.append(tube([(0, 0, kz), (0, 0, tip + 16.0)], [16.0, 13.0], tex['roof'], sides=10, uv_along=64.0, **look('roof')))
    cap = nifmake.lathe([(20.0, tip + 14.0), (0.0, tip + 34.0)], tex['roof'], 10, normal=tex.get('roof_n'))
    shapes.append(cap)
    shapes.append(tube([(17.0 * math.cos(2 * math.pi * k / 12), 17.0 * math.sin(2 * math.pi * k / 12), tip + 2.0) for k in range(12)],
                       2.6, tex['rope'], sides=6, closed=True, uv_along=32.0, **look('rope')))

    # the floor
    fr = R - T + 1.0
    shapes.append(disc_grid((0, 0, 3.0), lambda a: fr, lambda f, a: 0.0, 0.0, 360.0, sides, 2,
                            lambda x, y: (x / 128.0, -y / 128.0), tex['floor'], **look('floor')))

    # collision: the wall in pieces round the doorway, the wall over it, the floor, the roof from the wall's top
    solids += nifmake.ring_solids(R - T, R, 0.0, H, g1, g0 + 360.0, material='grass')
    solids += nifmake.ring_solids(R - T, R, dh, H, g0, g1, pieces=1, material='grass')
    ring = [(fr * math.cos(2 * math.pi * k / 16), fr * math.sin(2 * math.pi * k / 16)) for k in range(16)]
    solids.append(nifmake.prism_solid(ring, 0.0, 3.0, 'wood'))
    solids.append(nifmake.cone_solid(R + eav, H, tip, 16, 'grass'))
    return _join_by_look(shapes), solids


# ----- lily pads -----

def lily_pads(p, tex):
    """Lily pads floating on still water (z 0), one or a cluster in one model, each with its notch, a rim that waves and
    curls up a little, drawn from both sides; flowers sitting on some. No collision (walked through, as the game's
    own small plants)."""
    seed, n = int(p['seed']), int(p['count'])
    size, spread = p['size'], p['spread']
    pads = []
    tries = 0
    while len(pads) < n and tries < n * 60:
        tries += 1
        if not pads:
            x = y = 0.0
        else:
            ang, d = rand(seed, 1, tries) * 2 * math.pi, math.sqrt(rand(seed, 2, tries)) * spread
            x, y = d * math.cos(ang), d * math.sin(ang)
        r = size * (0.62 + 0.53 * rand(seed, 3, tries)) if n > 1 else size
        if all(math.hypot(x - q[0], y - q[1]) > (r + q[2]) * 0.92 for q in pads):
            pads.append((x, y, r, rand(seed, 4, tries) * 360.0))
    notch = p['notch']
    shapes = []
    for k, (x, y, r, rz) in enumerate(pads):
        ps = seed * 31 + k
        rim = lambda a, ps=ps, r=r: r * (1.0 + 0.03 * noise1(ps, a / 360.0 * 9.0, 9))
        z_at = lambda f, a, ps=ps: (p['cup'] * f ** 3 + p['wave'] * 1.8 * noise1(ps + 5, a / 360.0 * 7.0, 7) * f ** 2) + 0.4
        pad = disc_grid((0.0, 0.0, 0.0), rim, z_at, notch / 2.0, 360.0 - notch / 2.0, 24, 3,
                        lambda u, v, r=r: (0.5 + u / (2 * r * 1.04), 0.5 - v / (2 * r * 1.04)), tex['leaf'],
                        normal=tex.get('leaf_n'), double=True)
        shapes.append(_moved(pad, x, y, 0.0, rz))
    for k in range(min(int(p['flowers']), len(pads))):
        x, y, r, rz = pads[k * 2 % len(pads)] if k * 2 < len(pads) else pads[k]
        fx, fy = x + r * 0.25 * math.cos(math.radians(rz + 180)), y + r * 0.25 * math.sin(math.radians(rz + 180))
        shapes += _flower(seed * 7 + k, (fx, fy, 1.0), size * 0.30, tex['flower'], tex.get('flower_n'))
    return _join_by_look(shapes), []


def _flower(seed, at, L, tex, normal):
    """A water lily: two rings of cupped petals (the left half of the flower picture) round a yellow heart (its right)."""
    out = []
    for ring, (count, tilt, scale) in enumerate(((8, 28.0, 1.0), (7, 58.0, 0.78), (6, 78.0, 0.55))):
        for k in range(count):
            a = 360.0 * k / count + ring * 22.0 + rand(seed, ring, k) * 10.0
            l, w = L * scale, L * scale * 0.42
            rows, uvs = [], []
            for i in range(4):
                f = i / 3.0
                lift = math.sin(math.radians(tilt)) * l * f + 0.10 * l * f * f
                dist = math.cos(math.radians(tilt)) * l * f + 3.0
                row, urow = [], []
                for j in range(3):
                    g = j / 2.0 - 0.5
                    cup = abs(g) * w * 0.35
                    row.append((dist, g * w, lift + cup))
                    urow.append((0.02 + 0.46 * (j / 2.0), 0.98 - 0.96 * f))
                rows.append(row)
                uvs.append(urow)
            petal = grid(rows, uvs, tex, normal=normal, alpha=True, double=True)
            out.append(_moved(petal, at[0], at[1], at[2], a))
    heart = nifmake.lathe([(L * 0.16, 0.0), (L * 0.16, L * 0.16), (0.0, L * 0.22)], tex, 10, normal=normal)
    heart['uv'] = [0.55 + (heart['uv'][k] % 1.0) * 0.4 if k % 2 == 0 else 0.1 + (heart['uv'][k] % 1.0) * 0.8
                   for k in range(len(heart['uv']))]
    out.append(_moved(dict(heart, alpha=True, double=True), at[0], at[1], at[2]))
    return out


# ----- a post -----

def post(p, tex):
    """A wooden post or pole: tapering, leaning a little, its top flat, cut to a point or forked; sunk `sunk` into the
    ground or water. Collision: its hull."""
    seed, h, r = int(p['seed']), p['height'], p['radius']
    lean = p['lean']
    sunk = p['sunk']
    steps = 6
    path, radii = [], []
    for k in range(steps + 1):
        f = k / float(steps)
        wob = 2.0 * noise1(seed, f * 3.0)
        path.append((lean * f * f + wob, 0.7 * wob, -sunk + (h + sunk) * f))
        radii.append(r * (1.0 - p['taper'] * f) * (1.0 + 0.06 * noise1(seed + 2, f * 5.0)))
    shapes = []
    top = int(p['top'])
    if top == 1:                                       # (cut to a point)
        path.append((path[-1][0], path[-1][1], h + r * 1.6))
        radii.append(0.6)
    shapes.append(tube(path, radii, tex['wood'], sides=9, uv_along=96.0, normal=tex.get('wood_n')))
    if top == 2:                                       # (forked: two short arms)
        for sgn in (-1, 1):
            base = path[-2]
            shapes.append(tube([base, (base[0] + sgn * r * 1.6, base[1], h + r * 2.2)], [radii[-2] * 0.6, radii[-1] * 0.45],
                               tex['wood'], sides=7, uv_along=96.0, normal=tex.get('wood_n')))
    # (its hull: the foot's ring and the top's (a frustum; a point or a fork stands over it), a little inside the bark)
    pts = [(x + radii[k] * 0.9 * math.cos(2 * math.pi * s / 8), y + radii[k] * 0.9 * math.sin(2 * math.pi * s / 8), z)
           for k, (x, y, z) in enumerate(path[:steps + 1]) if k in (0, steps) for s in range(8)]
    return _join_by_look(shapes), [{'points': pts, 'material': 'wood'}]


# ----- a plank platform -----

def platform(p, tex):
    """A deck of planks on beams and posts, standing `height` over the ground or water (a jetty, a hut's porch, a
    walkway's piece): planks across its width with gaps, each a little uneven; posts at the corners and along its
    length, sunk `sunk` under the foot. With a rise it slopes, `rise` higher at its +x end than its -x end: a ramp up to
    a raised deck or a hut's door. Collision: the deck as one board (sloped with it), the posts."""
    seed = int(p['seed'])
    L, Wd, h0, rise = p['length'], p['width'], p['height'], p.get('rise', 0.0)
    pw, gap, th = p['plank_width'], p['gap'], 5.0
    shapes = []
    n = max(1, int(L // (pw + gap)))
    span = n * (pw + gap) - gap
    at = lambda x: h0 + rise * (x + span / 2.0) / span          # (the deck's top at x)
    x = -span / 2.0
    for k in range(n):
        dz = (rand(seed, 1, k) - 0.5) * 1.6
        dl = (rand(seed, 2, k) - 0.5) * 10.0
        y0, y1 = -Wd / 2.0 - 4.0 + dl, Wd / 2.0 + 4.0 + dl * 0.5
        h = at(x + pw / 2.0)
        shapes.append(nifmake.box(x, y0, h - th + dz, x + pw, y1, h + dz, tex['planks'], uv_size=128.0, normal=tex.get('planks_n')))
        x += pw + gap
    # (two beams under the planks, along its length)
    for yb in (-Wd / 2.0 + 10.0, Wd / 2.0 - 10.0):
        shapes.append(tube([(-span / 2.0 - 6.0, yb, at(-span / 2.0 - 6.0) - th - 6.0),
                            (span / 2.0 + 6.0, yb + 1.0, at(span / 2.0 + 6.0) - th - 6.5)], 6.0, tex['wood'],
                           sides=7, uv_along=96.0, normal=tex.get('wood_n')))
    # (posts: at the corners and every `post_every` along)
    m = max(1, int(math.ceil(span / max(p['post_every'], 64.0))))
    a, b = -span / 2.0, span / 2.0
    y0, y1 = -Wd / 2.0 - 4.0, Wd / 2.0 + 4.0
    if rise:
        solids = [{'points': [(x, y, at(x) + dz) for x in (a, b) for y in (y0, y1) for dz in (-th - 1.0, 1.0)], 'material': 'wood'}]
    else:
        solids = [nifmake.box_solid(a, y0, h0 - th - 1.0, b, y1, h0 + 1.0, 'wood')]
    for k in range(m + 1):
        px = -span / 2.0 + span * k / m
        top = at(px) - th - 2.0
        if top < 8.0:
            continue                                            # (no post where the deck lies on the ground)
        for yb in (-Wd / 2.0 + 10.0, Wd / 2.0 - 10.0):
            tilt = (rand(seed, 3, k, int(yb)) - 0.5) * 6.0
            shapes.append(tube([(px + tilt, yb + tilt * 0.5, -p['sunk']), (px, yb, top)], 6.5, tex['wood'], sides=7,
                               uv_along=96.0, normal=tex.get('wood_n')))
            solids.append(nifmake.box_solid(px - 6.5, yb - 6.5, -min(p['sunk'], 20.0), px + 6.5, yb + 6.5, top, 'wood'))
    return _join_by_look(shapes), solids


# ----- straight walls, a long house, a market stall, a drying rack -----

def _hull(points, material):
    """A convex solid round points: only its corners kept (a point inside it, or on a face but not at a corner, would
    leave the game's hull open)."""
    _planes, corners = nifmake.convex_planes([tuple(float(v) for v in q) for q in points])
    return {'points': [c for c, _on in corners], 'material': material}


def _wall_run(a, b, H, T, tex, normal, seed, lump, door=None):
    """A straight reed wall from a to b ((x, y) on the ground), H high and T thick, facing out on the right of a -> b
    (a house's walls taken anticlockwise round it): its two faces lumpy (but meeting the corners true), its top, and
    with door (u0, u1, dh) an opening u0 .. u1 along it, dh high, with its jambs and the wall's underside over it.
    (shapes, solids)."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (d[1], -d[0])
    us = [L * k / max(2, int(L // 48)) for k in range(max(2, int(L // 48)) + 1)]
    if door:
        u0, u1, dh = door
        us = sorted(set([u for u in us if not u0 - 6 < u < u1 + 6] + [u0, u1] + [u0 + (u1 - u0) * k / 3.0 for k in (1, 2)]))
    zrows = sorted(set([H * k / 5.0 for k in range(6)] + ([door[2]] if door else [])))

    def bulge(u, z):
        fade = max(0.0, min(1.0, u / 30.0, (L - u) / 30.0))
        return lump * fade * (4.0 * noise2(seed, u / 60.0, z / 55.0) + 3.0 * math.sin(math.pi * min(1.0, z / H)))

    def at(u, z, off):
        o = off + bulge(u, z)
        return (a[0] + d[0] * u + n[0] * o, a[1] + d[1] * u + n[1] * o, z)

    def rows_at(off):
        return ([[at(u, z, off) for u in us] for z in zrows], [[(u / 128.0, -z / 128.0) for u in us] for z in zrows])

    def in_door(i, j):
        return bool(door) and door[0] - 1e-6 <= us[j] and us[j + 1] <= door[1] + 1e-6 and zrows[i] < door[2] - 1e-6
    shapes = []
    ro, uo = rows_at(T / 2.0)
    shapes.append(grid(ro, uo, tex, skip=in_door, normal=normal))
    ri, ui = rows_at(-T / 2.0)
    shapes.append(nifmake.flipped(grid(ri, ui, tex, skip=in_door, normal=normal)))
    shapes.append(grid([ro[-1], ri[-1]], [[(u / 128.0, 0.0) for u in us], [(u / 128.0, T / 128.0) for u in us]], tex, normal=normal))
    solids = []
    pad = T / 2.0 + 2.0
    box = lambda v0, v1, z0, z1: _hull([(a[0] + d[0] * u + n[0] * o, a[1] + d[1] * u + n[1] * o, z)
                                        for u in (v0, v1) for o in (-pad, pad) for z in (z0, z1)], 'grass')
    if door:
        u0, u1, dh = door
        for u, flip in ((u0, True), (u1, False)):
            s = grid([[at(u, 0.0, -T / 2.0), at(u, 0.0, T / 2.0)], [at(u, dh, -T / 2.0), at(u, dh, T / 2.0)]],
                     [[(0, 0), (T / 128.0, 0)], [(0, -dh / 128.0), (T / 128.0, -dh / 128.0)]], tex, normal=normal)
            shapes.append(nifmake.flipped(s) if flip else s)
        gap = [u for u in us if u0 - 1e-6 <= u <= u1 + 1e-6]
        shapes.append(grid([[at(u, dh, -T / 2.0) for u in gap], [at(u, dh, T / 2.0) for u in gap]],
                           [[(u / 128.0, 0) for u in gap], [(u / 128.0, T / 128.0) for u in gap]], tex, normal=normal))
        solids += [box(0.0, u0, 0.0, H), box(u1, L, 0.0, H), box(u0, u1, dh, H)]
    else:
        solids.append(box(0.0, L, 0.0, H))
    return shapes, solids


def _frame_door(a, b, u0, u1, dh, out, tex, normal, seed):
    """A doorway's frame on the wall a -> b: two posts and a lintel log, `out` proud of the wall's middle."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (d[1], -d[0])
    pt = lambda u, z, o=out: (a[0] + d[0] * u + n[0] * o, a[1] + d[1] * u + n[1] * o, z)
    shapes = []
    for k, u in enumerate((u0, u1)):
        lean = (rand(seed, 41, k) - 0.5) * 5.0
        top = pt(u + lean, dh + 16.0)
        shapes.append(tube([pt(u, -4.0), top], 7.0, tex, sides=8, uv_along=96.0, normal=normal))
    shapes.append(tube([pt(u0 - 14.0, dh + 8.0), pt(u1 + 14.0, dh + 9.5)], 6.5, tex, sides=8, uv_along=96.0, normal=normal))
    return shapes


def longhouse(p, tex):
    """A long, low house of reeds and timber: four lumpy reed walls on a timber frame (posts at the corners and along
    the long sides, rails along them), a framed doorway in one end or both, a thick thatched roof of two slopes with
    its ridge bound, gable ends of reeds under it, a plank floor. Long along x; the first door is in its +x end.
    Collision: each wall round its doorway, the gables, the two roof slopes, the floor."""
    L, W, H = p['length'], p['width'], p['wall_height']
    T, th = 12.0, 14.0
    seed, lump = int(p['seed']), p['lumpy']
    dw = min(p['door_width'], W - 70.0)
    dh = min(p['door_height'], H - 25.0)
    rise, eav = p['roof_rise'], p['eaves']
    x0, x1, y0, y1 = -L / 2.0, L / 2.0, -W / 2.0, W / 2.0
    n_ = lambda slot: tex.get(slot + '_n')
    shapes, solids = [], []
    door = (W / 2.0 - dw / 2.0, W / 2.0 + dw / 2.0, dh)
    walls = [((x0, y0), (x1, y0), None), ((x1, y0), (x1, y1), door),
             ((x1, y1), (x0, y1), None), ((x0, y1), (x0, y0), door if int(p['doors']) > 1 else None)]
    for k, (a, b, dr) in enumerate(walls):
        sh, so = _wall_run(a, b, H, T, tex['wall'], n_('wall'), seed + 11 * k, lump, dr)
        shapes += sh
        solids += so
        if dr:
            shapes += _frame_door(a, b, dr[0], dr[1], dh, T / 2.0 + 5.0, tex['wood'], n_('wood'), seed + k)
    # gable ends: reeds from the walls' top up under the ridge, both faces
    for x, sgn in ((x1, 1), (x0, -1)):
        for off, flip in ((T / 2.0, False), (-T / 2.0, True)):
            xx = x + sgn * off
            ya, yb = (y0, y1) if sgn > 0 else (y1, y0)
            s = grid([[(xx, ya, H), (xx, (ya + yb) / 2.0, H), (xx, yb, H)], [(xx, 0.0, H + rise)] * 3],
                     [[(0, 0), (W / 256.0, 0), (W / 128.0, 0)], [(W / 256.0, -rise / 128.0)] * 3], tex['wall'], normal=n_('wall'))
            shapes.append(nifmake.flipped(s) if flip else s)
        solids.append(_hull([(x + e, y, H) for e in (-T / 2.0, T / 2.0) for y in (y0, y1)] +
                            [(x + e, 0.0, H + rise) for e in (-T / 2.0, T / 2.0)], 'grass'))
        # (a tie beam across the gable's foot)
        shapes.append(tube([(x + sgn * (T / 2.0 + 5.0), y0 - 10.0, H - 4.0), (x + sgn * (T / 2.0 + 5.0), y1 + 10.0, H - 3.0)], 6.0,
                           tex['wood'], sides=7, uv_along=96.0, normal=n_('wood')))
    # the timber frame: corner posts, posts along the long sides, rails along them
    o = T / 2.0 + 4.0
    for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        sx, sy = (1 if cx > 0 else -1), (1 if cy > 0 else -1)
        shapes.append(tube([(cx + sx * 3.0, cy + sy * 3.0, -6.0), (cx + sx * 3.0, cy + sy * 3.0, H + 4.0)], 9.0, tex['wood'],
                           sides=8, uv_along=96.0, normal=n_('wood')))
    m = max(1, int(round(L / max(p['post_every'], 64.0))))
    for k in range(1, m):
        x = x0 + L * k / m + (rand(seed, 51, k) - 0.5) * 10.0
        for y, sy in ((y0, -1), (y1, 1)):
            tilt = (rand(seed, 52, k, sy) - 0.5) * 4.0
            shapes.append(tube([(x, y + sy * o, -6.0), (x + tilt, y + sy * (o + 1.0), H + 2.0)], 6.0 + rand(seed, 53, k, sy) * 1.5,
                               tex['wood'], sides=7, uv_along=96.0, normal=n_('wood')))
    for y, sy in ((y0, -1), (y1, 1)):
        for z in (H * 0.42, H - 10.0):
            shapes.append(tube([(x0 - 6.0, y + sy * (o + 4.0), z), (x1 + 6.0, y + sy * (o + 4.0), z + 1.5)], 4.5, tex['wood'],
                               sides=6, uv_along=96.0, normal=n_('wood')))
    # the roof: two thick slopes of thatch, past the ends by the eaves, the ridge bound with a bundle and ties
    s_ = rise / (W / 2.0)
    xa, xb = x0 - eav * 0.7, x1 + eav * 0.7
    cols = [xa + (xb - xa) * k / max(4, int((xb - xa) // 56)) for k in range(max(4, int((xb - xa) // 56)) + 1)]
    ye = y0 - eav
    top = lambda y: H + th + (W / 2.0 - abs(y)) * s_

    def slope(sd):
        rows, uvs = [], []
        for mm in range(5):
            f = mm / 4.0
            y = ye * (1.0 - f)
            row, urow = [], []
            for x in cols:
                droop = lump * 6.0 * abs(noise1(sd, x / 70.0)) if mm == 0 else 0.0
                bump = lump * 3.0 * noise2(sd + 1, x / 60.0, y / 40.0) if mm < 4 else 0.0
                row.append((x, y + (lump * 5.0 * noise1(sd + 2, x / 50.0) if mm == 0 else 0.0), top(y) - droop + bump))
                urow.append((x / 128.0, -(y - ye) * math.hypot(1, s_) / 128.0))
            rows.append(row)
            uvs.append(urow)
        out = [grid(rows, uvs, tex['roof'], normal=n_('roof'))]
        low = [(x, y, z - th) for x, y, z in rows[0]]
        out.append(grid([low, rows[0]], [[(u, th / 128.0) for u, _v in uvs[0]], [(u, 0.0) for u, _v in uvs[0]]], tex['roof'], normal=n_('roof')))
        under = [[(x, y, z - th) for x, y, z in r] for r in rows]
        out.append(nifmake.flipped(grid(under, uvs, tex['roof'], normal=n_('roof'))))
        for j, flip in ((len(cols) - 1, False), (0, True)):                # (its two ends' edges, the thatch's thickness)
            e = grid([[under[mm][j] for mm in range(5)], [rows[mm][j] for mm in range(5)]],
                     [[(mm / 4.0, th / 128.0) for mm in range(5)], [(mm / 4.0, 0.0) for mm in range(5)]], tex['roof'], normal=n_('roof'))
            out.append(nifmake.flipped(e) if flip else e)
        return out
    for k, sh in enumerate(slope(seed + 60)):
        shapes.append(sh)
    for sh in slope(seed + 70):
        shapes.append(_moved(sh, 0.0, 0.0, 0.0, 180.0))
    rz = H + th + rise
    shapes.append(tube([(xa - 4.0, 0.0, rz + 2.0), (xb + 4.0, 0.0, rz + 3.0)], 13.0, tex['roof'], sides=10, uv_along=64.0, normal=n_('roof')))
    for k in range(int((xb - xa) // 90) + 1):
        x = xa + 20.0 + k * 90.0
        if x > xb - 10.0:
            break
        shapes.append(tube([(x, 14.5 * math.cos(2 * math.pi * q / 10), rz + 2.5 + 14.5 * math.sin(2 * math.pi * q / 10)) for q in range(10)],
                           2.4, tex['rope'], sides=5, closed=True, uv_along=32.0, normal=n_('rope')))
    for sgn in (1, -1):
        yy = sgn * (-ye)
        solids.append(_hull([(x, y, z) for x in (xa, xb) for y, z in ((yy, top(yy) - th - 4), (yy, top(yy) + 2), (0.0, rz - th), (0.0, rz + 4))], 'grass'))
    # the floor
    shapes.append(nifmake.box(x0 + T / 2.0, y0 + T / 2.0, 0.0, x1 - T / 2.0, y1 - T / 2.0, 3.0, tex['floor'], uv_size=128.0, normal=n_('floor')))
    solids.append(nifmake.box_solid(x0 + T / 2.0, y0 + T / 2.0, 0.0, x1 - T / 2.0, y1 - T / 2.0, 3.0, 'wood'))
    return _join_by_look(shapes), solids


def stall(p, tex):
    """A market stall: four posts, a thatched awning sloping down to the front (past the front posts by the overhang,
    sagging between them), its rafters and beams, a plank counter across the front. It faces -y. Collision: the posts,
    the awning, the counter's top, front and ends (open behind it)."""
    Wd, D, Hf, Hb = p['width'], p['depth'], p['front_height'], p['back_height']
    Hc, ov, sag, seed = p['counter_height'], p['overhang'], p['sag'], int(p['seed'])
    Hb = max(Hb, Hf)
    n_ = lambda slot: tex.get(slot + '_n')
    shapes, solids = [], []
    xs, yf, yb = (-Wd / 2.0, Wd / 2.0), -D / 2.0, D / 2.0
    for x in xs:
        for y, h in ((yf, Hf), (yb, Hb)):
            lean = (rand(seed, 3, int(x), int(y)) - 0.5) * 5.0
            shapes.append(tube([(x, y, -8.0), (x + lean, y, h + 6.0)], 6.0, tex['wood'], sides=7, uv_along=96.0, normal=n_('wood')))
            solids.append(nifmake.box_solid(x - 6.0, y - 6.0, 0.0, x + 6.0, y + 6.0, h, 'wood'))
    # (beams across the posts' tops, rafters front to back)
    for y, h in ((yf, Hf), (yb, Hb)):
        shapes.append(tube([(xs[0] - 12.0, y, h + 1.0), (xs[1] + 12.0, y, h + 2.0)], 5.0, tex['wood'], sides=7, uv_along=96.0, normal=n_('wood')))
    nr = max(2, int(Wd // 70) + 1)
    for k in range(nr):
        x = xs[0] + Wd * k / (nr - 1)
        shapes.append(tube([(x, yb + 14.0, Hb + 7.0), (x, yf - ov * 0.8, Hf + 7.0 - ov * 0.8 * (Hb - Hf) / D)], 3.8, tex['wood'], sides=6,
                           uv_along=96.0, normal=n_('wood')))
    # the awning
    th = 9.0
    s_ = (Hb - Hf) / D
    ya, yz = yf - ov, yb + 18.0
    xa, xz = xs[0] - 22.0, xs[1] + 22.0
    cols = [xa + (xz - xa) * k / 8.0 for k in range(9)]
    rows, uvs = [], []
    for mm in range(4):
        y = ya + (yz - ya) * mm / 3.0
        row, urow = [], []
        for x in cols:
            u = (x - xa) / (xz - xa)
            z = Hf + 11.0 + (y - yf) * s_ - sag * math.sin(math.pi * u) * (1.0 - mm / 3.0 * 0.6)
            z += 2.5 * noise2(seed + 5, x / 50.0, y / 40.0)
            rr = (lambda q: q - 4.0 * abs(noise1(seed + 6, x / 30.0)) if mm == 0 else q)(y)
            row.append((x, rr, z))
            urow.append((x / 128.0, -(y - ya) * math.hypot(1, s_) / 128.0))
        rows.append(row)
        uvs.append(urow)
    shapes.append(grid(rows, uvs, tex['roof'], normal=n_('roof')))
    under = [[(x, y, z - th) for x, y, z in r] for r in rows]
    shapes.append(nifmake.flipped(grid(under, uvs, tex['roof'], normal=n_('roof'))))
    shapes.append(grid([under[0], rows[0]], [[(u, th / 128.0) for u, _v in uvs[0]], [(u, 0.0) for u, _v in uvs[0]]], tex['roof'], normal=n_('roof')))
    shapes.append(nifmake.flipped(grid([under[-1], rows[-1]], [[(u, th / 128.0) for u, _v in uvs[-1]], [(u, 0.0) for u, _v in uvs[-1]]],
                                       tex['roof'], normal=n_('roof'))))
    for j, flip in ((len(cols) - 1, False), (0, True)):
        e = grid([[under[mm][j] for mm in range(4)], [rows[mm][j] for mm in range(4)]],
                 [[(mm / 3.0, th / 128.0) for mm in range(4)], [(mm / 3.0, 0.0) for mm in range(4)]], tex['roof'], normal=n_('roof'))
        shapes.append(nifmake.flipped(e) if flip else e)
    plane = lambda y: Hf + 11.0 + (y - yf) * s_                   # (the awning's slope without its sag and lumps)
    solids.append(_hull([(x, y, plane(y) + dz) for x in (xa, xz) for y in (ya, yz) for dz in (2.0, -th - sag)], 'grass'))
    # the counter: a top board, a front of planks and two ends, open behind
    cd, ct = 44.0, 6.0
    cx0, cx1 = xs[0] + 8.0, xs[1] - 8.0
    pl = dict(uv_size=128.0, normal=n_('planks'))
    shapes.append(nifmake.box(cx0 - 4.0, yf - 6.0, Hc - ct, cx1 + 4.0, yf + cd, Hc, tex['planks'], **pl))
    shapes.append(nifmake.box(cx0, yf - 4.0, 0.0, cx1, yf, Hc - ct, tex['planks'], **pl))
    for x in (cx0, cx1 - 4.0):
        shapes.append(nifmake.box(x, yf, 0.0, x + 4.0, yf + cd - 4.0, Hc - ct, tex['planks'], **pl))
    solids += [nifmake.box_solid(cx0 - 4.0, yf - 6.0, Hc - ct, cx1 + 4.0, yf + cd, Hc, 'wood'),
               nifmake.box_solid(cx0, yf - 4.0, 0.0, cx1, yf, Hc - ct, 'wood')]
    solids += [nifmake.box_solid(x, yf, 0.0, x + 4.0, yf + cd - 4.0, Hc - ct, 'wood') for x in (cx0, cx1 - 4.0)]
    return _join_by_look(shapes), solids


def drying_rack(p, tex):
    """A rack for drying fish (or nets): two A-frames of poles, a pole along their tops and bars down each side, fish
    hung from them by their tails, a net hung over the top. Collision: the poles (the fish and net walked through)."""
    L, H, seed = p['length'], p['height'], int(p['seed'])
    sp = H * 0.36
    n_ = lambda slot: tex.get(slot + '_n')
    shapes, solids = [], []
    pole = lambda a, b, r: (shapes.append(tube([a, b], r, tex['wood'], sides=6, uv_along=96.0, normal=n_('wood'))),
                            solids.append(_hull([(q[0] + dx, q[1] + dy, q[2]) for q in (a, b) for dx in (-r, r) for dy in (-r, r)], 'wood')))
    for x in (-L / 2.0, L / 2.0):
        for sy in (-1, 1):
            lean = (rand(seed, 2, int(x), sy) - 0.5) * 6.0
            pole((x + lean, sy * sp, -10.0), (x, sy * 3.0, H + 10.0), 4.5)
    pole((-L / 2.0 - 18.0, 0.0, H + 1.0), (L / 2.0 + 18.0, 0.0, H + 2.5), 4.0)
    bars = int(p['bars'])
    hooks = [(0.0, H - 2.0)]
    for k in range(1, bars + 1):
        z = H * (1.0 - 0.32 * k)
        w = sp * (1.0 - z / (H + 10.0)) + 4.0
        for sy in (-1, 1):
            shapes.append(tube([(-L / 2.0 - 10.0, sy * w, z), (L / 2.0 + 10.0, sy * w, z + 1.0)], 3.0, tex['wood'], sides=6, uv_along=96.0,
                               normal=n_('wood')))
            hooks.append((sy * w, z - 2.0))
    # the fish: hung by their tails, head down, along the bars
    nf = int(p['fish'])
    for k in range(nf):
        y, z = hooks[k % len(hooks)]
        x = -L / 2.0 + 16.0 + (L - 32.0) * rand(seed, 7, k)
        fl, fw = 40.0 + 14.0 * rand(seed, 8, k), 13.0 + 3.0 * rand(seed, 9, k)
        q = [[(-fw / 2.0, 0.0, -fl), (fw / 2.0, 0.0, -fl)], [(-fw / 2.0, 0.0, 0.0), (fw / 2.0, 0.0, 0.0)]]
        uv = [[(0.0, 1.0), (1.0, 1.0)], [(0.0, 0.0), (1.0, 0.0)]]
        f = grid(q, uv, tex['fish'], normal=n_('fish'), alpha=True, double=True)
        shapes.append(_moved(f, x, y, z - 1.0, 90.0 * (rand(seed, 10, k) - 0.5) + (90.0 if y == 0.0 else 0.0)))
    # the net, over the top pole and down one side, sagging
    if p['net'] > 0:
        nw = L * 0.62
        xn = (rand(seed, 11) - 0.5) * (L - nw) * 0.8
        rows, uvs = [], []
        for i in range(6):
            f = i / 5.0
            z = H + 3.0 - f * H * 0.72
            yy = 3.0 + f * (sp * 0.72 + 6.0)
            row, urow = [], []
            for j in range(7):
                g = j / 6.0
                x = xn - nw / 2.0 + nw * g
                zz = z - 10.0 * math.sin(math.pi * g) * f - 3.0 * noise1(seed + 12, g * 5.0 + i)
                row.append((x, yy, zz))
                urow.append((x / 96.0, (H - zz) / 96.0))
            rows.append(row)
            uvs.append(urow)
        shapes.append(grid(rows, uvs, tex['net'], normal=n_('net'), alpha=True, double=True))
    return _join_by_look(shapes), solids


def paint_fish(seed, size=256):
    """A dried fish hung by its tail: the tail's fin at the top, the head at the bottom, gold-brown and darker along
    its back, see-through round it. (size // 2, size) RGBA bytes."""
    w, h = size // 2, size
    out = bytearray(w * h * 4)
    for py in range(h):
        v = (py + 0.5) / h                                 # 0 at the top (the tail) .. 1 at the bottom (the head)
        if v < 0.14:                                       # (the tail's fin, fanning out to the top)
            half = 0.18 + 0.75 * (0.14 - v) / 0.14
            notch = 0.25 * (0.14 - v) / 0.14
        else:
            t = (v - 0.14) / 0.86
            half = 0.12 + 0.82 * math.sin(math.pi * min(1.0, t * 0.92 + 0.04)) ** 0.75 * (1.0 - 0.25 * t)
            notch = 0.0
        for px in range(w):
            u = (px + 0.5) / w * 2 - 1
            inside = abs(u) < half and not (abs(u) < notch and v < 0.06)
            i = (py * w + px) * 4
            if not inside:
                out[i:i + 4] = bytes((60, 50, 36, 0))
                continue
            side = u / max(half, 1e-3)
            c = _mix((124, 104, 74), (70, 56, 40), max(0.0, side) * 0.8)           # (darker along its back)
            c = _mix(c, (168, 156, 128), max(0.0, -side - 0.4) * 0.7)            # (pale belly)
            sc = noise2(seed, u * 18 + v * 9, v * 60)                             # (scales, dried and cracked)
            c = tuple(x * (1.0 + 0.10 * sc) for x in c)
            if v < 0.14:
                c = _mix(c, (90, 70, 48), 0.5 + 0.3 * math.sin(u * 40))
            if 0.80 < v < 0.83:                             # (the gill's edge)
                c = _mix(c, (70, 46, 30), 0.6)
            if math.hypot(u - 0.18, (v - 0.9) * 2.0) < 0.08:   # (the eye)
                c = (30, 24, 18)
            out[i:i + 4] = bytes((int(max(0, min(255, c[0]))), int(max(0, min(255, c[1]))), int(max(0, min(255, c[2]))), 255))
    return w, h, bytes(out)


# ----- a counter, a hatchery -----

def counter(p, tex):
    """A plank counter (a shop's, an inn's): a top board, a front of planks and two ends, open behind; with a shelf
    rack against the wall behind it. Faces -y; its front at y 0. Collision: its boards and the rack."""
    Wd, D, H, seed = p['width'], p['depth'], p['height'], int(p['seed'])
    n_ = lambda slot: tex.get(slot + '_n')
    pl = dict(uv_size=128.0, normal=n_('planks'))
    ct = 6.0
    shapes, solids = [], []
    parts = [(-Wd / 2.0 - 4.0, -6.0, H - ct, Wd / 2.0 + 4.0, D, H), (-Wd / 2.0, -4.0, 0.0, Wd / 2.0, 0.0, H - ct),
             (-Wd / 2.0, 0.0, 0.0, -Wd / 2.0 + 4.0, D - 4.0, H - ct), (Wd / 2.0 - 4.0, 0.0, 0.0, Wd / 2.0, D - 4.0, H - ct)]
    for b in parts:
        shapes.append(nifmake.box(*b, tex['planks'], **pl))
        solids.append(nifmake.box_solid(*b, material='wood'))
    if p['shelf'] > 0:
        y0, y1 = D + p['gap'], D + p['gap'] + 34.0
        sh_h = p['shelf_height']
        for x in (-Wd / 2.0 + 6.0, Wd / 2.0 - 6.0):
            shapes.append(tube([(x, (y0 + y1) / 2.0, 0.0), (x + (rand(seed, 1, int(x)) - 0.5) * 3.0, (y0 + y1) / 2.0, sh_h)], 4.5,
                               tex['wood'], sides=6, uv_along=96.0, normal=n_('wood')))
        for k in range(3):
            z = sh_h * (0.3 + 0.32 * k)
            shapes.append(nifmake.box(-Wd / 2.0, y0, z - 3.0, Wd / 2.0, y1, z, tex['planks'], **pl))
        solids.append(nifmake.box_solid(-Wd / 2.0, y0, 0.0, Wd / 2.0, y1, sh_h, 'wood'))
    return _join_by_look(shapes), solids


def _rock(seed, at, r, tex, normal):
    """A lumpy stone, half sunk: a squashed ball pushed in and out by noise. (shape, the corners of its collision)"""
    rings, sides = 5, 9
    rows, uvs = [], []
    for i in range(rings + 1):
        a = -0.25 * math.pi + 0.75 * math.pi * i / rings            # (from below the ground up to its top)
        row, urow = [], []
        for j in range(sides + 1):
            b = 2 * math.pi * j / sides
            k = 1.0 + 0.28 * noise2(seed, j % sides * 0.9, i * 0.9)
            rr = r * math.cos(a) * k
            row.append((at[0] + rr * math.cos(b), at[1] + rr * math.sin(b) * 0.85, at[2] + r * 0.7 * math.sin(a) * k))
            urow.append((j / sides * 2.0, -i / rings))
        rows.append(row)
        uvs.append(urow)
    shape = grid(rows, uvs, tex, normal=normal)
    corners = [q for row in rows[::2] for q in row[:-1:2]] + [rows[-1][0]]
    return shape, corners


def hatchery(p, tex):
    """A hatchery: shallow pools of glowing sap in raised mud rims, eggs half sunk in them, a ring of thick roots
    arching out of the ground round them with stones between, open to the sky. Origin on the ground at its middle.
    Collision: the pools' rims, the roots, the stones (the sap and eggs walked through)."""
    R, seed = p['radius'], int(p['seed'])
    n_ = lambda slot: tex.get(slot + '_n')
    shapes, solids = [], []
    npool = int(p['pools'])
    pr = p['pool_size']
    spots = [(0.0, 0.0)] if npool == 1 else \
        [(R * 0.42 * math.cos(2 * math.pi * k / npool + 0.4), R * 0.42 * math.sin(2 * math.pi * k / npool + 0.4)) for k in range(npool)]
    if npool >= 5:
        spots = [(0.0, 0.0)] + spots[:npool - 1]
    rim = 16.0
    for k, (cx, cy) in enumerate(spots):
        r0 = pr * (0.85 + 0.3 * rand(seed, 1, k))
        wob = lambda a, k=k: 1.0 + 0.08 * noise1(seed + 3 + k, a / 360.0 * 7.0, 7)
        # (the rim: up from the ground outside, over its lip, down inside to the pool's bed)
        prof = [(r0 + 22.0, -2.0), (r0 + 12.0, rim * 0.8), (r0 + 4.0, rim), (r0 - 2.0, rim * 0.6), (r0 - 8.0, 3.0)]
        rows, uvs = [], []
        for rr, z in prof:
            row = [(cx + rr * wob(a) * math.cos(math.radians(a)), cy + rr * wob(a) * math.sin(math.radians(a)), z) for a in range(0, 361, 20)]
            rows.append(row)
            uvs.append([(a / 360.0 * 2 * math.pi * r0 / 128.0, -(r0 + 22.0 - rr) / 64.0) for a in range(0, 361, 20)])
        # (rows going in, corners anticlockwise: across x up faces up)
        shapes.append(grid(rows, uvs, tex['mud'], normal=n_('mud')))
        shapes.append(disc_grid((cx, cy, 2.0), lambda a: (r0 - 6.0) * wob(a), lambda f, a: -2.0 * (1 - f), 0.0, 360.0, 18, 2,
                                lambda x, y: (x / 128.0, -y / 128.0), tex['mud'], normal=n_('mud')))
        # (the sap: a still, glowing surface a little under the lip)
        shapes.append(disc_grid((cx, cy, 8.0 + 0.2 * k), lambda a: (r0 - 1.0) * wob(a), lambda f, a: 0.0, 0.0, 360.0, 18, 2,
                                lambda x, y: (0.5 + x / (2.4 * r0), 0.5 - y / (2.4 * r0)), tex['sap'], normal=n_('sap'),
                                glow=tex['sap'], glow_mult=p['glow']))
        solids += [{'points': [(cx + x, cy + y, z) for x, y, z in nifmake.solid_points(so)], 'material': so['material']}
                   for so in nifmake.ring_solids(r0 - 4.0, r0 + 14.0, 0.0, rim, 0.0, 360.0, pieces=8, material='dirt')]   # (round its pool)
        # (eggs, half sunk)
        for e in range(int(p['eggs'])):
            a = 2 * math.pi * (e + rand(seed, 4, k, e) * 0.6) / max(1, int(p['eggs']))
            d = (r0 - 22.0) * math.sqrt(0.15 + 0.85 * rand(seed, 5, k, e))
            ew = 7.5 + 2.0 * rand(seed, 6, k, e)
            eh = ew * 1.45
            prof_e = [(0.01, -eh * 0.9), (ew * 0.75, -eh * 0.6), (ew, -eh * 0.05), (ew * 0.82, eh * 0.55), (ew * 0.4, eh * 0.9), (0.0, eh)]
            egg = nifmake.lathe(prof_e, tex['egg'], 10, uv_size=2.0 * eh, normal=n_('egg'))
            shapes.append(_moved(egg, cx + d * math.cos(a), cy + d * math.sin(a), 8.0 + eh * 0.2, math.degrees(a)))
    # the roots: arching out of the ground and back, round the ring, tapering, with knots
    nroot = int(p['roots'])
    for k in range(nroot):
        a0 = 2 * math.pi * k / nroot + rand(seed, 7, k) * 0.3
        span = 2 * math.pi / nroot * (0.75 + 0.3 * rand(seed, 8, k))
        hgt = p['root_height'] * (0.7 + 0.5 * rand(seed, 9, k))
        rad = 13.0 + 6.0 * rand(seed, 10, k)
        path, rs = [], []
        for s in range(9):
            f = s / 8.0
            a = a0 + span * f
            rr = R * (1.0 + 0.06 * noise1(seed + 11 + k, f * 3.0))
            path.append((rr * math.cos(a), rr * math.sin(a), -12.0 + (hgt + 12.0) * math.sin(math.pi * f) ** 0.8))
            rs.append(rad * (1.0 - 0.45 * f) * (1.0 + 0.15 * noise1(seed + 12 + k, f * 6.0)))
        shapes.append(tube(path, rs, tex['root'], sides=9, uv_along=96.0, uv_round=2.0, normal=n_('root')))
        for s in range(8):
            a, b = path[s], path[s + 1]
            r_ = max(rs[s], rs[s + 1])
            solids.append(nifmake.box_solid(min(a[0], b[0]) - r_ * 0.8, min(a[1], b[1]) - r_ * 0.8, max(-4.0, min(a[2], b[2]) - r_),
                                            max(a[0], b[0]) + r_ * 0.8, max(a[1], b[1]) + r_ * 0.8, max(a[2], b[2]) + r_ * 0.8, 'wood'))
    # stones between the roots
    for k in range(int(p['stones'])):
        a = 2 * math.pi * (k + 0.5) / max(1, int(p['stones'])) + rand(seed, 13, k) * 0.4
        rr = R * (0.88 + 0.22 * rand(seed, 14, k))
        size = 16.0 + 22.0 * rand(seed, 15, k)
        cx, cy = rr * math.cos(a), rr * math.sin(a)
        st, _corners = _rock(seed * 7 + k, (cx, cy, 0.0), size, tex['stone'], n_('stone'))
        shapes.append(st)
        # (its collision: an eight-sided block a little inside it, from the ground to most of its height)
        ring = [(cx + size * 0.85 * math.cos(2 * math.pi * q / 8), cy + size * 0.72 * math.sin(2 * math.pi * q / 8)) for q in range(8)]
        solids.append(nifmake.prism_solid(ring, -4.0, size * 0.6, 'stone'))
    return _join_by_look(shapes), solids


def paint_sap(seed, size=256):
    """Glowing sap seen from above: deep amber with brighter swirls and a few bubbles. Opaque RGBA bytes (it is both
    the picture and its glow)."""
    out = bytearray(size * size * 4)
    for py in range(size):
        for px in range(size):
            x, y = px / size * 4.0, py / size * 4.0
            w = noise2(seed, x + 0.8 * noise2(seed + 1, x, y, 4), y, 4)
            c = _mix((150, 70, 12), (255, 176, 60), 0.5 + 0.5 * w)
            b = noise2(seed + 2, x * 6, y * 6, 24)
            if b > 0.7:
                c = _mix(c, (255, 228, 150), min(1.0, (b - 0.7) * 3))
            i = (py * size + px) * 4
            out[i:i + 4] = bytes((int(max(0, min(255, c[0]))), int(max(0, min(255, c[1]))), int(max(0, min(255, c[2]))), 255))
    return size, size, bytes(out)


def paint_egg(seed, size=128):
    """A leathery egg's shell, wrapped round it (across: round it, down: its length): pale grey-green, mottled darker,
    speckled. Opaque RGBA bytes."""
    out = bytearray(size * size * 4)
    for py in range(size):
        for px in range(size):
            x, y = px / size * 4.0, py / size * 4.0
            m = noise2(seed, x * 1.5, y * 1.5, 6)
            c = _mix((196, 202, 176), (120, 140, 104), max(0.0, m) * 0.9)
            s = noise2(seed + 1, x * 9, y * 9, 36)
            if s > 0.55:
                c = _mix(c, (74, 84, 60), min(0.8, (s - 0.55) * 3))
            c = tuple(v * (0.94 + 0.06 * noise2(seed + 2, x * 20, y * 20, 80)) for v in c)
            i = (py * size + px) * 4
            out[i:i + 4] = bytes((int(max(0, min(255, c[0]))), int(max(0, min(255, c[1]))), int(max(0, min(255, c[2]))), 255))
    return size, size, bytes(out)


KINDS = {
    'round_hut': {
        'label': 'Round hut', 'for': 'A small round home with a framed doorway: villages, camps, a marsh.',
        'make': round_hut,
        'params': [_p('radius', 'Radius', 110, 320, 180, 5, 'units'),
                   _p('wall_height', 'Wall height', 140, 320, 200, 5, 'units'),
                   _p('door_width', 'Door width', 60, 160, 84, 2, 'units'),
                   _p('door_height', 'Door height', 110, 220, 150, 2, 'units'),
                   _p('door_at', 'Door faces', 0, 359, 270, 1, 'degrees', '270: the -y side, as most of the game\'s doors'),
                   _p('roof_rise', 'Roof rise', 60, 360, 190, 5, 'units'),
                   _p('eaves', 'Eaves overhang', 10, 90, 42, 1, 'units'),
                   _p('posts', 'Posts round it', 0, 16, 8),
                   _p('ropes', 'Rope bands', 0, 3, 2),
                   _p('lumpy', 'Unevenness', 0, 1, 0.6, 0.05),
                   _p('sides', 'Roundness', 12, 40, 24, 1, 'sides'),
                   _p('seed', 'Seed', 1, 9999, 7, 1, '', 'another seed: the same hut, lumped differently')],
        'textures': [_t('wall', 'Wall', HUT_TEX['wall']), _t('roof', 'Roof', HUT_TEX['roof']),
                     _t('wood', 'Posts and frame', HUT_TEX['wood']), _t('floor', 'Floor', HUT_TEX['floor']),
                     _t('rope', 'Rope', HUT_TEX['rope'])]},
    'lily_pads': {
        'label': 'Lily pads', 'for': 'Floating pads (and flowers) for still water: set the model on the water\'s surface.',
        'make': lily_pads,
        'params': [_p('count', 'Pads', 1, 12, 7),
                   _p('size', 'Size', 20, 90, 44, 1, 'units', 'a pad\'s radius; in a cluster they vary round it'),
                   _p('spread', 'Spread', 40, 400, 150, 5, 'units'),
                   _p('notch', 'Notch', 6, 50, 16, 1, 'degrees'),
                   _p('wave', 'Rim wave', 0, 1, 0.5, 0.05),
                   _p('cup', 'Rim curl', 0, 5, 1.6, 0.1, 'units'),
                   _p('flowers', 'Flowers', 0, 4, 2),
                   _p('seed', 'Seed', 1, 9999, 3)],
        'textures': [_t('leaf', 'Leaf', PAINTED, 'painted by Skyforge; or any texture'),
                     _t('flower', 'Flower', PAINTED, 'painted by Skyforge (petals on the left half, the heart on the right)')]},
    'post': {
        'label': 'Post', 'for': 'A wooden post or pole: fences, mooring posts, a hut\'s frame, a marker.',
        'make': post,
        'params': [_p('height', 'Height', 40, 800, 220, 5, 'units'),
                   _p('radius', 'Thickness', 3, 30, 8, 0.5, 'units'),
                   _p('taper', 'Taper', 0, 0.8, 0.25, 0.05),
                   _p('lean', 'Lean', 0, 60, 6, 1, 'units'),
                   _p('top', 'Top (0 flat, 1 point, 2 fork)', 0, 2, 0),
                   _p('sunk', 'Sunk below', 0, 120, 30, 5, 'units'),
                   _p('seed', 'Seed', 1, 9999, 1)],
        'textures': [_t('wood', 'Wood', HUT_TEX['wood'])]},
    'platform': {
        'label': 'Plank platform', 'for': 'A deck of planks on posts: a jetty, a porch, a piece of walkway over water.',
        'make': platform,
        'params': [_p('length', 'Length', 64, 1024, 384, 8, 'units'),
                   _p('width', 'Width', 48, 512, 160, 8, 'units'),
                   _p('height', 'Height', 0, 300, 60, 5, 'units'),
                   _p('rise', 'Rise (a ramp)', -300, 300, 0, 5, 'units', 'how much higher its +x end is: a ramp up to a deck or a door'),
                   _p('plank_width', 'Plank width', 10, 40, 22, 1, 'units'),
                   _p('gap', 'Gaps', 0, 8, 2, 0.5, 'units'),
                   _p('post_every', 'Posts every', 64, 512, 192, 8, 'units'),
                   _p('sunk', 'Posts sunk', 0, 200, 60, 5, 'units'),
                   _p('seed', 'Seed', 1, 9999, 5)],
        'textures': [_t('planks', 'Planks', HUT_TEX['floor']), _t('wood', 'Posts and beams', HUT_TEX['wood'])]},
    'longhouse': {
        'label': 'Long house', 'for': 'A long, low house of reeds on a timber frame, a door in one end or both: villages, stilts.',
        'make': longhouse,
        'params': [_p('length', 'Length', 256, 1200, 640, 8, 'units'),
                   _p('width', 'Width', 160, 480, 288, 8, 'units'),
                   _p('wall_height', 'Wall height', 140, 300, 190, 5, 'units'),
                   _p('doors', 'Doors (1: the +x end, 2: both ends)', 1, 2, 1),
                   _p('door_width', 'Door width', 60, 160, 92, 2, 'units'),
                   _p('door_height', 'Door height', 110, 220, 156, 2, 'units'),
                   _p('roof_rise', 'Roof rise', 60, 300, 150, 5, 'units'),
                   _p('eaves', 'Eaves overhang', 10, 90, 44, 1, 'units'),
                   _p('post_every', 'Posts every', 96, 400, 160, 8, 'units'),
                   _p('lumpy', 'Unevenness', 0, 1, 0.55, 0.05),
                   _p('seed', 'Seed', 1, 9999, 13)],
        'textures': [_t('wall', 'Wall', HUT_TEX['wall']), _t('roof', 'Roof', HUT_TEX['roof']),
                     _t('wood', 'Frame', HUT_TEX['wood']), _t('floor', 'Floor', HUT_TEX['floor']),
                     _t('rope', 'Rope', HUT_TEX['rope'])]},
    'stall': {
        'label': 'Market stall', 'for': 'An open stall: posts, a thatched awning, a counter across the front (it faces -y).',
        'make': stall,
        'params': [_p('width', 'Width', 96, 400, 200, 4, 'units'),
                   _p('depth', 'Depth', 64, 240, 120, 4, 'units'),
                   _p('front_height', 'Front height', 140, 260, 175, 5, 'units'),
                   _p('back_height', 'Back height', 140, 320, 215, 5, 'units'),
                   _p('counter_height', 'Counter height', 50, 110, 78, 2, 'units'),
                   _p('overhang', 'Awning overhang', 0, 80, 34, 2, 'units'),
                   _p('sag', 'Awning sag', 0, 20, 6, 1, 'units'),
                   _p('seed', 'Seed', 1, 9999, 17)],
        'textures': [_t('roof', 'Awning', HUT_TEX['roof']), _t('wood', 'Posts and beams', HUT_TEX['wood']),
                     _t('planks', 'Counter', HUT_TEX['floor'])]},
    'drying_rack': {
        'label': 'Drying rack', 'for': 'A rack of poles with fish drying on it and a net hung over it: by a jetty, a shack.',
        'make': drying_rack,
        'params': [_p('length', 'Length', 64, 400, 180, 4, 'units'),
                   _p('height', 'Height', 80, 220, 150, 5, 'units'),
                   _p('bars', 'Bars down each side', 0, 2, 1),
                   _p('fish', 'Fish', 0, 30, 12),
                   _p('net', 'Net over it (0 or 1)', 0, 1, 1),
                   _p('seed', 'Seed', 1, 9999, 19)],
        'textures': [_t('wood', 'Poles', HUT_TEX['wood']), _t('fish', 'Fish', PAINTED, 'painted by Skyforge; or any picture with a see-through edge'),
                     _t('net', 'Net', 'textures\\architecture\\riften\\fishingnet01.dds')]},
    'counter': {
        'label': 'Counter', 'for': 'A plank counter with a shelf rack behind it: a shop, a trading post, an inn (it faces -y).',
        'make': counter,
        'params': [_p('width', 'Width', 64, 480, 220, 4, 'units'),
                   _p('depth', 'Depth', 24, 80, 44, 2, 'units'),
                   _p('height', 'Height', 50, 110, 80, 2, 'units'),
                   _p('shelf', 'Shelf rack behind (0 or 1)', 0, 1, 1),
                   _p('gap', 'Room behind it', 40, 160, 72, 4, 'units', 'between the counter and the shelf rack'),
                   _p('shelf_height', 'Shelf rack height', 80, 240, 170, 5, 'units'),
                   _p('seed', 'Seed', 1, 9999, 23)],
        'textures': [_t('planks', 'Planks', HUT_TEX['floor']), _t('wood', 'Posts', HUT_TEX['wood'])]},
    'hatchery': {
        'label': 'Hatchery', 'for': 'Pools of glowing sap with eggs in them, in a ring of roots and stones, open to the sky.',
        'make': hatchery,
        'params': [_p('radius', 'Ring radius', 160, 600, 320, 5, 'units'),
                   _p('pools', 'Pools', 1, 7, 5),
                   _p('pool_size', 'Pool size', 40, 140, 70, 2, 'units'),
                   _p('eggs', 'Eggs in each pool', 0, 12, 5),
                   _p('roots', 'Roots round it', 0, 16, 8),
                   _p('root_height', 'Roots arch up', 20, 160, 70, 5, 'units'),
                   _p('stones', 'Stones', 0, 24, 9),
                   _p('glow', 'Sap glow', 0, 3, 1.2, 0.1),
                   _p('seed', 'Seed', 1, 9999, 29)],
        'textures': [_t('sap', 'Sap (glows)', PAINTED, 'painted by Skyforge; it is its own glow'),
                     _t('egg', 'Eggs', PAINTED), _t('mud', 'Rims of the pools', 'textures\\landscape\\rivermud.dds'),
                     _t('root', 'Roots', HUT_TEX['wood']), _t('stone', 'Stones', 'textures\\landscape\\rocks01.dds')]},
}


def kinds():
    """What the window lists: each kind's label, use, sliders and texture slots (no functions)."""
    return [{'id': k, 'label': v['label'], 'for': v['for'], 'params': v['params'], 'textures': v['textures']}
            for k, v in KINDS.items()]


def settle(kind, params=None, textures=None):
    """The kind's numbers and textures with defaults filled in and every number held to its slider's range.
    KindError for an unknown kind, slider or slot."""
    if kind not in KINDS:
        raise KindError('No kind %r: %s.' % (kind, ', '.join(KINDS)))
    k = KINDS[kind]
    p = {x['id']: x['value'] for x in k['params']}
    for name, v in (params or {}).items():
        spec = next((x for x in k['params'] if x['id'] == name), None)
        if spec is None:
            raise KindError('A %s has no %r (it has %s).' % (k['label'].lower(), name, ', '.join(x['id'] for x in k['params'])))
        try:
            v = float(v)
        except (TypeError, ValueError):
            raise KindError('%s is a number (%s to %s).' % (spec['label'], spec['min'], spec['max']))
        if not math.isfinite(v):
            raise KindError('%s is a number (%s to %s).' % (spec['label'], spec['min'], spec['max']))
        p[name] = min(spec['max'], max(spec['min'], v))
    t = {x['id']: x['value'] for x in k['textures']}
    for name, v in (textures or {}).items():
        if name not in t:
            raise KindError('A %s has no texture %r (it has %s).' % (k['label'].lower(), name, ', '.join(t)))
        v = (v or '').strip()
        t[name] = PAINTED if v.lower() == PAINTED or not v else nifmake.tex_path(v)
    return p, t


def make(kind, params=None, textures=None, normal_of=None, painted=None):
    """(shapes, solids, params, textures): the model. normal_of(texture path) -> its normal map or None (the game's
    _n beside it); painted: {slot: texture path} where a slot set to 'painted' is drawn from (the picture painted for
    it, kept by the caller)."""
    p, t = settle(kind, params, textures)
    use = {}
    for slot, v in t.items():
        if v == PAINTED:
            if not painted or slot not in painted:
                raise KindError('The %s picture is painted by Skyforge: paint it first (paint()).' % slot)
            use[slot] = painted[slot]
            use[slot + '_n'] = None
        else:
            use[slot] = v
            use[slot + '_n'] = normal_of(v) if normal_of else None
    shapes, solids = KINDS[kind]['make'](p, use)
    for s in shapes:
        if not s.get('normal'):
            s.pop('normal', None)
    return shapes, solids, p, t


# ---------- painted pictures (the lily pads': the game has no lily pad) ----------

def _mix(a, b, t):
    return tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a)))


def paint_leaf(seed, size=256):
    """A lily pad's leaf seen from above, filling the picture (the pad's rim on its edge): greens varying in patches,
    veins running out from the middle and forking, a reddish rim, a few dark spots and yellowed edges. RGBA bytes."""
    out = bytearray(size * size * 4)
    dark, mid, light, rim = (34, 66, 24), (62, 104, 36), (110, 150, 62), (118, 60, 40)
    veins = 26
    for py in range(size):
        y = (py + 0.5) / size * 2 - 1
        for px in range(size):
            x = (px + 0.5) / size * 2 - 1
            r = math.hypot(x, y)
            a = math.atan2(y, x)
            blot = noise2(seed, x * 3.2 + 9, y * 3.2 + 9)
            fine = noise2(seed + 1, x * 18 + 3, y * 18 + 3)
            c = _mix(dark, mid, 0.55 + 0.35 * blot + 0.10 * fine)
            # (veins: lighter lines out from the middle, each forking once halfway, fading to the rim)
            k = a / (2 * math.pi) * veins
            fork = 2 if r > 0.5 else 1
            d = abs(((k * fork) % 1.0) - 0.5) * 2              # 1 on a vein's line, 0 between
            line = max(0.0, (d - 0.86) / 0.14) * (1.0 - 0.7 * r) * (0.6 if fork == 2 else 1.0)
            c = _mix(c, light, min(1.0, line * 0.8))
            # (the middle, where the stalk joins: a pale spot)
            if r < 0.07:
                c = _mix(c, light, (0.07 - r) / 0.07 * 0.8)
            # (yellowed patches near the rim, dark spots)
            yel = max(0.0, noise2(seed + 2, x * 2.5, y * 2.5)) * max(0.0, r - 0.55) * 1.6
            c = _mix(c, (150, 140, 60), min(0.6, yel))
            spot = noise2(seed + 3, x * 9, y * 9)
            if spot > 0.62:
                c = _mix(c, (28, 34, 16), min(0.7, (spot - 0.62) * 3))
            # (the rim: a thin reddish edge)
            if r > 0.93:
                c = _mix(c, rim, min(1.0, (r - 0.93) / 0.05))
            i = (py * size + px) * 4
            out[i:i + 4] = bytes((int(max(0, min(255, c[0]))), int(max(0, min(255, c[1]))), int(max(0, min(255, c[2]))), 255))
    return size, size, bytes(out)


def paint_flower(seed, size=256):
    """A water lily's picture: one petal on the left half (white, blushing pink to its tip, see-through round it), the
    flower's yellow heart on the right (opaque). Half the height: (size, size // 2) RGBA bytes."""
    w, h = size, size // 2
    out = bytearray(w * h * 4)
    for py in range(h):
        v = 1.0 - (py + 0.5) / h                       # 0 at the petal's foot (bottom), 1 at its tip
        for px in range(w):
            i = (py * w + px) * 4
            if px < w // 2:
                u = (px + 0.5) / (w // 2) * 2 - 1           # -1 .. 1 across the petal
                half = 0.92 * math.sin(math.pi * min(1.0, v * 0.98 + 0.02)) ** 0.7 * (1 - 0.25 * v)
                inside = abs(u) < half
                base = _mix((236, 238, 226), (232, 150, 178), max(0.0, v - 0.45) * 1.5)
                base = _mix(base, (200, 214, 140), max(0.0, 0.18 - v) * 4)
                streak = 0.06 * noise2(seed, u * 6, v * 30)
                c = tuple(x * (1 + streak) for x in base)
                c = _mix(c, (150, 150, 140), max(0.0, abs(u) / max(half, 1e-3) - 0.75) * 0.6)
                a = 255 if inside else 0
            else:
                u, vv = (px - w // 2 + 0.5) / (w // 2), v
                n = noise2(seed + 4, u * 14, vv * 14)
                c = _mix((238, 196, 40), (196, 140, 20), 0.5 + 0.5 * n)
                a = 255
            out[i:i + 4] = bytes((int(max(0, min(255, c[0]))), int(max(0, min(255, c[1]))), int(max(0, min(255, c[2]))), a))
    return w, h, bytes(out)


PAINTERS = {('lily_pads', 'leaf'): paint_leaf, ('lily_pads', 'flower'): paint_flower, ('drying_rack', 'fish'): paint_fish,
            ('hatchery', 'sap'): paint_sap, ('hatchery', 'egg'): paint_egg}
CUT = {('lily_pads', 'flower'), ('drying_rack', 'fish')}       # (pictures with a see-through edge)


def paint(kind, slot, seed):
    """(w, h, RGBA bytes) of the picture Skyforge paints for a kind's slot, or None if it paints none for it."""
    f = PAINTERS.get((kind, slot))
    return f(int(seed)) if f else None


def painted_cut(kind, slot):
    """The alpha cut a painted picture is drawn at (for dds.encode's mipmaps), or None for an opaque one."""
    return 128 if (kind, slot) in CUT else None



# ---------- a model of several parts, its textures' scale, dirt at its foot, and sculpting ----------

MAX_PARTS = 24
MAX_STEPS = 400
DIRT = (0.42, 0.36, 0.27)           # (the colour dirt and damp shade a model's foot towards: a corner's colour multiplies its picture)


def recipe_of(r):
    """A recipe in its full form: {parts: [{kind, params, textures, uv, at, rz, scale}], dirt: {height, strength},
    steps: [...]}; an old one ({kind, params, textures}) is one part at the middle."""
    r = dict(r or {})
    if 'parts' not in r:
        r['parts'] = [{'kind': r.get('kind'), 'params': r.get('params') or {}, 'textures': r.get('textures') or {}}]
    if not r['parts']:
        raise KindError('A model needs a part at least.')
    if len(r['parts']) > MAX_PARTS:
        raise KindError('A model holds %d parts at most.' % MAX_PARTS)
    parts = []
    for q in r['parts']:
        p, t = settle(q.get('kind'), q.get('params'), q.get('textures'))
        uv = {}
        for slot, v in (q.get('uv') or {}).items():
            if slot not in t:
                raise KindError('A %s has no texture %r.' % (KINDS[q['kind']]['label'].lower(), slot))
            uv[slot] = min(8.0, max(0.125, float(v)))
        at = [float(x) for x in (q.get('at') or (0, 0, 0))][:3]
        sc = min(10.0, max(0.1, float(q.get('scale') or 1.0)))
        if len(at) != 3 or not all(math.isfinite(x) for x in at + [float(q.get('rz') or 0), sc]):
            raise KindError('A part\'s place is three numbers, its turn and scale numbers.')
        parts.append({'kind': q['kind'], 'params': p, 'textures': t, 'uv': uv, 'at': at, 'rz': float(q.get('rz') or 0) % 360.0,
                      'scale': sc})
    d = r.get('dirt') or {}
    dirt = {'height': min(400.0, max(0.0, float(d.get('height', 60)))), 'strength': min(1.0, max(0.0, float(d.get('strength', 0))))}
    steps = list(r.get('steps') or [])
    if len(steps) > MAX_STEPS:
        raise KindError('A model keeps %d sculpting steps at most.' % MAX_STEPS)
    return {'parts': parts, 'dirt': dirt, 'steps': steps}


def _move_solid(solid, at, rz, sc):
    c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    pts = [(at[0] + sc * (c * x - s * y), at[1] + sc * (s * x + c * y), at[2] + sc * z) for x, y, z in nifmake.solid_points(solid)]
    return {'points': pts, 'material': solid.get('material', 'wood')}


def compose(recipe, normal_of=None, painted_for=None):
    """(shapes, solids, recipe in full form, boxes: each part's [x0, y0, z0, x1, y1, z1]). painted_for(part index,
    kind, slot, seed) -> the texture path a painted picture is kept at."""
    r = recipe_of(recipe)
    shapes, solids, boxes = [], [], []
    for n, q in enumerate(r['parts']):
        painted = {slot: painted_for(n, q['kind'], slot, int(q['params']['seed'])) if painted_for else 'textures\\painted.dds'
                   for slot, v in q['textures'].items() if v == PAINTED}
        sh, so, _p, t = make(q['kind'], q['params'], q['textures'], normal_of, painted)
        for slot, k in q['uv'].items():                     # (a texture drawn bigger (k > 1) or smaller)
            if t[slot] == PAINTED:
                continue
            for s in sh:
                if s['tex'] == t[slot]:
                    s['uv'] = [x / k for x in s['uv']]
        sh = [nifmake.moved(s, q['at'][0], q['at'][1], q['at'][2], q['rz'], q['scale']) for s in sh]
        P = [v for s in sh for v in s['p']]
        boxes.append([min(P[a::3]) for a in range(3)] + [max(P[a::3]) for a in range(3)])
        shapes += sh
        solids += [_move_solid(s, q['at'], q['rz'], q['scale']) for s in so]
    if r['steps']:
        shapes = sculpt(shapes, r['steps'])
    if r['dirt']['strength'] > 0:
        shapes = dirty(shapes, r['dirt']['height'], r['dirt']['strength'])
    return _join_by_look(shapes), solids, r, boxes


def dirty(shapes, height, strength, seed=11):
    """Each corner shaded towards dirt and damp the nearer it is to the model's foot (its lowest point), unevenly: the
    game multiplies a shape's picture by its corners' colours. Not on see-through shapes (leaves, petals)."""
    zs = [z for s in shapes for z in s['p'][2::3]]
    z0 = min(zs) if zs else 0.0
    out = []
    for s in shapes:
        if s.get('alpha'):
            out.append(s)
            continue
        P, C = s['p'], []
        for k in range(0, len(P), 3):
            x, y, z = P[k:k + 3]
            f = max(0.0, 1.0 - (z - z0) / max(height, 1.0)) if height > 0 else 0.0
            f *= 0.7 + 0.3 * noise2(seed, x / 90.0, y / 90.0 + z / 60.0)
            f = max(0.0, min(1.0, f * strength))
            C += [1 - f * (1 - DIRT[0]), 1 - f * (1 - DIRT[1]), 1 - f * (1 - DIRT[2]), 1.0]
        out.append(dict(s, c=C))
    return out


# ----- sculpting: steps kept with the recipe, done again whenever the model is made -----

BRUSHES = ('push', 'pull', 'smooth', 'noise', 'droop', 'flatten', 'grab')


def _falloff(d, r):
    if r <= 0:
        return 1.0 if d < 0.6 else 0.0
    if d >= r:
        return 0.0
    t = d / r
    return (1 - t * t) ** 2


class _Mesh:
    """Every shape's corners welded by position (seams move together), with each welded point's normal and
    neighbours, worked out again as the steps change it."""

    def __init__(self, shapes):
        self.shapes = [dict(s, p=list(s['p'])) for s in shapes]
        key = {}
        self.of = []                                    # (shape, corner) -> welded point
        self.members = []
        for si, s in enumerate(self.shapes):
            row = []
            P = s['p']
            for k in range(len(P) // 3):
                kk = (round(P[3 * k], 1), round(P[3 * k + 1], 1), round(P[3 * k + 2], 1))
                g = key.get(kk)
                if g is None:
                    g = key[kk] = len(self.members)
                    self.members.append([])
                self.members[g].append((si, k))
                row.append(g)
            self.of.append(row)
        self.pos = [list(self.shapes[m[0][0]]['p'][3 * m[0][1]:3 * m[0][1] + 3]) for m in self.members]
        self.near = [set() for _ in self.members]
        for si, s in enumerate(self.shapes):
            T, row = s['i'], self.of[si]
            for k in range(0, len(T), 3):
                a, b, c = row[T[k]], row[T[k + 1]], row[T[k + 2]]
                self.near[a].update((b, c))
                self.near[b].update((a, c))
                self.near[c].update((a, b))
        self.normals()

    def normals(self):
        acc = [[0.0, 0.0, 0.0] for _ in self.members]
        for si, s in enumerate(self.shapes):
            T, row = s['i'], self.of[si]
            for k in range(0, len(T), 3):
                a, b, c = row[T[k]], row[T[k + 1]], row[T[k + 2]]
                n = nifmake._cross(_sub(self.pos[b], self.pos[a]), _sub(self.pos[c], self.pos[a]))
                for g in (a, b, c):
                    for x in range(3):
                        acc[g][x] += n[x]
        self.nrm = [nifmake._unit(v) for v in acc]

    def within(self, c, r):
        r2 = (max(r, 0.6)) ** 2
        return [(g, math.sqrt(d2)) for g, p in enumerate(self.pos)
                for d2 in ((p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2,) if d2 < r2]

    def out(self):
        for g, m in enumerate(self.members):
            for si, k in m:
                self.shapes[si]['p'][3 * k:3 * k + 3] = self.pos[g]
        for s in self.shapes:
            s.pop('n', None)                            # (worked out again from the new shape)
        return self.shapes


def _num(v, lo, hi, what):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise KindError('A sculpting step\'s %s is a number.' % what)
    if not math.isfinite(v):
        raise KindError('A sculpting step\'s %s is a number.' % what)
    return min(hi, max(lo, v))


def _point(p):
    if not isinstance(p, (list, tuple)) or len(p) != 3:
        raise KindError('A sculpting step\'s points are [x, y, z].')
    return [_num(x, -1e5, 1e5, 'point') for x in p]


def sculpt(shapes, steps):
    """The shapes with the sculpting steps done on them in order. A step: {brush: push | pull | smooth | noise | droop |
    flatten, points: [[x, y, z], ...] (where the brush went, a stroke), radius, strength} or {brush: grab, points: [the
    corner picked], radius (0: that corner alone; more: its neighbourhood, softly), move: [dx, dy, dz]}. Strength: units
    a dab for push, pull, droop and noise; 0-1 for smooth and flatten."""
    m = _Mesh(shapes)
    for n, st in enumerate(steps):
        if not isinstance(st, dict) or st.get('brush') not in BRUSHES:
            raise KindError('Sculpting step %d: brush is one of %s.' % (n + 1, ', '.join(BRUSHES)))
        b = st['brush']
        pts = [_point(p) for p in (st.get('points') or [])][:200]
        if not pts:
            raise KindError('Sculpting step %d has no points.' % (n + 1))
        r = _num(st.get('radius', 40), 0, 2000, 'radius')
        if b == 'grab':
            mv = st.get('move') or [0, 0, 0]
            mv = [_num(x, -2000, 2000, 'move') for x in (list(mv) + [0, 0, 0])[:3]]
            hit = m.within(pts[0], r)
            for g, d in hit:
                w = _falloff(d, r)
                m.pos[g] = [m.pos[g][x] + mv[x] * w for x in range(3)]
            m.normals()
            continue
        s = _num(st.get('strength', 4), 0, 200, 'strength')
        for c in pts:
            hit = m.within(c, r)
            if not hit:
                continue
            # (only the surface the brush is on: not a thin wall's other face, which faces away; as sculpting tools
            # work on the front faces)
            ref = m.nrm[min(hit, key=lambda gd: gd[1])[0]]
            hit = [(g, d) for g, d in hit if sum(m.nrm[g][x] * ref[x] for x in range(3)) > 0.0]
            if b in ('push', 'pull', 'droop', 'noise'):
                sign = -1.0 if b == 'pull' else 1.0
                for g, d in hit:
                    w = _falloff(d, r)
                    if b == 'droop':
                        m.pos[g][2] -= s * w
                    else:
                        k = s * w * (sign if b != 'noise' else noise2(97 + n, m.pos[g][0] / max(r / 3, 4) + m.pos[g][2] / 50.0,
                                                                         m.pos[g][1] / max(r / 3, 4)))
                        m.pos[g] = [m.pos[g][x] + m.nrm[g][x] * k for x in range(3)]
            elif b == 'smooth':
                f = min(1.0, s)
                new = {}
                for g, d in hit:
                    nb = m.near[g]
                    if not nb:
                        continue
                    avg = [sum(m.pos[h][x] for h in nb) / len(nb) for x in range(3)]
                    w = _falloff(d, r) * f
                    new[g] = [m.pos[g][x] + (avg[x] - m.pos[g][x]) * w for x in range(3)]
                for g, p in new.items():
                    m.pos[g] = p
            elif b == 'flatten':
                f = min(1.0, s)
                ws = [(g, _falloff(d, r)) for g, d in hit]
                tot = sum(w for _g, w in ws) or 1.0
                cen = [sum(m.pos[g][x] * w for g, w in ws) / tot for x in range(3)]
                nn = nifmake._unit([sum(m.nrm[g][x] * w for g, w in ws) for x in range(3)])
                for g, w in ws:
                    dd = sum((m.pos[g][x] - cen[x]) * nn[x] for x in range(3))
                    m.pos[g] = [m.pos[g][x] - nn[x] * dd * w * f for x in range(3)]
            m.normals()
    return m.out()

"""Worldspaces of one's own made from a height map (a whole landmass: a height-map world from a Tamriel heightmap, 6 Dec 2026).

A world's ground lives in a file of its own beside the work (home/worlds/<id>.relief), not in the edits: a world of
~100 x 120 cells holds ~12 million heights, and FOLab's Waikiki taught that one huge file saved on every change costs
seconds an edit and fills the drive with backups. The edits keep only the file's id (on the place, kind 'world', key
'relief'), so Undo, recovery and work in progress stay small; a cell brushed by hand goes into the edits as before and
wins over the file. A file is never changed once made: a new import makes a new one.

The file: b'SFRL', a uint32 header length, the header (JSON: cols, rows (cells), x0, y0 (the south-west cell), water
(the sea's height, or null), made (where from)), then float32 heights of the (rows*32+1) x (cols*32+1) points, the
south row first, west to east: the points cells share are one point, so neighbours meet by construction. Heights are
on the 8-unit steps VHGT holds, and neighbours within 1,016 of each other (VHGT's largest step).

Standard library throughout; numpy and Pillow, when there, only make reading a very large picture fast."""
import array
import json
import math
import os
import struct
import time

import home

MAGIC = b'SFRL'
SIDE = 33
STEP = 32                       # (points a cell, edge to edge)
MAX_CELLS = 128                 # (the engine misbehaves past about 64 cells from a world's middle)
MAX_STEP = 1016.0               # (VHGT: 127 steps of 8 between neighbours)
_CACHE = {}


def folder():
    return os.path.join(home.HOME, 'worlds')


def path_of(rid):
    if not rid or any(ch in str(rid) for ch in '\\/:.'):
        raise ValueError('Not a height map world: %r' % rid)
    return os.path.join(folder(), '%s.relief' % rid)


class Relief:
    def __init__(self, head, heights):
        self.head = head
        self.cols, self.rows = int(head['cols']), int(head['rows'])
        self.x0, self.y0 = int(head['x0']), int(head['y0'])
        self.water = head.get('water')
        self.h = heights
        self.width = self.cols * STEP + 1

    @property
    def bounds(self):
        return [self.x0, self.y0, self.x0 + self.cols - 1, self.y0 + self.rows - 1]

    def cell(self, x, y):
        """The 33 x 33 heights of cell (x, y) (rows from the south, as land.decode gives), or None outside."""
        i, j = x - self.x0, y - self.y0
        if not (0 <= i < self.cols and 0 <= j < self.rows):
            return None
        out = []
        w = self.width
        for r in range(SIDE):
            at = (j * STEP + r) * w + i * STEP
            out.extend(self.h[at:at + SIDE])
        return [float(v) for v in out]

    def at(self, wx, wy, cell_size=4096.0):
        """The ground's height at a point of the world (between points: as the game, two triangles a square)."""
        px, py = (wx / cell_size - self.x0) * STEP, (wy / cell_size - self.y0) * STEP
        if not (0 <= px <= self.cols * STEP and 0 <= py <= self.rows * STEP):
            return None
        c, r = min(int(px), self.cols * STEP - 1), min(int(py), self.rows * STEP - 1)
        fx, fy = px - c, py - r
        w = self.width
        h00, h10 = self.h[r * w + c], self.h[r * w + c + 1]
        h01, h11 = self.h[(r + 1) * w + c], self.h[(r + 1) * w + c + 1]
        if fx + fy <= 1:
            return h00 + (h10 - h00) * fx + (h01 - h00) * fy
        return h11 + (h01 - h11) * (1 - fx) + (h10 - h11) * (1 - fy)


def write(rid, head, heights):
    """Write a relief file (heights: an array('f') or a sequence, south row first)."""
    os.makedirs(folder(), exist_ok=True)
    head = dict(head)
    want = (int(head['rows']) * STEP + 1) * (int(head['cols']) * STEP + 1)
    a = heights if isinstance(heights, array.array) and heights.typecode == 'f' else array.array('f', heights)
    if len(a) != want:
        raise ValueError('A height map world needs %d heights, not %d.' % (want, len(a)))
    hb = json.dumps(head).encode('utf-8')
    tmp = path_of(rid) + '.part'
    with open(tmp, 'wb') as f:
        f.write(MAGIC + struct.pack('<I', len(hb)) + hb)
        if struct.pack('=f', 1.0) != struct.pack('<f', 1.0):
            a = array.array('f', a)
            a.byteswap()
        a.tofile(f)
    home.replace(tmp, path_of(rid))
    _CACHE.pop(rid, None)
    return path_of(rid)


def load(rid):
    got = _CACHE.get(rid)
    if got is not None:
        return got
    p = path_of(rid)
    if not os.path.exists(p):
        raise ValueError('The height map of this world is missing (%s).' % p)
    with open(p, 'rb') as f:
        if f.read(4) != MAGIC:
            raise ValueError('%s is not a height map world.' % p)
        n = struct.unpack('<I', f.read(4))[0]
        head = json.loads(f.read(n).decode('utf-8'))
        a = array.array('f')
        count = (int(head['rows']) * STEP + 1) * (int(head['cols']) * STEP + 1)
        a.fromfile(f, count)
        if struct.pack('=f', 1.0) != struct.pack('<f', 1.0):
            a.byteswap()
    got = Relief(head, a)
    _CACHE[rid] = got
    return got


# ---------- a place's bounds and ground, whether it has a height map or not ----------

def bounds(pl):
    """[x0, y0, x1, y1] of a world of one's own (cells): a height map's, else size x size round the middle."""
    if pl.get('relief'):
        return load(pl['relief']).bounds
    n = int(pl['size'])
    x0 = -(n // 2)
    return [x0, x0, x0 + n - 1, x0 + n - 1]


def cells(pl):
    x0, y0, x1, y1 = bounds(pl)
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def inside(pl, x, y):
    x0, y0, x1, y1 = bounds(pl)
    return x0 <= x <= x1 and y0 <= y <= y1


def base_heights(pl, x, y):
    """A cell's heights before any hand edit: from the height map, else level at the world's height."""
    if pl.get('relief'):
        got = load(pl['relief']).cell(x, y)
        if got is not None:
            return got
    return [float(pl.get('height', 0.0))] * (SIDE * SIDE)


# ---------- making one from a picture ----------

def _read_picture(src):
    """(width, height, get(x, y) -> value 0..65535 as a float, numpy array or None)."""
    try:
        import numpy as np
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        im = Image.open(src)
        a = np.asarray(im)
        if a.ndim == 3:
            a = a[..., 0]
        if a.dtype == np.uint8:
            a = a.astype(np.float32) * 257.0
        return a.shape[1], a.shape[0], None, a.astype(np.float32)
    except ImportError:
        pass
    import pngio
    with open(src, 'rb') as f:
        w, h, vals, _text = pngio.read(f.read())
    try:
        # (numpy without Pillow, as Skyforge's own Windows Python has it: the PNG read here, the rest fast)
        import numpy as np
        a = (np.asarray(vals, dtype=np.float32) * 65535.0).reshape(h, w)
        return w, h, None, a
    except ImportError:
        pass
    return w, h, (lambda x, y: vals[y * w + x] * 65535.0), None


def make(rid, src, px_per_cell, crop=None, turn=0.0, sea=0.0, vscale=1.0, sea_z=0.0, depth=6000.0, made=None,
         progress=None, curve=None, detail=None, seed=0):
    """A relief file from a greyscale height picture (16-bit PNG best). crop: (left, top, right, bottom) in the picture's
    pixels (default all); px_per_cell: the picture's pixels a game cell; turn: degrees to turn the land clockwise (the
    picture's north to the game's); sea: the picture value at sea level; vscale: game units per picture unit; sea_z: the
    game height of the sea; depth: how far below the sea its floor may go; curve, detail, seed: see shape(). Returns
    the header."""
    W, H, get, A = _read_picture(src)
    floor = float(sea_z) - float(depth)
    l, t, r, b = crop or (0, 0, W, H)
    k = float(px_per_cell)
    if k <= 0:
        raise ValueError('px_per_cell must be over 0.')
    cols, rows = int(round((r - l) / k)), int(round((b - t) / k))
    if not (1 <= cols <= MAX_CELLS and 1 <= rows <= MAX_CELLS):
        raise ValueError('That makes a world %d x %d cells; the most is %d each way (the game misbehaves past about 64 '
                         'cells from a world\'s middle). Crop less, or use more pixels a cell.' % (cols, rows, MAX_CELLS))
    cx, cy = (l + r) / 2.0, (t + b) / 2.0
    a = math.radians(float(turn))
    ca, sa = math.cos(a), math.sin(a)
    n = k / STEP                                        # (picture pixels between two points)
    wpts, hpts = cols * STEP + 1, rows * STEP + 1
    out = array.array('f', bytes(4 * wpts * hpts))
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None and A is not None:
        jj, ii = np.mgrid[0:hpts, 0:wpts].astype(np.float32)
        dx, dy = (ii - (wpts - 1) / 2.0) * n, (jj - (hpts - 1) / 2.0) * n       # (east, north of the middle: row 0 is the south)
        # (turned clockwise: the game's point (dx, dy) comes from the picture turned back)
        sx = cx + dx * ca - dy * sa
        sy = cy - (dx * sa + dy * ca)
        x0f, y0f = np.clip(np.floor(sx), 0, W - 2).astype(np.int64), np.clip(np.floor(sy), 0, H - 2).astype(np.int64)
        fx, fy = np.clip(sx - x0f, 0, 1), np.clip(sy - y0f, 0, 1)
        v = (A[y0f, x0f] * (1 - fx) * (1 - fy) + A[y0f, x0f + 1] * fx * (1 - fy) +
             A[y0f + 1, x0f] * (1 - fx) * fy + A[y0f + 1, x0f + 1] * fx * fy)
        z = np.maximum(sea_z + (v - sea) * vscale, floor)
        out = array.array('f', z.astype(np.float32).ravel().tobytes())
    else:
        for j in range(hpts):
            for i in range(wpts):
                dx, dy = (i - (wpts - 1) / 2.0) * n, (j - (hpts - 1) / 2.0) * n
                sx, sy = cx + dx * ca - dy * sa, cy - (dx * sa + dy * ca)
                x0_, y0_ = min(max(int(sx), 0), W - 2), min(max(int(sy), 0), H - 2)
                fx, fy = min(max(sx - x0_, 0), 1), min(max(sy - y0_, 0), 1)
                v = (get(x0_, y0_) * (1 - fx) * (1 - fy) + get(x0_ + 1, y0_) * fx * (1 - fy) +
                     get(x0_, y0_ + 1) * (1 - fx) * fy + get(x0_ + 1, y0_ + 1) * fx * fy)
                out[j * wpts + i] = max(sea_z + (v - sea) * vscale, floor)
            if progress and j % 64 == 0:
                progress(j / hpts)
    if curve or detail:
        shape(out, wpts, hpts, sea_z, curve, detail, seed)
    settle(out, wpts, hpts)
    head = {'cols': cols, 'rows': rows, 'x0': -(cols // 2), 'y0': -(rows // 2), 'water': sea_z,
            'made': dict(made or {}, src=os.path.basename(src), crop=[l, t, r, b], px_per_cell=k, turn=turn, sea=sea,
                         vscale=vscale, sea_z=sea_z, curve=curve, detail=detail, seed=seed,
                         when=time.strftime('%Y-%m-%d %H:%M'))}
    write(rid, head, out)
    return head


def curve_at(curve, v):
    """A height (over the sea) through a curve [[in, out], ...] (rising; straight between points, the last slope
    carried on past the ends)."""
    pts = sorted((float(a), float(b)) for a, b in curve)
    if v <= pts[0][0]:
        if len(pts) > 1 and pts[1][0] > pts[0][0]:
            return pts[0][1] + (v - pts[0][0]) * (pts[1][1] - pts[0][1]) / (pts[1][0] - pts[0][0])
        return pts[0][1] + (v - pts[0][0])
    for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
        if v <= a1:
            return b0 + (v - a0) * (b1 - b0) / (a1 - a0) if a1 > a0 else b1
    if len(pts) > 1 and pts[-1][0] > pts[-2][0]:
        return pts[-1][1] + (v - pts[-1][0]) * (pts[-1][1] - pts[-2][1]) / (pts[-1][0] - pts[-2][0])
    return pts[-1][1] + (v - pts[-1][0])


def _band(z, d):
    """How much of a detail layer a height (over the sea) gets: 1 inside [from, to], fading to 0 over `fade`."""
    lo, hi, fade = float(d.get('from', -1e9)), float(d.get('to', 1e9)), max(1.0, float(d.get('fade', 500)))
    if z < lo:
        return max(0.0, 1 - (lo - z) / fade)
    if z > hi:
        return max(0.0, 1 - (z - hi) / fade)
    return 1.0


def shape(h, w, n, sea_z, curve=None, detail=None, seed=0):
    """A height map's land reshaped as the game's regions are: curve [[in, out], ...] (heights over the sea, game
    units) presses or lifts bands of height (a swamp's lowlands made wet flats, its hills kept); detail [{amps:
    {wavelength: amplitude}, from, to, fade}, ...] adds gradient noise at those wavelengths (Skyrim's regions' own
    roughness, landlearn's 'noise' amps) to the heights between from and to (over the sea, after the curve), fading
    outside. The sea floor (under sea_z - 200) is left alone."""
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None:
        a = np.frombuffer(h, dtype=np.float32).reshape(n, w).astype(np.float64) - sea_z
        if curve:
            pts = sorted((float(x), float(y)) for x, y in curve)
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            raw = a
            k = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]) if len(pts) > 1 and xs[-1] > xs[-2] else 1.0
            a = np.where(raw > xs[-1], ys[-1] + (raw - xs[-1]) * k, np.interp(raw, xs, ys))
            a = np.where(raw > xs[0], a, raw)            # (the sea floor under the curve's first point: as it was)
        if detail:
            base = a.copy()
            X = np.arange(w, dtype=np.float64) * 128.0
            BAND = 256                                  # (rows at a time: a ~100 x 120 cell world in small pieces)
            for j0 in range(0, n, BAND):
                j1 = min(n, j0 + BAND)
                Y = np.arange(j0, j1, dtype=np.float64)[:, None] * 128.0
                bb = base[j0:j1]
                for li, d in enumerate(detail):
                    lo, hi = float(d.get('from', -1e9)), float(d.get('to', 1e9))
                    fade = max(1.0, float(d.get('fade', 500)))
                    wgt = np.clip(1 - np.maximum(lo - bb, bb - hi) / fade, 0, 1)
                    wgt[bb < -200] = 0
                    if not wgt.any():
                        continue
                    XX, YY = X[None, :] + 0 * Y, Y + 0 * X[None, :]
                    if d.get('patchy'):             # (strength varied across the land: smooth mud here, hummocks there)
                        pw = float(d.get('patch_size') or 8192)
                        m = _np_noise(np, XX / pw, YY / pw, seed * 977 + li * 131 + 7)
                        wgt = wgt * np.clip(0.5 + m * float(d['patchy']), 0, 1)
                    for wl, amp in sorted((float(k), float(v)) for k, v in (d.get('amps') or {}).items()):
                        if amp:
                            nz = _np_noise(np, XX / wl, YY / wl, seed * 977 + li * 131 + int(wl))
                            if d.get('mounds'):     # (one-sided: flat ground with mounds, as Skyrim's marsh (skew +4))
                                nz = np.maximum(nz, 0) ** 1.5 * 2.2
                            a[j0:j1] += wgt * amp * nz
        h[:] = array.array('f', (a + sea_z).astype(np.float32).ravel().tobytes())
        return
    import landlearn
    noises = []
    for li, d in enumerate(detail or []):
        for wl, amp in (d.get('amps') or {}).items():
            noises.append((d, float(wl), float(amp), landlearn.Noise(seed * 977 + li * 131 + int(float(wl)), [1.0])))
    for j in range(n):
        for i in range(w):
            z = h[j * w + i] - sea_z
            if curve and z > sorted(curve)[0][0]:
                z = curve_at(curve, z)
            base = z
            if base >= -200:
                for d, wl, amp, nz in noises:
                    b = _band(base, d)
                    if b:
                        z += b * amp * nz.one(i * 128.0 / wl, j * 128.0 / wl)
            h[j * w + i] = z + sea_z


def _np_noise(np, x, y, seed):
    """Gradient (Perlin) noise over arrays of coordinates, about -1..1 (landlearn.Noise's, for whole grids at once)."""
    rng = np.random.RandomState(seed & 0x7FFFFFFF)
    perm = np.concatenate([rng.permutation(256)] * 2)
    ang = rng.uniform(0, 2 * np.pi, 256)
    gx, gy = np.cos(ang), np.sin(ang)
    x = x + rng.uniform(0, 256)
    y = y + rng.uniform(0, 256)
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    xf, yf = x - xi, y - yi
    xi &= 255
    yi &= 255
    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)

    def g(ix, iy, dx, dy):
        k = perm[perm[ix] + iy]
        return gx[k] * dx + gy[k] * dy
    n00 = g(xi, yi, xf, yf)
    n10 = g(xi + 1, yi, xf - 1, yf)
    n01 = g(xi, yi + 1, xf, yf - 1)
    n11 = g(xi + 1, yi + 1, xf - 1, yf - 1)
    x1 = n00 + (n10 - n00) * u
    x2 = n01 + (n11 - n01) * u
    return (x1 + (x2 - x1) * v) * 1.41


# ---------- ground textures, as the game's regions paint them ----------

TEX_MAGIC = b'SFRT'
TEX_KEEP = 8                    # (textures kept over the whole world: the commonest; a quarter shows at most 7)


def _tables(np, regions, drops=None, swap=None, swaps=None):
    """Each region's texture odds for every band (landlearn's tex: slope band x relief band x wet), as arrays
    [180, K] over the keys they use, with the land maker's fallbacks for thin bands (landgen.Painter)."""
    import landgen
    import landlearn as LL
    keys = []
    rows = []
    sl, rl = [0] + LL.SLOPES + [80], [-600] + LL.RELIEF + [600]
    for reg in regions:
        p = landgen.Painter(reg)
        t = {}
        for sb in range(len(LL.SLOPES) + 1):
            for rb in range(len(LL.RELIEF) + 1):
                for wb in range(3):
                    deg = (sl[sb] + sl[sb + 1]) / 2.0
                    rv = (rl[rb] + rl[rb + 1]) / 2.0
                    b = LL.tex_bin(deg, rv, wb)
                    odds = {}
                    for k, v in p.odds(deg, rv, wb).items():    # (a texture swapped for another, one dropped)
                        own = (swaps or [None] * len(regions))[len(rows)] or {}
                        k = own.get(k, (swap or {}).get(k, k))
                        if drops and k in drops[len(rows)]:
                            continue
                        odds[k] = odds.get(k, 0.0) + v
                    tot = sum(odds.values())
                    t[b] = {k: v / tot for k, v in odds.items()} if tot else {}
                    for k in t[b]:
                        if k not in keys:
                            keys.append(k)
        rows.append(t)
    nb = (len(LL.SLOPES) + 1) * (len(LL.RELIEF) + 1) * 3
    tabs = []
    for t in rows:
        a = np.zeros((nb, len(keys)), np.float32)
        for b, odds in t.items():
            for k, v in odds.items():
                a[b, keys.index(k)] = v
        tabs.append(a)
    return keys, tabs


def paint(rid, layers, seed=0, swap=None):
    """Textures for a height map world: layers [{region (landlearn's region dict), from, to, fade}, ...] by height
    over the sea, each painting as that region paints its ground (by slope, relief and wetness), mixed by height and
    varied in patches; a layer's drop_keys are textures it never uses (Skyrim's marsh is a frozen one: its snow and
    frozen grass dropped for a warm swamp), swap {key: key} replaces a texture everywhere (the game's by a plugin's own), a layer's swap_keys only in that layer
    (a mountain's snow made rock). Written beside the heights as <id>.tex: the TEX_KEEP commonest textures' share at every point
    (uint8). Needs numpy (a world of 12 million points)."""
    import numpy as np
    import landlearn as LL
    r = load(rid)
    w, n = r.width, r.rows * STEP + 1
    sea_z = float(r.water or 0.0)
    keys, tabs = _tables(np, [l['region'] for l in layers], [set(l.get('drop_keys') or ()) for l in layers], swap,
                         [l.get('swap_keys') for l in layers])
    H = np.frombuffer(r.h, dtype=np.float32).reshape(n, w)
    BAND = 192
    R = LL.REACH
    pad = np.pad(H, R + 1, mode='edge')
    X = np.arange(w, dtype=np.float64) * 128.0

    def band(j0, j1):
        P = pad[j0:j1 + 2 * R + 2, :].astype(np.float64)
        h = P[R + 1:-R - 1, R + 1:-R - 1]
        dx = (P[R + 1:-R - 1, R + 2:-R] - P[R + 1:-R - 1, R:-R - 2]) / 256.0
        dy = (P[R + 2:-R, R + 1:-R - 1] - P[R:-R - 2, R + 1:-R - 1]) / 256.0
        deg = np.degrees(np.arctan(np.hypot(dx, dy)))
        mean = sum(P[R + 1 + a:P.shape[0] - R - 1 + a, R + 1 + b:P.shape[1] - R - 1 + b]
                   for a in (-R, 0, R) for b in (-R, 0, R)) / 9.0
        rel = h - mean
        wet = np.where(h < sea_z, 0, np.where(h < sea_z + LL.SHORE, 1, 2))
        sb = np.searchsorted(np.array(LL.SLOPES, np.float64), deg, side='right')
        rb = np.searchsorted(np.array(LL.RELIEF, np.float64), rel, side='right')
        b = (sb * (len(LL.RELIEF) + 1) + rb) * 3 + wet
        over = h - sea_z
        fr = np.zeros(h.shape + (len(keys),), np.float32)
        wsum = np.zeros(h.shape, np.float32)
        for l, tab in zip(layers, tabs):
            lo, hi = float(l.get('from', -1e9)), float(l.get('to', 1e9))
            fade = max(1.0, float(l.get('fade', 500)))
            wl = np.clip(1 - np.maximum(lo - over, over - hi) / fade, 0, 1).astype(np.float32)
            fr += wl[..., None] * tab[b]
            wsum += wl
        fr /= np.maximum(wsum, 1e-6)[..., None]
        Y = np.arange(j0, j1, dtype=np.float64)[:, None] * 128.0
        for k in range(len(keys)):               # (patches, as the land maker's: a texture more here, less there)
            fr[..., k] *= np.exp(1.4 * _np_noise(np, X[None, :] / 900.0 + 0 * Y, Y / 900.0 + 0 * X[None, :],
                                                 seed * 31 + k * 7 + 3)) ** 2
        fr /= np.maximum(fr.sum(-1), 1e-6)[..., None]
        return fr
    acc = np.zeros(len(keys), np.float64)
    for j0 in range(0, n, BAND):                 # (first: which textures show most over the whole world)
        acc += band(j0, min(n, j0 + BAND)).reshape(-1, len(keys)).sum(0)
    keep = [int(i) for i in np.argsort(-acc)[:TEX_KEEP] if acc[i] > 0]
    q = np.zeros((len(keep), n, w), np.uint8)
    for j0 in range(0, n, BAND):                 # (then: those, at every point)
        j1 = min(n, j0 + BAND)
        fr = band(j0, j1)[..., keep]
        fr /= np.maximum(fr.sum(-1), 1e-6)[..., None]
        q[:, j0:j1, :] = np.round(fr * 255).astype(np.uint8).transpose(2, 0, 1)
    head = json.dumps({'keys': [keys[i] for i in keep], 'w': w, 'n': n}).encode('utf-8')
    p = path_of(rid)[:-len('.relief')] + '.tex'
    with open(p + '.part', 'wb') as f:
        f.write(TEX_MAGIC + struct.pack('<I', len(head)) + head)
        f.write(q.tobytes())
    home.replace(p + '.part', p)
    _TEX.pop(rid, None)
    return {'keys': [keys[i] for i in keep], 'shares': [round(float(acc[i] / acc.sum()), 3) for i in keep]}


_TEX = {}


def textures(rid):
    """(keys, raw bytes, w, n) of a world's texture file, or None when it has none."""
    got = _TEX.get(rid)
    if got is not None:
        return got or None
    p = path_of(rid)[:-len('.relief')] + '.tex'
    if not os.path.exists(p):
        _TEX[rid] = False
        return None
    with open(p, 'rb') as f:
        if f.read(4) != TEX_MAGIC:
            raise ValueError('%s is not a height map world\'s textures.' % p)
        k = struct.unpack('<I', f.read(4))[0]
        head = json.loads(f.read(k).decode('utf-8'))
        data = f.read()
    got = (head['keys'], data, head['w'], head['n'])
    _TEX[rid] = got
    return got


def quarters(pl, x, y, tex_of):
    """A cell's four quarters (land.decode's form: base + layers) painted from the world's texture file, or None."""
    rid = pl.get('relief')
    t = textures(rid) if rid else None
    if not t:
        return None
    import landgen
    keys, data, w, n = t
    r = load(rid)
    i0, j0 = (x - r.x0) * STEP, (y - r.y0) * STEP
    plane = w * n
    out = []
    for qd in range(4):
        qi, qj = i0 + (qd & 1) * 16, j0 + (qd >> 1) * 16
        fr = {}
        for ki, key in enumerate(keys):
            vals = []
            base = ki * plane
            for rr in range(17):
                at = base + (qj + rr) * w + qi
                vals.extend(v / 255.0 for v in data[at:at + 17])
            if sum(vals) > 0.5:
                fr[key] = vals
        out.append(landgen.compose(_as_the_game(fr) or {keys[0]: [1.0] * 289}, tex_of))
    return out


PER_POINT = 2                   # (the game's quarters: 2.4 layers, a layer painted on 63 of 289 points (Tamriel's
PER_QUARTER = 4                 # median); every texture a little everywhere made LAND 4x the game's, 25 KB a cell)
FAINT = 0.12


def _as_the_game(fr):
    """Point shares thinned as the game paints: at each point its PER_POINT strongest textures (fainter than FAINT
    left out), at most PER_QUARTER textures a quarter (the most shown), shares made whole again."""
    if not fr:
        return fr
    keys = sorted(fr, key=lambda k: -sum(fr[k]))[:PER_QUARTER]
    out = {k: [0.0] * 289 for k in keys}
    for i in range(289):
        top = sorted(((fr[k][i], k) for k in keys), reverse=True)[:PER_POINT]
        top = [(v, k) for v, k in top if v >= FAINT] or top[:1]
        s = sum(v for v, _k in top) or 1.0
        for v, k in top:
            out[k][i] = v / s
    return {k: v for k, v in out.items() if sum(v) > 0.5}


def settle(h, w, n):
    """Heights onto 8-unit steps, neighbours along rows and columns within MAX_STEP (VHGT stores whole steps between
    neighbours, at most 127 of 8): what the game can hold exactly, so cells written from it meet."""
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None:
        a = np.frombuffer(h, dtype=np.float32).reshape(n, w).copy()
        a = np.round(a / 8.0) * 8.0
        for _round in range(4):
            before = a.copy()
            for i in range(1, w):
                a[:, i] = np.clip(a[:, i], a[:, i - 1] - MAX_STEP, a[:, i - 1] + MAX_STEP)
            for j in range(1, n):
                a[j] = np.clip(a[j], a[j - 1] - MAX_STEP, a[j - 1] + MAX_STEP)
            if np.array_equal(a, before):
                break
        h[:] = array.array('f', a.astype(np.float32).ravel().tobytes())
        return
    for i in range(len(h)):
        h[i] = round(h[i] / 8.0) * 8.0
    for _round in range(4):
        changed = False
        for j in range(n):
            row = j * w
            for i in range(1, w):
                d = h[row + i] - h[row + i - 1]
                if d > MAX_STEP:
                    h[row + i] = h[row + i - 1] + MAX_STEP
                    changed = True
                elif d < -MAX_STEP:
                    h[row + i] = h[row + i - 1] - MAX_STEP
                    changed = True
        for j in range(1, n):
            for i in range(w):
                d = h[j * w + i] - h[(j - 1) * w + i]
                if d > MAX_STEP:
                    h[j * w + i] = h[(j - 1) * w + i] + MAX_STEP
                    changed = True
                elif d < -MAX_STEP:
                    h[j * w + i] = h[(j - 1) * w + i] - MAX_STEP
                    changed = True
        if not changed:
            break

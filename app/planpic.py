"""A plan of a place seen from above, as a PNG, for coding agents to look at what they built (and to show the user a
plan before building), as FOLab's sessions drew top-down plans and sheets of every set piece before and after building
Waikiki. An agent that moved a barrow's way in into a hill (4 Dec 2026) only found out from the owner's screenshot.

North up. Outside: the ground shaded by height and slope, water blue. Things as their bounds turned as placed, filled
by kind; what the plugin added or moved outlined in cyan; doors that lead somewhere red with a tick showing the way they
face; people magenta dots. Inside, things whose bottom is above `below` (ceilings, roofs) are left out so the floor shows.
"""
import base64
import math
import os
import struct
import time
import zlib

import home

COLOURS = {
    'build': (150, 128, 104), 'tree': (54, 120, 58), 'plant': (98, 150, 70), 'rock': (120, 120, 116),
    'road': (196, 172, 120), 'furn': (222, 140, 50), 'cont': (226, 200, 60), 'door': (220, 40, 40),
    'light': (255, 236, 140), 'item': (90, 170, 210), 'actor': (220, 60, 220), 'other': (170, 160, 150),
}
MINE = (0, 230, 255)
WATER = (60, 100, 170)
LEGEND = {'build': 'buildings, walls, floors', 'tree': 'trees', 'plant': 'plants', 'rock': 'rocks', 'road': 'roads and paths',
          'furn': 'furniture (FURN)', 'cont': 'containers', 'door': 'doors (a tick shows the way a load door faces)',
          'light': 'lights', 'item': 'items', 'actor': 'people and creatures (dots)', 'other': 'anything else',
          'mine': 'cyan outline: added or changed by the plugin (unsaved or saved)', 'water': 'blue: water over the ground'}


def _kind(t):
    ty = t.get('type')
    low = str(t.get('base') or '').lower()
    model = str(t.get('model') or '').lower()
    if ty in ('NPC_', 'ACHR', 'CREA', 'LVLN') or t.get('actor'):
        return 'actor'
    if ty == 'DOOR':
        return 'door'
    if ty == 'TREE':
        return 'tree'
    if ty in ('FLOR', 'GRAS'):
        return 'plant'
    if ty == 'FURN':
        return 'furn'
    if ty == 'CONT':
        return 'cont'
    if ty == 'LIGH':
        return 'light'
    if ty in ('MISC', 'WEAP', 'ARMO', 'BOOK', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL', 'APPA'):
        return 'item'
    if 'road' in low or 'path' in low:
        return 'road'
    if 'rock' in low or 'boulder' in low or 'rock' in model:
        return 'rock'
    if 'plants' in model or 'shrub' in low or 'bush' in low or 'fern' in low:
        return 'plant'
    if 'tree' in low or 'trees' in model:
        return 'tree'
    if ty in ('STAT', 'MSTT', 'SCOL'):
        return 'build'
    return 'other'


def _obnd(srv, t):
    try:
        b = srv.GD.fields(srv._base_fid(t['bkey'])).get('OBND')
    except (KeyError, ValueError, TypeError, AttributeError):
        return None
    if not b or len(b) != 12:
        return None
    v = struct.unpack('<6h', b)
    return v if (v[3] - v[0]) > 0 and (v[4] - v[1]) > 0 else None


def png_rgb(w, h, px):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += px[y * w * 3:(y + 1) * w * 3]

    def chunk(tag, d):
        return struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b''))


class Canvas:
    def __init__(self, n, x0, y0, span):
        self.n, self.x0, self.y0, self.span = n, x0, y0, span
        self.k = n / span
        self.px = bytearray(b'\x28\x28\x2c' * n * n)

    def to_px(self, x, y):
        return (x - self.x0) * self.k, (self.y0 + self.span - y) * self.k        # (north up)

    def put(self, i, j, c, a=1.0):
        if 0 <= i < self.n and 0 <= j < self.n:
            o = (j * self.n + i) * 3
            if a >= 1:
                self.px[o:o + 3] = bytes(c)
            else:
                for q in range(3):
                    self.px[o + q] = int(self.px[o + q] * (1 - a) + c[q] * a)

    def poly(self, pts, fill=None, line=None, a=1.0):
        """A convex polygon in game units."""
        p = [self.to_px(x, y) for x, y in pts]
        x1, x2 = max(0, int(min(q[0] for q in p))), min(self.n - 1, int(max(q[0] for q in p)) + 1)
        y1, y2 = max(0, int(min(q[1] for q in p))), min(self.n - 1, int(max(q[1] for q in p)) + 1)
        if fill is not None and x2 >= x1 and y2 >= y1:
            m = len(p)
            for j in range(y1, y2 + 1):
                for i in range(x1, x2 + 1):
                    cx, cy = i + 0.5, j + 0.5
                    s = 0
                    for e in range(m):
                        ax, ay = p[e]
                        bx, by = p[(e + 1) % m]
                        c = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                        if c != 0:
                            if s == 0:
                                s = 1 if c > 0 else -1
                            elif (c > 0) != (s > 0):
                                break
                    else:
                        self.put(i, j, fill, a)
        if line is not None:
            for e in range(len(p)):
                self.line(p[e], p[(e + 1) % len(p)], line)

    def line(self, a, b, c):
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
        for s in range(n + 1):
            t = s / n
            self.put(int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), c)

    def dot(self, x, y, r, c):
        i, j = self.to_px(x, y)
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if di * di + dj * dj <= r * r:
                    self.put(int(i) + di, int(j) + dj, c)


def _corners(box, p, s):
    x1, y1, _z1, x2, y2, _z2 = (v * s for v in box)
    c, sn = math.cos(p[5]), math.sin(p[5])
    return [(p[0] + lx * c + ly * sn, p[1] - lx * sn + ly * c) for lx, ly in ((x1, y1), (x2, y1), (x2, y2), (x1, y2))]


def picture(srv, place, x=None, y=None, radius=None, size=480, below=None, save=True):
    """{png (bytes), text: what's drawn, corners, scale, legend, counts, file}. place: an interior or outdoor cell key
    (or '+C…' of the plugin's own)."""
    import navgame
    gd = srv.GD
    size = max(128, min(1024, int(size or 480)))
    outside = False
    world = None
    if str(place).startswith('+C') and '|' in str(place):
        world, outside = str(place).split('|')[0], True
    elif not str(place).startswith('+C'):
        fid = gd.from_key(place)
        if fid in gd.ext_cells:
            world, outside = gd.key(gd.ext_cells[fid]), True
    land = {}
    water = {}
    if outside:
        cs = gd.CELL_SIZE
        if x is None or y is None:
            if str(place).startswith('+C'):
                gx, gy = (int(v) for v in str(place).split('|')[1].split(','))
            else:
                gx, gy = gd.cell_grid(gd.from_key(place))
            x, y = (gx + 0.5) * cs, (gy + 0.5) * cs
        radius = float(radius or cs / 2)
        x0, y0, span = x - radius, y - radius, 2 * radius
        xs = range(int(math.floor(x0 / cs)), int(math.floor((x0 + span) / cs)) + 1)
        ys = range(int(math.floor(y0 / cs)), int(math.floor((y0 + span) / cs)) + 1)
        cells = srv.world_cells(world, [(cx, cy) for cy in ys for cx in xs], things=True)
        things = []
        for c in cells:
            if c.get('land'):
                land[(c['x'], c['y'])] = c['land']['h']
            water[(c['x'], c['y'])] = c.get('water')
            things += c.get('things') or []
    else:
        things = srv.cell(place)['things']
        pts = [t['p'] for t in things if t.get('p')]
        if not pts:
            raise ValueError('%s has nothing in it to draw.' % place)
        if x is None or y is None:
            x = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
            y = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        if radius is None:
            radius = max(max(abs(p[0] - x) for p in pts), max(abs(p[1] - y) for p in pts)) + 200
        radius = float(radius)
        x0, y0, span = x - radius, y - radius, 2 * radius
        if below is None:
            zs = sorted(p[2] for p in pts)
            below = zs[len(zs) // 4] + 250                    # (the lower floor and its walls, not the ceilings)
    cv = Canvas(size, x0, y0, span)
    if outside:
        cs = gd.CELL_SIZE
        hs = {}
        step = span / size
        for j in range(size):
            wy = y0 + span - (j + 0.5) * step
            for i in range(size):
                wx = x0 + (i + 0.5) * step
                cx, cy = int(math.floor(wx / cs)), int(math.floor(wy / cs))
                h = land.get((cx, cy))
                if h is None:
                    continue
                hs[(i, j)] = navgame.ground_at(h, cx * cs, cy * cs, wx, wy, cs)
        if hs:
            lo, hi = min(hs.values()), max(hs.values())
            for (i, j), z in hs.items():
                zx = hs.get((i + 1, j), z) - z
                zy = hs.get((i, j - 1), z) - z
                shade = max(0.35, min(1.0, 0.75 - (zx + zy) / (step * 2.5)))         # (light from the north-west)
                t = (z - lo) / (hi - lo) if hi > lo else 0.5
                base = (int(70 + 70 * t), int(86 + 60 * t), int(60 + 40 * t))
                wl = water.get((int(math.floor((x0 + (i + 0.5) * step) / cs)), int(math.floor((y0 + span - (j + 0.5) * step) / cs))))
                if wl is not None and z < wl:
                    base = WATER
                    shade = 1.0
                cv.put(i, j, tuple(int(v * shade) for v in base))
    counts = {}
    order = {'road': 0, 'build': 1, 'rock': 2, 'plant': 3, 'tree': 4, 'other': 5, 'furn': 6, 'cont': 7, 'item': 8,
             'light': 9, 'door': 10, 'actor': 11}
    rows = []
    for t in things:
        p = t.get('p')
        if not p or t.get('state') == 'removed' or t.get('marker'):
            continue
        if abs(p[0] - x) > radius + 2000 or abs(p[1] - y) > radius + 2000:
            continue
        box = _obnd(srv, t)
        sc = float(t.get('s') or 1)
        if below is not None and box and p[2] + box[2] * sc > below:
            continue
        k = _kind(t)
        mine = str(t.get('key', '')).startswith('+') or bool(t.get('mine')) or bool(t.get('state'))
        rows.append((order.get(k, 5), (p[2] + box[5] * sc) if box else p[2], t, box, sc, k, mine))
    rows.sort(key=lambda r: (r[0], r[1]))
    doors = []
    for _o, _top, t, box, sc, k, mine in rows:
        p = t['p']
        counts[k] = counts.get(k, 0) + 1
        col = COLOURS[k]
        if k == 'actor' or not box:
            cv.dot(p[0], p[1], 3 if k == 'actor' else 1, MINE if mine else col)
            continue
        w, d = (box[3] - box[0]) * sc, (box[4] - box[1]) * sc
        if k == 'tree':                         # (a tree's bounds are its whole crown: drawn as a smaller crown)
            cv.dot(p[0], p[1], max(1, int(min(w, d) * 0.22 * cv.k)), MINE if mine else col)
            continue
        if min(w, d) > 2500:
            continue                            # (a piece of ground or a cliff the size of the place: hides the rest)
        corners = _corners(box, p, sc)
        a = 0.55 if k == 'plant' else 0.9
        cv.poly(corners, fill=col, line=MINE if mine else tuple(max(0, v - 50) for v in col), a=a)
        if k == 'door' and t.get('door'):
            doors.append(t)
    for t in doors:
        p = t['p']
        try:
            h = p[5] + srv.door_front(t.get('bkey'))
        except Exception:
            h = p[5]
        a = cv.to_px(p[0], p[1])
        b = cv.to_px(p[0] + 160 * math.sin(h), p[1] + 160 * math.cos(h))
        cv.line(a, b, (255, 255, 255))
        cv.dot(p[0], p[1], 3, COLOURS['door'])
    # (a scale bar: 512 units (a small house) in the bottom left)
    bar = 512 * cv.k
    for d in range(3):
        cv.line((10, size - 12 + d), (10 + bar, size - 12 + d), (255, 255, 255))
    data = png_rgb(size, size, cv.px)
    path = None
    if save:
        folder = os.path.join(home.HOME, 'pictures')
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, 'plan %s %s.png' % (str(place).replace('|', ' ').replace(':', ' ').replace('+', ''),
                                                        time.strftime('%Y-%m-%d %H%M%S')))
        with open(path, 'wb') as f:
            f.write(data)
    return {'png': data, 'place': place, 'outside': outside,
            'corners': {'west': round(x0), 'east': round(x0 + span), 'south': round(y0), 'north': round(y0 + span)},
            'units_per_pixel': round(span / size, 2), 'scale_bar': '512 units, bottom left',
            'left_out_above': None if below is None else round(below),
            'counts': counts, 'legend': {k: LEGEND[k] for k in list(counts) + ['mine'] + (['water'] if outside else [])},
            'file': path}


def as_image(got):
    """The picture for an agent: the PNG as base64 (mcpserver sends it as an image) beside its description."""
    out = dict(got)
    out['_image'] = base64.b64encode(out.pop('png')).decode('ascii')
    return out

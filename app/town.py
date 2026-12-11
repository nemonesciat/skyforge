"""New town: a settlement laid out the way the game's own are (townlearn.py measures them: Riverwood, Dragon Bridge,
Ivarstead, Rorikstead, Karthwasten, Shor's Stone, Kynesgrove, Dawnstar, Falkreath, Morthal…).

The street comes first: a main road along the flattest line through the middle (a slight bend, as the game's), a
side road in a bigger town. Buildings of one kit stand along it with their doors to the road (the door at the
learnt place in the building's frame, the building's front its -y), the door the measured setback from the street's
edge, the next building at the measured spacing (the town's centre-to-centre distance, scaled by Density), never
nearer than the measured gap between boxes; an inn (and a smithy) first, nearest the middle. Each building takes
one of its own yards from the game (what stood round that model there: woodpiles, barrels, fences, chimney smoke,
benches), dropped where it would land on the road or in another building; then the street things the kit's towns
have (rate a building, at their distance from the road). Fences: as the yards have them, none, or a low wall round
the town with gaps where the roads leave it.

The ground: each building's pad is levelled to the ground in front of its door (MWWS's lesson: "entrances level to
the road"), feathered back into the land round it; a pad too steep for that is not used. Streets are painted with
the street texture of the kit's towns. Things are seated by their foot (landgen.seat), checked for floating and
buried (landgen.feet) like Land's; trees, plants and rocks of the land where buildings, yards and streets go are
taken away. Everything is worked out here from the area (landserve._area's shape); the server lays it on as one
Undo."""
import math
import random
import re

import landgen

SIZES = {'hamlet': 3, 'village': 6, 'town': 10}
DENSITY = {'spread': 1.3, 'normal': 1.0, 'close': 0.8}
CLUTTER = {'none': 0.0, 'some': 0.6, 'normal': 1.0, 'lots': 1.5}
PAD = 96.0                  # (levelled round a building's box)
FEATHER = 512.0             # (then blended back into the ground over this)
STEEP = 360.0               # (a pad that would move the ground more than this is too steep: not used)
MIN_GAP = 200.0             # (plans never nearer than this)
NEAR = 0.7                  # (centres never nearer than this share of the measured spacing)
FRONT = 100.0               # (you arrive this far in front of a door)
WATER_CLEAR = 40.0
MAX_DRAWN = 40              # (buildings along drawn streets at most)
STREET_SKIP = re.compile(r'water|cliff|lever|sawmill|lumbermill|resource|gravestone|tent|bedroll|dock|mooring|'
                         r'banner|civilwar|confiscated|ingot|fx|lod|marker|soldier|pickaxe|shovel|axe|road', re.I)
FENCE = re.compile(r'fence', re.I)
# (yard and street pieces shaped round the game's own ground there, or that belong to a place of their own: steps and
# stairs climbing a slope, platforms and retaining walls, graves of a graveyard, rocks and cliffs. Laid on new ground
# they stood alone on a hill or lay scattered over a field: a tester's town, 6 Dec 2026)
LOOSE = re.compile(r'stair|step|platform|foundation|retain|ramp|grave|tomb|coffin|burial|rock(?!ing)|cliff|'
                   r'boulder|ruin|scaffold|bridge|dock', re.I)
SLOPE = 128.0               # (levelled ground: never steeper between neighbours (128 apart) than the land or 45 degrees)
WALL_PIECE = re.compile(r'^stonewall0\d', re.I)


def _world(lx, ly, rz):
    """A thing's own offset as a world offset, the thing turned rz (clockwise, as the game turns)."""
    return lx * math.cos(rz) + ly * math.sin(rz), -lx * math.sin(rz) + ly * math.cos(rz)


def _local(dx, dy, rz):
    return dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)


def _med(v, default=None):
    v = sorted(x for x in v if x is not None)
    return v[len(v) // 2] if v else default


# ---------- what's learnt, by kit ----------

def kits(learnt, have=lambda k: True):
    """[{id, label, models, towns, inn, smith}] of the kits that can build a town: at least three buildings with a
    door, an inn among them or not, the game's towns built from it."""
    by = {}
    for key, m in learnt['models'].items():
        if not usable(m) or not have(key):
            continue
        by.setdefault(m['kit'], []).append((key, m))
    out = []
    for kit, ms in by.items():
        own = any(m.get('own') for _k, m in ms)
        if len(ms) < (1 if own else 3):
            continue
        towns = sorted({t for _k, m in ms for t in m['towns']})
        out.append({'id': kit, 'label': ms[0][1].get('kit_label') or kit_label(kit), 'models': len(ms), 'towns': towns[:6],
                    'own': own,
                    'inn': any(role_of(m) == 'inn' for _k, m in ms),
                    'smith': any(role_of(m) == 'smith' for _k, m in ms),
                    'snow': any('snow' in m['edid'].lower() for _k, m in ms)})
    out.sort(key=lambda k: -k['models'])
    return out


def kit_label(kit):
    return {'farmhouse': 'Farmhouse', 'riften': 'Riften', 'whiterun': 'Whiterun', 'solitude': 'Solitude',
            'windhelm': 'Windhelm', 'markarth': 'Markarth'}.get(kit, kit.capitalize())


def usable(m):
    """A building model a town can use: a door where the game has it, a box of house size, not a gate, a bridge or
    a distant-land piece."""
    if not m.get('door') or not m.get('obnd'):
        return False
    if m.get('own'):
        return True             # (a kit of one's own: its file says what its buildings are; townkit.py)
    e = m['edid'].lower()
    if any(w in e for w in ('lod', 'gate', 'bridge', 'wall', 'tower', 'glow', 'terrain', 'orphanage', 'playerhouse')):
        return False
    ob = m['obnd']
    w, d = ob[3] - ob[0], ob[4] - ob[1]
    return 300 <= w <= 3000 and 300 <= d <= 3000 and abs(m['door'][0]) < w and abs(m['door'][1]) < d + 200


def role_of(m):
    """inn | smith | store | house, from the kinds of the game's interiors behind it and its editor ID (a kit of one's
    own says it)."""
    if m.get('role'):
        return m['role']
    e = m['edid'].lower()
    k = ' '.join(m.get('kinds') or {})
    if 'Inn' in k or 'inn' in e:
        return 'inn'
    if 'smith' in e:
        return 'smith'
    if 'longhouse' in e or 'Castle' in k:
        return 'hall'
    if 'Store' in k:
        return 'store'
    return 'house'


def figures(learnt, kit):
    """The kit's towns measured: centre spacing, gap between boxes, the door's setback, the street's width, the
    street texture (medians over its towns that have more than one building)."""
    ts = [t for t in learnt['towns'] if t['kit'] == kit and t['buildings'] >= 2]
    if not ts:
        ts = [t for t in learnt['towns'] if t['buildings'] >= 2 and not t['city']]
    tex = {}
    for t in learnt['towns']:
        if t['kit'] == kit:
            for k, n in (t.get('road_tex') or {}).items():
                tex[k] = tex.get(k, 0) + n
    return {'spacing': _med([t['centre_gap'] for t in ts], 1800.0), 'gap': max(MIN_GAP, _med([t['box_gap'] for t in ts], 400.0)),
            'setback': _med([t['setback'] for t in ts], 90.0), 'width': min(512.0, _med([t['road_width'] for t in ts], 384.0)),
            'road_tex': sorted(tex, key=lambda k: -tex[k]), 'towns': [t['name'] for t in ts],
            'per_town': _med([t['buildings'] for t in ts], 5)}


# ---------- geometry ----------

class Road:
    """A polyline street with its half width."""

    def __init__(self, pts, hw):
        self.pts = pts
        self.hw = hw
        self.lens = [0.0]
        for a, b in zip(pts, pts[1:]):
            self.lens.append(self.lens[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    @property
    def length(self):
        return self.lens[-1]

    def at(self, s):
        """(x, y, tx, ty): the point s along it and its direction."""
        s = max(0.0, min(self.length, s))
        for k in range(len(self.pts) - 1):
            if s <= self.lens[k + 1] or k == len(self.pts) - 2:
                a, b = self.pts[k], self.pts[k + 1]
                L = (self.lens[k + 1] - self.lens[k]) or 1.0
                t = (s - self.lens[k]) / L
                return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / L, (b[1] - a[1]) / L
        return self.pts[0][0], self.pts[0][1], 1.0, 0.0

    def dist(self, x, y):
        best = 1e18
        for a, b in zip(self.pts, self.pts[1:]):
            best = min(best, landgen._seg_dist(x, y, a[0], a[1], b[0], b[1])[0])
        return best


class Box:
    """A turned rectangle (a building's OBND, or a thing's) in plan."""

    def __init__(self, ob, x, y, rz, s=1.0, pad=0.0):
        self.x, self.y, self.rz = x, y, rz
        self.x0, self.y0 = ob[0] * s - pad, ob[1] * s - pad
        self.x1, self.y1 = ob[3] * s + pad, ob[4] * s + pad

    def corners(self):
        return [(self.x + wx, self.y + wy) for wx, wy in
                (_world(a, b, self.rz) for a, b in ((self.x0, self.y0), (self.x1, self.y0), (self.x1, self.y1), (self.x0, self.y1)))]

    def inside(self, x, y, pad=0.0):
        lx, ly = _local(x - self.x, y - self.y, self.rz)
        return self.x0 - pad <= lx <= self.x1 + pad and self.y0 - pad <= ly <= self.y1 + pad

    def dist(self, x, y):
        """How far a point is outside the box (0 inside)."""
        lx, ly = _local(x - self.x, y - self.y, self.rz)
        dx = max(self.x0 - lx, 0.0, lx - self.x1)
        dy = max(self.y0 - ly, 0.0, ly - self.y1)
        return math.hypot(dx, dy)

    def overlaps(self, o, pad=0.0):
        """Separating axes over both boxes' edges."""
        A, B = self.corners(), o.corners()
        for poly in (A, B):
            for k in range(4):
                ax, ay = poly[k]
                bx, by = poly[(k + 1) % 4]
                nx, ny = -(by - ay), bx - ax
                ln = math.hypot(nx, ny) or 1.0
                nx, ny = nx / ln, ny / ln
                pa = [px * nx + py * ny for px, py in A]
                pb = [px * nx + py * ny for px, py in B]
                if max(pa) + pad < min(pb) or max(pb) + pad < min(pa):
                    return False
        return True

    def touches_road(self, road, pad=0.0):
        for x, y in self.corners() + [(self.x, self.y)]:
            if road.dist(x, y) < road.hw + pad:
                return True
        # (a road passing through between corners)
        for k in range(0, int(road.length) + 1, 128):
            px, py, _tx, _ty = road.at(k)
            if self.inside(px, py, road.hw + pad):
                return True
        return False


class Foot:
    """A building's real plan placed: its model's squares (64 across) near its foot, as it stands, filed by grid
    square for distances (a farmhouse's box takes in its porch steps and the yard inside its L; this doesn't)."""
    CELL = 128.0

    def __init__(self, pts, x, y, rz):
        self.x, self.y, self.rz = x, y, rz
        self.pts = []
        self.grid = {}
        for lx, ly in pts:
            wx, wy = _world(lx, ly, rz)
            p = (x + wx, y + wy)
            self.pts.append(p)
            self.grid.setdefault((int(p[0] // self.CELL), int(p[1] // self.CELL)), []).append(p)

    def dist(self, x, y, reach=2048.0):
        """How far a point is from the plan (0 on it; squares are 64 across)."""
        gx, gy = int(x // self.CELL), int(y // self.CELL)
        best = None
        for r in range(int(reach // self.CELL) + 2):
            for i in range(gx - r, gx + r + 1):
                for j in range(gy - r, gy + r + 1):
                    if max(abs(i - gx), abs(j - gy)) != r:
                        continue
                    for px, py in self.grid.get((i, j), ()):
                        d = math.hypot(px - x, py - y)
                        if best is None or d < best:
                            best = d
            if best is not None and best <= r * self.CELL:
                break
        return max(0.0, best - 32.0) if best is not None else 1e9

    def corners(self):
        return _hull(self.pts)


# ---------- the plan ----------

class Town:
    def __init__(self, learnt, area, opts, obnd_of, shape_of, have, type_of, edid_of, plan_of=None):
        self.plan_of = plan_of or (lambda k: None)
        self.L = learnt
        self.area = area
        self.o = opts
        self.obnd_of, self.shape_of, self.have, self.type_of, self.edid_of = obnd_of, shape_of, have, type_of, edid_of
        self.rng = random.Random(int(opts.get('seed', 0)) * 7919 + 13)
        self.kit = opts['kit']
        self.F = figures(learnt, self.kit)
        self.G = landgen.grid_of(area)
        self.E = self.G.copy()              # (the ground as it was)
        self.water = area.get('water')
        self.cx, self.cy = float(opts['at'][0]), float(opts['at'][1])
        self.buildings, self.items, self.roads = [], [], []
        self.boxes = []                     # (what's taken: building boxes)
        self.spots = []                     # (x, y, r) of things placed
        self.report = {}
        self.why = {}
        self._feet = {}
        self._fractions = {}
        self._road_boxes = None

    # ----- streets -----

    def _flattest(self, length):
        """The direction through the middle along which the ground changes least (every 15 degrees)."""
        best = None
        for k in range(12):
            a = k * math.pi / 12
            hs = [self.G.at(self.cx + math.cos(a) * s, self.cy + math.sin(a) * s) for s in
                  [length * (i / 8.0 - 0.5) for i in range(9)]]
            rough = sum(abs(hs[i + 1] - hs[i]) for i in range(8))
            if best is None or rough < best[0]:
                best = (rough, a)
        return best[1] + self.rng.uniform(-0.12, 0.12)

    def _road(self, x, y, a, length, hw, bend):
        """A road from (x, y) along a for length, bending gently."""
        n = max(2, int(length // 1024) + 1)
        nx, ny = -math.sin(a), math.cos(a)
        ph = self.rng.uniform(0, math.pi)
        pts = []
        for i in range(n + 1):
            s = length * i / n
            off = bend * math.sin(ph + math.pi * i / n) if 0 < i < n else 0.0
            pts.append((x + math.cos(a) * s + nx * off, y + math.sin(a) * s + ny * off))
        return Road(pts, hw)

    def lay_streets(self, n):
        sp = self.F['spacing'] * DENSITY.get(self.o.get('density', 'normal'), 1.0)
        if self.o.get('streets'):
            self.roads = self.drawn_streets(self.o['streets'])
            self.spacing = sp
            return
        per_side = max(1, int(math.ceil(n / 2.0)))
        length = max(2048.0, per_side * sp * 0.85 + sp * 0.8)
        hw = self.F['width'] / 2.0
        a = self._flattest(length)
        x0, y0 = self.cx - math.cos(a) * length / 2, self.cy - math.sin(a) * length / 2
        main = self._road(x0, y0, a, length, hw, self.rng.uniform(80, 260) * self.rng.choice((-1, 1)))
        self.roads = [main]
        if n >= 8:
            s = length * self.rng.uniform(0.35, 0.65)
            px, py, tx, ty = main.at(s)
            side = self.rng.choice((-1, 1))
            b = math.atan2(ty, tx) + side * self.rng.uniform(math.radians(65), math.radians(100))
            self.roads.append(self._road(px, py, b, length * 0.5, hw * 0.85, self.rng.uniform(40, 160)))
        self.spacing = sp

    # ----- streets drawn by hand -----

    def road_share(self, x, y):
        """How much (x, y) is one of the game's roads (0..1): on a road mesh (Skyrim's roads are pieces under
        landscape\\roads\\ laid over the ground: Tamriel has hardly any road texture), else one of the road or path
        textures."""
        if self._road_boxes is None:
            self._road_boxes = {}
            for c in self.area['cells'].values():
                for t in c.get('things') or []:
                    if not t.get('road') or t.get('state') == 'removed' or not t.get('base'):
                        continue
                    ob = self.obnd_of(t['base'])
                    if not ob:
                        continue
                    b = Box(ob, t['p'][0], t['p'][1], t['p'][5], t.get('s') or 1.0, pad=-16.0)
                    for gx, gy in {(int(cx // 1024), int(cy // 1024)) for cx, cy in b.corners() + [(b.x, b.y)]}:
                        self._road_boxes.setdefault((gx, gy), []).append(b)
        for b in self._road_boxes.get((int(x // 1024), int(y // 1024)), ()):
            if b.inside(x, y):
                return 1.0
        keys = self.area.get('road_keys') or ()
        if not keys:
            return 0.0
        cx, cy = int(x // 4096), int(y // 4096)
        c = self.area['cells'].get((cx, cy))
        if not c:
            return 0.0
        lx, ly = x - cx * 4096.0, y - cy * 4096.0
        q = (1 if lx >= 2048 else 0) + (2 if ly >= 2048 else 0)
        k = min(16, max(0, int(round((lx - (q & 1) * 2048) / 128.0))))
        r = min(16, max(0, int(round((ly - (q >> 1) * 2048) / 128.0))))
        cache = self._fractions
        fr = cache.get((cx, cy, q))
        if fr is None:
            fr = cache[(cx, cy, q)] = landgen.quarter_fractions(c['land']['q'][q])
        return min(1.0, sum(v[r * 17 + k] for key, v in fr.items() if key in keys))

    def drawn_streets(self, lines):
        """The streets as drawn: each line a Road. A line drawn along one of the game's own roads (most of its points
        within REACH of road texture) is laid onto that road's middle and keeps it as it is: nothing painted, its
        width as measured."""
        REACH, STEP = 768.0, 64.0
        out = []
        for line in lines:
            pts = [(float(p[0]), float(p[1])) for p in line]
            pts = [p for i, p in enumerate(pts) if i == 0 or math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 16]
            if len(pts) < 2:
                continue
            raw = Road(pts, 1.0)
            n = max(2, int(raw.length // 256) + 1)
            mids, widths, on = [], [], 0
            for i in range(n + 1):
                px, py, tx, ty = raw.at(raw.length * i / n)
                nx, ny = -ty, tx
                hits = [o for o in [STEP * k for k in range(-int(REACH // STEP), int(REACH // STEP) + 1)]
                        if self.road_share(px + nx * o, py + ny * o) > 0.5]
                if hits:
                    # (the run of road texture nearest the line: its middle and width)
                    near = min(hits, key=abs)
                    run = [near]
                    for d in (STEP, -STEP):
                        o = near + d
                        while o in hits:
                            run.append(o)
                            o += d
                    mid = (min(run) + max(run)) / 2.0
                    mids.append((px + nx * mid, py + ny * mid))
                    widths.append(max(run) - min(run) + STEP)
                    on += 1
                else:
                    mids.append((px, py))
            if on >= 0.6 * (n + 1):
                # (smoothed over three points: texture edges are ragged)
                sm = [mids[0]] + [((mids[i - 1][0] + mids[i][0] + mids[i + 1][0]) / 3, (mids[i - 1][1] + mids[i][1] + mids[i + 1][1]) / 3)
                                  for i in range(1, len(mids) - 1)] + [mids[-1]]
                road = Road(sm[::2] + ([sm[-1]] if len(sm) % 2 == 0 else []), min(320.0, max(96.0, _med(widths, 256.0) / 2.0)))
                road.game = True
            else:
                road = Road(pts, self.F['width'] / 2.0)
                road.game = False
            out.append(road)
        if not out:
            raise ValueError('Draw the street with at least two points.')
        return out

    def plots(self):
        """Candidate plots along the streets: (road index, s, side), nearest the middle first."""
        out = []
        sides = {'left': (1,), 'right': (-1,)}.get(self.o.get('sides'), (1, -1))
        drawn = bool(self.o.get('streets'))
        for ri, road in enumerate(self.roads):
            step = self.spacing * 0.3
            s = step * 0.6 if ri == 0 or drawn else road.hw * 2 + self.spacing * 0.5
            while s < road.length - step * 0.4:
                for side in sides:
                    if ri > 0 and not drawn and s < self.roads[0].hw * 3:
                        continue
                    if drawn and any(other.dist(*road.at(s)[:2]) < other.hw + self.spacing * 0.4
                                     for oi, other in enumerate(self.roads) if oi != ri):
                        continue        # (where two drawn streets meet: the crossing stays open)
                    px, py, _tx, _ty = road.at(s)
                    out.append((math.hypot(px - self.cx, py - self.cy) + self.rng.uniform(0, 300), ri, s, side))
                s += step * self.rng.uniform(0.85, 1.15)
        out.sort()
        return [(ri, s, side) for _d, ri, s, side in out]

    # ----- buildings -----

    def models(self):
        snow = self.o.get('look') == 'snow'
        by = {}
        for key, m in self.L['models'].items():
            if m['kit'] != self.kit or not usable(m) or not self.have(key):
                continue
            if ('snow' in m['edid'].lower()) != snow and self.kit == 'farmhouse':
                continue
            by.setdefault(role_of(m), []).append(key)
        return by

    def wanted(self, n, by):
        """The buildings to stand, in the order they're placed: the inn, the smithy, then houses (no two of one model
        running unless the kit has few)."""
        want = []
        if self.o.get('inn', True) and by.get('inn') and n >= 3:
            want.append(('inn', self.rng.choice(by['inn'])))
        if self.o.get('smith', True) and by.get('smith') and n >= 4:
            want.append(('smith', self.rng.choice(by['smith'])))
        houses = list(by.get('house', [])) + list(by.get('store', []))
        own = [k for v in by.values() for k in v if self.L['models'][k].get('own')]
        if own:
            # (a kit of one's own: every building but the first inn and smithy, by its weight, its own role kept; no
            # two of one model running)
            taken = {k for _r, k in want}
            pool = [k for k in own if role_of(self.L['models'][k]) not in ('inn', 'smith') or k not in taken]
            last = None
            while len(want) < n and pool:
                cand = [h for h in pool if h != last] or pool
                w = [self.L['models'][h].get('weight', 1.0) for h in cand]
                pick = self.rng.choices(cand, weights=w)[0]
                want.append((role_of(self.L['models'][pick]), pick))
                last = pick
            return want
        if not houses:
            houses = [k for v in by.values() for k in v]
        last = None
        while len(want) < n and houses:
            pick = self.rng.choice([h for h in houses if h != last] or houses)
            want.append(('house', pick))
            last = pick
        return want

    def pose(self, key, ri, s, side):
        """Where a building stands for a plot: (x, y, rz, door x, y, front x, y)."""
        m = self.L['models'][key]
        road = self.roads[ri]
        px, py, tx, ty = road.at(s)
        nx, ny = -ty * side, tx * side                 # (from the road towards the building)
        rz = math.atan2(nx, ny) + self.rng.uniform(-0.07, 0.07)
        porch = max(0.0, m['door'][1] - m['obnd'][1])     # (what of the box stands in front of the door: steps, a porch)
        back = road.hw + max(self.F['setback'] * self.rng.uniform(0.8, 1.3), porch + 64.0)
        dx, dy = px + nx * back, py + ny * back        # (the door)
        wx, wy = _world(m['door'][0], m['door'][1], rz)
        x, y = dx - wx, dy - wy
        fx, fy = _world(0.0, -1.0, rz)
        return x, y, rz, (dx, dy), (dx + fx * FRONT, dy + fy * FRONT)

    def foot_pts(self, key):
        """The model's plan squares in its own frame (else its box's, 64 apart)."""
        if key not in self._feet:
            pts = self.plan_of(key)
            if not pts:
                ob = self.L['models'][key]['obnd']
                pts = [(x + 32.0, y + 32.0) for x in range(int(ob[0]), int(ob[3]), 64) for y in range(int(ob[1]), int(ob[4]), 64)]
            self._feet[key] = pts
        return self._feet[key]

    def fits(self, key, x, y, rz, front):
        b = Foot(self.foot_pts(key), x, y, rz)
        why = self.why
        some = b.pts
        for road in self.roads:
            if any(road.dist(px, py) < road.hw + 32.0 for px, py in some):
                why['road'] = why.get('road', 0) + 1
                return None
        for o in self.boxes:
            if math.hypot(o.x - x, o.y - y) < self.spacing * NEAR or \
                    any(o.dist(px, py, MIN_GAP + 64) < MIN_GAP for px, py in b.pts[::3]):
                why['building'] = why.get('building', 0) + 1
                return None
        for ex, ey, er in self.area.get('obstacles') or ():
            if math.hypot(ex - x, ey - y) < er + 2500 and b.dist(ex, ey, er + 64) < er:
                why['taken'] = why.get('taken', 0) + 1
                return None
        G = self.G
        if not all(self._in_area(cx, cy, PAD + FEATHER) for cx, cy in b.corners()):
            why['edge'] = why.get('edge', 0) + 1
            return None
        zg = G.at(front[0], front[1])
        m = self.L['models'][key]
        stand = m.get('stand', 'land')
        if stand in ('water', 'either') and self.water is not None:
            # (stilt houses: in water at least its depth under the whole plan, the origin at water_dz over the water)
            deep = max(G.at(px, py) for px, py in b.pts[::2]) if b.pts else zg
            if deep <= self.water - m.get('depth', 40.0):
                return b, None
            if stand == 'water':
                why['dry'] = why.get('dry', 0) + 1
                return None
        if self.water is not None and zg < self.water + WATER_CLEAR:
            why['water'] = why.get('water', 0) + 1
            return None
        hs = [G.h[n] for n, d in self._points_near(b, PAD)]
        if not hs or max(abs(h - zg) for h in hs) > STEEP:
            why['steep'] = why.get('steep', 0) + 1
            return None
        # (another building's level pad near this one: the two levels must be joinable by a slope no steeper than
        # SLOPE a step, else the ground between them is a cut)
        for n, d in self._points_near(b, PAD + FEATHER):
            if n in self.settled and abs(G.h[n] - zg) > max(0.0, d - PAD) * SLOPE / 128.0 + 16.0:
                why['steep'] = why.get('steep', 0) + 1
                return None
        return b, zg

    def _in_area(self, x, y, margin):
        x0, y0 = self.area['x0'] * 4096.0, self.area['y0'] * 4096.0
        x1, y1 = (self.area['x1'] + 1) * 4096.0, (self.area['y1'] + 1) * 4096.0
        return x0 + margin + 128 <= x <= x1 - margin - 128 and y0 + margin + 128 <= y <= y1 - margin - 128

    def _points_near(self, foot, reach):
        """Grid points within reach of a plan: (n, distance)."""
        G = self.G
        xs, ys = [p[0] for p in foot.pts], [p[1] for p in foot.pts]
        i0, i1 = int((min(xs) - reach) // 128) - G.X0, int((max(xs) + reach) // 128) + 1 - G.X0
        j0, j1 = int((min(ys) - reach) // 128) - G.Y0, int((max(ys) + reach) // 128) + 1 - G.Y0
        for j in range(max(1, j0), min(G.ny - 1, j1 + 1)):
            for i in range(max(1, i0), min(G.nx - 1, i1 + 1)):
                n = j * G.nx + i
                px, py = G.xy(n)
                d = foot.dist(px, py, reach + 64)
                if d <= reach:
                    yield n, d

    def level(self, b, zg):
        """The pad levelled to zg, feathered out (a point another pad has already settled keeps that pad's level)."""
        G = self.G
        for n, d in self._points_near(b, PAD + FEATHER):
            if n in self.settled:
                continue
            d -= PAD
            if d <= 0:
                G.h[n] = zg
                self.settled.add(n)
            else:
                t = landgen.smooth(d / FEATHER)
                old = self.feathered.get(n)
                want = zg * (1 - t) + self.E.h[n] * t
                if old is None or t < old[0]:
                    self.feathered[n] = (t, want)
                    G.h[n] = want

    def place_buildings(self, n):
        by = self.models()
        if not by:
            raise ValueError('No buildings of that kit to use.')
        want = self.wanted(n, by)
        plots = self.plots()
        self.settled, self.feathered = set(), {}
        used = set()
        # (edits made in the preview, by the building's number: taken out (its plot stays empty), put on the given
        # side of its street (1 = the street's left), another model. Each building's jitter comes from its own number, so an edit to one
        # leaves the rest where they were as far as their plots allow)
        E = self.o.get('edits') or {}
        drop = {int(i) for i in E.get('drop') or ()}
        want_side, near = {}, {}
        for i, v in (E.get('side') or {}).items():
            # (a side, or {side, at}: the other side of the street near where it stood)
            sv = v.get('side', 1) if isinstance(v, dict) else v
            want_side[int(i)] = 1 if sv > 0 else -1
            if isinstance(v, dict) and v.get('at'):
                near[int(i)] = (float(v['at'][0]), float(v['at'][1]))
        other = {int(i): int(v) for i, v in (E.get('other') or {}).items()}
        seed = int(self.o.get('seed', 0))
        houses = [k for v in by.values() for k in v]
        for bi, (role, key) in enumerate(want):
            if bi in other and houses:
                same = [k for k in by.get(role, houses)] or houses
                key = same[(same.index(key) + other[bi]) % len(same)] if key in same else same[other[bi] % len(same)]
            order = list(range(len(plots)))
            if bi in near:
                nx_, ny_ = near[bi]
                order.sort(key=lambda pi: math.hypot(self.roads[plots[pi][0]].at(plots[pi][1])[0] - nx_,
                                                     self.roads[plots[pi][0]].at(plots[pi][1])[1] - ny_))
            # (on the side asked when one fits there, else where it would have stood)
            def _near(pi):
                if bi not in near:
                    return True
                px, py = self.roads[plots[pi][0]].at(plots[pi][1])[:2]
                return math.hypot(px - near[bi][0], py - near[bi][1]) < 2 * self.spacing
            tries = [o for o in order if plots[o][2] == want_side[bi] and _near(o)] + order if bi in want_side else order
            placed = False
            for pi in tries:
                ri, s, side = plots[pi]
                if pi in used or placed:
                    continue
                self.rng = random.Random(seed * 7919 + 1000 * (bi + 1) + pi)
                x, y, rz, door, front = self.pose(key, ri, s, side)
                got = self.fits(key, x, y, rz, front)
                if not got:
                    continue
                b, zg = got
                used.add(pi)
                placed = True
                if bi in drop:
                    break
                m = self.L['models'][key]
                wet = zg is None
                if wet:                         # (standing in water: nothing levelled)
                    z = self.water + m.get('water_dz', 0.0)
                    zg = z + m['door'][2]       # (you arrive on its deck, at the door's foot)
                else:
                    z = zg + m['front_dz']
                    self.level(b, zg)
                self.boxes.append(b)
                dz, drot = m['door'][2], m['door'][3]
                self.buildings.append({'base': key, 'role': role, 'p': [round(x, 2), round(y, 2), round(z, 2), 0.0, 0.0, round(rz % (2 * math.pi), 5)],
                                       'zg': round(zg, 1), 'box': [[round(c[0]), round(c[1])] for c in b.corners()],
                                       'door': {'base': max(m['doors'], key=m['doors'].get), 'p': [round(door[0], 2), round(door[1], 2), round(z + dz, 2), 0.0, 0.0, round((rz + drot) % (2 * math.pi), 5)]},
                                       'front': [round(front[0], 1), round(front[1], 1), round(zg, 1)],
                                       'interiors': m['interiors'], 'edid': m['edid'], 'road': ri, 's': s, 'side': side,
                                       'yards': len(m['yards']), 'n': bi, 'wet': wet})
                break
        self.rng = random.Random(seed * 7919 + 13)
        self.ease()
        self.report['asked'] = n

    def ease(self, passes=60):
        """No cut in the ground: where pads and their feathered edges meet (two pads' feathers switching from one to
        the other, a pad's edge against steep land), a changed point is eased so it's never steeper to a neighbour
        than the land was there or SLOPE. Pads (settled) and the land's own points stay as they are."""
        G, E = self.G, self.E
        nx, N = G.nx, len(G.h)
        moved = [n for n in range(N) if n not in self.settled and abs(G.h[n] - E.h[n]) > 0.01]
        if not moved:
            return
        for _ in range(passes):
            changed = False
            for n in moved:
                j, i = divmod(n, nx)
                lo, hi = -1e18, 1e18
                for m in (n - 1 if i > 0 else -1, n + 1 if i < nx - 1 else -1, n - nx, n + nx):
                    if m < 0 or m >= N:
                        continue
                    lim = max(abs(E.h[n] - E.h[m]), SLOPE)
                    lo, hi = max(lo, G.h[m] - lim), min(hi, G.h[m] + lim)
                h = G.h[n]
                if lo > hi:
                    want = (lo + hi) / 2
                else:
                    want = min(max(h, lo), hi)
                if abs(want - h) > 0.01:
                    G.h[n] = want
                    changed = True
            if not changed:
                break

    # ----- things -----

    def free(self, x, y, r, own=None):
        for k, b in enumerate(self.boxes):
            if k != own and math.hypot(b.x - x, b.y - y) < 3000 + r and b.dist(x, y, r + 64) < r:
                return False
        for sx, sy, sr in self.spots:
            if math.hypot(sx - x, sy - y) < r + sr:
                return False
        return True

    def seat(self, base, x, y, rx, ry, rz, s, gz):
        """z for a thing on the ground: by its foot when its model is known (the highest foot point just in the
        ground), else its height over the game's ground."""
        shape = self.shape_of(base)
        if shape and shape.get('foot') and abs(gz) < 80:
            return landgen.seat(self.G, shape, x, y, rx, ry, rz, s, 2.0)
        return self.G.at(x, y) + gz

    def yards(self, fences):
        for k, B in enumerate(self.buildings):
            m = self.L['models'][B['base']]
            if not m['yards']:
                continue
            yard = self.rng.choice(m['yards'])
            bx, by, bz, _a, _b, rz = B['p']
            for base, lx, ly, dz, gz, drot, rx, ry, s, on in yard:
                if not self.have(base):
                    continue
                e = self.edid_of(base)
                if FENCE.search(e) and fences == 'none':
                    continue
                if LOOSE.search(e) and not FENCE.search(e):
                    continue
                t = self.type_of(base)
                if t in ('NPC_', 'DOOR', 'LVLN', ''):
                    continue
                wx, wy = _world(lx, ly, rz)
                x, y = bx + wx, by + wy
                r = self._radius(base, s)
                # (on the building: what stands on its own plan or right at it, steps and porches; the rest is on
                # the ground and is seated on it as it is here)
                on = 'b' if self.boxes[k].dist(x, y, 128) <= 48 and (on == 'b' and gz > 20) else 'g'
                if on != 'b' and gz > 80:
                    continue            # (on something that isn't here: a table's tankard, ivy on a wall)
                if on != 'b':
                    if self.water is not None and self.G.at(x, y) < self.water - 10:
                        continue        # (a stilt house's yard over the water: nothing sunk under it)
                    if any(road.dist(x, y) < road.hw + r * 0.5 for road in self.roads):
                        continue
                    if not self.free(x, y, r * 0.6, own=k) or not self._in_area(x, y, 0):
                        continue
                else:
                    if not self.free(x, y, 0, own=k):
                        continue
                rot = (rz + drot) % (2 * math.pi)
                z = bz + dz if on == 'b' else self.seat(base, x, y, rx, ry, rot, s, gz)
                self.items.append({'base': base, 'p': [round(x, 2), round(y, 2), round(z, 2), rx, ry, round(rot, 5)],
                                   's': s, 'what': 'yard', 'of': k, 'on': on})
                if on != 'b':
                    self.spots.append((x, y, r * 0.5))

    def _radius(self, base, s):
        ob = self.obnd_of(base)
        if not ob:
            return 32.0
        return max(16.0, 0.5 * math.hypot(ob[3] - ob[0], ob[4] - ob[1]) * s)

    def streets(self, amount, fences):
        st = (self.L['streets'].get(self.kit) or {})
        things = st.get('things') or {}
        nb = max(1, st.get('buildings') or 1)
        n_here = len(self.buildings)
        snow = self.o.get('look') == 'snow'
        for base, T in sorted(things.items(), key=lambda kv: -kv[1]['n']):
            e = T.get('edid') or ''
            if not self.have(base) or STREET_SKIP.search(e) or T.get('type') in ('NPC_', 'DOOR', 'LIGH') or \
                    abs(T.get('gz') or 0.0) > 30 or 'ivy' in e.lower() or (LOOSE.search(e) and not FENCE.search(e)):
                continue
            if FENCE.search(e) and fences == 'none':
                continue
            if WALL_PIECE.search(e) or 'end' in e.lower():
                continue                            # (wall runs are laid as runs: Walls)
            if self.kit == 'farmhouse' and ('snow' in e.lower()) != snow:
                continue
            want = T['n'] / float(nb) * n_here * amount
            k = int(want) + (self.rng.random() < want - int(want))
            for _ in range(k):
                for _try in range(12):
                    road = self.rng.choice(self.roads)
                    s = self.rng.uniform(0, road.length)
                    px, py, tx, ty = road.at(s)
                    side = self.rng.choice((-1, 1))
                    d = road.hw + max(60.0, min(600.0, (T.get('road') or 150.0) * self.rng.uniform(0.6, 1.2)))
                    x, y = px - ty * side * d, py + tx * side * d
                    r = self._radius(base, 1.0)
                    if any(rd.dist(x, y) < rd.hw + r * 0.5 for rd in self.roads):
                        continue
                    if not self.free(x, y, r) or not self._in_area(x, y, 0):
                        continue
                    rz = (math.atan2(tx, ty) + self.rng.choice((0, math.pi / 2, math.pi, -math.pi / 2)) +
                          self.rng.uniform(-0.2, 0.2)) % (2 * math.pi)
                    wet = self.water is not None and self.G.at(x, y) < self.water - 10
                    how = T.get('water')        # (a kit of one's own: 'float' on the water, 'in' standing in it)
                    if how and not wet:
                        continue
                    if wet and not how:
                        continue                # (nothing of the land's is sunk under the water)
                    if how == 'float':
                        z, on = self.water + (T.get('gz') or 0.0), 'b'
                    else:
                        z, on = self.seat(base, x, y, 0.0, 0.0, rz, 1.0, T.get('gz') or 0.0), 'g'
                    self.items.append({'base': base, 'p': [round(x, 2), round(y, 2), round(z, 2), 0.0, 0.0, round(rz, 5)],
                                       's': 1.0, 'what': 'street', 'on': on})
                    self.spots.append((x, y, r * 0.7))
                    break

    def walkways(self):
        """A kit of one's own with a walkway (townkit.py 'walkway'): its pieces laid end to end along every stretch of
        street over water, at its deck height over the water, and from each house standing in the water to its street,
        so stilt houses are reached dry-shod. Returns how many."""
        W = (self.L['streets'].get(self.kit) or {}).get('walkway')
        if not W or self.water is None or not self.have(W['key']):
            return 0
        L, z = float(W.get('length') or 256.0), self.water + float(W.get('deck') or 60.0)
        n = 0

        def lay(x0, y0, x1, y1):
            nonlocal n
            dx, dy = x1 - x0, y1 - y0
            d = math.hypot(dx, dy)
            if d < 1:
                return
            k = max(1, int(math.ceil(d / L)))
            rz = math.atan2(dx, dy) % (2 * math.pi)          # (a piece runs along +y: turned to the line)
            for i in range(k):
                t = (i + 0.5) / k
                x, y = x0 + dx * t, y0 + dy * t
                if self.G.at(x, y) >= self.water - 10:
                    continue                                    # (dry ground: the street itself)
                self.items.append({'base': W['key'], 'p': [round(x, 2), round(y, 2), round(z, 2), 0.0, 0.0, round(rz, 5)],
                                   's': 1.0, 'what': 'walkway', 'on': 'b'})
                n += 1
        for road in self.roads:
            s = 0.0
            while s < road.length:
                a, b = road.at(s), road.at(min(road.length, s + L))
                lay(a[0], a[1], b[0], b[1])
                s += L
        for B in self.buildings:
            if not B.get('wet'):
                continue
            road = self.roads[B['road']]
            dx, dy = B['door']['p'][0], B['door']['p'][1]
            best = min((road.at(k) for k in range(0, int(road.length) + 1, 32)),
                       key=lambda p: math.hypot(p[0] - dx, p[1] - dy))
            lay(dx, dy, best[0], best[1])
        return n

    def walls(self):
        """A low wall round the town (its buildings' boxes, 500 out), gaps where the streets leave it."""
        st = (self.L['streets'].get(self.kit) or {}).get('things') or {}
        snow = self.o.get('look') == 'snow'
        pieces = [b for b, T in st.items() if WALL_PIECE.search(T.get('edid') or '') and self.have(b) and
                  (('snow' in T['edid'].lower()) == snow or self.kit != 'farmhouse')]
        pieces = pieces or [b for b, T in st.items() if FENCE.search(T.get('edid') or '') and self.have(b)]
        if not pieces or not self.boxes:
            return 0
        base = max(pieces, key=lambda b: st[b]['n'])
        ob = self.obnd_of(base)
        if not ob:
            return 0
        along_x = (ob[3] - ob[0]) >= (ob[4] - ob[1])
        L = max(64.0, (ob[3] - ob[0]) if along_x else (ob[4] - ob[1]))
        pts = [(px + dx, py + dy) for b in self.boxes for px, py in b.corners() for dx, dy in
               ((500, 0), (-500, 0), (0, 500), (0, -500), (354, 354), (-354, 354), (354, -354), (-354, -354))]
        hull = _hull(pts)
        n = 0
        for a, b in zip(hull, hull[1:] + hull[:1]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            k = int(seg // L)
            if k < 1:
                continue
            ang = math.atan2(b[0] - a[0], b[1] - a[1])          # (clockwise from north, as rz)
            rz = (ang - math.pi / 2) % (2 * math.pi) if along_x else ang % (2 * math.pi)
            for i in range(k):
                t = (i + 0.5) * L / seg
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                if any(rd.dist(x, y) < rd.hw + L * 0.6 for rd in self.roads):
                    continue                    # (the gap where a street goes out)
                if not self._in_area(x, y, 0) or not self.free(x, y, 40.0):
                    continue
                z = self.seat(base, x, y, 0.0, 0.0, rz, 1.0, 0.0)
                self.items.append({'base': base, 'p': [round(x, 2), round(y, 2), round(z, 2), 0.0, 0.0, round(rz, 5)],
                                   's': 1.0, 'what': 'wall'})
                n += 1
        return n

    # ----- the ground's paint and what was there -----

    def road_mask(self):
        """Per grid point, how much it is street (the roads, and a path from each door to its road)."""
        G = self.G
        mask = [0.0] * len(G.h)
        paths = []
        for B in self.buildings:
            road = self.roads[B['road']]
            fx, fy = B['front'][0], B['front'][1]
            best, bp = 1e18, None
            for k in range(0, int(road.length) + 1, 64):
                px, py, _tx, _ty = road.at(k)
                d = math.hypot(px - fx, py - fy)
                if d < best:
                    best, bp = d, (px, py)
            dx, dy = B['door']['p'][0], B['door']['p'][1]
            paths.append(Road([(dx, dy), bp], 96.0))
        for n in range(len(G.h)):
            px, py = G.xy(n)
            v = 0.0
            for road in self.roads:
                if getattr(road, 'game', False):
                    continue            # (one of the game's own roads: kept as it is)
                d = road.dist(px, py)
                v = max(v, 1.0 - landgen.smooth((d - road.hw + 96) / 192.0))
            for p in paths:
                d = p.dist(px, py)
                v = max(v, 0.8 * (1.0 - landgen.smooth((d - 32) / 128.0)))
            mask[n] = v
        return mask

    def clear(self):
        """The land's own trees, plants and rocks where the town goes: [keys]."""
        out = []
        for c in self.area['cells'].values():
            for t in c.get('things') or []:
                if t.get('state') == 'removed' or not t.get('key') or not t.get('grows'):
                    continue
                x, y = t['p'][0], t['p'][1]
                if any(math.hypot(b.x - x, b.y - y) < 3500 and b.dist(x, y, PAD + 224) < PAD + 160 for b in self.boxes) or \
                        any(r.dist(x, y) < r.hw + 96 for r in self.roads) or \
                        any(math.hypot(sx - x, sy - y) < sr + 64 for sx, sy, sr in self.spots):
                    out.append(t['key'])
        return out

    def checks(self):
        """Things placed checked against the ground as made: floating or buried (by their foot), and each door's
        sill over the ground in front of it."""
        fl, bu, checked = 0, 0, 0
        bad = []
        for it in self.items:
            if it.get('on') == 'b':
                continue                    # (on the building: a chimney's smoke, a porch's bench)
            shape = self.shape_of(it['base'])
            if not shape or not shape.get('foot'):
                continue
            checked += 1
            why = landgen.feet(self.G.at, shape, it['p'], it['s'])
            if why == 'float':
                fl += 1
                bad.append(it)
            elif why == 'buried':
                bu += 1
                bad.append(it)
        sills = []
        for B in self.buildings:
            m = self.L['models'][B['base']]
            g = self.G.at(B['front'][0], B['front'][1])
            if self.water is not None and g < self.water:
                continue                    # (a stilt house's door opens over water: no ground to stand at)
            sills.append(round(B['door']['p'][2] - g - (m['door'][2] + m['front_dz']), 1))
        return {'checked': checked, 'floating': fl, 'buried': bu, 'sill_off': max([abs(s) for s in sills] or [0])}, bad


def _hull(pts):
    pts = sorted(set((round(x, 1), round(y, 1)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def plan(learnt, area, opts, obnd_of, shape_of, have, type_of, edid_of, plan_of=None):
    """opts: {kit, at [x, y], size, density, clutter, fences: yards | none | walls, look: plain | snow, inn, smith,
    roads (paint them), seed}. area: landserve._area's shape (cells with land and things, x0..y1, water, tex_of).
    Returns {buildings, items, roads, cells {(x, y): land}, remove [keys], moves [{key, p}], report}."""
    T = Town(learnt, area, opts, obnd_of, shape_of, have, type_of, edid_of, plan_of)
    n = SIZES.get(opts.get('size', 'village'), 6)
    T.lay_streets(n)
    if opts.get('streets'):
        # (drawn streets: as many buildings as fit along them, both sides or the side asked)
        per = 2 if opts.get('sides') in (None, 'both') else 1
        n = min(MAX_DRAWN, max(1, int(sum(r.length for r in T.roads) / T.spacing * per + 0.5)))
    T.place_buildings(n)
    if not T.buildings:
        raise ValueError('No room for a town here: the ground is too steep or taken. Try a flatter spot.' +
                         (' (%s)' % ', '.join('%s %d' % kv for kv in sorted(T.why.items())) if T.why else ''))
    fences = opts.get('fences', 'yards')
    T.yards(fences)
    walkways = T.walkways()
    amount = CLUTTER.get(opts.get('clutter', 'normal'), 1.0)
    if amount > 0:
        T.streets(amount, fences)
    walls = T.walls() if fences == 'walls' else 0
    first, bad = T.checks()
    if bad:
        drop = {id(b) for b in bad}
        T.items = [it for it in T.items if id(it) not in drop]
    chk, _bad = T.checks()            # (what's left, as it will be placed: none floating, none buried)
    remove = T.clear()
    cells = _cells(T, opts.get('roads', True))
    moves = []
    for c in area['cells'].values():
        for t in c.get('things') or []:
            if t.get('state') == 'removed' or not t.get('key') or t.get('fx') or t['key'] in remove:
                continue
            was, now = T.E.at(t['p'][0], t['p'][1]), T.G.at(t['p'][0], t['p'][1])
            if abs(now - was) < 0.5 or abs(t['p'][2] - was) > 200:
                continue
            p = list(t['p'])
            p[2] = round(p[2] + now - was, 2)
            moves.append({'key': t['key'], 'p': p})
    kinds = {}
    for B in T.buildings:
        kinds[B['role']] = kinds.get(B['role'], 0) + 1
    rep = dict(T.report, buildings=len(T.buildings), kinds=kinds, yard=sum(1 for i in T.items if i['what'] == 'yard'),
               street=sum(1 for i in T.items if i['what'] == 'street'), walls=walls, walkways=walkways, removed=len(remove),
               moved=len(moves), dropped=len(bad), floated_first=first['floating'], buried_first=first['buried'], refused=T.why, roads=[round(r.length) for r in T.roads], spacing=round(T.spacing),
               setback=round(T.F['setback']), width=round(T.F['width']), like=T.F['towns'][:6], **chk)
    return {'buildings': T.buildings, 'items': T.items, 'roads': [{'pts': [[round(x), round(y)] for x, y in r.pts], 'hw': r.hw,
                                                                   'game': getattr(r, 'game', False)} for r in T.roads],
            'cells': cells, 'remove': remove, 'moves': moves, 'report': rep, 'road_tex': T.F['road_tex']}


def _cells(T, paint):
    """The changed cells' ground ({(x, y): land}): heights from the grid, streets painted."""
    G, E, area = T.G, T.E, T.area
    road_tex = None
    if paint:
        road_tex = next((k for k in T.F['road_tex'] if T.have(k)), None) or area.get('road_tex')
    mask = T.road_mask() if road_tex else None
    tex_of = area['tex_of']
    out = {}
    SIDE = 33
    for (x, y), c in area['cells'].items():
        L = c['land']
        bi, bj = (x - area['x0']) * 32, (y - area['y0']) * 32
        h = [G.h[(bj + r) * G.nx + bi + k] for r in range(SIDE) for k in range(SIDE)]
        changed = any(abs(h[i] - L['h'][i]) > 0.01 for i in range(SIDE * SIDE))
        qs = []
        painted = False
        for q in range(4):
            quarter = L['q'][q]
            qi, qj = bi + (q & 1) * 16, bj + (q >> 1) * 16
            if not mask or not any(mask[(qj + r) * G.nx + qi + k] > 0.01 for r in range(17) for k in range(17)):
                qs.append(quarter)
                continue
            fr = {k: list(v) for k, v in landgen.quarter_fractions(quarter).items()}
            for r in range(17):
                for k in range(17):
                    rm = mask[(qj + r) * G.nx + qi + k]
                    if rm <= 0:
                        continue
                    i = r * 17 + k
                    for key in fr:
                        fr[key][i] *= (1 - rm)
                    fr.setdefault(road_tex, [0.0] * 289)[i] += rm
            qs.append(landgen.compose(fr, tex_of))
            painted = True
        if changed or painted:
            out[(x, y)] = {'h': h, 'c': L.get('c'), 'q': qs, 'hide': int(L.get('hide') or 0)}
    return out

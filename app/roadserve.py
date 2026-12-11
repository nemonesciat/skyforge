"""Roads along a line: the game's own road pieces laid along a line of points in a worldspace (the game's or one of
Skyforge's own), bedded in the ground as the game beds them, as one Undo (POST /api/road; preview: true changes nothing).

Measured over Tamriel (6 Dec 2026; numbers in docs and the session notes bm-roads.md):
- Roads are meshes in landscape\\roads\\ running along their own +Y: RoadStraight01 1,024 long, RoadStraightLong01/02
  2,048, 972 wide; the stone top stands +12..16 over the origin for |x| <= 384, then a dirt verge falls to -37 at the
  edge (486), and each end falls the same way over its last ~128. Variants are the same mesh with other textures: plain
  stone, ...Snow in the north, ...ReachDirt01 in the Reach, ...FallForestDirt01 in the Rift.
- The game stands a straight's origin a median 12.5 over the land under it, pitched with the ground (|rx| median 3 deg,
  at most ~27), level across but for a few degrees; one straight's next stands a median 741 further on (1,024 pieces
  overlapping by ~280), long ones 1,751 apart, each turned 0-20 degrees from the one before.
- Roads keep out of water (4 pieces in Tamriel stand on ground under it). Swamp towns (Morthal, Riften's marsh) walk on
  level boardwalks (architecture\\farmhouse\\walkway\\, WalkwayFull03 810 along its own +X, deck at +6) ~64 over the water.
- Dirt paths are painted ground (LAND textures), with RoadChunk pieces (broken stone patches, lying on the ground at
  ~+5) scattered along them.

So: the line is followed over the ground (or routed between its points: slopes cost, deep water is gone round), its
height profile smoothed and kept walkable (max_grade), split into dry stretches and wet ones; dry stretches get
straights (long ones where the line runs straight) every 741 / 1,748, turned and pitched along it, an end piece at each
end; wet stretches no deeper than `wade` get boardwalks; deeper ones are refused. Then the ground is brought to the
pieces: under each piece and FLAT round it, to its plane SUNK under the origin (the mean where pieces share ground), the
cut or fill eased back over its shoulders (as wide as it is high, at least FADE); things standing on ground that moved go
with it; plants and trees under the stone are taken up (clear), anything else in the way is reported. kind 'path' paints
the ground instead (graded, flat across its width) with a road texture and lays chunks along it."""
import heapq
import bisect
import math
import re
import random

import stoneroad

S = None


def bind(server):
    global S
    S = server


ROUTE_STEP = 256.0          # (the grid a way is found on)
MAX_ROUTE_CELLS = 900       # (a search over more cells than this goes coarse first, then fine near that way)
MAX_LENGTH = 120000.0       # (the longest road laid in one go: ~30 cells)
MAX_COARSE_CELLS = 16000   # (and over more than this is refused: a province, ~120 x 130 cells, fits)
COARSE_STEP = 1024.0        # (the coarse grid)
CORRIDOR = 3072.0           # (the fine search kept this near the coarse way)
MARGINS = (8192.0, 32768.0, 98304.0)   # (round the two points: wider when no way is found inside)
BOX_SHARE = 0.35            # (and at least this share of the way between them)
CLIMB = 4.0                 # (a unit climbed or come down costs as much as this many along: Naismith's 8 halved)
SAMPLE = 64.0               # (the line, resampled this far apart)
HALF_W = 486.0              # (a road piece's half width, verge included)
STONE_W = 384.0             # (the stone top's half width)
TOP = 12.0                  # (the stone top over the origin)
SUNK = 12.0                 # (the origin over the land under it: the game's median, 12.5)
FLAT = 128.0                # (the land this far outside a piece lies on its plane too: one land point)
FADE = 384.0                # (and comes back to its own height over at least this much more)
FADE_MOST = 1500.0          # (shoulders as wide as the cut or fill is high, up to this)
STRIDE = 741.0              # (straight to straight: the game's median)
LONG_STRIDE = 1748.0        # (long to long: the game's 1,751)
LONG_FIT = 40.0             # (a long piece only where the line stays this near its middle line)
GRADE = 0.2                 # (the steepest a road climbs by default: rise over run; the game's straights p90 0.2)
WADE = 160.0                # (water this deep or less is crossed on boardwalks; deeper is gone round or refused)
WET = 24.0                  # (water deeper than this over the ground at the line makes a wet stretch)
DECK_WATER = 64.0           # (a boardwalk's deck over the water: Morthal's ~60-75)
DECK_GROUND = 40.0          # (and at least this over the ground under it)
WALK_STRIDE = 800.0         # (WalkwayFull03's deck runs -405..405)
PATH_W = 320.0              # (a painted path's width by default)
STONES_W = 480.0            # (a road of stones: the ground bedded level across this wide under it)
STONES_SHOULDER = 1.9       # (and up a face, the shelf's faces this steep (~62 degrees): rock covers them)
CHUNK_EVERY = 520.0         # (a path's stone chunks about this far apart)
LEEWAY = 6.0                # (the land stays at least this far under the lowest top of the pieces over it)
MAX_TURN = 20.0             # (degrees between one straight and the next: the game's seldom pass 20)
SHOWING = 32.0              # (a piece with a point of its top more than this over the land shows its side)
LOOKS = {'stone': '', 'snow': 'Snow', 'reach': 'ReachDirt01', 'rift': 'FallForestDirt01'}
PATH_TEX = {'': ('ldirtpath01', 'ldirt02', 'ldirt01'), 'Snow': ('ldirtsnowpath01', 'ldirtpath01', 'ldirt02'),
            'ReachDirt01': ('ldirtpath01', 'ldirt02'), 'FallForestDirt01': ('ldirtpath01', 'ldirt02')}   # (the game's)
BUILDING_SIZE = 600.0       # (what isn't a plant and is this wide or more is gone round when routing)
FLOAT_ROLL = 1.5            # (degrees a floating piece rolls and pitches at most, at random: a line that floats)
FLOAT_BOB = 1.5             # (and how far it rides over or under the water's level)
FLOAT_TOP = 14.0            # (a floating piece's walking top over its origin, the water line, when the kit doesn't say)
FLOAT_HALF_W = 100.0        # (and its half width)
# (the ground painted beside roads, measured over Tamriel, 10 Dec 2026: 1,008 road straights, the land's own texture
# mix across them: the road's dirt (LDirt02; Reach, Rift or snow ground where the road is) shows fully to ~300 from
# the middle, under the piece; from 300 to ~600 it fades out, and there it is patchy, changing 4-7 times as much along
# the road as under it (0.06-0.14 a 128 step under the road, 0.29-0.53 beside it); gravelly rock (LRocks01) rises at
# 400-600; past ~700 the ground is the land's own)
VERGE_CORE = 300.0 / HALF_W     # (the dirt full under the road: this much of a piece's half width)
VERGE_OUT = 620.0 / HALF_W      # (and fading out by here, give or take the noise)
VERGE_WAVE = 640.0              # (the size of the verge's tongues and bays along the road)
VERGE_TEX = {'': ('ldirt02',), 'Snow': ('lsnow01', 'ldirt02'), 'ReachDirt01': ('lreachdirt01', 'ldirt02'),
             'FallForestDirt01': ('lfallforestdirt01', 'ldirt02')}
VERGE_PATCH = ('lrocks01norocks', 'lrocks01')
CHAIN_FIT = 24.0            # (a chained piece's line may stray this far from its straight: else a shorter one)
CHAIN_YAW = 1.0             # (each chained piece turned up to this many degrees at random: logs, not rails)
FLOAT_WADE = 1.0e6          # (with a floating kit any depth is crossed: nothing to stand on the bottom)


class RoadError(ValueError):
    """Why not, in words for the person asking."""


class NoWay(RoadError):
    """No way between two points inside the box searched."""


# ---------- the pieces ----------

_BASES = {'gd': None, 'by': {}}


def bases():
    """{editor ID lower: record key} of the road and walkway pieces (once a load): the game's and any plugin's
    (MyMod_Data's MyMod_RoadCwStraight01...), and the active plugin's new records not yet saved."""
    if _BASES['gd'] is not S.GD:
        by = {}
        for f, (_i, r) in S.GD.forms.items():
            if r.tag != 'STAT':
                continue
            e = (S.GD.edid(f) or '').lower()
            if 'road' in e or 'walkway' in e:
                by[e] = S.GD.key(f)
        _BASES.update(gd=S.GD, by=by)
    out = dict(_BASES['by'])
    for k, rec in (getattr(S.ED, 'records', None) or {}).items():
        e = str((rec or {}).get('EDID') or '').lower()
        if k.startswith('%+R') and ('road' in e or 'walkway' in e):
            out[e] = k[1:]
    return out


def piece(name, suf=''):
    """A piece's record key in a look (falling back to the plain one), or None."""
    by = bases()
    return by.get((name + suf).lower()) or by.get(name.lower())


def kit(suf):
    k = {'straight': piece('RoadStraight01', suf), 'long': [piece('RoadStraightLong01', suf), piece('RoadStraightLong02', suf)],
         'end': piece('RoadStraight01End', suf),
         'walk': piece('WalkwayFull03', 'Snow' if suf == 'Snow' else ''),
         'chunks': [piece('RoadChunk%s0%d' % (sz, n), suf) for sz, top in (('S', 4), ('M', 4)) for n in range(1, top + 1)]}
    k['long'] = [x for x in k['long'] if x]
    k['chunks'] = [x for x in k['chunks'] if x]
    return k


def custom_kit(prefix):
    """A road set of a plugin's own, named as the game's with the game's 'Road' replaced by `prefix`
    (MyMod_RoadMud: MyMod_RoadMudStraight01, MyMod_RoadMudStraightLong01/02, MyMod_RoadMudStraight01End,
    MyMod_RoadMudChunkS01...); its boardwalk the same plugin's <head>WalkwayFull03 (MyMod_WalkwayFull03), else the game's.
    The pieces are taken to have the game's pieces' shapes (copies of them, retextured)."""
    by = bases()
    p = prefix.lower()
    get = lambda name: by.get(p + name.lower())
    head = p[:p.rindex('road')] if 'road' in p else p
    k = {'straight': get('Straight01'), 'long': [x for x in (get('StraightLong01'), get('StraightLong02')) if x],
         'end': get('Straight01End'), 'walk': by.get(head + 'walkwayfull03') or piece('WalkwayFull03'),
         'chunks': [x for x in (get('Chunk%s0%d' % (sz, n)) for sz, top in (('S', 4), ('M', 4)) for n in range(1, top + 1)) if x]}
    if not k['straight']:
        raise RoadError('There is no %sStraight01 in the load order: look is auto, stone, snow, reach, rift, or the '
                        'start of a road set\'s editor IDs (MyMod_RoadMud for MyMod_RoadMudStraight01...).' % prefix)
    return k


def _edid(key):
    if str(key).startswith('+R'):
        return (S.ED.records.get('%' + key) or {}).get('EDID') or key
    return S.GD.edid(S.GD.from_key(key))


def _suffix_of(edid):
    e = (edid or '')
    for suf in ('FallForestDirt01', 'ReachDirt01', 'Snow'):
        if e.endswith(suf):
            return suf
    return ''


# ---------- the ground ----------

class Ground:
    """A world's ground as the edits have it (world_cells), cell by cell as asked; heights changed here kept apart."""

    def __init__(self, world):
        self.world = world
        self.size = S.GD.CELL_SIZE
        self.cells = {}             # (cx, cy) -> world_cells' cell (things only when asked)
        self.full = set()           # (cells read with their things)
        self.new = {}               # (cx, cy) -> heights as changed here

    def load(self, xys, things=False):
        want = [xy for xy in xys if xy not in self.cells or (things and xy not in self.full)]
        for i in range(0, len(want), 64):
            for c in S.world_cells(self.world, want[i:i + 64], things=things):
                self.cells[(c['x'], c['y'])] = c
                if things:
                    self.full.add((c['x'], c['y']))

    def cell(self, cx, cy, things=False):
        if (cx, cy) not in self.cells or (things and (cx, cy) not in self.full):
            self.load([(cx, cy)], things)
        return self.cells.get((cx, cy))

    def heights(self, cx, cy, new=True):
        if new and (cx, cy) in self.new:
            return self.new[(cx, cy)]
        c = self.cell(cx, cy)
        return c['land']['h'] if c and c.get('land') else None

    def at(self, x, y, new=True):
        """The ground's height at a spot, or None where there is none."""
        cx, cy = int(math.floor(x / self.size)), int(math.floor(y / self.size))
        h = self.heights(cx, cy, new)
        if h is None:
            return None
        step = self.size / 32
        fx = min(32.0, max(0.0, (x - cx * self.size) / step))
        fy = min(32.0, max(0.0, (y - cy * self.size) / step))
        i, j = min(31, int(fx)), min(31, int(fy))
        u, v = fx - i, fy - j
        a, b = h[j * 33 + i], h[j * 33 + i + 1]
        c, d = h[(j + 1) * 33 + i], h[(j + 1) * 33 + i + 1]
        return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v

    def water(self, x, y):
        c = self.cell(int(math.floor(x / self.size)), int(math.floor(y / self.size)))
        w = c.get('water') if c else None
        return w if w is not None and abs(w) < 1e7 else None

    def placeable(self, x, y):
        c = self.cell(int(math.floor(x / self.size)), int(math.floor(y / self.size)))
        return bool(c and c.get('cell') and c.get('land'))

    def homes(self, gx, gy):
        """The cells a land point (in whole points, 128 apart) belongs to, and its index in each: on an edge two, at a
        corner four."""
        out = []
        for cx in {gx // 32, (gx - 1) // 32}:
            for cy in {gy // 32, (gy - 1) // 32}:
                col, row = gx - cx * 32, gy - cy * 32
                if 0 <= col <= 32 and 0 <= row <= 32:
                    c = self.cell(cx, cy)
                    if c and c.get('land') and c.get('cell'):
                        out.append(((cx, cy), row * 33 + col))
        return out


# ---------- the line ----------

def _point_of(p):
    """[x, y], or a placed thing's key (its spot), or an outdoor cell's key (its middle)."""
    if isinstance(p, (list, tuple)) and len(p) >= 2:
        return float(p[0]), float(p[1])
    if isinstance(p, dict) and 'x' in p and 'y' in p:
        return float(p['x']), float(p['y'])
    if isinstance(p, str):
        if p.startswith('+C') and '|' in p:
            gx, gy = (int(v) for v in p.split('|')[1].split(','))
            return (gx + 0.5) * S.GD.CELL_SIZE, (gy + 0.5) * S.GD.CELL_SIZE
        st = S.ED.get(p) if p.startswith('+') else None
        if st is None and not p.startswith('+'):
            try:
                fid = S.GD.from_key(p)
            except (KeyError, ValueError):
                fid = None
            if fid is not None and fid in S.GD.ref_cell:
                st = S.ED.get(p) or S._game_state(p)
            elif fid is not None and fid in S.GD.ext_cells:
                xy = S.GD.cell_grid(fid)
                return (xy[0] + 0.5) * S.GD.CELL_SIZE, (xy[1] + 0.5) * S.GD.CELL_SIZE
        if st and st.get('p'):
            return float(st['p'][0]), float(st['p'][1])
    raise RoadError('%r isn\'t a point: give [x, y], a placed thing\'s key or an outdoor cell\'s key.' % (p,))


def smooth(points, rounds=3):
    """Corners cut (Chaikin), the ends kept, so the pieces can follow without sharp bends."""
    pts = [tuple(p) for p in points]
    for _ in range(rounds):
        if len(pts) < 3:
            break
        out = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            out += [(p[0] * 0.75 + q[0] * 0.25, p[1] * 0.75 + q[1] * 0.25), (p[0] * 0.25 + q[0] * 0.75, p[1] * 0.25 + q[1] * 0.75)]
        out.append(pts[-1])
        pts = out
    return pts


def resample(points, step=SAMPLE):
    """Points every `step` along a line (its ends kept): [(x, y)], and the length."""
    d = [0.0]
    for p, q in zip(points, points[1:]):
        d.append(d[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    total = d[-1]
    if total <= 0:
        return [tuple(points[0])], 0.0
    n = max(1, int(round(total / step)))
    out, k = [], 0
    for i in range(n + 1):
        s = total * i / n
        while k < len(d) - 2 and d[k + 1] < s:
            k += 1
        p, q = points[k], points[k + 1]
        t = (s - d[k]) / (d[k + 1] - d[k]) if d[k + 1] > d[k] else 0.0
        out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out, total


def bends(line, span=STRIDE):
    """The turn (radians) at each point between the line `span` before it and `span` after it."""
    n = max(1, int(round(span / SAMPLE)))
    out = [0.0] * len(line)
    for i in range(n, len(line) - n):
        a = math.atan2(line[i][1] - line[i - n][1], line[i][0] - line[i - n][0])
        b = math.atan2(line[i + n][1] - line[i][1], line[i + n][0] - line[i][0])
        out[i] = abs((b - a + math.pi) % (2 * math.pi) - math.pi)
    return out


def ease_bends(line, most=math.radians(MAX_TURN), rounds=60):
    """The line's bends opened out until no straight need turn more than `most` from the one before (the game's
    turn at most ~20 degrees: sharper, the outside of the bend shows a gap): points near a sharp bend moved toward
    their neighbours' middle, a few at a time, the ends kept."""
    pts = [list(p) for p in line]
    if len(pts) < 5:
        return line
    w = 3
    for _ in range(rounds):
        b = bends(pts)
        sharp = [i for i, v in enumerate(b) if v > most]
        if not sharp:
            break
        near = set()
        reach = int(STRIDE / SAMPLE) + w
        for i in sharp:
            near.update(range(max(1, i - reach), min(len(pts) - 1, i + reach + 1)))
        for _pass in range(3):
            new = {}
            for i in near:
                lo, hi = max(0, i - w), min(len(pts) - 1, i + w)
                new[i] = (sum(p[0] for p in pts[lo:hi + 1]) / (hi - lo + 1), sum(p[1] for p in pts[lo:hi + 1]) / (hi - lo + 1))
            for i, (x, y) in new.items():
                pts[i][0], pts[i][1] = x, y
    out, _total = resample([tuple(p) for p in pts])
    return out


def eased(g, line, wade):
    """ease_bends, unless opening a bend out takes the line into water deeper than wade (or off the ground)."""
    out = ease_bends(line)

    def worst(ln):
        d = 0.0
        for x, y in ln:
            z = g.at(x, y)
            if z is None:
                return 1e9
            w = g.water(x, y)
            d = max(d, (w - z) if w is not None else 0.0)
        return d
    return line if worst(out) > wade >= worst(line) else out


def find_way(g, a, b, wade, grade, blocked=()):
    """The points from a to b over the ground: steeper than `grade` costs more and more, water deeper than `wade` and
    places without ground aren't crossed, shallower water costs three times (boardwalks).

    Points far apart (a province's towns, 20 to 60 cells): a way is found first on a coarse grid (COARSE_STEP, deep
    water looked for along each step), then on the fine grid kept within CORRIDOR of it; if the corridor holds no way,
    twice as wide once more. (The fine grid alone over 40 x 40 cells is ~400,000 points, each asking the ground 9
    times: it was refused past 30 x 30.)"""
    last = None
    # (round the two points by a third of the way between them at least: the best way round a ridge or an inlet
    # mustn't lie just outside; wider only when there's no way at all inside)
    first = max(MARGINS[0], BOX_SHARE * math.hypot(b[0] - a[0], b[1] - a[1]))
    for margin in [first] + [m for m in MARGINS if m > first]:
        box = (min(a[0], b[0]) - margin, min(a[1], b[1]) - margin, max(a[0], b[0]) + margin, max(a[1], b[1]) + margin)
        cells = (box[2] - box[0]) * (box[3] - box[1]) / (g.size * g.size)
        if cells > MAX_COARSE_CELLS:
            if last:
                raise last
            raise RoadError('Those points are too far apart to find a way between in one go (%.0f cells round them; '
                            'at most %d): give points in between, or follow: false to lay it along the line as given.'
                            % (cells, MAX_COARSE_CELLS))
        try:
            return _way_in(g, a, b, wade, grade, blocked, box, cells)
        except NoWay as e:
            last = e            # (the way may go round further than the box: a long inlet, a lake)
    raise last


def _way_in(g, a, b, wade, grade, blocked, box, cells):
    if cells <= MAX_ROUTE_CELLS:
        g.load(_cells_of(g, box))
        return _search(g, a, b, wade, grade, blocked, box, ROUTE_STEP)
    rough = _search(g, a, b, wade, grade, blocked, box, COARSE_STEP)
    last = None
    for width in (CORRIDOR, CORRIDOR * 2):
        near = _corridor(rough, width)
        g.load(sorted({(int(math.floor(n[0] * ROUTE_STEP / g.size)), int(math.floor(n[1] * ROUTE_STEP / g.size)))
                       for n in near}))
        try:
            return _search(g, a, b, wade, grade, blocked, box, ROUTE_STEP, near)
        except NoWay as e:
            last = e
    raise last


def _cells_of(g, box):
    cxs = range(int(math.floor(box[0] / g.size)), int(math.floor(box[2] / g.size)) + 1)
    cys = range(int(math.floor(box[1] / g.size)), int(math.floor(box[3] / g.size)) + 1)
    return [(cx, cy) for cy in cys for cx in cxs]


def _corridor(line, width):
    """The fine grid's points within `width` of a line."""
    out = set()
    r = int(math.ceil(width / ROUTE_STEP))
    pts, _total = resample(line, ROUTE_STEP)
    for x, y in pts:
        cx, cy = int(round(x / ROUTE_STEP)), int(round(y / ROUTE_STEP))
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    out.add((cx + dx, cy + dy))
    return out


def _search(g, a, b, wade, grade, blocked, box, step, allowed=None):
    """A* on a grid `step` apart inside box (and `allowed`, the fine grid's points, when given)."""
    x0, y0, x1, y1 = box
    snap = lambda v: int(round(v / step))
    start, goal = (snap(a[0]), snap(a[1])), (snap(b[0]), snap(b[1]))
    if start == goal:
        return [a, b]
    zs = {}
    coarse = step > ROUTE_STEP

    def node(n):
        if n not in zs:
            x, y = n[0] * step, n[1] * step
            z = None
            if x0 <= x <= x1 and y0 <= y <= y1 and (allowed is None or n in allowed or n in (start, goal)) \
                    and g.placeable(x, y):
                z = g.at(x, y)
            deep = 0.0
            if z is not None:
                w = g.water(x, y)
                deep = max(0.0, w - z) if w is not None else 0.0
                if deep > wade or (not coarse and n in blocked) or near_deep(x, y):
                    z = None
            zs[n] = (z, deep)
        return zs[n]

    def depth(x, y):
        z = g.at(x, y)
        w = g.water(x, y) if z is not None else None
        return 1e9 if z is None else (w - z if w is not None else 0.0)

    def near_deep(x, y):
        # (a road's half width and a little from water too deep: the bends eased later stay out of it)
        if math.hypot(x - a[0], y - a[1]) < 768 or math.hypot(x - b[0], y - b[1]) < 768:
            return False
        return any(depth(x + 640 * math.cos(k * math.pi / 4), y + 640 * math.sin(k * math.pi / 4)) > wade
                   for k in range(8))

    def wet_between(n, m):
        # (a coarse step is longer than a channel is wide: the points between looked at too)
        k = int(step / ROUTE_STEP)
        return any(depth((n[0] + (m[0] - n[0]) * t / k) * step, (n[1] + (m[1] - n[1]) * t / k) * step) > wade
                   for t in range(1, k))
    if node(start)[0] is None or node(goal)[0] is None:
        raise RoadError('Both ends of each stretch must be on ground in the world%s: %s.' % (
            ', out of deep water' if wade < 1e6 else '', '%.0f, %.0f' % (a if node(start)[0] is None else b)))
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    done, came = set(), {start: (0.0, None)}
    heap = [(0.0, 0.0, start)]
    while heap:
        _f, cost, n = heapq.heappop(heap)
        if n in done:
            continue
        done.add(n)
        if n == goal:
            break
        z, _d = zs[n]
        for dx, dy in dirs:
            m = (n[0] + dx, n[1] + dy)
            if m in done:
                continue
            zm, deep = node(m)
            if zm is None or (coarse and wet_between(n, m)):
                continue
            run = math.hypot(dx, dy) * step
            slope = abs(zm - z) / run
            # (a coarse step's slope is the mean of the fine ones under it: steeper ones are in there too)
            # (and each unit climbed or come down costs CLIMB more: long ways round a ridge, not gently over it)
            c = (run * (1 + (slope / grade) ** 4 * 0.5) + CLIMB * abs(zm - z)) * (3.0 if deep > WET else 1.0)
            c2 = cost + c
            if m not in came or c2 < came[m][0]:
                came[m] = (c2, n)
                heapq.heappush(heap, (c2 + math.hypot(goal[0] - m[0], goal[1] - m[1]) * step, c2, m))
    if goal not in done:
        raise NoWay('There\'s no way between %.0f, %.0f and %.0f, %.0f over ground (water deeper than %d is gone '
                        'round). Give points in between, or raise wade.' % (a[0], a[1], b[0], b[1], wade))
    path = [goal]
    while path[-1] != start:
        path.append(came[path[-1]][1])
    path.reverse()
    pts = [(n[0] * step, n[1] * step) for n in path]
    pts[0], pts[-1] = tuple(a), tuple(b)
    return simplify(pts, ROUTE_STEP * 0.8)     # (a grid path zigzags: its corners, not its steps)


def simplify(pts, eps):
    """Douglas-Peucker: the fewest points that stay within eps of the line."""
    if len(pts) < 3:
        return list(pts)
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    k, far = 0, -1.0
    for i in range(1, len(pts) - 1):
        d = abs((pts[i][0] - x0) * dy - (pts[i][1] - y0) * dx) / L
        if d > far:
            k, far = i, d
    if far <= eps:
        return [pts[0], pts[-1]]
    return simplify(pts[:k + 1], eps)[:-1] + simplify(pts[k:], eps)


def profile(g, line, grade, fixed=None):
    """The road's height at each point of the line: the ground smoothed over ~800, kept to `grade` both ways, never
    under the water where it's dry ground; fixed: {index: height} kept as given (a switchback's legs and landings).
    [(z, ground, depth)]."""
    raw = []
    for x, y in line:
        z = g.at(x, y)
        if z is None:
            raise RoadError('The line runs off the ground at %.0f, %.0f (no land, or past the world\'s edge).' % (x, y))
        w = g.water(x, y)
        raw.append((z, max(0.0, w - z) if w is not None else 0.0, w))
    win = max(1, int(400 / SAMPLE))
    zs = [r[0] for r in raw]
    prof = [sum(zs[max(0, k - win):k + win + 1]) / len(zs[max(0, k - win):k + win + 1]) for k in range(len(zs))]
    for k, (z, deep, w) in enumerate(raw):
        if w is not None and deep <= WET:
            prof[k] = max(prof[k], w + 16)          # (dry road over a puddle: above the water)
    fixed = fixed or {}
    for k, z in fixed.items():
        prof[k] = z
    rise = grade * SAMPLE
    for _ in range(2):
        for k in range(1, len(prof)):
            if k not in fixed:
                prof[k] = max(prof[k - 1] - rise, min(prof[k - 1] + rise, prof[k]))
        for k in range(len(prof) - 2, -1, -1):
            if k not in fixed:
                prof[k] = max(prof[k + 1] - rise, min(prof[k + 1] + rise, prof[k]))
    return [(prof[k], raw[k][0], raw[k][1], raw[k][2]) for k in range(len(raw))]


def stretches(prof):
    """[(wet?, first index, last index)]: wet where the water is more than WET over the ground for 3 points running."""
    wet = [p[2] > WET for p in prof]
    for k in range(len(wet)):                       # (a single point either way is its neighbours')
        if 0 < k < len(wet) - 1 and wet[k - 1] == wet[k + 1] != wet[k]:
            wet[k] = wet[k - 1]
    out = []
    for k, w in enumerate(wet):
        if out and out[-1][0] == w:
            out[-1][2] = k
        else:
            out.append([w, k, k])
    return [tuple(r) for r in out]


def _blocked(g, cells, keep):
    """The route grid's points a road can't go through: inside (or within a road's half width of) what stands there
    and isn't a plant, a road, a marker or small; never near the points given."""
    import agenttools
    import landlearn
    out = set()
    for xy in cells:
        for t in (g.cells.get(xy) or {}).get('things') or []:
            p, model = t.get('p'), (t.get('model') or '').lower()
            if (not p or t.get('state') == 'removed' or t.get('marker') or t.get('actor') or t.get('fx')
                    or 'landscape\\' in model or landlearn.grows(t.get('type'), model)):
                # (the land's own pieces, rocks, cliffs and mountains among them, cover whole hillsides: a way round
                # them all is no way; they're reported as in the way instead)
                continue
            b = agenttools._box(S.GD, t.get('bkey'), p, t.get('s'))
            if not b or max(b[3] - b[0], b[4] - b[1]) < BUILDING_SIZE:
                continue
            for gy in range(int(math.floor((b[1] - HALF_W) / ROUTE_STEP)), int(math.ceil((b[4] + HALF_W) / ROUTE_STEP)) + 1):
                for gx in range(int(math.floor((b[0] - HALF_W) / ROUTE_STEP)), int(math.ceil((b[3] + HALF_W) / ROUTE_STEP)) + 1):
                    if all(math.hypot(gx * ROUTE_STEP - k[0], gy * ROUTE_STEP - k[1]) > 768 for k in keep):
                        out.add((gx, gy))
    return out


# ---------- turns ----------

def turn_of(f, r):
    """The game's rotation (rx, ry, rz) for a piece whose local +Y lies along f and +X along r (both unit vectors,
    at right angles), +Z = r x f."""
    import meshmerge
    u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    M = ((r[0], f[0], u[0]), (r[1], f[1], u[1]), (r[2], f[2], u[2]))
    return meshmerge.matrix_euler(M)


def road_turn(hx, hy, pitch, lean=0.0):
    """A road piece along heading (hx, hy) (unit), rising `pitch` a unit along it and `lean` a unit to its right."""
    f = (hx, hy, pitch)
    n = math.sqrt(hx * hx + hy * hy + pitch * pitch)
    f = (f[0] / n, f[1] / n, f[2] / n)
    r = (hy, -hx, lean)
    # (r square to f: take out what lies along f)
    d = r[0] * f[0] + r[1] * f[1] + r[2] * f[2]
    r = (r[0] - d * f[0], r[1] - d * f[1], r[2] - d * f[2])
    n = math.sqrt(r[0] ** 2 + r[1] ** 2 + r[2] ** 2)
    return turn_of(f, (r[0] / n, r[1] / n, r[2] / n))


def walk_turn(hx, hy):
    """A boardwalk along heading (hx, hy): its own +X along it, level."""
    return 0.0, 0.0, math.atan2(-hy, hx)


# ---------- laying ----------

def _chord(line, i, j):
    (x0, y0), (x1, y1) = line[i], line[j]
    L = math.hypot(x1 - x0, y1 - y0) or 1.0
    return (x1 - x0) / L, (y1 - y0) / L, L


def _off_chord(line, i, j):
    """How far the line strays from the straight between its points i and j."""
    (x0, y0), (x1, y1) = line[i], line[j]
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    return max((abs((x - x0) * dy - (y - y0) * dx) / L for x, y in line[i:j + 1]), default=0.0)


def lay_dry(line, prof, i0, i1, K, rng, ends):
    """Road pieces over line[i0..i1]: [{base, p, len, kind}] (len along +Y)."""
    out = []
    n_for = lambda length: max(1, int(round(length / SAMPLE)))
    i = i0
    while i < i1:
        left = (i1 - i) * SAMPLE
        L = 1024.0
        base = K['straight']
        if K['long'] and left >= 2048 and _off_chord(line, i, min(i1, i + n_for(2048))) <= LONG_FIT:
            L, base = 2048.0, rng.choice(K['long'])
        span = n_for(L)
        a, b = i, i + span
        if b > i1:                                  # (the last one ends at the stretch's end, over the one before)
            a, b = max(i0, i1 - span), i1
        hx, hy, _ = _chord(line, a, min(b, len(line) - 1))
        zb = prof[min(b, len(prof) - 1)][0]
        za = prof[a][0]
        mid = (line[a][0] + line[min(b, len(line) - 1)][0]) / 2, (line[a][1] + line[min(b, len(line) - 1)][1]) / 2
        run = max(1.0, (min(b, len(line) - 1) - a) * SAMPLE)
        pitch = (zb - za) / run
        zm = prof[(a + min(b, len(prof) - 1)) // 2][0]
        z = max(zm, (za + zb) / 2) + SUNK
        rot = road_turn(hx, hy, pitch)
        out.append({'base': base, 'p': [mid[0], mid[1], z] + list(rot), 'len': L, 'kind': 'road',
                    'h': (hx, hy), 'pitch': pitch})
        if b >= i1:
            break
        i = a + max(1, int(round((LONG_STRIDE if L > 1024 else STRIDE) / SAMPLE)))
    if K['end'] and out:
        # (each end on the straight it ends: the first and the last laid, taken before an end piece joins the list; the
        # far end on out[-1] once the near end's piece was appended stood on that, turned back and its height carried
        # the whole road's length: off by ~2,900 on a height-map world's 13-cell stretches, 6 Dec 2026)
        first, last = out[0], out[-1]
        for at_start in (True, False):
            if not ends[0 if at_start else 1]:
                continue
            p0 = first if at_start else last
            hx, hy = p0['h']
            if at_start:
                hx, hy = -hx, -hy                   # (its +Y, the dirt end, out of the road)
            k = i0 if at_start else i1
            x, y = line[k]
            # (its middle 200 back from the line's end: stone to 200 past it, the dirt taper beyond)
            cx, cy = x - hx * 200, y - hy * 200
            # (on the plane of the piece it lies over, so the two agree)
            ox, oy = p0['h']
            z = p0['p'][2] + p0['pitch'] * ((cx - p0['p'][0]) * ox + (cy - p0['p'][1]) * oy)
            pitch = -p0['pitch'] if at_start else p0['pitch']
            out.append({'base': K['end'], 'p': [cx, cy, z] + list(road_turn(hx, hy, pitch)), 'len': 930.0,
                        'kind': 'end', 'h': (hx, hy), 'pitch': pitch})
    return out


def lay_wet(g, line, prof, i0, i1, K):
    """Boardwalks over line[i0..i1], level, ~64 over the water."""
    out = []
    if not K['walk']:
        return out
    a = max(0, i0 - 2)
    b = min(len(line) - 1, i1 + 2)
    length = (b - a) * SAMPLE
    n = max(1, int(math.ceil(length / WALK_STRIDE)))
    step = (b - a) / n
    for k in range(n):
        ia, ib = int(round(a + k * step)), int(round(a + (k + 1) * step))
        hx, hy, _ = _chord(line, ia, ib)
        mx, my = (line[ia][0] + line[ib][0]) / 2, (line[ia][1] + line[ib][1]) / 2
        w = max((p[3] for p in prof[ia:ib + 1] if p[3] is not None), default=None)
        top_ground = max(p[1] for p in prof[ia:ib + 1])     # (over a bank: on it, not in it)
        deck = max((w + DECK_WATER) if w is not None else -1e9, top_ground + DECK_GROUND)
        out.append({'base': K['walk'], 'p': [mx, my, deck - 6.0] + list(walk_turn(hx, hy)), 'len': 810.0,
                    'kind': 'walk', 'h': (hx, hy), 'pitch': 0.0})
    return out


def float_kit(spec):
    """kit.float as given -> [{'key', 'length', 'turn' (radians, + to the right)}], or a RoadError in words."""
    out = []
    for it in spec or []:
        if isinstance(it, str):
            it = {'key': it}
        if not isinstance(it, dict) or not it.get('key'):
            raise RoadError('kit.float is a list of floating pieces: [{key, length, turn}, ...] (length along the '
                            'piece\'s +Y, 256 if left out; turn in degrees to the right over it, 0 if left out).')
        L = float(it.get('length') or 256.0)
        t = float(it.get('turn') or 0.0)
        if not 16 <= L <= 4096 or abs(t) > 90:
            raise RoadError('A floating piece is 16 to 4,096 long and turns at most 90 degrees (%s: %g, %g).'
                            % (it['key'], L, t))
        out.append({'key': it['key'], 'length': L, 'turn': math.radians(t), 'top': float(it.get('top') or FLOAT_TOP),
                    'half_width': float(it.get('half_width') or FLOAT_HALF_W)})
    return out


def float_set(prefix):
    """A floating kit named by its editor IDs' start (MyMod_Float): every static so named, ...BendR10 / ...BendL05
    turning right / left that many degrees, ...Ramp (or ...End) its ramp onto land, ...Landing, ...Post and ...Stake
    left out (placed by hand), the rest straight; each one's length its bounds along +Y (OBND) to the nearest 32.
    -> (pieces as float_kit gives them, the ramp or None)."""
    import re
    import struct
    p = prefix.lower()
    found = {}
    for f, (_i, r) in S.GD.forms.items():
        if r.tag == 'STAT':
            e = S.GD.edid(f) or ''
            if e.lower().startswith(p):
                found[e] = (S.GD.key(f), S.GD.fields(f).get('OBND', b''))
    for k, rec in (getattr(S.ED, 'records', None) or {}).items():
        e = str((rec or {}).get('EDID') or '')
        if k.startswith('%+R') and e.lower().startswith(p):
            ob = (rec or {}).get('OBND')
            if ob is None and (rec or {}).get('_from'):        # (a copy not yet saved: the bounds it was copied with)
                try:
                    ob = S.GD.fields(S.GD.from_key(rec['_from'])).get('OBND', b'')
                except (KeyError, ValueError):
                    ob = None
            found[e] = (k[1:], ob)
    pieces, end = [], None
    for e, (key, ob) in sorted(found.items()):
        low = e.lower()[len(p):]
        if any(w in low for w in ('landing', 'post', 'stake')):
            continue
        if isinstance(ob, (bytes, bytearray)) and len(ob) >= 12:
            ob = struct.unpack_from('<6h', ob)
        L = 256.0
        if isinstance(ob, (list, tuple)) and len(ob) >= 6:
            L = max(32.0, round((float(ob[4]) - float(ob[1])) / 32.0) * 32.0)
        m = re.search(r'bend([lr])(\d+)', low)
        turn = (int(m.group(2)) * (1 if m.group(1) == 'r' else -1)) if m else 0
        it = {'key': key, 'length': L, 'turn': turn}
        if 'ramp' in low or low.endswith('end') or re.search(r'end\d*$', low):
            end = end or float_kit([it])[0]
        else:
            pieces.append(it)
    if not pieces:
        raise RoadError('No floating pieces start %s (statics named %sStraight01, %sBendR10, %sRamp01...).'
                        % (prefix, prefix, prefix, prefix))
    return float_kit(pieces), end


def arc_step(x, y, h, L, t):
    """From (x, y) heading h (radians clockwise from +Y), along an arc L long turning t to the right: the end
    (x, y, heading)."""
    f, r = (math.sin(h), math.cos(h)), (math.cos(h), -math.sin(h))
    if abs(t) < 1e-9:
        a, b = 0.0, L
    else:
        R = L / t
        a, b = R * (1 - math.cos(t)), R * math.sin(t)
    return x + a * r[0] + b * f[0], y + a * r[1] + b * f[1], h + t


def float_chain(line, pieces, a, b, start=None):
    """Floating pieces joined end to end along line[a..b] (points SAMPLE apart): [(piece, (x, y, h) entry, (x, y, h)
    middle, (x, y, h) exit)]. Each is chosen so its exit lands nearest the line one piece's length on and heads the
    way the line does there (a straight preferred when it does as well)."""
    cum = [0.0]
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        cum.append(cum[-1] + math.hypot(x1 - x0, y1 - y0))

    def at(s):
        s = max(0.0, min(cum[-1], s))
        k = max(0, min(len(line) - 2, next((i for i in range(len(cum) - 1) if cum[i + 1] >= s), len(line) - 2)))
        f = (s - cum[k]) / max(1e-9, cum[k + 1] - cum[k])
        (x0, y0), (x1, y1) = line[k], line[k + 1]
        return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, math.atan2(x1 - x0, y1 - y0)
    if start is None:
        j = min(b, a + 3)
        x, y = line[a]
        h = math.atan2(line[j][0] - x, line[j][1] - y)
    else:
        x, y, h = start
    s, end = cum[a], cum[b]
    shortest = min(p['length'] for p in pieces)
    out = []
    for _ in range(4000):
        if end - s < shortest * 0.5:
            break
        def cost(px, py, ph, s0, p):
            ex, ey, eh = arc_step(px, py, ph, p['length'], p['turn'])
            tx, ty, th = at(min(end, s0 + p['length']))
            over = max(0.0, s0 + p['length'] - end - shortest * 0.5)
            dh = abs((eh - th + math.pi) % (2 * math.pi) - math.pi)
            return math.hypot(ex - tx, ey - ty) + 160.0 * dh + 2.0 * over + (0.5 if p['turn'] else 0.0), (ex, ey, eh)
        best = None
        for p in pieces:                    # (two pieces looked ahead: a bend chosen for where it leads)
            c1, e1 = cost(x, y, h, s, p)
            c2 = min(cost(e1[0], e1[1], e1[2], s + p['length'], q)[0] for q in pieces) if s + p['length'] < end else 0.0
            c = c1 + 0.7 * c2
            if best is None or c < best[0]:
                best = (c, p, e1)
        _c, p, (ex, ey, eh) = best
        mx, my, mh = arc_step(x, y, h, p['length'] / 2, p['turn'] / 2)
        # (the middle: half the arc; the piece's own +Y along the chord heading there)
        out.append((p, (x, y, h), (mx, my, h + p['turn'] / 2), (ex, ey, eh)))
        # (how far along the line it got: the nearest point of the line a little before to well past one length on)
        lo, hi = s, min(end + p['length'], s + 2.5 * p['length'])
        k0 = next((i for i in range(len(cum)) if cum[i] >= lo), len(cum) - 1)
        best_s, best_d = s + p['length'], None
        for i in range(k0, len(cum)):
            if cum[i] > hi:
                break
            d = math.hypot(line[i][0] - ex, line[i][1] - ey)
            if best_d is None or d < best_d:
                best_s, best_d = cum[i], d
        s = max(s + p['length'] * 0.5, best_s)
        x, y, h = ex, ey, eh
    return out


def lay_float(g, line, prof, i0, i1, K, rng, roll=FLOAT_ROLL, bob=FLOAT_BOB):
    """Floating pieces over line[i0..i1], joined end to end, each on the water's level where its middle is (the land's
    where there's none), rolled and pitched a little at random; a float_end ramp where the stretch meets land."""
    pieces = K['float']
    a = max(0, i0 - 2)
    b = min(len(line) - 1, i1 + 2)
    chain = float_chain(line, pieces, a, b)
    out = []

    def level(x, y):
        w = g.water(x, y)
        z = g.at(x, y)
        return w if w is not None and (z is None or w > z) else (z if z is not None else 0.0)

    def put(base, mid, length, top, half_w, kind):
        mx, my, mh = mid
        hx, hy = math.sin(mh), math.cos(mh)
        tilt = lambda: math.tan(math.radians(rng.uniform(-roll, roll))) if roll else 0.0
        z = level(mx, my) + (rng.uniform(-bob, bob) if bob else 0.0)
        out.append({'base': base, 'p': [mx, my, z] + list(road_turn(hx, hy, tilt(), tilt())), 'len': length,
                    'kind': kind, 'h': (hx, hy), 'pitch': 0.0, 'top': top, 'half_w': half_w})
    for p, _entry, mid, _exit in chain:
        put(p['key'], mid, p['length'], p['top'], p['half_width'], 'float')
    end = K.get('float_end')
    if end and chain:
        L = end['length']
        if i0 > 0:                                      # (land before it: the ramp turned to run out from the first)
            x, y, h = chain[0][1]
            mx, my, _ = arc_step(x, y, h + math.pi, L / 2, 0.0)
            put(end['key'], (mx, my, h + math.pi), L, end['top'], end['half_width'], 'float_end')
            out[-1]['p'][2] = level(x, y)
        if i1 < len(line) - 1:                          # (and after it)
            x, y, h = chain[-1][3]
            mx, my, _ = arc_step(x, y, h, L / 2, 0.0)
            put(end['key'], (mx, my, h), L, end['top'], end['half_width'], 'float_end')
            out[-1]['p'][2] = level(x, y)
    return out


def chain_kit(spec, what='chain'):
    """kit.chain as given -> [{'key', 'length', 'half_width', 'sink'}], or a RoadError in words."""
    out = []
    for it in spec or []:
        if isinstance(it, str):
            it = {'key': it}
        if not isinstance(it, dict) or not it.get('key'):
            raise RoadError('kit.%s is a list of pieces laid end to end on the ground: [{key, length, half_width, '
                            'sink, flip}, ...] (length along the piece\'s +Y, 256 if left out; its origin on the ground, '
                            'sink under it; an end piece faces out of the road along +Y, or -Y with flip).' % what)
        L = float(it.get('length') or 256.0)
        hw = float(it.get('half_width') or 128.0)
        if not 16 <= L <= 4096 or not 16 <= hw <= 2048:
            raise RoadError('A chained piece is 16 to 4,096 long and 32 to 4,096 wide (%s: %g, %g).' % (it['key'], L, hw * 2))
        out.append({'key': it['key'], 'length': L, 'half_width': hw, 'sink': float(it.get('sink') or 0.0),
                    'flip': bool(it.get('flip'))})
    return out


def chain_set(prefix):
    """A chained set named by its editor IDs' start (MyMod_Corduroy): every static so named, ...End its end piece, the
    rest laid; each one's length and width its bounds (OBND), the length to the nearest 32. -> (pieces, end or None)."""
    import struct
    p = prefix.lower()
    found = {}
    for f, (_i, r) in S.GD.forms.items():
        if r.tag == 'STAT':
            e = S.GD.edid(f) or ''
            if e.lower().startswith(p):
                found[e] = (S.GD.key(f), S.GD.fields(f).get('OBND', b''))
    for k, rec in (getattr(S.ED, 'records', None) or {}).items():
        e = str((rec or {}).get('EDID') or '')
        if k.startswith('%+R') and e.lower().startswith(p):
            ob = (rec or {}).get('OBND')
            if ob is None and (rec or {}).get('_from'):
                try:
                    ob = S.GD.fields(S.GD.from_key(rec['_from'])).get('OBND', b'')
                except (KeyError, ValueError):
                    ob = None
            found[e] = (k[1:], ob)
    pieces, end = [], None
    for e, (key, ob) in sorted(found.items()):
        if isinstance(ob, (bytes, bytearray)) and len(ob) >= 12:
            ob = struct.unpack_from('<6h', ob)
        it = {'key': key}
        if isinstance(ob, (list, tuple)) and len(ob) >= 6:
            it['length'] = max(32.0, round((float(ob[4]) - float(ob[1])) / 32.0) * 32.0)
            it['half_width'] = max(16.0, (float(ob[3]) - float(ob[0])) / 2)
        if re.search(r'end\d*$', e.lower()):
            end = end or chain_kit([it])[0]
        else:
            pieces.append(it)
    if not pieces:
        raise RoadError('No pieces start %s (statics named %s256, %sLong, %sEnd01...).' % (prefix, prefix, prefix, prefix))
    return chain_kit(pieces), end


def lay_chain(g, line, prof, i0, i1, K, rng, ends):
    """Short pieces end to end over line[i0..i1] (K['chain']), each along the line's chord over its own length,
    pitched with the ground (the profile) and turned a degree or so at random; the longest one that fits where the
    line runs straight (within CHAIN_FIT of its chord), a random one of that length; the last one ends at the
    stretch's end, over the one before. K['chain_end'] at each end of the road (ends), turned out of it."""
    pieces = K['chain']
    cum = [0.0]
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        cum.append(cum[-1] + math.hypot(x1 - x0, y1 - y0))

    def at(s):
        s = max(0.0, min(cum[-1], s))
        k = bisect.bisect_right(cum, s) - 1
        k = max(0, min(len(line) - 2, k))
        f = (s - cum[k]) / max(1e-9, cum[k + 1] - cum[k])
        (x0, y0), (x1, y1) = line[k], line[k + 1]
        return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, prof[k][0] + (prof[k + 1][0] - prof[k][0]) * f

    def stray(s0, s1):
        (xa, ya, _), (xb, yb, _) = at(s0), at(s1)
        dx, dy = xb - xa, yb - ya
        L = math.hypot(dx, dy) or 1.0
        worst = 0.0
        for k in range(bisect.bisect_left(cum, s0), bisect.bisect_right(cum, s1)):
            x, y = line[k]
            worst = max(worst, abs((x - xa) * dy - (y - ya) * dx) / L)
        return worst
    out = []

    def put(p, s0, s1, kind):
        xa, ya, za = at(s0)
        xb, yb, zb = at(s1)
        hx, hy = xb - xa, yb - ya
        L = math.hypot(hx, hy) or 1.0
        hx, hy = hx / L, hy / L
        span = max(1.0, s1 - s0)
        pitch = (zb - za) / span
        zm = max(at((s0 + s1) / 2)[2], (za + zb) / 2)
        yaw = math.radians(rng.uniform(-CHAIN_YAW, CHAIN_YAW)) if CHAIN_YAW else 0.0
        c, sn = math.cos(yaw), math.sin(yaw)
        hx, hy = hx * c + hy * sn, -hx * sn + hy * c
        out.append({'base': p['key'], 'p': [(xa + xb) / 2, (ya + yb) / 2, zm - p['sink']] + list(road_turn(hx, hy, pitch)),
                    'len': p['length'], 'kind': kind, 'h': (hx, hy), 'pitch': pitch, 'half_w': p['half_width'],
                    'bed': zm})
    s, end = cum[i0], cum[i1]
    shortest = min(p['length'] for p in pieces)
    lengths = sorted({p['length'] for p in pieces}, reverse=True)
    for _ in range(20000):
        if end - s < shortest * 0.25:
            break
        L = next((L for L in lengths if L <= max(shortest, end - s) and stray(s, min(end, s + L)) <= CHAIN_FIT), shortest)
        p = rng.choice([q for q in pieces if q['length'] == L])
        s0 = s if s + L <= end else max(cum[i0], end - L)
        put(p, s0, s0 + L, 'chain')
        s = s0 + L
    E = K.get('chain_end')
    if E and out:
        # (past each end of the road: the way the first / last piece runs, on its plane, turned out of the road)
        for at_start, q in ((True, out[0]), (False, out[-1])):
            if not ends[0 if at_start else 1]:
                continue
            hx, hy = q['h']
            sign = -1.0 if at_start else 1.0
            reach = q['len'] / 2 + E['length'] / 2
            x, y = q['p'][0] + sign * hx * reach, q['p'][1] + sign * hy * reach
            bed = q['bed'] + sign * q['pitch'] * reach
            ex, ey, pitch = (-hx, -hy, -q['pitch']) if at_start else (hx, hy, q['pitch'])
            if E['flip']:                                   # (its +Y into the road: steps up onto it)
                ex, ey, pitch = -ex, -ey, -pitch
            out.append({'base': E['key'], 'p': [x, y, bed - E['sink']] + list(road_turn(ex, ey, pitch)),
                        'len': E['length'], 'kind': 'chain_end', 'h': (ex, ey), 'pitch': pitch,
                        'half_w': E['half_width'], 'bed': bed})
    return out


def lay_chunks(g, line, i0, i1, K, rng, width):
    out = []
    if not K['chunks']:
        return out
    s = rng.uniform(0.3, 1.0) * CHUNK_EVERY
    total = (i1 - i0) * SAMPLE
    while s < total:
        k = i0 + int(s / SAMPLE)
        j = min(len(line) - 1, k + 1)
        hx, hy, _ = _chord(line, max(0, k - 1), j)
        off = rng.uniform(-0.3, 0.3) * width
        x, y = line[k][0] + hy * off, line[k][1] - hx * off
        out.append({'base': rng.choice(K['chunks']), 'x': x, 'y': y, 'turn': rng.uniform(0, 2 * math.pi), 'kind': 'chunk'})
        s += CHUNK_EVERY * rng.uniform(0.6, 1.4)
    return out


# ---------- the beds: where the ground is brought to ----------

def _lay_stones(g, body, line, runs, seed, report, changes, placed):
    """A road of stones (stoneroad.py): the stones on the bedded ground along each dry stretch, one mesh a stretch a
    cell with its far versions, a Static each (made with the road, the same Undo) placed at the cell's middle. Preview
    counts them and makes nothing."""
    opts = body.get('stones') if isinstance(body.get('stones'), dict) else {}
    keep = float(opts.get('keep') if opts.get('keep') is not None else 0.85)
    if not 0.2 <= keep <= 1.0:
        raise RoadError('stones.keep is the share of stones still there: 0.2 (all but gone) to 1 (as near a town).')
    tex = opts.get('texture') or stoneroad.TEX
    nrm = opts.get('normal') or (stoneroad.NRM if tex == stoneroad.TEX else '')
    size = g.size
    made, count = [], 0
    for n, (i0, i1) in enumerate(runs):
        part = line[i0:i1 + 1]
        if len(part) < 2:
            continue
        sts = stoneroad.stones(part, lambda x, y: g.at(x, y), keep=keep, seed=seed * 7919 + n)
        count += len(sts)
        for (cx, cy), grp in sorted(stoneroad.by_cell(sts, size).items()):
            made.append((n, part, cx, cy, grp))
    report['stones'] = count
    report['stone_meshes'] = len(made)
    if body.get('preview') or not made:
        return
    import assets
    import recordserve
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise RoadError('Start a plugin first (File › New plugin…): a road of stones makes its own models.')
    folder = assets.safe_stem(plugin.rsplit('.', 1)[0])
    fid = recordserve.blank_template('STAT')
    if fid is None:
        raise RoadError('The game has no Static record to start the stones\' records from.')
    have = dict(S.ED.meta.get('$assets') or {})
    stem = re.sub(r'[^A-Za-z0-9_]', '', str(opts.get('name') or folder + 'RoadStones'))[:60] or 'RoadStones'
    k = 1
    keys = []
    for n, part, cx, cy, grp in made:
        while True:
            edid = '%s%03d' % (stem, k)
            k += 1
            if not S._edid_taken(edid) and not any(e.get('EDID') == edid for e in changes.values() if isinstance(e, dict)):
                break
        oz = round(sum(st['c'][2] for st in grp) / len(grp))
        origin = (cx * size + size / 2, cy * size + size / 2, oz)
        data, _shapes = stoneroad.mesh(edid, grp, origin, tex, nrm)
        rel = 'meshes\\%s\\roads\\%s.nif' % (folder, edid)
        assets._stage(rel, data)
        have[assets.norm(rel)] = True
        e = {'_from': S.GD.key(fid), '_type': 'STAT', 'EDID': edid,
             'MODL': {'path': rel[len('meshes\\'):], 'obnd': assets.bounds(data)}}
        fars = stoneroad.far(edid, part, grp, origin, tex)
        if fars:
            for lv, b in zip((4, 8, 16), fars):
                fr = 'meshes\\%s\\roads\\far\\%s_%d.nif' % (folder, edid, lv)
                assets._stage(fr, b)
                have[assets.norm(fr)] = True
                e['MNAM.%d' % lv] = fr[len('meshes\\'):]
            e['_rflags'] = 0x8000                          # (has distant LOD)
        rkey = S.ED.new_record_key()
        changes['%' + rkey] = recordserve._laid('STAT', fid, e, e)
        keys.append(rkey)
        c = g.cells.get((cx, cy)) or g.cell(cx, cy)
        if c and c.get('cell'):
            placed.append((c['cell'], {'base': rkey, 'p': [origin[0], origin[1], origin[2], 0.0, 0.0, 0.0],
                                       'kind': 'stones'}))
    changes['$assets'] = have
    assets._MESHES.clear()
    report['stone_records'] = keys


def _beds(pieces, line, prof, path_runs, width):
    """[(x, y, hx, hy, half length, half width, z at the middle, rise a unit along)]: each road piece's land plane
    (SUNK under its origin), and a painted path's short pieces of flat ground."""
    out = []
    for p in pieces:
        if p['kind'] in ('road', 'end'):
            hl = p['len'] / 2 if p['kind'] == 'road' else 380.0
            out.append((p['p'][0], p['p'][1], p['h'][0], p['h'][1], hl, HALF_W, p['p'][2] - SUNK, p['pitch']))
        elif p['kind'] in ('chain', 'chain_end'):
            out.append((p['p'][0], p['p'][1], p['h'][0], p['h'][1], p['len'] / 2, p['half_w'], p['bed'], p['pitch']))
    for i0, i1 in path_runs:
        for k in range(i0, i1, 2):
            j = min(i1, k + 2)
            hx, hy, L = _chord(line, k, j)
            mx, my = (line[k][0] + line[j][0]) / 2, (line[k][1] + line[j][1]) / 2
            out.append((mx, my, hx, hy, L / 2 + 8, width / 2, (prof[k][0] + prof[j][0]) / 2, (prof[j][0] - prof[k][0]) / max(1.0, L)))
    return out


def bed_ground(g, beds, even=False, shoulder=None):
    """The land brought to the beds: {(cx, cy): new heights}; the most cut and filled. even: a bench's ground, where
    beds overlap their mean, to the nearest 8 (not a road's: under its pieces' tops, rounded up). shoulder: a bench's
    shoulders, wide enough that a face stays under `shoulder` (its slope, rise over run) as far as the hill's own slope
    across allows, and where two benches' shoulders meet (switchback legs) blended between them, not stepped; a road's
    are as wide as its cut or fill is high, 1.2 times."""
    pt = 128.0
    under, near = {}, {}
    for (x, y, hx, hy, hl, hw, z, rise) in beds:
        # (how deep the cut or fill is here sets how wide the shoulders are)
        worst = 0.0
        for lx, ly in ((0, 0), (hw, hl), (-hw, hl), (hw, -hl), (-hw, -hl)):
            gz = g.at(x + hy * lx + hx * ly, y - hx * lx + hy * ly, new=False)
            if gz is not None:
                worst = max(worst, abs(z + rise * ly - gz))
        if shoulder is None:
            sw = max(FADE, min(FADE_MOST, worst * 1.2))
        else:
            # (smoothed, a shoulder's steepest is 1.5 times its mean, and the hill's own slope across adds to it)
            gr = g.at(x + hy * (hw + 256), y - hx * (hw + 256), new=False)
            gl_ = g.at(x - hy * (hw + 256), y + hx * (hw + 256), new=False)
            across = abs(gr - gl_) / (2 * (hw + 256)) if gr is not None and gl_ is not None else 0.0
            sw = max(FADE, min(2 * FADE_MOST, worst * 1.5 / max(0.2, shoulder - across)))
        reach = FLAT + sw
        rad = math.hypot(hl, hw) + reach
        for gy in range(int(math.ceil((y - rad) / pt)), int(math.floor((y + rad) / pt)) + 1):
            for gx in range(int(math.ceil((x - rad) / pt)), int(math.floor((x + rad) / pt)) + 1):
                dx, dy = gx * pt - x, gy * pt - y
                ly = dx * hx + dy * hy                  # (along)
                lx = dx * hy - dy * hx                  # (to the right)
                ox = max(0.0, abs(lx) - hw)
                oy = max(0.0, abs(ly) - hl)
                d = math.hypot(ox, oy)
                if d >= reach:
                    continue
                want = z + rise * max(-hl, min(hl, ly))
                if d <= FLAT:
                    u = under.setdefault((gx, gy), ([], []))
                    u[0].append(want)
                    if abs(lx) <= hw - (HALF_W - STONE_W) + 64 and abs(ly) <= hl:
                        u[1].append(want)               # (under its stone, not only its verge)
                elif shoulder is not None:
                    t = (d - FLAT) / sw
                    w = 1 - t * t * (3 - 2 * t)
                    acc = near.setdefault((gx, gy), [0.0, 0.0, 0.0])
                    acc[0] += w
                    acc[1] += w * want
                    acc[2] = max(acc[2], w)
                else:
                    was = near.get((gx, gy))
                    if was is None or (d - FLAT) / sw < was[0]:
                        near[(gx, gy)] = ((d - FLAT) / sw, want)
    new = {}
    cut = fill = 0.0
    for key in set(under) | set(near):
        homes = g.homes(*key)
        if not homes:
            continue
        (cx, cy), i = homes[0]
        now = g.heights(cx, cy, new=False)[i]
        if key in under:
            # (where pieces overlap, as high as the highest wants but never within LEEWAY of the lowest one's top:
            # each piece's top stands TOP + SUNK over its own plane, so nothing pokes through and few sides show)
            ws, stone = under[key]
            if even:
                v = round(sum(ws) / len(ws) / 8.0) * 8.0
                if abs(v - now) >= 4:
                    cut, fill = max(cut, now - v), max(fill, v - now)
                    for (hx_, hy_), j in homes:
                        if (hx_, hy_) not in new:
                            new[(hx_, hy_)] = list(g.heights(hx_, hy_, new=False))
                        new[(hx_, hy_)][j] = v
                continue
            cap = min(stone or ws) + TOP + SUNK - LEEWAY
            v = min(max(ws), cap)
            up = math.ceil(v / 8.0) * 8.0           # (land goes in steps of 8: rounded up while it stays under)
            v = up if up <= cap else math.floor(v / 8.0) * 8.0
        elif shoulder is not None:
            sw_, swant, most = near[key]
            if sw_ <= 0:
                continue
            v = round((now + (swant / sw_ - now) * most) / 8.0) * 8.0
        else:
            t, want = near[key]
            w = 1 - t * t * (3 - 2 * t)
            v = round((now + (want - now) * w) / 8.0) * 8.0
        if abs(v - now) < 4:
            continue
        if key in under:
            cut, fill = max(cut, now - v), max(fill, v - now)
        for (hx_, hy_), j in homes:
            if (hx_, hy_) not in new:
                new[(hx_, hy_)] = list(g.heights(hx_, hy_, new=False))
            new[(hx_, hy_)][j] = v
    return new, cut, fill


def _noise(seed):
    """Smooth value noise in 0..1 over the ground (two octaves), the same for a seed: f(x, y, wave)."""
    def h(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 2147483647) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

    def one(x, y):
        i, j = math.floor(x), math.floor(y)
        fx, fy = x - i, y - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b, c, d = h(i, j), h(i + 1, j), h(i, j + 1), h(i + 1, j + 1)
        return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy

    def f(x, y, wave):
        return (one(x / wave, y / wave) * 0.67 + one(x / wave * 2.7 + 17.3, y / wave * 2.7 - 5.1) * 0.33)
    return f


def verges(areas, seed=1):
    """How strongly the road's dirt and its gravel patches show at each land point beside the road: areas
    [(x, y, hx, hy, half length, core, out)] (a strip along a piece: the dirt full to `core` from its middle line,
    fading to nothing by about `out`, its edge pushed in and out along the road by noise, VERGE_WAVE across). ->
    ({(gx, gy): dirt}, {(gx, gy): patch})."""
    pt = 128.0
    nz = _noise(seed)
    dirt, patch = {}, {}
    for (ax, ay, hx, hy, hl, core, out) in areas:
        reach = out * 1.35 + pt
        r = math.hypot(hl, reach)
        for gy in range(int(math.ceil((ay - r) / pt)), int(math.floor((ay + r) / pt)) + 1):
            for gx in range(int(math.ceil((ax - r) / pt)), int(math.floor((ax + r) / pt)) + 1):
                x, y = gx * pt, gy * pt
                dx, dy = x - ax, y - ay
                along = dx * hx + dy * hy
                if abs(along) > hl + 64:
                    continue
                d = abs(dx * hy - dy * hx)
                if d > reach:
                    continue
                if d <= core:
                    m = 1.0
                else:
                    edge = core + (out - core) * (0.35 + 1.0 * nz(x, y, VERGE_WAVE))
                    t = (edge - d) / max(64.0, (out - core) * 0.45)
                    m = max(0.0, min(1.0, 0.5 + t))
                    m = m * m * (3 - 2 * m)
                    m *= 0.55 + 0.45 * nz(x + 911.0, y - 377.0, VERGE_WAVE * 0.4)    # (worn thin in places)
                if m > dirt.get((gx, gy), 0.0):
                    dirt[(gx, gy)] = m
                # (gravel where the dirt gives out: patches, not a band)
                band = max(0.0, 1 - abs(d - (core + out) / 2) / max(64.0, (out - core) * 0.6))
                pm = band * max(0.0, min(1.0, (nz(x - 4001.0, y + 2003.0, VERGE_WAVE * 0.6) - 0.52) * 3.0)) * 0.8
                if pm > patch.get((gx, gy), 0.0):
                    patch[(gx, gy)] = pm
    return dirt, patch


def paint_masks(g, cells_q, masks, tex_of):
    """Textures painted over the ground by masks [(key, {(gx, gy): strength 0..1})], in order (each over the ones
    before): {(cx, cy): quarters}, starting from cells_q's quarters where it has them."""
    import landgen
    touched = {}
    for key, mask in masks:
        for (gx, gy), m in mask.items():
            if m <= 0.01:
                continue
            for (cx, cy), _i in g.homes(gx, gy):
                touched.setdefault((cx, cy), set()).add((gx, gy))
    out = dict(cells_q)
    for (cx, cy), pts in touched.items():
        c = g.cell(cx, cy)
        qs = list(out.get((cx, cy)) or c['land']['q'])
        for q in range(4):
            qi, qj = cx * 32 + (q & 1) * 16, cy * 32 + (q >> 1) * 16
            hits = [(r, k) for r in range(17) for k in range(17) if (qi + k, qj + r) in pts]
            if not hits:
                continue
            fr = landgen.quarter_fractions(qs[q])
            if not fr:
                continue
            for key, mask in masks:
                for r, k in hits:
                    m = mask.get((qi + k, qj + r), 0.0)
                    if m <= 0.01:
                        continue
                    i = r * 17 + k
                    for kk in fr:
                        fr[kk][i] *= (1 - m)
                    fr.setdefault(key, [0.0] * 289)[i] += m
            qs[q] = landgen.compose(fr, tex_of)
        out[(cx, cy)] = qs
    return out


def paint(g, cells_q, line, runs, width, tex_key, tex_of, seed=1):
    """A road texture painted along the path runs: {(cx, cy): quarters}. Its edges broken as the game's verges are
    (verges): full over most of the path's width, fading out unevenly past it."""
    areas = []
    for i0, i1 in runs:
        for k in range(i0, i1):
            hx, hy, L = _chord(line, k, k + 1)
            mx, my = (line[k][0] + line[k + 1][0]) / 2, (line[k][1] + line[k + 1][1]) / 2
            areas.append((mx, my, hx, hy, L / 2 + 8, width * 0.4, width * 0.7))
    dirt, _patch = verges(areas, seed)
    return paint_masks(g, cells_q, [(tex_key, dirt)], tex_of)


def pokes(t, surface):
    """Whether a placed thing's model reaches up through the road's top (by the model's plan: each 64 square's lowest
    and highest point, landserve._plan), not only lies under it or hangs high over it."""
    import agenttools
    import landlearn
    import landserve
    import meshmerge
    p = t['p']
    b = agenttools._box(S.GD, t.get('bkey'), p, t.get('s'))
    if not b:
        return False
    model = landlearn._norm(t.get('model'))
    plan = landserve._plan(model) if model else None
    sc = float(t.get('s') or 1.0)
    R = meshmerge.euler_matrix(*p[3:6])
    cols = {}
    for x, y, zlo, zhi in plan or ():
        cols[(int(x // landserve.FOOT_SPACING), int(y // landserve.FOOT_SPACING))] = (zlo, zhi)
    for i in range(int(b[0] // 512), int(b[3] // 512) + 1):
        for j in range(int(b[1] // 512), int(b[4] // 512) + 1):
            for x, y, z in surface.get((i, j), ()):
                if not (b[0] <= x <= b[3] and b[1] <= y <= b[4]) or z > b[5] + 16 or z < b[2] - 300:
                    continue
                if not cols:
                    return True                     # (no plan to go by: its box reaches the road)
                d = (x - p[0], y - p[1], z - p[2])
                lx = (R[0][0] * d[0] + R[1][0] * d[1] + R[2][0] * d[2]) / sc
                ly = (R[0][1] * d[0] + R[1][1] * d[1] + R[2][1] * d[2]) / sc
                lz = (R[0][2] * d[0] + R[1][2] * d[1] + R[2][2] * d[2]) / sc
                col = cols.get((int(lx // landserve.FOOT_SPACING), int(ly // landserve.FOOT_SPACING)))
                if col and col[1] > lz + 16 / sc and col[0] < lz + 300 / sc:
                    return True
    return False


def top_over(g, p):
    """How far the highest point of a road piece's stone top stands over the land under it (the piece turned as
    placed): over SHOWING its side shows."""
    import meshmerge
    R = meshmerge.euler_matrix(*p['p'][3:6])
    hl = p['len'] / 2 - 128
    worst = -1e9
    for lx in (-STONE_W, 0.0, STONE_W):
        for ly in (-hl, -hl / 2, 0.0, hl / 2, hl):
            w = meshmerge._app(R, (lx, ly, TOP))
            gz = g.at(p['p'][0] + w[0], p['p'][1] + w[1])
            if gz is not None:
                worst = max(worst, p['p'][2] + w[2] - gz)
    return worst


# ---------- the whole ----------

def plan(body):
    """Everything worked out, nothing changed: (report, changes for ED.apply, [(cell key, piece)] to place)."""
    import agenttools
    import landlearn
    GD = S.GD
    world = body.get('world')
    if not world:
        raise RoadError('Give the world (its key, or an outdoor cell\'s key).')
    if not str(world).startswith('+C'):
        fid = GD.from_key(world)
        if GD.forms.get(fid, (0, None))[1] is None:
            raise RoadError('%s isn\'t in the load order.' % world)
        if GD.forms[fid][1].tag == 'CELL':
            w = GD.ext_cells.get(fid)
            if w is None:
                raise RoadError('%s is an interior: roads go outside.' % world)
            world = GD.key(w)
        elif GD.forms[fid][1].tag != 'WRLD':
            raise RoadError('%s isn\'t a worldspace.' % world)
    elif '|' in world:
        world = world.split('|')[0]
    pts = [_point_of(p) for p in (body.get('points') or [])]
    if len(pts) < 2:
        raise RoadError('Give at least two points: [[x, y], [x, y], ...] (or place keys).')
    kind = body.get('kind') or 'road'
    if kind not in ('road', 'path', 'stones'):
        raise RoadError('kind is road (the game\'s road pieces), path (painted dirt with stones along it) or stones (an '
                        'old paved road of single worn stones, made for this road).')
    grade = float(body.get('max_grade') or GRADE)
    if not 0.03 <= grade <= 0.6:
        raise RoadError('max_grade is rise over run: 0.03 to 0.6 (0.2 is about 11 degrees).')
    floating = bool((body.get('kit') or {}).get('float'))
    wade = float(body['wade']) if body.get('wade') is not None else (FLOAT_WADE if floating else WADE)
    width = float(body.get('width') or (STONES_W if kind == 'stones' else PATH_W))
    follow = body.get('follow', True) is not False
    clear = body.get('clear', True) is not False
    seed = int(body.get('seed') or 1)
    rng = random.Random(seed)
    g = Ground(world)
    # 1. the line (a way too steep for the grade zigzags up in switchbacks: legs at the grade, level landings)
    import slopeserve
    fixed, turns, legs = {}, [], 0
    if follow:
        radius = float(body.get('turn_radius') or slopeserve.HAIRPIN_R)
        parts = []
        for a, b in zip(pts, pts[1:]):
            try:
                way = find_way(g, a, b, wade, grade)
            except NoWay:
                # (a cliff: no way at the grade over the ground, but switchbacks may climb it. Black Marsh, 11 Dec 2026:
                # Stormhold's road up a 63-degree face was refused here before a switchback was tried)
                if body.get('switchbacks', True) is False:
                    raise
                way = [a, b]
            d = None
            if body.get('switchbacks', True) is not False:
                za, zb = g.at(*a), g.at(*b)
                wl = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(way, way[1:]))
                if za is not None and zb is not None and abs(zb - za) > grade * wl * 1.02:
                    # (legs along the hill as it is, at the grade; on ground too broken for that, the even zigzag)
                    try:
                        d = slopeserve.trace_switchbacks(g, a, b, grade * 0.95, radius)
                    except slopeserve.SlopeError:
                        d = slopeserve.switchback_design(za, zb, a, b, grade * 0.95, radius)
            parts.append(('zig', d) if d else ('way', way))
        line, length = [], 0.0
        for kind_, d in parts:
            if kind_ == 'way':
                seg, L = resample(smooth(d, 5))
                seg = eased(g, seg, wade)
                zseg, tseg = None, []
            else:
                seg, zseg, tseg, L = slopeserve.resample_design(d)
                legs += d['legs']
            off = len(line) - 1 if line else 0
            if line:
                seg, zseg = seg[1:], (zseg[1:] if zseg else None)
                off = len(line) - 1
            base = len(line)
            line += seg
            if zseg:
                for i, z in enumerate(zseg):
                    fixed[base + i] = z
                for j0, j1, c, r in tseg:
                    turns.append((max(0, j0 + off), j1 + off, c, r))
            length += L
    else:
        line0 = smooth(pts, 2) if len(pts) > 2 else pts
        line, length = resample(line0)
        if kind != 'path':
            # (road pieces turn ~20 degrees each at most; a painted path has none, and keeps its line as given:
            # easing opened a mountain track's tight hairpins out across the slope)
            line = eased(g, line, wade)
    if length < 256:
        raise RoadError('That\'s too short for a road: the points are %.0f apart.' % length)
    if length > MAX_LENGTH:
        # (the way found is kept: its points every ~25 cells, to lay it in stretches)
        n = int(math.ceil(length / (MAX_LENGTH * 0.85)))
        stops = [line[min(len(line) - 1, int(round(k * (len(line) - 1) / n)))] for k in range(n + 1)]
        raise RoadError('That\'s %.0f long: lay at most ~30 cells (%d) in one go. The way found, in %d stretches: %s.'
                        % (length, MAX_LENGTH, n, ', '.join('[%.0f, %.0f]' % p for p in stops)))
    size = g.size
    near_of = lambda line: sorted({(int(math.floor((x + dx) / size)), int(math.floor((y + dy) / size)))
                                   for x, y in line[::4] + line[-1:] for dx in (-2000, 0, 2000) for dy in (-2000, 0, 2000)})
    near_cells = near_of(line)
    g.load(near_cells, things=True)
    if follow and not fixed:
        # (houses, walls and big rocks on the way: gone round, once)
        blocked = _blocked(g, near_cells, pts)
        if any((int(round(x / ROUTE_STEP)), int(round(y / ROUTE_STEP))) in blocked for x, y in line):
            way = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                way += find_way(g, a, b, wade, grade, blocked)[1:]
            line, length = resample(smooth(way, 5))
            line = eased(g, line, wade)
            near_cells = near_of(line)
            g.load(near_cells, things=True)
    prof = profile(g, line, grade, fixed)
    runs = stretches(prof)
    deepest = max((p[2] for p in prof), default=0.0)
    if deepest > wade:
        k = max(range(len(prof)), key=lambda k: prof[k][2])
        raise RoadError('The line crosses water %.0f deep at %.0f, %.0f (boardwalks go over %d at most): go round '
                        '(follow: true finds a way), raise wade, or give a kit that floats (kit.float).'
                        % (deepest, line[k][0], line[k][1], wade))
    # 2. the look
    look = body.get('look') or 'auto'
    if look == 'auto':
        votes = {}
        for xy in near_cells:
            for t in (g.cells.get(xy) or {}).get('things') or []:
                if 'landscape\\roads\\' in (t.get('model') or '').lower():
                    s = _suffix_of(t.get('base'))
                    votes[s] = votes.get(s, 0) + 1
        suf = max(votes, key=votes.get) if votes else ''
        look = next((k for k, v in LOOKS.items() if v == suf), 'stone')
    suf = LOOKS.get(look, '')
    if look in LOOKS:
        K = kit(suf)
    else:
        try:
            K = custom_kit(look)
        except RoadError:
            if not (body.get('kit') or {}).get('chain'):
                raise
            K = {'straight': None, 'long': [], 'end': None, 'walk': None, 'chunks': []}   # (a chained set alone)
    for part, key in (body.get('kit') or {}).items():          # (pieces named one by one: record keys)
        if part not in ('straight', 'long', 'end', 'walk', 'chunks', 'float', 'float_end', 'chain', 'chain_end'):
            raise RoadError('kit parts are straight, long, end, walk and chunks (record keys), float / float_end '
                            '(a causeway that floats: [{key, length, turn}], and the ramp onto land), and chain / '
                            'chain_end (short pieces end to end on the ground: [{key, length, half_width}] or a set\'s '
                            'editor-ID start, and the piece at each end).')
        if part == 'chain':
            if not key:
                continue
            if isinstance(key, str):                # (a set by its editor IDs' start: sizes from the bounds)
                K['chain'], end_ = chain_set(key)
                if end_ and not (body.get('kit') or {}).get('chain_end'):
                    K['chain_end'] = end_
            else:
                K['chain'] = chain_kit(key)
            continue
        if part == 'chain_end':
            K['chain_end'] = chain_kit([key], 'chain_end')[0] if key else None
            continue
        if part == 'float':
            if not key:
                continue
            if isinstance(key, str):                # (a set by its editor IDs' start: lengths and turns from the names)
                K['float'], ramp = float_set(key)
                if ramp and not (body.get('kit') or {}).get('float_end'):
                    K['float_end'] = ramp
            else:
                K['float'] = float_kit(key)
        elif part == 'float_end':
            K['float_end'] = float_kit([key])[0] if key else None
        else:
            K[part] = list(key) if part in ('long', 'chunks') else key
    roll = float(body['float_roll']) if body.get('float_roll') is not None else FLOAT_ROLL
    bob = float(body['float_bob']) if body.get('float_bob') is not None else FLOAT_BOB
    if not (0 <= roll <= 15 and 0 <= bob <= 32):
        raise RoadError('float_roll is 0 to 15 degrees, float_bob 0 to 32.')
    if kind == 'road' and not K['straight'] and not K.get('chain'):
        raise RoadError('The game\'s road pieces (RoadStraight01) aren\'t in the load order.')
    # 3. the pieces
    pieces, chunks, path_runs = [], [], []
    for n, (wet, i0, i1) in enumerate(runs):
        if wet:
            if K.get('float'):
                pieces += lay_float(g, line, prof, i0, i1, K, rng, roll, bob)
            else:
                pieces += lay_wet(g, line, prof, i0, i1, K)
            continue
        ends = (True, True)
        if kind == 'road' and K.get('chain'):
            pieces += lay_chain(g, line, prof, i0, i1, K, rng, (i0 == 0, i1 == len(line) - 1))
        elif kind == 'road':
            for what, a, b, c in slopeserve.split_run(i0, i1, turns):
                if what == 'turn':
                    pieces += slopeserve.lay_turn(line, prof, a, b, K)
                elif b > a:
                    pieces += lay_dry(line, prof, a, b, K, rng, (a == i0, b == i1))
        elif kind == 'stones':
            path_runs.append((i0, i1))
        else:
            path_runs.append((i0, i1))
            if body.get('chunks', True) is not False:
                chunks += lay_chunks(g, line, i0, i1, K, rng, width)
    if any(p['kind'] == 'walk' for p in pieces) and not K['walk']:
        raise RoadError('The line crosses water and the game\'s boardwalk pieces aren\'t in the load order.')
    # 4. the ground brought to them
    beds = _beds(pieces, line, prof, path_runs, width)
    # (stones up a face: a narrow shelf with steep faces the rock covers, not the face laid back to 32 degrees over
    # whole cells; Black Marsh, 11 Dec 2026)
    new, cut, fill = bed_ground(g, beds, shoulder=(STONES_SHOULDER if kind == 'stones' else slopeserve.SHOULDER)
                                if fixed else None)
    g.new = new
    # (rock on faces steeper than the game leaves bare: along switchbacks, or the whole road with walls: true)
    walls_on = body.get('walls')
    if walls_on is not False and (fixed or walls_on):
        kit_ = slopeserve.rock_kit(g, near_cells, body.get('wall'))
        pieces += slopeserve.wall_pieces(g, line, [p[0] for p in prof], (width / 2 if kind == 'stones' else HALF_W) + FLAT,
                                         kit_, rng,
                                         None if walls_on else set(fixed))
    quarters = {}
    tex_key = None
    if kind == 'path' and path_runs:
        tex_key = body.get('texture')
        if not tex_key:
            by = {}
            for f, (_i, r) in GD.forms.items():
                if r.tag == 'LTEX':
                    by[(GD.edid(f) or '').lower()] = f
            tex_key = next((GD.key(by[e]) for e in PATH_TEX[suf] if e in by), None)
        if tex_key:
            import land
            cache = {}

            def tex_of(key):
                try:
                    return land.texture_of_fid(GD, GD.from_key(key), cache) or land.DEFAULT_TEXTURE
                except (KeyError, ValueError):
                    return land.DEFAULT_TEXTURE
            quarters = paint(g, {}, line, path_runs, width, tex_key, tex_of, seed)
    verge = body.get('verge', True)
    if kind in ('road', 'stones') and verge is not False:
        vk = verge if isinstance(verge, dict) else {}
        lt = {}
        for f, (_i, r) in GD.forms.items():
            if r.tag == 'LTEX':
                lt[(GD.edid(f) or '').lower()] = GD.key(f)
        dirt_key = vk.get('texture') or next((lt[e] for e in VERGE_TEX.get(suf, VERGE_TEX['']) if e in lt), None)
        patch_key = vk.get('patch', None)
        if patch_key is None:
            patch_key = next((lt[e] for e in VERGE_PATCH if e in lt), None)
        areas = []
        for p in pieces:
            if p['kind'] in ('road', 'end'):
                hl = p['len'] / 2 if p['kind'] == 'road' else 380.0
                areas.append((p['p'][0], p['p'][1], p['h'][0], p['h'][1], hl, HALF_W * VERGE_CORE, HALF_W * VERGE_OUT))
            elif p['kind'] in ('chain', 'chain_end'):
                w = float(vk.get('width') or 0) / 2 or p['half_w']
                areas.append((p['p'][0], p['p'][1], p['h'][0], p['h'][1], p['len'] / 2 + 16, w, w + 260.0))
        if kind == 'stones':
            for b in beds:              # (the stones' dirt: full to their edge and a little past, fading out unevenly)
                w = float(vk.get('width') or 0) / 2 or stoneroad.HW + 40.0
                areas.append((b[0], b[1], b[2], b[3], b[4] + 16, w, w + 300.0))
        if dirt_key and areas:
            import land
            cache = {}

            def tex_of(key):
                try:
                    return land.texture_of_fid(GD, GD.from_key(key), cache) or land.DEFAULT_TEXTURE
                except (KeyError, ValueError):
                    return land.DEFAULT_TEXTURE
            dirt, patch = verges(areas, seed)
            masks = [(dirt_key, dirt)] + ([(patch_key, patch)] if patch_key else [])
            quarters = paint_masks(g, quarters, masks, tex_of)
    # (chunks lie on the ground as it now is, leaning with it)
    for c in chunks:
        z = g.at(c['x'], c['y'])
        if z is None:
            continue
        e = 48.0
        zx = (g.at(c['x'] + e, c['y']) or z) - (g.at(c['x'] - e, c['y']) or z)
        zy = (g.at(c['x'], c['y'] + e) or z) - (g.at(c['x'], c['y'] - e) or z)
        hx, hy = math.sin(c['turn']), math.cos(c['turn'])
        along = (zx * hx + zy * hy) / (2 * e)
        lean = (zx * hy - zy * hx) / (2 * e)
        pieces.append({'base': c['base'], 'p': [c['x'], c['y'], z + 4.0] + list(road_turn(hx, hy, along, lean)),
                       'len': 200.0, 'kind': 'chunk', 'h': (hx, hy), 'pitch': along})
    # 5. what stands there
    road_area = [(p['p'][0], p['p'][1], p['h'][0], p['h'][1], p['len'] / 2 - 40, STONE_W) for p in pieces if p['kind'] in ('road', 'end')]
    road_area += [(b[0], b[1], b[2], b[3], b[4], b[5]) for b in beds if b[5] < HALF_W]       # (a path's width, chains)
    walk_area = [(p['p'][0], p['p'][1], p['h'][0], p['h'][1], 405.0, 120.0) for p in pieces if p['kind'] == 'walk']
    walk_area += [(p['p'][0], p['p'][1], p['h'][0], p['h'][1], p['len'] / 2, p['half_w']) for p in pieces
                  if p['kind'] in ('float', 'float_end')]

    def inside(x, y, areas, more=0.0):
        for (ax, ay, hx, hy, hl, hw) in areas:
            dx, dy = x - ax, y - ay
            if abs(dx * hx + dy * hy) <= hl + more and abs(dx * hy - dy * hx) <= hw + more:
                return True
        return False
    moves, cleared, in_way, crossed = [], [], [], 0
    surface = {}                # (the road's top: points every 128 along it, by the 512 square they lie in)
    for p in pieces:
        if p['kind'] not in ('road', 'end', 'walk', 'float', 'chain'):
            continue
        if p['kind'] == 'chain':
            hx, hy = p['h']
            x0, y0, z0 = p['p'][:3]
            for k in range(int(-(p['len'] / 2) // 128), int((p['len'] / 2) // 128) + 1):
                ly = k * 128.0
                for lx in (-p['half_w'] * 0.8, 0.0, p['half_w'] * 0.8):
                    x, y = x0 + hy * lx + hx * ly, y0 - hx * lx + hy * ly
                    surface.setdefault((int(x // 512), int(y // 512)), []).append((x, y, p['bed'] + p['pitch'] * ly))
            continue
        hx, hy = p['h']
        x0, y0, z0 = p['p'][:3]
        half = p['len'] / 2 - (40 if p['kind'] not in ('walk', 'float') else 0)
        across = ((-STONE_W * 0.8, 0.0, STONE_W * 0.8) if p['kind'] not in ('walk', 'float') else
                  (-p['half_w'], 0.0, p['half_w']) if p['kind'] == 'float' else (-100.0, 0.0, 100.0))
        top = TOP if p['kind'] not in ('walk', 'float') else (p['top'] if p['kind'] == 'float' else 6.0)
        for k in range(int(-half // 128), int(half // 128) + 1):
            ly = k * 128.0
            for lx in across:
                x, y = x0 + hy * lx + hx * ly, y0 - hx * lx + hy * ly
                surface.setdefault((int(x // 512), int(y // 512)), []).append((x, y, z0 + top + p['pitch'] * ly))
    for i0, i1 in path_runs:
        for k in range(i0, i1 + 1, 2):
            j = min(len(line) - 1, k + 1)
            hx, hy, _ = _chord(line, max(0, k - 1), j)
            for lx in (-width / 3, 0.0, width / 3):
                x, y = line[k][0] + hy * lx, line[k][1] - hx * lx
                z = g.at(x, y)
                if z is not None:
                    surface.setdefault((int(x // 512), int(y // 512)), []).append((x, y, z))

    def near_surface(t):
        b = agenttools._box(GD, t.get('bkey'), t['p'], t.get('s'))
        if not b:
            return False
        return any((i, j) in surface for i in range(int(b[0] // 512), int(b[3] // 512) + 1)
                   for j in range(int(b[1] // 512), int(b[4] // 512) + 1))
    changed_cells = set(new) | set(quarters)
    for xy in sorted(set(near_cells) | changed_cells):
        c = g.cells.get(xy) or {}
        for t in c.get('things') or []:
            p = t.get('p')
            if not p or t.get('state') == 'removed' or not t.get('key'):
                continue
            if not (xy[0] * size <= p[0] < (xy[0] + 1) * size and xy[1] * size <= p[1] < (xy[1] + 1) * size):
                continue
            model = (t.get('model') or '').lower()
            on_road = inside(p[0], p[1], road_area) or inside(p[0], p[1], walk_area)
            if 'landscape\\roads\\' in model:
                if on_road:
                    crossed += 1
                continue
            if not t.get('marker') and not t.get('actor') and not t.get('fx') and (on_road or near_surface(t)):
                # (only what reaches up through the new road's top, by its model's own shape: not what lies buried
                # under it, and not a tree whose crown only hangs over it)
                if pokes(t, surface):
                    if clear and landlearn.grows(t.get('type'), model):
                        cleared.append(t)
                        continue
                    in_way.append(t)
            if xy in new and not t.get('fx'):
                was = g.at(p[0], p[1], new=False)
                now = g.at(p[0], p[1])
                if was is None or now is None or abs(p[2] - was) > 160 or abs(now - was) < 0.5:
                    continue
                moves.append((t, [p[0], p[1], round(p[2] + now - was, 2)] + list(p[3:6])))
    # 6. checks: a road piece's top over the land it now stands on
    showing = 0
    for p in pieces:
        if p['kind'] == 'road':
            p['over'] = top_over(g, p)
            showing += p['over'] > SHOWING
    steep = max((abs(p['pitch']) for p in pieces if p['kind'] in ('road', 'chain')), default=0.0)
    rd = [p for p in pieces if p['kind'] == 'road']
    sharpest = max((abs((b['p'][5] - a['p'][5] + math.pi) % (2 * math.pi) - math.pi) for a, b in zip(rd, rd[1:])
                    if not a.get('turn') and not b.get('turn')
                    if math.hypot(b['p'][0] - a['p'][0], b['p'][1] - a['p'][1]) < 2000), default=0.0)
    if kind in ('path', 'stones'):
        steep = max((abs(prof[k + 1][0] - prof[k][0]) / SAMPLE for k in range(len(prof) - 1)), default=0.0)
    wet = [[round(line[i0][0]), round(line[i0][1]), round(line[i1][0]), round(line[i1][1]),
            round(max(p[2] for p in prof[i0:i1 + 1]))] for w, i0, i1 in runs if w]
    counts = {}
    for p in pieces:
        counts[p['kind']] = counts.get(p['kind'], 0) + 1
    def _what(t):
        return {'ref': t['key'], 'what': t.get('base') or t.get('name') or t.get('bkey'), 'at': [round(v) for v in t['p'][:3]]}
    report = {'world': world, 'kind': kind, 'look': look, 'length': round(length),
              'pieces': counts.get('road', 0) + counts.get('end', 0), 'boardwalks': counts.get('walk', 0),
              'floating': counts.get('float', 0) + counts.get('float_end', 0),
              'chained': counts.get('chain', 0) + counts.get('chain_end', 0),
              'chunks': counts.get('chunk', 0), 'walls': counts.get('wall', 0), 'switchback_turns': len(turns),
              'steepest': round(steep, 3),
              'sharpest_turn': round(math.degrees(sharpest), 1), 'most_cut': round(cut), 'most_fill': round(fill),
              'wet': wet, 'cells': len(changed_cells), 'changed_cells': sorted([x, y] for x, y in changed_cells),
              'moved': len(moves), 'cleared': len(cleared),
              'in_the_way': [_what(t) for t in in_way[:30]], 'in_the_way_count': len(in_way),
              'crosses_road_pieces': crossed, 'sides_showing': showing,
              'line': [[round(x), round(y)] for x, y in line[::8]] + [[round(line[-1][0]), round(line[-1][1])]],
              'plan': [{'base': p['base'], 'edid': _edid(p['base']), 'kind': p['kind'], **({'s': p['s']} if 's' in p else {}),
                        'p': [round(v, 2) for v in p['p'][:3]] + [round(v, 4) for v in p['p'][3:]],
                        **({'over': round(p['over'], 1)} if 'over' in p else {})} for p in pieces]}
    unplaced = [p for p in pieces if not g.placeable(p['p'][0], p['p'][1])]
    if unplaced:
        report['not_placed'] = len(unplaced)
    # 7. the changes, one Undo
    changes = {}
    for (cx, cy) in changed_cells:
        c = g.cells[(cx, cy)]
        L = c['land']
        h = new.get((cx, cy), L['h'])
        changes['#' + c['cell']] = {'h': [round(float(v), 2) for v in h], 'c': L.get('c'),
                                    'q': quarters.get((cx, cy), L['q']), 'hide': int(L.get('hide') or 0) & 0xF}
    for t, p in moves:
        cur = S._ref_state(t['key'])
        changes[t['key']] = dict(cur, p=[float(v) for v in p])
    for t in cleared:
        if t['key'].startswith('+'):
            changes[t['key']] = None
        else:
            cur = S.ED.get(t['key']) or S._game_state(t['key'])
            changes[t['key']] = dict(cur, removed=True)
    placed = []
    for p in pieces:
        if p in unplaced:
            continue
        cx, cy = int(math.floor(p['p'][0] / size)), int(math.floor(p['p'][1] / size))
        placed.append((g.cells[(cx, cy)]['cell'], p))
    if kind == 'stones':
        _lay_stones(g, body, line, path_runs, seed, report, changes, placed)
    return report, changes, placed


def lay(body):
    """POST /api/road {world, points: [[x, y] | place key, ...], kind: road | path, look: auto | stone | snow | reach |
    rift | a road set's editor-ID start (MyMod_RoadMud), kit {straight, long, end, walk, chunks: record keys; float: a
    causeway that floats, [{key, length (256), turn (degrees right, 0), top (14), half_width (100)}] or a set's editor-ID
    start (MyMod_Float: ...Straight01, ...BendR10, ...BendL05, ...Ramp01), float_end: its ramp onto land (key or
    {key, length})}, float_roll (1.5 degrees), float_bob (1.5), follow (find a way over the ground
    between the points: true), max_grade (0.2), wade (160, or any depth with a kit that floats: water this deep is
    crossed on boardwalks), width (a path's, 320), clear (plants and trees under the road taken up: true), chunks (a
    path's stones: true), verge (the ground beside a road painted as the game's are: its dirt under it fading out unevenly, gravel patches; false for none, or {texture, patch, width}: landscape texture keys and a ground kit's dirt width), seed, preview}: the game's road pieces laid along the line and the ground bedded under them,
    one Undo. preview: true changes nothing and returns the plan."""
    report, changes, placed = plan(body)
    if body.get('preview'):
        report['preview'] = True
        return report
    keys = []
    for cell, p in placed:
        k = S.ED.new_key()
        changes[k] = {'base': p['base'], 'cell': cell, 'p': [round(float(v), 4) for v in p['p']], 's': float(p.get('s', 1.0))}
        keys.append(k)
    if not changes:
        raise RoadError('Nothing to lay there.')
    S.nav_follow_ground(changes)
    what = 'Path' if report['kind'] == 'path' else 'Road'
    S.ED.apply(body.get('label') or '%s along a line (%d pieces, %.1f cells long)' % (
        what, len(keys), report['length'] / S.GD.CELL_SIZE), changes)
    report.pop('plan', None)
    report['keys'] = keys
    report['edits'] = S.ED.summary()
    return report


POST = {'/api/road': lay}

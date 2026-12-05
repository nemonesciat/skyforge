"""Furnish this room: fill the room round a point with what the game puts in that kind of place, where the game puts
it (survey.py's measurements; nothing made up): furniture against walls facing out as the game faces it, or out in
the room; what stands round it (chairs at a table); what sits on its surfaces (plates, tankards, bread on a table,
bottles on a shelf); things hung on the walls and from the ceiling. Never moves or covers what is already there.

The room is found from the point: the floor reached from it on a 32-unit grid without crossing a wall, a step up or
down of more than 20, or a door's way, at most MAX_SPAN across. How full: the share of that floor the furniture's
footprints cover (sparse 0.10, normal 0.17, full 0.26), else when nothing more fits.

Lights as the game lights its rooms: by each thing that gives light in the game (a chandelier, a lantern, a torch, a
brazier: lit in at least LIT of its places), one of the lights the game puts by it in this kind of place, where it
puts it; none within LIGHT_APART of another light. Then the kind's fill lights (lights by nothing), as many for what
was placed as the game has, at its height over the floor, where the room is darkest (farthest from every light).

Owned: the things the game's places of this kind own (their own owner or the cell's, in at least half of them) are
marked; in an inn, one of the beds the game's innkeepers rent out is the rented bed (the game's are owned as the
other things are: by the inn).

plan(...) returns the things to place ({base, p: [x, y, z, rx, ry, rz], s, owned, rented}); the server places them as
one Undo."""
import math
import random
import re

import survey

STEP = 32.0
MAX_SPAN = 1800.0          # (a room's floor at most this far from the point, each way)
FULLNESS = {'sparse': 0.10, 'normal': 0.17, 'full': 0.26}
HABIT = 0.25               # (a neighbour seen round at least this share of its furniture comes with it)
UNIQUE = 2                  # (a thing seen in fewer places of the kind than this is one place's own: a quest's chest)
DOOR_CLEAR = 110.0         # (kept clear round a door, and in front of it)
BIG_TYPES = {'FURN', 'CONT', 'ACTI', 'STAT', 'MSTT'}
LIT = 0.3                  # (a thing the game has a light by in at least this share of its places gets one)
LIGHT_APART = 100.0        # (no light placed this near another)
OWNED = 0.5                # (a thing owned in at least this share of the kind's places is owned)


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def _mode(d):
    return max(d, key=d.get) if d else None


QUEST_EDID = re.compile(r'^(?:[A-Z]{2,4}\d{2,3}|DLC\d\w*?\d{2}|dun|BYOH|CW|TG\d|DB\d|MG\d)|NoReset|Quest', re.I)


def _square_face(face):
    """Which of the four square ways a thing faces from its wall (0, 90, 180, 270): the game's measurements in 15s,
    gathered into quarters, the commonest quarter."""
    bins = [0, 0, 0, 0]
    for f, n in (face or {}).items():
        bins[int(round(int(f) / 90.0)) % 4] += n
    return 90 * bins.index(max(bins))


def _box(ob, p, s, shrink=0.0):
    """A thing's footprint in plan: its four corners (OBND turned and placed), or None."""
    if not ob:
        return None
    x1, y1, _z1, x2, y2, _z2 = ob
    x1, y1, x2, y2 = x1 * s + shrink, y1 * s + shrink, x2 * s - shrink, y2 * s - shrink
    if x2 <= x1 or y2 <= y1:
        return None
    c, sn = math.cos(p[5]), math.sin(p[5])
    # (the game turns clockwise: a local (x, y) is at (x cos + y sin, -x sin + y cos) in the world)
    return [(p[0] + x * c + y * sn, p[1] - x * sn + y * c) for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2))]


def _overlap(a, b):
    """Two convex footprints overlap (separating axes)."""
    for poly in (a, b):
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            nx, ny = y0 - y1, x1 - x0
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def _area(poly):
    n = len(poly)
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2


def _common(a, b):
    """The area two convex footprints share (a clipped by each edge of b)."""
    def ccw(p):
        s = sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
        return p if s > 0 else p[::-1]
    out, clip = ccw(list(a)), ccw(list(b))
    for i in range(len(clip)):
        (x0, y0), (x1, y1) = clip[i], clip[(i + 1) % len(clip)]
        inside = lambda p: (x1 - x0) * (p[1] - y0) - (y1 - y0) * (p[0] - x0) >= 0
        src, out = out, []
        for j in range(len(src)):
            p, q = src[j], src[(j + 1) % len(src)]
            if inside(q):
                if not inside(p):
                    out.append(_meet(p, q, (x0, y0), (x1, y1)))
                out.append(q)
            elif inside(p):
                out.append(_meet(p, q, (x0, y0), (x1, y1)))
        if not out:
            return 0.0
    return _area(out) if len(out) >= 3 else 0.0


def _meet(p, q, a, b):
    """Where line pq meets line ab."""
    dx, dy, ex, ey = q[0] - p[0], q[1] - p[1], b[0] - a[0], b[1] - a[1]
    d = dx * ey - dy * ex
    if abs(d) < 1e-12:
        return q
    t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / d
    return (p[0] + t * dx, p[1] + t * dy)


TUCK = 0.5                  # (a seat may stand at most this share of its footprint under its furniture: a chair at a table)
SMALL = 0.6                 # (what goes on a surface is at most this share of the surface's footprint, and not furniture)


def _cross(p, q, a, b):
    """Plan segments pq and ab cross."""
    def side(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    d1, d2 = side(a, b, p), side(a, b, q)
    d3, d4 = side(p, q, a), side(p, q, b)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def _blocked(room, p, q, z0, z1):
    """A wall between p and q (plan), between heights z0 and z1."""
    seen = set()
    for gx in range(int(math.floor(min(p[0], q[0]) / survey.CELL)), int(math.floor(max(p[0], q[0]) / survey.CELL)) + 1):
        for gy in range(int(math.floor(min(p[1], q[1]) / survey.CELL)), int(math.floor(max(p[1], q[1]) / survey.CELL)) + 1):
            for seg in room.side.get((gx, gy), ()):
                if id(seg) in seen:
                    continue
                seen.add(id(seg))
                ax, ay, bx, by, lo, hi = seg[:6]
                if hi < z0 or lo > z1:
                    continue
                if _cross(p, q, (ax, ay), (bx, by)):
                    return True
    return False


class Plan:
    def __init__(self, things, obnd_of, type_of, sv, geo, kind, fullness, seed):
        self.sv, self.geo, self.kind = sv, geo, kind
        self.obnd_of, self.type_of = obnd_of, type_of
        self.rng = random.Random(seed)
        self.target = FULLNESS.get(fullness, fullness if isinstance(fullness, (int, float)) else FULLNESS['normal'])
        self.room = survey.Room()
        self.kit = {}           # (the room's kit: its architecture's folders, by how many pieces)
        self.taken = []         # (footprints already on the floor: what's there, then what's placed)
        self.rugs = []          # (rugs and floor pelts: they keep apart from each other only)
        self.doors = []
        self.out = []
        self.lamps = []         # (lights there already: [x, y, z])
        for t in things:
            m = survey._norm(t.get('model'))
            if t.get('state') != 'removed' and t.get('type') == 'LIGH':
                self.lamps.append(list(t['p'][:3]))
            if t.get('state') == 'removed' or not m:
                continue
            ty = t.get('type')
            if t.get('door') or ty == 'DOOR':
                self.doors.append(t['p'])
            if ty in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS):
                self.room.add(geo.get(m), t['p'][:3], t['p'][3:6], t.get('s') or 1.0, None)
                f = m.rsplit('\\', 1)[0]
                self.kit[f] = self.kit.get(f, 0) + 1
            elif not t.get('marker') and not t.get('actor') and not t.get('fx'):
                if ty in BIG_TYPES:
                    self.room.add(geo.get(m), t['p'][:3], t['p'][3:6], t.get('s') or 1.0, ('old', t.get('key')), walls=False)
                ob = obnd_of(t.get('bkey'))
                b = _box(ob, t['p'], t.get('s') or 1.0, 2)
                if b:
                    (self.rugs if ob[5] - ob[2] <= 6 else self.taken).append(b)

    # ---- the room ----
    def find_floor(self, point):
        """The floor round the point: {(i, j): height} on the grid, and the start height."""
        x0, y0, z0 = point
        got = self.room.below(x0, y0, z0 + 60, arch=True)
        if got is None:
            raise ValueError("There's no floor under that point: look at the room's floor (or right-click it) and try again.")
        h0 = got[0]
        floor = {(0, 0): h0}
        todo = [(0, 0)]
        span = int(MAX_SPAN / STEP)
        while todo:
            i, j = todo.pop()
            h = floor[(i, j)]
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                k = (i + di, j + dj)
                if k in floor or abs(k[0]) > span or abs(k[1]) > span:
                    continue
                x, y = x0 + k[0] * STEP, y0 + k[1] * STEP
                b = self.room.below(x, y, h + 24)
                if b is None or b[1] is not None or abs(b[0] - h) > 20:
                    continue        # (no floor, a step, or the top of something standing there)
                top = self.room.above(x, y, b[0] + 1)
                if top is not None and top - b[0] < 140:
                    continue        # (too low to stand: under a stair, a shelf)
                if _blocked(self.room, (x0 + i * STEP, y0 + j * STEP), (x, y), h + 20, h + 110):
                    continue
                if any(math.hypot(x - d[0], y - d[1]) < DOOR_CLEAR and abs(b[0] - d[2]) < 150 for d in self.doors):
                    continue        # (a door's way stays clear, and the room doesn't run on through it)
                floor[k] = b[0]
                todo.append(k)
        self.origin = (x0, y0)
        self.floor = floor
        self.h0 = h0
        self.axis = self._axis()
        return floor

    def _axis(self):
        """The room's square: the way its walls run (0 to 90 degrees), weighted by length, from the walls round the
        floor found. Things out in the room line up with it; pillars' slanting faces don't count."""
        xs = [self.at(k)[0] for k in self.floor]
        ys = [self.at(k)[1] for k in self.floor]
        x0, x1, y0, y1 = min(xs) - 64, max(xs) + 64, min(ys) - 64, max(ys) + 64
        bins = [0.0] * 45
        seen = set()
        for segs in self.room.side.values():
            for seg in segs:
                ax, ay, bx, by, lo, hi = seg[:6]
                if id(seg) in seen or hi < self.h0 + 20 or lo > self.h0 + 110:
                    continue
                seen.add(id(seg))
                if not (x0 <= ax <= x1 and y0 <= ay <= y1):
                    continue
                ln = math.hypot(bx - ax, by - ay)
                a = math.degrees(math.atan2(by - ay, bx - ax)) % 90
                bins[int(a / 2) % 45] += ln
        k = bins.index(max(bins)) if max(bins) > 0 else 0
        return math.radians(k * 2 + 1 if 0 < k < 44 else 0)

    def _square(self, a):
        """A wall's outward angle on the room's square (None when it slants off it: a pillar's face)."""
        q = round((a - self.axis) / (math.pi / 2))
        sq = self.axis + q * math.pi / 2
        return sq if abs(survey._wrap(a - sq)) < 0.12 else None

    def at(self, k):
        return self.origin[0] + k[0] * STEP, self.origin[1] + k[1] * STEP

    def fits(self, box, z, parent=None, rug=False):
        """A footprint stands on this room's floor (each corner and the middle), crosses no wall, covers nothing (a
        rug: no other rug; it may lie under things)."""
        if box is None:
            return False
        cx, cy = sum(p[0] for p in box) / 4, sum(p[1] for p in box) / 4
        for x, y in box + [(cx, cy)]:
            k = (round((x - self.origin[0]) / STEP), round((y - self.origin[1]) / STEP))
            if k not in self.floor or abs(self.floor[k] - z) > 20:
                return False
        for i in range(4):
            if _blocked(self.room, (cx, cy), box[i], z + 20, z + 110):
                return False
        for other in (self.rugs if rug else self.taken):
            if other is not parent and _overlap(box, other):
                return False
        return True

    # ---- choosing ----
    def kit_share(self, b):
        """How much a base belongs with this room's kit: the share of the game's rooms of that kit that have it
        (None when the kit is too rare in the game to say)."""
        if not self.kit:
            return None
        kit = max(self.kit, key=self.kit.get)
        ck = (self.sv.get('bykit') or {}).get(kit)
        if not ck or ck['cells'] < 5:
            return None
        return ck['bases'].get(b, [0, 0])[0] / float(ck['cells'])

    def own_of_a_quest(self, b):
        """A thing made for one quest or one dungeon (its editor ID says so: MQ201…, DA05…, dun…, …NoReset):
        never furniture for a room of the user's."""
        edid = self.edid_of(b) if getattr(self, 'edid_of', None) else ''
        return bool(edid) and bool(QUEST_EDID.search(edid))

    def weight(self, b, share):
        """How likely a base is picked: how common it is in the kind, more so when rooms of this kit have it; none
        when the kit is known and its rooms never do (no Orc table in a Nord cottage)."""
        if self.own_of_a_quest(b):
            return 0.0
        k = self.kit_share(b)
        if k is None:
            return share
        return 0.0 if k == 0 else share * (0.25 + k)

    def candidates(self):
        """The kind's furniture (stands on the floor), with how often a place of the kind has it, and how many."""
        cn = self.sv['contents'].get(self.kind)
        if not cn:
            raise ValueError('Nothing learnt for that kind of place.')
        out = []
        for b, (cells, count) in cn['bases'].items():
            pl = self.sv['placement'].get(b)
            if not pl or pl['n'] < 3 or cells < UNIQUE or self.type_of(b) not in BIG_TYPES or not self.obnd_of(b):
                continue
            floor = self.on_floor(pl)
            if floor < 0.6 * pl['n'] or (_median(pl['h']) or 0) > 20:
                continue            # (mostly on something else, or up off the floor: surfaces and hanging, below)
            w = self.weight(b, cells / cn['cells'])
            if w > 0:
                out.append((b, w, count / cells, pl))
        return out

    def hung(self):
        """The kind's things hung on walls or from the ceiling: (base, share of places, how many, placement)."""
        cn = self.sv['contents'].get(self.kind) or {'bases': {}, 'cells': 1}
        out = []
        for b, (cells, count) in cn['bases'].items():
            pl = self.sv['placement'].get(b)
            if not pl or len(pl['hang']) < 3 or cells < UNIQUE or \
                    ((_median(pl['h']) or 0) <= 60 and self.on_floor(pl) > 0.3 * pl['n']):
                continue
            w = self.weight(b, cells / cn['cells'])
            if w > 0:
                out.append((b, w, count / cells, pl))
        return out

    def _wall_spot(self, pl, ob, s, rug=False):
        """A place against a wall, at the game's distance from it and facing as the game faces it, or None."""
        wd = _median(pl['wd']) or 30.0
        face = _square_face(pl['face'])
        keys = list(self.floor)
        for _try in range(40):
            k = self.rng.choice(keys)
            x, y = self.at(k)
            z = self.floor[k]
            ws = [(d, self._square(a)) for d, a in self.room.walls(x, y, z + 20, z + 110, 260)]
            ws = [w for w in ws if w[1] is not None]
            if not ws:
                continue
            d, a = ws[0]
            # (along the wall's outward direction, to the game's distance from it)
            x, y = x + math.cos(a) * (wd - d), y + math.sin(a) * (wd - d)
            rz = -(math.radians(face) + a - math.pi / 2)
            p = [x, y, z, 0.0, 0.0, rz]
            box = _box(ob, p, s, 4)
            if self.fits(box, z, rug=rug):
                return p, box
        return None

    def _open_spot(self, ob, s, rug=False):
        """A place out in the room, square to the nearest wall, or None."""
        keys = list(self.floor)
        for _try in range(40):
            k = self.rng.choice(keys)
            x, y = self.at(k)
            z = self.floor[k]
            a = self.axis
            rz = -(a - math.pi / 2) + self.rng.choice((0, 0.5, 1, 1.5)) * math.pi
            p = [x, y, z, 0.0, 0.0, rz]
            box = _box(ob, p, s, 4)
            if self.fits(box, z, rug=rug):
                return p, box
        return None

    def flat(self, b):
        """A rug or a floor pelt: no higher than a hand's breadth; things stand on it."""
        ob = self.obnd_of(b)
        return bool(ob) and ob[5] - ob[2] <= 6

    def on_floor(self, pl):
        """How many of a base's places are on the floor: on it, or on a rug or hay lying on it (OBND at most 8 high;
        the game's beds stand on hay and pelts half the time)."""
        n = 0
        for on, k in pl['on'].items():
            if on == 'floor':
                n += k
            elif on != 'none':
                ob = self.obnd_of(on)
                if ob and ob[5] - ob[2] <= 8:
                    n += k
        return n

    def put(self, base, p, s=1.0, box=None, what='furniture', parent=None):
        self.out.append({'base': base, 'p': [round(v, 3) for v in p], 's': s, 'what': what, 'parent': parent})
        if box:
            self.taken.append(box)

    def make(self, point):
        floor = self.find_floor(point)
        area = len(floor) * STEP * STEP
        if len(floor) < 12:
            raise ValueError('That room is too small to furnish (or the point isn\'t on its floor).')
        covered = 0.0
        cands = self.candidates()
        if not cands:
            raise ValueError('Nothing learnt stands on the floor in that kind of place.')
        placed_big = []
        misses = 0
        # (the commoner a thing is in this kind of place, the likelier it's picked; each until the room is as full as
        # asked, or nothing more fits)
        weights = [c[1] for c in cands]
        while covered < self.target * area and misses < 30:
            b, share, per, pl = self.rng.choices(cands, weights)[0]
            ob, s = self.obnd_of(b), 1.0
            have = sum(1 for o in self.out if o['base'] == b)
            if have >= max(1, round(per * 1.5)):
                misses += 1
                continue
            wall = pl['wall'] >= 0.5 * pl['n']
            rug = self.flat(b)
            got = self._wall_spot(pl, ob, s, rug) if wall else self._open_spot(ob, s, rug)
            if not got:
                misses += 1
                continue
            p, box = got
            if rug:                 # (a rug lies under things: it covers no floor, and nothing comes round it)
                self.put(b, p, s, None, 'furniture')
                self.rugs.append(box)
                continue
            self.put(b, p, s, box)
            self.room.add(self.geo.get(survey._norm(self._model(b))), p[:3], p[3:6], s, ('new', len(self.out) - 1), walls=False)
            placed_big.append((b, p, box))
            covered += _area(box)
            self._neighbours(b, p, box, len(self.out) - 1)
        for b, p, _box_ in placed_big:
            self._surface(b, p, len(self.out))
        self._hang()
        self._lights()
        self._fill_lights()
        self._owners()
        counts = {}
        for o in self.out:
            counts[o['what']] = counts.get(o['what'], 0) + 1
        return {'items': [{'base': o['base'], 'p': o['p'], 's': o['s'], 'owned': o.get('owned', False),
                           'rented': o.get('rented', False)} for o in self.out], 'counts': counts,
                'owned': sum(1 for o in self.out if o.get('owned')),
                'rented': next((n for n, o in enumerate(self.out) if o.get('rented')), None),
                'area': round(area / 10000.0, 1), 'covered': round(covered / area, 2)}

    def _model(self, b):
        return self.models_of(b)

    def _neighbours(self, b, p, box, me):
        """What stands round this furniture as the game has it: each habitual neighbour, at one of the game's places."""
        tg = self.sv['together'].get(b)
        if not tg:
            return
        c, sn = math.cos(p[5]), math.sin(p[5])
        own = self.sv['contents'].get(self.kind, {}).get('bases', {})
        for q, e in tg['near'].items():
            if e['n'] < HABIT * tg['n'] or q not in self.sv['placement'] or self.type_of(q) not in BIG_TYPES \
                    or own.get(q, (0,))[0] < UNIQUE or self.flat(q) or self.kit_share(q) == 0 or self.own_of_a_quest(q):
                continue            # (habit, of this kind of place, standing on the floor)
            ob = self.obnd_of(q)
            if not ob or self.on_floor(self.sv['placement'][q]) < 0.6 * self.sv['placement'][q]['n']:
                continue            # (things on top come with the surfaces)
            want = max(1, round(e['n'] / float(tg['n'])))
            spots = list(e['at'])
            self.rng.shuffle(spots)
            got = 0
            for lx, ly, dz, drot in spots:
                if got >= want:
                    break
                x, y = p[0] + lx * c + ly * sn, p[1] - lx * sn + ly * c
                rz = p[5] + math.radians(drot)
                k = (round((x - self.origin[0]) / STEP), round((y - self.origin[1]) / STEP))
                if k not in self.floor:
                    continue
                z = self.floor[k]
                np_ = [x, y, z, 0.0, 0.0, rz]
                nb = _box(ob, np_, 1.0, 4)
                # (only a seat may stand partly under its furniture, a chair at a table; nothing stands in a chest)
                tuck = _common(nb, box) if box and nb else 0.0
                if tuck > 1.0 and (self.type_of(q) != 'FURN' or self.type_of(b) == 'CONT' or tuck > TUCK * _area(nb)):
                    continue
                if self.fits(nb, z, parent=box) and not any(_overlap(nb, t) for t in self.taken if t is not box):
                    self.put(q, np_, 1.0, nb, 'round furniture', me)
                    got += 1

    def _surface(self, b, p, limit):
        """What the game puts on this surface, where it puts it."""
        sf = self.sv['surfaces'].get(b)
        if not sf:
            return
        c, sn = math.cos(p[5]), math.sin(p[5])
        seats = []
        share = min(1.0, self.target / FULLNESS['normal'] * 0.6)
        own = self.sv['contents'].get(self.kind, {}).get('bases', {})
        sb = self.obnd_of(b)
        top = (sb[3] - sb[0]) * (sb[4] - sb[1]) if sb else 0.0
        for item, lx, ly, dz, drot in sf['at']:
            if own.get(item, (0,))[0] < UNIQUE or self.kit_share(item) == 0 or self.own_of_a_quest(item) \
                    or self.rng.random() > share:
                continue            # (what this kind of place has: no alchemy on an inn's shelf)
            io = self.obnd_of(item)
            if self.type_of(item) == 'FURN' or (io and top and (io[3] - io[0]) * (io[4] - io[1]) > SMALL * top):
                continue            # (things on a surface, not furniture on furniture: no dresser on a chest)
            x, y, z = p[0] + lx * c + ly * sn, p[1] - lx * sn + ly * c, p[2] + dz
            if any(math.hypot(x - a, y - bb) < 10 and abs(z - zz) < 20 for a, bb, zz in seats):
                continue
            under = self.room.below(x, y, z + 2)
            if not under or under[1] is None or under[1][0] != 'new' or self.out[under[1][1]]['base'] != b                     or z - under[0] > 12:
                continue            # (not resting on this surface where it was put: on something else, in the air)
            seats.append((x, y, z))
            self.put(item, [x, y, z, 0.0, 0.0, p[5] + math.radians(drot)], 1.0, None, 'on surfaces')

    def _hang(self):
        """Things hung on the walls (candles, pelts, garlic) and from the ceiling (chandeliers), as the game hangs
        them: at its distance below the ceiling, against a wall when it hangs them on walls."""
        hung = self.hung()
        if not hung:
            return
        n = max(1, int(len(self.floor) * STEP * STEP / 90000.0 * self.target / FULLNESS['normal']))
        weights = [h[1] for h in hung]
        tries = 0
        placed = []
        while n > 0 and tries < 60:
            tries += 1
            b, _share, _per, pl = self.rng.choices(hung, weights)[0]
            below = _median(pl['hang'])
            keys = list(self.floor)
            k = self.rng.choice(keys)
            x, y = self.at(k)
            z = self.floor[k]
            top = self.room.above(x, y, z + 1)
            if top is None or top - below < z + 60:
                continue
            rz = self.rng.random() * 2 * math.pi
            if pl['wall'] >= 0.5 * pl['n']:
                ws = [(d, self._square(a)) for d, a in self.room.walls(x, y, top - below - 40, top - below + 40, 260)]
                ws = [w for w in ws if w[1] is not None]
                if not ws:
                    continue
                d, a = ws[0]
                wd = _median(pl['wd']) or 0.0
                x, y = x + math.cos(a) * (wd - d), y + math.sin(a) * (wd - d)
                rz = -(math.radians(_square_face(pl['face'])) + a - math.pi / 2)
            if any(math.hypot(x - a, y - bb) < 120 for a, bb in placed):
                continue
            placed.append((x, y))
            self.put(b, [x, y, top - below, 0.0, 0.0, rz], 1.0, None, 'hung')
            n -= 1


    # ---- lights ----
    def _light_ok(self, lb):
        return self.type_of(lb) == 'LIGH' and not self.own_of_a_quest(lb)

    def _pick_light(self, counts):
        """One of these lights ({light: how often}), the kind's own first: an ice cave's blue light isn't an inn's."""
        lamps = self.sv['contents'].get(self.kind, {}).get('lamps') or {}
        opts = [(lb, n) for lb, n in counts.items() if self._light_ok(lb)]
        own = [(lb, n) for lb, n in opts if lamps.get(lb)]
        opts = own or opts
        if not opts:
            return None
        return self.rng.choices([o[0] for o in opts], [o[1] for o in opts])[0]

    def _near_light(self, x, y, z):
        return any(math.hypot(x - a[0], y - a[1]) < LIGHT_APART and abs(z - a[2]) < 150 for a in self.lamps)

    def _lights(self):
        """A light by each thing placed that the game lights (as the game has it: which light, where by it), the
        likeliest lit first (a hearth, a chandelier), so a candle on the table beside shares the hearth's."""
        lights = self.sv.get('lights') or {}
        order = []
        for n, o in enumerate(self.out):
            L, pl = lights.get(o['base']), self.sv['placement'].get(o['base'])
            if L and pl and L['n'] >= LIT * pl['n']:
                order.append((-L['n'] / float(pl['n']), n, o, L))
        order.sort(key=lambda t: t[:2])
        for _share, n, o, L in order:
            lb = self._pick_light(L['near'])
            if not lb:
                continue
            p = o['p']
            c, sn = math.cos(p[5]), math.sin(p[5])
            spots = [a[1:] for a in L['at'] if a[0] == lb]
            self.rng.shuffle(spots)
            for lx, ly, dz in spots[:6]:
                x, y, z = p[0] + lx * c + ly * sn, p[1] - lx * sn + ly * c, p[2] + dz
                if self._near_light(x, y, z) or _blocked(self.room, p[:2], (x, y), min(z, p[2]) - 10, max(z, p[2]) + 10):
                    continue        # (another light lights it already; or through a wall, into the next room)
                self.put(lb, [x, y, z, 0.0, 0.0, 0.0], 1.0, None, 'light', n)
                self.lamps.append([x, y, z])
                break

    def _fill_lights(self):
        """The kind's fill lights (lights by nothing): as many for what was placed as the game has for its
        furnishings, at its height over the floor (under the ceiling), each where the room is darkest. A room the
        furnishing left without a light gets one."""
        cn = self.sv['contents'].get(self.kind, {})
        fl, things = cn.get('fill') or {}, cn.get('things') or 0
        if not fl.get('n') or not things:
            return
        placed = sum(1 for o in self.out if o['what'] != 'light')
        want = int(round(placed * fl['n'] / float(things)))
        if want == 0 and not self.lamps and placed:
            want = 1
        h = _median(fl.get('h') or []) or 150.0
        keys = list(self.floor)
        keys = keys[::3] if len(keys) > 600 else keys
        for _k in range(want):
            lb = self._pick_light(fl.get('bases') or {})
            if not lb:
                return
            best, far = None, -1.0
            for k in keys:
                x, y = self.at(k)
                z = self.floor[k]
                d = min((math.hypot(x - a[0], y - a[1]) + abs(z + h - a[2]) for a in self.lamps), default=1e9)
                if d > far:
                    best, far = k, d
            if best is None:
                return
            x, y = self.at(best)
            z = self.floor[best]
            top = self.room.above(x, y, z + 1)
            zz = z + h if top is None else max(z + 60, min(z + h, top - 20))
            self.put(lb, [x, y, zz, 0.0, 0.0, 0.0], 1.0, None, 'light')
            self.lamps.append([x, y, zz])

    # ---- owners ----
    def _owners(self):
        """Marks what the game's places of this kind own ('owned'), and in an inn the rented bed ('rented')."""
        cn = self.sv['contents'].get(self.kind) or {}
        owned, bases = cn.get('owned') or {}, cn.get('bases') or {}
        for o in self.out:
            e, total = owned.get(o['base']), bases.get(o['base'], (0, 0))[1]
            o['owned'] = o['what'] != 'light' and bool(e) and total > 0 and (e[0] + e[1]) >= OWNED * total
        rt = cn.get('rented') or {}
        if rt.get('n', 0) >= 2 and cn.get('cells') and rt['n'] >= 0.3 * cn['cells']:
            rb = rt.get('bases') or {}
            beds = [o for o in self.out if o['base'] in rb]
            if not beds and getattr(self, 'edid_of', None):
                beds = [o for o in self.out if self.type_of(o['base']) == 'FURN'
                        and 'bed' in (self.edid_of(o['base']) or '').lower()]
            if beds:
                bed = max(beds, key=lambda o: rb.get(o['base'], 0))
                bed['rented'] = bed['owned'] = True


def plan(things, point, kind, sv, geo, obnd_of, type_of, model_of, fullness='normal', seed=0, edid_of=None):
    p = Plan(things, obnd_of, type_of, sv, geo, kind, fullness, seed)
    p.models_of = model_of
    p.edid_of = edid_of
    return p.make(point)


def kind_label(kind):
    """'Clearable+DraugrCrypt+Dungeon' -> 'Draugr crypt'; 'Dwelling+Inn' -> 'Inn' (the words that say what it is)."""
    import re
    skip = {'Dwelling', 'Clearable', 'Habitation', 'Dungeon', 'Hold', 'HoldMinor', 'HoldMajor', 'City', 'Town',
            'Settlement', 'HabitationHasInn'}
    words = [w for w in kind.split('+') if w not in skip] or [w for w in kind.split('+')]
    nice = [re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', w).capitalize() if i == 0 else re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', w).lower()
            for i, w in enumerate(words)]
    return ', '.join(nice) if kind != 'none' else 'Any (no location)'

"""New dungeon: rooms and halls laid out on the game's 256-unit tile grid and built from a kit's own pieces, learnt from
the game's dungeons (owner, 29 Nov 2026: generators — surveys first, then furnishing, dungeons, towns).

Learning (learn(), cached per load order in cache/dungeon-<hash>.json): every interior of the load order is read for
the modular pieces under meshes\\dungeons\\<kit>\\<family>\\ (Nordic: smrooms, bgrooms, smhalls…) whose footprint is one
tile (OBND rounded to 64 = -128..128 both ways), standing level, unscaled. For each piece placed:
  sigs    its signature: for each of its own sides (east, north, west, south in its own frame) the family of the piece
          standing one tile away at a quarter turn from it, or '-' — a wall is three of its room's family and '-', a
          straight hall '-', hall, '-', hall; counted over every placement (measured: 92% of a big room's middle pieces
          have all four neighbours, walls three, inner corners two, hall end caps one)
  pairs   which piece stands on which of its sides, turned how far from it (the game's own combinations: wall styles that
          go together)
  dz      floor heights between families (a big room's pieces stand 384 below a small hall's)
  doors   load doors at a dead end (one neighbour): where, in the dead end's frame, and which door
  lights  the kit's lights (LIGH) and how many a tile, how high over the floor
Making (plan()): rooms (rectangles of tiles of a room family) joined by straight halls (a hall family), every tile
apart from the others but where they join; each tile's signature is matched to a piece that the game has with that
signature (turned to fit), preferring pieces the game puts next to the ones chosen already; an entrance hall ending
in a dead end with the kit's load door; lights in the rooms at the game's height and density.
Not yet: kits whose modules aren't one tile (Dwemer, caves, Imperial halls), halls that turn, stairs, more levels."""
import collections
import hashlib
import json
import math
import os
import random
import struct
import time

import survey

VERSION = 1
TILE = 256.0
SIDES = ((1, 0), (0, 1), (-1, 0), (0, -1))     # (east, north, west, south: a piece's own frame, in tiles)
MIN_SEEN = 2                                    # (a signature seen fewer times than this isn't trusted)
LABELS = {'nordic': 'Nordic tomb', 'imperial': 'Imperial fort', 'dwemer': 'Dwemer ruin', 'riften': 'Ratway',
          'mines': 'Mine', 'caves\\green': 'Cave', 'caves\\ice': 'Ice cave', 'ship': 'Ship', 'falmer': 'Falmer hive'}
SIZES = {'small': 3, 'medium': 5, 'large': 8}   # (rooms)


def _kit_of(m):
    """(kit, family) of a model path under dungeons\\ (caves are two folders deep), else (None, None)."""
    parts = m.split('\\')
    if len(parts) < 4 or parts[0] != 'dungeons':
        return None, None
    if parts[1] == 'caves':
        return (('caves\\' + parts[2], parts[3]) if len(parts) >= 5 else (None, None))
    return parts[1], parts[2]


def _world(lx, ly, rz):
    """A point in a thing's own frame, turned rz (the game turns clockwise), as a world offset."""
    return lx * math.cos(rz) + ly * math.sin(rz), -lx * math.sin(rz) + ly * math.cos(rz)


def _quarter(a):
    """A turn as whole quarters (0..3), or None when it isn't one."""
    q = a / (math.pi / 2)
    return int(round(q)) % 4 if abs(q - round(q)) < 0.01 else None


# ---------- learning ----------

def learn(gd, progress=None, limit=None, skip_plugin=None):
    """Every interior of the load order (but what skip_plugin, the plugin being made, has) read for its kits."""
    t0 = time.time()
    skip = gd.names.index(skip_plugin.lower()) if skip_plugin and skip_plugin.lower() in gd.names else None
    desc, tiles = {}, {}

    def d(b):
        if b not in desc:
            try:
                t, _e, _n, m = gd.describe(b)
            except Exception:
                t, m = '', ''
            desc[b] = (t, survey._norm(m))
        return desc[b]

    def tile(b):
        """(z1, z2) when the base is one tile across, else None."""
        if b not in tiles:
            tiles[b] = None
            f = gd.fields(b).get('OBND')
            if f and len(f) == 12:
                x1, y1, z1, x2, y2, z2 = struct.unpack('<6h', f)
                r = lambda v: int(round(v / 64.0)) * 64
                if (r(x1), r(y1), r(x2), r(y2)) == (-128, -128, 128, 128):
                    tiles[b] = (z1, z2)
        return tiles[b]

    loc_kinds = survey.kinds_of(gd)
    kits = {}

    def kit_entry(k):
        return kits.setdefault(k, {'cells': 0, 'tiles': 0, 'pieces': {}, 'pairs': collections.Counter(),
                                   'dz': collections.defaultdict(collections.Counter), 'doors': collections.Counter(),
                                   'lights': collections.Counter(), 'light_n': 0, 'light_h': [],
                                   'kinds': collections.Counter(), 'cell_tiles': collections.Counter()})
    cells = sorted(c for c in gd.interiors if skip is None or gd.forms[c][0] != skip)[:limit]
    for n, c in enumerate(cells):
        if progress and n % 20 == 0:
            progress(n, len(cells), gd.edid(c) or '')
        refs = [r for r in gd.refs(c) if r['base'] in gd.forms and r['pos'] and r['rot']
                and (skip is None or gd.cell_refs[c][r['ref']][0] != skip)]
        pieces, lights, doors = [], [], []
        count = collections.Counter()
        for r in refs:
            t, m = d(r['base'])
            if t == 'LIGH':
                lights.append(r)
                continue
            if t == 'DOOR':
                doors.append(r)
                continue
            if t not in survey.ARCH_TYPES:
                continue
            kit, fam = _kit_of(m)
            if not kit or abs(r['rot'][0]) > 1e-3 or abs(r['rot'][1]) > 1e-3 or abs(r['scale'] - 1) > 1e-3:
                continue
            if not tile(r['base']):
                continue
            pieces.append((r, kit, fam))
            count[kit] += 1
        if not pieces:
            continue
        main = count.most_common(1)[0][0]
        K = kit_entry(main)
        K['cells'] += 1
        K['cell_tiles'][gd.key(c)] = count[main]
        loc = gd.fields(c).get('XLCN')
        lf = gd.to_global(gd.forms[c][0], struct.unpack('<I', loc)[0]) if loc and len(loc) == 4 else None
        K['kinds']['+'.join(loc_kinds.get(lf) or []) or 'none'] += 1
        at = collections.defaultdict(list)
        for p in pieces:
            r = p[0]
            at[(round(r['pos'][0] / 32), round(r['pos'][1] / 32))].append(p)
        dead = []
        for r, kit, fam in pieces:
            E = kit_entry(kit)
            E['tiles'] += 1
            rz = r['rot'][2]
            sig, nb = [], []
            for i, (sx, sy) in enumerate(SIDES):
                wx, wy = _world(sx * TILE, sy * TILE, rz)
                got = None
                for o in at.get((round((r['pos'][0] + wx) / 32), round((r['pos'][1] + wy) / 32)), ()):
                    q = _quarter(o[0]['rot'][2] - rz)
                    if q is not None and o[1] == kit and abs(o[0]['pos'][2] - r['pos'][2]) < 400:
                        got = o
                        E['pairs'][(gd.key(r['base']), i, gd.key(o[0]['base']), q)] += 1
                        E['dz'][(fam, o[2])][int(round(o[0]['pos'][2] - r['pos'][2]))] += 1
                        break
                sig.append(got[2] if got else '-')
                nb.append(got)
            pe = E['pieces'].setdefault(gd.key(r['base']), {'fam': fam, 'n': 0, 'sigs': collections.Counter(),
                                                            'model': d(r['base'])[1], 'z': tile(r['base'])})
            pe['n'] += 1
            pe['sigs']['|'.join(sig)] += 1
            if kit == main and sum(1 for s in sig if s != '-') == 1:
                dead.append(r)
        # (load doors at a dead end: where, in its frame)
        for dr in doors:
            f = gd.plugins[gd.cell_refs[c][dr['ref']][0]].fields(gd.cell_refs[c][dr['ref']][1])
            if 'XTEL' not in f:
                continue
            best = min(dead, key=lambda r: math.hypot(r['pos'][0] - dr['pos'][0], r['pos'][1] - dr['pos'][1]),
                       default=None)
            if best is None or math.hypot(best['pos'][0] - dr['pos'][0], best['pos'][1] - dr['pos'][1]) > 200:
                continue
            dx, dy = dr['pos'][0] - best['pos'][0], dr['pos'][1] - best['pos'][1]
            lx, ly = survey._local(dx, dy, best['rot'][2])
            dz = dr['pos'][2] - best['pos'][2]
            turn = int(round(math.degrees(survey._wrap(dr['rot'][2] - best['rot'][2])) / 5.0)) * 5
            K['doors'][(gd.key(best['base']), gd.key(dr['base']), int(round(lx / 4)) * 4, int(round(ly / 4)) * 4,
                        int(round(dz / 4)) * 4, turn)] += 1
        # (lights: which, how many a tile, how high over the floor of the piece under them)
        for lr in lights:
            K['lights'][gd.key(lr['base'])] += 1
            K['light_n'] += 1
            near = min((p for p in pieces if p[1] == main),
                       key=lambda p: math.hypot(p[0]['pos'][0] - lr['pos'][0], p[0]['pos'][1] - lr['pos'][1]))
            if math.hypot(near[0]['pos'][0] - lr['pos'][0], near[0]['pos'][1] - lr['pos'][1]) < 182 and \
                    len(K['light_h']) < 4000:
                K['light_h'].append(lr['pos'][2] - near[0]['pos'][2])
    out = {'version': VERSION, 'seconds': round(time.time() - t0, 1), 'cells': len(cells), 'kits': {}}
    for k, K in kits.items():
        if K['tiles'] < 200:
            continue
        hs = sorted(K['light_h'])
        out['kits'][k] = {
            'cells': K['cells'], 'tiles': K['tiles'],
            'pieces': {b: {'fam': p['fam'], 'n': p['n'], 'model': p['model'], 'z': p['z'],
                           'sigs': {s: v for s, v in p['sigs'].items() if v >= MIN_SEEN}}
                       for b, p in K['pieces'].items() if p['n'] >= MIN_SEEN},
            'pairs': ['%s|%d|%s|%d|%d' % (a, i, b, q, v) for (a, i, b, q), v in K['pairs'].items() if v >= MIN_SEEN],
            'dz': {'%s|%s' % fa: v.most_common(1)[0][0] for fa, v in K['dz'].items() if sum(v.values()) >= 10},
            'doors': [list(key) + [v] for key, v in K['doors'].most_common(40)],
            'lights': dict(K['lights'].most_common(12)),
            'light_per_tile': round(K['light_n'] / max(1, sum(K['cell_tiles'].values())), 4),
            'light_h': hs[len(hs) // 2] if hs else 200,
            'kinds': dict(K['kinds'].most_common(6)),
            'style_cells': [c for c, _n in K['cell_tiles'].most_common(5)]}
    return out


def cache_name(gd, skip_plugin=None):
    h = hashlib.sha1()
    for p in gd.plugins:
        name = os.path.basename(p.path)
        if skip_plugin and name.lower() == skip_plugin.lower():
            continue
        try:
            st = os.stat(p.path)
            h.update(('%s|%d|%d;' % (name.lower(), st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.lower().encode('utf-8'))
    h.update(b'v%d' % VERSION)
    return 'dungeon-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    try:
        with open(os.path.join(folder, cache_name(gd, skip_plugin)), encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def save(gd, folder, got, skip_plugin=None):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, cache_name(gd, skip_plugin))
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(got, fh, separators=(',', ':'))
    os.replace(path + '.part', path)


# ---------- what a kit can build ----------

def families(K):
    """(room families, hall families) a kit has enough pieces for: a room family has a middle (four of its own), a
    wall (three and '-') and a corner (two side by side and '-' '-'); a hall family a straight piece ('-' it '-' it)
    and a dead end (one of its own)."""
    # (by how its placements are shaped, and how tall its pieces stand: rooms and halls have ceilings; platforms,
    # rubble and clutter (under 210 high) and pits (mostly odd shapes) are parts of rooms, not rooms)
    shapes = collections.defaultdict(collections.Counter)
    heights = collections.defaultdict(list)
    for p in K['pieces'].values():
        for s, n in p['sigs'].items():
            shapes[p['fam']][_shape(s, p['fam'])] += n
        heights[p['fam']] += [p['z'][1] - p['z'][0]] * p['n']
    rooms, halls = [], []
    for fam, c in shapes.items():
        tot = float(sum(c.values()))
        hs = sorted(heights[fam])
        if not hs or hs[len(hs) // 2] < 240 or tot < 50:
            continue
        if (c['mid'] + c['wall'] + c['corner']) / tot >= 0.5 and c['mid'] / tot >= 0.1 and c['wall'] and c['corner']:
            rooms.append(fam)
        elif (c['straight'] + c['end']) / tot >= 0.35 and c['mid'] / tot < 0.1 and c['straight'] and c['end']:
            halls.append(fam)
    return sorted(rooms), sorted(halls)


def _shape(sig, fam):
    s = sig.split('|')
    own = [x == fam for x in s]
    none = [x == '-' for x in s]
    if all(own):
        return 'mid'
    if sum(own) == 3 and sum(none) == 1:
        return 'wall'
    if sum(own) == 2 and sum(none) == 2 and any(own[i] and own[(i + 1) % 4] for i in range(4)):
        return 'corner'
    if sum(own) == 2 and sum(none) == 2:
        return 'straight'
    if sum(own) == 1 and sum(none) == 3:
        return 'end'
    return 'other'


_KITS = {}


def kits(data):
    """[{id, label, rooms, halls, cells}] of the kits a dungeon can be made from: rooms and halls, and a few layouts
    tried that every tile found a piece for (the Ice cave's halls are two tiles long: not yet)."""
    if id(data) in _KITS:
        return _KITS[id(data)][1]
    out = []
    for k, K in sorted(data.get('kits', {}).items(), key=lambda kv: -kv[1]['tiles']):
        rooms, halls = families(K)
        if not (rooms and halls):
            continue
        ok = 0
        for seed in range(6):
            P = Plan(K, random.Random(seed))
            P.layout(3, rooms)
            ok += P.choose() is None
        if ok >= 3:
            out.append({'id': k, 'label': LABELS.get(k, k.split('\\')[-1].title()), 'rooms': rooms, 'halls': halls,
                        'cells': K['cells']})
    _KITS.clear()
    _KITS[id(data)] = (data, out)
    return out


# ---------- making ----------

class Plan:
    def __init__(self, K, rng):
        self.K, self.rng = K, rng
        self.rooms_f, self.halls_f = families(K)
        self.tiles = {}             # (x, y): family
        self.rects = []             # (x0, y0, w, h, family)
        self.halls = []             # [(x, y) …] a hall's tiles, from its room outwards
        self.entrance = None        # (the entrance hall's dead end tile, and the direction out)
        self.pairs = collections.Counter()
        for s in K['pairs']:
            a, i, b, q, v = s.rsplit('|', 4)
            self.pairs[(a, int(i), b, int(q))] = int(v)
        self._roles()

    # (rooms and halls)
    def _free(self, cells, allow=()):
        """None of these tiles taken, nor next to a taken one (but the tiles in allow)."""
        for x, y in cells:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    t = (x + dx, y + dy)
                    if t in self.tiles and t not in allow:
                        return False
        return True

    def _room(self, x0, y0, w, h, fam):
        self.rects.append((x0, y0, w, h, fam))
        for x in range(x0, x0 + w):
            for y in range(y0, y0 + h):
                self.tiles[(x, y)] = fam

    def layout(self, n_rooms, room_fams):
        rng = self.rng
        hall = self.halls_f[0]
        w, h = rng.randint(3, 5), rng.randint(3, 5)
        self._room(0, 0, w, h, rng.choice(room_fams))
        # (the way in: a hall out of the first room's south wall, ending where the door stands)
        ex = rng.randint(1, w - 2)
        ln = rng.randint(2, 3)
        cells = [(ex, -1 - k) for k in range(ln)]
        self.halls.append(cells)
        for c in cells:
            self.tiles[c] = hall
        self.entrance = (cells[-1], (0, -1))
        tries = 0
        while len(self.rects) < n_rooms and tries < 400:
            tries += 1
            x0, y0, rw, rh, _f = rng.choice(self.rects)
            side = rng.randrange(4)
            dx, dy = SIDES[side]
            ln = rng.randint(2, 5)
            nw, nh = rng.randint(3, 6), rng.randint(3, 6)
            fam = rng.choice(room_fams)
            if side in (0, 2):              # (east or west: the hall runs along x from a non-corner wall tile)
                y = rng.randint(y0 + 1, y0 + rh - 2)
                x = x0 + rw if side == 0 else x0 - 1
                hall_cells = [(x + dx * k, y) for k in range(ln)]
                ny0 = rng.randint(y - nh + 2, y - 1)
                nx0 = hall_cells[-1][0] + 1 if side == 0 else hall_cells[-1][0] - nw
            else:
                x = rng.randint(x0 + 1, x0 + rw - 2)
                y = y0 + rh if side == 1 else y0 - 1
                hall_cells = [(x, y + dy * k) for k in range(ln)]
                nx0 = rng.randint(x - nw + 2, x - 1)
                ny0 = hall_cells[-1][1] + 1 if side == 1 else hall_cells[-1][1] - nh
            room_cells = [(a, b) for a in range(nx0, nx0 + nw) for b in range(ny0, ny0 + nh)]
            # (the hall touches its two rooms only at its ends; the new room touches nothing else)
            start = (hall_cells[0][0] - dx, hall_cells[0][1] - dy)
            if not self._free(hall_cells, allow={start} | {t for t in self.tiles if self._in_rect(t, x0, y0, rw, rh)}):
                continue
            if not self._free(room_cells, allow=set()):
                continue
            self._room(nx0, ny0, nw, nh, fam)
            for c in hall_cells:
                self.tiles[c] = hall
            self.halls.append(hall_cells)
        return len(self.rects)

    @staticmethod
    def _in_rect(t, x0, y0, w, h):
        return x0 <= t[0] < x0 + w and y0 <= t[1] < y0 + h

    # (pieces)
    def sig(self, t):
        return [self.tiles.get((t[0] + sx, t[1] + sy), '-') for sx, sy in SIDES]

    def candidates(self, t, only=None):
        """[(base, q, how often the game has it so)] for a tile: pieces of its family whose signature, turned q
        quarters (clockwise), is the tile's."""
        fam, W = self.tiles[t], self.sig(t)
        want = _shape('|'.join(W), fam)
        out = []
        for b, p in self.K['pieces'].items():
            if p['fam'] != fam or (only and b not in only) or b not in self.whole:
                continue
            # (a piece for its own part only: the big room's middle piece also stands at an edge beside pits and
            # pillars in the game, but it is no wall)
            if want != 'other' and self.role.get(b) != want:
                continue
            for q in range(4):
                local = '|'.join(W[(i - q) % 4] for i in range(4))
                n = p['sigs'].get(local, 0)
                if n >= MIN_SEEN and n / float(p['n']) >= 0.04:
                    out.append((b, q, n * n / float(p['n'])))
        return out

    def _roles(self):
        """Each piece's usual part (its commonest shape, odd ones aside), and the pieces that are whole: as tall as
        their family's (a floor-only or ceiling-only layer is laid with others, not alone)."""
        self.role, self.whole = {}, set()
        heights = collections.defaultdict(list)
        for b, p in self.K['pieces'].items():
            heights[p['fam']] += [p['z'][1] - p['z'][0]] * p['n']
        for b, p in self.K['pieces'].items():
            c = collections.Counter()
            for s, n in p['sigs'].items():
                sh = _shape(s, p['fam'])
                if sh != 'other':
                    c[sh] += n
            if c:
                self.role[b] = c.most_common(1)[0][0]
            hs = sorted(heights[p['fam']])
            if p['z'][1] - p['z'][0] >= 0.7 * hs[len(hs) // 2]:
                self.whole.add(b)

    def choose(self):
        """A piece for every tile (None when a tile has none: the layout can't be built)."""
        order = sorted(self.tiles, key=lambda t: (abs(t[0]) + abs(t[1]), t))
        doors = {d[0] for d in self.K['doors']}
        self.chosen = {}
        for t in order:
            only = doors if self.entrance and t == self.entrance[0] else None
            cs = self.candidates(t, only) or (self.candidates(t) if only else [])
            if not cs:
                return t
            ws = []
            for b, q, n in cs:
                w = n ** 0.7
                fit = 0
                for i, (sx, sy) in enumerate(SIDES):
                    o = self.chosen.get((t[0] + sx, t[1] + sy))
                    if o:
                        li = (i + q) % 4       # (world side i is the piece's own side i + q)
                        fit += self.pairs.get((b, li, o[0], (o[1] - q) % 4), 0)
                ws.append(w * (1 + fit))
            self.chosen[t] = cs[self._pick(ws)][:2]
        return None

    def _pick(self, ws):
        r = self.rng.random() * sum(ws)
        for i, w in enumerate(ws):
            r -= w
            if r <= 0:
                return i
        return len(ws) - 1

    def z_of(self, fam):
        """A family's floor height, the first hall family's at 0."""
        if fam == self.halls_f[0]:
            return 0.0
        dz = self.K['dz']
        if '%s|%s' % (self.halls_f[0], fam) in dz:
            return float(dz['%s|%s' % (self.halls_f[0], fam)])
        if '%s|%s' % (fam, self.halls_f[0]) in dz:
            return -float(dz['%s|%s' % (fam, self.halls_f[0])])
        return 0.0

    def items(self):
        out = []
        for (x, y), (b, q) in sorted(self.chosen.items()):
            fam = self.tiles[(x, y)]
            out.append({'base': b, 'p': [x * TILE, y * TILE, self.z_of(fam), 0.0, 0.0, q * math.pi / 2], 's': 1.0,
                        'what': 'piece'})
        # (the door at the entrance's dead end, where the game puts one at that piece)
        t, _out = self.entrance
        b, q = self.chosen[t]
        rows = [d for d in self.K['doors'] if d[0] == b] or self.K['doors']
        if rows:
            _p, door, lx, ly, dz, turn, _n = max(rows, key=lambda d: d[6])
            rz = q * math.pi / 2
            wx, wy = _world(lx, ly, rz)
            fam = self.tiles[t]
            out.append({'base': door, 'p': [t[0] * TILE + wx, t[1] * TILE + wy, self.z_of(fam) + dz, 0.0, 0.0,
                                            rz + math.radians(turn)], 's': 1.0, 'what': 'door'})
        # (lights in the rooms, at the game's height and about its number a tile)
        lights = self.K['lights']
        if lights:
            names = list(lights)
            for x0, y0, w, h, fam in self.rects:
                n = max(1, int(round(w * h * self.K['light_per_tile'])))
                spots = [(a, b) for a in range(x0 + 1, x0 + w - 1) for b in range(y0 + 1, y0 + h - 1)] or \
                    [(x0 + w // 2, y0 + h // 2)]
                self.rng.shuffle(spots)
                for a, b in spots[:n]:
                    base = names[self._pick([lights[k] for k in names])]
                    out.append({'base': base, 'p': [a * TILE, b * TILE, self.z_of(fam) + self.K['light_h'], 0.0, 0.0, 0.0],
                                's': 1.0, 'what': 'light'})
        return out


def plan(data, kit, size='medium', seed=0, rooms=None):
    """{items: [{base, p, s, what}], rooms: [[x0, y0, x1, y1, z]] in world units, entrance: [x, y, z], counts} for a
    new dungeon of a kit; tries other layouts (the seed's next ones) when a tile finds no piece."""
    K = data['kits'].get(kit)
    if not K:
        raise ValueError('Skyforge has not learnt that kit.')
    rf, hf = families(K)
    if not rf or not hf:
        raise ValueError('That kit has no rooms and halls Skyforge can put together yet.')
    fams = [f for f in (rooms or rf) if f in rf] or rf
    n = SIZES.get(size, 5)
    for k in range(40):
        P = Plan(K, random.Random(seed * 1000 + k))
        P.layout(n, fams)
        if P.choose() is None:
            break
    else:
        raise ValueError('No layout could be built from that kit\'s pieces.')
    items = P.items()
    (ex, ey), (ox, oy) = P.entrance
    z0 = P.z_of(P.tiles[(ex, ey)])
    return {'items': items,
            'rooms': [[x0 * TILE - 128, y0 * TILE - 128, (x0 + w) * TILE - 128, (y0 + h) * TILE - 128, P.z_of(f)]
                      for x0, y0, w, h, f in P.rects],
            'entrance': [ex * TILE - ox * 64, ey * TILE - oy * 64, z0],
            'counts': dict(collections.Counter(i['what'] for i in items)), 'tiles': len(P.tiles), 'tries': k + 1}

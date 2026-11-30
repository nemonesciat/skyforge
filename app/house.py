"""New house: a new interior laid out as rooms on a house kit's tile grid, each tile dressed as the game dressed a tile
of the same neighbourhood (houselearn.py learns them from the game's own houses).

The plan (plan()): a footprint of rooms (rectangles of tiles, sized as the kit's houses have them, split from one
rectangle; with Wings a corner room left out, as many of the game's houses are L-shaped), doorways between rooms (a
tree from the main room, one more now and then), the entrance on the front (-y) of the main room. Then each tile's
context as houselearn has it: which of its eight neighbours are floor, each side open (same room), wall or doorway
(another room: which tile holds the wall's pieces is chosen so the game has both sides' tiles; the outside: the tile's
own), nothing above or below. Every tile takes the pieces, doors, lights and light effects of a game tile with exactly
that context, turned as needed; where none has exactly it, one that differs only at its corners. One look: the tiles
of one game house are preferred, so its walls, beams and ceilings match.

Checked (check()): the shell walked from the entrance (dunshell's walk: an edge into nothing or a spot open above is a
leak), each side of every tile crossed as the learner tested the game's (a wall where a wall was wanted, a doorway
where a doorway was), and measured as houselearn measures the game's houses (tiles, rooms, the floor's share of the
box round it). plan() lays out a few and keeps the first that checks clean, else the best.

Kinds: home, inn, shop, farmhouse, noble (a jarl's or a noble's hall): the rooms they have, and the kind of place
Furnish fills them as."""
import collections
import math
import random

import dungeon
import houselearn as HL

SIZES = {'small': 2, 'medium': 3, 'large': 4, 'huge': 6}     # (rooms)
# (per kind: the main room's tiles, the other rooms', the place kind Furnish fills it as, room names after the first)
KINDS = {
    'home': {'label': 'Home', 'main': (8, 14), 'rest': (4, 8), 'place': 'Dwelling+House',
             'rooms': ('Bedroom', 'Kitchen', 'Storeroom', 'Bedroom', 'Study', 'Bedroom', 'Pantry')},
    'inn': {'label': 'Inn', 'main': (16, 28), 'rest': (4, 6), 'place': 'Dwelling+Inn',
            'rooms': ('Room to let', 'Room to let', 'Kitchen', 'Innkeeper’s room', 'Room to let', 'Cellar', 'Room to let')},
    'shop': {'label': 'Shop', 'main': (9, 16), 'rest': (4, 8), 'place': 'Dwelling+Store',
             'rooms': ('Storeroom', 'Bedroom', 'Workshop', 'Bedroom', 'Storeroom', 'Study', 'Bedroom')},
    'farmhouse': {'label': 'Farmhouse', 'main': (8, 12), 'rest': (4, 6), 'place': 'Dwelling',
                  'rooms': ('Bedroom', 'Larder', 'Bedroom', 'Storeroom', 'Bedroom', 'Larder', 'Bedroom')},
    'noble': {'label': 'Jarl’s or noble’s hall', 'main': (20, 36), 'rest': (6, 12), 'place': 'Castle+Dwelling+StewardsDwelling',
              'rooms': ('Bedchamber', 'Study', 'Dining room', 'Guest room', 'Bedchamber', 'Armoury', 'Steward’s room')},
}
KIND_FIT = {'home': ('House',), 'inn': ('Inn',), 'shop': ('Store',), 'farmhouse': ('Dwelling',),
            'noble': ('Castle', 'Hold', 'Steward')}
OVERHANG = 72.0            # (how far a tile's low pieces may reach past it)
REPAIRS = 3                # (rounds of new tiles where the walk found leaks)
LAYOUTS = 12               # (plans laid out for a seed before the best few are walked)
TRIES = 3                   # (layouts tried for one seed before the best is kept)
T = HL.T


def _mask_diag(ctx):
    n8, e4, ud = ctx.split('|')
    return ''.join('?' if k % 2 else c for k, c in enumerate(n8)) + '|' + e4 + '|' + ud


def _mask_own(ctx):
    n8, e4, ud = _mask_diag(ctx).split('|')
    return n8 + '|' + e4.lower() + '|' + ud


def _mask_sides(ctx):
    _n8, e4, ud = ctx.split('|')
    return '????????|' + e4.lower() + '|' + ud


class Kit:
    """A kit's learnt tiles filed by context, turned every way."""

    def __init__(self, K):
        self.K = K
        self.tiles = K['tiles']
        self.index = [collections.defaultdict(list) for _ in range(4)]
        self.doors = collections.Counter()           # (entrance doors: (base, ox, oy, dz, rz) with the doorway at S)
        for ti, t in enumerate(self.tiles):
            ctx = t['ctx']
            own = t.get('own') or [1, 5, 0]
            # (only tiles that stand on their own: their own floor, nothing low reaching past them into the next)
            if 'x' in ctx.split('|')[1] or not own[0] or own[2] > OVERHANG:
                continue
            for q in range(4):
                rc = HL.rot_ctx(ctx, q)
                self.index[0][rc].append((ti, q))
                self.index[1][_mask_diag(rc)].append((ti, q))
                self.index[2][_mask_own(rc)].append((ti, q))
                self.index[3][_mask_sides(rc)].append((ti, q))
            e4 = ctx.split('|')[1]
            for it in t['items']:
                if it[-1] != 'e':
                    continue
                # (which side the door is on: the doorway side nearest its place; turned so that side is south)
                sides = [s for s in range(4) if e4[s] in 'dD'] or list(range(4))
                s = min(sides, key=lambda s: -(it[1] * HL.SIDES[s][0] + it[2] * HL.SIDES[s][1]))
                q = (2 - s) % 4
                ox, oy = HL.yaw(q, it[1], it[2])
                self.doors[(it[0], round(ox, 1), round(oy, 1), round(it[3], 1), round(it[6] + q * math.pi / 2, 4))] += 1
        self.cells = K['cells']
        # (the kit's lid: the flat one-tile piece the game lays at the walls' top (Whiterun's loft floor at 246),
        # per sub-kit, for a tile left without a roof of its own)
        self.lids = collections.defaultdict(collections.Counter)
        subs = K.get('subs') or [''] * len(self.cells)
        for t in self.tiles:
            for it in t['items']:
                pc = K['pieces'].get(it[0])
                if it[-1] != 's' or not pc or abs(it[4]) > 1e-3 or abs(it[5]) > 1e-3:
                    continue
                ob = pc[0]
                if ob[5] - ob[2] <= 24 and 248 <= ob[3] - ob[0] <= 264 and 248 <= ob[4] - ob[1] <= 264 and \
                        180 <= it[3] + ob[5] <= 360 and abs(it[1]) < 8 and abs(it[2]) < 8:
                    self.lids[subs[t['c']]][(it[0], round(it[3]))] += 1
                    self.lids[None][(it[0], round(it[3]))] += 1
        kinds = {h['cell']: h['kind'] for h in K['houses'] if h.get('ok')}
        self.of_kind = {k: {i for i, c in enumerate(self.cells) if any(w in kinds.get(c, '') for w in words)}
                        for k, words in KIND_FIT.items()}
        self.subs = K.get('subs') or [''] * len(self.cells)

    def find(self, ctx):
        """[(tile index, quarter, how loose: 0 exact, 1 corners differ, 2 who holds a wall differs, 3 only the sides
        are the same)]."""
        for lvl, key in ((0, ctx), (1, _mask_diag(ctx)), (2, _mask_own(ctx)), (3, _mask_sides(ctx))):
            got = self.index[lvl].get(key)
            if got:
                return [(ti, q, lvl) for ti, q in got]
        return []

    def lid(self, sub):
        got = self.lids.get(sub) or self.lids.get(None)
        return got.most_common(1)[0][0] if got else None

    def entrance_door(self):
        if not self.doors:
            return None
        by_base = collections.Counter()
        for k, n in self.doors.items():
            by_base[k[0]] += n
        base = by_base.most_common(1)[0][0]
        return max((k for k in self.doors if k[0] == base), key=lambda k: self.doors[k])


_KIT = {}


def _kit(K):
    """A kit's tiles filed (once a learnt kit: switching styles in the dialog doesn't file them again)."""
    got = _KIT.get(id(K))
    if got is None or got.K is not K:
        if len(_KIT) > 12:
            _KIT.clear()
        got = _KIT[id(K)] = Kit(K)
    return got


USABLE = 25                 # (tiles that stand on their own a kit needs to be offered (Solitude 31): the farmhouse's, Markarth's and
                            # Raven Rock's shells are pieces 768 to 1024 across, so almost none of their tiles do)


def usable(K):
    return sum(1 for t in K['tiles'] if (t.get('own') or [1, 5, 0])[0] and (t.get('own') or [1, 5, 0])[2] <= OVERHANG
               and 'x' not in t['ctx'].split('|')[1])


def kits(data):
    """[{id, label, houses, tiles, kinds}] of the kits a house can be built from, most houses first."""
    out = []
    for k, K in data.get('kits', {}).items():
        if usable(K) < USABLE:
            continue
        good = [h for h in K['houses'] if h.get('ok')]
        kinds = collections.Counter()
        for h in good:
            for kind, words in KIND_FIT.items():
                if any(w in h['kind'] for w in words):
                    kinds[kind] += 1
        out.append({'id': k, 'label': K.get('label', k), 'houses': len(good), 'tiles': len(K['tiles']),
                    'kinds': dict(kinds)})
    out.sort(key=lambda r: -r['houses'])
    return out


# ---------- the plan of rooms ----------

def _split(rng, rect, areas):
    """Rooms (rectangles x0, y0, x1, y1 in tiles, x1/y1 past the end) for the areas, cut from rect: [(index, rect)]."""
    if len(areas) == 1:
        return [(areas[0][0], rect)]
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    order = sorted(areas, key=lambda a: -a[1])
    a, b = [], []
    for it in order:
        (a if sum(v for _i, v in a) <= sum(v for _i, v in b) else b).append(it)
    if not b:
        b.append(a.pop())
    fa = sum(v for _i, v in a) / float(sum(v for _i, v in a) + sum(v for _i, v in b))
    if w >= h:
        cut = max(2, min(w - 2, int(round(w * fa)))) if w >= 4 else max(1, w // 2)
        ra, rb = (x0, y0, x0 + cut, y1), (x0 + cut, y0, x1, y1)
    else:
        cut = max(2, min(h - 2, int(round(h * fa)))) if h >= 4 else max(1, h // 2)
        ra, rb = (x0, y0, x1, y0 + cut), (x0, y0 + cut, x1, y1)
    if rng.random() < 0.5:
        a, b = b, a
        ra, rb = (rb, ra)
        # (keep each group with a part that fits its share: swap the parts back if that made it lopsided)
        fa = sum(v for _i, v in a) / float(sum(v for _i, v in a) + sum(v for _i, v in b))
        ar = (ra[2] - ra[0]) * (ra[3] - ra[1]) / float(w * h)
        if abs(ar - fa) > 0.25:
            ra, rb = rb, ra
    return _split(rng, ra, a) + _split(rng, rb, b)


PCT = {'small': 0.25, 'medium': 0.5, 'large': 0.75, 'huge': 0.95}


def measured(K, kind):
    """The kit's houses of a kind (else all its houses) as the game built them, ground floor first: [(tiles, [room
    tiles], share)]."""
    words = KIND_FIT.get(kind, ())
    out = []
    for h in K['houses']:
        if not h.get('ok') or not h.get('room_tiles'):
            continue
        out.append((h['tiles'], h['room_tiles'], (h.get('share') or [0.7])[0], any(w in h['kind'] for w in words)))
    mine = [o[:3] for o in out if o[3]]
    return mine if len(mine) >= 3 else [o[:3] for o in out]


def areas_for(K, kind, size, rng, rooms=None):
    """Rooms' tiles for a house of this kind and size (small 2 rooms, medium 3, large 4, huge 6), as the kit's houses
    have them: the main room the game's main room's share of the house's tiles at the size's place among the game's (a
    quarter for small, half for medium…), the others sizes the game's rooms have; and how much to leave out of the box round it (the game's floor share). (areas, void)."""
    got = measured(K, kind)
    D = KINDS[kind]
    if len(got) < 3:
        n = int(rooms) if rooms else SIZES.get(size, 4)
        areas = [(0, rng.randint(*D['main']))] + [(i, rng.randint(*D['rest'])) for i in range(1, n)]
        return areas, (0.7 if rng.random() < 0.6 else 1.0)
    tot = sorted(g[0] for g in got)
    want = tot[min(len(tot) - 1, int(PCT.get(size, 0.5) * len(tot)))]
    want = max(6, int(round(want * rng.uniform(0.85, 1.15))))
    main_share = sorted(g[1][0] / float(max(1, sum(g[1]))) for g in got)
    ms = main_share[rng.randrange(len(main_share))]
    # (rooms two tiles across at least: the game's closets one tile wide are walled by their neighbours' pieces)
    rest = [r for g in got for r in g[1][1:] if r >= 4] or [4]
    n = int(rooms) if rooms else SIZES.get(size, 3)
    areas = [(0, max(4, int(round(want * ms))))]
    while len(areas) < n:
        areas.append((len(areas), max(4, min(rng.choice(rest), 12))))
    shares = sorted(g[2] for g in got if g[2])
    return areas, (shares[rng.randrange(len(shares))] if shares else 0.7)


def layout(rng, areas, kind, wings=True, share=0.7):
    """{tiles: {(i, j): room}, rooms, doors: {edge}, entrance: (tile, side), kind}: the rooms (areas [(id, tiles)])
    cut from one box; with wings, a corner of the box left out so the floor is about share of it."""
    areas = list(areas)
    n_rooms = len(areas)
    extra = None
    total = sum(v for _i, v in areas)
    if wings and n_rooms >= 2 and share < 0.95:
        extra = len(areas)
        areas.append((extra, max(4, min(int(round(total * (1.0 / max(0.5, share) - 1.0))), total // 2))))
        total = sum(v for _i, v in areas)
    ar = rng.uniform(1.0, 1.6)
    W = max(2, int(round(math.sqrt(total * ar))))
    Hh = max(2, int(math.ceil(total / float(W))))
    fits = lambda p, a: p[2] - p[0] >= 2 and p[3] - p[1] >= 2
    size_of = dict(areas)
    for _ in range(30):
        parts = dict(_split(rng, (0, 0, W, Hh), areas))
        if all(fits(p, size_of[i]) for i, p in parts.items()):
            break
    if extra is not None:
        # (the left-out room must be a corner one: on two outer sides, not the main room's way out)
        p = parts[extra]
        corner = (p[0] == 0 or p[2] == W) and (p[1] == 0 or p[3] == Hh)
        if not corner:
            # (a corner room that isn't the main one swaps with it)
            cands = [i for i, q in parts.items() if i not in (0, extra) and (q[0] == 0 or q[2] == W) and (q[1] == 0 or q[3] == Hh)]
            if cands:
                c = rng.choice(cands)
                parts[extra], parts[c] = parts[c], parts[extra]
            else:
                extra = ('merged', parts.pop(extra))
        if isinstance(extra, int):
            parts.pop(extra)
    tiles = {}
    for i, (x0, y0, x1, y1) in parts.items():
        for x in range(x0, x1):
            for y in range(y0, y1):
                tiles[(x, y)] = i
    if isinstance(extra, tuple):
        # (no corner to leave out: the room goes to its biggest neighbour)
        x0, y0, x1, y1 = extra[1]
        nb = collections.Counter()
        for x in range(x0, x1):
            for y in range(y0, y1):
                for dx, dy in HL.SIDES:
                    r = tiles.get((x + dx, y + dy))
                    if r is not None:
                        nb[r] += 1
        to = nb.most_common(1)[0][0] if nb else 0
        for x in range(x0, x1):
            for y in range(y0, y1):
                tiles[(x, y)] = to
    rooms = sorted(set(tiles.values()))
    # (doorways: a tree out from the main room, through walls the rooms share; now and then one more)
    shared = collections.defaultdict(list)
    for (x, y), r in tiles.items():
        for s, (dx, dy) in enumerate(HL.SIDES[:2]):
            o = tiles.get((x + dx, y + dy))
            if o is not None and o != r:
                shared[tuple(sorted((r, o)))].append(((x, y), s))
    linked, doors = {0}, set()
    pairs = list(shared)
    rng.shuffle(pairs)
    while len(linked) < len(rooms):
        grew = False
        for a, b in pairs:
            if (a in linked) != (b in linked):
                doors.add(_door_on(rng, shared[(a, b)]))
                linked |= {a, b}
                grew = True
                break
        if not grew:
            break
    for a, b in pairs:
        if rng.random() < 0.2 and not any(d in shared[(a, b)] for d in doors) and len(shared[(a, b)]) >= 3:
            doors.add(_door_on(rng, shared[(a, b)]))
    # (the entrance: the main room's front, the -y side, in from its corners when it can)
    front = [((x, y), 2) for (x, y), r in tiles.items() if r == 0 and (x, y - 1) not in tiles]
    if not front:
        front = [((x, y), s) for (x, y), r in tiles.items() if r == 0 for s, (dx, dy) in enumerate(HL.SIDES)
                 if (x + dx, y + dy) not in tiles]
    front.sort()
    inner = [f for f in front if (f[0][0] - 1, f[0][1]) in tiles and (f[0][0] + 1, f[0][1]) in tiles and
             tiles[(f[0][0] - 1, f[0][1])] == 0 and tiles[(f[0][0] + 1, f[0][1])] == 0] or front
    entrance = inner[len(inner) // 2] if inner else None
    return {'tiles': tiles, 'rooms': rooms, 'doors': doors, 'entrance': entrance, 'kind': kind}


def _door_on(rng, edges):
    """A doorway on a shared wall: in from its ends when it's long enough."""
    edges = sorted(edges)
    if len(edges) >= 3:
        edges = edges[1:-1]
    return edges[rng.randrange(len(edges))] if len(edges) > 2 else edges[len(edges) // 2]


# ---------- contexts and dressing ----------

def _codes(L, own):
    """{(tile, side): code}: o open, W/w wall (the tile's own / the one across), D/d doorway. own: {edge: 'a'|'b'|'ab'}."""
    tiles, out = L['tiles'], {}
    for (x, y), r in tiles.items():
        for s, (dx, dy) in enumerate(HL.SIDES):
            n = (x + dx, y + dy)
            if n not in tiles:
                out[((x, y), s)] = 'D' if L['entrance'] == ((x, y), s) else 'W'
            elif tiles[n] == r:
                out[((x, y), s)] = 'o'
            else:
                e, mine = _edge((x, y), s)
                cls = 'd' if e in L['doors'] else 'w'
                who = own.get(e, 'a')
                held = ('a' in who) if mine else ('b' in who)
                out[((x, y), s)] = cls.upper() if held else cls
    return out


def _edge(t, s):
    """An inside side as (tile, side) seen from the tile to its south or west, and whether t is that tile."""
    if s in (0, 1):
        return (t, s), True
    dx, dy = HL.SIDES[s]
    return ((t[0] + dx, t[1] + dy), s - 2), False


def _ctx(L, codes, t):
    tiles = L['tiles']
    n8 = ''.join('1' if (t[0] + dx, t[1] + dy) in tiles else '0' for dx, dy in HL.DIRS)
    return n8 + '|' + ''.join(codes[(t, s)] for s in range(4)) + '|00'


def place_entrance(kit, L, rng):
    """The entrance where the kit has a tile for it: of the outer sides (the main room's first, its front first, in
    from the corners), one whose tile with a doorway there the game has, closest match first; with a door of its own
    better still."""
    tiles = L['tiles']
    cands = []
    for t, r in tiles.items():
        for s, (dx, dy) in enumerate(HL.SIDES):
            if (t[0] + dx, t[1] + dy) in tiles:
                continue
            trial = dict(L, entrance=(t, s))
            codes = {(t, k): ('D' if k == s else c) for k, c in
                     ((k, _codes(trial, {})[(t, k)]) for k in range(4))}
            got = kit.find(_ctx(trial, codes, t))
            if not got:
                continue
            lvl = min(c[2] for c in got)
            door = any(c[2] == lvl and any(it[-1] == 'e' for it in kit.tiles[c[0]]['items']) for c in got)
            roofed = any(c[2] == lvl and (kit.tiles[c[0]].get('own') or [1, 5, 0])[1] >= 5 for c in got)
            lvl += 0 if roofed else 1.5
            corner = sum(1 for k in (1, 3) if (t[0] + HL.SIDES[(s + k) % 4][0], t[1] + HL.SIDES[(s + k) % 4][1]) not in tiles)
            cands.append(((r != 0) * 4 + lvl * 3 + (s != 2) * 2 + corner * 1.5 - door * 2 + rng.random() * 0.5, (t, s)))
    if cands:
        L['entrance'] = min(cands)[1]


def _fit(kit, L, codes, t):
    """How well the game has a tile for t: 0 exactly, 1 its corners differ, 2 who holds a wall differs, +1.5 when no
    such tile roofs itself, 9 none."""
    got = kit.find(_ctx(L, codes, t))
    if not got:
        return 9
    lvl = min(c[2] for c in got)
    roofed = any(c[2] == lvl and (kit.tiles[c[0]].get('own') or [1, 5, 0])[1] >= 5 for c in got)
    return lvl + (0 if roofed else 1.5)


def place_doors(kit, L, rng):
    """Each inside doorway moved along the wall its two rooms share to where the game has tiles for both sides."""
    tiles = L['tiles']
    shared = collections.defaultdict(list)
    for t, r in tiles.items():
        for s in (0, 1):
            dx, dy = HL.SIDES[s]
            o = tiles.get((t[0] + dx, t[1] + dy))
            if o is not None and o != r:
                shared[tuple(sorted((r, o)))].append((t, s))
    for d in sorted(L['doors']):
        pair = next((k for k, v in shared.items() if d in v), None)
        if pair is None:
            continue
        best = None
        for e in shared[pair]:
            if e != d and e in L['doors']:
                continue
            doors = (L['doors'] - {d}) | {e}
            trial = dict(L, doors=doors)
            score = 0.0
            for who in ('a', 'b', 'ab'):
                codes = _codes(trial, {e: who})
                t, s = e
                n = (t[0] + HL.SIDES[s][0], t[1] + HL.SIDES[s][1])
                v = _fit(kit, trial, codes, t) + _fit(kit, trial, codes, n)
                score = v if who == 'a' else min(score, v)
            # (in from the wall's ends: the game's doorways stand clear of a corner)
            ends = sum(1 for k in (1, 3) if (e[0][0] + HL.SIDES[(e[1] + k) % 4][0], e[0][1] + HL.SIDES[(e[1] + k) % 4][1])
                       not in tiles or tiles[(e[0][0] + HL.SIDES[(e[1] + k) % 4][0], e[0][1] + HL.SIDES[(e[1] + k) % 4][1])] != tiles[e[0]])
            score += ends * 0.6 + rng.random() * 0.3
            if best is None or score < best[0]:
                best = (score, e)
        if best and best[1] != d:
            L['doors'] = (L['doors'] - {d}) | {best[1]}


def choose(kit, L, rng):
    """Each tile's dressing: {tile: (tile index, quarter, looseness)}, and how many tiles had none."""
    place_entrance(kit, L, rng)
    place_doors(kit, L, rng)
    tiles = L['tiles']
    inner = set()
    for t, r in tiles.items():
        for s in range(4):
            dx, dy = HL.SIDES[s]
            n = (t[0] + dx, t[1] + dy)
            if n in tiles and tiles[n] != r:
                inner.add(_edge(t, s)[0])
    own = {e: rng.choice(('a', 'b')) for e in inner}

    def score_tile(t, codes):
        got = kit.find(_ctx(L, codes, t))
        return (min(c[2] for c in got) if got else 9), got
    # (who holds each inside wall: changed where it lets a tile find a closer match, a few rounds)
    for _round in range(6):
        codes = _codes(L, own)
        bad = [(t, score_tile(t, codes)[0]) for t in tiles]
        bad = [(t, sc) for t, sc in bad if sc > 0]
        if not bad:
            break
        changed = False
        for t, sc in bad:
            for s in range(4):
                e = _edge(t, s)[0]
                if e not in own:
                    continue
                n = (e[0][0] + HL.SIDES[e[1]][0], e[0][1] + HL.SIDES[e[1]][1])
                best = (score_tile(t, codes)[0] + score_tile(n, codes)[0], own[e])
                for w in ('a', 'b', 'ab'):
                    if w == own[e]:
                        continue
                    trial = dict(own)
                    trial[e] = w
                    c2 = _codes(L, trial)
                    v = score_tile(t, c2)[0] + score_tile(n, c2)[0]
                    if v < best[0]:
                        best = (v, w)
                if best[1] != own[e]:
                    own[e] = best[1]
                    codes = _codes(L, own)
                    changed = True
        if not changed:
            break
    codes = _codes(L, own)
    found = {t: score_tile(t, codes)[1] for t in tiles}
    # (one look: the game house of the kind asked for with most tiles here exactly, then the others)
    cover = collections.Counter()
    for t, got in found.items():
        for c in {kit.tiles[ti]['c'] for ti, _q, lvl in got if lvl == 0}:
            cover[c] += 1 + 2 * (c in kit.of_kind.get(L.get('kind'), ()))
    mine = kit.of_kind.get(L.get('kind'), ())
    best_cells = [c for c, _n in cover.most_common() if c in mine][:3] or [c for c, _n in cover.most_common(3)]
    look = rng.choice(best_cells) if best_cells else None
    return found, codes, look


def pick(kit, L, found, look, rng, avoid=None):
    """A dressing for every tile from its candidates: the closest match, roofed by itself, of the look's house (then its
    sub-kit, then what the room has used), not one in avoid {tile: {candidates that leaked there}}. (picks, missing,
    loose)."""
    tiles = L['tiles']
    avoid = avoid or {}
    picks, missing, loose = {}, 0, 0
    by_room = collections.defaultdict(collections.Counter)
    for t in sorted(tiles):
        got = [c for c in found[t] if c[:2] not in avoid.get(t, ())] or found[t]
        if t in avoid:
            # (another of the game's tiles where it leaked, but never a worse match for it)
            got = [c for c in got if c[2] <= min(x[2] for x in found[t])] or got
        if not got:
            missing += 1
            continue
        lvl = min(c[2] for c in got)
        got = [c for c in got if c[2] == lvl]
        # (a tile that roofs itself before one that leans on its neighbours' roof)
        got = [c for c in got if (kit.tiles[c[0]].get('own') or [1, 5, 0])[1] >= 5] or got
        # (of the look's sub-kit (not Dragonsreach's castle pieces in a house), then of the kind of place asked for)
        if look is not None:
            got = [c for c in got if kit.subs[kit.tiles[c[0]]['c']] == kit.subs[look]] or got
        mine = kit.of_kind.get(L.get('kind'), ())
        got = [c for c in got if kit.tiles[c[0]]['c'] in mine] or got
        loose += lvl > 0
        room = tiles[t]
        want_door = L['entrance'] and L['entrance'][0] == t

        def rank(c):
            tl = kit.tiles[c[0]]
            cell = tl['c']
            has_e = any(it[-1] == 'e' for it in tl['items'])
            return (-(cell == look) * 4 - (look is not None and kit.subs[cell] == kit.subs[look]) * 6 -
                    by_room[room][cell] * 0.5 - (has_e and want_door) * 8 + rng.random())
        c = min(got, key=rank)
        picks[t] = c
        by_room[room][kit.tiles[c[0]]['c']] += 1
    return picks, missing, loose


def _leak_tiles(L, rep):
    """The tiles a check's leaks and wrong sides are in (a spot outside the walls: the nearest tile)."""
    tiles = L['tiles']
    out = set()
    for x, y, _z, _why in rep.get('leak_at', ()):
        ij = (int(math.floor((x + T / 2) / T)), int(math.floor((y + T / 2) / T)))
        if ij not in tiles:
            ij = min(tiles, key=lambda t: (t[0] * T - x) ** 2 + (t[1] * T - y) ** 2)
        out.add(ij)
    for i, j, s, _w, _h in rep.get('wrong_at', ()):
        out.add((i, j))
        n = (i + HL.SIDES[s][0], j + HL.SIDES[s][1])
        if n in tiles:
            out.add(n)
    return out


def dress(kit, L, picks, codes, look=None):
    """The items: every picked tile's pieces, doors, lights, effects placed (tile (i, j) at (256 i, 256 j), floor 0)."""
    items, seen = [], set()
    ent = L['entrance']
    has_entrance = False
    for t, (ti, q, _lvl) in sorted(picks.items()):
        cx, cy = t[0] * T, t[1] * T
        theta = q * math.pi / 2
        for it in kit.tiles[ti]['items']:
            base, ox, oy, dz = it[0], it[1], it[2], it[3]
            role = it[-1]
            if role == 'e' and not (ent and ent[0] == t):
                continue                    # (a way out the game had here leads nowhere in this house)
            x, y = HL.yaw(q, ox, oy)
            rot = dungeon._turn(theta, tuple(it[4:7]))
            p = [round(cx + x, 3), round(cy + y, 3), round(dz, 3)] + [round(v, 6) for v in rot]
            key = (base, round(p[0] / 4), round(p[1] / 4), round(p[2] / 4), round(rot[2] * 20) % 126)
            if key in seen:
                continue
            seen.add(key)
            what = {'s': 'piece', 'door': 'door', 'e': 'door', 'l': 'light', 'fx': 'fx'}[role]
            if role == 'e':
                if has_entrance:
                    continue
                has_entrance = True
            items.append({'base': base, 'p': p, 's': it[7], 'what': what, 'entrance': role == 'e', 'tile': list(t)})
    # (a tile the game roofed from its neighbours gets the kit's lid of the look's sub-kit, at the height the game lays it)
    for t, (ti, q, _lvl) in sorted(picks.items()):
        if (kit.tiles[ti].get('own') or [1, 5, 0])[1] >= 5:
            continue
        lid = kit.lid(kit.subs[look] if look is not None else None)
        if lid:
            items.append({'base': lid[0], 'p': [t[0] * T, t[1] * T, float(lid[1]), 0.0, 0.0, 0.0], 's': 1.0,
                          'what': 'piece', 'entrance': False, 'tile': list(t), 'lid': True})
    if ent and not has_entrance:
        d = kit.entrance_door()
        if d:
            t, s = ent
            q = (s - 2) % 4
            x, y = HL.yaw(q, d[1], d[2])
            rz = d[4] + q * math.pi / 2
            items.append({'base': d[0], 'p': [t[0] * T + x, t[1] * T + y, d[3], 0.0, 0.0, round(rz, 6)], 's': 1.0,
                          'what': 'door', 'entrance': True, 'tile': list(t)})
    return items


def plan(data, kit_id, size='medium', kind='home', seed=0, wings=True, shapes=None, gd=None, tries=TRIES, rooms=None,
         progress=None):
    """The best of a few layouts for the seed: {items, rooms, entrance, look, like, tiles, report}. With gd and shapes,
    each is checked (check()) and the first that's sealed is kept."""
    K = data['kits'].get(kit_id)
    if not K:
        raise ValueError('Skyforge has not learnt that kit of houses.')
    if kind not in KINDS:
        raise ValueError('There is no kind of house called %r.' % kind)
    kit = _kit(K)
    # (plans first, cheap: laid out and dressed without walking; the ones every tile of which the game has, closest
    # matches first, are walked)
    plans = []
    for k in range(LAYOUTS):
        rng = random.Random(seed * 7919 + k)
        areas, share = areas_for(K, kind, size, rng, rooms)
        L = layout(rng, areas, kind, wings, share)
        found, codes, look = choose(kit, L, rng)
        picks, missing, loose = pick(kit, L, found, look, random.Random(seed * 7919 + k * 31), {})
        lv = sum(c[2] for c in picks.values())
        # (as many rooms as asked first: one big room has the fewest hard tiles, and would always win)
        short = abs(len(set(L['tiles'].values())) - len(areas))
        plans.append(((missing, short, lv, k), k, L, found, codes, look))
    plans.sort(key=lambda p: p[0])
    best = None
    steps = tries * (REPAIRS + 1)
    for n, (_rank, k, L, found, codes, look) in enumerate(plans[:tries]):
        avoid = collections.defaultdict(set)
        for rnd in range(REPAIRS + 1 if gd is not None and shapes is not None else 1):
            if progress:
                progress(n * (REPAIRS + 1) + rnd, steps, 'Walking layout %d of %d for leaks%s' % (
                    n + 1, tries, ' (round %d: new tiles where it leaked)' % (rnd + 1) if rnd else ''))
            picks, missing, loose = pick(kit, L, found, look, random.Random(seed * 7919 + k * 31 + rnd), avoid)
            items = dress(kit, L, picks, codes, look)
            got = _result(kit, K, L, picks, codes, items, missing, loose, look, kind)
            got['picks'], got['codes'] = picks, codes
            if gd is not None and shapes is not None:
                got['report'].update(check(gd, shapes, got, codes))
            r = got['report']
            r['repairs'] = rnd
            score = (r.get('leaks', 0) + r.get('wrong_sides', 0) * 2 + r['missing'] * 3, r['loose'])
            if best is None or score < best[0]:
                best = (score, got)
            if score[0] == 0 or gd is None:
                break
            # (the tiles where it leaked take another of the game's tiles next round)
            for t in _leak_tiles(L, r):
                if t in picks:
                    avoid[t].add(picks[t][:2])
        if best[0][0] == 0 and (gd is None or best[1]['report'].get('walked')):
            break
    return best[1]


def _result(kit, K, L, picks, codes, items, missing, loose, look, kind):
    tiles = L['tiles']
    rooms = []
    names = KINDS[kind]['rooms']
    for n, r in enumerate(L['rooms']):
        ts = sorted(t for t, rr in tiles.items() if rr == r)
        if not ts:
            continue
        rects = [[t[0] * T - T / 2, t[1] * T - T / 2, t[0] * T + T / 2, t[1] * T + T / 2] for t in ts]
        mx = sum(t[0] for t in ts) / float(len(ts))
        my = sum(t[1] for t in ts) / float(len(ts))
        mid = min(ts, key=lambda t: (t[0] - mx) ** 2 + (t[1] - my) ** 2)
        label = 'Main room' if r == 0 else names[(n - 1) % len(names)]
        rooms.append({'id': 'r%d' % r, 'kind': 'main' if r == 0 else 'room', 'label': label, 'rects': rects,
                      'tiles': len(ts), 'z': 0, 'mid': [round(mx * T), round(my * T), 0],
                      'floor': [mid[0] * T, mid[1] * T, 40.0], 'passage': False})
    ent = L['entrance']
    entrance, look_dir = None, 0.0
    if ent:
        (x, y), s = ent
        dx, dy = HL.SIDES[s]
        entrance = [x * T + dx * 40, y * T + dy * 40, 0.0]
        look_dir = math.atan2(-dy, -dx)
    door = next((i for i in items if i.get('entrance')), None)
    counts = collections.Counter(i['what'] for i in items)
    W = max(t[0] for t in tiles) - min(t[0] for t in tiles) + 1
    Hh = max(t[1] for t in tiles) - min(t[1] for t in tiles) + 1
    cells = collections.Counter(kit.tiles[ti]['c'] for ti, _q, _l in picks.values())
    like = [kit.cells[c] for c, _n in cells.most_common(5)]
    return {'items': items, 'rooms': rooms, 'entrance': entrance, 'look': round(look_dir, 4), 'door': door and door['p'],
            'like': like, 'counts': dict(counts), 'doors': sorted([list(e[0]), e[1]] for e in L['doors']),
            'tiles': sorted(list(t) for t in tiles),
            'report': {'tiles': len(tiles), 'rooms': len(rooms), 'share': round(len(tiles) / float(W * Hh), 3),
                       'missing': missing, 'loose': loose, 'from': len(cells),
                       'look': kit.cells[look] if look is not None else None}}


# ---------- the check: walked for leaks, each side as wanted, measured ----------

def check(gd, shapes, got, codes=None):
    """{leaks, walked, wrong_sides, leak_at}: the shell (pieces only, doors left out so doorways walk through) walked
    from the entrance as houselearn walks the game's houses; leaks other than out through the entrance's own doorway;
    sides that don't cross as their code wants (a wall that lets you through, a doorway that doesn't)."""
    import survey
    sh = HL.dunshell.Shell()
    model = {}

    def mdl(b):
        if b not in model:
            try:
                model[b] = survey._norm(gd.describe(gd.from_key(b))[3])
            except Exception:
                model[b] = ''
        return model[b]
    for it in got['items']:
        if it['what'] == 'piece' and mdl(it['base']):
            sh.add(shapes.get(mdl(it['base'])), it['p'][:3], it['p'][3:6], it['s'])
    out = {'leaks': 0, 'walked': 0, 'wrong_sides': 0, 'leak_at': []}
    if not got['entrance']:
        return out
    x, y, z = got['entrance']
    st = HL.dunshell.start_near(sh, x, y, z, 200)
    if not st:
        out['leaks'] = 1
        out['leak_at'] = [[x, y, z, 'no floor at the entrance']]
        return out
    spots, _n = HL.walk(sh, [st])
    S = HL.dunshell.SPACE
    walked = [(kx * S, ky * S, v) for (kx, ky), v in spots.items() if v is not None and v is not False]
    out['walked'] = len(walked)
    tiles = {tuple(t) for t in got['tiles']}
    door = got.get('door')
    leaks = []
    # (a walk spot outside every tile went out through a gap; open above where nothing covers a spot)
    for (kx, ky), v in spots.items():
        px, py = kx * S, ky * S
        ij = (int(math.floor((px + T / 2) / T)), int(math.floor((py + T / 2) / T)))
        if v is False:
            continue                        # (no room to stand there: under a beam, a shelf)
        if v is None:
            if ij not in tiles and door and math.hypot(px - door[0], py - door[1]) < 200:
                continue                    # (out through the entrance's own doorway: the door closes it)
            if ij in tiles:
                leaks.append([px, py, z, 'edge into nothing'])
            continue
        if ij not in tiles:
            if door and math.hypot(px - door[0], py - door[1]) < 200:
                continue
            leaks.append([px, py, v, 'outside the walls'])
            continue
        hs = [h for h in sh.column(px, py) if h > v + 90]
        if not hs or hs[0] > v + HL.dunshell.SKY:
            leaks.append([px, py, v, 'open above'])
    out['leaks'] = len(leaks)
    out['leak_at'] = leaks[:40]
    if codes:
        wrong = []
        for (t, s), c in codes.items():
            want = {'o': 'o', 'W': 'w', 'w': 'w', 'D': 'd', 'd': 'd'}[c]
            have = HL.edge_class(sh, t[0] * T, t[1] * T, 0.0, s)
            if have != want and not (want == 'w' and have == 'x' and False):
                wrong.append([t[0], t[1], s, want, have])
        out['wrong_sides'] = len(wrong)
        out['wrong_at'] = wrong[:40]
    # (measured as the game's houses: the tiles walked on, the rooms they make)
    walked_tiles = {(int(math.floor((px + T / 2) / T)), int(math.floor((py + T / 2) / T))) for px, py, _v in walked}
    out['walked_tiles'] = len(walked_tiles & tiles)
    return out

"""Dungeon styles of one's own: a mod's own pieces built into dungeons by New dungeon, as the game's styles are.

A style is made of TWINS. Each piece of one's own stands in for one of the game's dungeon pieces (its twin): the same
footprint, its doorways in the same places, its floor at the same height. New dungeon joins the game's own sections
(dunlearn.py learnt them, with which piece stood across each opening), so a layout made only from sections whose
pieces all have twins can have every piece swapped for its twin and still fit together, and every joint is one the
game has (walked for gaps on the game's pieces, dungeon.sealed).

A style file (JSON), found in Data\\Skyforge\\DungeonStyles\\ (a mod can ship it beside its meshes) or in Skyforge's
home folder dungeon-styles\\:

  {"label": "MyMod ruin",            what New dungeon calls it
   "from": "nordic",                 the game's style the twins are of (an id New dungeon lists: nordic, imperial,
                                     dwemer, caves\\green ...)
   "twins": {"NorRmSmMid01": "MyMod_RmSmMid01", ...},
                                     game piece -> own piece, each by editor ID or key ('Skyrim.esm:013F81')
   "details": "drop",                a section's other architecture that has no twin (pillars, rubble, beams standing
                                     in a room): drop (default), keep (the game's own stays), or need (a section is
                                     used only when each of those is twinned, swapped or named to drop in contents:
                                     game rooms built partly from another kit's walls are then left out, not holed)
   "contents": {"swap": {"game thing": "own thing"}, "drop": ["game thing", ...]},
                                     anything else: rubble and vines (your own mossy rocks for the game's), lights,
                                     furniture, containers, doors: swapped or left out (the rest of the game's stays).
                                     A detail that closed a joint in the game (a rock over the seam) is kept unless
                                     swapped or dropped here, so the joint can't open
   "dress": [{"base": "MyMod_Totem01", "where": "wall", "every": 120000}, ...],
                                     decor scattered over the floor a person walks (New dungeon, and Restyle for one
                                     made before): base one name or a list to pick from; where wall (backed against
                                     one, facing out), corner, open (clear all round), floor (anywhere), ceiling (hung
                                     from what's overhead, down by "hang"), water (standing in it); every: one per so
                                     many square units of such floor (default 160000, about one a 4 x 4 m room); apart:
                                     none of the rule's own nearer (default 192); scale [low, high]; sink: down into
                                     the floor; back: against a wall or in a corner, how far its origin stands from
                                     the wall (default 16; 0 for a panel whose back is its origin); most: at most so
                                     many in the place; with: things put along
                                     with each, [{"base": a light, "x": 0, "y": 0, "z": 48}] in its own frame
   "kinds": ["chamber", "passage", ...],
                                     only sections of these kinds (entrance, boss, treasure, burial, trap, flooded,
                                     shaft, passage, dead end, chamber); default all
   "skip": ["Skyrim.esm:0151F3#0"],  sections never used (their ids, as a layout's rooms name them in 'from')
   "like": "NordicCell...",          a cell whose lighting and sound the new place copies (default: the game style's)
   "outside": [{"name": "ruined",    the style's own entrances for build_outside (default: the game's outside of the
                "door": {"base": "MyMod_DoorSlab01", "x": 0, "y": 120, "z": 480, "rz": 0},  cell the entrance came from):
                "pieces": [{"base": "MyMod_Front01", "x": 0, "y": 0, "z": 480, "rz": 0}, ...]}]}
                                     each in its own frame: front facing south (-y), z 0 the ground at its foot; the
                                     door is a load door, linked to the dungeon's own way in

What it needs at the least: twins of every structure piece of enough sections to close a layout. coverage() says
how many sections a set of twins makes whole, and which game pieces would make the most more whole next.
check_twin() compares a twin with its game piece (bounds, floor, the openings in each side, collision)."""
import collections
import json
import math
import os

import dunshell

FOLDER = 'skyforge\\dungeonstyles'
PREFIX = 'own:'
DETAILS = ('drop', 'keep', 'need')
ARCH = ('s', 'd')
WHERE = ('wall', 'corner', 'open', 'floor', 'ceiling', 'water')               # (a section part's role: structure, other architecture)


class StyleError(ValueError):
    pass


def load(path):
    """A style file read and checked for shape (names not yet looked up)."""
    try:
        with open(path, encoding='utf-8-sig') as fh:
            spec = json.load(fh)
    except (OSError, ValueError) as e:
        raise StyleError('%s: not a style file (%s)' % (os.path.basename(path), e))
    return checked(spec, os.path.basename(path))


def checked(spec, name='style'):
    if not isinstance(spec, dict):
        raise StyleError('%s: a style is a JSON object.' % name)
    if not spec.get('from'):
        raise StyleError('%s: "from" names the game style its pieces twin (nordic, imperial, dwemer, ...).' % name)
    tw = spec.get('twins')
    if not isinstance(tw, dict) or not tw:
        raise StyleError('%s: "twins" maps game pieces to your own: {"NorRmSmMid01": "MyMod_RmSmMid01"}.' % name)
    if spec.get('details', 'drop') not in DETAILS:
        raise StyleError('%s: "details" is one of %s.' % (name, ', '.join(DETAILS)))
    c = spec.get('contents') or {}
    if not isinstance(c, dict) or not isinstance(c.get('swap', {}), dict) or not isinstance(c.get('drop', []), list):
        raise StyleError('%s: "contents" is {"swap": {game: own}, "drop": [game, ...]}.' % name)
    d = spec.get('dress') or []
    if not isinstance(d, list) or not all(isinstance(r, dict) and r.get('base') for r in d):
        raise StyleError('%s: "dress" is a list of {"base": ..., "where": ..., "every": ...}.' % name)
    for r in d:
        if r.get('where', 'floor') not in WHERE:
            raise StyleError('%s: a dress rule\'s "where" is one of %s.' % (name, ', '.join(WHERE)))
    out = dict(spec)
    out.setdefault('label', os.path.splitext(name)[0])
    out.setdefault('details', 'drop')
    return out


def find(data_dir=None, view=None, home_dir=None, extra=()):
    """{style id: path} of every style file: Data\\Skyforge\\DungeonStyles (through an MO2 view when there is one),
    then the home folder's dungeon-styles (a home file of the same name wins), then extra folders."""
    out = {}

    def add(path):
        if path.lower().endswith('.json'):
            out[PREFIX + os.path.splitext(os.path.basename(path))[0].lower()] = path
    if view is not None:
        for rel, p in view.under(FOLDER):
            add(p)
    elif data_dir:
        d = os.path.join(data_dir, 'Skyforge', 'DungeonStyles')
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            add(os.path.join(d, n))
    for d in list(extra) + ([os.path.join(home_dir, 'dungeon-styles')] if home_dir else []):
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            add(os.path.join(d, n))
    return out


def resolve(spec, key_of):
    """The style with every name made a key (key_of: editor ID or key -> key, raising ValueError when there is none).
    Names that can't be found are listed, not fatal: {.., twins: {game key: own key}, missing: [..]}."""
    missing = []

    def k(n):
        try:
            return key_of(n)
        except (ValueError, KeyError):
            missing.append(str(n))
            return None
    twins = {}
    for g, o in spec['twins'].items():
        gk, ok = k(g), k(o)
        if gk and ok:
            twins[gk] = ok
    c = spec.get('contents') or {}
    swap = {}
    for g, o in (c.get('swap') or {}).items():
        gk, ok = k(g), k(o)
        if gk and ok:
            swap[gk] = ok
    drop = {x for x in (k(g) for g in (c.get('drop') or ())) if x}
    dress = []
    for r in spec.get('dress') or ():
        bs = [x for x in (k(b) for b in (r['base'] if isinstance(r['base'], list) else [r['base']])) if x]
        w = [dict(x, base=k(x['base'])) for x in r.get('with') or () if x.get('base')]
        if bs:
            dress.append(dict(r, base=bs, **{'with': [x for x in w if x['base']]}))
    outside = []
    for o in spec.get('outside') or ():
        d = o.get('door') or {}
        db = k(d.get('base')) if d.get('base') else None
        ps = [dict(p, base=k(p['base'])) for p in o.get('pieces') or () if p.get('base')]
        if db and all(p['base'] for p in ps):
            outside.append({'name': o.get('name') or 'entrance', 'door': dict(d, base=db),
                            'pieces': [p for p in ps if p['base']]})
    return dict(spec, twins=twins, swap=swap, drop=drop, missing=missing, outside=outside, dress=dress)


def entrance(R, name=None):
    """One of the style's own entrances (by name, any case; default the first), or None when it has none: {name,
    door: {base, x, y, z, rz}, pieces: [{base, x, y, z, rz, scale}]} in its own frame (front south, z 0 the ground at
    its foot). ValueError naming those it has when `name` isn't one."""
    outs = R.get('outside') or []
    if not outs:
        return None
    if not name:
        return outs[0]
    for o in outs:
        if o['name'].lower() == str(name).lower():
            return o
    raise ValueError('%s has no entrance "%s": it has %s.' % (R.get('label'), name, ', '.join(o['name'] for o in outs)))


def entrance_frame(E):
    """An entrance as build_outside lays a building out: each piece relative to the door (x, y, dz, rotation in
    radians, scale), the door's own turn, its height over the ground (sill)."""
    d = E['door']
    drz = math.radians(float(d.get('rz', 0)))
    pieces = []
    for p in E['pieces']:
        dx, dy = float(p.get('x', 0)) - float(d.get('x', 0)), float(p.get('y', 0)) - float(d.get('y', 0))
        lx, ly = dx * math.cos(drz) - dy * math.sin(drz), dx * math.sin(drz) + dy * math.cos(drz)
        pieces.append((p['base'], lx, ly, float(p.get('z', 0)) - float(d.get('z', 0)),
                       [0.0, 0.0, math.radians(float(p.get('rz', 0)))], float(p.get('scale', 1.0))))
    return pieces, drz, float(d.get('z', 0))


def _usable(sec, R):
    if sec['id'] in set(R.get('skip') or ()):
        return False
    kinds = R.get('kinds')
    if kinds and sec['kind'] not in kinds:
        return False
    tw = R['twins']
    if not all(p[0] in tw for p in sec['parts'] if p[8] == 's') or not any(p[8] == 's' for p in sec['parts']):
        return False
    if R.get('details') == 'need':
        # (the rest of its architecture each twinned, swapped or named to drop: a game room built partly from
        # another kit's walls (a cave's, a fort's) would otherwise come out with holes where they were)
        ok = set(tw) | set(R.get('swap') or ()) | set(R.get('drop') or ())
        return all(p[0] in ok for p in sec['parts'] if p[8] == 'd')
    return True


def derive(base, R):
    """The game style's learnt data cut to the sections the twins make whole (the sections themselves unchanged, so
    joints, kept verdicts and the leak walk are the game style's own)."""
    secs = [s for s in base['sections'] if _usable(s, R)]
    return dict(base, sections=secs, label=R.get('label') or base.get('label'), own=R)


def coverage(base, twins, top=15):
    """How far a set of twins (game keys) goes: {sections, whole, by_kind, next: [(game piece, sections it would
    make whole with the twins already there)]}."""
    tw = set(twins)
    whole = [s for s in base['sections'] if all(p[0] in tw for p in s['parts'] if p[8] == 's')]
    gain = collections.Counter()
    for s in base['sections']:
        lack = {p[0] for p in s['parts'] if p[8] == 's' and p[0] not in tw}
        if len(lack) == 1:
            gain[next(iter(lack))] += 1
    uses = collections.Counter(p[0] for s in base['sections'] for p in s['parts'] if p[8] == 's')
    nxt = sorted(uses, key=lambda b: (-gain[b], -uses[b]))
    return {'sections': len(base['sections']), 'whole': len(whole),
            'by_kind': dict(collections.Counter(s['kind'] for s in whole)),
            'next': [[b, gain[b], uses[b]] for b in nxt if b not in tw][:top]}


def swap(got, R):
    """A layout's items with the style's pieces put in: architecture swapped for its twin (or dropped / kept, as
    'details' says), contents swapped or dropped. Counts of what was done go in got['own'], the architecture left out
    in got['left_out']."""
    tw, sw, drop = R['twins'], R.get('swap') or {}, R.get('drop') or set()
    keep_details = R.get('details') == 'keep'
    items, n, left = [], collections.Counter(), []
    for it in got['items']:
        b = it['base']
        if it['what'] == 'piece':
            if b in tw:
                it = dict(it, base=tw[b])
                n['twinned'] += 1
            elif b in sw:
                it = dict(it, base=sw[b])
                n['swapped'] += 1
            elif b in drop:
                n['dropped'] += 1
                left.append(it)
                continue
            elif keep_details or it.get('seam'):
                # (what closed a joint in the game, a rock over the seam: kept, or the joint could open)
                n['kept'] += 1
            else:
                n['dropped'] += 1
                left.append(it)
                continue
        elif b in drop:
            n['dropped'] += 1
            continue
        elif b in sw:
            it = dict(it, base=sw[b])
            n['swapped'] += 1
        items.append(it)
    # (the architecture left out, kept aside: New dungeon puts back what leaving out opened to the void)
    return dict(got, items=items, own=dict(n), left_out=left)


# ---------- the twin check ----------
SIDE_STEP = 16.0
HEIGHTS = (64.0, 150.0)          # (above the floor: where a doorway is open to a person walking through it)
FLOOR_TOL = 12.0
BOUND_TOL = 24.0


def _bounds(tris):
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def _shell(tris):
    s = dunshell.Shell()
    s.add(tris, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 1.0)
    return s


def _up(tris):
    """Faces that face up (a floor, a stair, a ledge: what a person stands on), as a shell of their own."""
    out = []
    for t in tris:
        a, b, c = t
        n = ((b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]),
             (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
             (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        L = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if L > 1e-9 and n[2] / L > 0.35:
            out.append(t)
    return _shell(out)


def _floor(up, x, y):
    """The lowest face facing up over (x, y): where a person stands (a block's underside doesn't count)."""
    col = up.column(x, y)
    return col[0] if col else None


def _sides(lo, hi):
    """Each side of a footprint: (name, points along it just inside, the way out)."""
    out = []
    for name, fixed, a0, a1, axis, sgn in (('south (-y)', lo[1], lo[0], hi[0], 'x', -1),
                                           ('north (+y)', hi[1], lo[0], hi[0], 'x', 1),
                                           ('west (-x)', lo[0], lo[1], hi[1], 'y', -1),
                                           ('east (+x)', hi[0], lo[1], hi[1], 'y', 1)):
        n = max(1, int((a1 - a0) / SIDE_STEP))
        pts = [a0 + (i + 0.5) * (a1 - a0) / n for i in range(n)]
        out.append((name, fixed, pts, axis, sgn))
    return out


def side_states(shell, up, lo, hi):
    """Per side, each sample along it: 'open' (a floor inside and nothing across the way out at knee and chest
    height), 'wall' (a floor inside, the way out blocked) or None (no floor there to walk from)."""
    out = []
    for name, fixed, pts, axis, sgn in _sides(lo, hi):
        row = []
        for a in pts:
            x, y = (a, fixed) if axis == 'x' else (fixed, a)
            ix, iy = (x, y - sgn * 40) if axis == 'x' else (x - sgn * 40, y)
            ox, oy = (x, y + sgn * 8) if axis == 'x' else (x + sgn * 8, y)
            f = _floor(up, ix, iy)
            if f is None:
                row.append((a, None))
            else:
                row.append((a, 'wall' if any(shell.blocked(ix, iy, ox, oy, f + h) for h in HEIGHTS) else 'open'))
        out.append((name, row))
    return out


def _runs(row, want):
    runs, cur = [], None
    for a, st in row:
        if st == want and cur is None:
            cur = [a - SIDE_STEP / 2, a + SIDE_STEP / 2]
        elif st == want:
            cur[1] = a + SIDE_STEP / 2
        elif cur is not None:
            runs.append(tuple(round(v) for v in cur))
            cur = None
    if cur is not None:
        runs.append(tuple(round(v) for v in cur))
    return runs


def openings(shell, lo, hi, up=None):
    """Per side, where a person could walk out through it: [(side, [(from, to), ...])] along the side."""
    return [(name, _runs(row, 'open')) for name, row in side_states(shell, up or shell, lo, hi)]


def check_twin(game_tris, own_tris, own_collision=None, game_collision=None):
    """What differs between a twin and its game piece, from their faces in their own frames (as they would stand at
    the same place): [problem, ...] (empty: a twin) and what was measured. own_collision / game_collision: whether
    each has collision (None: not known)."""
    problems, m = [], {}
    if not own_tris:
        return ['Your piece has no faces Skyforge can read (no mesh, or the file is missing).'], m
    if not game_tris:
        return ['The game piece has no faces Skyforge can read.'], m
    gb, ob = _bounds(game_tris), _bounds(own_tris)
    m['game_bounds'], m['own_bounds'] = [round(v) for v in gb], [round(v) for v in ob]
    for i, what in ((0, 'west edge (x)'), (1, 'south edge (y)'), (3, 'east edge (x)'), (4, 'north edge (y)')):
        if abs(gb[i] - ob[i]) > BOUND_TOL:
            problems.append('Footprint: the %s is at %d, the game piece\'s at %d.' % (what, ob[i], gb[i]))
    G, O = _shell(game_tris), _shell(own_tris)
    GU, OU = _up(game_tris), _up(own_tris)
    lo, hi = (gb[0], gb[1]), (gb[3], gb[4])
    off, n, worst = 0, 0, (0.0, None)
    holes = 0
    step = 32.0
    x = lo[0] + step / 2
    while x < hi[0]:
        y = lo[1] + step / 2
        while y < hi[1]:
            fg, fo = _floor(GU, x, y), _floor(OU, x, y)
            if fg is not None:
                n += 1
                if fo is None:
                    holes += 1
                elif abs(fg - fo) > FLOOR_TOL:
                    off += 1
                    if abs(fg - fo) > abs(worst[0]):
                        worst = (fo - fg, (round(x), round(y), round(fg)))
            y += step
        x += step
    m['floor_points'], m['floor_off'], m['floor_missing'] = n, off, holes
    if n and off > max(2, 0.05 * n):
        problems.append('Floor: %d of %d spots are more than %d off the game piece\'s (worst %+d at %s).' % (
            off, n, FLOOR_TOL, worst[0], list(worst[1])))
    if n and holes > max(2, 0.05 * n):
        problems.append('Floor: %d of %d spots have no surface where the game piece has one.' % (holes, n))
    gs, os_ = dict(side_states(G, GU, lo, hi)), dict(side_states(O, OU, lo, hi))
    m['openings'] = {k: {'game': _runs(gs[k], 'open'), 'own': _runs(os_[k], 'open')} for k in gs}
    for side, row in gs.items():
        mine = dict(os_[side])
        states = [st for _a, st in row]
        for want, have, say in (('open', 'wall', 'the game piece is open on its %s side from %d to %d; yours is '
                                                   'closed there'),
                                ('wall', 'open', 'yours is open on its %s side from %d to %d; the game piece is '
                                                 'closed there (a way out into nothing)')):
            bad = []
            for k, (a, st) in enumerate(row):
                # (not within BOUND_TOL of where the game piece changes: an opening may be that much wider or narrower)
                near = range(max(0, k - int(BOUND_TOL // SIDE_STEP) - 1), min(len(row), k + int(BOUND_TOL // SIDE_STEP) + 2))
                if st == want and mine.get(a) == have and all(states[q] == want for q in near):
                    bad.append((a, 'x'))
                else:
                    bad.append((a, None))
            for c, d in _runs(bad, 'x'):
                if d - c >= 32:
                    problems.append('Opening: ' + say % (side, c, d) + '.')
    if own_collision is False and game_collision is not False:
        problems.append('Collision: yours has none, the game piece has (people would walk through it).')
    m['collision'] = own_collision
    return problems, m


def tris_of(shapes, model):
    """A model's faces, [(a, b, c)], from dunshell.Shapes."""
    if not model:
        return []
    return [t[:3] for t in shapes.get(model)]


# ---------- decor scattered by a style's "dress" rules over the floor a person walks ----------
def spot_kinds(shell, walked, water=None):
    """Each walked spot (x, y, z) with what's round it: {p, walls: [(dx, dy) to each side blocked], wall_at:
    [distance to each of those walls], kind: 'wall' | 'corner' | 'open' | 'floor', water: standing in water, over:
    height of what's overhead or None}."""
    S = dunshell.SPACE
    out = []
    for x, y, z in walked:
        walls = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                 if shell.blocked(x, y, x + dx * S, y + dy * S, z + 60)]
        clear = not walls and not any(shell.blocked(x, y, x + dx * 2.5 * S, y + dy * 2.5 * S, z + 60)
                                      for dx, dy in ((0.7, 0.7), (-0.7, 0.7), (0.7, -0.7), (-0.7, -0.7), (1, 0),
                                                     (-1, 0), (0, 1), (0, -1)))
        perp = any(a[0] * b[0] + a[1] * b[1] == 0 for i, a in enumerate(walls) for b in walls[i + 1:])
        kind = 'corner' if perp else 'wall' if walls else 'open' if clear else 'floor'
        hs = [h for h in shell.column(x, y) if h > z + 90]
        at = []
        for dx, dy in walls:
            got = dunshell.ray(shell, (x, y, z + 60), (dx, dy, 0.0), S * 1.5)
            at.append(got[0] if got else S)
        out.append({'p': (x, y, z), 'walls': walls, 'wall_at': at, 'kind': kind, 'over': hs[0] if hs else None,
                    'water': water is not None and z < water - 8})
    return out


def dress(spots, rules, rng, taken=()):
    """Things placed by the rules over the spots (spot_kinds): [{base, p: [x, y, z, 0, 0, rz], s, rule}]. Against a
    wall a thing backs onto it, facing out (its front +y, as the game's furniture); elsewhere turned at random.
    taken: points already holding something, kept clear of by 64."""
    placed = []
    near = [tuple(t[:3]) for t in taken]
    area = (dunshell.SPACE ** 2)
    for i, r in enumerate(rules):
        where = r.get('where', 'floor')
        if where == 'ceiling':
            pool = [s for s in spots if s['over'] is not None and s['kind'] in ('open', 'floor')]
        elif where == 'water':
            pool = [s for s in spots if s['water']]
        elif where == 'floor':
            pool = [s for s in spots if not s['water']]
        else:
            pool = [s for s in spots if s['kind'] == where and not s['water']]
        want = int(len(pool) * area / float(r.get('every') or 160000) + rng.random())
        if r.get('most') is not None:
            want = min(want, int(r['most']))
        apart, mine = float(r.get('apart') or 192), []
        rng.shuffle(pool)
        lo, hi = (r.get('scale') or (1.0, 1.0))[:2]
        for s in pool:
            if len(mine) >= want:
                break
            x, y, z = s['p']
            if any((x - a) ** 2 + (y - b) ** 2 < apart * apart for a, b, _c in mine):
                continue
            if any((x - a) ** 2 + (y - b) ** 2 < 64 * 64 and abs(z - c) < 200 for a, b, c in near):
                continue
            if s['walls'] and where in ('wall', 'corner'):
                wx = sum(w[0] for w in s['walls'])
                wy = sum(w[1] for w in s['walls'])
                rz = math.atan2(-wx, -wy)
                # (backed up to the wall: its origin 'back' from each wall it stands by, measured; a step's guess
                # left a glowing tablet floating up to 31 off the wall, owner in game 7 Dec 2026)
                at = s.get('wall_at')
                if at and len(at) == len(s['walls']):
                    bk = float(r.get('back', 16))
                    for (dx, dy), dist in zip(s['walls'], at):
                        x, y = x + dx * max(0.0, dist - bk), y + dy * max(0.0, dist - bk)
                else:
                    x, y = x + wx * 0.35 * dunshell.SPACE, y + wy * 0.35 * dunshell.SPACE
            else:
                rz = rng.uniform(-math.pi, math.pi)
            if where == 'ceiling':
                z = s['over'] - float(r.get('hang') or 0)
            else:
                z = z - float(r.get('sink') or 0)
            b = rng.choice(r['base'])
            sc = round(rng.uniform(lo, hi), 3)
            placed.append({'base': b, 'p': [round(x, 1), round(y, 1), round(z, 1), 0.0, 0.0, round(rz, 4)],
                           's': sc, 'rule': i})
            for w in r.get('with') or ():
                ox, oy = float(w.get('x', 0)) * sc, float(w.get('y', 0)) * sc
                # (turned with the thing: rz clockwise seen from above)
                wx = x + ox * math.cos(rz) + oy * math.sin(rz)
                wy = y - ox * math.sin(rz) + oy * math.cos(rz)
                placed.append({'base': w['base'], 'p': [round(wx, 1), round(wy, 1), round(z + float(w.get('z', 0)) * sc, 1),
                                                        0.0, 0.0, round(rz, 4)], 's': 1.0, 'rule': i})
            mine.append((x, y, z))
            near.append((x, y, z))
    return placed

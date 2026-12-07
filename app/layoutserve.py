"""Copy a game place's layout (towns session, 6 Dec 2026; learnt making a swamp world's villages: the game's own towns,
temples and forts are the best plans there are, and a mod with its own look of a kit (Morthal's houses repainted as
stilt huts, a Nordic temple's stones as a xanmeer) needs them laid out the way Bethesda laid out the kit).

copy({from, to/world, x, y, turn, swap, ...}): the placed pieces of a game location (its exterior cells' XLCN) or of a
circle round a point, put down at x, y of any world turned `turn` degrees clockwise, each piece's base swapped where
`swap` names a twin (by the game model or editor ID), the ground under it made the shape the game's is there (the
place's middle at `level`), blended back into the ground round it; trees, rocks and plants inside taken away. Load
doors come unlinked: locked 'Requires key' until something is built behind them. One Undo.

POST /api/layout {from, ...}; GET /api/layout?from=&r= (what would come, nothing changed)."""
import math
import struct

from dressserve import turned, _local, _world

S = None


def bind(server):
    global S
    S = server


TYPES = {'STAT', 'MSTT', 'SCOL', 'FURN', 'CONT', 'LIGH', 'ACTI', 'DOOR'}
SKIP_WORDS = ('snow', 'frost', 'ice0', 'icicle', 'marker', 'fxmist', 'fxsmoke', 'fxfog', 'fxambient', 'critter',
              'hjaalmarch', 'banner', 'dragonclaw')
SKIP_EDID = ('fx', 'sign', 'dlc1_wesc', 'dlc2_wesc', 'wesc', 'cwsiege', 'cwcamp')    # (effects, shop signs, events)
LANDSCAPE = ('landscape\\', 'plants\\', 'trees\\')
CLEAR_TYPES = ('TREE', 'FLOR', 'GRAS')
CLEAR_WORDS = ('tree', 'rock', 'bush', 'shrub', 'plant', 'fern', 'grass', 'stump', 'log', 'boulder', 'flower', 'reed',
               'snag', 'cliff', 'mush')
REQUIRES_KEY = 255
WATER_NEAR = 600.0         # (a game place whose middle is this close over its water is a place by water)
WORK_WARN = 400.0          # (mean earthworks under the pieces above which the copy says so)
AREA_PAD = 600.0           # (how far past a location's own pieces the cells round it are taken from)
DOOR_NEAR = 200.0          # (a load door counts as on a building within this of its outline)
FADE_MAX = 3000.0           # (the farthest a town's ground fades back into the land round it)
CLEAR_PAD = 250.0           # (trees and rocks this close to a piece's outline go: a crown through a roof)
KEEP_WORDS = ('road', 'walkway', 'path', 'bridge', 'dock', 'causeway', 'mapmarker', 'marker')


def _model(fid):
    try:
        return (S.GD.describe(fid)[3] or '').lower().replace('/', '\\').lstrip('\\')
    except (KeyError, ValueError, IndexError):
        return ''


def _norm_model(m):
    m = str(m or '').lower().replace('/', '\\').lstrip('\\')
    return m[7:] if m.startswith('meshes\\') else m


def _by_edid(name, kind):
    """A loaded form by editor ID whose record type `kind` accepts (S._edid_all: made once a load)."""
    for f in S._edid_all().get(str(name).lower(), ()):
        if f in S.GD.forms and kind(S.GD.forms[f][1].tag):
            return f
    return None


def _record(name):
    """A record from a key or an editor ID (loaded files only)."""
    gd = S.GD
    k = str(name).strip()
    if ':' in k or k.startswith('+R'):
        return k if k.startswith('+R') else gd.key(gd.from_key(k))
    fid = _by_edid(k, lambda t: t not in ('REFR', 'ACHR', 'PGRE', 'PHZD'))
    if fid is None:
        # (a record made since Save, by its editor ID: a style file naming the people just made for it)
        for rk, e in S.ED.records.items():
            if rk.startswith('%+R') and isinstance(e, dict) and e.get('EDID') == k and not e.get('_deleted'):
                return rk[1:]
        raise ValueError('There is no record with the editor ID %s in the files loaded.' % k)
    return gd.key(fid)


def _game_world(name):
    gd = S.GD
    if name is None:
        name = 'Tamriel'
    k = str(name)
    if ':' in k:
        return gd.from_key(k)
    fid = _by_edid(k, lambda t: t == 'WRLD')
    if fid is None:
        raise ValueError('There is no worldspace %s in the game.' % k)
    return fid


def _location(name):
    gd = S.GD
    for n in (str(name), str(name) + 'Location'):
        f = _by_edid(n, lambda t: t == 'LCTN')
        if f is not None:
            return f
    raise ValueError('There is no location %s in the game: give its editor ID (MorthalLocation, RagnvaldLocation…) or '
                     'from_world with from_x, from_y and r.' % name)


def gather(body):
    """The game place's pieces: [(ref dict, model, type)], its world, middle (x, y) and the ground there."""
    gd = S.GD
    frm = body.get('from')
    r = float(body['r']) if body.get('r') else None
    loc = None
    if frm and body.get('from_x') is None:
        loc = _location(frm)
        world = None
        cells = []
        for w, grid in ((w, gd.grid(w)) for w in [_game_world(body.get('from_world'))]):
            for (cx, cy), c in grid.items():
                try:
                    x = gd.fields(c).get('XLCN')
                except (KeyError, ValueError):
                    continue
                if x and len(x) == 4 and gd.to_global(gd.forms[c][0], struct.unpack('<I', x)[0]) == loc:
                    cells.append((cx, cy, c))
                    world = w
        if not cells:
            raise ValueError('%s has no outdoor cells in %s.' % (gd.edid(loc), gd.edid(_game_world(body.get('from_world')))))
    else:
        world = _game_world(body.get('from_world'))
        if body.get('from_x') is None or r is None:
            raise ValueError('Say what to copy: from (a location\'s editor ID), or from_x, from_y and r.')
        fx, fy = float(body['from_x']), float(body['from_y'])
        size = gd.CELL_SIZE
        grid = gd.grid(world)
        cells = [(cx, cy, grid[(cx, cy)]) for cx in range(int(math.floor((fx - r) / size)), int(math.floor((fx + r) / size)) + 1)
                 for cy in range(int(math.floor((fy - r) / size)), int(math.floor((fy + r) / size)) + 1) if (cx, cy) in grid]
    skip = tuple(w.lower() for w in (body.get('skip') or ())) + SKIP_WORDS
    keep_land = bool(body.get('landscape'))
    types = set(body.get('types') or TYPES)
    seen, out, dropped = set(), [], {}
    area = None
    if loc is not None:
        # (the cells round the location's too, for what stands within its area: a house across a cell border can sit
        # in a cell of its own location while its door and steps are in the town's: Morthal's came as a lone door)
        have = {(cx, cy) for cx, cy, _c in cells}
        grid = gd.grid(world)
        ring = {(cx + dx, cy + dy) for cx, cy in have for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - have
        cells = cells + [(cx, cy, grid[(cx, cy)]) for cx, cy in sorted(ring) if (cx, cy) in grid]
    for _cx, _cy, c in cells:
        for ref in gd.refs(c):
            if ref['ref'] in seen or not ref['pos'] or ref['base'] not in gd.forms:
                continue
            if loc is not None and (_cx, _cy) not in have:
                if area is None:
                    pts = [q[0]['pos'] for q in out] or [[0, 0]]
                    area = (min(p[0] for p in pts) - AREA_PAD, min(p[1] for p in pts) - AREA_PAD,
                            max(p[0] for p in pts) + AREA_PAD, max(p[1] for p in pts) + AREA_PAD)
                if not (area[0] <= ref['pos'][0] <= area[2] and area[1] <= ref['pos'][1] <= area[3]):
                    continue
            seen.add(ref['ref'])
            tag = gd.forms[ref['base']][1].tag
            entry = gd.cell_refs.get(c, {}).get(ref['ref'])
            if entry is not None and entry[1].flags & 0x800:
                continue                                        # (initially disabled)
            if ref['parent']:
                continue                                        # (comes and goes with something else: quests, Hearthfire)
            if tag not in types:
                continue
            m = _norm_model(_model(ref['base']))
            low = (gd.edid(ref['base']) or '').lower()
            if not m:
                continue
            why = None
            if m.startswith(LANDSCAPE) and not keep_land:
                why = 'landscape'
            elif any(w in m or w in low for w in skip) or low.startswith(SKIP_EDID):
                why = 'skipped'
            out.append((ref, m, tag, why))
    if not out:
        raise ValueError('Nothing to copy there.')
    xs = [q[0]['pos'][0] for q in out]
    ys = [q[0]['pos'][1] for q in out]
    if body.get('from_x') is not None:
        mx, my = float(body['from_x']), float(body['from_y'])
    else:
        mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    if r is not None:
        out = [q for q in out if math.hypot(q[0]['pos'][0] - mx, q[0]['pos'][1] - my) <= r]
    return {'pieces': out, 'world': world, 'middle': (mx, my), 'loc': loc, 'dropped': dropped}


class _Ground:
    """Heights of a world by point, cells read once."""
    def __init__(self, world_key):
        self.world = world_key
        self.cells = {}
        self.waters = {}

    def cell(self, cx, cy):
        if (cx, cy) not in self.cells:
            got = S.world_cells(self.world, [(cx, cy)], things=False)
            c = next((c for c in got if c.get('land') and c['x'] == cx and c['y'] == cy), None)
            self.cells[(cx, cy)] = c['land']['h'] if c else None
            self.waters[(cx, cy)] = c.get('water') if c else None
        return self.cells[(cx, cy)]

    def water(self, x, y):
        size = S.GD.CELL_SIZE
        k = (int(math.floor(x / size)), int(math.floor(y / size)))
        self.cell(*k)
        return self.waters.get(k)

    def at(self, x, y):
        import navgame
        size = S.GD.CELL_SIZE
        cx, cy = int(math.floor(x / size)), int(math.floor(y / size))
        h = self.cell(cx, cy)
        return None if h is None else navgame.ground_at(h, cx * size, cy * size, x, y, size)


def _swaps(body):
    """{game model or editor ID (lower): target key}."""
    out = {}
    for k, v in (body.get('swap') or {}).items():
        if not v:
            continue
        out[_norm_model(k) if ('\\' in k or '/' in k or k.lower().endswith('.nif')) else str(k).lower()] = _record(v)
    return out


import re
SNOWY = re.compile(r'snow|_sn$|frost')
_PLAIN = {}


def _plain_twin(fid, model):
    """The same piece without its snow: a record of the same type and model whose editor ID has no snow word (the game
    gives most buildings a 'Snow' copy that only adds a snow material), or None."""
    gd = S.GD
    if _PLAIN.get('gd') is not gd:
        _PLAIN.clear()
        _PLAIN['gd'] = gd
        by = {}
        for f, (_i, r) in gd.forms.items():
            if r.tag in ('STAT', 'SCOL'):
                e = gd.edid(f) or ''
                if e and not SNOWY.search(e.lower()):
                    mm = _norm_model(_model(f))
                    if mm:
                        by.setdefault(mm, f)
        _PLAIN['by'] = by
    f = _PLAIN['by'].get(model)
    if f is None or any(w in (gd.edid(f) or '').lower() for w in SKIP_WORDS if w != 'snow'):
        return None
    return gd.key(f)


def _plan(body):
    gd = S.GD
    got = gather(body)
    swaps = _swaps(body)
    only = bool(body.get('swap_only'))
    keep_types = set(body.get('keep_types') or ())
    pieces, swapped, kept, dropped = [], {}, {}, dict(got['dropped'])
    for ref, m, tag, why in got['pieces']:
        edid = (gd.edid(ref['base']) or '').lower()
        to = swaps.get(edid) or swaps.get(m)
        if to is None and why == 'skipped' and SNOWY.search(edid):
            to = _plain_twin(ref['base'], m)    # (Morthal's smithy is FarmhouseSmith01Snow: its plain self, same model)
        if to is None and why:
            dropped[why] = dropped.get(why, 0) + 1
            continue
        if to is None and only and tag not in keep_types:
            dropped['no twin'] = dropped.get('no twin', 0) + 1
            continue
        if to is not None:
            swapped[edid] = to
        else:
            kept[edid] = kept.get(edid, 0) + 1
        pieces.append({'ref': ref, 'base': to or gd.key(ref['base']), 'type': tag, 'model': m,
                       'door': tag == 'DOOR' and ref['leads']})
    # (no door with no building at it: a load door whose house didn't come stood alone in a field)
    import exteriorserve
    built = []
    for p in pieces:
        if p['type'] in ('STAT', 'SCOL') and p['model'].startswith(('architecture\\', 'dungeons\\')):
            box = exteriorserve._obnd(p['ref']['base'])
            if box:
                built.append((box, p['ref']))
    keep = []
    for p in pieces:
        if p['door']:
            rp = p['ref']
            near = any(exteriorserve._dist_to_box(box, ref['pos'], ref['scale'] or 1.0, ref['rot'][2], rp['pos'][0],
                                                  rp['pos'][1]) <= DOOR_NEAR for box, ref in built if ref is not rp)
            if not near:
                dropped['door with no building'] = dropped.get('door with no building', 0) + 1
                continue
        keep.append(p)
    pieces = keep
    got.update(pieces=pieces, swapped=swapped, kept=kept, dropped=dropped)
    return got


def info(q):
    """GET /api/layout?from=&r=&from_world=&from_x=&from_y=: what copy would bring, nothing changed."""
    q = dict(q or {})
    for k in ('swap', 'skip', 'types'):
        q.pop(k, None)
    with S._lock:
        got = _plan(q)
    return _summary(got)


def _summary(got):
    gd = S.GD
    counts = {}
    for p in got['pieces']:
        e = gd.edid(p['ref']['base']) or p['base']
        counts[e] = counts.get(e, 0) + 1
    xs = [p['ref']['pos'][0] for p in got['pieces']]
    ys = [p['ref']['pos'][1] for p in got['pieces']]
    return {'from': gd.edid(got['loc']) if got['loc'] else None, 'game_world': gd.edid(got['world']),
            'middle': [round(v) for v in got['middle']], 'pieces': len(got['pieces']),
            'across': [round(max(xs) - min(xs)), round(max(ys) - min(ys))] if xs else [0, 0],
            'radius': round(max([math.hypot(x - got['middle'][0], y - got['middle'][1]) for x, y in zip(xs, ys)] or [0])),
            'kinds': sorted(counts.items(), key=lambda kv: -kv[1])[:40], 'dropped': got['dropped'],
            'swapped': len(got.get('swapped') or {}), 'doors': sum(1 for p in got['pieces'] if p['door'])}


def _driest(dst, offs, x, y, near, above, level=None):
    """The middle within `near` of x, y where the pieces stand on the most ground already above the water and the
    least uneven: (x, y). Its cost: the mean height ground would have to be raised to stand clear of the water, the
    spread of the ground under the pieces, a little for each unit away from where asked."""
    step = max(256.0, near / 12)
    pts = offs[::max(1, len(offs) // 60)]
    best = None
    n = int(near // step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            cx, cy = x + i * step, y + j * step
            if math.hypot(cx - x, cy - y) > near:
                continue
            w = dst.water(cx, cy)
            gs = [dst.at(cx + ox, cy + oy) for ox, oy in pts]
            if any(g is None for g in gs):
                continue
            fill = sum(max(0.0, (w if w is not None else -1e9) + above - g) for g in gs) / len(gs)
            mean = sum(gs) / len(gs)
            spread = (sum((g - mean) ** 2 for g in gs) / len(gs)) ** 0.5
            cost = fill + 0.3 * spread + 0.02 * math.hypot(cx - x, cy - y)
            if level is not None:               # (the town at the height asked: the spot needing least earthworks)
                cost += sum(abs(g - level) for g in gs) / len(gs)
            if best is None or cost < best[0]:
                best = (cost, cx, cy)
    if best is None:
        raise ValueError('No room for it within %d of %d, %d.' % (near, x, y))
    return best[1], best[2]


STEP_MAX = 1000.0          # (VHGT keeps a step of at most 127 x 8 = 1,016 between neighbouring points)


def _repaint_raised(land, olds):
    """Ground the copy lifted out of the water gets the texture the dry ground round it shows most, not its lake bed
    (a village's lifted lake bed read as pale ice patches in the game). Changes each such cell's quarters in place; returns
    how many points."""
    import landgen
    import land as landmod
    dry = {}
    raised = []
    for e, (old, water) in zip(land, olds):
        if water is None:
            raised.append(())
            continue
        h = e['land']['h']
        fr = [landgen.quarter_fractions(q) for q in e['land']['q']]
        pts = []
        for rr in range(33):
            for kk in range(33):
                qs = [(qy * 2 + qx, (rr - 16 * qy) * 17 + (kk - 16 * qx)) for qy in (0, 1) for qx in (0, 1)
                      if 16 * qy <= rr <= 16 * qy + 16 and 16 * qx <= kk <= 16 * qx + 16]
                was, now = old[rr * 33 + kk], h[rr * 33 + kk]
                if was >= water + 40:
                    q, i = qs[0]
                    top = max(fr[q].items(), key=lambda kv: kv[1][i], default=(None, None))[0]
                    if top:
                        dry[top] = dry.get(top, 0) + 1
                elif was < water + 8 <= now:
                    pts.append(qs)
        raised.append(pts)
    if not dry or not any(raised):
        return 0
    key = max(dry.items(), key=lambda kv: kv[1])[0]
    seen = {}

    def tex_of(k):
        try:
            return landmod.texture_of_fid(S.GD, S.GD.from_key(k), seen)
        except (KeyError, ValueError):
            return landmod.DEFAULT_TEXTURE
    n = 0
    for e, pts in zip(land, raised):
        if not pts:
            continue
        quarters = [dict(q, layers=[dict(l, a=list(l['a'])) for l in q['layers']]) for q in e['land']['q']]
        fr = [landgen.quarter_fractions(q) for q in quarters]
        touched = set()
        for qs in pts:
            for q, i in qs:
                for v in fr[q].values():
                    v[i] = 0.0
                fr[q].setdefault(key, [0.0] * 289)[i] = 1.0
                touched.add(q)
            n += 1
        for q in touched:
            quarters[q] = landgen.compose(fr[q], tex_of)
        e['land']['q'] = quarters
    return n


def _ease_steps(land, xys, dst):
    """No two neighbouring ground points more than STEP_MAX apart: the changed cells' points eased together (each pair
    over it closes by the excess, shared between them; points of cells not changed hold still), over the whole area at
    once so neighbouring cells keep meeting. The game's own steepest steps are 1,016 (VHGT's limit): a copied mountain
    temple's ground, sampled turned, had steps of 1,600 that Save would have cut short. Returns how many points moved."""
    pts = {}
    own = {}
    for e, (ax, ay) in zip(land, xys):
        h = e['land']['h']
        for rr in range(33):
            for kk in range(33):
                k = (ax * 32 + kk, ay * 32 + rr)
                pts[k] = h[rr * 33 + kk]
                own.setdefault(k, []).append((h, rr * 33 + kk))
    size = S.GD.CELL_SIZE
    fixed = {}

    def value(k):
        if k in pts:
            return pts[k]
        if k not in fixed:
            fixed[k] = dst.at(k[0] * size / 32, k[1] * size / 32)
        return fixed[k]
    moved = set()
    for _ in range(60):
        worst = 0.0
        for k in list(pts):
            for d in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                n = (k[0] + d[0], k[1] + d[1])
                vn = value(n)
                if vn is None:
                    continue
                diff = pts[k] - vn
                over = abs(diff) - STEP_MAX
                if over <= 0:
                    continue
                worst = max(worst, over)
                sign = 1 if diff > 0 else -1
                if n in pts:
                    pts[k] -= sign * over / 2
                    pts[n] += sign * over / 2
                    moved.add(n)
                else:
                    pts[k] -= sign * over
                moved.add(k)
        if worst <= 0:
            break
    for k in moved:
        for h, i in own.get(k, ()):
            h[i] = round(pts[k], 2)
    return len(moved)


ROADLIKE = ('landscape\\roads\\', 'roads\\')
BOATS = re.compile(r'boat|ship(?!ment)|canoe|rowboat')
BOAT_SHORE = 800.0          # (a boat is kept with water this close)


def _on_ground(p):
    """A street or path piece: it lies on the ground, the ground isn't shaped for it."""
    m = p['model']
    return m.startswith(ROADLIKE) or 'roadchunk' in (S.GD.edid(p['ref']['base']) or '').lower()


def _distance_to(placed, pad, reach):
    """dist(x, y): how far the point is from the nearest piece's outline grown by pad (0 inside), at most reach.
    The ground is shaped as the game's only there: between the buildings and along roads through the town the land
    stays as it was (a whole circle of Morthal's ground, bluffs and all, had put a wall in a village's road)."""
    import exteriorserve
    grid = {}
    G = 1024.0
    for p, px, py, _pz, ang in placed:
        box = exteriorserve._obnd(p['ref']['base'])
        if not box or p['type'] not in ('STAT', 'SCOL', 'FURN', 'CONT', 'DOOR', 'MSTT') or _on_ground(p):
            continue
        s = p['ref']['scale'] or 1.0
        x1, y1, x2, y2 = box[0] * s - pad, box[1] * s - pad, box[3] * s + pad, box[4] * s + pad
        r = math.hypot(max(-x1, x2), max(-y1, y2)) + reach
        item = (px, py, ang[2], x1, y1, x2, y2)
        for gx in range(int(math.floor((px - r) / G)), int(math.floor((px + r) / G)) + 1):
            for gy in range(int(math.floor((py - r) / G)), int(math.floor((py + r) / G)) + 1):
                grid.setdefault((gx, gy), []).append(item)

    def dist(x, y):
        best = reach
        for px, py, rz, x1, y1, x2, y2 in grid.get((int(math.floor(x / G)), int(math.floor(y / G))), ()):
            lx, ly = _local(x - px, y - py, rz)
            d = math.hypot(max(x1 - lx, 0.0, lx - x2), max(y1 - ly, 0.0, ly - y2))
            if d < best:
                best = d
                if d == 0:
                    break
        return best
    return dist


def _footprints(placed, pad):
    """in(x, y): does the point stand within pad of a placed piece's outline (its bounds, turned)?"""
    import exteriorserve
    grid = {}
    G = 1024.0
    for p, px, py, _pz, ang in placed:
        box = exteriorserve._obnd(p['ref']['base'])
        if not box:
            continue
        s = p['ref']['scale'] or 1.0
        x1, y1, x2, y2 = box[0] * s - pad, box[1] * s - pad, box[3] * s + pad, box[4] * s + pad
        reach = math.hypot(max(-x1, x2), max(-y1, y2))
        item = (px, py, ang[2], x1, y1, x2, y2)
        for gx in range(int(math.floor((px - reach) / G)), int(math.floor((px + reach) / G)) + 1):
            for gy in range(int(math.floor((py - reach) / G)), int(math.floor((py + reach) / G)) + 1):
                grid.setdefault((gx, gy), []).append(item)

    def inside(x, y):
        for px, py, rz, x1, y1, x2, y2 in grid.get((int(math.floor(x / G)), int(math.floor(y / G))), ()):
            lx, ly = _local(x - px, y - py, rz)
            if x1 <= lx <= x2 and y1 <= ly <= y2:
                return True
        return False
    return inside


def copy(body):
    """POST /api/layout: the copy made (see the module's note). {pieces, keys, level, cells, cleared, doors, ...}"""
    import navgame
    gd = S.GD
    x, y = float(body['x']), float(body['y'])
    turn = math.radians(float(body.get('turn', 0)))
    edge = float(body.get('edge', 600))
    ground_mode = body.get('ground', 'copy')
    with S._lock:
        got = _plan(body)
        if not got['pieces']:
            raise ValueError('Nothing left to copy once the pieces without a twin were left out.')
        import exteriorserve
        world, cell_at = exteriorserve._place_world({'world': body.get('to') or body.get('world'),
                                                     'place': body.get('place')})
        src = _Ground(gd.key(got['world']))
        dst = _Ground(world)
        mx, my = got['middle']
        src_level = src.at(mx, my)
        if src_level is None:
            raise ValueError('The game place has no ground at its middle.')
        notes = []
        size = gd.CELL_SIZE
        above = float(body.get('above_water', 24))
        offs = [_world(p['ref']['pos'][0] - mx, p['ref']['pos'][1] - my, turn) for p in got['pieces']]
        asked = (x, y)
        if body.get('near'):
            x, y = _driest(dst, offs, x, y, float(body['near']), above,
                           float(body['level']) if body.get('level') is not None else None)
        if dst.at(x, y) is None:
            raise ValueError('There is no ground at %d, %d.' % (x, y))
        under = sorted(g for g in (dst.at(x + ox, y + oy) for ox, oy in offs) if g is not None)
        water = dst.water(x, y)
        if body.get('level') is not None:
            level = float(body['level'])
        else:
            level = under[len(under) // 2] if under else dst.at(x, y)     # (the ground under most pieces)
            if water is not None and level < water + above:
                level = water + above
        # (a place by water (Dawnstar on its sea, Morthal on its river): its water laid on ours, so ground, piers and
        # boats keep their height over the water as in the game; a level by the land alone sank Dawnstar's ship)
        sw, ow = src.water(mx, my), dst.water(x, y)
        if body.get('match_water', True) and sw is not None and ow is not None and src_level - sw < WATER_NEAR:
            level = ow + max(src_level - sw, float(body.get('above_water', 24)))
            notes.append('By water in the game: its water put at this world\'s (%d), the ground %d over it.'
                         % (ow, level - ow))
        dz = level - src_level
        work = sum(abs(g - level) for g in under) / len(under) if under else 0.0
        if work > WORK_WARN:
            notes.append('The ground under it is on average %d from the height asked (%d): expect cuts and fills; '
                         'give near to look further for flatter ground, or another level.' % (work, level))
        # (where the pieces stand, turned and moved)
        placed = []
        for p in got['pieces']:
            ref = p['ref']
            ox, oy = _world(ref['pos'][0] - mx, ref['pos'][1] - my, turn)
            placed.append((p, x + ox, y + oy, ref['pos'][2] + dz, turned(list(ref['rot']), turn)))
        radius = max(math.hypot(q[1] - x, q[2] - y) for q in placed) + 200.0
        n0 = len(S.ED.undo)
        cells_changed = 0
        moves = []
        if ground_mode in ('copy', 'flatten'):
            outer = radius + edge
            under = None if body.get('shape') == 'all' else _distance_to(placed, float(body.get('pad', 300)), FADE_MAX)
            outer = radius + FADE_MAX if under is not None else outer
            land_xy, land_old = [], []
            # (one fade length for the whole town, 1.5 x the most it lifts or lowers the ground under a piece: no step
            # steeper than ~34 degrees, and no jump where the length would change from point to point)
            span = edge
            if under is not None:
                most = 0.0
                for p, px, py, _pz, _a in placed:
                    g0 = dst.at(px, py)
                    if ground_mode == 'copy':
                        lx, ly = _local(px - x, py - y, turn)
                        gs = src.at(mx + lx, my + ly)
                        want0 = level if gs is None else gs + dz
                    else:
                        want0 = level
                    if g0 is not None:
                        most = max(most, abs(want0 - g0))
                span = min(FADE_MAX, max(edge, 1.5 * most))
            land = []
            for ax in range(int(math.floor((x - outer) / size)), int(math.floor((x + outer) / size)) + 1):
                for ay in range(int(math.floor((y - outer) / size)), int(math.floor((y + outer) / size)) + 1):
                    for c in S.world_cells(world, [(ax, ay)], things=True):
                        if not c.get('land') or not c.get('cell') or c['x'] != ax or c['y'] != ay:
                            continue
                        old = c['land']['h']
                        h = list(old)
                        ox0, oy0 = ax * size, ay * size
                        step = size / 32
                        changed = False
                        for rr in range(33):
                            for kk in range(33):
                                px, py = ox0 + kk * step, oy0 + rr * step
                                d = math.hypot(px - x, py - y)
                                if d >= outer:
                                    continue
                                if ground_mode == 'copy':
                                    lx, ly = _local(px - x, py - y, turn)
                                    g = src.at(mx + lx, my + ly)
                                    want = level if g is None else g + dz
                                else:
                                    want = level
                                if under is not None:       # (only under and round the pieces)
                                    du = under(px, py)
                                    if du >= FADE_MAX:
                                        continue
                                    if du >= span:
                                        continue
                                    t = 1 - du / span
                                else:
                                    t = 1.0 if d <= radius else 1 - (d - radius) / edge
                                t = t * t * (3 - 2 * t)
                                v = old[rr * 33 + kk] + (want - old[rr * 33 + kk]) * t
                                if abs(v - h[rr * 33 + kk]) > 0.01:
                                    h[rr * 33 + kk] = round(v, 2)
                                    changed = True
                        if not changed:
                            continue
                        land.append({'cell': c['cell'], 'land': {'h': h, 'c': c['land'].get('c'), 'q': c['land']['q'],
                                                                 'hide': c['land'].get('hide', 0)}})
                        land_xy.append((ax, ay))
                        land_old.append((old, c.get('water')))
                        for t_ in c.get('things') or []:
                            tp = t_.get('p') or [0, 0, 0]
                            if not (ox0 <= tp[0] < ox0 + size and oy0 <= tp[1] < oy0 + size):
                                continue
                            was = navgame.ground_at(old, ox0, oy0, tp[0], tp[1], size)
                            if abs(tp[2] - was) > 160:
                                continue
                            dzt = navgame.ground_at(h, ox0, oy0, tp[0], tp[1], size) - was
                            if abs(dzt) >= 0.5:
                                moves.append({'key': t_['key'], 'p': [tp[0], tp[1], tp[2] + dzt] + list(tp[3:6])})
            if land:
                eased = _ease_steps(land, land_xy, dst)
                painted = _repaint_raised(land, land_old)
                if painted:
                    notes.append('%d ground points raised out of the water repainted as the dry land round them' % painted)
                if eased:
                    notes.append('%d ground points eased: the copied ground was steeper there than the game can keep '
                                 '(%d between two points 128 apart)' % (eased, STEP_MAX))
                S.land_edit({'cells': land, 'moves': moves, 'label': 'Ground for the copy'})
                cells_changed = len(land)
        changes, keys, doors = {}, [], []
        cleared = 0
        foot = _footprints(placed, float(body.get('clear_pad', CLEAR_PAD)))
        if body.get('clear', True):
            for ax in range(int(math.floor((x - radius) / size)), int(math.floor((x + radius) / size)) + 1):
                for ay in range(int(math.floor((y - radius) / size)), int(math.floor((y + radius) / size)) + 1):
                    try:
                        ck = cell_at(ax * size + 1, ay * size + 1)
                    except ValueError:
                        continue
                    for t_ in S.cell(ck)['things']:
                        tp = t_.get('p') or [0, 0, 0]
                        low = str(t_.get('base') or '').lower() + ' ' + str(t_.get('name') or '').lower()
                        if t_.get('state') == 'removed' or math.hypot(tp[0] - x, tp[1] - y) > radius:
                            continue
                        if any(w in low for w in KEEP_WORDS):
                            continue                        # (roads, paths, boardwalks, bridges stay)
                        if not foot(tp[0], tp[1]):
                            continue                        # (only what stands in or by a piece: the rest grows on)
                        if t_.get('type') in CLEAR_TYPES or (t_.get('type') in ('STAT', 'MSTT') and
                                                            any(w in low for w in CLEAR_WORDS)):
                            k = t_['key']
                            changes[k] = None if k.startswith('+') else dict(S.ED.get(k) or S._game_state(k),
                                                                             removed=True)
                            cleared += 1
        # (street pieces lie on the ground as it now is, at their height over the game's ground there, not on a pad
        # of the game's ground: a copied street had stood on a raised slab with hard edges; boats are kept only where
        # there is water close by: Dawnstar's beached boats had come out on dry grass far from any shore)
        now = _Ground(world)
        kept = []
        for p, px, py, pz, ang in placed:
            if _on_ground(p):
                g0 = src.at(p['ref']['pos'][0], p['ref']['pos'][1])
                g1 = now.at(px, py)
                if g0 is not None and g1 is not None:
                    pz = g1 + (p['ref']['pos'][2] - g0)
            if BOATS.search((gd.edid(p['ref']['base']) or '').lower()):
                w = now.water(px, py)
                spots = [(px, py)] + [(px + BOAT_SHORE * math.sin(i * math.pi / 4),
                                       py + BOAT_SHORE * math.cos(i * math.pi / 4)) for i in range(8)]
                grounds = [now.at(sx, sy) for sx, sy in spots]
                near = w is not None and any(gg is not None and gg < w + 16 for gg in grounds)
                if not near:
                    got['dropped']['boat far from water'] = got['dropped'].get('boat far from water', 0) + 1
                    continue
            kept.append((p, px, py, pz, ang))
        placed = kept
        for p, px, py, pz, ang in placed:
            k = S.ED.new_key()
            st = {'base': p['base'], 'cell': cell_at(px, py), 'p': [px, py, pz] + [float(a) for a in ang],
                  's': float(p['ref']['scale'] or 1.0)}
            if p['door']:
                st['props'] = {'lock': {'level': REQUIRES_KEY}}
                doors.append(k)
            changes[k] = st
            keys.append(k)
        title = body.get('label') or 'Copy of %s' % (gd.edid(got['loc']) if got['loc'] else 'a game place')
        S.ED.apply(title, changes)
        if len(S.ED.undo) - n0 > 1:
            S.ED.merge_last(len(S.ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
    out = _summary(got)
    out.update(keys=keys, doors=doors, level=round(level, 1), ground_cells=cells_changed, moved=len(moves),
               cleared=cleared, at=[round(x), round(y)], asked=[round(asked[0]), round(asked[1])], turn=round(math.degrees(turn)), label=title,
               edits=S.ED.summary())
    if notes:
        out['notes'] = notes
    return out


GET = {'/api/layout': info}
POST = {'/api/layout': copy}

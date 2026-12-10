"""A new interior's outside: the building the game's own house (or tomb, or fort) stands in, rebuilt at a spot of the
user's choosing with its door leading into the interior.

Five runs of a local model each put a new interior's outside door somewhere wrong (alone in a field, sideways by a
house, inside one). The owner, 5 Dec 2026: a new interior's door belongs on a NEW building the agent places, not on an
existing house, which has its own inside. build_house copies one of the game's houses as the interior; the game has that
house's outside too, standing round the door its front door leads to. This takes those pieces (the building the door
stands against and everything built onto it), turns them to face where asked, levels the ground under them, stands them
there with the door's foot where the game had it over the ground, and links the door to the interior's. One Undo.

GET /api/exterior?interior=&from=&entrance=&building=  what would be built (building, pieces, size), nothing changed
POST /api/exterior {interior, door?, place | world, x, y, facing, flatten?, clear?, from?, entrance?, building?}
(building: one of the game's buildings by its record key, as the Prefabs window's Buildings tab lists them)

A dungeon New dungeon made with a dungeon style of one's own gets that style's own entrance when its style file names
some ("outside": dunstyle.py), `entrance` picking one by name (default the first); `from` still copies a game
interior's outside instead.
"""
import math
import ntpath
import struct

from dressserve import turned, _local, _world

S = None


def bind(server):
    global S
    S = server


TYPES = {'STAT', 'MSTT', 'SCOL', 'LIGH'}
NEAR = 160.0                # (the outside door within this of a building's outline counts as on it)
MARGIN = 200.0              # (pieces whose middle stands this far round the building: porches, stairs, chimneys)
MAX_SIDE = 6000.0           # (the building's own outline: city walls and cliffs are not a house)
BIGGER = 1.25               # (a piece much bigger than the building isn't part of it: the platform a town stands on)
NOT_HOUSE = ('base', 'land', 'ground', 'road', 'street', 'plat', 'wall', 'step', 'stair', 'bridge', 'deck', 'walkway',
             'fence', 'canal', 'cliff', 'rock', 'path', 'dock')
NEVER = ('road', 'street', 'land', 'ground', 'canal', 'cliff', 'rock', 'destroyed', 'ruined', 'castlewall', 'wallstr',
         'wallcap', 'walltier', 'drawbridge')
KIT_AREA = 1100.0 * 1100.0     # (a building smaller than this is a kit's piece: its joined pieces come too)
FLOOD_R = 2500.0
FLOOD_MAX = 120
LAND_WORDS = ('cave', 'mine', 'entrance', 'barrow', 'nordic', 'dwemer')


def _u32(b):
    return struct.unpack_from('<I', b)[0] if b and len(b) >= 4 else None


def _obnd(fid):
    try:
        b = S.GD.fields(fid).get('OBND')
    except (KeyError, ValueError):
        return None
    return struct.unpack('<6h', b) if b and len(b) == 12 else None


def _model(fid):
    try:
        return (S.GD.describe(fid)[3] or '').lower().replace('/', '\\').lstrip('\\')
    except (KeyError, ValueError, IndexError):
        return ''


def _built(model):
    """Is this model a piece of a building (not a rock, tree, plant or clutter)?"""
    if model.startswith('meshes\\'):
        model = model[7:]
    if model.startswith('architecture\\') or model.startswith('dungeons\\'):
        return True
    return model.startswith('landscape\\') and any(w in model for w in LAND_WORDS) and 'rock' not in model


def _game_cell(key):
    """A game interior cell from a key or an editor ID."""
    gd = S.GD
    k = str(key).strip()
    if ':' in k:
        fid = gd.from_key(k)
    else:
        low = k.lower()
        fid = next((c for c in gd.interiors if (gd.edid(c) or '').lower() == low), None)
        if fid is None:
            raise ValueError('There is no interior called %s in the game.' % k)
    if fid not in gd.interiors:
        raise ValueError('%s is not an interior of the game.' % k)
    return fid


def source_of(interior, frm=None):
    """The game interior whose outside to copy: 'from' as given, else the one the plugin's place was built from
    (build_house's house, build_dungeon's and new_interior's look)."""
    if frm:
        return _game_cell(frm)
    pl = S.ED.places.get(interior) if interior else None
    if pl is None and interior and not str(interior).startswith('+'):
        return _game_cell(interior)
    if pl is None:
        raise ValueError('%s is not a place: give the interior made with build_house, build_dungeon or new_interior.'
                         % interior)
    src = (pl.get('house') or {}).get('from') or pl.get('like')
    if not src or str(src).startswith('+'):
        raise ValueError('%s wasn\'t built from a game interior, so there\'s no outside to copy: give like = a game '
                         'interior (its key or editor ID) whose outside you want.' % interior)
    return _game_cell(src)


def _door_out(src):
    """The outside door of a game interior: (inside door ref, outside door ref, its cell)."""
    gd = S.GD
    for r in gd.refs(src):
        if not r['leads']:
            continue
        entry = gd.cell_refs.get(src, {}).get(r['ref'])
        if not entry:
            continue
        i, f = gd.ref_fields(entry)
        x = _u32(f.get('XTEL'))
        if x is None:
            continue
        other = gd.to_global(i, x)
        oc = gd.ref_cell.get(other)
        if oc is not None and oc not in gd.interiors:
            return r['ref'], other, oc
    raise ValueError('%s has no door leading outside in the game: give like = another interior (one with a front door).'
                     % (gd.edid(src) or gd.key(src)))


def _ref_at(cell, rfid):
    gd = S.GD
    i, f = gd.ref_fields(gd.cell_refs[cell][rfid])
    v = struct.unpack_from('<6f', f['DATA'])
    base = gd.to_global(i, _u32(f['NAME']))
    sc = struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0
    return base, list(v[:3]), list(v[3:]), sc


def _world_of_cell(cell):
    gd = S.GD
    w = gd.ext_cells.get(cell)
    if w is None:
        w = next((w for w, pc in gd.world_persistent.items() if pc == cell), None)
    return w


def _ground(world_key, x, y):
    import navgame
    size = S.GD.CELL_SIZE
    cx, cy = int(math.floor(x / size)), int(math.floor(y / size))
    for c in S.world_cells(world_key, [(cx, cy)], things=False):
        if c.get('land') and c['x'] == cx and c['y'] == cy:
            return navgame.ground_at(c['land']['h'], cx * size, cy * size, x, y, size)
    return None


def _roads_near(world, x, y, r):
    """Road, path and bridge pieces standing on the ground within r of (x, y): [(distance, editor ID)], nearest first."""
    cs = S.GD.CELL_SIZE
    want = [(cx, cy) for cx in range(int(math.floor((x - r) / cs)), int(math.floor((x + r) / cs)) + 1)
            for cy in range(int(math.floor((y - r) / cs)), int(math.floor((y + r) / cs)) + 1)]
    out = []
    for c in S.world_cells(world, want, things=True):
        for t in c.get('things') or []:
            what = str(t.get('base') or '')
            if t.get('state') == 'removed' or not any(w in what.lower() for w in ('road', 'path', 'bridge')):
                continue
            tp = t.get('p') or [0, 0, 0]
            d = math.hypot(tp[0] - x, tp[1] - y)
            if d <= r:
                g = _ground(world, tp[0], tp[1])
                if g is None or abs(tp[2] - g) <= 160:          # (on the ground: not a bridge high above it)
                    out.append((round(d), what))
    return sorted(out)


def _corners(box, p, s, rz):
    x1, y1, _z1, x2, y2, _z2 = (v * s for v in box)
    out = []
    for lx in (x1, x2):
        for ly in (y1, y2):
            wx, wy = _world(lx, ly, rz)
            out.append((p[0] + wx, p[1] + wy))
    return out


def _dist_to_box(box, p, s, rz, x, y):
    lx, ly = _local(x - p[0], y - p[1], rz)
    x1, y1, _z1, x2, y2, _z2 = (v * s for v in box)
    qx, qy = min(max(lx, x1), x2), min(max(ly, y1), y2)
    return math.hypot(lx - qx, ly - qy)


def _cands(world, dp, skip=None):
    """Pieces of buildings standing in the 3 x 3 cells round the point dp of a world: [(ref, box, model)], what's
    shown when you arrive only (skip: a ref left out, the door)."""
    gd = S.GD
    out_door = skip
    grid = gd.grid(world)
    size = gd.CELL_SIZE
    gx, gy = int(math.floor(dp[0] / size)), int(math.floor(dp[1] / size))
    cands = []
    seen = set()
    for ax in (gx - 1, gx, gx + 1):
        for ay in (gy - 1, gy, gy + 1):
            c = grid.get((ax, ay))
            if c is None:
                continue
            for r in gd.refs(c):
                if r['ref'] in seen or r['ref'] == out_door or not r['pos'] or r['base'] not in gd.forms:
                    continue
                seen.add(r['ref'])
                entry = gd.cell_refs.get(c, {}).get(r['ref']) or next(
                    (gd.cell_refs[pc][r['ref']] for pc in [gd.world_persistent.get(world)] if pc in gd.cell_refs
                     and r['ref'] in gd.cell_refs[pc]), None)
                if entry is not None and entry[1].flags & 0x800:
                    continue                                    # (initially disabled: not there when you arrive)
                if r['parent'] and r['parent'][1]:
                    continue                                    # (shown only once something else goes)
                tag = gd.forms[r['base']][1].tag
                if tag not in TYPES:
                    continue
                m = _model(r['base'])
                if not m or not _built(m):
                    continue
                box = _obnd(r['base'])
                if not box:
                    continue
                cands.append((r, box, m))
    return cands


def outside_of(src):
    """The game's outside of an interior: {door: (base, p, rot, s), pieces [(base, dx, dy, dz, rot, s)] in the outside
    door's frame, building edid, sill (the door's height over the ground there), footprint centre and radius}."""
    gd = S.GD
    _inside, out_door, ocell = _door_out(src)
    dbase, dp, drot, ds = _ref_at(ocell, out_door)
    world = _world_of_cell(ocell)
    if world is None:
        raise ValueError('The outside door of %s isn\'t in a worldspace.' % (gd.edid(src) or gd.key(src)))
    cands = _cands(world, dp, out_door)
    best = None
    for r, box, m in cands:
        if gd.forms[r['base']][1].tag not in ('STAT', 'SCOL'):
            continue
        s = r['scale'] or 1.0
        w, d = (box[3] - box[0]) * s, (box[4] - box[1]) * s
        if max(w, d) > MAX_SIDE or min(w, d) < 128:
            continue
        if not (r['pos'][2] + box[2] * s - 200 <= dp[2] <= r['pos'][2] + box[5] * s + 200):
            continue
        if _dist_to_box(box, r['pos'], s, r['rot'][2], dp[0], dp[1]) > NEAR:
            continue
        # (a building, not the street, platform or town wall it stands by: Breezehome's door is nearest a
        # WRDrayGoodsBase platform bigger than the house, Honeyside's a RTLandL01 piece of ground)
        low = (gd.edid(r['base']) or '').lower()
        rank = (not any(w_ in low for w_ in NOT_HOUSE), w * d)
        if best is None or rank > best[3]:
            best = (r, box, s, rank)
    if best is None:
        raise ValueError('No building stands round the outside door of %s (it may be in a cliff or a town wall): give '
                         'like = another interior.' % (gd.edid(src) or gd.key(src)))
    mr, mbox, ms, _rank = best
    chosen = _attached(cands, mr, mbox, ms, dp)
    return _shape(chosen, (dbase, dp, drot, ds), world, mr, src)


def _attached(cands, mr, mbox, ms, dp):
    """The building mr and what the game built onto it, of cands: pieces mostly over its outline (and a step round it:
    porches, stairs, chimneys), a kit's joined pieces for one built of a kit (dp: its door, where the flood starts)."""
    gd = S.GD
    marea = (mbox[3] - mbox[0]) * ms * (mbox[4] - mbox[1]) * ms
    mx1, my1, mz1, mx2, my2, mz2 = (v * ms for v in mbox)
    chosen = []
    for r, box, m in cands:
        s = r['scale'] or 1.0
        if (box[3] - box[0]) * s * (box[4] - box[1]) * s > marea * BIGGER:
            continue
        low = (gd.edid(r['base']) or '').lower()
        if r is not mr and (r['parent'] or any(w_ in low for w_ in NEVER)):
            continue                        # (roads, ground, city walls; and versions a quest swaps in or out)
        # (its outline mostly over the building's (and a step round it: porches, stairs, walkways to the door))
        cs = [_local(cx_ - mr['pos'][0], cy_ - mr['pos'][1], mr['rot'][2])
              for cx_, cy_ in _corners(box, r['pos'], s, r['rot'][2])]
        ax1, ay1 = min(c[0] for c in cs), min(c[1] for c in cs)
        ax2, ay2 = max(c[0] for c in cs), max(c[1] for c in cs)
        ow = max(0.0, min(ax2, mx2 + MARGIN) - max(ax1, mx1 - MARGIN))
        oh = max(0.0, min(ay2, my2 + MARGIN) - max(ay1, my1 - MARGIN))
        if ow * oh < 0.5 * max(1.0, (ax2 - ax1) * (ay2 - ay1)):
            continue
        if not (mr['pos'][2] + mz1 - 400 <= r['pos'][2] <= mr['pos'][2] + mz2 + 200):
            continue
        chosen.append((r, box, m))
    if marea < KIT_AREA and 'dungeons' in _model(mr['base']).split(chr(92))[:2]:
        # (a building put together from a kit's pieces (a fort's walls, a tower's storeys): the door's piece alone
        # would be a fragment, so the pieces of the same kit joined to it come too, as far as FLOOD_R from the door)
        def aabb(r, box):
            c = _corners(box, r['pos'], r['scale'] or 1.0, r['rot'][2])
            sc = r['scale'] or 1.0
            return (min(q[0] for q in c), min(q[1] for q in c), r['pos'][2] + box[2] * sc,
                    max(q[0] for q in c), max(q[1] for q in c), r['pos'][2] + box[5] * sc)
        folder = ntpath.dirname(_model(mr['base']))
        ids = {id(c[0]) for c in chosen}
        todo = [aabb(c[0], c[1]) for c in chosen]
        pool = [c for c in cands if id(c[0]) not in ids and ntpath.dirname(c[2]) == folder
                and not c[0]['parent'] and not any(w_ in (gd.edid(c[0]['base']) or '').lower() for w_ in NEVER)
                and math.hypot(c[0]['pos'][0] - dp[0], c[0]['pos'][1] - dp[1]) <= FLOOD_R]
        while todo and len(chosen) < FLOOD_MAX:
            q = todo.pop()
            rest = []
            for c in pool:
                b = aabb(c[0], c[1])
                if all(b[i] <= q[i + 3] + 32 and q[i] <= b[i + 3] + 32 for i in range(3)):
                    chosen.append(c)
                    todo.append(b)
                else:
                    rest.append(c)
            pool = rest
    return chosen


def _shape(chosen, door, world, mr, src=None):
    """The outside as place() builds it: chosen pieces in the door's frame (door: (base, p, rot, s)), the door's
    height over the ground, the middle and reach of it all. src: the game interior it's the outside of, if any."""
    gd = S.GD
    dbase, dp, drot, ds = door
    pieces = []
    pts = []
    for r, box, m in chosen:
        s = r['scale'] or 1.0
        dx, dy = _local(r['pos'][0] - dp[0], r['pos'][1] - dp[1], drot[2])
        pieces.append((gd.key(r['base']), dx, dy, r['pos'][2] - dp[2], list(r['rot']), s))
        pts += _corners(box, r['pos'], s, r['rot'][2])
    pts.append((dp[0], dp[1]))
    cxw = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
    cyw = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
    radius = max(math.hypot(p[0] - cxw, p[1] - cyw) for p in pts)
    cx, cy = _local(cxw - dp[0], cyw - dp[1], drot[2])
    g = _ground(gd.key(world), dp[0], dp[1])
    dbox = _obnd(dbase)
    if g is None or abs(dp[2] - g) > 400:      # (no ground known there: the door's foot on the ground)
        sill = -(dbox[2] * ds) if dbox else 0.0
    else:
        sill = dp[2] - g
    return {'source': gd.key(src) if src is not None else gd.key(mr['base']),
            'source_edid': gd.edid(src) if src is not None else gd.edid(mr['base']), 'building': gd.edid(mr['base']),
            'world': gd.edid(world), 'door': (gd.key(dbase), dp, drot, ds), 'pieces': pieces,
            'sill': round(sill, 1), 'centre': (cx, cy), 'radius': round(radius), 'front': S.door_front(gd.key(dbase))}


def info(q):
    """GET /api/exterior?interior=&from=&entrance=: what place_exterior would build, nothing changed."""
    q = q or {}
    with S._lock:
        if q.get('building'):
            import buildingserve
            o = buildingserve.outside(q['building'])
        else:
            o = None if q.get('from') else own_outside(q.get('interior'), q.get('entrance'))
            o = o or outside_of(source_of(q.get('interior'), q.get('from')))
    return {'from': o['source_edid'], 'building': o['building'], 'game_world': o['world'], 'pieces': len(o['pieces']) + 1,
            'across': 2 * o['radius'], 'door_over_ground': o['sill'],
            'pieces_list': sorted({p[0] for p in o['pieces']})[:30]}


def _place_world(body):
    """(world key, a cell key maker) from body place (an outdoor cell) or world."""
    gd = S.GD
    pl = body.get('place')
    w = body.get('world')
    if pl and str(pl).startswith('+C') and '|' in str(pl):
        w = str(pl).split('|')[0]
    elif pl:
        fid = gd.from_key(pl)
        w = _world_of_cell(fid)
        if w is None:
            raise ValueError('%s is an interior: give the outdoor cell (find_places) where the building goes.' % pl)
        w = gd.key(w)
    elif w and ':' not in str(w) and not str(w).startswith('+'):
        w = next((gd.key(f) for f, (_i, r) in gd.forms.items() if r.tag == 'WRLD' and (gd.edid(f) or '').lower() ==
                  str(w).lower()), None)
    if not w:
        raise ValueError('Say where: place (an outdoor cell\'s key, from find_places) or world, and x, y.')
    if str(w).startswith('+C'):
        return w, lambda x, y: '%s|%d,%d' % (w, math.floor(x / gd.CELL_SIZE), math.floor(y / gd.CELL_SIZE))
    grid = gd.grid(gd.from_key(w))

    def cell_at(x, y):
        c = grid.get((int(math.floor(x / gd.CELL_SIZE)), int(math.floor(y / gd.CELL_SIZE))))
        if c is None:
            raise ValueError('There is no cell at %d, %d in that world.' % (x, y))
        return gd.key(c)
    return w, cell_at


def _interior_door(interior, door):
    if door:
        return door
    found = []
    for k, st in S.ED.new.items():
        if st and st.get('cell') == interior and isinstance(st.get('base'), str) and not st['base'].startswith('+'):
            try:
                if S.GD.forms[S.GD.from_key(st['base'])][1].tag == 'DOOR' and not st.get('tel'):
                    found.append(k)
            except (KeyError, ValueError):
                pass
    if len(found) == 1:
        return found[0]
    raise ValueError('Say which door of %s leads out (door: its key; build_house gives it, look_around with type DOOR '
                     'finds it): it has %d doors not yet leading anywhere.' % (interior, len(found)))


def own_outside(interior, name=None):
    """The outside of a dungeon New dungeon made with a style of one's own whose file names its own entrances
    (dunstyle: "outside"), laid out as outside_of gives the game's: or None (no such dungeon, or no entrance named in
    its style: the game's outside is copied as always)."""
    import dunstyle
    pl = S.ED.places.get(interior) if interior else None
    st = ((pl or {}).get('dungeon') or {}).get('style') or ''
    if not st.startswith(dunstyle.PREFIX):
        if name:
            raise ValueError('entrance names one of a dungeon style\'s own entrances: %s wasn\'t made with a style '
                             'of your own.' % interior)
        return None
    R = S._own(st)
    E = dunstyle.entrance(R, name)
    if E is None:
        return None
    pieces, drz, sill = dunstyle.entrance_frame(E)
    pts = [(0.0, 0.0)]
    for bkey, lx, ly, _dz, rot, sc in pieces:
        box = _obnd(S.GD.from_key(bkey)) if not str(bkey).startswith('+') else None
        if box:
            pts += _corners(box, (lx, ly, 0.0), sc, rot[2])
        else:
            pts.append((lx, ly))
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
    cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
    radius = max(math.hypot(p[0] - cx, p[1] - cy) for p in pts)
    dk = E['door']['base']
    return {'source': st, 'source_edid': '%s, %s' % (R.get('label'), E['name']), 'building': E['name'],
            'world': None, 'door': (dk, (0.0, 0.0, 0.0), [0.0, 0.0, drz], 1.0), 'pieces': pieces,
            'sill': round(sill, 1), 'centre': (cx, cy), 'radius': round(radius), 'front': math.pi}   # (the door faces south)


CLEAR_WORDS = ('tree', 'rock', 'bush', 'shrub', 'plant', 'fern', 'grass', 'stump', 'log', 'boulder', 'flower')


def place(body):
    """POST /api/exterior: the interior's outside built at (x, y) (the building's middle), its door facing `facing`
    degrees (0 north, 90 east), the ground levelled under it (flatten, default yes), trees and rocks inside it taken
    away (clear, default yes), its door leading into the interior's. One Undo. {door, pieces, at, building, ...}"""
    interior = body.get('interior')
    x, y = float(body['x']), float(body['y'])
    facing = math.radians(float(body.get('facing', 180)))
    with S._lock:
        if body.get('building'):                           # (one of the game's buildings, chosen: buildingserve)
            import buildingserve
            o = buildingserve.outside(body['building'])
        else:
            o = None if body.get('from') else own_outside(interior, body.get('entrance'))
            o = o or outside_of(source_of(interior, body.get('from')))
        idoor = _interior_door(interior, body.get('door'))
        world, cell_at = _place_world(body)
        dbase, _dp, drot, ds = o['door']
        rz = facing - o['front']                          # (the door's own turn so its front faces `facing`)
        cx, cy = o['centre']
        wx, wy = _world(cx, cy, rz)
        door_x, door_y = x - wx, y - wy
        n0 = len(S.ED.undo)
        notes = []
        g = _ground(world, door_x, door_y)
        if g is None:
            raise ValueError('There is no ground at %d, %d: choose a spot on land in an outdoor cell.' % (door_x, door_y))
        water = None
        try:
            for c in S.world_cells(world, [(int(math.floor(x / S.GD.CELL_SIZE)), int(math.floor(y / S.GD.CELL_SIZE)))],
                                   things=False):
                water = c.get('water')
        except (KeyError, ValueError):
            pass
        if water is not None and g < water:
            raise ValueError('%d, %d is under the water (ground %d, water %d): choose a spot on land.'
                             % (door_x, door_y, g, water))
        r = o['radius'] + 96
        if body.get('flatten', True) and not body.get('allow_road'):
            # (a road inside the levelled area is dragged up and down with the ground. A warning after the fact was
            # waved off by a local model as "minor", 9 Dec 2026: refused before anything changes)
            roads = _roads_near(world, x, y, min(4096.0, max(64.0, r * 1.35)))
            if roads:
                raise ValueError('A road runs through the ground this building would level (%s, %d away): building here '
                                 'would move it. Choose a spot further from roads (find_spot leaves those out), or pass '
                                 'allow_road: true to build on it anyway.' % (roads[0][1], roads[0][0]))
        if body.get('flatten', True):
            import agenttools

            class _A:
                srv = S
                cell = None
            try:
                fl = agenttools.x_flatten_ground(_A(), x, y, min(4096.0, max(64.0, r * 1.35)), level=g,
                                                 edge=0.3, world=world)
                if fl.get('warning'):
                    notes.append(fl['warning'])
            except ValueError as e:
                notes.append('Ground not levelled: %s' % e)
        dz0 = g + o['sill']
        changes = {}
        keys = []
        removed = []
        if body.get('clear', True):
            near = set()
            size = S.GD.CELL_SIZE
            for ax in range(int(math.floor((x - r) / size)), int(math.floor((x + r) / size)) + 1):
                for ay in range(int(math.floor((y - r) / size)), int(math.floor((y + r) / size)) + 1):
                    try:
                        near.add(cell_at(ax * size + 1, ay * size + 1))
                    except ValueError:
                        pass
            for ck in near:
                for t in S.cell(ck)['things']:
                    tp = t.get('p') or [0, 0, 0]
                    low = str(t.get('base') or '').lower()
                    if t.get('state') == 'removed' or math.hypot(tp[0] - x, tp[1] - y) > o['radius']:
                        continue
                    if t.get('type') in ('TREE', 'FLOR', 'GRAS') or (t.get('type') == 'STAT' and
                                                                       any(w in low for w in CLEAR_WORDS)):
                        changes[t["key"]] = None if t["key"].startswith("+") else dict(S.ED.get(t["key"]) or S._game_state(t["key"]),
                                                                                         removed=True)
                        removed.append(t.get('base'))
        for bkey, lx, ly, dz, rot, s in o['pieces']:
            px, py = _world(lx, ly, rz)
            ang = turned(rot, rz - drot[2])
            k = S.ED.new_key()
            changes[k] = {'base': bkey, 'cell': cell_at(door_x + px, door_y + py),
                          'p': [door_x + px, door_y + py, dz0 + dz] + [float(a) for a in ang], 's': float(s)}
            keys.append(k)
        title = 'Outside of %s (from %s)' % (S._cell_label(interior) if hasattr(S, '_cell_label') else interior,
                                             o['source_edid'])
        if changes:
            try:
                S.ED.apply(title, changes)
            except Exception:
                S.ED.apply(title, {k: v for k, v in changes.items() if k in keys})
                removed = []
        ist = S._ref_state(idoor)
        h_in = ist['p'][5] + S.door_front(ist.get('base') or S.GD.key(S._base_of(idoor)))
        arrive_in = [ist['p'][0] + 100 * math.sin(h_in), ist['p'][1] + 100 * math.cos(h_in), ist['p'][2], 0.0, 0.0,
                     round(h_in % (2 * math.pi), 4)]
        got = S.door_pair({'a': idoor, 'cell': cell_at(door_x, door_y), 'base': dbase, 'arrive': arrive_in,
                           'p': [door_x, door_y, dz0, float(drot[0]), float(drot[1]), rz]})
        S.ED.merge_last(len(S.ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
    out = {'door': got['key'], 'linked_to': idoor, 'pieces': keys, 'building': o['building'], 'from': o['source_edid'],
           'at': [round(door_x), round(door_y), round(dz0)], 'middle': [round(x), round(y)],
           'facing': round(math.degrees(facing) % 360), 'across': 2 * o['radius'], 'ground': round(g, 1),
           'label': title, 'edits': S.ED.summary()}
    if removed:
        out['cleared'] = len(removed)
    if notes:
        out['notes'] = notes
    return out


GET = {'/api/exterior': info}
POST = {'/api/exterior': place}

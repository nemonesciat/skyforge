"""Remove a building whole (right-click a building › Remove with what belongs to it; agent tool remove_building; GET
/api/building/whole?key=, POST /api/building/remove).

Black Marsh, 11 Dec 2026: two of its towns had been laid as copies of Morthal and Dawnstar, then their houses taken
out; the walkways, stairs, boats and dug ground that went with each house stayed behind, and a session spent an hour
tidying 14 towns by hand. Here a building's pieces are worked out as exteriorserve works out the game's (what stands
mostly over its outline and a step round it: porches, stairs, chimneys, walkways to the door; not roads, ground,
rocks, cliffs or anything much bigger than it), then what joins on to those by walkway, stair, pier, dock, plank or
boat, up to JOIN_R from the building. Its ground, where this plugin's unsaved edits changed it there, goes back to the
load order's, eased at the edge. whole() says what (the page selects it to look at first); remove() takes it all away
as one Undo."""
import math

S = None
MARGIN = 200.0           # (as exteriorserve: pieces whose middle stands this far round the outline)
BIGGER = 1.25            # (a piece much bigger than the building is what it stands on, not part of it)
JOIN_R = 1500.0          # (joined walkways and piers followed this far from the building)
JOINS = ('walkway', 'stair', 'step', 'pier', 'dock', 'plank', 'boat', 'ladder', 'deck', 'boardwalk', 'jetty', 'ramp',
         'porch', 'stilt')          # (not fences or posts: followed, Riverwood's Farmhouse02 took a field's 22 fences)
NEVER = ('road', 'street', 'land', 'ground', 'canal', 'cliff', 'rock', 'mountain', 'castlewall', 'citywall', 'tree',
         'marker', 'xmarker', 'water', 'fx')
GROUND_PAD = 300.0       # (ground put back this far round the outline, eased back over FADE)
FADE = 384.0


def bind(server):
    global S
    S = server


def _rot(x, y, rz):
    c, s = math.cos(rz), math.sin(rz)
    return x * c + y * s, -x * s + y * c          # (the game turns clockwise: world -> local)


def _box(t):
    """A thing's OBND box (x1, y1, z1, x2, y2, z2) or a small one."""
    try:
        fid = S._base_fid(t.get('bkey') or t.get('base'))
        b = S.GD.fields(fid).get('OBND') if fid in S.GD.forms else None
        import struct
        if b and len(b) == 12:
            v = struct.unpack('<6h', b)
            if any(v):
                return v
    except Exception:
        pass
    return (-32, -32, 0, 32, 32, 64)


def _corners(t):
    x1, y1, _z1, x2, y2, _z2 = (v * (t.get('s') or 1.0) for v in _box(t))
    rz = t['p'][5]
    c, s = math.cos(rz), math.sin(rz)
    return [(t['p'][0] + lx * c + ly * s, t['p'][1] - lx * s + ly * c) for lx in (x1, x2) for ly in (y1, y2)]


def _aabb(t):
    cs = _corners(t)
    b = _box(t)
    sc = t.get('s') or 1.0
    return (min(c[0] for c in cs), min(c[1] for c in cs), t['p'][2] + b[2] * sc,
            max(c[0] for c in cs), max(c[1] for c in cs), t['p'][2] + b[5] * sc)


def _label(t):
    return ' '.join(str(t.get(k) or '') for k in ('base', 'name', 'model')).lower()


def _things_round(t, world):
    size = S.GD.CELL_SIZE
    cx, cy = int(math.floor(t['p'][0] / size)), int(math.floor(t['p'][1] / size))
    cells = S.world_cells(world, [(cx + dx, cy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)], things=True)
    out = []
    for c in cells:
        for u in c.get('things') or []:
            if u.get('state') != 'removed' and not u.get('removed'):
                out.append(dict(u, _cell=c))
    return out, cells


def _find(key, world):
    if not world:
        fid = S.GD.from_key(key) if not key.startswith('+') else None
        st = S.ED.get(key) if key.startswith('+') else None
        cell = (st or {}).get('cell') if st else (S.GD.ref_cell.get(fid) if fid else None)
        ck = cell if isinstance(cell, str) else (S.GD.key(cell) if cell else None)
        if ck and ck.startswith('+C') and '|' in ck:
            world = ck.split('|')[0]
        elif ck:
            w = S.GD.ext_cells.get(S.GD.from_key(ck))
            world = S.GD.key(w) if w else None
    if not world:
        raise ValueError('That isn\'t outside: Remove with what belongs to it works on buildings in a world.')
    things, cells = _things_round({'p': S._ref_state(key)['p']}, world)
    me = next((t for t in things if t['key'] == key), None)
    if me is None:
        raise ValueError('Couldn\'t find %s among the things there.' % key)
    mbox = _box(me)
    ms = me.get('s') or 1.0
    mx1, my1, mz1, mx2, my2, mz2 = (v * ms for v in mbox)
    marea = (mx2 - mx1) * (my2 - my1)
    chosen = [me]
    for t in things:
        if t is me or t.get('type') in ('NPC_', 'LVLN', 'ACHR'):
            continue
        lab = _label(t)
        if any(w in lab for w in NEVER):
            continue
        b = _box(t)
        sc = t.get('s') or 1.0
        if (b[3] - b[0]) * sc * (b[4] - b[1]) * sc > marea * BIGGER:
            continue
        cs = [_rot(x - me['p'][0], y - me['p'][1], me['p'][5]) for x, y in _corners(t)]
        ax1, ay1 = min(c[0] for c in cs), min(c[1] for c in cs)
        ax2, ay2 = max(c[0] for c in cs), max(c[1] for c in cs)
        ow = max(0.0, min(ax2, mx2 + MARGIN) - max(ax1, mx1 - MARGIN))
        oh = max(0.0, min(ay2, my2 + MARGIN) - max(ay1, my1 - MARGIN))
        if ow * oh < 0.5 * max(1.0, (ax2 - ax1) * (ay2 - ay1)):
            continue
        if not (me['p'][2] + mz1 - 400 <= t['p'][2] <= me['p'][2] + mz2 + 200):
            continue
        chosen.append(t)
    # (what joins on to those by walkway, stair, pier or boat: followed by touching boxes)
    ids = {t['key'] for t in chosen}
    pool = [t for t in things if t['key'] not in ids and any(w in _label(t) for w in JOINS)
            and not any(w in _label(t) for w in NEVER)
            and math.hypot(t['p'][0] - me['p'][0], t['p'][1] - me['p'][1]) <= JOIN_R]
    todo = [_aabb(t) for t in chosen]
    while todo and pool:
        q = todo.pop()
        rest = []
        for t in pool:
            b = _aabb(t)
            if all(b[i] <= q[i + 3] + 32 and q[i] <= b[i + 3] + 32 for i in range(3)):
                chosen.append(t)
                todo.append(b)
            else:
                rest.append(t)
        pool = rest
    return world, me, chosen, cells, (mx1, my1, mx2, my2)


def _ground_back(me, outline, cells):
    """Cells whose unsaved ground edits change the ground under and round the building, with that ground put back to
    the load order's there (eased at the edge): [(cell key, land)]."""
    import lineserve
    mx1, my1, mx2, my2 = outline
    size = S.GD.CELL_SIZE
    step = size / 32
    out = []
    for c in cells:
        ck = c.get('cell')
        if not ck or ('#' + ck) not in S.ED.land or not c.get('land'):
            continue
        try:
            game = lineserve._game_land(ck)
        except Exception:
            game = None
        if not game:
            continue
        now = [float(v) for v in c['land']['h']]
        h = list(now)
        ox, oy = c['x'] * size, c['y'] * size
        changed = False
        for j in range(33):
            for i in range(33):
                lx, ly = _rot(ox + i * step - me['p'][0], oy + j * step - me['p'][1], me['p'][5])
                dx = max(mx1 - GROUND_PAD - lx, 0, lx - mx2 - GROUND_PAD)
                dy = max(my1 - GROUND_PAD - ly, 0, ly - my2 - GROUND_PAD)
                d = math.hypot(dx, dy)
                if d >= FADE:
                    continue
                w = 1.0 - d / FADE
                k = j * 33 + i
                v = now[k] * (1 - w) + game['h'][k] * w
                if abs(v - now[k]) > 0.5:
                    h[k] = round(v, 2)
                    changed = True
        if changed:
            out.append((ck, dict(lineserve._land_of(c), h=h)))
    return out


def building_whole(q):
    world, me, chosen, cells, outline = _find(q['key'], q.get('world'))
    ground = _ground_back(me, outline, cells)
    names = {}
    for t in chosen:
        n = str(t.get('base') or t.get('name') or t['key'])
        names[n] = names.get(n, 0) + 1
    return {'key': q['key'], 'world': world, 'keys': [t['key'] for t in chosen],
            'names': sorted(names.items(), key=lambda kv: -kv[1])[:20], 'ground': [ck for ck, _l in ground]}


def building_remove(body):
    world, me, chosen, cells, outline = _find(body['key'], body.get('world'))
    keep = set(body.get('keep') or ())
    keys = [t['key'] for t in chosen if t['key'] not in keep]
    n0 = len(S.ED.undo)
    S.edit({'label': 'Remove a building and what belongs to it (%d)' % len(keys),
            'changes': [{'key': k, 'removed': True} for k in keys]})
    ground = _ground_back(me, outline, cells) if body.get('ground', True) else []
    if ground:
        S.land_edit({'cells': [{'cell': ck, 'land': ld} for ck, ld in ground], 'moves': [], 'label': 'Ground put back'})
    n = len(S.ED.undo) - n0
    if n > 1:
        S.ED.merge_last(n, 'Remove a building and what belongs to it (%d%s)' % (len(keys), ', ground put back' if ground else ''))
    return {'removed': keys, 'ground': [ck for ck, _l in ground], 'edits': S.ED.summary()}


GET = {'/api/building/whole': building_whole}
POST = {'/api/building/remove': building_remove}

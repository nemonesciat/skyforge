"""Dress it: a placed table, shelf, counter or desk dressed the way the game dresses that same model.

After MWWS's Dress this (the owner, 6 Dec 2026: "right clicking this table in MWWS would let me Decorate/dress the table
like the game does with its rules and examples, same works on bookshelves and such"). Not item by item: a whole real
dressing is taken from one of the game's own placements of the model (or of a record sharing its mesh), every thing that
rests on it moved over as it lies there: where on it, how high, turned and tilted, its size. Plates stay with their
food, books stay in their rows.

What rests on a placement: a reference whose origin lies inside the piece's bounds (OBND, in the piece's own frame,
scaled with it) and above its floor, of a kind that's put on things (items, clutter statics, plants, small containers,
candles), smaller than the piece, not architecture, not persistent, not scripted or activated by something (XAPR, VMAD,
XLRT), with no enable parent and not initially disabled (a quest's or Hearthfire's, which come and go). Only level
placements teach (the piece not tipped).

One Undo a dressing; Dress again takes Skyforge's earlier dressing of the piece off in the same step (the things carry
'dress': the piece's key). A piece already holding things of its own (the game's, or placed by hand) is refused, so
nothing is stacked through what's there."""
import math
import random
import struct

S = None


def bind(server):
    global S
    S = server


ON_TYPES = {'MISC', 'BOOK', 'WEAP', 'ARMO', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL', 'APPA', 'LIGH', 'STAT',
            'MSTT', 'FLOR', 'CONT', 'IDLM'}
NOT_ON = ('architecture\\', 'dungeons\\', 'landscape\\', 'markers\\', 'effects\\')
FLOOR_GAP = 6.0                             # (above the piece's own floor: not the basket under the table)
ABOVE = 30.0                                # (over its top: food on a plate on it)
LEVEL = 0.02                                # (radians: a tipped piece teaches nothing)
EXAMPLES = 60                               # (placements read at most, a model)
_CACHE = {'gd': None, 'by_model': None, 'ex': {}}


def _box(fid):
    try:
        b = S.GD.fields(fid).get('OBND')
    except (KeyError, ValueError):
        return None
    return struct.unpack('<6h', b) if b and len(b) == 12 else None


def _model(fid):
    try:
        return (S.GD.describe(fid)[3] or '').lower().replace('/', '\\').lstrip('\\')
    except (KeyError, ValueError):
        return ''


def _local(dx, dy, rz):
    return dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)


def _world(lx, ly, rz):
    return lx * math.cos(rz) + ly * math.sin(rz), -lx * math.sin(rz) + ly * math.cos(rz)


# (the game's angles as the Render Window turns them: three.js Euler 'XYZ' of the negated angles)
def _mat(rx, ry, rz):
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [[cb * cc, -cb * sc, sb],
            [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
            [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb]]


def _angles(m):
    b = math.asin(max(-1.0, min(1.0, m[0][2])))
    if abs(m[0][2]) < 0.9999999:
        a, c = math.atan2(-m[1][2], m[2][2]), math.atan2(-m[0][1], m[0][0])
    else:
        a, c = math.atan2(m[2][1], m[1][1]), 0.0
    return [-a, -b, -c]


def turned(rot, d):
    """An item's angles once whatever it rests on is turned by d more (the game's way round)."""
    if abs(rot[0]) < 1e-6 and abs(rot[1]) < 1e-6:
        return [0.0, 0.0, rot[2] + d]
    m = _mat(*rot)
    z = _mat(0.0, 0.0, d)
    return _angles([[sum(z[i][k] * m[k][j] for k in range(3)) for j in range(3)] for i in range(3)])


def _same_mesh(fid):
    """Records sharing fid's mesh (Bethesda copies furniture under many editor IDs), fid first."""
    gd = S.GD
    if _CACHE['gd'] is not gd:
        _CACHE.update(gd=gd, by_model=None, ex={})
    if _CACHE['by_model'] is None:
        ix = _index()
        by = {}
        for b in ix['base_cells']:
            m = _model(b)
            if m:
                by.setdefault(m, []).append(b)
        _CACHE['by_model'] = by
    m = _model(fid)
    return [fid] + [b for b in _CACHE['by_model'].get(m, ()) if b != fid] if m else [fid]


def _index():
    import time
    import shelfserve
    t0 = time.time()
    ix = shelfserve.index()
    while ix is None and time.time() - t0 < 30:
        time.sleep(0.25)
        ix = shelfserve.index()
    if ix is None:
        raise ValueError('Skyforge is still reading what stands where in the game: try again in a few seconds.')
    return ix


def _rests_on(piece, box, r, ref_fields):
    """r's place on piece as [lx, ly, dz, rot, scale] in the piece's unscaled frame, or None if it isn't on it."""
    if r['ref'] == piece['ref'] or not r['pos'] or r['type'] != 'REFR' or r['persistent'] or r['parent']:
        return None
    ps = piece['scale'] or 1.0
    dx, dy = r['pos'][0] - piece['pos'][0], r['pos'][1] - piece['pos'][1]
    lx, ly = _local(dx, dy, piece['rot'][2])
    lx, ly, dz = lx / ps, ly / ps, (r['pos'][2] - piece['pos'][2]) / ps
    x1, y1, z1, x2, y2, z2 = box
    if not (x1 - 2 <= lx <= x2 + 2 and y1 - 2 <= ly <= y2 + 2 and z1 + FLOOR_GAP <= dz <= z2 + ABOVE):
        return None
    try:
        btype = S.GD.describe(r['base'])[0]
    except (KeyError, ValueError):
        return None
    if btype not in ON_TYPES:
        return None
    m = _model(r['base'])
    if (not m and btype != 'LIGH') or m.startswith(NOT_ON):
        return None
    ib = _box(r['base'])
    if ib and (ib[3] - ib[0]) * (ib[4] - ib[1]) * (r['scale'] or 1.0) ** 2 > 0.6 * (x2 - x1) * (y2 - y1) * ps * ps:
        return None                         # (as big as the piece: something it stands beside, not on)
    entry = ref_fields(r['ref'])
    if entry is None:
        return None
    flags, f = entry
    if flags & 0x800 or any(k in f for k in ('XAPR', 'VMAD', 'XLRT')):
        return None
    return [S.GD.key(r['base']), round(lx, 2), round(ly, 2), round(dz, 2),
            [round(v, 5) for v in (r['rot'][0], r['rot'][1], _wrap(r['rot'][2] - piece['rot'][2]))],
            round((r['scale'] or 1.0) / ps, 4)]


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def examples(fid):
    """The game's dressings of fid's model: [{cell, items: [[base key, lx, ly, dz, [rx, ry, rz], scale]]}], each
    non-empty, from up to EXAMPLES of its level placements (its own record's first, then records sharing its mesh)."""
    gd = S.GD
    if _CACHE['gd'] is not gd:
        _CACHE.update(gd=gd, by_model=None, ex={})
    key = _model(fid) or gd.key(fid)
    if key in _CACHE['ex']:
        return _CACHE['ex'][key]
    ix = _index()
    out, seen = [], 0
    bases = _same_mesh(fid)
    want = set(bases)
    cells = []
    for b in bases:
        for c in sorted(ix['base_cells'].get(b, {})):
            if c not in cells:
                cells.append(c)

    def ref_fields(rfid):
        entry = gd.cell_refs.get(cell, {}).get(rfid)
        if entry is None:
            return None
        _i, f = gd.ref_fields(entry)
        return entry[1].flags, f
    for cell in cells:
        if seen >= EXAMPLES:
            break
        rs = gd.refs(cell)
        for piece in rs:
            if piece['base'] not in want or not piece['pos'] or abs(piece['rot'][0]) > LEVEL or abs(piece['rot'][1]) > LEVEL:
                continue
            box = _box(piece['base'])
            if not box or box[3] <= box[0] or box[4] <= box[1]:
                continue
            seen += 1
            items = [it for it in (_rests_on(piece, box, r, ref_fields) for r in rs) if it]
            if items:
                out.append({'cell': gd.key(cell), 'items': items})
            if seen >= EXAMPLES:
                break
    _CACHE['ex'][key] = out
    return out


def _target(cell_key, key):
    things = S.cell(cell_key)['things'] if cell_key.startswith('+C') else S.cell_things(S.GD.from_key(cell_key))
    t = next((x for x in things if x['key'] == key), None)
    if t is None:
        raise ValueError('That thing isn\'t in the open cell.')
    return t, things


def _stands_for(fid):
    """The placed record a build-menu item stands for: Hearthfire's 'BYOHHouseInteriorPart…' Misc. Items carry a menu
    model 'BYOHinterface<name>.nif' of the shelf, table or chest they build, placed in the game as <name> (the owner,
    6 Dec 2026, placed 'Tall Bookshelf' (BYOHinterfaceNobleShelf02) and was told the game never dresses it; the shelf it
    builds, NobleShelf02, is dressed in 135 places). (base fid, editor ID) or None."""
    m = _model(fid).rsplit('\\', 1)[-1]
    if not m.startswith('byohinterface'):
        return None
    want = '\\' + m[len('byohinterface'):]
    _same_mesh(fid)
    best = None
    ix = _index()
    for model, bases in (_CACHE['by_model'] or {}).items():
        if model.endswith(want):
            for b in bases:
                n = ix['uses'].get(b, 0)
                if best is None or n > best[0]:
                    best = (n, b)
    return (best[1], S.GD.edid(best[1])) if best else None


def _why_none(t, fid):
    """Why there's nothing to dress it from, in a sentence that says what to do instead."""
    name = t.get('name') or t.get('base') or 'this'
    try:
        btype = S.GD.describe(fid)[0]
    except (KeyError, ValueError):
        btype = ''
    real = _stands_for(fid)
    if real:
        return ('%s is Hearthfire\'s build-menu item (a misc item that names the piece in the crafting menu), not the '
                'piece itself: the game places %s, which it dresses. Place %s instead and Dress it.'
                % (name, real[1], real[1]))
    if btype in ('MISC', 'BOOK', 'WEAP', 'ARMO', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL', 'APPA'):
        return '%s is an item, picked up in the game: only tables, shelves, counters and the like are dressed.' % name
    return ('In the game\'s own places nothing stands on %s (its model, in any of its placements), so there\'s no '
            'example to copy. Shelves such as CommonShelf01, NobleShelf01-05 and UpperShelf01 have many.' % name)


def dress_info(cell_key, key):
    """{can, why, examples, dressed}: whether the piece can be dressed (for the right-click menu)."""
    t, things = _target(cell_key, key)
    fid = S._base_fid(t['bkey'])
    ex = examples(fid)
    mine = [k for k, e in S.ED.new.items() if e.get('dress') == key]
    return {'can': bool(ex), 'examples': len(ex), 'dressed': bool(mine), 'why': '' if ex else _why_none(t, fid)}


def dress(body):
    """{cell, key, seed}: the piece dressed from one of the game's dressings of its model (a different one each seed),
    Skyforge's earlier dressing of it taken off in the same Undo. {keys, example: game cell, count, edits}."""
    ck, key = body['cell'], body['key']
    t, things = _target(ck, key)
    fid = S._base_fid(t['bkey'])
    ex = examples(fid)
    if not ex:
        raise ValueError(_why_none(t, fid))
    box = _box(fid)
    if not box:
        raise ValueError('%s has no size in its record (OBND), so what rests on it can\'t be told.' % t.get('base'))
    old = [k for k, e in S.ED.new.items() if e.get('dress') == key]
    oldset = set(old)
    p, s = t['p'], float(t.get('s') or 1.0)
    on = []
    for o in things:
        if o['key'] == key or o['key'] in oldset or o.get('marker') or o.get('actor'):
            continue
        r = {'ref': o['key'], 'base': S._base_fid(o['bkey']), 'pos': o['p'][:3], 'rot': o['p'][3:6],
             'scale': o.get('s') or 1.0, 'type': 'REFR', 'persistent': False, 'parent': None}
        if _rests_on({'ref': key, 'pos': p[:3], 'rot': p[3:6], 'scale': s}, box, r, lambda _r: (0, {})):
            on.append(o)
    if on:
        raise ValueError('%s already holds %d thing%s: take %s off first (Dress again replaces only what Dress it laid).'
                         % (t.get('name') or t.get('base'), len(on), '' if len(on) == 1 else 's',
                            'it' if len(on) == 1 else 'them'))
    rng = random.Random(body.get('seed'))
    pick = ex[rng.randrange(len(ex))]
    if len(ex) > 1 and body.get('was') == pick['cell']:
        pick = ex[(ex.index(pick) + 1) % len(ex)]       # (Dress again: not the same one twice running)
    level = abs(p[3]) <= LEVEL and abs(p[4]) <= LEVEL
    changes = {k: None for k in old}
    keys = []
    own = ck.startswith('+C')
    cell_of = t.get('cell') or ck
    for bkey, lx, ly, dz, rot, sc in pick['items']:
        wx, wy = _world(lx * s, ly * s, p[5])
        ang = turned(rot, p[5]) if level else [rot[0], rot[1], rot[2] + p[5]]
        k = S.ED.new_key()
        changes[k] = {'base': bkey, 'cell': cell_of, 'p': [p[0] + wx, p[1] + wy, p[2] + dz * s] + ang,
                      's': round(sc * s, 4), 'dress': key}
        keys.append(k)
    if not own and S.GD.from_key(cell_of) in S.GD.ext_cells:
        # (outside: each thing in the grid cell it lands in, as Place does)
        world = S.GD.ext_cells[S.GD.from_key(cell_of)]
        for k in keys:
            c = S.GD.grid(world).get((int(changes[k]['p'][0] // S.GD.CELL_SIZE), int(changes[k]['p'][1] // S.GD.CELL_SIZE)))
            if c is not None:
                changes[k]['cell'] = S.GD.key(c)
    label = '%s %s (%d thing%s)' % ('Dress again:' if old else 'Dress', t.get('name') or t.get('base'), len(keys),
                                    '' if len(keys) == 1 else 's')
    S.ED.apply(label, changes)
    return {'keys': keys, 'label': label, 'example': pick['cell'], 'examples': len(ex), 'count': len(keys), 'removed': len(old),
            'edits': S.ED.summary()}

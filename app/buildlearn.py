"""Building styles learnt from the game (docs/building-builder.md part 2): how a kit's pieces make a building, from the
game's own buildings of that kit, so New building (part 3) can build new ones the game's way.

Measured 10 Dec 2026: the shack kit (architecture\\shackkit) has 46 shacks of 8+ pieces outside and more inside, no
two of the same pieces; 97% of touching pieces are turned a multiple of 90 degrees from each other; every piece's
origin stands on a 128-unit lattice in the frame of the shack's frames. A shack is a gabled shed: FRAMES (L, M, R and
End01 / Mid / End02 by their names) stand in rows across and columns along, 256 apart along and 128 or 256 across,
and every other piece (roof sides and middles, side and gable walls, wall tops) stands at a frame's place or a
lattice step or two off it.

So a kit style is learnt by ROLE, not by piece names: each building's frames are put in its own frame (the commonest
turn of its frames, tilt and all), the frames' places make rows (across) and columns (along); a frame's role is its
row's rank (first a, middle m, last b, or ab when there's one row) by its column's (start s, middle m, end e, or se).
Every piece of the building belongs to the frame place nearest its origin, as (class, dx, dy, dz, turn) from it. A
role's CONTENT (all of its items) is counted over every building: the builder lays each role with a content the game
itself used for that role, so every frame's neighbours are of the kind the game puts there (the owner's "random but
always valid"; Skyrim's meshes have no snap points). The gaps between rows and columns are counted too.

Pieces are reduced to CLASSES (editor ID without Snow and digits; frames keep their digits: L/M/R End01/End02 are
different shapes), and classes whose boxes match within PANEL_TOL are one PANEL group (ShackWall, ShackWallWindow,
ShackWallDoor: the same opening filled three ways): a panel slot is filled by any of them, a door where asked.
Broken pieces, tilted ones and those turned off the right angles are DECOR (counted, laid as add-ons later).

Checked as it learns (style['check']): every rectangular building laid back from its own role contents and variants
gives its own pieces at the same places (lay-back), and the share of a building's roles whose content some OTHER
building of the style also uses (held out: how much of the game's variety the pooled rules carry).
Buildings that aren't a full grid of frames (L-shaped ones with turn corners, ruins) are counted, not used yet."""
import collections
import math
import os
import re
import struct
import time

VERSION = 7
STEP = 128.0                # (the lattice every piece's origin stands on, in the building's frame)
TOL = 12.0                  # (off the lattice by more than this: decor)
NEAR = 330.0                # (pieces whose origins are this near are one building's)
NODE_REACH = 300.0          # (a piece further than this from every frame place is decor)
PANEL_TOL = 12              # (classes whose boxes match within this are one panel group)
MIN_PIECES = 6
KITS = {
    'shackkit': {'label': 'Shack', 'folders': ('architecture\\shackkit\\',), 'frame': 'frame',
                 'decor': ('broke',), 'corner': ('turncorner', 'turnmid')},
}


def _norm(m):
    m = (m or '').lower().replace('/', '\\').lstrip('\\')
    return m[7:] if m.startswith('meshes\\') else m


def class_of(edid, frame_word):
    """A piece's class: its editor ID without Snow and the variant's digits (frames keep theirs)."""
    e = re.sub('snow', '', edid, flags=re.I)
    if frame_word in e.lower():
        return e
    return re.sub(r'\d+$', '', e)


def _mat(rx, ry, rz):
    # (the game's angles as the Render Window turns them: three.js Euler 'XYZ' of the negated angles; as dressserve)
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [[cb * cc, -cb * sc, sb],
            [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
            [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb]]


def _mul(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def _t(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _snap(v, step=8.0):
    return int(round(v / step) * step)


def _rank(i, n):
    # (two rows have their own roles: a gable's middle walls belong to the middle rows of wider buildings, so a
    # two-row building laid from those had gaps at both gables, measured 10 Dec 2026)
    return ('ab' if n == 1 else ('a2' if i == 0 else 'b2') if n == 2 else 'a' if i == 0 else 'b' if i == n - 1 else 'm')


def _crank(i, n):
    return ('se' if n == 1 else 's' if i == 0 else 'e' if i == n - 1 else 'm')


def _clusters(pieces):
    """Pieces in groups whose origins chain within NEAR (by place: a world or an interior)."""
    n = len(pieces)
    par = list(range(n))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    grid = collections.defaultdict(list)
    for i, p in enumerate(pieces):
        grid[(p['where'], int(p['pos'][0] // NEAR), int(p['pos'][1] // NEAR))].append(i)
    for (w, gx, gy), ids in grid.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((w, gx + dx, gy + dy), ()):
                    for i in ids:
                        if i < j and math.dist(pieces[i]['pos'], pieces[j]['pos']) < NEAR:
                            par[find(i)] = find(j)
    out = collections.defaultdict(list)
    for i in range(n):
        out[find(i)].append(pieces[i])
    return list(out.values())


def _panels(boxes, classes, frame_word):
    """{class: panel group name}: non-frame classes whose boxes match within PANEL_TOL share the shortest name."""
    names = sorted((c for c in classes if frame_word not in c.lower()), key=lambda c: (len(c), c))
    group = {}
    for c in names:
        if c in group:
            continue
        group[c] = c
        for o in names:
            if o not in group and boxes.get(c) and boxes.get(o) and \
                    all(abs(a - b) <= PANEL_TOL for a, b in zip(boxes[c], boxes[o])):
                group[o] = c
    return group


def _building(ps, kit):
    """One building of a kit in its own frame: {'nodes': {(i, j): [(x, y, z)]}, 'rect', 'items': [...]}, or None."""
    fw, decor_words, corner_words = kit['frame'], kit['decor'], kit['corner']
    frames = [p for p in ps if fw in p['edid'].lower()]
    if len(frames) < 1 or len(ps) < MIN_PIECES:
        return None
    turns = collections.Counter(round(math.degrees(p['rot'][2])) % 360 for p in frames)
    tz = turns.most_common(1)[0][0]
    ref = next(p for p in frames if round(math.degrees(p['rot'][2])) % 360 == tz)
    M = _mat(*ref['rot'])
    Mi = _t(M)
    o = ref['pos']
    loc = []
    for p in ps:
        lp = _mul(Mi, [p['pos'][k] - o[k] for k in range(3)])
        Mr = _mm(Mi, _mat(*p['rot']))
        turn = math.degrees(math.atan2(Mr[1][0], Mr[0][0])) % 360
        t90 = round(turn / 90) % 4 * 90
        square = abs(turn - round(turn / 90) * 90) < 2 and Mr[2][2] > 0.999 and abs(p['scale'] - 1) < 0.01
        lattice = all(abs(lp[k] - round(lp[k] / STEP) * STEP) <= TOL for k in (0, 1))
        dec = any(w in p['edid'].lower() for w in decor_words) or not square or not lattice
        loc.append(dict(p, lp=lp, turn=t90 if square else round(turn, 1), decor=dec))
    fl = [q for q in loc if fw in q['edid'].lower() and not q['decor']]
    if not fl:
        return None
    xs = sorted({_snap(q['lp'][0], STEP) for q in fl})
    ys = sorted({_snap(q['lp'][1], STEP) for q in fl})
    nodes = {(_snap(q['lp'][0], STEP), _snap(q['lp'][1], STEP)) for q in fl}
    full = len(nodes) == len(xs) * len(ys)
    corner = any(any(w in q['edid'].lower() for w in corner_words) for q in loc)
    turned = any(q['turn'] != 0 for q in fl)
    rect = full and not corner and not turned
    # (each piece to the nearest frame place; the z of a place is its frame's)
    nz = {}
    for q in fl:
        nz.setdefault((_snap(q['lp'][0], STEP), _snap(q['lp'][1], STEP)), q['lp'][2])
    items = []
    for q in loc:
        if q['decor']:
            items.append(dict(q, node=None))
            continue
        best = min(nz, key=lambda n: math.hypot(q['lp'][0] - n[0], q['lp'][1] - n[1]))
        if math.hypot(q['lp'][0] - best[0], q['lp'][1] - best[1]) > NODE_REACH:
            items.append(dict(q, node=None, decor=True))
            continue
        items.append(dict(q, node=best, d=(_snap(q['lp'][0] - best[0]), _snap(q['lp'][1] - best[1]),
                                           _snap(q['lp'][2] - nz[best]))))
    return {'rect': rect, 'xs': xs, 'ys': ys, 'items': items, 'ref': ref, 'nz': nz, 'corner': corner}


def learn(gd, progress=None, skip_plugin=None):
    """{'version', 'secs', 'styles': {kit id: style}} for the kits in KITS (see the module's note)."""
    t0 = time.time()
    skip = gd.names.index(skip_plugin.lower()) if skip_plugin and skip_plugin.lower() in gd.names else None
    desc = {}

    def d(b):
        if b not in desc:
            try:
                t, e, _n, m = gd.describe(b)
                ob = gd.fields(b).get('OBND')
                box = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
            except (KeyError, ValueError, IndexError, struct.error):
                t, e, m, box = '', '', '', None
            desc[b] = (t, e or '', _norm(m), box)
        return desc[b]
    kit_of = {}
    pieces = collections.defaultdict(list)
    seen = set()
    cells = list(gd.ext_cells) + sorted(gd.interiors)
    for n, cell in enumerate(cells):
        if progress and n % 2000 == 0:
            progress(n, len(cells), 'Reading the game\'s places')
        where = gd.ext_cells.get(cell, cell)
        for r in gd.refs(cell):
            if r['base'] is None or not r['pos'] or not r['rot'] or r['ref'] in seen:
                continue
            if skip is not None and r['plugin'] == skip:
                continue
            seen.add(r['ref'])
            t, e, m, box = d(r['base'])
            if t not in ('STAT', 'MSTT') or not m:
                continue
            k = kit_of.get(m[:40])
            if k is None:
                k = next((kid for kid, kit in KITS.items() if any(m.startswith(f) for f in kit['folders'])), '')
                kit_of[m[:40]] = k
            if not k:
                continue
            if r['parent'] and r['parent'][1]:
                continue                                # (shown only until something else goes)
            pieces[k].append({'key': gd.key(r['base']), 'edid': e, 'pos': list(r['pos']), 'rot': list(r['rot']),
                              'scale': r['scale'] or 1.0, 'where': where, 'cell': cell, 'outside': cell in gd.ext_cells,
                              'box': box})
    styles = {}
    for kid, ps in pieces.items():
        kit = KITS[kid]
        styles[kid] = _style(gd, kid, kit, ps, d)
    # (section styles: Hearthfire's homestead, its own rules read from the game: homestead.py)
    import homestead
    try:
        hs = homestead.learn(gd)
    except Exception:                       # (a load order without Hearthfire, or its data changed by a mod)
        hs = None
    if hs:
        styles['homestead'] = hs
    return {'version': VERSION, 'secs': round(time.time() - t0, 1), 'styles': styles}


def _style(gd, kid, kit, ps, d):
    fw = kit['frame']
    boxes = {}
    for p in ps:
        c = class_of(p['edid'], fw)
        if p['box'] and c not in boxes and 'snow' not in p['edid'].lower():
            boxes[c] = p['box']
    group = _panels(boxes, {class_of(p['edid'], fw) for p in ps}, fw)
    blds = []
    joins = []
    other = collections.Counter()
    for c in _clusters(ps):
        b = _building(c, kit)
        if b is None:
            other['fragments'] += 1
            continue
        if not b['rect']:
            other['corner' if b['corner'] else 'not a grid'] += 1
            j = _join(b, fw, group) if b['corner'] else None
            if j:
                j['example']['cell'] = gd.key(j['example']['cell'])
                joins.append(j)
            continue
        blds.append((c, b))
    import builder
    roles = collections.defaultdict(collections.Counter)       # role -> content -> closed buildings
    roles_all = collections.defaultdict(collections.Counter)   # role -> content -> any building (open sheds too)
    closed_n = 0
    variants = collections.defaultdict(collections.Counter)    # class/group -> base key -> uses
    snowkey = {}
    gaps = {'rows': collections.Counter(), 'cols': collections.Counter()}
    decor = collections.Counter()
    sizes = collections.Counter()
    examples = []
    contents_of = []
    for c, b in blds:
        xs, ys = b['xs'], b['ys']
        for i in range(len(ys) - 1):
            gaps['rows']['%s>%s %d' % (_rank(i, len(ys)), _rank(i + 1, len(ys)), ys[i + 1] - ys[i])] += 1
        for i in range(len(xs) - 1):
            gaps['cols'][str(xs[i + 1] - xs[i])] += 1
        per = collections.defaultdict(list)
        snow = 0
        for it in b['items']:
            if 'snow' in it['edid'].lower():
                snow += 1
            cl = class_of(it['edid'], fw)
            if it['decor']:
                decor[cl] += 1
                continue
            g = group.get(cl, cl)
            ix, iy = xs.index(it['node'][0]), ys.index(it['node'][1])
            role = '%s|%s' % (_rank(iy, len(ys)), _crank(ix, len(xs)))
            per[(ix, iy, role)].append((g,) + it['d'] + (it['turn'],))
            base = it['key']
            if 'snow' in it['edid'].lower():
                plain = re.sub('snow', '', it['edid'], flags=re.I)
                variants[g]['~' + plain] += 0           # (the plain twin is looked up by editor ID below)
                snowkey.setdefault(plain.lower(), base)
            else:
                variants[g][base] += 1
        content = {}
        for (ix, iy, role), items in per.items():
            cont = tuple(sorted(items))
            content[(ix, iy)] = (role, cont)
        # (closed: walls all round at standing height and a roof over it, by builder.check: open sheds and market
        # stalls teach only 'open' building, so a closed one is never laid with an open side)
        pcs = [{'base': it['key'], 'cls': group.get(class_of(it['edid'], fw), class_of(it['edid'], fw)),
                'p': [it['lp'][0], it['lp'][1], it['lp'][2], 0.0, 0.0, math.radians(-it['turn'])]}
               for it in b['items'] if not it['decor'] and it['box']]
        bxs = {it['key']: it['box'] for it in b['items'] if it['box']}
        closed = bool(pcs) and not builder.check(pcs, bxs)
        closed_n += closed
        for role, cont in content.values():
            roles_all[role][cont] += 1
            if closed:
                roles[role][cont] += 1
        contents_of.append(content)
        sizes['%dx%d' % (len(ys), len(xs))] += 1
        ref = b['ref']
        examples.append({'where': gd.key(ref['where']) if not isinstance(ref['where'], str) else ref['where'],
                         'cell': gd.key(ref['cell']), 'outside': ref['outside'], 'at': [round(v) for v in ref['pos']],
                         'rot': [round(v, 4) for v in ref['rot']], 'rows': len(ys), 'cols': len(xs),
                         'ys': ys, 'xs': xs, 'pieces': len(c), 'snow': round(snow / max(1, len(c)), 2), 'closed': closed})
    # (a snow twin by editor ID: ShackWall01 -> ShackWall01Snow)
    twins = {}
    for g, vs in variants.items():
        for k in list(vs):
            if k.startswith('~'):
                del vs[k]
                continue
            try:
                e = gd.edid(gd.from_key(k)).lower()
            except (KeyError, ValueError):
                continue
            if e in snowkey:
                twins[k] = snowkey[e]
    # (L-shaped: each game building's corner, its keys the plain pieces (a snow one's twin), the same corner once)
    plain_of = {v: k for k, v in twins.items()}
    seen_j, jl = set(), []
    for j in joins:
        j['pieces'] = [[plain_of.get(k, k)] + rest for k, *rest in j['pieces']]
        sig = (j['rows'], tuple(sorted((c, dx, dy, dz, t) for _k, c, dx, dy, dz, t in j['pieces'])))
        if sig in seen_j:
            continue
        seen_j.add(sig)
        jl.append(j)
    joins = jl
    # (held out: a building's role contents some other building also used)
    shared = total = 0
    for content in contents_of:
        for role, cont in content.values():
            total += 1
            shared += roles_all[role][cont] > 1
    laid = sum(1 for (c, b), content in zip(blds, contents_of) if _lays_back(b, content))
    return {'id': kid, 'label': kit['label'], 'step': STEP,
            'gaps': {k: dict(v.most_common()) for k, v in gaps.items()},
            'roles': {r: [[list(map(list, cont)), n] for cont, n in cs.most_common()] for r, cs in sorted(roles.items())},
            'roles_open': {r: [[list(map(list, cont)), n] for cont, n in cs.most_common()]
                           for r, cs in sorted(roles_all.items())},
            'variants': {g: dict(vs.most_common()) for g, vs in sorted(variants.items())},
            'snow': twins, 'panels': {c: g for c, g in group.items() if c != g},
            'doors': sorted({g for g in variants if 'door' in g.lower()} | {c for c in group if 'door' in c.lower()}),
            'door_keys': sorted((k for vs in variants.values() for k in vs if 'door' in _edid(gd, k).lower()),
                                key=lambda k: -max(vs.get(k, 0) for vs in variants.values())),
            'boxes': {k: list(d(gd.from_key(k))[3]) for vs in variants.values() for k in vs
                      if d(gd.from_key(k))[3]} | {k: list(d(gd.from_key(k))[3]) for k in twins.values()
                                                  if d(gd.from_key(k))[3]}
            | {pc[0]: list(d(gd.from_key(pc[0]))[3]) for j in joins for pc in j['pieces'] if d(gd.from_key(pc[0]))[3]},
            'decor': dict(decor.most_common()), 'sizes': dict(sizes.most_common()), 'examples': examples,
            'joins': joins,
            'kinds': {k: ('door' if 'door' in _edid(gd, k).lower() else 'window' if 'window' in _edid(gd, k).lower() else 'plain')
                      for g, vs in variants.items() if g in set(group.values()) for k in vs},
            'check': {'buildings': len(blds), 'closed': closed_n, 'laid_back': laid, 'roles': total, 'roles_shared': shared,
                      'not_used': dict(other)}}


JOIN_REACH = 120.0          # (a corner's strip reaches this far to each side of the wing's rows)


def _join(b, fw, group):
    """An L-shaped building's corner, if it is two plain wings: a MAIN one (frames square to the building) and a WING
    of frames turned 90 degrees whose first column stands one step out from the main one's side row. Measured 10 Dec
    2026 over the game's 14 L-shaped shacks: five are so (the rest are ruins, levels or one-offs); the wing's first
    frame is always 256 beyond the main one's last row, and between them lies a strip of the game's own corner pieces
    (turn corners and mids, corner roofs, a bridging roof, sometimes a doorway) while the main one's side and the
    wing's gable end are left out there. {'rows': the wing's rows, 'srows': their offsets, 'gap', 'span', 'at' (where
    along the main one: start or end), 'pieces': [[key, cls, dx, dy, dz, turn]] from the wing's origin, 'example'}.
    Turned round first when the wing is on the main one's front (-y), so every corner is kept with its wing behind."""
    its = [dict(i) for i in b['items'] if not i['decor'] and i.get('box')]
    isf = lambda i: fw in i['edid'].lower() and 'turn' not in i['edid'].lower()
    main = [i for i in its if isf(i) and i['turn'] % 180 == 0]
    side = [i for i in its if isf(i) and i['turn'] % 180 == 90]
    if not main or not side or len({i['turn'] for i in side}) != 1:
        return None
    ys = sorted({round(i['lp'][1] / STEP) * STEP for i in main})
    sy = sum(i['lp'][1] for i in side) / len(side)
    t = side[0]['turn']
    if sy < ys[0]:
        if t != 270:
            return None
        for i in its:
            i['lp'] = [-i['lp'][0], -i['lp'][1], i['lp'][2]]
            i['turn'] = (i['turn'] + 180) % 360
    elif sy > ys[-1]:
        if t != 90:
            return None
    else:
        return None
    main = [i for i in its if isf(i) and i['turn'] % 180 == 0]
    side = [i for i in its if isf(i) and i['turn'] % 180 == 90]
    snap = lambda v: round(v / STEP) * STEP
    xs, ys = sorted({snap(i['lp'][0]) for i in main}), sorted({snap(i['lp'][1]) for i in main})
    if len({(snap(i['lp'][0]), snap(i['lp'][1])) for i in main}) != len(xs) * len(ys):
        return None
    sl = [(i['lp'][1], -i['lp'][0]) for i in side]          # (the wing in its own frame: turned back 90 degrees)
    sxs, srows = sorted({snap(p[0]) for p in sl}), sorted({snap(p[1]) for p in sl})
    if len({(snap(p[0]), snap(p[1])) for p in sl}) != len(sxs) * len(srows):
        return None
    ox, oy = -srows[0], sxs[0]                              # (the wing's first frame place, row a, in the main frame)
    span = srows[-1] - srows[0]
    gap = oy - ys[-1]
    if ox - span < xs[0] - 8 or ox > xs[-1] + 8:
        return None
    box = (ox - span - JOIN_REACH, ys[-1] - 8, ox + JOIN_REACH, oy - 60)
    pieces = []
    import builder
    for i in its:
        cs = builder._corners(i['box'], [i['lp'][0], i['lp'][1], 0, 0, 0, math.radians(-i['turn'])])
        cx, cy = sum(q[0] for q in cs) / 4, sum(q[1] for q in cs) / 4
        if box[0] <= cx <= box[2] and box[1] <= cy <= box[3]:
            cl = class_of(i['edid'], fw)
            pieces.append([i['key'], group.get(cl, cl), _snap(i['lp'][0] - ox), _snap(i['lp'][1] - oy),
                           _snap(i['lp'][2]), i['turn']])
    if not any('turn' in p[1].lower() for p in pieces):
        return None
    ref = b['ref']
    return {'rows': len(srows), 'srows': [r - srows[0] for r in srows], 'gap': int(gap), 'span': int(span),
            'at': 'end' if abs(ox - xs[-1]) < 8 else 'start' if abs(ox - span - xs[0]) < 8 else 'middle',
            'pieces': pieces, 'example': {'cell': ref['cell'], 'at': [round(v) for v in ref['pos']],
                                          'main': [len(ys), len(xs)], 'wing': [len(srows), len(sxs)]}}


def _edid(gd, key):
    try:
        return gd.edid(gd.from_key(key)) or ''
    except (KeyError, ValueError):
        return ''


def _lays_back(b, content):
    """Every piece of the building found again from its role contents at its own place (frame places + offsets)."""
    want = collections.Counter()
    for it in b['items']:
        if not it['decor']:
            want[(round(it['lp'][0]), round(it['lp'][1]))] += 1
    got = collections.Counter()
    for (ix, iy), (_role, cont) in content.items():
        nx, ny = b['xs'][ix], b['ys'][iy]
        for item in cont:
            got[(round(nx + item[1]), round(ny + item[2]))] += 1
    # (offsets are kept to 8 units and nodes to the lattice: a piece within 8 of its place counts)
    miss = 0
    for (x, y), n in want.items():
        near = sum(v for (gx, gy), v in got.items() if abs(gx - x) <= 8 and abs(gy - y) <= 8)
        miss += max(0, n - near)
    return miss == 0


def cache_name(gd, skip_plugin=None):
    import gamedata
    return gamedata.learn_cache_name(gd, 'buildstyle', VERSION, skip_plugin)


def cached(gd, folder, skip_plugin=None):
    import json
    try:
        with open(os.path.join(folder, cache_name(gd, skip_plugin)), encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None

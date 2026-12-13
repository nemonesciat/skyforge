"""Navmesh: where people can walk, drawn over the Render Window, generated, joined to its neighbours.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import json
import math
import struct
import time

import navgame
import navgen
import navjob
import navmesh
import outside
import tes4

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- navmesh: where people can walk (navmesh.py), drawn over the Render Window ----------
def navmesh_view(cell_key):
    """[{key, plugin, verts: [x, y, z, ...], tris: [[a, b, c, flags, cover], ...], doors, links}] for each navmesh
    of a cell (the winning version of each)."""
    made = navjob.nav_entry(cell_key)
    if made:                            # (a generated or hand-edited one waiting for Save (else the world job's); its separate pieces after it)
        return S._nav_views(cell_key, made)
    if cell_key.startswith('+C'):
        return []
    cell = S.GD.from_key(cell_key)
    out = []
    for fid, (i, rec) in sorted(S.GD.cell_refs.get(cell, {}).items()):     # (form ID order: as navgame.merge numbers them)
        if rec.tag != 'NAVM' or rec.flags & tes4.DELETED:
            continue
        data = S.GD.plugins[i].data(rec)
        nv = next((b for t, b in tes4.iter_subrecords(data) if t == 'NVNM'), None)
        if nv is None:
            continue
        try:
            d = navmesh.decode(nv)
        except (ValueError, struct.error):
            continue
        out.append({'key': S.GD.key(fid), 'cell': cell_key, 'plugin': S.fname(i), 'verts': [c for v in d['verts'] for c in v],
                    'tris': [[t[0], t[1], t[2], t[6], t[7]] for t in d['tris']],
                    'doors': [x[0] for x in d['doors']], 'links': len(d['links']), 'cover': len(d['cover'])})
    return out


NAV_SOLID = {'STAT', 'MSTT', 'FURN', 'CONT', 'ACTI', 'FLOR', 'TREE', 'SCOL', 'TACT'}   # (what people walk on or round;
# loose clutter, doors, people, effects and markers aren't: the Creation Kit leaves them out too)


def _rot(rx, ry, rz):
    """The Render Window's turn (world.js: rotation (-rx, -ry, -rz), order XYZ: R = Rx · Ry · Rz) as a 3x3."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rxm = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    rym = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rzm = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    mul = lambda m, n: tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(rxm, rym), rzm)


def _nav_water_inside(cell_key):
    """An interior's water level (DATA has water and XCLW a height), or None."""
    if cell_key.startswith('+C'):
        return None
    # (unsaved Cell properties first: water switched off or moved since Save counts, as world_cells draws it; Black
    # Marsh, 11 Dec 2026: a copied cell's water was switched off and the navmesh still came out all water)
    props = (S.ED.cellinfo.get('@' + cell_key) or {}).get('props') or {}
    if 'water' in props or 'has_water' in props:
        import cellprops
        now = cellprops.current(S.GD, S.ED, cell_key)
        if not now.get('has_water'):
            return None
        if now.get('water') is not None and abs(now['water']) < 1e6:
            return now['water']
    f = S.GD.fields(S.GD.from_key(cell_key))
    data, w = f.get('DATA', b'\0'), f.get('XCLW')
    if not (data and data[0] & 0x2) or not w or len(w) < 4:
        return None
    level = struct.unpack_from('<f', w)[0]
    return level if abs(level) < 1e6 else None


def _nav_input(cell_key):
    """(world triangles of the cell's solid things, [(x, y, z, door key)] its doors that lead somewhere)."""
    things = S.cell(cell_key)['things'] if cell_key.startswith('+C') else S.cell_things(S.GD.from_key(cell_key))
    things = [t for t in things if t.get('state') != 'removed']
    doors = [(t['p'][0], t['p'][1], t['p'][2], t['key']) for t in things if t['type'] == 'DOOR' and t.get('door')]
    return S._mesh_tris([t for t in things if t['type'] != 'DOOR'], boxes=False), doors


def _nav_where(cell_key):
    """An exterior cell's (world key, x, y), or None inside."""
    if cell_key.startswith('+C'):
        if '|' not in cell_key:
            return None
        w, xy = cell_key.split('|')[:2]
        if xy == 'persistent':
            return None
        x, y = (int(v) for v in xy.split(','))
        return w, x, y
    fid = S.GD.from_key(cell_key)
    if fid not in S.GD.ext_cells:
        return None
    x, y = S.GD.cell_grid(fid)
    return S.GD.key(S.GD.ext_cells[fid]), x, y


def _nav_input_out(world, cx, cy, ground=False):
    """Outside: (world triangles of the cell's ground and of the solid things standing in it or reaching into it,
    doors that lead somewhere, the water's height or None, the cell's square (x0, y0, size)); with ground, its 33 x 33
    land heights after them (navgen simplifies open ground against them)."""
    size = S.GD.CELL_SIZE
    x0, y0 = cx * size, cy * size
    got = S.world_cells(world, [(x, y) for y in (cy - 1, cy, cy + 1) for x in (cx - 1, cx, cx + 1)])
    mid = next((c for c in got if c['x'] == cx and c['y'] == cy), None)
    if not mid or not mid.get('land'):
        raise ValueError('That cell has no ground.')
    h = mid['land']['h']
    tris = []
    step = size / 32.0
    for r in range(32):
        for k in range(32):
            p = lambda kk, rr: (x0 + kk * step, y0 + rr * step, h[rr * 33 + kk])
            tris.append((p(k, r), p(k + 1, r), p(k + 1, r + 1)))
            tris.append((p(k, r), p(k + 1, r + 1), p(k, r + 1)))
    things, doors = [], []
    reach = 1500.0
    for c in got:
        for t in c.get('things', []):
            x, y = t['p'][0], t['p'][1]
            if not (x0 - reach <= x <= x0 + size + reach and y0 - reach <= y <= y0 + size + reach):
                continue
            if t.get('state') == 'removed':
                continue
            if t['type'] == 'DOOR':
                if t.get('door') and x0 <= x < x0 + size and y0 <= y < y0 + size:
                    doors.append((x, y, t['p'][2], t['key']))
                continue
            things.append(t)
    doors += S._nav_persistent_doors(world, x0, y0, size, set(d[3] for d in doors))
    tris += S._mesh_tris(things)
    water = mid.get('water')
    if water is not None and water < -1e6:
        water = None
    if ground:
        return tris, doors, water, (x0, y0, size), list(h)
    return tris, doors, water, (x0, y0, size)


def _nav_persistent_doors(world, x0, y0, size, have):
    """Load doors standing in a cell's square that live in the world's persistent cell (where the game keeps every
    linked door outside): [(x, y, z, key)], as moved or taken away in the edits."""
    if world.startswith('+C'):
        return []
    pc = S.GD.world_persistent.get(S.GD.from_key(world))
    out = []
    for g_, (i, rec) in S.GD.cell_refs.get(pc, {}).items():
        if rec.tag != 'REFR' or rec.flags & tes4.DELETED:
            continue
        k = S.GD.key(g_)
        if k in have:
            continue
        f = S.GD.plugins[i].fields(rec)
        if 'XTEL' not in f or 'DATA' not in f or 'NAME' not in f:
            continue
        base = S.GD.to_global(i, struct.unpack_from('<I', f['NAME'])[0])
        if base not in S.GD.forms or S.GD.forms[base][1].tag != 'DOOR':
            continue
        p = list(struct.unpack_from('<3f', f['DATA']))
        e = S.ED.refs.get(k)
        if e:
            if e.get('removed') or e.get('state') == 'removed':
                continue
            p = list(e.get('p', p))[:3]
        if x0 <= p[0] < x0 + size and y0 <= p[1] < y0 + size:
            out.append((p[0], p[1], p[2], k))
    return out


NAV_FILTER, NAV_BOX, NAV_GROUND = 1 << 26, 1 << 27, 1 << 30


def _nav_import(t):
    """The Creation Kit's navmesh import option for a placed thing: 'filter' (left out), 'box' (its bounds stand in
    for its mesh), 'ground' (built on, whatever its kind) or None. From its base record's header flags (bits 26, 27,
    30, where its kind has them: 445 statics and 473 containers of the game ask for the box, 86 statics and 138
    activators for the filter) and the reference's own (where the Reference window names those bits for its base's
    kind), unsaved changes laid over."""
    import refprops
    import schema
    bits = 0
    bk = t.get('bkey') or ''
    if bk and not bk.startswith('+'):
        try:
            i, rec = S.GD.forms[S.GD.from_key(bk)]
            bits |= schema.base_flags(rec.tag, rec.flags, S.ED.records.get('%' + bk)) & schema.base_flags_mask(rec.tag)
        except (KeyError, ValueError):
            pass
    nav = 0
    for b, n, _tip in refprops.flag_list(t['type']):
        if n.startswith('Navmesh'):
            nav |= 1 << b
    if nav:
        rf = ((S.ED.get(t['key']) or {}).get('props') or {}).get('rflags')
        if rf is None and not t['key'].startswith('+'):
            try:
                rf = S.GD.forms[S.GD.from_key(t['key'])][1].flags
            except (KeyError, ValueError):
                rf = 0
        bits |= (rf or 0) & nav
    return 'filter' if bits & NAV_FILTER else 'box' if bits & NAV_BOX else 'ground' if bits & NAV_GROUND else None


def _bounds_tris(t):
    """A placed thing's base bounds (OBND) as a closed box of world triangles (Navmesh bounding box)."""
    bk = t.get('bkey') or ''
    try:
        ob = S.GD.fields(S.GD.from_key(bk)).get('OBND') if bk and not bk.startswith('+') else None
    except (KeyError, ValueError):
        ob = None
    if not ob or len(ob) < 12:
        return []
    x0, y0, z0, x1, y1, z1 = struct.unpack_from('<6h', ob)
    R, s = S._rot(*t['p'][3:6]), t.get('s') or 1.0
    px, py, pz = t['p'][:3]

    def w(x, y, z):
        x, y, z = x * s, y * s, z * s
        return (R[0][0] * x + R[0][1] * y + R[0][2] * z + px, R[1][0] * x + R[1][1] * y + R[1][2] * z + py,
                R[2][0] * x + R[2][1] * y + R[2][2] * z + pz)
    c = [w(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return [(c[a], c[b], c[d]) for a, b, d in faces]


_BOX_FACES = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6),
              (1, 3, 5), (3, 7, 5)]


def _is_plant(t):
    """A tree, bush, fern or moss: TREE and FLOR, or a model under plants\\ or trees\\. Their drawn leaves aren't
    solid in the game; only their Havok collision is (12 Dec 2026, Black Marsh: thick bushes in Hissmir closed a
    house's yard)."""
    low = (t.get('model') or '').lower()
    return t['type'] in ('TREE', 'FLOR') or 'plants\\' in low or 'trees\\' in low


def _collision_tris(col):
    """World-free triangles (model space, game units) of a mesh's solid Havok shapes: a compressed or packed mesh as
    its own triangles, a box, sphere, capsule or convex hull as the box round it in its own frame (with Havok's skin);
    None when the collision couldn't be read."""
    if col.get('error'):
        return None
    out = []
    for b in col.get('bodies', ()):
        if not b.get('solid', True):
            continue
        for sh in b['shapes']:
            R, tt = sh['R'], sh['t']

            def m(x, y, z):
                return (R[0][0] * x + R[0][1] * y + R[0][2] * z + tt[0], R[1][0] * x + R[1][1] * y + R[1][2] * z + tt[1],
                        R[2][0] * x + R[2][1] * y + R[2][2] * z + tt[2])
            if 'mesh' in sh:
                v, idx = sh['mesh']['v'], sh['mesh']['t']
                w = [m(v[k], v[k + 1], v[k + 2]) for k in range(0, len(v) - 2, 3)]
                out += [(w[idx[k]], w[idx[k + 1]], w[idx[k + 2]]) for k in range(0, len(idx) - 2, 3)]
                continue
            r = sh.get('radius') or 0.0
            if 'box' in sh:
                hx, hy, hz = sh['box'][:3]
                lo, hi = (-hx, -hy, -hz), (hx, hy, hz)
            elif 'sphere' in sh:
                lo, hi = (-sh['sphere'],) * 3, (sh['sphere'],) * 3
            elif 'capsule' in sh:
                a, c, cr = sh['capsule']
                lo = tuple(min(a[k], c[k]) - cr for k in range(3))
                hi = tuple(max(a[k], c[k]) + cr for k in range(3))
            elif 'hull' in sh and sh['hull']:
                pts = sh['hull']
                lo = tuple(min(p[k] for p in pts) for k in range(3))
                hi = tuple(max(p[k] for p in pts) for k in range(3))
            else:
                continue
            c = [m(x, y, z) for z in (lo[2] - r, hi[2] + r) for y in (lo[1] - r, hi[1] + r) for x in (lo[0] - r, hi[0] + r)]
            out += [(c[a], c[b2], c[d]) for a, b2, d in _BOX_FACES]
    return out


def _mesh_tris(things, boxes=True):
    """World triangles of solid things (what people walk on or round), as each one's navmesh import option says
    (_nav_import: filter, bounding box, ground). boxes False (inside): a thing that asks for its bounding box is taken
    by its own mesh, its box only when it has none. A cave's rocks ask for the box and are set turned into the walls,
    their boxes standing far out of the rock into the way: in a green cave (Black Marsh, 12 Dec 2026) they closed the
    tunnel past the entrance hall, the navmesh kept 1,483 points of 54,508 reachable."""
    tris = []
    for t in things:
        if t.get('marker') or t.get('fx') or t.get('actor') or not t['model']:
            continue
        how = S._nav_import(t)
        if how == 'filter' or (t['type'] not in S.NAV_SOLID and how != 'ground'):
            continue
        R, s = S._rot(*t['p'][3:6]), t.get('s') or 1.0
        px, py, pz = t['p'][:3]
        if how is None and _is_plant(t):
            # (a plant by its Havok collision only: 97 of the game's 154 TREE records, its bushes, ferns and moss,
            # have none and are walked through; a tree's crown isn't solid, its trunk collision is)
            ct = _collision_tris(S.collision(t['model']))
            if ct is not None:
                for tri in ct:
                    tris.append(tuple((R[0][0] * x * s + R[0][1] * y * s + R[0][2] * z * s + px,
                                       R[1][0] * x * s + R[1][1] * y * s + R[1][2] * z * s + py,
                                       R[2][0] * x * s + R[2][1] * y * s + R[2][2] * z * s + pz) for x, y, z in tri))
                continue
        elif how is None:
            # (anything else with no solid Havok body at all is walked through in the game too: Black Marsh's
            # BMD_ScrubRock01/02 cut Stormhold's hunter's house off, 12 Dec 2026)
            col = S.collision(t['model'])
            if not col.get('error') and not any(b.get('solid', True) for b in col.get('bodies', ())):
                continue
        shapes = None if how != 'box' or boxes else S.mesh(t['model']).get('shapes', [])
        if how == 'box' and not shapes:
            tris += S._bounds_tris(t)
            continue
        shapes = shapes if shapes is not None else S.mesh(t['model']).get('shapes', [])
        for sh in shapes:
            if sh.get('alpha') in ('fx', 'blend'):
                continue
            v, idx = sh['p'], sh['i']
            w = []
            for k in range(0, len(v), 3):
                x, y, z = v[k] * s, v[k + 1] * s, v[k + 2] * s
                w.append((R[0][0] * x + R[0][1] * y + R[0][2] * z + px, R[1][0] * x + R[1][1] * y + R[1][2] * z + py,
                          R[2][0] * x + R[2][1] * y + R[2][2] * z + pz))
            for k in range(0, len(idx) - 2, 3):
                tris.append((w[idx[k]], w[idx[k + 1]], w[idx[k + 2]]))
    return tris


def _nav_game(key):
    """The game's navmeshes of a cell: [(form ID, file index, record)] (none for a place of the mod's own)."""
    return [] if key.startswith('+C') else navgame.cell_navmeshes(S.GD, S.GD.from_key(key))


def _nav_neighbour(key, dx, dy):
    """The cell next to an exterior cell (a key), or None."""
    where = S._nav_where(key)
    if not where:
        return None
    w, x, y = where
    if w.startswith('+C'):
        x0, y0, x1, y1 = S.own_world_info(w)['bounds']
        return '%s|%d,%d' % (w, x + dx, y + dy) if x0 <= x + dx <= x1 and y0 <= y + dy <= y1 else None
    c = S.GD.grid(S.GD.from_key(w)).get((x + dx, y + dy))
    return S.GD.key(c) if c is not None else None


def _nav_seams(key, batch):
    """Outside: {side: border edges} of the neighbouring cells' navmeshes that aren't being made now (an edited or
    generated one waiting for Save, else the game's), the edges facing this cell that are open or join this cell's
    own game navmeshes: navgen lays this cell's border on their points."""
    where = S._nav_where(key)
    if not where:
        return None
    size = S.GD.CELL_SIZE
    own = set(f for f, _i, _r in S._nav_game(key))
    seams = {}
    for side, (dx, dy) in enumerate(navgame.SIDES):
        nk = S._nav_neighbour(key, dx, dy)
        if nk is None or nk in batch:
            continue
        w, nx, ny = S._nav_where(nk)
        e = navjob.nav_entry(nk)            # (the edits' own, else the world navmesh job's)
        if e:
            lst = [(e['nvnm'], None)]
        else:
            lst = []
            for _f, i, r in S._nav_game(nk):
                try:
                    d = navgame.decode_global(S.GD, i, r)
                except (ValueError, struct.error, KeyError):
                    continue
                lst.append((d, lambda t, k, d=d: d['links'][t[3 + k]][1] in own))
        edges = []
        for d, usable in lst:
            edges += navgame.seam_edges(d, nx * size, ny * size, size, side ^ 1, usable)
        if edges:
            seams[side] = edges
    return seams


def _nav_stands(world, cx, cy):
    """Outside: where the cell's people and furniture stand [(x, y, z)]: floor navgen keeps however small (a hut's
    room behind a narrow doorway)."""
    out = []
    for c in S.world_cells(world, [(cx, cy)]):
        for t in c.get('things', []):
            if t.get('actor') or t.get('type') in ('ACHR', 'NPC_', 'FURN'):
                out.append(tuple(t['p'][:3]))
    return out


def _nav_doors_out(doors):
    """Doors [(x, y, z, key)] as navgen takes them: with the point each lets people out at, when it has one."""
    return [(x, y, z, 0, S._door_arrival(k)) for x, y, z, k in doors]


def _nav_one(key, batch=()):
    """One cell's generated navmesh: (nm, stats, door keys in its door order, the game's navmeshes it replaces)."""
    t0 = time.time()
    where = S._nav_where(key)
    if where:
        tris, doors, water, area, ground = S._nav_input_out(*where, ground=True)
        nm, stats = navgen.generate(tris, S._nav_doors_out(doors), area=area, water=water, ground=ground,
                                    seams=S._nav_seams(key, set(batch)), stands=_nav_stands(*where))
    else:
        tris, doors = S._nav_input(key)
        nm, stats = navgen.generate(tris, S._nav_doors_out(doors), water=S._nav_water_inside(key))
    stats['seconds'] = round(time.time() - t0, 1)
    if nm is None:
        return None, stats, [], []
    order = [doors[n][3] for n in stats.pop('door_of')]        # (which door each door triangle is)
    return nm, stats, order, [S.GD.key(f) for f, _i, _r in S._nav_game(key)]


def _nav_views(key, e):
    """A cell's navmesh edit as the page draws it: the main navmesh, then each separate piece (the CK's Move Selection
    To Separate NavMesh), in that order: the page numbers triangles and points across them so."""
    out = [S._nav_view(key, e['nvnm'], e)]
    for j, x in enumerate(e.get('extra') or []):
        v = S._nav_view(key, x['nvnm'], e)
        v['key'], v['piece'] = '~%s#%d' % (key, j + 1), j + 1
        out.append(v)
    return out


def _nav_piece(e, tris, pts):
    """Which piece of a navmesh edit the picked triangles (and points) are in, by the page's numbering across pieces:
    (piece index (0 the main one), triangles and points of that piece). Picks in two pieces are refused."""
    pieces = [e] + list(e.get('extra') or [])
    toff = voff = 0
    spans = []
    for x in pieces:
        nm = x['nvnm']
        spans.append((toff, toff + len(nm['tris']), voff, voff + len(nm['verts'])))
        toff += len(nm['tris'])
        voff += len(nm['verts'])
    hit = set()
    for t in tris:
        hit |= {n for n, (a, b, _c, _d) in enumerate(spans) if a <= t < b}
    for v in pts:
        hit |= {n for n, (_a, _b, c, d) in enumerate(spans) if c <= v < d}
    if len(hit) > 1:
        raise ValueError('The picked triangles are in %d separate navmeshes: pick in one at a time.' % len(hit))
    n = hit.pop() if hit else 0
    a, b, c, d = spans[n]
    return n, [t - a for t in tris if a <= t < b], [v - c for v in pts if c <= v < d]


def _nav_view(key, nm, entry=None):
    entry = entry or {}
    return {'key': '~' + key, 'cell': key, 'plugin': entry.get('how', 'generated'), 'verts': [c for v in nm['verts'] for c in v],
            'tris': [[t[0], t[1], t[2], t[6], t[7]] for t in nm['tris']], 'doors': [d[0] for d in nm['doors']],
            'links': len(nm.get('links', [])), 'cover': len(nm.get('cover', [])), 'replaces': len(entry.get('replace', []))}


NAV_PREVIEW = {}            # {'token', 'keys', 'made', 'after'}: the last preview of cells with the game's navmesh,
                            # kept for the yes that replaces them (made again when anything changed since); token
                            # before, after once the cells without the game's were kept (the yes takes that step back)


def _ed_token():
    return (len(S.ED.undo), len(S.ED.redo), id(S.ED.undo[-1]) if S.ED.undo else 0)


def navmesh_generate(body):
    """Generate a navmesh for a cell (navgen.py), outside for the 3 x 3 cells round it ('around'). Cells without one
    keep theirs as edits (one Undo for all, written at Save, joined to each other and to the navmeshes round them).
    A cell with the game's own navmesh is shown as a preview first ('ask'); with {replace: true} it takes the game's
    place (navgame.py: the same form ID, the cell's other navmeshes sunk, the neighbours re-linked at Save)."""
    key = body['cell']
    keys = [key]
    where = S._nav_where(key)
    if where and body.get('around'):
        w, cx, cy = where
        keys = []
        for y in (cy - 1, cy, cy + 1):
            for x in (cx - 1, cx, cx + 1):
                if w.startswith('+C'):
                    x0, y0, x1, y1 = S.own_world_info(w)['bounds']
                    if x0 <= x <= x1 and y0 <= y <= y1:
                        keys.append('%s|%d,%d' % (w, x, y))
                else:
                    c = S.GD.grid(S.GD.from_key(w)).get((x, y))
                    if c is not None:
                        keys.append(S.GD.key(c))
    t0 = time.time()
    views, keep, previews, why = [], {}, 0, ''
    total = {'triangles': 0, 'doors': 0, 'doors_wanted': 0, 'water': 0, 'cover': 0}
    # (the cells getting a new navmesh now: their borders with each other are laid on the shared grid, those with a
    # cell that keeps the game's navmesh on the game's points; a cell only previewed is laid as if replaced)
    fresh = set(keys) if body.get('replace') else set(k for k in keys if not S._nav_game(k))
    reuse = {}
    if body.get('replace') and S.NAV_PREVIEW.get('keys') == keys and S.NAV_PREVIEW.get('after') == S._ed_token():
        # (the preview just shown, nothing changed since but the cells it kept without asking: that step is taken
        # back, this one has them all, laid against the replaced ones now)
        if S.NAV_PREVIEW['after'] != S.NAV_PREVIEW['token']:
            S.ED.do_undo()
        reuse = {m[0]: m for m in S.NAV_PREVIEW['made'] if m[4]}
    made = []
    for k in keys:
        if k in reuse:
            made.append(reuse[k])
            continue
        nm, stats, order, replace = S._nav_one(k, fresh if k in fresh else keys)
        if nm is None:
            why = why or stats.get('why', '')
            continue
        made.append((k, nm, stats, order, replace))
    asks = 0
    for k, nm, stats, order, replace in made:
        # (over the game's limit: cut into separate navmeshes of the cell, joined along the cuts at Save)
        main, main_doors, extra = navgame.cut(json.loads(json.dumps(nm)), order)
        entry = {'nvnm': main, 'doors': main_doors, 'replace': replace, 'how': 'generated'}
        if extra:
            entry['extra'] = [{'nvnm': p, 'doors': d} for p, d in extra]
            total['pieces'] = total.get('pieces', 0) + 1 + len(extra)
        views.extend(S._nav_views(k, entry))
        for f in ('triangles', 'doors', 'doors_wanted', 'water', 'cover'):
            total[f] += stats.get(f, 0) or 0
        if body.get('preview') or (replace and not body.get('replace')):
            previews += 1
            asks += bool(replace)
        else:
            keep['~' + k] = entry
    if not views:
        raise ValueError(why or 'Nothing walkable was found.')
    # (the time it took to make them, also when the yes reuses the preview)
    total.update(seconds=round(max(time.time() - t0, sum(m[2].get('seconds', 0) for m in made)), 1), cells=len(made),
                 previews=previews)
    out = {'navmeshes': views, 'navmesh': next((v for v in views if v['cell'] == key), views[0]), 'stats': total,
           'preview': not keep}
    if asks and not body.get('preview'):
        S.NAV_PREVIEW.update(token=S._ed_token(), keys=keys, made=made)
        out['ask'] = {'cells': asks, 'navmeshes': sum(len(m[4]) for m in made)}
        out['why'] = ("%d of these cells have the game's own navmesh." % asks if len(views) > 1
                      else "This cell has the game's own navmesh.")
    if keep:
        S.ED.apply('Generate navmesh' + (' (%d cells)' % len(keep) if len(keep) > 1 else ''), keep)
        out['edits'] = S.ED.summary()
    if asks and not body.get('preview'):
        S.NAV_PREVIEW['after'] = S._ed_token()
    return out


NAV_FLAGS = {'water': navmesh.TRI_WATER, 'preferred': navmesh.TRI_PREFERRED, 'nolarge': navmesh.TRI_NO_LARGE}


def _nav_take(key):
    """A cell's navmesh as an edit: the one waiting for Save, else the game's (all of the cell's navmeshes as one,
    replacing them at Save). A copy: what's changed goes in through ED.apply."""
    e = S.ED.nav.get('~' + key)
    if e:
        return json.loads(json.dumps(e))
    e = navjob.entry(key)               # (the world navmesh job's: edited, a copy goes into the edits and wins)
    if e:
        return json.loads(json.dumps(dict(e, how='edited')))
    game = S._nav_game(key)
    if not game:
        raise ValueError('This place has no navmesh yet: Generate navmesh first.')
    navs = [(f, navgame.decode_global(S.GD, i, r)) for f, i, r in game]
    nm, refs = navgame.merge(navs)
    return json.loads(json.dumps({'nvnm': nm, 'doors': [S.GD.key(r) if r else None for r in refs],
                                  'replace': [S.GD.key(f) for f, _i, _r in game], 'how': 'edited'}))


def nav_follow_ground(changes):
    """Ground about to change ({'#' + cell key: new land} among `changes`): each of those cells' navmeshes (the one
    waiting for Save, else the game's, taken over) has its points that stood on the old ground moved up or down with
    it, put into `changes` so they join the ground's Undo. Read before ED.apply (the old ground is the edits' now).
    Returns how many points moved."""
    moved = 0
    for k in [k for k in changes if k.startswith('#') and changes[k]]:
        key = k[1:]
        where = S._nav_where(key)
        if not where or '~' + key in changes or ('~' + key not in S.ED.nav and not S._nav_game(key)
                                                                     and not navjob.entry(key)):
            continue
        w, x, y = where
        try:
            old = (S.world_cells(w, [(x, y)], things=False)[0].get('land') or {}).get('h')
            e = S._nav_take(key)
        except (KeyError, ValueError, struct.error):
            continue
        if not old or len(old) != 1089:
            continue
        n = 0
        for piece in [e] + list(e.get('extra') or []):     # (its separate navmeshes follow the ground too)
            n += navgame.follow_ground(piece['nvnm'], old, changes[k]['h'], x * S.GD.CELL_SIZE, y * S.GD.CELL_SIZE)
        if n:
            changes['~' + key] = e
            moved += n
    return moved


def navmesh_edit(body):
    """A hand edit of a cell's navmesh ({cell, op, ...}), one Undo: op 'delete' {tris}; 'flag' {tris, flag: water |
    preferred | nolarge, on}; 'move' {verts: {index: [x, y, z]}}; 'door' {tris, on}; 'cover' {tris, on}; 'water'
    (every triangle from the cell's water height); the Creation Kit's keys: 'make' {points: 3} (A), 'merge' {points}
    (Q), 'swap' {tris: 2} (S), 'drop' {points} (F: onto what's under them); 'findcover' {tris or all} (cover worked out
    from what stands beside each open edge, as generation does), 'clearcover' {tris or all}; 'remove' (the cell's
    navmesh: an unsaved one dropped, the game's replaced by one sunk out of the way, as a takeover keeps the rest).
    A game navmesh edited the first time is taken over whole."""
    key, op = body['cell'], body['op']
    if op == 'remove':
        return S._nav_remove(key)
    e = S._nav_take(key)
    pi, tris, pts = S._nav_piece(e, sorted(set(int(t) for t in body.get('tris', []))), sorted(set(int(v) for v in body.get('points', []))))
    x = e if pi == 0 else e['extra'][pi - 1]          # (the piece the picks are in: its navmesh and door keys)
    nm = x['nvnm']
    tris = sorted(set(t for t in tris if 0 <= t < len(nm['tris'])))
    pts = sorted(set(v for v in pts if 0 <= v < len(nm['verts'])))
    if op == 'separate':
        if not tris:
            raise ValueError('Pick the triangles to move into a navmesh of their own first.')
        if len(tris) >= len(nm['tris']):
            raise ValueError('That is the whole navmesh already: pick only part of it.')
        piece, piece_doors, x['doors'] = navgame.split(nm, x['doors'], tris)
        e.setdefault('extra', []).append({'nvnm': piece, 'doors': piece_doors})
        e['finalized'] = False
        label = 'Navmesh: %d triangle%s moved to a navmesh of %s own' % (len(tris), '' if len(tris) == 1 else 's', 'its' if len(tris) == 1 else 'their')
        S.ED.apply(label, {'~' + key: e})
        views = S._nav_views(key, e)
        return {'navmesh': views[0], 'navmeshes': views, 'edits': S.ED.summary(), 'label': label}
    if op in ('findcover', 'clearcover') and not tris:
        tris = list(range(len(nm['tris'])))
    if op in ('delete', 'flag', 'door', 'cover') and not tris:
        raise ValueError('Pick triangles first.')
    n = len(tris)
    what = '%d triangle%s' % (n, '' if n == 1 else 's')
    if op == 'delete':
        if n >= len(nm['tris']):
            if pi == 0:
                raise ValueError('A navmesh needs at least one triangle.')
            e['extra'].pop(pi - 1)          # (a separate piece taken away whole)
            S.ED.apply('Navmesh: a separate navmesh taken away', {'~' + key: e})
            views = S._nav_views(key, e)
            return {'navmesh': views[0], 'navmeshes': views, 'edits': S.ED.summary(), 'label': 'Navmesh: a separate navmesh taken away'}
        x['doors'] = navgame.delete(nm, x['doors'], tris)
        label = 'Navmesh: delete ' + what
    elif op == 'flag':
        bit = S.NAV_FLAGS[body['flag']]
        navgame.set_flag(nm, tris, bit, bool(body.get('on', True)))
        label = 'Navmesh: %s %s %s' % (what, 'marked' if body.get('on', True) else 'unmarked',
                                       {'water': 'water', 'preferred': 'preferred', 'nolarge': 'no large creatures'}[body['flag']])
    elif op == 'move':
        verts = {int(i): p for i, p in body.get('verts', {}).items() if 0 <= int(i) < len(nm['verts'])}
        if not verts:
            raise ValueError('Pick a point first.')
        navgame.move(nm, verts)
        label = 'Navmesh: move %d point%s' % (len(verts), '' if len(verts) == 1 else 's')
    elif op == 'door':
        where = S._nav_where(key)
        doors = S._nav_input_out(*where)[1] if where else S._nav_input(key)[1]
        x['doors'] = navgame.mark_doors(nm, x['doors'], tris, bool(body.get('on', True)), doors)
        label = 'Navmesh: %s door triangle%s' % (('mark %d' if body.get('on', True) else 'unmark %d') % n, '' if n == 1 else 's')
    elif op == 'cover':
        navgame.mark_cover(nm, tris, bool(body.get('on', True)))
        label = 'Navmesh: cover %s %s' % ('on' if body.get('on', True) else 'off', what)
    elif op == 'water':
        where = S._nav_where(key)
        level = (outside.water_of(S.GD, S.GD.from_key(where[0]), S.GD.from_key(key)) if where and not where[0].startswith('+C')
                 else (S.own_world_info(where[0]).get('water') if where else S._nav_water_inside(key)))
        if level is None:
            raise ValueError('This place has no water.')
        n = navgame.water(nm, level)
        label = 'Navmesh: water from the water height (%d triangles)' % n
    elif op == 'make':
        if len(pts) != 3:
            raise ValueError('Pick three points (V, then click each; Shift+click adds).')
        navgame.make(nm, pts)
        label = 'Navmesh: new triangle'
    elif op == 'merge':
        x['doors'], flat = navgame.merge_points(nm, x["doors"], pts)
        label = 'Navmesh: merge %d points' % len(pts) + (' (%d triangle%s gone)' % (flat, '' if flat == 1 else 's') if flat else '')
    elif op == 'swap':
        navgame.swap(nm, tris)
        label = 'Navmesh: swap an edge'
    elif op == 'drop':
        if not pts:
            raise ValueError('Pick points first (V).')
        grid, _area = S._nav_grid(key, [nm['verts'][v] for v in pts])

        def floor_at(x, y, z):
            zs = grid.floor.get(grid.col(x, y))
            if not zs:
                return None
            below = [h for h in zs if h <= z + 40]
            return max(below) if below else min(zs, key=lambda h: abs(h - z))
        n = navgame.drop(nm, pts, floor_at)
        label = 'Navmesh: drop %d point%s to the ground' % (n, '' if n == 1 else 's')
    elif op in ('findcover', 'clearcover'):
        for i in tris:
            nm['tris'][i][7] &= ~(0x0FFF | navgame.COVER_MARK)
        if op == 'findcover':
            grid, area = S._nav_grid(key, [nm['verts'][v] for i in tris for v in nm['tris'][i][:3]])
            navgen._cover(nm['verts'], [nm['tris'][i] for i in tris], grid, area)
            navgame.lay(nm)
        navgame.navmesh_cover_list(nm)
        n = sum(1 for i in tris if nm['tris'][i][7] & 0x0FFF)
        label = ('Navmesh: find cover (%d triangle%s with cover)' % (n, '' if n == 1 else 's') if op == 'findcover'
                 else 'Navmesh: clear cover from %s' % what if len(tris) < len(nm['tris']) else 'Navmesh: clear all cover')
    else:
        raise ValueError('Unknown navmesh edit: %s' % op)
    e['finalized'] = False                  # (changed by hand since: Finalize again, or Save does it)
    S.ED.apply(label, {'~' + key: e})
    views = S._nav_views(key, e)
    return {'navmesh': views[0], 'navmeshes': views, 'edits': S.ED.summary(), 'label': label}


def _door_tel(key):
    """A door's teleport {door, p} as the edits have it (a link made or cut here), else the load order's XTEL; None."""
    st = S.ED.get(key)
    if st is not None and 'tel' in st:
        return st['tel']
    if str(key).startswith('+'):
        return None
    fid = S.GD.from_key(key)
    if fid not in S.GD.forms:
        return None
    i, rec = S.GD.forms[fid]
    x = S.GD.plugins[i].fields(rec).get('XTEL')
    if not x or len(x) < 28:
        return None
    other = S.GD.to_global(i, struct.unpack_from('<I', x)[0])
    return {'door': S.GD.key(other), 'p': list(struct.unpack_from('<6f', x, 4))} if other in S.GD.forms else None


def _door_arrival(key):
    """Where someone coming through a door arrives in its own cell: the point in its partner's teleport (the CK's
    teleport marker for the door), or None when it has no partner that leads back to it."""
    t = S._door_tel(key)
    back = S._door_tel(t['door']) if t and t.get('door') else None
    return back['p'][:3] if back and back.get('door') == key and back.get('p') else None


def navmesh_finalize(body):
    """NavMesh › Finalize cell navmeshes (POST /api/navmesh/finalize {cell}; the CK's Finalize Cell NavMeshes): each
    door that leads somewhere is tied to the triangle under its teleport marker (where its partner brings people here;
    the door itself when it has none): the one it has when still within navgen.DOOR_REACH and 150 up or down, else the
    nearest such. Door triangles of doors gone are let go; doors whose marker has no navmesh by it are listed, as the
    CK warns ("teleport marker ... is not sitting on a navmesh"). One Undo, and only when something changes. Measured
    over 224 game interiors (385 doors): 220 left exactly as the game has them, 1 door listed; the 4 changed have
    doors the game's navmesh has no door triangle for (AbandonedPrison01 none at all). Links to the navmeshes round it
    are made at Save, as ever."""
    key = body['cell']
    e = S._nav_take(key)
    pieces = [e] + list(e.get('extra') or [])        # (a door may be tied to any of the cell's navmeshes)
    where = S._nav_where(key)
    doors = S._nav_input_out(*where)[1] if where else S._nav_input(key)[1]
    before = sorted((pi, d[0], k or '') for pi, x in enumerate(pieces) for d, k in zip(x['nvnm']['doors'], x['doors']))
    have = {k: (pi, d[0]) for pi, x in enumerate(pieces) for d, k in zip(x['nvnm']['doors'], x['doors']) if k}
    want, missing = {}, []
    for x, y, z, dk in doors:
        # (the triangle under the door's teleport marker, where people come out here, as the CK picks it; a door with
        # no partner leading back: where it stands)
        at = S._door_arrival(dk)
        if at:
            x, y, z = at
        # (a door already tied to a triangle still within reach keeps it: the game's own picks aren't always the
        # nearest, and a game navmesh that's right must stay the game's)
        t0 = have.get(dk)
        if t0 is not None and 0 <= t0[1] < len(pieces[t0[0]]['nvnm']['tris']) and t0 not in want \
                and not pieces[t0[0]]['nvnm']['tris'][t0[1]][6] & navmesh.TRI_DELETED:
            nm0 = pieces[t0[0]]['nvnm']
            c = navgame.tri_centre(nm0, t0[1])
            off, h = navgen._tri_off(x, y, *(nm0['verts'][v] for v in nm0['tris'][t0[1]][:3]))
            # (or the marker stands on it: open ground's big triangles have their centres far off)
            if (math.hypot(c[0] - x, c[1] - y) < navgen.DOOR_REACH and abs(c[2] - z) < 150) or (off == 0 and abs(h - z) < 150):
                want[t0] = dk
                continue
        best, bd = None, None
        for pi, e_ in enumerate(pieces):
            nm = e_['nvnm']
            i = navgen.door_triangle(nm['verts'], nm['tris'], (x, y, z), {t for q, t in want if q == pi})
            if i is not None:
                off, h = navgen._tri_off(x, y, *(nm['verts'][v] for v in nm['tris'][i][:3]))
                if best is None or off + abs(h - z) * 0.5 < bd:
                    best, bd = (pi, i), off + abs(h - z) * 0.5
        if best is None:
            missing.append({'key': dk, 'name': S._rec_name(S._base_fid(S._ref_state(dk).get('base'))) if str(dk).startswith('+') else
                            (S.GD.edid(S.GD.from_key(dk)) or dk), 'at': [round(x, 1), round(y, 1), round(z, 1)]})
        else:
            want[best] = dk
    after = sorted((pi, i, k) for (pi, i), k in want.items())
    out = {'doors': len(want), 'missing': missing, 'changed': after != before}
    if after != before:
        for pi, x in enumerate(pieces):
            nm = x['nvnm']
            x['doors'] = navgame.mark_doors(nm, x['doors'], [d[0] for d in nm['doors']], False, doors)
            for (wpi, i), dk in sorted(want.items()):
                if wpi == pi:
                    x['doors'] = navgame.mark_doors(nm, x['doors'], [i], True, [d for d in doors if d[3] == dk])
        e['finalized'] = True
        S.ED.apply('Finalize navmesh (%d door%s)' % (len(want), '' if len(want) == 1 else 's'), {'~' + key: e})
        views = S._nav_views(key, e)
        out.update(navmesh=views[0], navmeshes=views, edits=S.ED.summary())
    return out


def _nav_grid(key, pts, pad=200.0):
    """navgen's grid of what's solid round the points [(x, y, z)] of a cell (its things inside; outside its ground
    and the things standing in it), for Drop to ground and Find cover. Returns (grid, the cell's square outside)."""
    where = S._nav_where(key)
    if where:
        got = S._nav_input_out(*where)
        tris, cs, area = got[0], navgen.CS_OUT, got[3]
    else:
        tris, cs, area = S._nav_input(key)[0], navgen.CS, None
    xs, ys = [p[0] for p in pts] or [0.0], [p[1] for p in pts] or [0.0]
    x0, y0 = math.floor((min(xs) - pad) / cs) * cs, math.floor((min(ys) - pad) / cs) * cs
    grid = navgen.Grid(x0, y0, int((max(xs) + pad - x0) / cs) + 2, int((max(ys) + pad - y0) / cs) + 2, cs)
    grid.clip = True
    navgen._raster(grid, tris)
    return grid, area


def _nav_remove(key):
    """NavMesh › Remove cell navmeshes (the CK's): an unsaved navmesh dropped; the game's ones replaced by one
    triangle sunk 30,000 under the cell with no links or doors (deleting a navmesh breaks what points at it; doors are
    pointed at it at Save, as at every takeover). One Undo."""
    game = S._nav_game(key)
    if not game and not navjob.entry(key):     # (a world navmesh job's cell is replaced by a sunk one, as the game's)
        if '~' + key not in S.ED.nav:
            raise ValueError('This place has no navmesh.')
        S.ED.apply('Navmesh: removed', {'~' + key: None})
        return {'navmesh': None, 'edits': S.ED.summary(), 'label': 'Navmesh: removed'}
    e = S._nav_take(key)
    c = navgame.centre(e['nvnm'])
    e['nvnm'] = json.loads(json.dumps(navgame.sunk(e['nvnm'], (c[0], c[1]))))
    e['doors'], e['how'], e['extra'] = [], 'removed', []
    S.ED.apply('Navmesh: removed', {'~' + key: e})
    return {'navmesh': S._nav_view(key, e['nvnm'], e), 'edits': S.ED.summary(), 'label': 'Navmesh: removed'}


# ---------- Check navmesh (CK parity, 3 Dec 2026: the Creation Kit's Navmesh › Check Navmeshes) ----------
# What would make people walk wrong or the game complain: triangles with no area or pointing at vertices or neighbours
# that aren't there, neighbours that don't point back, edge links and door triangles that lead nowhere, small islands
# with no way on or off, corners on top of each other. Read only.

def _nav_decoded(cell_key):
    """[(navmesh key, plugin, decoded NVNM)] of a cell: the unsaved one if there is one, else each of the game's."""
    made = navjob.nav_entry(cell_key)
    if made:
        return [('~' + cell_key, made.get('how', 'generated'), made['nvnm'])] +             [('~%s#%d' % (cell_key, j + 1), 'separate', x['nvnm']) for j, x in enumerate(made.get('extra') or [])]
    if cell_key.startswith('+C'):
        return []
    cell = S.GD.from_key(cell_key)
    out = []
    for fid, (i, rec) in sorted(S.GD.cell_refs.get(cell, {}).items()):
        if rec.tag != 'NAVM' or rec.flags & tes4.DELETED:
            continue
        nv = next((b for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)) if t == 'NVNM'), None)
        try:
            out.append((S.GD.key(fid), S.fname(i), navmesh.decode(nv))) if nv else None
        except (ValueError, struct.error):
            out.append((S.GD.key(fid), S.fname(i), None))
    return out


def navmesh_check(cell_key):
    """{navmeshes, triangles, problems: [{navmesh, kind, text, at: [x, y, z], tris: [i…]}]} for a cell (GET
    /api/navmesh/check?cell=). Kinds: broken, flat, oneway, link, door, island, stacked."""
    probs, ntris, nmeshes = [], 0, 0
    for key, plugin, nm in _nav_decoded(cell_key):
        nmeshes += 1
        if nm is None:
            probs.append({'navmesh': key, 'kind': 'broken', 'text': 'Its data can’t be read (%s)' % plugin, 'at': None, 'tris': []})
            continue
        V, T = nm['verts'], nm['tris']
        ntris += len(T)

        def mid(ti):
            t = T[ti]
            ps = [V[t[k]] for k in range(3) if 0 <= t[k] < len(V)]
            return [round(sum(p[a] for p in ps) / len(ps), 1) for a in range(3)] if ps else None

        def add(kind, text, tris):
            probs.append({'navmesh': key, 'kind': kind, 'text': text, 'at': mid(tris[0]) if tris else None, 'tris': tris[:50]})

        bad, flat, oneway, badlink = [], [], [], []
        for ti, t in enumerate(T):
            if t[6] & navmesh.TRI_DELETED:
                continue
            if not all(0 <= t[k] < len(V) for k in range(3)) or any(t[3 + k] >= len(T) and not t[6] & navmesh.TRI_EDGE_LINK[k] for k in range(3)):
                bad.append(ti)
                continue
            a, b, c = (V[t[k]] for k in range(3))
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            area = 0.5 * ((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2) ** 0.5
            if area < 1.0 or len({t[0], t[1], t[2]}) < 3:
                flat.append(ti)
            for k in range(3):
                n = t[3 + k]
                if t[6] & navmesh.TRI_EDGE_LINK[k]:
                    if not 0 <= n < len(nm['links']):
                        badlink.append(ti)
                elif 0 <= n < len(T) and ti not in T[n][3:6]:
                    oneway.append(ti)
        if bad:
            add('broken', ('1 triangle points' if len(bad) == 1 else '%d triangles point' % len(bad)) + ' at corners or neighbours that aren’t there', bad)
        if flat:
            add('flat', '%d triangle%s with no area (all three corners in a line or on one spot)' % (len(flat), '' if len(flat) == 1 else 's'), flat)
        if oneway:
            add('oneway', ('1 triangle names a neighbour that doesn’t name it back' if len(oneway) == 1 else '%d triangles name a neighbour that doesn’t name them back' % len(oneway)), oneway)
        if badlink:
            add('link', '%d edge%s marked as joined to another navmesh with no link to follow' % (len(badlink), '' if len(badlink) == 1 else 's'), badlink)
        for lk in nm['links']:
            other = lk[1]
            if key.startswith('~'):
                continue                    # (an unsaved one's links are made at Save)
            i0 = S.GD.forms[S.GD.from_key(key)][0]
            g = S.GD.to_global(i0, other) if other else 0
            if g and g not in S.GD.forms:
                add('link', 'An edge link leads to a navmesh that isn’t loaded (%08X)' % other, [lk[2]] if 0 <= lk[2] < len(T) else [])
        for d in nm['doors']:
            ti, _crc, ref = d
            if key.startswith('~'):
                ok = bool(ref)
            else:
                i0 = S.GD.forms[S.GD.from_key(key)][0]
                ok = ref and S.GD.to_global(i0, ref) in S.GD.forms
            if not ok:
                add('door', 'A door triangle names a door that isn’t there', [ti] if 0 <= ti < len(T) else [])
        # (islands: pieces joined to nothing else, with no door, link or a size to matter)
        seen, doors = set(), {d[0] for d in nm['doors']}
        for start in range(len(T)):
            if start in seen or T[start][6] & navmesh.TRI_DELETED:
                continue
            comp, stack, outlet = [], [start], False
            seen.add(start)
            while stack:
                ti = stack.pop()
                comp.append(ti)
                t = T[ti]
                if ti in doors or t[6] & (navmesh.TRI_EDGE_LINK[0] | navmesh.TRI_EDGE_LINK[1] | navmesh.TRI_EDGE_LINK[2]):
                    outlet = True
                for k in range(3):
                    n = t[3 + k]
                    if not t[6] & navmesh.TRI_EDGE_LINK[k] and 0 <= n < len(T) and n not in seen:
                        seen.add(n)
                        stack.append(n)
            if len(comp) < len(T) and len(comp) <= 6 and not outlet:
                add('island', 'A piece of %d triangle%s joined to nothing: anyone standing there is stuck' % (len(comp), '' if len(comp) == 1 else 's'), comp)
        # (vertices on top of each other: two corners where one should be, so the triangles there don't join)
        grid, stacked = {}, []
        for vi, v in enumerate(V):
            cell = (round(v[0] / 2), round(v[1] / 2), round(v[2] / 2))
            if cell in grid and sum((v[a] - V[grid[cell]][a]) ** 2 for a in range(3)) < 1.0:
                stacked.append(vi)
            else:
                grid[cell] = vi
        if stacked:
            tris = [ti for ti, t in enumerate(T) if any(t[k] in set(stacked) for k in range(3))]
            add('stacked', ('1 corner is' if len(stacked) == 1 else '%d corners are' % len(stacked)) + ' on top of another, so the triangles there aren’t joined', tris or [])
        # (edges along an outside cell's border left open aren't judged: the game's own leave them open in 45 of 47
        # cells sampled, at cliffs, water and where the next cell has no navmesh)
    return {'navmeshes': nmeshes, 'triangles': ntris, 'problems': probs}

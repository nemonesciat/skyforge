"""Navmeshes of the game's own cells: taking them over, editing them by hand, and joining them to their neighbours.

What the game's navmeshes do (measured over Skyrim.esm's 15,966 and its NAVI's 15,462 NVMI, 28 Nov 2026):
- Edge links are one to one: a flagged edge of A names a link [type, B, triangle], and that triangle of B has a
  flagged edge naming A and the first triangle back (194,814 of them; the rest point at Update.esm's overrides).
  Every link entry is used by an edge. Type 0 joins navmeshes along a shared edge; types 1 and 2 (2,027 each) come in
  pairs and stay inside one cell (ledges).
- Half of Tamriel's cells (3,244 of 6,209) hold more than one navmesh, as do 182 of 589 interiors.
- A load door's reference names its side's navmesh and its door triangle (XNDP: navmesh, triangle u16, 2 unused).
- NVMI: navmesh, a flags word (32 when an island section follows), the centre (the mean of its vertices: 2,999 of
  3,000), a float, two lists of navmeshes (merged, preferred: together exactly the navmeshes its links name),
  the doors (CRC, reference), island (u8, then bounds, triangles, vertices when set), magic, world, cell or grid.
- Water triangles lie on the river or lake bed and are flagged 0x0200 (median 708 units under the surface, 95% more
  than 40 under); dry triangles under the surface are rare.
- Cover: a triangle's u16 holds 6 bits an edge for edges 0-1 (bits 0-5) and 1-2 (bits 6-11): a height 2..15, then
  two side bits; bit 14 is set on most cover triangles; the cover list is the sorted triangles with any cover.
  Cover lies on open edges (99%).

How Skyforge takes a cell's navmesh over: one navmesh for the cell, written with the form ID of the cell's first
game navmesh (an override), the cell's other game navmeshes kept but sunk (one triangle 30,000 under the cell, no
links: deleting a navmesh breaks whatever still points at it, the reason the Health panel flags deleted ones), the
neighbouring cells' game navmeshes overridden with only their links into this cell re-pointed (their triangles,
and so every other link into them, stay as they are), and the doors' XNDP re-pointed to the new door triangles.
The generated border takes the neighbour's border points exactly (navgen seams), so links stay one to one.

Links inside an edited navmesh are kept as [type, '', triangle] ('' = itself); links to other navmeshes are worked
out again at Save from where the borders lie.
"""
import json
import math

import navmesh

SUNK_Z = -30000.0
COVER_EDGE = (0x003F, 0x0FC0)      # (edge 0-1, edge 1-2)
COVER_MARK = 0x4000
ON_LINE = 4.0                      # (the game's border points stand up to ~3 units off the cell's edge)
WATER_DEPTH = 0.0                  # a triangle whose highest point is this far under the water's surface is water
                                   # (the game's, 400 Tamriel cells: 68% at 0-10 under, 91% past 10; by the middle
                                   # only 9% at 0-10, 48% at 20)


def decode_global(gd, i, rec):
    """A navmesh record of file i, decoded, with its form IDs (links, doors, world, cell) made global."""
    nv = gd.plugins[i].fields(rec)['NVNM']
    d = navmesh.decode(nv)
    g = lambda f: gd.to_global(i, f) if f else 0
    d['links'] = [[t, g(f), tri] for t, f, tri in d['links']]
    d['doors'] = [[tri, crc, g(ref)] for tri, crc, ref in d['doors']]
    if d['world']:
        d['world'] = g(d['world'])
    else:
        d['cell'] = g(d['cell'])
    return d


def cell_navmeshes(gd, cell):
    """[(form ID, file index, record)] of a cell's navmeshes (each one's winning version, deleted ones left out),
    in form ID order."""
    out = []
    for fid, (i, rec) in sorted(gd.cell_refs.get(cell, {}).items()):
        if rec.tag == 'NAVM' and not rec.flags & 0x20:
            out.append((fid, i, rec))
    return out


def merge(navs):
    """navs: [(form ID, decoded with global form IDs)] of one cell -> one navmesh: their triangles side by side,
    joins between them made plain edges, ledge links (types 1, 2) between them kept as links to itself, links out of
    the cell dropped (worked out again at Save). Returns (nm, door refs in nm's door order)."""
    voff, toff, base = {}, {}, (0, 0)
    for fid, d in navs:
        voff[fid], toff[fid] = base
        base = (base[0] + len(d['verts']), base[1] + len(d['tris']))
    nm = {'version': navmesh.VERSION, 'magic': navmesh.MAGIC, 'world': navs[0][1]['world'],
          'cell': navs[0][1]['cell'], 'grid': navs[0][1]['grid'], 'verts': [], 'tris': [], 'links': [], 'doors': [],
          'cover': []}
    refs = []
    for fid, d in navs:
        vo, to = voff[fid], toff[fid]
        nm['verts'] += [tuple(v) for v in d['verts']]
        for t in d['tris']:
            t = list(t)
            for k in range(3):
                t[k] += vo
                e = t[3 + k]
                if t[6] & (1 << k):
                    typ, other, tri = d['links'][e]
                    if other in toff and typ == 0:
                        t[3 + k] = toff[other] + tri
                        t[6] &= ~(1 << k)
                    elif other in toff:
                        nm['links'].append([typ, '', toff[other] + tri])
                        t[3 + k] = len(nm['links']) - 1
                    else:
                        t[3 + k] = -1
                        t[6] &= ~(1 << k)
                elif e >= 0:
                    t[3 + k] = e + to
            nm['tris'].append(t)
        for tri, crc, ref in d['doors']:
            nm['doors'].append([tri + to, crc, 0])
            refs.append(ref)
        nm['cover'] += [c + to for c in d['cover']]
    navmesh_cover_list(nm)
    lay(nm)
    return nm, refs


def lay(nm):
    import navgen
    if nm['verts']:
        navgen.lay_grid(nm)
    return nm


def navmesh_cover_list(nm):
    nm['cover'] = [i for i, t in enumerate(nm['tris']) if t[7] & 0x0FFF]


def centre(nm):
    """NVMI's centre: the mean of the vertices, as the game's are."""
    v = nm['verts']
    return [sum(p[k] for p in v) / len(v) for k in range(3)] if v else [0.0, 0.0, 0.0]


def sunk(d, at):
    """A navmesh kept but out of the way: one triangle 30,000 under `at` (x, y), no links, doors or cover."""
    x, y = at
    nm = {'version': d['version'], 'magic': d['magic'], 'world': d['world'], 'cell': d['cell'], 'grid': d['grid'],
          'verts': [(x, y, SUNK_Z), (x + 16, y, SUNK_Z), (x, y + 16, SUNK_Z)],
          'tris': [[0, 1, 2, -1, -1, -1, 0x0800, 0]], 'links': [], 'doors': [], 'cover': []}
    return lay(nm)


# ---------- hand edits (each one Undo on the server) ----------

def delete(nm, doors, tris):
    """Take triangles out (and vertices nothing uses any more); every index in the navmesh follows. doors: the door
    keys in nm's door order (changed alike)."""
    gone = set(tris)
    tmap, keep = {}, []
    for i, t in enumerate(nm['tris']):
        if i not in gone:
            tmap[i] = len(keep)
            keep.append(list(t))
    used = sorted(set(v for t in keep for v in t[:3]))
    vmap = {v: n for n, v in enumerate(used)}
    links, lmap = [], {}
    for n, (typ, other, tri) in enumerate(nm['links']):
        if other == '' and tri not in tmap:
            continue
        lmap[n] = len(links)
        links.append([typ, other, tmap[tri] if other == '' else tri])
    for t in keep:
        for k in range(3):
            t[k] = vmap[t[k]]
            e = t[3 + k]
            if t[6] & (1 << k):
                if e in lmap:
                    t[3 + k] = lmap[e]
                else:
                    t[3 + k] = -1
                    t[6] &= ~(1 << k)
            elif e >= 0:
                t[3 + k] = tmap.get(e, -1)
    nd, nk = [], []
    for (tri, crc, ref), key in zip(nm['doors'], doors):
        if tri in tmap:
            nd.append([tmap[tri], crc, ref])
            nk.append(key)
    nm['verts'] = [nm['verts'][v] for v in used]
    nm['tris'], nm['links'], nm['doors'] = keep, links, nd
    navmesh_cover_list(nm)
    lay(nm)
    return nk


def split(nm, doors, tris):
    """The CK's Move Selection To Separate NavMesh: the triangles tris taken out into a navmesh of their own, returned
    with its door keys as (piece, piece door keys); nm keeps the rest in place and the rest's door keys are returned
    third. Edges between the two are left open here (Save joins them, as it joins navmeshes of neighbouring cells)."""
    sel = set(tris)
    piece = json.loads(json.dumps(nm))
    piece_doors = delete(piece, list(doors), [i for i in range(len(nm['tris'])) if i not in sel])
    rest_doors = delete(nm, list(doors), sorted(sel))
    return piece, piece_doors, rest_doors


PIECE_MOST = 30000      # (triangles in one navmesh: the game counts them in 16 bits, 32,767 at most)


def cut(nm, doors, most=None):
    """A navmesh too big for the game cut into as few navmeshes as hold it, in strips across its longest side (each
    triangle by its middle): (the first, its door keys, [(piece, piece door keys)] for the rest). Each is what split()
    would leave, so Save joins them along the cuts as it joins any separate navmesh (join_pieces)."""
    most = most or PIECE_MOST
    n = len(nm['tris'])
    if n <= most:
        return nm, list(doors), []
    k = -(-n // most)
    v = nm['verts']
    mid = [[sum(v[t[i]][a] for i in range(3)) / 3 for a in (0, 1)] for t in nm['tris']]
    xs, ys = [m[0] for m in mid], [m[1] for m in mid]
    axis = 0 if max(xs) - min(xs) >= max(ys) - min(ys) else 1
    order = sorted(range(n), key=lambda i: mid[i][axis])
    size = -(-n // k)
    groups = [set(order[g * size:(g + 1) * size]) for g in range(k)]
    out = []
    for g in groups:
        piece = json.loads(json.dumps(nm))
        keys = delete(piece, list(doors), [i for i in range(n) if i not in g])
        out.append((piece, keys))
    return out[0][0], out[0][1], out[1:]


def join_pieces(navs):
    """Navmeshes of one cell joined where an open edge of one has the same two ends as an open edge of another (the
    cut a Move Selection To Separate NavMesh leaves): a link each way, as join() links neighbouring cells'. navs:
    [(form ID, nm)]. Returns {form ID: {joined form IDs}}."""
    key = lambda p: (round(p[0]), round(p[1]), round(p[2] / 4))
    ends = {}
    for fid, nm in navs:
        for (u, v), (ti, k) in _open_edges(nm).items():
            ends.setdefault((key(nm['verts'][u]), key(nm['verts'][v])), []).append((fid, nm, ti, k))
    joined = {}
    for (a, b), mine in ends.items():
        theirs = ends.get((b, a)) or []
        for fid, nm, ti, k in mine:
            if nm['tris'][ti][6] & (1 << k):
                continue
            for ofid, onm, oti, ok in theirs:
                if ofid == fid or onm['tris'][oti][6] & (1 << ok):
                    continue
                for f, n, t, e, of, ot in ((fid, nm, ti, k, ofid, oti), (ofid, onm, oti, ok, fid, ti)):
                    n['links'].append([0, of, ot])
                    n['tris'][t][3 + e] = len(n['links']) - 1
                    n['tris'][t][6] |= 1 << e
                    joined.setdefault(f, set()).add(of)
                break
    return joined


def set_flag(nm, tris, bit, on):
    for i in tris:
        t = nm['tris'][i]
        t[6] = (t[6] | bit) if on else (t[6] & ~bit)


def move(nm, verts):
    """verts: {index: (x, y, z)}."""
    for i, p in verts.items():
        nm['verts'][int(i)] = tuple(round(float(c), 4) for c in p)
    lay(nm)


ON_GROUND = 64.0                   # a navmesh point this near the ground stands on it (and follows it when it's changed)


def ground_at(h, ox, oy, x, y, size=4096.0):
    """A cell's ground (33 x 33 heights from its south-west corner ox, oy) at x, y: between its four points."""
    step = size / 32
    fx = min(32.0, max(0.0, (x - ox) / step))
    fy = min(32.0, max(0.0, (y - oy) / step))
    i, j = min(31, int(fx)), min(31, int(fy))
    u, v = fx - i, fy - j
    a, b = h[j * 33 + i], h[j * 33 + i + 1]
    c, d = h[(j + 1) * 33 + i], h[(j + 1) * 33 + i + 1]
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def follow_ground(nm, was, now, ox, oy, near=ON_GROUND):
    """The ground of the cell at ox, oy changed from heights `was` to `now`: each point of the navmesh that stood on
    the old ground (within `near` of it) goes up or down with it; points on bridges, roofs and floors of buildings
    (far over it), and the sunk ones far under, stay. Returns how many moved."""
    moved = 0
    for n, (x, y, z) in enumerate(nm['verts']):
        old = ground_at(was, ox, oy, x, y)
        if abs(z - old) > near:
            continue
        dz = ground_at(now, ox, oy, x, y) - old
        if abs(dz) < 0.5:
            continue
        nm['verts'][n] = (x, y, round(z + dz, 4))
        moved += 1
    if moved:
        lay(nm)
    return moved


def mark_doors(nm, doors, tris, on, candidates):
    """Door triangles: on, each gets the nearest of candidates [(x, y, z, door key)] (doors that lead somewhere);
    off, they're no longer door triangles. Returns the door keys in nm's door order."""
    have = {d[0]: n for n, d in enumerate(nm['doors'])}
    if on:
        if not candidates:
            raise ValueError('This place has no door that leads anywhere.')
        for i in tris:
            c = tri_centre(nm, i)
            best = min(candidates, key=lambda d: math.hypot(d[0] - c[0], d[1] - c[1]) + abs(d[2] - c[2]) * 0.5)
            if i in have:
                doors[have[i]] = best[3]
            else:
                nm['doors'].append([i, navmesh_door_crc(), 0])
                doors.append(best[3])
            nm['tris'][i][6] |= navmesh.TRI_DOOR
        return doors
    keep_d, keep_k = [], []
    for d, k in zip(nm['doors'], doors):
        if d[0] in tris:
            continue
        keep_d.append(d)
        keep_k.append(k)
    for i in tris:
        nm['tris'][i][6] &= ~navmesh.TRI_DOOR
    nm['doors'] = keep_d
    return keep_k


def navmesh_door_crc():
    return 0xE48B73F3


def tri_centre(nm, i):
    t = nm['tris'][i]
    return [sum(nm['verts'][v][k] for v in t[:3]) / 3 for k in range(3)]


def rotate(t, n=1):
    """A triangle's vertices turned n places (a, b, c -> b, c, a), its edges, link flags and cover following."""
    for _ in range(n):
        f = t[6]
        lf = [(f >> k) & 1 for k in range(3)]
        t[0], t[1], t[2] = t[1], t[2], t[0]
        t[3], t[4], t[5] = t[4], t[5], t[3]
        lf = lf[1:] + lf[:1]
        t[6] = (f & ~7) | lf[0] | (lf[1] << 1) | (lf[2] << 2)
        # (cover: edge 1-2 becomes edge 0-1; edge 2-0 had none to give)
        c = t[7]
        t[7] = (c & ~0x0FFF) | ((c >> 6) & 0x3F)
    return t


def set_cover(t, edges, height=15):
    """Cover on a triangle's open edges `edges` (edge numbers 0..2): only edges 0-1 and 1-2 can carry it, so the
    triangle is turned to bring them there when it must (at most two edges)."""
    edges = sorted(set(edges))[:2]
    if not edges:
        t[7] &= ~(0x0FFF | COVER_MARK)
        return t
    if 2 in edges:
        # (turning by n moves edge k to slot (k - n) mod 3)
        n = {(2,): 2, (1, 2): 1, (0, 2): 2}[tuple(edges)]
        rotate(t, n)
        edges = sorted((k - n) % 3 for k in edges)
    v = max(2, min(15, int(height)))
    c = t[7] & ~0x0FFF
    for k in edges:
        c |= (v << (6 * k))
    t[7] = c | COVER_MARK
    return t


def mark_cover(nm, tris, on):
    """Cover along the open edges of the chosen triangles (a wall's foot), or none."""
    for i in tris:
        t = nm['tris'][i]
        if on:
            open_ = [k for k in range(3) if t[3 + k] == -1 and not t[6] & (1 << k)]
            if not open_:
                continue
            set_cover(t, open_)
        else:
            t[7] &= ~(0x0FFF | COVER_MARK)
    navmesh_cover_list(nm)


# ---------- the Creation Kit's navmesh keys (3 Dec 2026): A make a triangle, Q merge points, S swap an edge ----------

def _area2(nm, a, b, c):
    """Twice the triangle's area seen from above: > 0 when a, b, c go round counter-clockwise (as the game's do)."""
    A, B, C = nm['verts'][a], nm['verts'][b], nm['verts'][c]
    return (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0])


def _open_edges(nm, near=None):
    """{(u, v): (triangle, edge)} of every edge with nothing across it and no link (only triangles touching `near`
    vertices when given)."""
    out = {}
    for i, t in enumerate(nm['tris']):
        if near is not None and not (set(t[:3]) & near):
            continue
        for k in range(3):
            if t[3 + k] == -1 and not t[6] & (1 << k):
                out[(t[k], t[(k + 1) % 3])] = (i, k)
    return out


def _join_open(nm, near):
    """Open edges among the triangles touching `near` vertices that two triangles share (u-v in one, v-u in the
    other) joined to each other. Returns how many were joined."""
    open_ = _open_edges(nm, near)
    n = 0
    for (u, v), (i, k) in list(open_.items()):
        o = open_.get((v, u))
        if o and nm['tris'][i][3 + k] == -1:
            j, m = o
            nm['tris'][i][3 + k] = j
            nm['tris'][j][3 + m] = i
            n += 1
    return n


def make(nm, vs):
    """A new triangle on three points (vertex indices), wound counter-clockwise, joined to the triangles it shares an
    edge with. Returns its index."""
    vs = [int(v) for v in vs]
    if len(set(vs)) != 3 or not all(0 <= v < len(nm['verts']) for v in vs):
        raise ValueError('Pick three different points (V, then click each; Shift+click adds).')
    a, b, c = vs
    ar = _area2(nm, a, b, c)
    if abs(ar) < 1.0:
        raise ValueError('Those three points lie in a line: they make no triangle.')
    if ar < 0:
        b, c = c, b
    have = set(frozenset(t[:3]) for t in nm['tris'])
    if frozenset((a, b, c)) in have:
        raise ValueError('There is a triangle on those three points already.')
    nm['tris'].append([a, b, c, -1, -1, -1, 0, 0])
    _join_open(nm, {a, b, c})
    lay(nm)
    return len(nm['tris']) - 1


def merge_points(nm, doors, vs):
    """Points (vertex indices) made one, where they are on average; triangles left with two corners the same go, and
    edges that now meet are joined. Returns (the door keys as delete gives them, how many triangles went)."""
    vs = sorted(set(int(v) for v in vs if 0 <= int(v) < len(nm['verts'])))
    if len(vs) < 2:
        raise ValueError('Pick two or more points to merge (V, then Shift+click each).')
    keep = vs[0]
    pts = [nm['verts'][v] for v in vs]
    spot = nm['verts'][keep] = tuple(round(sum(p[k] for p in pts) / len(pts), 4) for k in range(3))
    gone_v = set(vs[1:])
    flat = []
    for i, t in enumerate(nm['tris']):
        for k in range(3):
            if t[k] in gone_v:
                t[k] = keep
        if len(set(t[:3])) < 3:
            flat.append(i)
    # (a triangle squashed flat: its neighbours across its other edges lose it)
    doors = delete(nm, doors, flat)
    # (the merged point again, after delete's renumbering: found by where it is)
    _join_open(nm, set(v for v, p in enumerate(nm['verts']) if tuple(p) == spot))
    lay(nm)
    return doors, len(flat)


def swap(nm, pair):
    """The edge two triangles share turned to the other two corners of the four-sided shape they make (the CK's S).
    Triangles keep their numbers, flags (link bits follow their edges) and lose their cover (Find cover sets it again)."""
    if len(pair) != 2:
        raise ValueError('Pick the two triangles either side of the edge to swap.')
    ia, ib = int(pair[0]), int(pair[1])
    A, B = nm['tris'][ia], nm['tris'][ib]
    ka = next((k for k in range(3) if A[3 + k] == ib and not A[6] & (1 << k)), None)
    kb = next((k for k in range(3) if B[3 + k] == ia and not B[6] & (1 << k)), None)
    if ka is None or kb is None:
        raise ValueError('Those two triangles don\'t share an edge.')
    p, q, r = A[ka], A[(ka + 1) % 3], A[(ka + 2) % 3]
    s = B[(kb + 2) % 3]
    if _area2(nm, p, s, r) <= 1.0 or _area2(nm, s, q, r) <= 1.0:
        raise ValueError('The two triangles don\'t make a four-sided shape the edge can turn in (one corner points in).')

    def outer(t, k):
        """(neighbour or link index, is a link) across edge k."""
        return t[3 + k], bool(t[6] & (1 << k))
    a_qr, a_rp = outer(A, (ka + 1) % 3), outer(A, (ka + 2) % 3)
    b_ps, b_sq = outer(B, (kb + 1) % 3), outer(B, (kb + 2) % 3)
    fa, fb = A[6] & ~7, B[6] & ~7

    def build(v, edges, flags):
        t = [v[0], v[1], v[2], -1, -1, -1, flags, 0]
        for k, (e, link) in enumerate(edges):
            t[3 + k] = e
            if link:
                t[6] |= 1 << k
        return t
    nm['tris'][ia] = build((p, s, r), [b_ps, (ib, False), a_rp], fa)
    nm['tris'][ib] = build((s, q, r), [b_sq, a_qr, (ia, False)], fb)
    # (the triangles outside that pointed across a moved edge: at the triangle that now has it)
    for (e, link), now, (u, v) in ((b_ps, ia, (p, s)), (a_qr, ib, (q, r))):
        if link or e < 0:
            continue
        t = nm['tris'][e]
        for k in range(3):
            if {t[k], t[(k + 1) % 3]} == {u, v}:
                t[3 + k] = now
    navmesh_cover_list(nm)
    lay(nm)


def drop(nm, verts, floor_at):
    """Points (vertex indices) put down onto what's under them (floor_at(x, y, z) -> the height or None). Returns how
    many moved."""
    n = 0
    for v in verts:
        v = int(v)
        if not 0 <= v < len(nm['verts']):
            continue
        x, y, z = nm['verts'][v]
        to = floor_at(x, y, z)
        if to is not None and abs(to - z) > 0.01:
            nm['verts'][v] = (x, y, round(to, 4))
            n += 1
    lay(nm)
    return n


def water(nm, level):
    """Triangles lying wholly under the water's surface flagged as water, the rest not. Returns how many."""
    n = 0
    for i, t in enumerate(nm['tris']):
        wet = level is not None and max(nm['verts'][v][2] for v in t[:3]) < level - WATER_DEPTH
        t[6] = (t[6] | navmesh.TRI_WATER) if wet else (t[6] & ~navmesh.TRI_WATER)
        n += wet
    return n


# ---------- borders: what lies along a cell's edge ----------

SIDES = ((-1, 0), (1, 0), (0, -1), (0, 1))      # west, east, south, north


def side_line(x0, y0, size, side):
    """(the coordinate the side lies on, which axis it's across: 0 = x, 1 = y)."""
    return (x0, x0 + size, y0, y0 + size)[side], (0 if side < 2 else 1)


def border(nm, x0, y0, size, side, usable=None):
    """[(lo, hi, zlo, zhi, tri, k)] edges lying along one side of the cell: open ones, or flagged ones usable(t, k)
    says may be taken over (lo < hi along the side; z at each)."""
    out = []
    v = nm['verts']
    line, axis = side_line(x0, y0, size, side)
    o = 1 - axis
    for ti, t in enumerate(nm['tris']):
        for k in range(3):
            if t[6] & (1 << k):
                if not (usable and usable(t, k)):
                    continue
            elif t[3 + k] != -1:
                continue
            a, b = v[t[k]], v[t[(k + 1) % 3]]
            if abs(a[axis] - line) < ON_LINE and abs(b[axis] - line) < ON_LINE:
                if a[o] > b[o]:
                    a, b = b, a
                if b[o] - a[o] > 0.01:
                    out.append((a[o], b[o], a[2], b[2], ti, k))
    return out


def join(navs, size):
    """Navmeshes of neighbouring cells joined along their shared edges, one to one as the game's are. navs: [(form
    ID, nm, (world, x, y), fixed)]; a fixed one (a game navmesh kept as it is) only joins navmeshes that aren't fixed.
    A piece of border joins the piece of the other side with the same ends (both cells have those points), else the
    one that covers it when neither is taken yet. Links are added to both; returns {form ID: {joined form IDs}}."""
    by = {}
    for fid, nm, w, fixed in navs:
        by.setdefault((w[0], w[1], w[2]), []).append((fid, nm, fixed))
    joined = {}
    edges = {}
    for (w, x, y), lst in by.items():
        for fid, nm, fixed in lst:
            for side in range(4):
                edges[(fid, side)] = border(nm, x * size, y * size, size, side)
    taken = set()

    def link(fid, nm, ti, k, ofid, oti):
        nm['links'].append([0, ofid, oti])
        t = nm['tris'][ti]
        t[3 + k] = len(nm['links']) - 1
        t[6] |= 1 << k
        joined.setdefault(fid, set()).add(ofid)

    for (w, x, y), lst in by.items():
        for side, (dx, dy) in enumerate(SIDES):
            others = by.get((w, x + dx, y + dy))
            if not others or side & 1:          # (each pair once: from the west and south side of the east/north cell)
                continue
            for fid, nm, fixed in lst:
                for ofid, onm, ofixed in others:
                    if fixed and ofixed:
                        continue
                    mine, theirs = edges[(fid, side)], edges[(ofid, side ^ 1)]
                    for exact in (True, False):
                        for lo, hi, za, zb, ti, k in mine:
                            if (fid, ti, k) in taken:
                                continue
                            for lo2, hi2, za2, zb2, ti2, k2 in theirs:
                                if (ofid, ti2, k2) in taken:
                                    continue
                                if exact:
                                    ok = abs(lo - lo2) < 1.0 and abs(hi - hi2) < 1.0 and abs(za - za2) < 48 and abs(zb - zb2) < 48
                                else:
                                    a, b = max(lo, lo2), min(hi, hi2)
                                    if b - a < 0.5 * min(hi - lo, hi2 - lo2):
                                        continue
                                    zm = lambda l, h, z0, z1, p: z0 + (z1 - z0) * (p - l) / max(h - l, 1e-6)
                                    p = (a + b) / 2
                                    ok = abs(zm(lo, hi, za, zb, p) - zm(lo2, hi2, za2, zb2, p)) < 48
                                if ok:
                                    taken.add((fid, ti, k))
                                    taken.add((ofid, ti2, k2))
                                    link(fid, nm, ti, k, ofid, ti2)
                                    link(ofid, onm, ti2, k2, fid, ti)
                                    break
    return joined


def release(nm, gone):
    """A kept navmesh's links into navmeshes being replaced (form IDs in gone) taken out: those edges open again,
    the link list compacted (every entry used, as the game's are). Returns how many edges were released."""
    n = 0
    for t in nm['tris']:
        for k in range(3):
            if t[6] & (1 << k) and nm['links'][t[3 + k]][1] in gone:
                t[6] &= ~(1 << k)
                t[3 + k] = -1
                n += 1
    compact(nm)
    return n


def compact(nm):
    """Link entries no edge uses taken out, the rest kept in their order (the game's own order is the CK's: mostly
    grouped by the navmesh they name, not by first use), the edges renumbered."""
    used = sorted(set(t[3 + k] for t in nm['tris'] for k in range(3) if t[6] & (1 << k)))
    lmap = {e: n for n, e in enumerate(used)}
    for t in nm['tris']:
        for k in range(3):
            if t[6] & (1 << k):
                t[3 + k] = lmap[t[3 + k]]
    nm['links'] = [nm['links'][e] for e in used]


def seam_edges(nm, x0, y0, size, side, usable=None):
    """The border points navgen should take along one side (a neighbour's edges facing this cell): [(lo, zlo, hi,
    zhi)] in the neighbour's terms, which lie on the same line."""
    return [(lo, za, hi, zb) for lo, hi, za, zb, _t, _k in border(nm, x0, y0, size, side, usable)]


# ---------- NAVI's entry for a navmesh ----------

def nvmi_decode(b):
    """NVMI bytes -> {fid, flags, centre, f, merged, pref, doors [(crc, ref)], island (bytes from its u8 on), magic,
    world, cell | grid}. Form IDs as the file wrote them."""
    import struct
    o, q = {}, 0
    o['fid'], o['flags'] = struct.unpack_from('<II', b, q); q += 8
    o['centre'] = list(struct.unpack_from('<3f', b, q)); q += 12
    o['f'], = struct.unpack_from('<I', b, q); q += 4
    for k in ('merged', 'pref'):
        n, = struct.unpack_from('<I', b, q); q += 4
        o[k] = list(struct.unpack_from('<%dI' % n, b, q)); q += 4 * n
    n, = struct.unpack_from('<I', b, q); q += 4
    o['doors'] = [list(struct.unpack_from('<II', b, q + 8 * k)) for k in range(n)]; q += 8 * n
    at = q
    if b[q]:
        q += 1 + 24
        n, = struct.unpack_from('<I', b, q); q += 4 + 6 * n
        n, = struct.unpack_from('<I', b, q); q += 4 + 12 * n
    else:
        q += 1
    o['island'] = bytes(b[at:q])
    o['magic'], o['world'] = struct.unpack_from('<II', b, q); q += 8
    if o['world']:
        o['grid'], o['cell'] = list(struct.unpack_from('<hh', b, q)), None
    else:
        o['cell'], o['grid'] = struct.unpack_from('<I', b, q)[0], None
    q += 4
    if q != len(b):
        raise ValueError('NVMI: %d bytes left over' % (len(b) - q))
    return o


def nvmi_encode(o):
    import struct
    out = [struct.pack('<II3fI', o['fid'], o['flags'], *o['centre'], o['f'])]
    for k in ('merged', 'pref'):
        out.append(struct.pack('<I%dI' % len(o[k]), len(o[k]), *o[k]))
    out.append(struct.pack('<I', len(o['doors'])) + b''.join(struct.pack('<II', *d) for d in o['doors']))
    out.append(o['island'])
    out.append(struct.pack('<II', o['magic'], o['world']))
    out.append(struct.pack('<hh', *o['grid']) if o['world'] else struct.pack('<I', o['cell']))
    return b''.join(out)


def nvmi_new(fid, nm, merged, doors):
    """A fresh NVMI for a navmesh (form IDs as the plugin writes them): no island, no preferred list."""
    return {'fid': fid, 'flags': 0, 'centre': centre(nm), 'f': 0, 'merged': sorted(set(merged) - {fid}), 'pref': [],
            'doors': [[0xE48B73F3, r] for r in sorted(set(doors))], 'island': b'\0', 'magic': navmesh.MAGIC,
            'world': nm['world'], 'cell': nm['cell'], 'grid': list(nm['grid']) if nm['world'] else None}

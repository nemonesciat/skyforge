"""Object LOD: the distant buildings, walls and rocks of a world (meshes\\terrain\\<world>\\objects\\*.bto), changed
where a plugin adds, moves or removes things that have a far-off model.

Measured from the game's files (3 Dec 2026, Tamriel's 717 tiles, every .bto of the game reads and writes back byte for
byte through nifwrite):
- Tiles at levels 4, 8 and 16 (<world>.<level>.<x>.<y>.bto, x and y the south-west cell, counted from the world's
  south-west corner as the land's tiles are). A root NiNode 'Obj' (flags 14), then a group a look: BSMultiBoundNode
  (culling 1) -> BSSubIndexTriShape 'Obj' -> BSLightingShaderProperty (type 0, flags 0x80400000 / 0x5, or 0x80000021
  and clamp 3 where the vertices carry colours) + BSShaderTextureSet; BSMultiBound -> BSMultiBoundAABB (world
  centre, half sizes).
- A shape stands at its tile's corner (x * 4096, y * 4096, 0) at scale = the level, so its vertices are in 1 / level
  units; its bounding sphere is in those units too. Vertices are the LOD meshes' own two layouts (28 bytes, or 32 with
  colours), full floats.
- At level 4 a shape's triangles are sorted by cell, one segment a cell of the tile (column x 4 + row; first INDEX,
  i.e. 3 x the first triangle, 0 when empty; trailing empty ones left out): the game hides a cell's part when the cell
  itself loads. Levels 8 and 16 have one segment.
- What has a far-off model: a STAT's MNAM (4 x 260 bytes, the models for levels 4, 8, 16, 32): 812 of the game's
  statics, all with the record flag 0x8000. Every placement of one that isn't initially disabled is in the tiles,
  whatever its own 0x8000 flag (cells' triangle counts compared), minus triangles under the ground.
- The game's tiles use one big texture atlas (the CK's); a shape may use any texture set (Tamriel has groups with
  plain landscape textures), so the objects added here keep their LOD mesh's own textures, a group each.

How a changed tile is made: the game's own tile (from the archives, so a second Generate starts afresh) with the
triangles of every object the plugin moves or removes taken out (all three corners on that object's LOD mesh as it was
placed: 2,000 of the game's objects were found this way, the rest partly under the ground), then a group a texture
set for what now stands there. Placing a model = the ref's position + scale x R(ref) . (the mesh's nodes below its
root, as nif.py draws them)."""
import math
import struct

import nifwrite

LEVELS = (4, 8, 16)
CELL = 4096.0
FLAGS1 = 0x80400000
LOOK = {0x1b00000650407: (0x5, 0), 0x3b00007650408: (0x80000021, 3)}     # vertex layout -> (shader flags 2, clamp)
MAX_VERTS = 65535
NEAR = 2.0          # (world units: a tile's vertex counts as an object's when this close)


def bto_path(world, level, x, y):
    w = world.lower()
    return 'meshes\\terrain\\%s\\objects\\%s.%d.%d.%d.bto' % (w, w, level, x, y)


def tile_of(cx, cy, sw, level):
    return sw[0] + (cx - sw[0]) // level * level, sw[1] + (cy - sw[1]) // level * level


_MODELS = {}


def lod_models(gd):
    """{base STAT form: (level 4, level 8, level 16 model paths, '' none)}, made once a load."""
    key = id(gd)
    if key in _MODELS:
        return _MODELS[key]
    import tes4
    out = {}
    for fid, (i, rec) in gd.forms.items():
        if rec.tag != 'STAT':
            continue
        m = gd.plugins[i].fields(rec).get('MNAM')
        if not m or len(m) < 780:
            continue
        ms = tuple(m[k * 260:(k + 1) * 260].split(b'\0')[0].decode('latin-1').strip() for k in range(3))
        if any(ms):
            out[fid] = ms
    _MODELS.clear()
    _MODELS[key] = out
    return out


def lod_models_now(srv):
    """lod_models with the unsaved record edits laid over: a static whose far models (MNAM.4/.8/.16) were set since
    Save, a new one ('+R', its stand-in form ID) that has them. Black Marsh, 11 Dec 2026: 151 road strips' far models
    set unsaved were left out of a whole Generate LOD run."""
    gd, ed = srv.GD, srv.ED
    out = dict(lod_models(gd))
    for k, e in (ed.records or {}).items():
        if not k.startswith('%') or not isinstance(e, dict) or not any(p in e for p in ('MNAM.4', 'MNAM.8', 'MNAM.16')):
            continue
        key = k[1:]
        try:
            if key.startswith('+R'):
                if e.get('_type', 'STAT') != 'STAT':
                    continue
                fid = srv._rfid(key)
            else:
                fid = gd.from_key(key)
                if gd.forms[fid][1].tag != 'STAT':
                    continue
        except (KeyError, ValueError, AttributeError):
            continue
        was = out.get(fid, ('', '', ''))
        def path(v, old):
            v = old if v is None else v
            if isinstance(v, dict):                  # (a model field may be kept as {'path': …})
                v = v.get('path') or ''
            return str(v or '').strip()
        ms = tuple(path(e.get(p), was[n]) for n, p in enumerate(('MNAM.4', 'MNAM.8', 'MNAM.16')))
        if any(ms):
            out[fid] = ms
        else:
            out.pop(fid, None)
    return out


def mesh_path(m):
    m = m.replace('/', '\\')
    return m if m.lower().startswith('meshes\\') else 'meshes\\' + m


# ---------- a LOD mesh's parts ----------

def _rows(R9):
    return (tuple(R9[0:3]), tuple(R9[3:6]), tuple(R9[6:9]))


def _mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2], R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


def _det(R):
    return (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0])
            + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]))


I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def parts(data):
    """A LOD mesh's shapes as [{'desc', 'textures', 'vdata', 'n', 'tris', 'R', 't', 's', 'alpha'}] with each shape's
    place in the model (its nodes below the root), or [] when it can't be used."""
    try:
        nif = nifwrite.read(data)
    except (nifwrite.NifError, struct.error, IndexError, UnicodeDecodeError):
        return []
    out = []
    seen = set()

    def visit(i, R, t, s, root):
        if not 0 <= i < len(nif.blocks) or i in seen:
            return
        seen.add(i)
        b = nif.blocks[i]
        f = b.f
        if 'flags' in f and f['flags'] & 1 and not root:
            return                                              # (hidden)
        if root:
            lR, lt, ls = I3, (0.0, 0.0, 0.0), 1.0               # (the game leaves out the root's own place)
        else:
            lR, lt, ls = _rows(f['R']), f['t'], f['s']
        nR = _mul(R, lR)
        at = _apply(R, lt)
        nt = (t[0] + s * at[0], t[1] + s * at[1], t[2] + s * at[2])
        ns = s * ls
        if 'children' in f:
            for c in f['children']:
                visit(c, nR, nt, ns, False)
            return
        if b.type != 'BSTriShape' or f['desc'] not in LOOK or not f['vdata'] or not f['tris']:
            return
        sh = nif.blocks[f['shader']] if 0 <= f['shader'] < len(nif.blocks) else None
        if not sh or sh.type != 'BSLightingShaderProperty' or not 0 <= sh.f['texset'] < len(nif.blocks):
            return
        tex = tuple(nif.blocks[sh.f['texset']].f['textures'])
        out.append({'desc': f['desc'], 'textures': tex, 'vdata': f['vdata'], 'n': f['nverts'], 'tris': f['tris'],
                    'R': nR, 't': nt, 's': ns, 'alpha': f['alpha'] >= 0})

    for r in nif.roots:
        visit(r, I3, (0.0, 0.0, 0.0), 1.0, True)
    return out


# ---------- far-off models made from a static's own mesh ----------
# (6 Dec 2026, a height-map world: 360,000 placed rocks, cliffs, roots and logs, none with an MNAM, and none to borrow: the
# game's own rocks and cliffs they were copied from (RockL01Wet, RockCliff07 and its 25 others, CoastDriftWood01...)
# have none either (979 of the game's statics have one: buildings, walls, mountains). The game's LOD models are made by
# hand, 4 to 100 triangles (NorTmpExtPlatWall02_LOD: 4); these are the model itself drawn coarser: its points gathered
# on a grid AUTO_GRID cells across its longest side (fewer at the farther levels), each gathering one point, triangles
# that fold to nothing dropped. They keep the model's own textures (a tile may use any: objlod's groups).)
AUTO = 'auto:'
AUTO_GRID = {4: 8, 8: 5, 16: 3}
AUTO_MIN = 400.0            # (game units: what's smaller, as placed (bounds x scale), gets no far-off model)
AUTO_DESC = 0x1b00000650407


def auto_path(level, model):
    """The name a made far-off model goes by in a tile's list (make_tile makes it from the model when it meets it)."""
    return '%s%d:%s' % (AUTO, level, model)


WIRY = 0.25                 # (solid surface / longest side squared under this: vines 0.12-0.17, ropes, poles; a boulder ~1-2)


def wiry(solid, side):
    """Whether a model's solid shapes are thin things strung out (a liana between two trees, a rope, a pole): their
    surface is small for their size. Drawn coarse from afar they'd only be lines in the sky, so they get no made far-off
    model (as the game's own vines and ropes have none)."""
    if side <= 0:
        return True
    area = 0.0
    for s in solid:
        p, idx = s['p'], s['i']
        for t in range(0, len(idx) - 2, 3):
            a, b, c = idx[t] * 3, idx[t + 1] * 3, idx[t + 2] * 3
            if max(a, b, c) + 2 >= len(p):
                continue
            e1 = (p[b] - p[a], p[b + 1] - p[a + 1], p[b + 2] - p[a + 2])
            e2 = (p[c] - p[a], p[c + 1] - p[a + 1], p[c + 2] - p[a + 2])
            area += 0.5 * math.sqrt((e1[1] * e2[2] - e1[2] * e2[1]) ** 2 + (e1[2] * e2[0] - e1[0] * e2[2]) ** 2 +
                                    (e1[0] * e2[1] - e1[1] * e2[0]) ** 2)
    return area / (side * side) < WIRY


def auto_parts(data, level):
    """A model's far-off parts for a level, made from its own solid shapes (cut-outs and effects left out, as the
    game's tiles have none): [part] as parts() gives them, or []."""
    import nif
    try:
        shapes = nif.mesh_from_nif(data)
    except Exception:
        return []
    solid = [s for s in shapes if not s.get('alpha') and s.get('tex') and s.get('p') and s.get('i')]
    if not solid:
        return []
    lo = [min(min(s['p'][a::3]) for s in solid) for a in range(3)]
    hi = [max(max(s['p'][a::3]) for s in solid) for a in range(3)]
    if wiry(solid, max(hi[a] - lo[a] for a in range(3))):
        return []
    g = max(hi[a] - lo[a] for a in range(3)) / float(AUTO_GRID.get(level, 3)) or 1.0
    out = []
    for s in solid:
        p, uv, idx = s['p'], s.get('uv') or [], s['i']
        nv = len(p) // 3
        if len(uv) < 2 * nv:
            uv = [0.0] * (2 * nv)
        cl, acc, to = {}, [], []
        for k in range(nv):
            x, y, z = p[3 * k], p[3 * k + 1], p[3 * k + 2]
            key = (int(math.floor((x - lo[0]) / g)), int(math.floor((y - lo[1]) / g)), int(math.floor((z - lo[2]) / g)))
            j = cl.get(key)
            if j is None:
                j = cl[key] = len(acc)
                acc.append([0.0, 0.0, 0.0, 0, uv[2 * k], uv[2 * k + 1]])
            a = acc[j]
            a[0] += x
            a[1] += y
            a[2] += z
            a[3] += 1
            to.append(j)
        tris, seen = [], set()
        for t in range(0, len(idx) - 2, 3):
            if max(idx[t], idx[t + 1], idx[t + 2]) >= nv:
                continue
            a, b, c = to[idx[t]], to[idx[t + 1]], to[idx[t + 2]]
            if a == b or b == c or a == c:
                continue
            key = (a, b, c) if a < b and a < c else (b, c, a) if b < c else (c, a, b)
            if key in seen:
                continue
            seen.add(key)
            tris += [a, b, c]
        if not tris:
            continue
        used = sorted(set(tris))
        re = {j: n for n, j in enumerate(used)}
        tris = [re[j] for j in tris]
        pts = [(acc[j][0] / acc[j][3], acc[j][1] / acc[j][3], acc[j][2] / acc[j][3]) for j in used]
        nrm = [[0.0, 0.0, 0.0] for _ in used]
        for t in range(0, len(tris), 3):
            A, B, C = pts[tris[t]], pts[tris[t + 1]], pts[tris[t + 2]]
            e1 = (B[0] - A[0], B[1] - A[1], B[2] - A[2])
            e2 = (C[0] - A[0], C[1] - A[1], C[2] - A[2])
            fn = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            for v in tris[t:t + 3]:
                for m in range(3):
                    nrm[v][m] += fn[m]
        vd = bytearray()
        for n, j in enumerate(used):
            nn = nrm[n]
            ln = math.sqrt(nn[0] ** 2 + nn[1] ** 2 + nn[2] ** 2) or 1.0
            nn = (nn[0] / ln, nn[1] / ln, nn[2] / ln) if ln > 1e-9 else (0.0, 0.0, 1.0)
            ref = (1.0, 0.0, 0.0) if abs(nn[0]) < 0.9 else (0.0, 1.0, 0.0)
            tg = (ref[1] * nn[2] - ref[2] * nn[1], ref[2] * nn[0] - ref[0] * nn[2], ref[0] * nn[1] - ref[1] * nn[0])
            lt = math.sqrt(sum(v * v for v in tg)) or 1.0
            tg = (tg[0] / lt, tg[1] / lt, tg[2] / lt)
            bi = (nn[1] * tg[2] - nn[2] * tg[1], nn[2] * tg[0] - nn[0] * tg[2], nn[0] * tg[1] - nn[1] * tg[0])
            u, v = acc[j][4], acc[j][5]
            vd += struct.pack('<4f', pts[n][0], pts[n][1], pts[n][2], bi[0])
            vd += struct.pack('<2e', *(max(-60000.0, min(60000.0, w)) if math.isfinite(w) else 0.0 for w in (u, v)))
            vd += bytes((_byte(nn[0]), _byte(nn[1]), _byte(nn[2]), _byte(bi[1]),
                         _byte(tg[0]), _byte(tg[1]), _byte(tg[2]), _byte(bi[2])))
        tex = s['tex']
        normal = tex[:-4] + '_n.dds' if tex.lower().endswith('.dds') else ''
        out.append({'desc': AUTO_DESC, 'textures': (tex, normal), 'vdata': bytes(vd), 'n': len(used), 'tris': tris,
                    'R': I3, 't': (0.0, 0.0, 0.0), 's': 1.0, 'alpha': False, 'clamp': 3})
    return out


def _unit(b):
    return b / 127.5 - 1.0


def _byte(x):
    if x != x or x in (float('inf'), float('-inf')):     # (a far model with a NaN normal: Black Marsh, 13 Dec 2026)
        x = 0.0
    return max(0, min(255, int(round((x + 1.0) * 127.5))))


def placed(part, pos, rot, scale, euler):
    """A part where a placement puts it: (world positions [(x, y, z)], vertex bytes with turned normals, tangents and
    bitangents (positions still to be set), triangles (wound the other way if mirrored))."""
    Rr = euler(*rot)
    R = _mul(Rr, part['R'])
    tt = _apply(Rr, part['t'])
    t = (pos[0] + scale * tt[0], pos[1] + scale * tt[1], pos[2] + scale * tt[2])
    s = scale * part['s']
    stride = nifwrite.stride(part['desc'])
    vd = part['vdata']
    world = []
    out = bytearray(vd)
    for k in range(part['n']):
        o = k * stride
        x, y, z, bx = struct.unpack_from('<4f', vd, o)
        p = _apply(R, (x, y, z))
        world.append((t[0] + s * p[0], t[1] + s * p[1], t[2] + s * p[2]))
        nx, ny, nz, by = vd[o + 20], vd[o + 21], vd[o + 22], vd[o + 23]
        tx, ty, tz, bz = vd[o + 24], vd[o + 25], vd[o + 26], vd[o + 27]
        n = _apply(R, (_unit(nx), _unit(ny), _unit(nz)))
        ta = _apply(R, (_unit(tx), _unit(ty), _unit(tz)))
        bi = _apply(R, (bx, _unit(by), _unit(bz)))

        def norm(v):
            m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
            return (v[0] / m, v[1] / m, v[2] / m)
        n, ta, bi = norm(n), norm(ta), norm(bi)
        struct.pack_into('<f', out, o + 12, bi[0])
        out[o + 20:o + 28] = bytes((_byte(n[0]), _byte(n[1]), _byte(n[2]), _byte(bi[1]),
                                    _byte(ta[0]), _byte(ta[1]), _byte(ta[2]), _byte(bi[2])))
    tris = list(part['tris'])
    if _det(R) < 0:
        tris = [x for k in range(0, len(tris) - 2, 3) for x in (tris[k], tris[k + 2], tris[k + 1])]
    return world, bytes(out), tris


# ---------- a tile ----------

def _key(p):
    return (round(p[0] / NEAR), round(p[1] / NEAR), round(p[2] / NEAR))


def _near(keys, p):
    bx, by, bz = _key(p)
    return any((bx + a, by + b, bz + c) in keys for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1))


def _shape_world(f):
    stride = nifwrite.stride(f['desc'])
    t, s = f['t'], f['s']
    out = []
    for k in range(f['nverts']):
        x, y, z = struct.unpack_from('<3f', f['vdata'], k * stride)
        out.append((t[0] + s * x, t[1] + s * y, t[2] + s * z))
    return out


def take_out(nif, gone):
    """Takes the triangles whose three corners all lie on the placed objects (their world positions, as a set of
    _key()s) out of every shape; returns how many went. A shape left with none goes, group and all."""
    if not gone:
        return 0
    taken = 0
    empty = set()
    for bi, b in enumerate(nif.blocks):
        if b.type != 'BSSubIndexTriShape':
            continue
        f = b.f
        on = [_near(gone, p) for p in _shape_world(f)]
        tris = f['tris']
        segs = f['segments'] or [(0, 0, f['ntris'])]
        new_tris, new_segs = [], []
        for fl, first, cnt in segs:
            t0 = first // 3
            keep = []
            for k in range(t0, t0 + cnt):
                a, b2, c = tris[3 * k:3 * k + 3]
                if on[a] and on[b2] and on[c]:
                    taken += 1
                else:
                    keep += (a, b2, c)
            new_segs.append((fl, len(new_tris) if keep else 0, len(keep) // 3))
            new_tris += keep
        f['tris'] = new_tris
        f['ntris'] = len(new_tris) // 3
        f['segments'] = new_segs if f['segments'] else f['segments']
        if f['segments'] and len(f['segments']) == 1:
            f['segments'] = [(0, 0, f['ntris'])]
        if not new_tris:
            empty.add(bi)
    if empty:
        root = nif.blocks[nif.roots[0]]
        root.f['children'] = [c for c in root.f['children']
                              if not any(x in empty for x in nif.blocks[c].f.get('children', ()))]
        _compact(nif)
    return taken


def _compact(nif):
    """Only the blocks reachable from the roots, numbered afresh."""
    keep, order = set(), []

    def walk(i):
        if i < 0 or i in keep or i >= len(nif.blocks):
            return
        keep.add(i)
        order.append(i)
        one, many = nifwrite.REFS.get(nif.blocks[i].type, ((), ()))
        f = nif.blocks[i].f
        for k in one:
            walk(f.get(k, -1))
        for k in many:
            for x in f.get(k, ()):
                walk(x)
    for r in nif.roots:
        walk(r)
    order.sort()
    new = {old: n for n, old in enumerate(order)}
    blocks = []
    for old in order:
        b = nif.blocks[old]
        nifwrite.remap(b, lambda x: new.get(x, -1))
        blocks.append(b)
    nif.blocks = blocks
    nif.roots = [new[r] for r in nif.roots if r in new]


def empty_tile():
    root = nifwrite.Block('NiNode', {'name': 'Obj', 'extra': [], 'controller': -1, 'flags': 14, 't': [0.0, 0.0, 0.0],
                                     'R': [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], 's': 1.0,
                                     'collision': -1, 'children': [], 'effects': []})
    return nifwrite.Nif([root], [0])


def add(nif, level, tile, pieces):
    """Adds groups for placed parts: pieces = [(part, world positions, vertex bytes, triangles, cell (cx, cy))]; a
    group a (texture set, vertex layout), split where it would pass 65,535 vertices."""
    tx, ty = tile
    ox, oy = tx * CELL, ty * CELL
    groups = {}
    for pc in pieces:
        groups.setdefault((pc[0]['textures'], pc[0]['desc'], pc[0].get('clamp', -1)), []).append(pc)
    root = nif.blocks[nif.roots[0]]
    for (tex, desc, clamp), items in sorted(groups.items(), key=lambda kv: kv[0]):
        if level == 4:
            items.sort(key=lambda pc: (pc[4][0] - tx) * 4 + (pc[4][1] - ty))
        chunk = []
        count = 0
        ntri = 0
        for pc in items:
            # (a shape holds at most 65,535 corners AND 65,535 triangles: a closed mesh with shared corners has about
            # twice as many triangles as corners, so splitting by corners alone overflowed the triangle count)
            if chunk and (count + len(pc[1]) > MAX_VERTS or ntri + len(pc[3]) // 3 > MAX_VERTS):
                _group(nif, root, level, (ox, oy), tex, desc, chunk, tile, clamp)
                chunk, count, ntri = [], 0, 0
            if len(pc[1]) > MAX_VERTS or len(pc[3]) // 3 > MAX_VERTS:
                continue
            chunk.append(pc)
            count += len(pc[1])
            ntri += len(pc[3]) // 3
        if chunk:
            _group(nif, root, level, (ox, oy), tex, desc, chunk, tile, clamp)


def _group(nif, root, level, origin, tex, desc, items, tile, clamp=-1):
    stride = nifwrite.stride(desc)
    s = float(level)
    vdata = bytearray()
    tris = []
    slots = {}
    lo = [1e30] * 3
    hi = [-1e30] * 3
    for part, world, vbytes, ptris, cell in items:
        base = len(vdata) // stride
        vb = bytearray(vbytes)
        for k, p in enumerate(world):
            struct.pack_into('<3f', vb, k * stride, (p[0] - origin[0]) / s, (p[1] - origin[1]) / s, p[2] / s)
            for a in range(3):
                lo[a] = min(lo[a], p[a])
                hi[a] = max(hi[a], p[a])
        vdata += vb
        slot = max(0, min(3, cell[0] - tile[0])) * 4 + max(0, min(3, cell[1] - tile[1])) if level == 4 else 0
        first = len(tris) // 3
        tris += [base + x for x in ptris]
        a, n = slots.get(slot, (first, 0))
        slots[slot] = (a, n + len(ptris) // 3)
    nverts = len(vdata) // stride
    if level == 4:
        segs = [(0, 3 * slots[k][0], slots[k][1]) if k in slots else (0, 0, 0) for k in range(max(slots) + 1)]
    else:
        segs = [(0, 0, len(tris) // 3)]
    lc = [((lo[0] + hi[0]) / 2 - origin[0]) / s, ((lo[1] + hi[1]) / 2 - origin[1]) / s, (lo[2] + hi[2]) / 2 / s]
    rad = 0.0
    for k in range(nverts):
        x, y, z = struct.unpack_from('<3f', vdata, k * stride)
        rad = max(rad, (x - lc[0]) ** 2 + (y - lc[1]) ** 2 + (z - lc[2]) ** 2)
    flags2, look_clamp = LOOK[desc]
    clamp = look_clamp if clamp < 0 else clamp      # (a made far-off model's textures repeat: the model's own)
    n0 = len(nif.blocks)
    I9 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    node = {'name': None, 'extra': [], 'controller': -1, 'flags': 14, 't': [0.0, 0.0, 0.0], 'R': list(I9), 's': 1.0,
            'collision': -1, 'children': [n0 + 1], 'effects': [], 'multibound': n0 + 4, 'culling': 1}
    shape = {'name': 'Obj', 'extra': [], 'controller': -1, 'flags': 14, 't': [origin[0], origin[1], 0.0],
             'R': list(I9), 's': s, 'collision': -1, 'sphere': lc + [math.sqrt(rad)], 'skin': -1, 'shader': n0 + 2,
             'alpha': -1, 'desc': desc, 'nverts': nverts, 'ntris': len(tris) // 3, 'vdata': bytes(vdata),
             'tris': tris, 'particles': None, 'psize': 0, 'segments': segs}
    shader = {'shader_type': 0, 'name': None, 'extra': [], 'controller': -1, 'flags1': FLAGS1, 'flags2': flags2,
              'uv': [0.0, 0.0, 1.0, 1.0], 'texset': n0 + 3, 'emissive': [0.0, 0.0, 0.0, 1.0], 'clamp': clamp,
              'common': [1.0, 0.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0], 'tail': []}
    box = [(lo[a] + hi[a]) / 2 for a in range(3)] + [(hi[a] - lo[a]) / 2 for a in range(3)]
    nif.blocks += [nifwrite.Block('BSMultiBoundNode', node), nifwrite.Block('BSSubIndexTriShape', shape),
                   nifwrite.Block('BSLightingShaderProperty', shader),
                   nifwrite.Block('BSShaderTextureSet', {'textures': list(tex) + [''] * (9 - len(tex))}),
                   nifwrite.Block('BSMultiBound', {'data': n0 + 5}), nifwrite.Block('BSMultiBoundAABB', {'box': box})]
    root.f['children'].append(n0)


def make_tile(game, level, tile, old, new, read_model, euler, cache=None):
    """A tile's bytes: game = the game's tile (bytes or None); old / new = [(model path, pos, rot, scale)] of the
    objects to take out / put in at this level; read_model(path) -> bytes or None. (bytes or None when nothing's
    left, {'taken', 'added', 'alpha', 'missing'}). cache: {model: parts} kept from tile to tile by the caller.
    A model named by auto_path is made from the model itself (auto_parts)."""
    nif = nifwrite.read(game) if game else empty_tile()
    cache = {} if cache is None else cache

    def model(m):
        if m not in cache:
            if m.startswith(AUTO):
                lv, full = m[len(AUTO):].split(':', 1)
                b = read_model(mesh_path(full))
                # (nothing left at a far level (a thin snag folds away on a coarse grid) isn't a missing model)
                cache[m] = auto_parts(b, int(lv)) if b else None
            else:
                b = read_model(mesh_path(m))
                cache[m] = parts(b) if b else None
        return cache[m]
    gone = set()
    missing = alpha = 0
    for m, pos, rot, scale in old:
        ps = model(m)
        if ps is None:
            missing += 1
            continue
        for part in ps:
            world, _v, _t = placed(part, pos, rot, scale, euler)
            gone.update(_key(p) for p in world)
    taken = take_out(nif, gone)
    pieces = []
    for m, pos, rot, scale in new:
        ps = model(m)
        if ps is None:
            missing += 1
            continue
        cell = (int(math.floor(pos[0] / CELL)), int(math.floor(pos[1] / CELL)))
        for part in ps:
            if part['alpha']:
                alpha += 1          # (the game's tiles have no see-through parts: leaves, trims stay out)
                continue
            world, vb, tr = placed(part, pos, rot, scale, euler)
            pieces.append((part, world, vb, tr, cell))
    add(nif, level, tile, pieces)
    info = {'taken': taken, 'added': len(pieces), 'alpha': alpha, 'missing': missing}
    if not game and not pieces:
        return None, info
    return nifwrite.write(nif), info          # (a game tile emptied is still written: else the game's would show)

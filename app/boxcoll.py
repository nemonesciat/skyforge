"""A mesh's collision made again from its own collision, reshaped (Vary's stretch, 8 Dec 2026).

Most of the game's architecture carries Havok's compressed mesh under a MOPP tree, which only Havok's own tools can
build. A stretched piece can't keep it (the MOPP code describes the old shape), so its collision is made again in a
form Skyforge writes and the game reads (nifmake's: convex solids in a list on a fixed body, as the game's own convex
statics):
- the old collision's shapes are read (havok.collision, game units, the model's space) and moved by f;
- boxes, spheres, capsules and convex solids stay convex under a stretch: each becomes one convex solid round its
  moved corners;
- triangle meshes (the compressed mesh) are laid on a grid of small cubes (CELL_PARTS across the piece's longest
  side), the cubes their surface passes through marked, what's closed inside filled, and the marks merged into as
  few boxes as possible (at most MAX_BOXES: the grid is made coarser until they fit). A surface lies at most one cube
  (a few units) inside its box;
- the old collision blocks are replaced in place (their numbers reused, so nothing else in the file moves), the new
  tree hung on the model's root. Every other block keeps its bytes."""
import math
import struct
from collections import deque

import havok
import meshmerge
import nif
import nifmake

CELL_PARTS = 80         # cubes along the longest side
MAX_BOXES = 160
MIN_CELL = 2.0          # game units
THIN = 4.0              # the least depth a box has (game units)


class BoxCollError(ValueError):
    pass


def _apply(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2],
            R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


def _place(sh, p):
    q = _apply(sh['R'], p)
    return (q[0] + sh['t'][0], q[1] + sh['t'][1], q[2] + sh['t'][2])


def pieces(data, f):
    """(convex point sets, triangles) of a mesh's solid collision, moved by f(x, y, z) (game units)."""
    convex, tris = [], []
    for body in havok.collision(data)['bodies']:
        if not body['solid'] or body['dynamic']:
            continue
        for sh in body['shapes']:
            r = sh.get('radius') or 0.0
            if 'box' in sh:
                hx, hy, hz = (c + r for c in sh['box'])
                pts = [(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
            elif 'hull' in sh:
                pts = [tuple(p) for p in sh['hull']]
            elif 'sphere' in sh:
                s = sh['sphere']
                pts = [(s * math.cos(a) * math.cos(b), s * math.sin(a) * math.cos(b), s * math.sin(b))
                       for a in [k * math.pi / 4 for k in range(8)] for b in (-0.9, 0.0, 0.9)] + [(0, 0, s), (0, 0, -s)]
            elif 'capsule' in sh:
                a, b, s = sh['capsule']
                pts = [(c[0] + dx, c[1] + dy, c[2] + dz) for c in (a, b)
                       for dx, dy, dz in ((s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0), (0, 0, s), (0, 0, -s))]
            elif 'mesh' in sh:
                v = sh['mesh']['v']
                moved = [f(*_place(sh, (v[k], v[k + 1], v[k + 2]))) for k in range(0, len(v), 3)]
                t = sh['mesh']['t']
                tris += [(moved[t[k]], moved[t[k + 1]], moved[t[k + 2]]) for k in range(0, len(t) - 2, 3)]
                continue
            else:
                raise BoxCollError("its collision has a part Skyforge can't read (%s)" % sh.get('unread'))
            convex.append([f(*_place(sh, p)) for p in pts])
    return convex, tris


def boxes(tris, cell=None, max_boxes=MAX_BOXES):
    """Boxes (x0, y0, z0, x1, y1, z1) covering a triangle soup and what it closes in."""
    if not tris:
        return []
    pts = [p for t in tris for p in t]
    lo = [min(p[a] for p in pts) for a in range(3)]
    hi = [max(p[a] for p in pts) for a in range(3)]
    big = max(hi[a] - lo[a] for a in range(3))
    cell = cell or max(MIN_CELL, big / CELL_PARTS)
    for _try in range(6):
        out = _boxes(tris, lo, hi, cell)
        if len(out) <= max_boxes:
            return out
        cell *= 1.5
    return out


def _boxes(tris, lo, hi, c):
    n = [max(1, int(math.ceil((hi[a] - lo[a]) / c - 1e-9))) for a in range(3)]
    nx, ny, nz = n
    # (padded by one all round, so the outside is one connected space)
    X, Y, Z = nx + 2, ny + 2, nz + 2
    grid = bytearray(X * Y * Z)              # 1 = surface, 2 = outside

    def idx(i, j, k):
        return (k * Y + j) * X + i

    def cellof(p, a):
        return min(n[a] - 1, max(0, int((p[a] - lo[a]) / c))) + 1
    for t in tris:
        e = max(math.dist(t[0], t[1]), math.dist(t[1], t[2]), math.dist(t[2], t[0]))
        s = max(1, int(math.ceil(e / (c * 0.5))))
        for u in range(s + 1):
            for v in range(s + 1 - u):
                w0, w1 = u / s, v / s
                w2 = 1.0 - w0 - w1
                p = [w0 * t[0][a] + w1 * t[1][a] + w2 * t[2][a] for a in range(3)]
                grid[idx(cellof(p, 0), cellof(p, 1), cellof(p, 2))] = 1
    # (the outside: flooded from a corner; what it never reaches is closed in, so solid)
    todo = deque([0])
    grid[0] = 2
    while todo:
        q = todo.popleft()
        i = q % X
        j = (q // X) % Y
        k = q // (X * Y)
        for di, dj, dk in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            a, b, d = i + di, j + dj, k + dk
            if 0 <= a < X and 0 <= b < Y and 0 <= d < Z:
                r = idx(a, b, d)
                if not grid[r]:
                    grid[r] = 2
                    todo.append(r)
    solid = lambda i, j, k: grid[idx(i, j, k)] != 2
    used = bytearray(X * Y * Z)
    out = []
    for k in range(1, nz + 1):
        for j in range(1, ny + 1):
            for i in range(1, nx + 1):
                if used[idx(i, j, k)] or not solid(i, j, k):
                    continue
                i2 = i
                while i2 + 1 <= nx and solid(i2 + 1, j, k) and not used[idx(i2 + 1, j, k)]:
                    i2 += 1
                row = lambda jj, kk: all(solid(a, jj, kk) and not used[idx(a, jj, kk)] for a in range(i, i2 + 1))
                j2 = j
                while j2 + 1 <= ny and row(j2 + 1, k):
                    j2 += 1
                k2 = k
                while k2 + 1 <= nz and all(row(b, k2 + 1) for b in range(j, j2 + 1)):
                    k2 += 1
                for kk in range(k, k2 + 1):
                    for jj in range(j, j2 + 1):
                        for ii in range(i, i2 + 1):
                            used[idx(ii, jj, kk)] = 1
                box = [lo[0] + (i - 1) * c, lo[1] + (j - 1) * c, lo[2] + (k - 1) * c,
                       lo[0] + i2 * c, lo[1] + j2 * c, lo[2] + k2 * c]
                b = [min(max(box[a], lo[a % 3]), hi[a % 3]) for a in range(6)]
                # (a flat part (a floor's one face) has no depth: it gets some, downward or either side, so its top stays)
                for a in range(3):
                    if b[a + 3] - b[a] < THIN:
                        if a == 2:
                            b[2] = b[5] - THIN
                        else:
                            m = (b[a] + b[a + 3]) / 2
                            b[a], b[a + 3] = m - THIN / 2, m + THIN / 2
                out.append(tuple(b))
    return out


# ---------- the file ----------

def _node_collision_at(data, o):
    """Where a NiNode-like block's collision reference sits (name, extras, controller, flags, place, then it)."""
    ne = struct.unpack_from('<I', data, o + 4)[0]
    return o + 4 + 4 + 4 * ne + 4 + 4 + 12 + 36 + 4


def _tree_blocks(n):
    """Every collision object in the file: {object: (holder node, [its tree's blocks])}."""
    out = {}
    for i, t in enumerate(n.types):
        b = n.block(i)
        if not b or 'collision' not in b or 'R' not in b:
            continue
        c = b['collision']
        if 0 <= c < len(n.types) and n.types[c].startswith('bhk'):
            tree = meshmerge._collision_tree(n, c)
            if tree is None:
                raise BoxCollError("its collision has blocks Skyforge can't replace")
            out[c] = (i, tree)
    return out


def rebuild(data, f, material='stone'):
    """(new bytes, number of solids): the collision made again from the old one moved by f."""
    convex, tris = pieces(data, f)
    solids = [{'points': p, 'material': material} for p in convex]
    solids += [nifmake.box_solid(*b, material=material) for b in boxes(tris)]
    if not solids:
        raise BoxCollError('it has no solid collision to stretch')
    n = nif.Nif(data)
    trees = _tree_blocks(n)
    old = sorted({k for _h, tree in trees.values() for k in tree})
    # (as many new blocks as the old tree had, at least: a box split in two where there are too few)
    while 3 + len(solids) < len(old):
        k = max(range(len(solids)), key=lambda q: _volume(solids[q]))
        s = solids.pop(k)
        if 'box' not in s:
            solids += [s, dict(s)]
            continue
        b = s['box']
        a = max(range(3), key=lambda q: b[q + 3] - b[q])
        m = (b[a] + b[a + 3]) / 2
        b1, b2 = list(b), list(b)
        b1[a + 3], b2[a] = m, m
        solids += [nifmake.box_solid(*b1, material=material), nifmake.box_solid(*b2, material=material)]
    count = len(n.types)
    slots = old + list(range(count, count + 3 + len(solids) - len(old)))
    obj, body, lst, parts = slots[0], slots[1], slots[2], slots[3:]
    mat = nifmake._material(material)
    new = {obj: ('bhkCollisionObject', struct.pack('<iHi', 0, nifmake.COLLISION_FLAGS, body)),
           body: ('bhkRigidBody', nifmake._rigid_body(lst)),
           lst: ('bhkListShape', struct.pack('<I%di' % len(parts), len(parts), *parts) + struct.pack('<I', mat)
                 + nifmake._PROPERTY * 2 + struct.pack('<I', len(parts)) + b'\0' * (4 * len(parts)))}
    for k, s in zip(parts, solids):
        new[k] = ('bhkConvexVerticesShape', nifmake._convex(s))
    # (the holders: the root carries the new tree, any other node lets its old one go)
    blocks = [bytearray(data[n.offsets[i]:n.offsets[i] + n.sizes[i]]) for i in range(count)]
    for _c, (holder, _tree) in trees.items():
        at = _node_collision_at(data, n.offsets[holder]) - n.offsets[holder]
        struct.pack_into('<i', blocks[holder], at, obj if holder == 0 else -1)
    if 0 not in {h for h, _t in trees.values()}:
        at = _node_collision_at(data, n.offsets[0]) - n.offsets[0]
        struct.pack_into('<i', blocks[0], at, obj)
    types = list(n.types)
    for k, (t, b) in new.items():
        if k < count:
            types[k], blocks[k] = t, bytearray(b)
        else:
            while len(types) <= k:
                types.append(None)
                blocks.append(None)
            types[k], blocks[k] = t, bytearray(b)
    return _write(data, n, types, blocks), len(solids)


def _volume(s):
    if 'box' in s:
        b = s['box']
        return (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2])
    pts = s['points']
    return math.prod(max(p[a] for p in pts) - min(p[a] for p in pts) for a in range(3))


def _write(data, n, types, blocks):
    """The file again with these blocks: the header's type list, block types and sizes made again; strings, the
    header's own lines and the roots after the blocks kept."""
    p = len(nif.HEADER) if hasattr(nif, 'HEADER') else data.index(b'\n') + 1
    head0 = p + 17
    for _ in range(3):                                  # (author, process, export: short strings)
        head0 += 1 + data[head0]
    ntypes = struct.unpack_from('<H', data, head0)[0]
    q = head0 + 2
    for _ in range(ntypes):
        q += 4 + struct.unpack_from('<I', data, q)[0]
    q += 2 * len(n.types) + 4 * len(n.types)            # (block types, sizes)
    strings_part = data[q:n.offsets[0]]                 # (string count, longest, strings, groups)
    tail = data[n.offsets[-1] + n.sizes[-1]:]           # (the roots)
    tlist = []
    for t in types:
        if t not in tlist:
            tlist.append(t)
    out = bytearray(data[:p])
    out += struct.pack('<IBIII', *struct.unpack_from('<IBII', data, p), len(blocks) if False else 0)[:0]
    ver, endian, user = struct.unpack_from('<IBI', data, p)
    bsver = struct.unpack_from('<I', data, p + 13)[0]
    out += struct.pack('<IBIII', ver, endian, user, len(blocks), bsver)
    out += data[p + 17:head0]
    out += struct.pack('<H', len(tlist))
    for t in tlist:
        e = t.encode('ascii')
        out += struct.pack('<I', len(e)) + e
    out += struct.pack('<%dH' % len(types), *(tlist.index(t) for t in types))
    out += struct.pack('<%dI' % len(blocks), *(len(b) for b in blocks))
    out += strings_part
    for b in blocks:
        out += b
    out += tail
    return bytes(out)

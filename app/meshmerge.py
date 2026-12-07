"""Merge into one mesh: several placed statics baked into a single Skyrim SE NIF (World › Merge into one mesh, and
the model a static collection carries).

What the game's statics look like (measured over 1,500 of Skyrim.esm's STAT meshes, 28 Nov 2026): all are NIF
20.2.0.7, user 12, Bethesda version 100, a BSFadeNode root with a BSXFlags extra; every shape is a BSTriShape with
full-precision positions (vertex descriptor 0x0001B00000650407, or ...0003B00007650408 with colours); collision is a
bhkCollisionObject -> bhkRigidBody(T) -> bhkMoppBvTreeShape -> bhkCompressedMeshShape(+Data) on the root (1,247) or on
child nodes (136, BSX 10 or 130).

How a merged mesh is made:
- Shapes: every BSTriShape of every piece, placed by the piece's position, turn and scale (and its own nodes' below
  the root, the root's own transform left out as the game does), its vertices rewritten in the merged mesh's space
  (normals, tangents and bitangents turned with it). Shapes that look the same (the same shader, texture set and
  alpha bytes) are joined into one BSTriShape, split at 65,535 vertices or triangles. Textures stay per shape: each
  merged shape keeps a copy of its source shader, texture set and alpha. Shader controllers and extra data are left
  out (an animated texture stands still).
- Collision: Havok's MOPP code can only be built with Havok's own tools, so a new mesh shape over the merged geometry
  can't be made here without risking the game. Instead each piece's own collision (its bhkCollisionObject tree,
  bytes unchanged) is put on a child NiNode at the piece's place, as the game's own meshes with collision on child
  nodes carry it; BSX 10 (Havok, complex). A piece that isn't at scale 1 keeps no collision (Havok bodies don't
  scale with their node); its name is in the warnings.

merge() returns (nif bytes, info); nif.py reads the result back. Nothing here writes a file."""
import math
import struct

import nif

HEADER = b'Gamebryo File Format, Version 20.2.0.7\n'
DESC_PLAIN = 0x0001B00000650407             # vertex, uv, normal, tangent: 28 bytes
DESC_COLOURS = 0x0003B00007650408           # ... and colours: 32 bytes
MAX = 65535
BSX_HAVOK_COMPLEX = 10

# Havok blocks copied with a piece's collision: where their block references are ((offset, 'ref'|'target'), …),
# measured over the game's statics. A tree holding any other type keeps no collision (said in the warnings).
_COLL_REFS = {
    'bhkCollisionObject': ((0, 'target'), (6, 'ref')),
    'bhkRigidBody': ((0, 'ref'),),
    'bhkRigidBodyT': ((0, 'ref'),),
    'bhkMoppBvTreeShape': ((0, 'ref'),),
    'bhkCompressedMeshShape': ((0, 'target'), (52, 'ref')),
    'bhkCompressedMeshShapeData': (),
    'bhkConvexTransformShape': ((0, 'ref'),),
    'bhkTransformShape': ((0, 'ref'),),
    'bhkConvexVerticesShape': (),
    'bhkBoxShape': (),
    'bhkCapsuleShape': (),
    'bhkSphereShape': (),
    'bhkListShape': None,                   # (its sub-shape count, then their references: _refs_of)
}
_RIGID_SIZE = 250                           # (a rigid body with no constraints: every one of the game's statics' but 43)


def _refs_of(t, data):
    """((offset, 'ref'|'target'), ...) of a Havok block's references."""
    if t == 'bhkListShape':
        n = struct.unpack_from('<I', data, 0)[0]
        return tuple((4 + 4 * j, 'ref') for j in range(n))
    return _COLL_REFS[t]


class MergeError(ValueError):
    pass


# ---------- turning and placing ----------

def euler_matrix(rx, ry, rz):
    """The game's rotation (radians, as a REFR's DATA) as a 3x3 matrix, rows. Matches the Render Window, which sets
    three.js rotation (-rx, -ry, -rz) in XYZ order: R = Rx(-rx) Ry(-ry) Rz(-rz)."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rx_ = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    ry_ = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rz_ = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    return _mul(_mul(rx_, ry_), rz_)


def matrix_euler(R):
    """Back from a matrix to the game's (rx, ry, rz) (the inverse of euler_matrix: three.js's XYZ decomposition)."""
    m13 = max(-1.0, min(1.0, R[0][2]))
    b = math.asin(m13)
    if abs(m13) < 0.9999999:
        a = math.atan2(-R[1][2], R[2][2])
        c = math.atan2(-R[0][1], R[0][0])
    else:
        a = math.atan2(R[2][1], R[1][1])
        c = 0.0
    return (-a, -b, -c)


def _mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _app(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2],
            R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


def compose(outer, inner):
    """(R, t, s) of inner placed inside outer."""
    R1, t1, s1 = outer
    R2, t2, s2 = inner
    p = _app(R1, t2)
    return _mul(R1, R2), tuple(t1[k] + s1 * p[k] for k in range(3)), s1 * s2


I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


# ---------- reading a piece ----------

def _shape_vertices(n, k):
    """A BSTriShape's vertices as [(pos, uv, normal, tangent, bitangent, colour)] and its triangles, with where its
    shader / alpha blocks are. None when it isn't one we can merge (skinned, empty)."""
    d, o = n.data, n.offsets[k]
    r = nif.Reader(d, o)
    b = {}
    nif._av_object(n, r, b)
    r.many('f', 4)
    skin, shader, alpha = r.i32(), r.i32(), r.i32()
    desc = r.u64()
    ntri = r.u16() if n.bsver < 130 else r.u32()
    nv = r.u16()
    size = r.u32()
    if skin >= 0 or not size or not nv:
        return None
    stride = (desc & 0xF) * 4
    flags = desc >> 44
    if not flags & nif.VF_VERTEX:
        return None
    o_uv, o_n, o_t, o_c = (((desc >> s) & 0xF) * 4 for s in (8, 16, 20, 24))
    start = r.p
    un = struct.unpack_from
    verts = []
    for v in range(nv):
        p = start + v * stride
        x, y, z, bx = un('<4f', d, p)
        uv = un('<2e', d, p + o_uv) if flags & nif.VF_UV else (0.0, 0.0)
        if flags & nif.VF_NORMAL:
            nx, ny, nz, by = (c / 127.5 - 1.0 for c in d[p + o_n:p + o_n + 4])
        else:
            nx, ny, nz, by = 0.0, 0.0, 1.0, 0.0
        if flags & nif.VF_TANGENT:
            tx, ty, tz, bz = (c / 127.5 - 1.0 for c in d[p + o_t:p + o_t + 4])
        else:
            tx, ty, tz, bz, bx = 1.0, 0.0, 0.0, 0.0, 0.0
        col = tuple(d[p + o_c:p + o_c + 4]) if flags & nif.VF_COLORS else None
        verts.append(((x, y, z), uv, (nx, ny, nz), (tx, ty, tz), (bx, by, bz), col))
    tris = un('<%dH' % (3 * ntri), d, start + stride * nv)
    return {'verts': verts, 'tris': tris, 'shader': shader, 'alpha': alpha, 'name': b['name']}


def _object_net_end(d, o, lead=0):
    """Where a block's NiObjectNET part (name, extra data list, controller) ends, from o (after `lead` bytes)."""
    p = o + lead + 4
    ne = struct.unpack_from('<I', d, p)[0]
    return p + 4 + 4 * ne + 4


def _look(n, sh, al):
    """A shape's look as bytes we can copy and compare: (shader kind, shader bytes with no name, extras, controller
    or texture set, texture set bytes, alpha bytes)."""
    d = n.data
    out = {'shader': None, 'texset': None, 'alpha': None, 'kind': None}
    if 0 <= sh < len(n.types) and n.types[sh] in ('BSLightingShaderProperty', 'BSEffectShaderProperty'):
        t = n.types[sh]
        o, end = n.offsets[sh], n.offsets[sh] + n.sizes[sh]
        lead = 4 if (t == 'BSLightingShaderProperty' and n.bsver < 130) else 0
        rest_at = _object_net_end(d, o, lead)
        rest = bytearray(d[rest_at:end])
        out['kind'] = t
        out['lead'] = bytes(d[o:o + lead])
        if t == 'BSLightingShaderProperty':
            ts = struct.unpack_from('<i', rest, 24)[0]
            struct.pack_into('<i', rest, 24, -1)
            if 0 <= ts < len(n.types) and n.types[ts] == 'BSShaderTextureSet':
                out['texset'] = bytes(d[n.offsets[ts]:n.offsets[ts] + n.sizes[ts]])
        out['shader'] = bytes(rest)
    if 0 <= al < len(n.types) and n.types[al] == 'NiAlphaProperty':
        o, end = n.offsets[al], n.offsets[al] + n.sizes[al]
        out['alpha'] = bytes(d[_object_net_end(d, o):end])
    return out


def _walk(n, i, xf, seen, out_shapes, out_colls, warn, label):
    """Every shape and collision object below block i, each with its place in the piece (the root's own transform
    left out)."""
    if i in seen or not 0 <= i < len(n.types):
        return
    seen.add(i)
    t = n.types[i]
    if t in nif.NODE_TYPES:
        b = n.block(i)
        if b['flags'] & nif.APP_CULLED:
            return
        here = xf if i == 0 else compose(xf, (b['R'], tuple(b['t']), b['s']))
        if b.get('collision', -1) >= 0:
            out_colls.append((b['collision'], here))
        for c in b['children']:
            _walk(n, c, here, seen, out_shapes, out_colls, warn, label)
    elif t == 'BSTriShape':
        b = n.block(i)
        if b['flags'] & nif.APP_CULLED:
            return
        sv = _shape_vertices(n, i)
        if sv is None:
            return
        sv['xf'] = compose(xf, (b['R'], tuple(b['t']), b['s']))
        sv['look'] = _look(n, sv['shader'], sv['alpha'])
        out_shapes.append(sv)
    elif t in nif.NEW_GEOM or t in nif.OLD_GEOM:
        warn.append('%s: a %s shape was left out (only BSTriShape is merged)' % (label, t))


def _collision_tree(n, root):
    """The blocks of a collision object's tree in order (block indexes), or None when it holds something we don't
    copy."""
    order, todo = [], [root]
    while todo:
        k = todo.pop(0)
        if k in order:
            continue
        t = n.types[k] if 0 <= k < len(n.types) else None
        if t not in _COLL_REFS:
            return None
        if t in ('bhkRigidBody', 'bhkRigidBodyT') and n.sizes[k] != _RIGID_SIZE:
            return None                     # (constraints: they tie to other bodies)
        order.append(k)
        for off, kind in _refs_of(t, n.data[n.offsets[k]:n.offsets[k] + n.sizes[k]]):
            if kind == 'ref':
                v = struct.unpack_from('<i', n.data, n.offsets[k] + off)[0]
                if v >= 0:
                    todo.append(v)
    return order


# ---------- writing ----------

class _Out:
    """A NIF being written: blocks (type, bytes), strings."""

    def __init__(self):
        self.blocks = []
        self.strings = []

    def string(self, s):
        if s is None:
            return -1
        if s not in self.strings:
            self.strings.append(s)
        return self.strings.index(s)

    def add(self, t, data=b''):
        self.blocks.append([t, bytearray(data)])
        return len(self.blocks) - 1

    def bytes(self, author='Skyforge'):
        types = []
        for t, _d in self.blocks:
            if t not in types:
                types.append(t)
        out = bytearray(HEADER)
        out += struct.pack('<IBII', nif.VERSION, 1, 12, len(self.blocks))
        out += struct.pack('<I', 100)
        for s in (author, '', ''):
            b = s.encode('cp1252', 'replace') + b'\0'
            out += struct.pack('<B', len(b)) + b
        out += struct.pack('<H', len(types))
        for t in types:
            out += struct.pack('<I', len(t)) + t.encode('ascii')
        out += struct.pack('<%dH' % len(self.blocks), *(types.index(t) for t, _d in self.blocks))
        out += struct.pack('<%dI' % len(self.blocks), *(len(d) for _t, d in self.blocks))
        enc = [s.encode('cp1252', 'replace') for s in self.strings]
        out += struct.pack('<II', len(enc), max([len(e) for e in enc] or [0]))
        for e in enc:
            out += struct.pack('<I', len(e)) + e
        out += struct.pack('<I', 0)                 # groups
        for _t, d in self.blocks:
            out += d
        out += struct.pack('<Ii', 1, 0)             # one root: block 0
        return bytes(out)


def _av(out, name, flags=14, R=I3, t=(0.0, 0.0, 0.0), s=1.0, extra=(), collision=-1):
    """NiObjectNET + NiAVObject (Bethesda version 100: no properties list)."""
    b = struct.pack('<iI', out.string(name), len(extra)) + struct.pack('<%di' % len(extra), *extra) + struct.pack('<i', -1)
    b += struct.pack('<I3f', flags, *t)
    b += struct.pack('<9f', *(R[i][j] for i in range(3) for j in range(3)))
    b += struct.pack('<fi', s, collision)
    return b


def _b(v):
    return max(0, min(255, int(round((v + 1.0) * 127.5))))


def _norm(v):
    m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


def merge(pieces, read_file, name='Merged'):
    """pieces: [{'model': 'meshes\\...nif', 'p': [x, y, z, rx, ry, rz] from the merged mesh's origin, 's': scale,
    'label': what to call it in warnings}]. read_file(path) -> bytes. Returns (nif bytes, info) with info
    {'shapes', 'verts', 'tris', 'collisions', 'bounds': [min xyz, max xyz], 'warnings'}."""
    warn = []
    groups = {}                     # look key -> {'look', 'parts': [(verts, tris)]}
    colls = []                      # (nif, tree, (R, t, s), label)
    for pc in pieces:
        label = pc.get('label') or pc['model']
        try:
            n = nif.Nif(read_file(pc['model']))
        except FileNotFoundError:
            raise MergeError('%s: its mesh %s isn\'t there' % (label, pc['model']))
        except nif.NifError as e:
            raise MergeError('%s: %s' % (label, e))
        if n.bsver != 100:
            raise MergeError('%s: not a Skyrim SE mesh (Bethesda version %d)' % (label, n.bsver))
        p, s = pc['p'], float(pc.get('s', 1.0))
        place = (euler_matrix(*p[3:6]), tuple(p[:3]), s)
        shapes, cl = [], []
        _walk(n, 0, place, set(), shapes, cl, warn, label)
        for sv in shapes:
            lk = sv['look']
            key = (lk['kind'], lk.get('lead'), lk['shader'], lk['texset'], lk['alpha'])
            groups.setdefault(key, {'look': lk, 'parts': []})['parts'].append(sv)
        for root, xf in cl:
            if abs(xf[2] - 1.0) > 1e-4:
                warn.append('%s: resized, so it keeps no collision' % label)
                continue
            tree = _collision_tree(n, root)
            if tree is None:
                warn.append('%s: its collision is of a kind not copied yet' % label)
                continue
            colls.append((n, tree, xf, label))
    if not groups:
        raise MergeError('Nothing to merge: none of the pieces has a shape that can be merged.')

    out = _Out()
    root = out.add('BSFadeNode')
    bsx = out.add('BSXFlags', struct.pack('<iI', out.string('BSX'), BSX_HAVOK_COMPLEX if colls else 0))
    kids = []
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    nverts = ntris = 0
    for gn, (key, g) in enumerate(groups.items()):
        lk = g['look']
        colours = any(sv['verts'][0][5] is not None for sv in g['parts'])
        chunks, cur_v, cur_t = [], [], []
        for sv in g['parts']:
            R, t, s = sv['xf']
            if len(cur_v) + len(sv['verts']) > MAX or (len(cur_t) + len(sv['tris'])) // 3 > MAX:
                if cur_v:
                    chunks.append((cur_v, cur_t))
                cur_v, cur_t = [], []
                if len(sv['verts']) > MAX:
                    warn.append('a shape with %d vertices was left out' % len(sv['verts']))
                    continue
            base = len(cur_v)
            for pos, uv, nr, tg, bt, col in sv['verts']:
                q = _app(R, pos)
                w = (t[0] + s * q[0], t[1] + s * q[1], t[2] + s * q[2])
                cur_v.append((w, uv, _norm(_app(R, nr)), _norm(_app(R, tg)), _norm(_app(R, bt)), col or (255, 255, 255, 255)))
                for k in range(3):
                    lo[k] = min(lo[k], w[k])
                    hi[k] = max(hi[k], w[k])
            if s < 0 or _det(R) < 0:
                tr = sv['tris']
                cur_t += [x + base for k in range(0, len(tr), 3) for x in (tr[k], tr[k + 2], tr[k + 1])]
            else:
                cur_t += [x + base for x in sv['tris']]
        if cur_v:
            chunks.append((cur_v, cur_t))
        for ck, (vs, ts) in enumerate(chunks):
            shader = alpha = -1
            if lk['kind']:
                at = len(out.blocks)
                shader = out.add(lk['kind'])
                texset = out.add('BSShaderTextureSet', lk['texset']) if lk['texset'] is not None else -1
                rest = bytearray(lk['shader'])
                if lk['kind'] == 'BSLightingShaderProperty':
                    struct.pack_into('<i', rest, 24, texset)
                out.blocks[at][1] = bytearray(lk.get('lead') or b'') + struct.pack('<iIi', out.string(''), 0, -1) + rest
            if lk['alpha'] is not None:
                alpha = out.add('NiAlphaProperty', struct.pack('<iIi', out.string(''), 0, -1) + lk['alpha'])
            kids.append(_shape(out, '%s:%d' % (name, len(kids)), vs, ts, shader, alpha, colours))
            nverts += len(vs)
            ntris += len(ts) // 3
    ncoll = 0
    for n, tree, (R, t, s), label in colls:
        holder = out.add('NiNode')
        new = {k: len(out.blocks) + j for j, k in enumerate(tree)}
        first = new[tree[0]]
        for k in tree:
            data = bytearray(n.data[n.offsets[k]:n.offsets[k] + n.sizes[k]])
            for off, kind in _refs_of(n.types[k], data):
                if kind == 'target':
                    # (the collision object's target is the node it hangs on; a compressed mesh's is the model's ROOT,
                    # as all 8,187 of the game's are, its 498 side-node collisions too. Both had pointed at the side
                    # node, and merged moss boulders built so made Skyrim close while loading a cell, 7 Dec 2026)
                    struct.pack_into('<i', data, off, root if n.types[k] == 'bhkCompressedMeshShape' else holder)
                else:
                    v = struct.unpack_from('<i', data, off)[0]
                    struct.pack_into('<i', data, off, new.get(v, -1))
            out.add(n.types[k], data)
        out.blocks[holder][1] = bytearray(_av(out, 'Collision %d' % ncoll, R=R, t=t, collision=first) +
                                          struct.pack('<II', 0, 0))
        kids.append(holder)
        ncoll += 1
    out.blocks[root][1] = bytearray(_av(out, name, extra=(bsx,)) + struct.pack('<I', len(kids)) +
                                    struct.pack('<%di' % len(kids), *kids) + struct.pack('<I', 0))
    info = {'shapes': len([k for k in kids if out.blocks[k][0] == 'BSTriShape']), 'verts': nverts, 'tris': ntris,
            'collisions': ncoll, 'bounds': [lo, hi], 'warnings': warn}
    return out.bytes(), info


def _det(R):
    return (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) +
            R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]))


def _shape(out, name, vs, ts, shader, alpha, colours):
    lo = [min(v[0][k] for v in vs) for k in range(3)]
    hi = [max(v[0][k] for v in vs) for k in range(3)]
    c = [(lo[k] + hi[k]) / 2 for k in range(3)]
    rad = max(math.sqrt(sum((v[0][k] - c[k]) ** 2 for k in range(3))) for v in vs)
    desc = DESC_COLOURS if colours else DESC_PLAIN
    stride = (desc & 0xF) * 4
    vb = bytearray()
    for pos, uv, nr, tg, bt, col in vs:
        vb += struct.pack('<4f', pos[0], pos[1], pos[2], bt[0])
        vb += struct.pack('<2e', *(max(-65000.0, min(65000.0, u)) for u in uv))
        vb += bytes((_b(nr[0]), _b(nr[1]), _b(nr[2]), _b(bt[1])))
        vb += bytes((_b(tg[0]), _b(tg[1]), _b(tg[2]), _b(bt[2])))
        if colours:
            vb += bytes(col)
    data = _av(out, name)
    data += struct.pack('<4f', c[0], c[1], c[2], rad)
    data += struct.pack('<iii', -1, shader, alpha)
    data += struct.pack('<QHHI', desc, len(ts) // 3, len(vs), stride * len(vs) + 2 * len(ts))
    data += vb + struct.pack('<%dH' % len(ts), *ts)
    data += struct.pack('<I', 0)                    # (no particle data)
    return out.add('BSTriShape', data)


def obnd(info):
    """The record's object bounds (OBND: six int16) round the merged mesh."""
    lo, hi = info['bounds']
    return [int(math.floor(v)) for v in lo] + [int(math.ceil(v)) for v in hi]

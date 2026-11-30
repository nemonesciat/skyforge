"""Converting the original Skyrim's meshes (NIF 20.2.0.7, user 12, Bethesda version 83) to Special Edition's (100),
for Update an old mod (updatemod.py). Bytes in, bytes out: nothing here reads or writes a file.

What differs between the two (NifSkope's nif.xml, checked against the game's own SE meshes, 29 Nov 2026): only
  - the shapes: the old NiTriShape / NiTriStrips + a NiTriShapeData / NiTriStripsData block become one BSTriShape
    holding its vertices packed (positions as floats, then UV as half floats, normal, tangent, colour, skin bytes);
  - NiSkinPartition: SE keeps a skinned shape's vertices in it (one shared buffer, the shape's own layout with bone
    weights as half floats and the skin's own bone numbers, not the partition's), each partition's triangles in the
    shared buffer's numbering, a vertex desc and a copy of the triangles (the game's armour: faces == copy, the
    shape's own vertex/triangle counts 0, global VB 0);
  - NiParticleSystem (and BSStripParticleSystem): the data reference moves after a bound, vertex desc and the far /
    near ushorts, the material list goes (the game's own: bound 0, desc 0x840200004000051, skin -1);
  - the header's Bethesda version.
Every other block is the same bytes in both, so it is copied as it is.

Measured on the game's meshes (SE): the vertex's "tangent" is the direction V grows in and its "bitangent" the one U
grows in (438,008 of 477,341 vertices of 750 meshes); head parts (HDPT models) are BSDynamicTriShape with their
positions in the dynamic list (x, y, z, bitangent x) and no positions in the shared buffer (VF_FULLPREC set,
dynamic size 16); a shader with model-space normals has neither normals nor tangents in its vertices.

The old data blocks are taken out and every reference renumbered when every block in the file is of a kind whose
references are known (`_refs`); otherwise each is left as an empty NiStringExtraData that nothing points at, so
blocks Skyforge can't read keep their numbers (6.5% of 3,000 of the game's meshes would: particle modifiers, blend
interpolators, constraints). BSLODTriShape (tree LOD) stays: SE's own trees still use it.

Checked (tests/oldmod_tests.py): the game's meshes laid out as old ones and converted back give the game's bytes
(statics every byte but a shader's vertex-colour flag; armour all but the shape's bound, which the game leaves 0)."""
import math
import struct

HEADER = b'Gamebryo File Format, Version 20.2.0.7\n'
VERSION = 0x14020007
LE, SE = 83, 100

# vertex attribute flags (desc >> 44)
VF_VERTEX, VF_UV, VF_NORMAL, VF_TANGENT, VF_COLORS, VF_SKINNED, VF_FULLPREC = 0x1, 0x2, 0x8, 0x10, 0x20, 0x40, 0x400
PSYS_DESC = 0x840200004000051               # every particle system in the game's SE meshes

SLSF1_SKINNED = 1 << 1
SLSF1_MODEL_SPACE_NORMALS = 1 << 12
SLSF2_VERTEX_COLORS = 1 << 5

SHAPES = ('NiTriShape', 'NiTriStrips')
DATA = ('NiTriShapeData', 'NiTriStripsData')
PSYS = ('NiParticleSystem', 'BSStripParticleSystem')


class MeshError(ValueError):
    pass


# ---------- the file ----------

class File:
    """Header fields kept as they are, block types and bytes, roots."""

    def __init__(self):
        self.user = 12
        self.bsver = LE
        self.names = b''            # author, process script, export script: short strings, raw
        self.types = []             # per block
        self.blocks = []            # per block: bytes
        self.strings = []           # the header's string table, raw bytes each
        self.groups = []
        self.roots = []


def read(data):
    if not data.startswith(HEADER):
        raise MeshError('not a 20.2.0.7 mesh')
    p = len(HEADER)
    version, _endian, user, n, bsver = struct.unpack_from('<IBIII', data, p)
    p += 17
    if version != VERSION:
        raise MeshError('version %08X' % version)
    f = File()
    f.user, f.bsver = user, bsver
    if bsver >= 130:
        raise MeshError("Bethesda version %d is not Skyrim's" % bsver)
    start = p
    for _ in range(3):                          # author, process script, export script
        p += 1 + data[p]
    f.names = bytes(data[start:p])
    nt = struct.unpack_from('<H', data, p)[0]
    p += 2
    names = []
    for _ in range(nt):
        ln = struct.unpack_from('<I', data, p)[0]
        names.append(bytes(data[p + 4:p + 4 + ln]).decode('cp1252'))
        p += 4 + ln
    idx = struct.unpack_from('<%dH' % n, data, p)
    p += 2 * n
    sizes = struct.unpack_from('<%dI' % n, data, p)
    p += 4 * n
    ns, _longest = struct.unpack_from('<II', data, p)
    p += 8
    for _ in range(ns):
        ln = struct.unpack_from('<I', data, p)[0]
        f.strings.append(bytes(data[p + 4:p + 4 + ln]))
        p += 4 + ln
    ng = struct.unpack_from('<I', data, p)[0]
    f.groups = list(struct.unpack_from('<%dI' % ng, data, p + 4))
    p += 4 + 4 * ng
    for k in range(n):
        f.types.append(names[idx[k] & 0x7FFF])
        f.blocks.append(bytes(data[p:p + sizes[k]]))
        p += sizes[k]
    if p + 4 > len(data):
        raise MeshError('blocks run past the end of the file')
    nr = struct.unpack_from('<I', data, p)[0]
    f.roots = list(struct.unpack_from('<%di' % nr, data, p + 4))
    return f


def write(f):
    out = [HEADER, struct.pack('<IBIII', VERSION, 1, f.user, len(f.blocks), f.bsver), f.names]
    types, tix = [], {}
    for t in f.types:
        if t not in tix:
            tix[t] = len(types)
            types.append(t)
    out.append(struct.pack('<H', len(types)))
    for t in types:
        b = t.encode('cp1252')
        out.append(struct.pack('<I', len(b)) + b)
    out.append(struct.pack('<%dH' % len(f.types), *[tix[t] for t in f.types]))
    out.append(struct.pack('<%dI' % len(f.blocks), *[len(b) for b in f.blocks]))
    out.append(struct.pack('<II', len(f.strings), max([len(s) for s in f.strings] or [0])))
    for s in f.strings:
        out.append(struct.pack('<I', len(s)) + s)
    out.append(struct.pack('<I', len(f.groups)) + struct.pack('<%dI' % len(f.groups), *f.groups))
    out += f.blocks
    out.append(struct.pack('<I%di' % len(f.roots), len(f.roots), *f.roots))
    return b''.join(out)


def version_of(data):
    """(user version, Bethesda version) of a mesh's header, or None when it isn't a 20.2.0.7 file."""
    if not data.startswith(HEADER) or len(data) < len(HEADER) + 17:
        return None
    _v, _e, user, _n, bsver = struct.unpack_from('<IBIII', data, len(HEADER))
    return user, bsver


# ---------- reading the blocks that change ----------

class _R:
    __slots__ = ('d', 'p')

    def __init__(self, d, p=0):
        self.d, self.p = d, p

    def take(self, fmt):
        v = struct.unpack_from('<' + fmt, self.d, self.p)
        self.p += struct.calcsize('<' + fmt)
        return v

    def one(self, fmt):
        return self.take(fmt)[0]


def _av_end(d):
    """Where NiAVObject's fields end in a block (name, extra list, controller, flags, transform, collision: the same
    in both versions, since Bethesda version 34 dropped the property list)."""
    ne = struct.unpack_from('<I', d, 4)[0]
    return 4 + 4 + 4 * ne + 4 + 4 + 12 + 36 + 4 + 4


def _av_refs(d):
    """Offsets of the block references in NiAVObject's part."""
    ne = struct.unpack_from('<I', d, 4)[0]
    offs = [8 + 4 * k for k in range(ne)]
    c = 8 + 4 * ne
    return offs + [c, c + 4 + 4 + 12 + 36 + 4], _av_end(d)


def geometry(d):
    """An old shape's fields after NiAVObject: data, skin, material list, shader, alpha (+ BSLODTriShape's sizes)."""
    r = _R(d, _av_end(d))
    g = {'av': d[:r.p]}
    g['data'], g['skin'] = r.take('ii')
    nm = r.one('I')
    g['materials'] = d[r.p - 4:r.p + 8 * nm + 5]
    r.p += 8 * nm + 4 + 1
    g['shader'], g['alpha'] = r.take('ii')
    g['end'] = r.p
    return g


def shape_data(d, strips):
    """NiTriShapeData / NiTriStripsData: positions, normals, tangents, bitangents, colours, UV, triangles."""
    r = _R(d)
    r.one('i')                                  # group ID
    n = r.one('H')
    r.take('BB')                                # keep, compress flags
    g = {'n': n}
    g['verts'] = r.take('%df' % (3 * n)) if r.one('B') else ()
    bsflags = r.one('H')
    r.one('I')                                  # material CRC
    g['normals'] = g['tangents'] = g['bitangents'] = ()
    if r.one('B'):
        g['normals'] = r.take('%df' % (3 * n))
        if bsflags & 0x1000:
            g['tangents'] = r.take('%df' % (3 * n))
            g['bitangents'] = r.take('%df' % (3 * n))
    g['sphere'] = r.take('4f')
    g['colors'] = r.take('%df' % (4 * n)) if r.one('B') else ()
    g['uv'] = r.take('%df' % (2 * n)) if bsflags & 1 else ()
    if bsflags & 0x3E:
        r.p += 8 * n * ((bsflags & 0x3E) >> 1)  # (more UV sets: Skyrim draws only the first)
    r.one('H')                                  # consistency
    g['additional'] = r.one('i')
    ntri = r.one('H')
    tris = []
    if not strips:
        r.one('I')                              # triangle points
        if r.one('B'):
            tris = list(r.take('%dH' % (3 * ntri)))
        for _ in range(r.one('H')):             # match groups
            r.p += 2 * r.one('H')
    else:
        lengths = r.take('%dH' % r.one('H'))
        if r.one('B'):
            for ln in lengths:
                tris += _unstrip(r.take('%dH' % ln))
    if r.p != len(d):
        raise MeshError('shape data read %d bytes of %d' % (r.p, len(d)))
    g['tris'] = tris
    return g


def _unstrip(s):
    out = []
    for k in range(len(s) - 2):
        a, b, c = s[k], s[k + 1], s[k + 2]
        if a == b or b == c or a == c:
            continue
        out += (a, b, c) if k % 2 == 0 else (a, c, b)
    return out


def old_partition(d):
    """The original Skyrim's NiSkinPartition: per partition its bones, vertex map, weights, triangles (in its own
    vertex numbering) and bone indices."""
    r = _R(d)
    parts = []
    for _ in range(r.one('I')):
        nv, nt, nb, ns, nw = r.take('5H')
        p = {'nv': nv, 'nw': nw, 'bones': list(r.take('%dH' % nb))}
        p['vmap'] = list(r.take('%dH' % nv)) if r.one('B') else list(range(nv))
        p['weights'] = r.take('%df' % (nv * nw)) if r.one('B') else None
        lengths = r.take('%dH' % ns)
        tris = []
        if r.one('B'):
            if ns:
                for ln in lengths:
                    tris += _unstrip(r.take('%dH' % ln))
            else:
                tris = list(r.take('%dH' % (3 * nt)))
        p['tris'] = tris
        p['bidx'] = bytes(r.take('%dB' % (nv * nw))) if r.one('B') else None
        p['unknown'] = r.take('BB')
        parts.append(p)
    if r.p != len(d):
        raise MeshError('skin partition read %d bytes of %d' % (r.p, len(d)))
    return parts


# ---------- vertices ----------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _unit(v):
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / ln, v[1] / ln, v[2] / ln) if ln > 1e-12 else (0.0, 0.0, 0.0)


def tangent_space(pos, uv, normals, tris):
    """(tangents, bitangents) per vertex, as the game keeps them: tangent = the way V grows, bitangent = the way U
    grows, each made square to the normal."""
    n = len(pos)
    T = [[0.0, 0.0, 0.0] for _ in range(n)]
    B = [[0.0, 0.0, 0.0] for _ in range(n)]
    for k in range(0, len(tris) - 2, 3):
        i1, i2, i3 = tris[k], tris[k + 1], tris[k + 2]
        x1, x2 = _sub(pos[i2], pos[i1]), _sub(pos[i3], pos[i1])
        s1, s2 = uv[i2][0] - uv[i1][0], uv[i3][0] - uv[i1][0]
        t1, t2 = uv[i2][1] - uv[i1][1], uv[i3][1] - uv[i1][1]
        r = 1.0 if s1 * t2 - s2 * t1 >= 0 else -1.0
        sdir = _unit(tuple((t2 * x1[j] - t1 * x2[j]) * r for j in range(3)))
        tdir = _unit(tuple((s1 * x2[j] - s2 * x1[j]) * r for j in range(3)))
        for i in (i1, i2, i3):
            for j in range(3):
                T[i][j] += tdir[j]
                B[i][j] += sdir[j]
    tan, bit = [], []
    for i in range(n):
        nn = normals[i]
        out = []
        for v in (T[i], B[i]):
            d = v[0] * nn[0] + v[1] * nn[1] + v[2] * nn[2]
            v = _unit((v[0] - nn[0] * d, v[1] - nn[1] * d, v[2] - nn[2] * d))
            if v == (0.0, 0.0, 0.0):            # (no UV to go by: any direction square to the normal)
                a = (1.0, 0.0, 0.0) if abs(nn[0]) < 0.9 else (0.0, 1.0, 0.0)
                d = a[0] * nn[0] + a[1] * nn[1] + a[2] * nn[2]
                v = _unit((a[0] - nn[0] * d, a[1] - nn[1] * d, a[2] - nn[2] * d))
            out.append(v)
        tan.append(out[0])
        bit.append(out[1])
    return tan, bit


def _b(x):
    """A -1..1 value as the game's unsigned byte."""
    v = int(round((x + 1.0) * 127.5))
    return 0 if v < 0 else 255 if v > 255 else v


def _h(x):
    return max(-65504.0, min(65504.0, x)) if x == x else 0.0


def layout(uv, normals, tangents, colors, skinned, dynamic=False):
    """(vertex desc, stride, offsets) for the attributes a shape has. A dynamic shape (head parts) keeps no positions
    in the buffer."""
    flags, off = 0, 0
    o = {}
    if not dynamic:
        flags |= VF_VERTEX
        o['p'] = 0
        off = 16
    for key, have, size, flag in (('uv', uv, 4, VF_UV), ('n', normals, 4, VF_NORMAL), ('t', tangents, 4, VF_TANGENT),
                                  ('c', colors, 4, VF_COLORS), ('s', skinned, 12, VF_SKINNED)):
        if have:
            o[key] = off
            off += size
            flags |= flag
    if dynamic:
        flags |= VF_FULLPREC
    desc = (off // 4) | ((4 if dynamic else 0) << 4)
    for key, shift in (('uv', 8), ('n', 16), ('t', 20), ('c', 24), ('s', 28)):
        if key in o:
            desc |= (o[key] // 4) << shift
    return desc | (flags << 44), off, o


def pack_vertices(pos, uv, normals, tangents, bitangents, colors, skin, dynamic=False):
    """The packed vertex buffer (and desc). skin: per vertex ((4 weights), (4 bone indices)) or None."""
    desc, stride, o = layout(uv, normals, tangents, colors, skin is not None, dynamic)
    n = len(pos)
    buf = bytearray(stride * n)
    pk = struct.pack_into
    for i in range(n):
        p = i * stride
        bt = bitangents[i] if bitangents else (0.0, 0.0, 0.0)
        if 'p' in o:
            x, y, z = pos[i]
            pk('<4f', buf, p, x, y, z, bt[0])
        if 'uv' in o:
            pk('<2e', buf, p + o['uv'], _h(uv[i][0]), _h(uv[i][1]))
        if 'n' in o:
            nn = normals[i]
            pk('<4B', buf, p + o['n'], _b(nn[0]), _b(nn[1]), _b(nn[2]), _b(bt[1]))
        if 't' in o:
            t = tangents[i]
            pk('<4B', buf, p + o['t'], _b(t[0]), _b(t[1]), _b(t[2]), _b(bt[2]))
        if 'c' in o:
            c = colors[i]
            pk('<4B', buf, p + o['c'], *[max(0, min(255, int(round(x * 255)))) for x in c])
        if 's' in o:
            w, bi = skin[i]
            pk('<4e4B', buf, p + o['s'], w[0], w[1], w[2], w[3], *bi)
    return desc, bytes(buf)


def _sphere(pos):
    """Centre of the box round the points and the farthest point's distance from it."""
    if not pos:
        return (0.0, 0.0, 0.0, 0.0)
    c = [(min(p[k] for p in pos) + max(p[k] for p in pos)) / 2 for k in range(3)]
    r = max(math.sqrt(sum((p[k] - c[k]) ** 2 for k in range(3))) for p in pos)
    return (c[0], c[1], c[2], r)


# ---------- block references, for taking blocks out ----------

_NODES = {'NiNode', 'BSFadeNode', 'BSFaceGenNiNode', 'BSLeafAnimNode', 'BSOrderedNode', 'BSValueNode',
          'BSMultiBoundNode', 'NiBillboardNode', 'NiSwitchNode', 'BSBlastNode', 'BSDamageStage', 'BSRangeNode',
          'BSDebrisNode', 'BSTreeNode', 'BSMasterParticleSystem', 'NiLODNode'}
_NO_REFS = {'BSShaderTextureSet', 'NiSkinData', 'NiSkinPartition', 'BSXFlags', 'NiStringExtraData',
            'NiIntegerExtraData', 'NiBooleanExtraData', 'NiFloatExtraData', 'NiStringsExtraData', 'NiBinaryExtraData',
            'BSBound', 'BSInvMarker', 'BSFurnitureMarkerNode', 'BSFurnitureMarker', 'BSBehaviorGraphExtraData',
            'NiTextKeyExtraData', 'BSDecalPlacementVectorExtraData', 'BSBoneLODExtraData', 'BSClothExtraData',
            'bhkCompressedMeshShapeData', 'bhkConvexVerticesShape', 'bhkBoxShape', 'bhkCapsuleShape',
            'bhkSphereShape', 'BSMultiBoundOBB', 'BSMultiBoundAABB', 'BSMultiBoundSphere'}
# Havok blocks: offsets of their references (measured over the game's statics in meshmerge.py)
_HAVOK = {'bhkCollisionObject': (0, 6), 'bhkSPCollisionObject': (0, 6), 'bhkBlendCollisionObject': (0, 6),
          'bhkMoppBvTreeShape': (0,), 'bhkCompressedMeshShape': (0, 52), 'bhkConvexTransformShape': (0,),
          'bhkTransformShape': (0,), 'bhkSimpleShapePhantom': (0,), 'BSMultiBound': (0,)}


# controllers (NiTimeController: next controller @0, flags, frequency, phase, start, stop, target @22; a single-
# interpolator one adds its interpolator @26) and interpolators (their data): (offsets, size the block must have)
_SINGLE = {'BSEffectShaderPropertyFloatController': 34, 'BSEffectShaderPropertyColorController': 34,
           'BSLightingShaderPropertyFloatController': 34, 'BSLightingShaderPropertyColorController': 34,
           'NiFloatExtraDataController': 34, 'NiTransformController': 30, 'NiVisController': 30,
           'NiAlphaController': 30, 'BSNiAlphaPropertyTestRefController': 30}
_INTERP = {'NiFloatInterpolator': (4, 8), 'NiBoolInterpolator': (1, 5), 'NiBoolTimelineInterpolator': (1, 5),
           'NiPoint3Interpolator': (12, 16), 'NiTransformInterpolator': (32, 36)}
_KEY_DATA = {'NiFloatData', 'NiBoolData', 'NiPosData', 'NiTransformData', 'NiColorData', 'NiKeyframeData'}


def _anim_refs(t, d):
    """Offsets of the references in an animation block, None when its layout isn't the expected one."""
    if t in _SINGLE:
        return [0, 22, 26] if len(d) == _SINGLE[t] else None
    if t in _INTERP:
        at, size = _INTERP[t]
        return [at] if len(d) == size else None
    if t == 'NiMultiTargetTransformController':
        n = struct.unpack_from('<H', d, 26)[0]
        return [0, 22] + [28 + 4 * k for k in range(n)] if len(d) == 28 + 4 * n else None
    if t == 'NiControllerManager':
        n = struct.unpack_from('<I', d, 27)[0]
        return [0, 22] + [31 + 4 * k for k in range(n)] + [31 + 4 * n] if len(d) == 35 + 4 * n else None
    if t == 'NiControllerSequence':
        n = struct.unpack_from('<I', d, 4)[0]
        e = 12 + 29 * n
        if len(d) < e + 34:
            return None
        na = struct.unpack_from('<H', d, e + 32)[0]     # (anim note arrays: refs)
        if len(d) != e + 34 + 4 * na:
            return None
        offs = []
        for k in range(n):
            offs += [12 + 29 * k, 16 + 29 * k]          # (interpolator, controller)
        return offs + [e + 4, e + 24] + [e + 34 + 4 * k for k in range(na)]     # (text keys, manager, notes)
    if t == 'NiDefaultAVObjectPalette':
        offs, p = [0], 8
        for _ in range(struct.unpack_from('<I', d, 4)[0]):
            p += 4 + struct.unpack_from('<I', d, p)[0]
            offs.append(p)
            p += 4
        return offs if p == len(d) else None
    return None


def _refs(t, d):
    """Offsets of every block reference in a block, or None for a kind whose references aren't known here."""
    if t in _NO_REFS or t in _KEY_DATA:
        return []
    if t in _SINGLE or t in _INTERP or t in ('NiMultiTargetTransformController', 'NiControllerManager',
                                             'NiControllerSequence', 'NiDefaultAVObjectPalette'):
        return _anim_refs(t, d)
    if t in DATA:
        # (its 'additional data' reference is -1 in Skyrim's meshes; one that isn't isn't renumbered here)
        return [] if shape_data(d, t == 'NiTriStripsData')['additional'] < 0 else None
    if t in _HAVOK:
        return list(_HAVOK[t])
    if t in ('bhkRigidBody', 'bhkRigidBodyT'):
        return [0] if len(d) == 250 else None    # (250 bytes: no constraints)
    if t == 'bhkListShape':
        n = struct.unpack_from('<I', d, 0)[0]
        return [4 + 4 * k for k in range(n)]
    if t in ('NiAlphaProperty', 'BSEffectShaderProperty', 'BSWaterShaderProperty', 'BSSkyShaderProperty',
             'BSLightingShaderProperty'):
        lead = 4 if t == 'BSLightingShaderProperty' else 0
        ne = struct.unpack_from('<I', d, lead + 4)[0]
        offs = [lead + 8 + 4 * k for k in range(ne)] + [lead + 8 + 4 * ne]
        if t == 'BSLightingShaderProperty':
            offs.append(lead + 8 + 4 * ne + 4 + 8 + 16)     # texture set
        return offs
    if t in ('NiSkinInstance', 'BSDismemberSkinInstance'):
        nb = struct.unpack_from('<I', d, 12)[0]
        return [0, 4, 8] + [16 + 4 * k for k in range(nb)]
    if t in _NODES:
        offs, p = _av_refs(d)
        nc = struct.unpack_from('<I', d, p)[0]
        offs += [p + 4 + 4 * k for k in range(nc)]
        p += 4 + 4 * nc
        ne = struct.unpack_from('<I', d, p)[0]
        offs += [p + 4 + 4 * k for k in range(ne)]
        p += 4 + 4 * ne
        if t == 'BSMultiBoundNode':
            offs.append(p)
        elif t == 'NiLODNode':
            offs.append(p + 6)
        elif t == 'BSMasterParticleSystem':
            n = struct.unpack_from('<I', d, p + 2)[0]
            offs += [p + 6 + 4 * k for k in range(n)]
        elif t == 'BSTreeNode':
            n1 = struct.unpack_from('<I', d, p)[0]
            offs += [p + 4 + 4 * k for k in range(n1)]
            q = p + 4 + 4 * n1
            n2 = struct.unpack_from('<I', d, q)[0]
            offs += [q + 4 + 4 * k for k in range(n2)]
        return offs
    if t in ('BSTriShape', 'BSDynamicTriShape', 'BSMeshLODTriShape'):
        offs, p = _av_refs(d)
        return offs + [p + 16, p + 20, p + 24]
    if t == 'BSLODTriShape':
        offs, p = _av_refs(d)
        g = geometry(d)
        return offs + [p, p + 4, g['end'] - 8, g['end'] - 4]
    if t in PSYS:
        offs, p = _av_refs(d)
        # (SE layout: bound, skin, shader, alpha, desc, far/near, data, world space, modifiers)
        q = p + 16
        offs += [q, q + 4, q + 8]
        q += 12 + 8 + 8
        offs.append(q)
        nm = struct.unpack_from('<I', d, q + 5)[0]
        return offs + [q + 9 + 4 * k for k in range(nm)]
    return None


# ---------- converting ----------

class Result:
    def __init__(self):
        self.shapes = 0             # shapes made into BSTriShape / BSDynamicTriShape
        self.skinned = 0
        self.particles = 0
        self.kept = []              # (what, why): shapes left as they were
        self.placeholders = 0       # old data blocks left as empty extra data (blocks whose references aren't known)


def _shader_flags_at(t, d):
    """Offset of shader flags 1 (flags 2 follow) in a shader property, or None."""
    if t == 'BSLightingShaderProperty':
        ne = struct.unpack_from('<I', d, 8)[0]
        return 4 + 4 + 4 + 4 * ne + 4
    if t == 'BSEffectShaderProperty':
        ne = struct.unpack_from('<I', d, 4)[0]
        return 4 + 4 + 4 * ne + 4
    return None


def convert(data, head_part=False):
    """(SE mesh bytes, Result) for an original Skyrim mesh (Bethesda version 83). head_part: the mesh is a head part
    (hair, eyes, brows... a HDPT's model) or a FaceGen head: its shapes become BSDynamicTriShape as the game's are.
    Raises MeshError for a mesh this can't convert (it is then copied as it is)."""
    f = read(data)
    if f.bsver != LE:
        raise MeshError('Bethesda version %d, not the original Skyrim\'s 83' % f.bsver)
    res = Result()
    types, blocks = list(f.types), list(f.blocks)
    gone = set()                                # old data blocks no longer used
    shader_users = {}                           # shader block -> [has colours] of its shapes
    skinned_shaders = set()
    msn = set()
    for i, t in enumerate(types):
        if t not in SHAPES:
            continue
        g = geometry(blocks[i])
        sh = g['shader']
        if 0 <= sh < len(types):
            at = _shader_flags_at(types[sh], blocks[sh])
            if at is not None and types[sh] == 'BSLightingShaderProperty':
                if struct.unpack_from('<I', blocks[sh], at)[0] & SLSF1_MODEL_SPACE_NORMALS:
                    msn.add(sh)
    for i, t in enumerate(list(types)):
        if t in PSYS:
            blocks[i] = _particles(blocks[i])
            res.particles += 1
            continue
        if t not in SHAPES:
            continue
        g = geometry(blocks[i])
        if g['end'] != len(blocks[i]):
            raise MeshError('%s block %d: %d bytes left over' % (t, i, len(blocks[i]) - g['end']))
        ctl = struct.unpack_from('<i', g['av'], 8 + 4 * struct.unpack_from('<I', g['av'], 4)[0])[0]
        if 0 <= ctl < len(types) and types[ctl] == 'NiGeomMorpherController':
            res.kept.append((_name(f, g['av']), 'morph animation (NiGeomMorpherController): left as NiTriShape'))
            continue
        di = g['data']
        if not (0 <= di < len(types)) or types[di] not in DATA:
            res.kept.append((_name(f, g['av']), 'no shape data'))
            continue
        sd = shape_data(blocks[di], types[di] == 'NiTriStripsData')
        n = sd['n']
        pos = [tuple(sd['verts'][3 * k:3 * k + 3]) for k in range(n)] if sd['verts'] else [(0.0, 0.0, 0.0)] * n
        uv = [tuple(sd['uv'][2 * k:2 * k + 2]) for k in range(n)] if sd['uv'] else None
        normals = [tuple(sd['normals'][3 * k:3 * k + 3]) for k in range(n)] if sd['normals'] else None
        colors = [tuple(sd['colors'][4 * k:4 * k + 4]) for k in range(n)] if sd['colors'] else None
        sh = g['shader']
        sht = types[sh] if 0 <= sh < len(types) else None
        tangents = bitangents = None
        if sh in msn:
            normals = None                      # (model-space normals: the normal map holds them; the game keeps none)
            if sd['bitangents']:                # (but the 4 bytes after a position hold the old bitangent's x, as the game's)
                bitangents = [tuple(sd['bitangents'][3 * k:3 * k + 3]) for k in range(n)]
        elif normals and uv and sht == 'BSLightingShaderProperty':
            if sd['tangents']:
                # (the old arrays are the same two: the old 'tangents' run the way V grows, like SE's tangent)
                tangents = [tuple(sd['tangents'][3 * k:3 * k + 3]) for k in range(n)]
                bitangents = [tuple(sd['bitangents'][3 * k:3 * k + 3]) for k in range(n)]
            else:
                tangents, bitangents = tangent_space(pos, uv, normals, sd['tris'])
        tris = sd['tris']
        if n > 65535 or len(tris) // 3 > 65535:
            res.kept.append((_name(f, g['av']), 'too many vertices'))
            continue
        skin = g['skin']
        dynamic = head_part and skin >= 0
        if skin >= 0:
            if not (0 <= skin < len(types)) or types[skin] not in ('NiSkinInstance', 'BSDismemberSkinInstance'):
                raise MeshError('%s block %d: skin %d is not a skin instance' % (t, i, skin))
            pi = struct.unpack_from('<i', blocks[skin], 4)[0]
            if not (0 <= pi < len(types)) or types[pi] != 'NiSkinPartition':
                raise MeshError('skinned shape without a skin partition')
            parts = old_partition(blocks[pi])
            weights = [((0.0, 0.0, 0.0, 0.0), (0, 0, 0, 0))] * n
            done = set()
            for p in parts:
                nw = p['nw']
                if nw > 4:
                    raise MeshError('more than 4 bones a vertex (%d)' % nw)
                for li, gi in enumerate(p['vmap']):
                    if gi in done or gi >= n:
                        continue
                    done.add(gi)            # (a vertex in two partitions takes the first one's, as the game's)
                    w = list(p['weights'][li * nw:(li + 1) * nw]) if p['weights'] else [1.0] + [0.0] * (nw - 1)
                    bi = list(p['bidx'][li * nw:(li + 1) * nw]) if p['bidx'] else list(range(nw))
                    # (the shared buffer names the skin's own bones: the partition's list looked up, as the game's
                    # armour has it (falmer02: 3,605 of 3,605 weights), so a vertex two partitions share agrees)
                    bi = [p['bones'][x] if x < len(p['bones']) else 0 for x in bi]
                    if max(bi + [0]) > 255:
                        raise MeshError('more than 256 bones')
                    weights[gi] = (tuple(w + [0.0] * (4 - nw)), tuple(bi + [0] * (4 - nw)))
            desc, vbuf = pack_vertices(pos, uv, normals, tangents, bitangents, colors, weights, dynamic)
            blocks[pi] = _new_partition(parts, desc, vbuf, n)
            res.skinned += 1
            if 0 <= sh < len(types):
                skinned_shaders.add(sh)
            # (the game's: no vertices or counts in the shape itself; a head part keeps its positions in the shape)
            body = _shape(g, _sphere_of(sd, pos), desc, 0, n if dynamic else 0, b'', [],
                          pos if dynamic else None, bitangents)
        else:
            desc, vbuf = pack_vertices(pos, uv, normals, tangents, bitangents, colors, None)
            body = _shape(g, _sphere_of(sd, pos), desc, len(tris) // 3, n, vbuf, tris, None, None)
        types[i] = 'BSDynamicTriShape' if dynamic else 'BSTriShape'
        blocks[i] = body
        gone.add(di)
        res.shapes += 1
        if 0 <= sh < len(types):
            shader_users.setdefault(sh, []).append(bool(colors))
    # shaders: the vertex colours flag only where the shapes have colours, skinned set on skinned shapes' shaders
    for sh, users in shader_users.items():
        at = _shader_flags_at(types[sh], blocks[sh])
        if at is None:
            continue
        f1, f2 = struct.unpack_from('<II', blocks[sh], at)
        if not any(users):
            f2 &= ~SLSF2_VERTEX_COLORS
        if sh in skinned_shaders:
            f1 |= SLSF1_SKINNED
        b = bytearray(blocks[sh])
        struct.pack_into('<II', b, at, f1, f2)
        blocks[sh] = bytes(b)
    # still used by something kept (a morphing NiTriShape, BSLODTriShape)?
    for i, t in enumerate(types):
        if t in SHAPES or t == 'BSLODTriShape':
            gone.discard(geometry(blocks[i])['data'])
    f.types, f.blocks, f.bsver = types, blocks, SE
    if gone:
        _take_out(f, gone, res)
    return write(f), res


def _sphere_of(sd, pos):
    s = sd['sphere']
    return s if s[3] > 0 else _sphere(pos)


def _name(f, av):
    i = struct.unpack_from('<i', av, 0)[0]
    return f.strings[i].decode('cp1252', 'replace') if 0 <= i < len(f.strings) else '(no name)'


def _shape(g, sphere, desc, ntris, nverts, vbuf, tris, dyn_pos, bitangents):
    """A BSTriShape (or BSDynamicTriShape when dyn_pos is given) after the old shape's NiAVObject bytes."""
    out = [g['av'], struct.pack('<4f', *sphere), struct.pack('<iii', g['skin'], g['shader'], g['alpha']),
           struct.pack('<Q', desc)]
    size = len(vbuf) + 2 * len(tris) if vbuf else 0
    out.append(struct.pack('<HHI', ntris, nverts, size))
    if size:
        out.append(vbuf)
        out.append(struct.pack('<%dH' % len(tris), *tris))
    out.append(struct.pack('<I', 0))            # particle data size
    if dyn_pos:
        out.append(struct.pack('<I', 16 * len(dyn_pos)))
        bx = [b[0] for b in bitangents] if bitangents else [0.0] * len(dyn_pos)
        out.append(b''.join(struct.pack('<4f', p[0], p[1], p[2], x) for p, x in zip(dyn_pos, bx)))
    return b''.join(out)


def _new_partition(parts, desc, vbuf, n):
    """SE's NiSkinPartition: the shared buffer, then each partition with its triangles in the buffer's numbering."""
    stride = (desc & 0xF) * 4
    out = [struct.pack('<IIIQ', len(parts), len(vbuf), stride, desc), vbuf]
    for p in parts:
        nw = p['nw']
        vmap = p['vmap']
        glob = [vmap[x] for x in p['tris'] if x < len(vmap)]
        glob = glob[:len(glob) - len(glob) % 3]
        nt = len(glob) // 3
        w = p['weights'] or [1.0 if k % nw == 0 else 0.0 for k in range(len(vmap) * nw)]
        bidx = p['bidx'] or bytes(k % nw for k in range(len(vmap) * nw))
        out.append(struct.pack('<5H', len(vmap), nt, len(p['bones']), 0, nw))
        out.append(struct.pack('<%dH' % len(p['bones']), *p['bones']))
        out.append(struct.pack('<B%dH' % len(vmap), 1, *vmap))
        out.append(struct.pack('<B%df' % len(w), 1, *w))
        tri = struct.pack('<%dH' % len(glob), *glob)
        out.append(b'\x01' + tri)               # faces (the game's: the same as the copy)
        out.append(b'\x01' + bytes(bidx))
        out.append(struct.pack('<BBQ', 0, 0, desc))
        out.append(tri)
    return b''.join(out)


def _particles(d):
    """A particle system in SE's layout: bound, skin, shader, alpha, vertex desc, far/near, data, the rest."""
    g = geometry(d)
    r = _R(d, g['end'])
    fn = r.take('4H')
    rest = d[r.p:]
    return b''.join([g['av'], struct.pack('<4f', 0, 0, 0, 0), struct.pack('<iii', g['skin'], g['shader'], g['alpha']),
                     struct.pack('<Q', PSYS_DESC), struct.pack('<4H', *fn), struct.pack('<i', g['data']), rest])


def _take_out(f, gone, res):
    """Take the old data blocks out and renumber every reference; when a block's references aren't known, leave each
    as an empty NiStringExtraData instead (nothing points at it)."""
    offs = []
    for t, d in zip(f.types, f.blocks):
        o = _refs(t, d)
        if o is None:
            offs = None
            break
        offs.append(o)
    if offs is None:
        for i in gone:
            f.types[i] = 'NiStringExtraData'
            f.blocks[i] = struct.pack('<ii', -1, -1)
        res.placeholders += len(gone)
        return
    new, k = [], 0
    for i in range(len(f.blocks)):
        new.append(-1 if i in gone else k)
        k += i not in gone
    types, blocks = [], []
    for i, (t, d, o) in enumerate(zip(f.types, f.blocks, offs)):
        if i in gone:
            continue
        if o:
            b = bytearray(d)
            for at in o:
                v = struct.unpack_from('<i', b, at)[0]
                if v >= 0:
                    if v >= len(new) or new[v] < 0:
                        raise MeshError('%s block %d points at a block taken out' % (t, i))
                    struct.pack_into('<i', b, at, new[v])
            d = bytes(b)
        types.append(t)
        blocks.append(d)
    f.types, f.blocks = types, blocks
    f.roots = [new[r] if 0 <= r < len(new) else r for r in f.roots]

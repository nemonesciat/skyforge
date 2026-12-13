"""Reads Skyrim meshes for the 3D view: Special Edition's (NIF 20.2.0.7, user version 12, Bethesda version 100)
and the original Skyrim's (Bethesda version 83), which SE still loads. After FOLab's reader for New Vegas (34).

These files list every block's type and size in the header, so each block is parsed on its own. A parser that reads
a whole block is checked to end exactly at the block's size (`EXACT`); the shader properties, whose tails vary by
shader type, are read for what the view needs and the rest skipped by size.

What changed since New Vegas:
- NiAVObject has no property list any more (Bethesda version > 34): a shape names its shader and alpha directly.
- SE's shapes are mostly BSTriShape: one packed vertex buffer described by a 64-bit vertex descriptor (sizes and
  offsets of position, UV, normal, tangent, colour, skin data in 4-byte steps, and which of them are there), then
  16-bit triangles. A skinned SE shape keeps its vertices in its NiSkinPartition instead (data size 0).
- Textures come from BSLightingShaderProperty (a texture set: diffuse, normal, glow/skin, height, environment,
  environment mask, multilayer, specular) or BSEffectShaderProperty (one source texture)."""
import math
import struct

VERSION = 0x14020007
NODE_TYPES = {'NiNode', 'BSFadeNode', 'BSFaceGenNiNode', 'BSLeafAnimNode', 'BSMultiBoundNode', 'BSOrderedNode', 'BSValueNode',
              'BSBlastNode', 'BSDamageStage', 'BSRangeNode', 'BSDebrisNode', 'BSMasterParticleSystem',
              'NiBillboardNode', 'NiSwitchNode', 'NiLODNode', 'BSTreeNode', 'NiBSAnimationNode', 'NiBSParticleNode'}
OLD_GEOM = {'NiTriShape', 'NiTriStrips', 'BSLODTriShape'}
NEW_GEOM = {'BSTriShape', 'BSDynamicTriShape', 'BSMeshLODTriShape', 'BSSubIndexTriShape'}
DATA_TYPES = {'NiTriShapeData', 'NiTriStripsData'}
APP_CULLED = 0x1

# vertex descriptor flags (bits 44 and up)
VF_VERTEX, VF_UV, VF_UV2, VF_NORMAL, VF_TANGENT, VF_COLORS, VF_SKINNED = 0x1, 0x2, 0x4, 0x8, 0x10, 0x20, 0x40
VF_FULLPREC = 0x400

# BSLightingShaderProperty shader flags 1 / 2 the view cares about
SLSF1_VERTEX_ALPHA = 1 << 3
SLSF1_DECAL = 1 << 26                   # drawn in front of the surface it lies on (the game's depth bias)
SLSF1_DYNAMIC_DECAL = 1 << 27
SLSF1_REFRACTION = 1 << 15             # heat haze and the like: bends what's behind, draws nothing of its own
SLSF2_DOUBLE_SIDED = 1 << 4
SLSF2_VERTEX_COLORS = 1 << 5
SLSF1_EXTERNAL_EMITTANCE = 1 << 6       # glow from the world's lighting
SLSF2_GLOW_MAP = 1 << 6
SLSF2_TREE_ANIM = 1 << 29               # leaves sway: the corners' alpha is how much, not how see-through
SKIN_TINT, HAIR_TINT = 5, 6               # BSLightingShaderProperty shader types with a tint colour


class NifError(ValueError):
    pass


class Reader:
    __slots__ = ('d', 'p')

    def __init__(self, d, p=0):
        self.d, self.p = d, p

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def u16(self):
        v = struct.unpack_from('<H', self.d, self.p)[0]
        self.p += 2
        return v

    def u32(self):
        v = struct.unpack_from('<I', self.d, self.p)[0]
        self.p += 4
        return v

    def u64(self):
        v = struct.unpack_from('<Q', self.d, self.p)[0]
        self.p += 8
        return v

    def i32(self):
        v = struct.unpack_from('<i', self.d, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from('<f', self.d, self.p)[0]
        self.p += 4
        return v

    def many(self, fmt, n):
        size = struct.calcsize('<%d%s' % (n, fmt))
        v = struct.unpack_from('<%d%s' % (n, fmt), self.d, self.p)
        self.p += size
        return v

    def sized(self):
        n = self.u32()
        s = bytes(self.d[self.p:self.p + n]).decode('cp1252', 'replace')
        self.p += n
        return s

    def short(self):
        n = self.u8()
        s = bytes(self.d[self.p:self.p + n]).rstrip(b'\0').decode('cp1252', 'replace')
        self.p += n
        return s


class Nif:
    """Header, block table and raw block bytes; block(i) turns the blocks we understand into dicts."""

    def __init__(self, data):
        self.data = data
        nl = data.find(b'\n')
        if nl < 0 or not data.startswith(b'Gamebryo File Format'):
            raise NifError('not a Gamebryo file')
        r = Reader(data, nl + 1)
        self.version = r.u32()
        if self.version != VERSION:
            raise NifError('version %08X, expected 20.2.0.7' % self.version)
        r.u8()                                  # endian: little
        self.user = r.u32()
        n = r.u32()
        self.bsver = r.u32()
        r.short()                               # author
        if self.bsver > 130:
            r.u32()
        r.short(); r.short()                    # process script, export script
        if self.bsver == 130:
            r.short()
        types = [r.sized() for _ in range(r.u16())]
        self.types = [types[t & 0x7FFF] for t in r.many('H', n)]
        sizes = r.many('I', n)
        nstr = r.u32()
        r.u32()                                 # longest string
        self.strings = [r.sized() for _ in range(nstr)]
        r.many('I', r.u32())                    # groups
        self.offsets = []
        p = r.p
        for s in sizes:
            self.offsets.append(p)
            p += s
        self.sizes = sizes
        if p > len(data):
            raise NifError('blocks run past the end of the file')
        self.blocks = [None] * n

    def string(self, i):
        return self.strings[i] if 0 <= i < len(self.strings) else ''

    def block(self, i):
        """The parsed block, or None when its type is not one we read (or i is not a block)."""
        if not 0 <= i < len(self.blocks):
            return None
        if self.blocks[i] is None:
            t = self.types[i]
            fn = _PARSERS.get(t)
            if fn is None:
                self.blocks[i] = False
            else:
                r = Reader(self.data, self.offsets[i])
                b = fn(self, r, t)
                end = self.offsets[i] + self.sizes[i]
                if fn in EXACT and r.p != end:
                    raise NifError('%s block %d read %d bytes of %d' % (t, i, r.p - self.offsets[i], self.sizes[i]))
                if r.p > end:
                    raise NifError('%s block %d ran past its end' % (t, i))
                b['type'] = t
                self.blocks[i] = b
        return self.blocks[i] or None


def _object_net(nif, r, b):
    b['name'] = nif.string(r.i32())
    b['extra'] = r.many('i', r.u32())
    b['controller'] = r.i32()


def _av_object(nif, r, b):
    _object_net(nif, r, b)
    b['flags'] = r.u32() if nif.bsver > 26 else r.u16()
    b['t'] = r.many('f', 3)
    m = r.many('f', 9)
    b['R'] = (m[0:3], m[3:6], m[6:9])
    b['s'] = r.f32()
    b['props'] = r.many('i', r.u32()) if nif.bsver <= 34 else ()
    b['collision'] = r.i32()


def _node(nif, r, t):
    b = {}
    _av_object(nif, r, b)
    b['children'] = r.many('i', r.u32())
    if nif.bsver < 130:
        b['effects'] = r.many('i', r.u32())
    if t == 'BSMultiBoundNode':
        b['multibound'] = r.i32()
        if nif.bsver >= 83:
            r.u32()                             # culling mode
    elif t == 'BSOrderedNode':
        r.many('f', 4)
        r.u8()
    elif t == 'BSValueNode':
        r.i32()
        r.u8()
    elif t in ('BSBlastNode', 'BSDamageStage', 'BSRangeNode', 'BSDebrisNode'):
        r.many('B', 3)                          # range: min, max, current
    elif t == 'NiBillboardNode':
        r.u16()
    elif t == 'NiSwitchNode':
        r.u16(); r.i32()
    elif t == 'NiLODNode':
        r.u16(); r.i32()
        r.i32()                                 # LOD level data
    elif t == 'BSMasterParticleSystem':
        r.u16()                                 # max emitter objects
        r.many('i', r.u32())                    # particle systems
    elif t == 'BSTreeNode':
        r.many('i', r.u32())
        r.many('i', r.u32())
    return b


def _old_geometry(nif, r, t):
    """NiTriShape / NiTriStrips: geometry in a separate data block (the original Skyrim's, and some of SE's)."""
    b = {}
    _av_object(nif, r, b)
    b['data'] = r.i32()
    b['skin'] = r.i32()
    nm = r.u32()
    r.many('i', nm)                             # material names
    r.many('i', nm)                             # material extra data
    r.i32()                                     # active material
    r.u8()                                      # material needs update
    if nif.bsver > 34:
        b['shader'] = r.i32()
        b['alpha_prop'] = r.i32()
    if t == 'BSLODTriShape':
        r.many('I', 3)
    return b


def _geometry_data(nif, r, t):
    b = {}
    r.i32()                                     # group ID
    n = r.u16()
    r.u8(); r.u8()                              # keep / compress flags
    b['verts'] = r.many('f', 3 * n) if r.u8() else ()
    vflags = r.u16()
    if nif.bsver > 34:
        r.u32()                                 # material CRC
    b['normals'] = r.many('f', 3 * n) if r.u8() else ()
    if b['normals'] and vflags & 0x1000:
        r.p += 24 * n                           # tangents, bitangents
    r.many('f', 4)                              # bounding sphere
    b['colors'] = r.many('f', 4 * n) if r.u8() else ()
    nuv = vflags & 1 if nif.user >= 11 else vflags & 63
    uvs = r.many('f', 2 * n * nuv)
    b['uv'] = uvs[:2 * n]
    r.u16()                                     # consistency
    r.i32()                                     # additional data
    ntri = r.u16()
    if t == 'NiTriShapeData':
        r.u32()                                 # triangle points
        b['tris'] = r.many('H', 3 * ntri) if r.u8() else ()
        for _ in range(r.u16()):                # match groups
            r.many('H', r.u16())
    else:
        lengths = r.many('H', r.u16())
        tris = []
        if r.u8():
            for ln in lengths:
                s = r.many('H', ln)
                for k in range(ln - 2):
                    a, c, d = s[k], s[k + 1], s[k + 2]
                    if a == c or c == d or a == d:
                        continue
                    tris += (a, c, d) if k % 2 == 0 else (a, d, c)
        b['tris'] = tris
    return b


def _half(h):
    return struct.unpack('<e', struct.pack('<H', h))[0]


def _vertices(nif, data, start, n, desc, b):
    """Unpack a BSTriShape vertex buffer into b's verts, uv, colors."""
    stride = (desc & 0xF) * 4
    flags = desc >> 44
    o_uv = ((desc >> 8) & 0xF) * 4
    o_col = ((desc >> 24) & 0xF) * 4
    o_sk = ((desc >> 28) & 0xF) * 4             # (skin: 4 half-float weights, then 4 bone numbers, a byte each)
    verts, uv, colors, bw, bi = [], [], [], [], []
    full = nif.bsver < 130 or flags & VF_FULLPREC
    unpack = struct.unpack_from
    for k in range(n):
        p = start + k * stride
        if flags & VF_VERTEX:
            if full:
                verts += unpack('<3f', data, p)
            else:
                verts += unpack('<3e', data, p)
        if flags & VF_UV:
            uv += unpack('<2e', data, p + o_uv)
        if flags & VF_COLORS:
            c = data[p + o_col:p + o_col + 4]
            colors += (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, c[3] / 255.0)
        if flags & VF_SKINNED:
            bw += unpack('<4e', data, p + o_sk)
            bi += data[p + o_sk + 8:p + o_sk + 12]
    b['verts'], b['uv'], b['colors'] = verts, uv, colors
    if bw:
        b['bw'], b['bi'] = bw, bi


def _new_geometry(nif, r, t):
    """BSTriShape and its kin: SE's shapes, with their vertices packed in the block itself."""
    b = {}
    _av_object(nif, r, b)
    r.many('f', 4)                              # bounding sphere
    if nif.bsver >= 155:
        r.many('f', 6)
    b['skin'] = r.i32()
    b['shader'] = r.i32()
    b['alpha_prop'] = r.i32()
    desc = r.u64()
    ntri = r.u32() if nif.bsver >= 130 else r.u16()
    n = r.u16()
    size = r.u32()
    b['verts'], b['uv'], b['colors'], b['tris'] = (), (), (), ()
    if size:
        _vertices(nif, r.d, r.p, n, desc, b)
        r.p += (desc & 0xF) * 4 * n
        b['tris'] = r.many('H', 3 * ntri)
    if nif.bsver == 100:
        psize = r.u32()
        if psize:
            r.p += 6 * n * 2 + 6 * ntri         # particle vertices and normals (half), triangles
    if t == 'BSMeshLODTriShape':
        r.many('I', 3)
    elif t == 'BSDynamicTriShape':
        dn = r.u32() // 16                      # the vertices as the game moves them (faces): x, y, z, w
        v4 = r.many('f', 4 * dn)
        if dn == n:
            b['verts'] = [x for k in range(n) for x in v4[4 * k:4 * k + 3]]
    return b


def _lighting_shader(nif, r, t):
    b = {}
    if nif.bsver < 130:
        b['shader_type'] = r.u32()
    _object_net(nif, r, b)
    if nif.bsver >= 130:
        b['shader_type'] = 0
        b['shader_flags'] = r.u32()
        b['shader_flags2'] = r.u32()
    else:
        b['shader_flags'] = r.u32()
        b['shader_flags2'] = r.u32()
    b['uv_offset'] = r.many('f', 2)
    b['uv_scale'] = r.many('f', 2)
    b['texset'] = r.i32()
    b['emissive'] = r.many('f', 3)
    b['emissive_mult'] = r.f32()
    r.u32()                                     # texture clamp mode
    b['alpha'] = r.f32()
    if nif.bsver < 130 and b['shader_type'] in (HAIR_TINT, SKIN_TINT):
        r.many('f', 8)                          # refraction, glossiness, specular colour (3), strength, lighting 1, 2
        b['tint'] = r.many('f', 3)              # (the hair tint colour, or a scar's skin colour: the game multiplies by it)
    return b


def _effect_shader(nif, r, t):
    b = {}
    _object_net(nif, r, b)
    b['shader_flags'] = r.u32()
    b['shader_flags2'] = r.u32()
    b['uv_offset'] = r.many('f', 2)
    b['uv_scale'] = r.many('f', 2)
    b['file'] = r.sized()
    return b


def _texset(nif, r, t):
    return {'textures': [r.sized() for _ in range(r.i32())]}


def _alpha(nif, r, t):
    b = {}
    _object_net(nif, r, b)
    b['flags'] = r.u16()
    b['threshold'] = r.u8()
    return b


_PARSERS = {t: _node for t in NODE_TYPES}
_PARSERS.update({t: _old_geometry for t in OLD_GEOM})
_PARSERS.update({t: _new_geometry for t in NEW_GEOM})
_PARSERS.update({t: _geometry_data for t in DATA_TYPES})
_PARSERS.update({
    'BSLightingShaderProperty': _lighting_shader,
    'BSEffectShaderProperty': _effect_shader,
    'BSShaderTextureSet': _texset,
    'NiAlphaProperty': _alpha,
})
EXACT = {_node, _old_geometry, _geometry_data, _texset, _alpha}


def tex_path(p):
    """A texture path as the game looks it up: under Data, from 'textures\\' on (some meshes carry the path of the
    machine they were made on in front of it: skyrimhd\\build\\pc\\data\\textures\\plants\\...)."""
    p = p.replace('/', '\\').lstrip('\\')
    low = p.lower()
    at = low.find('textures\\')
    if at > 0:
        p = p[at:]
    return p


def _skin_instance(nif, r, t):
    """NiSkinInstance / BSDismemberSkinInstance: where a skinned shape's skin partition is."""
    b = {'data': r.i32(), 'partition': r.i32(), 'root': r.i32()}
    b['bones'] = r.many('i', r.u32())
    if t == 'BSDismemberSkinInstance':
        r.many('H', 2 * r.u32())
    return b


def _skin_partition(nif, r, t):
    """NiSkinPartition: in Special Edition a skinned shape keeps its vertices here (one buffer, the shape's own vertex
    layout) and each partition its triangles; read as the shape stands at rest."""
    b = {'verts': (), 'uv': (), 'colors': (), 'tris': ()}
    nparts = r.u32()
    if nif.bsver != 100:
        r.p = len(r.d)
        return b
    size, vsize, desc = r.u32(), r.u32(), r.u64()
    n = size // vsize if vsize else 0
    if n:
        _vertices(nif, r.d, r.p, n, desc, b)
        r.p += size
    tris = []
    for _ in range(nparts):
        nv, nt, nb, ns, nw = r.many('H', 5)
        r.many('H', nb)                                     # bones
        vmap = r.many('H', nv) if r.u8() else ()
        if r.u8():
            r.p += 4 * nv * nw                              # weights
        lengths = r.many('H', ns)
        local = []
        if r.u8():
            if ns:
                for ln in lengths:
                    st = r.many('H', ln)
                    for k in range(ln - 2):
                        a, c, d = st[k], st[k + 1], st[k + 2]
                        if a != c and c != d and a != d:
                            local += (a, c, d) if k % 2 == 0 else (a, d, c)
            else:
                local = list(r.many('H', 3 * nt))
        if r.u8():
            r.p += nv * nw                                  # bone indices
        r.u8(); r.u8()                                      # LOD level, global vertex buffer
        r.u64()                                             # vertex desc
        copy = r.many('H', 3 * nt)                          # the triangles again, in the shared buffer's numbering
        if copy and max(copy) < n:
            tris += copy
        elif vmap:
            tris += [vmap[x] for x in local if x < len(vmap)]
    b['tris'] = tris
    return b


def _skin_data(nif, r, t):
    """NiSkinData: for each bone, the transform from the mesh to that bone (what places a face's hair, eyes and mouth
    on the head: their vertices are kept relative to it)."""
    def xf():
        m = r.many('f', 9)
        return (m[0:3], m[3:6], m[6:9]), r.many('f', 3), r.f32()
    b = {'overall': xf(), 'bones': []}
    n = r.u32()
    weights = r.u8()
    for _ in range(n):
        b['bones'].append(xf())
        r.many('f', 4)                                      # bounding sphere
        nv = r.u16()
        if weights:
            r.p += 6 * nv
    return b


_PARSERS.update({'NiSkinInstance': _skin_instance, 'BSDismemberSkinInstance': _skin_instance,
                 'NiSkinPartition': _skin_partition, 'NiSkinData': _skin_data})


def _mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(R, v):
    return [R[i][0] * v[0] + R[i][1] * v[1] + R[i][2] * v[2] for i in range(3)]


def _det(R):
    return (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0])
            + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]))


SHAPE_TYPES = ('BSTriShape', 'NiTriShape', 'NiTriStrips', 'BSDynamicTriShape', 'BSLODTriShape', 'BSSubIndexTriShape',
               'BSSegmentedTriShape', 'BSMeshLODTriShape')


def _looks(nif, b):
    """(base texture, glow texture, alpha blend, alpha test, double sided, vertex colours used, effect, normal map)
    of a shape. The normal map is the texture set's second slot (x_n.dds): the carving and cracks the game lights."""
    tex, glow, blend, test, double, vcol, fx, nrm = '', '', False, False, False, True, False, ''
    sh = nif.block(b.get('shader', -1))
    if sh:
        if sh['type'] == 'BSLightingShaderProperty':
            ts = nif.block(sh['texset'])
            if ts and ts['textures']:
                tex = ts['textures'][0]
                if len(ts['textures']) > 1:
                    nrm = ts['textures'][1]
                if sh['shader_flags2'] & SLSF2_GLOW_MAP and len(ts['textures']) > 2:
                    glow = ts['textures'][2]
            vcol = bool(sh['shader_flags2'] & SLSF2_VERTEX_COLORS)
        elif sh['type'] == 'BSEffectShaderProperty':
            tex = sh['file']
            fx = True
        double = bool(sh['shader_flags2'] & SLSF2_DOUBLE_SIDED)
    al = nif.block(b.get('alpha_prop', -1))
    if al:
        blend, test = bool(al['flags'] & 1), bool(al['flags'] & 0x200)
    fix = tex_path
    return fix(tex), fix(glow), blend, test, double, vcol, fx, fix(nrm)


def _uv_scroll(nif, sh):
    """[u, v] texture widths a second an effect shader's texture scrolls by, or None: its controllers
    (BSEffectShaderPropertyFloatController: NiTimeController 26 bytes, interpolator, controlled variable; 6 = U offset,
    8 = V offset) with a NiFloatInterpolator over NiFloatData keys (linear 8 bytes a key, quadratic 16, TBC 20), the
    change first key to last over its time x frequency. Measured over the game's 670 effect meshes with controllers:
    every controller 34 bytes; 816 U and 1,236 V offsets (smoke, foam, falls); the blended ones (NiBlendFloatInterpolator)
    play only in an animation sequence and are left out."""
    d = nif.data
    out, seen = [0.0, 0.0], set()
    c = sh.get('controller', -1)
    while 0 <= c < len(nif.types) and c not in seen and len(seen) < 16:
        seen.add(c)
        o = nif.offsets[c]
        nxt = struct.unpack_from('<i', d, o)[0]
        if nif.types[c] == 'BSEffectShaderPropertyFloatController' and nif.sizes[c] == 34:
            freq = struct.unpack_from('<f', d, o + 6)[0]
            interp, var = struct.unpack_from('<iI', d, o + 26)
            if var in (6, 8) and 0 <= interp < len(nif.types) and nif.types[interp] == 'NiFloatInterpolator':
                data = struct.unpack_from('<i', d, nif.offsets[interp] + 4)[0]
                if 0 <= data < len(nif.types) and nif.types[data] == 'NiFloatData':
                    do = nif.offsets[data]
                    nk = struct.unpack_from('<I', d, do)[0]
                    step = {1: 8, 2: 16, 3: 20}.get(struct.unpack_from('<I', d, do + 4)[0] if nk else 0)
                    if nk >= 2 and step and 8 + step * nk <= nif.sizes[data]:
                        t0, v0 = struct.unpack_from('<ff', d, do + 8)
                        t1, v1 = struct.unpack_from('<ff', d, do + 8 + step * (nk - 1))
                        if t1 > t0 and freq == freq and abs(freq) < 100:
                            out[0 if var == 6 else 1] += (v1 - v0) / (t1 - t0) * freq
        c = nxt
    return [round(out[0], 4), round(out[1], 4)] if any(abs(x) > 1e-4 for x in out) else None


def mesh_from_nif(data, max_verts=200000, placed=True, pose=None, _helpers=False, markers=False):
    """Triangles of a model in its own coordinates, with texture names, for the 3D view. The same shape as
    Morrowind Workshop's and FOLab's: [{'p', 'uv', 'i', 'tex', 'alpha', 'double'}] with positions in game units, and
    'c' (red, green, blue a corner, 0-1) where the shape has colours at its corners that aren't all white.
    pose: {bone name: (R, t, s)} where each of a skeleton's bones stands (actor space, its root at the origin): skinned
    shapes are then bent to it, each vertex by its bone weights (a saved ragdoll pose: ragdoll.py); bones it doesn't
    name stay where the mesh's own nodes put them.
    markers: True keeps the editor's marker box (EditorMarker) beside the model's own shapes, for a marker's mesh."""
    nif = Nif(data)
    shapes = []
    skipped = [False]
    boxes = []                                  # (the shapes that are the editor's marker: see the end)
    total = [0]
    seen = set()
    world = {}
    I3 = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    # (each shape's place among the model's shapes in block order: an alternate texture names a shape so)
    order = {k: n for n, k in enumerate(k for k, ty in enumerate(nif.types) if ty in SHAPE_TYPES)}

    def visit(i, R, t, s, box=False):
        if i in seen or total[0] > max_verts:
            return
        seen.add(i)
        b = nif.block(i)
        if not b:
            return
        # (a damage stage is stored hidden, every one: the game shows the stage the object is in. The first is the
        # whole, undamaged thing, so it's drawn; the later, broken ones aren't. Skipped as hidden, the siege barricade
        # StockadeBarricade01 had nothing in the view, 1 Dec 2026)
        first_stage = nif.types[i] == 'BSDamageStage' and b.get('name', '').endswith('0')
        if b['flags'] & APP_CULLED and not first_stage:
            return
        box = box or (i != 0 and b.get('name', '').startswith('EditorMarker'))
        lR, lt, ls = b['R'], b['t'], b['s']
        if i == 0 and placed:
            # (a placed thing's own position takes the root's place: the game draws a model without its root's
            # turn, shift and scale, as FOLab found for New Vegas)
            lR, lt, ls = I3, [0.0, 0.0, 0.0], 1.0
        nR = _mul(R, lR)
        nt = [t[k] + s * v for k, v in enumerate(_apply(R, lt))]
        ns = s * ls
        if 'children' in b:
            for c in b['children']:
                visit(c, nR, nt, ns, box)
            return
        if b.get('type') in ('BSTriShape', 'BSDynamicTriShape') and b.get('shader', -1) < 0 and not b.get('props') \
                and not _helpers:
            # (an SE shape with no material isn't drawn by the game: collision helpers (NonCollidable, c_...), editor
            # and furniture markers, bones. Hearthfire's garden planter drew six sand-coloured slabs from them;
            # measured 10 Dec 2026: 19 of 644 clutter/furniture/house models have such shapes, all helpers by name.
            # A model made only of them (InvisibleChairMarker) keeps them: see the end)
            skipped[0] = True
            return
        sh = nif.block(b.get('shader', -1))
        if sh and sh['type'] == 'BSLightingShaderProperty' and sh['shader_flags'] & SLSF1_REFRACTION:
            return                              # (a heat-haze card: the editor shows nothing there, as the game nearly does)
        d = nif.block(b['data']) if 'data' in b else b
        if d is b and not b.get('tris') and b.get('skin', -1) >= 0:
            si = nif.block(b['skin'])           # (an SE skinned shape keeps its vertices in its skin partition)
            part = nif.block(si['partition']) if si else None
            if part and part['tris'] and (part['verts'] or b.get('verts')):
                d = dict(part)
                if b.get('verts') and (not part['verts'] or len(b['verts']) == len(part['verts'])):
                    d['verts'] = b['verts']     # (a face: its positions are the shape's own, the rest in the partition)
        if not d or not d.get('verts') or not d.get('tris'):
            return
        v = d['verts']
        si = nif.block(b.get('skin', -1)) if b.get('skin', -1) >= 0 else None
        sd = nif.block(si['data']) if si and si.get('data', -1) >= 0 else None
        # (placed by its head bone when it has one, else its first: in FaceGen heads (FaceGeom) the spine bones' nodes
        # and skin transforms disagree, putting the face and hair up to 4 units off the eyes and brows; in every
        # other character mesh measured (1,580 shapes, 30 Nov 2026) either bone places it the same)
        bk = 0
        if si and sd and si['bones']:
            names = [(nif.block(x) or {}).get('name') for x in si['bones']]
            bk = names.index('NPC Head [Head]') if 'NPC Head [Head]' in names and len(sd['bones']) == len(names) else 0
        if pose and si and sd and d.get('bw') and len(sd['bones']) == len(si['bones']) and len(d['bw']) == 4 * (len(v) // 3):
            # (skinned to the pose: each bone's skin transform (mesh to bone), then where the pose puts the bone)
            names = [(nif.block(x) or {}).get('name') for x in si['bones']]
            mats = []
            for j, nm in enumerate(names):
                bR, bt, bs = sd['bones'][j]
                PR, Pt, Ps = pose.get(nm) or world.get(si['bones'][j]) or (I3, (0.0, 0.0, 0.0), 1.0)
                mats.append((_mul(PR, bR), [Pt[a] + Ps * x for a, x in enumerate(_apply(PR, bt))], Ps * bs))
            bw, bi, moved = d['bw'], d['bi'], []
            for k in range(len(v) // 3):
                p0 = v[3 * k:3 * k + 3]
                acc, tw = [0.0, 0.0, 0.0], 0.0
                for m in range(4):
                    w = bw[4 * k + m]
                    j = bi[4 * k + m]
                    if w <= 0 or j >= len(mats):
                        continue
                    R, t0, sc = mats[j]
                    q = _apply(R, p0)
                    for a in range(3):
                        acc[a] += w * (t0[a] + sc * q[a])
                    tw += w
                moved += [x / tw for x in acc] if tw > 0 else list(p0)
            v = moved
            nR, nt, ns = I3, [0.0, 0.0, 0.0], 1.0
        elif si and sd and si['bones'] and sd['bones'] and si['bones'][bk] in world:
            (bR, bt, bs), (wR, wt, ws) = sd['bones'][bk], world[si['bones'][bk]]
            moved = []
            for k in range(0, len(v), 3):
                p = _apply(bR, v[k:k + 3])
                p = [bt[a] + bs * p[a] for a in range(3)]
                q = _apply(wR, p)
                moved += [wt[a] + ws * q[a] for a in range(3)]
            v = moved
            nR, nt, ns = I3, [0.0, 0.0, 0.0], 1.0          # (already placed: the shape's own node isn't applied again)
        pos = []
        for k in range(0, len(v), 3):
            w = _apply(nR, v[k:k + 3])
            pos += [round(nt[a] + ns * w[a], 3) for a in range(3)]
        idx = list(d['tris'])
        if _det(nR) < 0:
            idx = [x for k in range(0, len(idx) - 2, 3) for x in (idx[k], idx[k + 2], idx[k + 1])]
        tex, glow, blend, test, double, vcol, fx, nrm = _looks(nif, b)
        got = {'p': pos, 'uv': [round(u, 4) for u in d['uv']], 'i': idx, 'tex': tex, 'k': order.get(i, -1),
               'alpha': 'fx' if fx else 'blend' if blend else 'test' if test else '', 'double': double}
        if 0 <= b.get('shader', -1) < len(nif.types) and nif.types[b['shader']] == 'BSWaterShaderProperty':
            # (water drawn by the game's water shader: no texture of its own; Whiterun's canals and pools, Water1024.
            # It was drawn as untextured sand: a tester's screenshot, 30 Nov 2026)
            got.update(tex='', alpha='water', double=True)
        if glow:
            got['glow'] = glow
        if nrm and tex and got['alpha'] not in ('fx', 'water'):
            got['nm'] = nrm             # (its normal map: drawn lit per pixel in the view, as the game does)
        if sh and sh.get('shader_type') == HAIR_TINT and sh.get('tint'):
            got['hair'] = [round(x, 3) for x in sh['tint']]     # (hair, brows, beard: the colour baked in; a person's own over it)
        c = d['colors']
        if vcol and c and len(c) == 4 * (len(v) // 3) and any(x < 0.98 for k, x in enumerate(c) if k % 4 != 3):
            got['c'] = [round(min(1.0, max(0.0, x)), 2) for k, x in enumerate(c) if k % 4 != 3]
        if fx:
            # (an effect as the game blends it: its alpha property's destination factor ONE is added light (glows,
            # rays), anything else see-through over what's behind (mist, smoke); and the alpha at each corner, which
            # fades a mist card's edges to nothing (without it the cards stack into a solid sheet))
            al = nif.block(b.get('alpha_prop', -1))
            got['fxb'] = 'mix' if al and al['flags'] & 1 and (al['flags'] >> 5) & 15 != 0 else 'add'
            scroll = _uv_scroll(nif, sh) if sh else None
            if scroll:
                got['uvs'] = scroll         # (its texture scrolling, drawn with View › Update lighting and effects)
            if sh and sh['shader_flags'] & SLSF1_VERTEX_ALPHA and c and len(c) == 4 * (len(v) // 3) \
                    and any(x < 0.98 for x in c[3::4]):
                got['a'] = [round(min(1.0, max(0.0, x)), 2) for x in c[3::4]]
        elif sh and sh['type'] == 'BSLightingShaderProperty' and (blend or test):
            # (a tester, 6 Dec 2026: black triangles flickering over Whiterun's roads. Overlays of dirt, moss and wear
            # lie on the surface they dress, in the same place: the game cuts them out by the alpha painted into each
            # corner (Vertex Alpha) against its alpha test, and draws decal shapes (SLSF1 Decal / Dynamic Decal) in
            # front of what they lie on. Without the corner alphas they drew whole, fighting the road underneath)
            # (but not where the leaves sway (Tree Anim): there the corners' alpha is how far each one moves in the
            # wind. Read as see-through it hid hanging moss, dead shrubs and vines (alpha ~0.07 a corner) and thinned
            # every tree's leaves: 6 Dec 2026, the a height-map world asset sheets)
            if sh['shader_flags'] & SLSF1_VERTEX_ALPHA and not sh['shader_flags2'] & SLSF2_TREE_ANIM and c \
                    and len(c) == 4 * (len(v) // 3) and any(x < 0.98 for x in c[3::4]):
                got['a'] = [round(min(1.0, max(0.0, x)), 2) for x in c[3::4]]
            if sh['shader_flags'] & (SLSF1_DECAL | SLSF1_DYNAMIC_DECAL):
                got['decal'] = True
            al = nif.block(b.get('alpha_prop', -1))
            if test and al and al.get('threshold'):
                got['at'] = round(al['threshold'] / 255.0, 3)
        (boxes if box else shapes).append(got)
        total[0] += len(v) // 3

    if nif.blocks:
        # (first where every node stands, so a skinned shape can be put on its bone wherever the bone comes)
        def place(i, R, t, s):
            b = nif.block(i)
            if not b or 'children' not in b or i in world:
                return
            lR, lt, ls = (I3, [0.0, 0.0, 0.0], 1.0) if i == 0 and placed else (b['R'], b['t'], b['s'])
            nR = _mul(R, lR)
            world[i] = (nR, [t[k] + s * v for k, v in enumerate(_apply(R, lt))], s * ls)
            for c in b['children']:
                place(c, *world[i])
        place(0, I3, [0.0, 0.0, 0.0], 1.0)
        _facegen_bones(nif, world)
        visit(0, I3, [0.0, 0.0, 0.0], 1.0)
    # (the editor's marker: a box named EditorMarker in 650 of the game's models with shapes of their own: mist, clouds,
    # waterfalls, doors. The game hides it; drawn, it stood round each cloud bank as thick white lines (Black Marsh,
    # 12 Dec 2026). Measured over the game's 22,205 models: 330 more are nothing but that box (markers, emitters of
    # smoke): those keep it, or there'd be nothing to see and pick)
    if boxes and (markers or not shapes):
        shapes = sorted(shapes + boxes, key=lambda s: s['k'])
    # (numbers that aren't numbers: some of the game's meshes hold half-float texture coordinates that read as NaN or
    # -Infinity (Whiterun's guard house WRGuardHouse01, WRScafGuardTowerLarge01). The game shrugs them off; JSON can't
    # carry them, the page refused the whole mesh and the building was left out of the view (a tester, 1 Dec 2026))
    for s in shapes:
        for k in ('p', 'uv', 'c', 'a'):
            v = s.get(k)
            if v and not all(math.isfinite(x) for x in v):
                s[k] = [x if math.isfinite(x) else 0.0 for x in v]
    if not shapes and skipped[0]:
        # (nothing but helper shapes: an editor marker such as InvisibleChairMarker, drawn so it can be seen and picked
        # with View › Markers on, as the Creation Kit shows it)
        return mesh_from_nif(data, max_verts, placed, pose, _helpers=True, markers=markers)
    return shapes


# Where a FaceGen head's bones stand: every one of the game's own FaceGeom files (2,500 read over every race, both sexes,
# children and elders, 6 Dec 2026) puts these nodes at exactly these places, unturned and unscaled; the head's points
# are stored relative to them. Some mods' FaceGen files (Rigmor of Bruma's: a tester, 6 Dec 2026, every one of its
# people with their head at their feet) leave every bone node at the origin: the game places a head on the actor's own
# skeleton and never reads them, so those heads look right in the game. Such a file is laid on these instead.
FACEGEN_BONES = {
    'NPC Head [Head]': (-0.0003, -1.5475, 120.3436),
    'NPC Spine2 [Spn2]': (0.0, -5.9318, 91.2488),
    'NPC Spine1 [Spn1]': (0.0, -4.8585, 81.4433),
    'NPC Neck [Neck]': (0.0, -2.9603, 113.0871),
    'NPC R Clavicle [RClv]': (1.6951, 2.5022, 109.7421),
    'NPC L Clavicle [LClv]': (-1.6951, 2.5022, 109.7421),
    'NPC R UpperArm [RUar]': (12.969, -5.2289, 106.5231),
    'NPC L UpperArm [LUar]': (-12.9689, -5.229, 106.5231),
    'NPC R UpperarmTwist1 [RUt1]': (12.969, -5.2289, 106.5231),
    'NPC L UpperarmTwist1 [LUt1]': (-12.9689, -5.229, 106.5231),
}


def _facegen_bones(nif, world):
    """A FaceGen head whose bone nodes all stand at the origin gets the game's FaceGen bone places (FACEGEN_BONES)."""
    if 'BSFaceGenNiNodeSkinned' not in [(nif.block(i) or {}).get('name') for i in world]:
        return
    bones = [i for i in world if (nif.block(i) or {}).get('name') in FACEGEN_BONES]
    if not bones or any(abs(v) > 0.01 for i in bones for v in world[i][1]):
        return
    for i in bones:
        world[i] = (((1, 0, 0), (0, 1, 0), (0, 0, 1)), list(FACEGEN_BONES[nif.block(i)['name']]), 1.0)


if __name__ == '__main__':
    import collections
    import sys
    import gamedata
    gd = gamedata.GameData(plugins=['Skyrim.esm'])
    for path in sys.argv[1:]:
        data = gd.read_file(path)
        nif = Nif(data)
        print(path, 'user', nif.user, 'bsver', nif.bsver, collections.Counter(nif.types).most_common(8))
        for s in mesh_from_nif(data):
            print('  %5d verts %5d tris  %-6s %s' % (len(s['p']) // 3, len(s['i']) // 3, s['alpha'], s['tex']))

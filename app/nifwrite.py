"""Reads and writes the few Skyrim SE NIF blocks a FaceGen head is made of, field by field, so a head can be put
together from its parts' meshes and written back out. Only Special Edition's layout (20.2.0.7, user 12, Bethesda
version 100).

What a FaceGen head holds (measured from the game's own FaceGeom files, 28 Nov 2026): a BSFadeNode named
'<form ID>.NIF' whose children are the bones its shapes are skinned to (plain NiNodes, unturned, where the skeleton
has them) and a NiNode 'BSFaceGenNiNodeSkinned' holding one BSDynamicTriShape a head part, each with its skin
(NiSkinInstance or BSDismemberSkinInstance, NiSkinData, NiSkinPartition), BSLightingShaderProperty,
BSShaderTextureSet and maybe a NiAlphaProperty. A head part's own mesh is the same blocks under a plain NiNode.

A file is Nif(header fields, blocks, roots); a block is Block(type, fields) where references to other blocks are
block numbers (-1 = none) and names are text (None = no string); a block of another type keeps its bytes ('raw').
write() lays the header, string table and blocks back out: all 3,159 of the game's FaceGeom files (Skyrim, its DLC,
Update) read and write back byte for byte (28 Nov 2026; tests/run.py checks a sample)."""
import struct

HEADER = b'Gamebryo File Format, Version 20.2.0.7\n'
VERSION = 0x14020007


class NifError(ValueError):
    pass


class Block:
    __slots__ = ('type', 'f')

    def __init__(self, type_, fields):
        self.type, self.f = type_, fields

    def __repr__(self):
        return 'Block(%s, %s)' % (self.type, self.f.get('name'))


class _R:
    __slots__ = ('d', 'p', 'strings')

    def __init__(self, d, p, strings):
        self.d, self.p, self.strings = d, p, strings

    def take(self, fmt):
        v = struct.unpack_from('<' + fmt, self.d, self.p)
        self.p += struct.calcsize('<' + fmt)
        return v

    def one(self, fmt):
        return self.take(fmt)[0]

    def raw(self, n):
        v = bytes(self.d[self.p:self.p + n])
        if len(v) != n:
            raise NifError('ran past the end')
        self.p += n
        return v

    def ref_list(self):
        return list(self.take('%di' % self.one('I')))

    def string(self):
        i = self.one('i')
        return None if i < 0 else self.strings[i]

    def sized(self):
        return self.raw(self.one('I')).decode('cp1252')


class _W:
    __slots__ = ('out', 'strings')

    def __init__(self, strings):
        self.out, self.strings = [], strings

    def put(self, fmt, *v):
        self.out.append(struct.pack('<' + fmt, *v))

    def raw(self, b):
        self.out.append(bytes(b))

    def ref_list(self, v):
        self.put('I%di' % len(v), len(v), *v)

    def string(self, s):
        self.put('i', -1 if s is None else self.strings(s))

    def sized(self, s):
        b = s.encode('cp1252')
        self.put('I', len(b))
        self.out.append(b)

    def bytes(self):
        return b''.join(self.out)


# ---------- block layouts: read(r) -> fields, write(w, fields) ----------

def _net_r(r, f):
    f['name'] = r.string()
    f['extra'] = r.ref_list()
    f['controller'] = r.one('i')


def _net_w(w, f):
    w.string(f['name'])
    w.ref_list(f['extra'])
    w.put('i', f['controller'])


def _av_r(r, f):
    _net_r(r, f)
    f['flags'] = r.one('I')
    f['t'] = list(r.take('3f'))
    f['R'] = list(r.take('9f'))
    f['s'] = r.one('f')
    f['collision'] = r.one('i')


def _av_w(w, f):
    _net_w(w, f)
    w.put('I', f['flags'])
    w.put('3f', *f['t'])
    w.put('9f', *f['R'])
    w.put('f', f['s'])
    w.put('i', f['collision'])


def node_r(r, size):
    f = {}
    _av_r(r, f)
    f['children'] = r.ref_list()
    f['effects'] = r.ref_list()
    return f


def node_w(w, f):
    _av_w(w, f)
    w.ref_list(f['children'])
    w.ref_list(f['effects'])


def stride(desc):
    return (desc & 0xF) * 4


def shape_r(r, size, dynamic):
    f = {}
    _av_r(r, f)
    f['sphere'] = list(r.take('4f'))
    f['skin'], f['shader'], f['alpha'] = r.take('3i')
    f['desc'] = r.one('Q')
    ntri, n, dsize = r.take('HHI')     # (triangles a ushort before version 130)
    f['nverts'] = n
    f['ntris'] = ntri
    f['vdata'] = b''
    f['tris'] = []
    if dsize:
        f['vdata'] = r.raw(stride(f['desc']) * n)
        f['tris'] = list(r.take('%dH' % (3 * ntri)))
    psize = r.one('I')
    f['particles'] = r.raw(6 * n * 2 + 6 * ntri) if psize else None
    f['psize'] = psize
    if dynamic:
        dn = r.one('I') // 16
        f['dyn'] = list(r.take('%df' % (4 * dn)))
    return f


def shape_w(w, f, dynamic):
    _av_w(w, f)
    w.put('4f', *f['sphere'])
    w.put('3i', f['skin'], f['shader'], f['alpha'])
    w.put('Q', f['desc'])
    dsize = len(f['vdata']) + 2 * len(f['tris']) if f['vdata'] else 0
    w.put('HHI', f['ntris'], f['nverts'], dsize)
    if dsize:
        w.raw(f['vdata'])
        w.put('%dH' % len(f['tris']), *f['tris'])
    w.put('I', f['psize'])
    if f['psize']:
        w.raw(f['particles'])
    if dynamic:
        w.put('I', 4 * len(f['dyn']))
        w.put('%df' % len(f['dyn']), *f['dyn'])


def skin_r(r, size, dismember):
    f = {'data': r.one('i'), 'partition': r.one('i'), 'root': r.one('i')}
    f['bones'] = r.ref_list()
    if dismember:
        n = r.one('I')
        f['parts'] = list(r.take('%dH' % (2 * n)))
    return f


def skin_w(w, f, dismember):
    w.put('3i', f['data'], f['partition'], f['root'])
    w.ref_list(f['bones'])
    if dismember:
        w.put('I%dH' % len(f['parts']), len(f['parts']) // 2, *f['parts'])


def skindata_r(r, size):
    f = {'overall': list(r.take('13f'))}
    n = r.one('I')
    f['has_weights'] = r.one('B')
    bones = []
    for _ in range(n):
        b = {'xf': list(r.take('13f')), 'sphere': list(r.take('4f'))}
        nv = r.one('H')
        b['weights'] = r.raw(6 * nv) if f['has_weights'] else b''
        b['nv'] = nv
        bones.append(b)
    f['bones'] = bones
    return f


def skindata_w(w, f):
    w.put('13f', *f['overall'])
    w.put('IB', len(f['bones']), f['has_weights'])
    for b in f['bones']:
        w.put('13f', *b['xf'])
        w.put('4f', *b['sphere'])
        w.put('H', b['nv'])
        w.raw(b['weights'])


def partition_r(r, size):
    """SE's NiSkinPartition: one shared vertex buffer (kept as bytes) and each partition's lists."""
    f = {}
    n = r.one('I')
    dsize, vsize, desc = r.take('IIQ')
    f['vsize'], f['desc'] = vsize, desc
    f['vdata'] = r.raw(dsize)
    parts = []
    for _ in range(n):
        nv, nt, nb, ns, nw = r.take('5H')
        p = {'nv': nv, 'nt': nt, 'nw': nw}
        p['bones'] = list(r.take('%dH' % nb))
        p['vmap'] = list(r.take('%dH' % nv)) if r.one('B') else None
        p['weights'] = r.raw(4 * nv * nw) if r.one('B') else None
        p['strips'] = list(r.take('%dH' % ns))
        p['faces'] = None
        if r.one('B'):
            p['faces'] = r.raw(2 * (sum(p['strips']) if ns else 3 * nt))
        p['bidx'] = r.raw(nv * nw) if r.one('B') else None
        p['lod'], p['global'] = r.take('BB')
        p['desc'] = r.one('Q')
        p['tris'] = r.raw(6 * nt)
        parts.append(p)
    f['parts'] = parts
    return f


def partition_w(w, f):
    w.put('IIIQ', len(f['parts']), len(f['vdata']), f['vsize'], f['desc'])
    w.raw(f['vdata'])
    for p in f['parts']:
        w.put('5H', p['nv'], p['nt'], len(p['bones']), len(p['strips']), p['nw'])
        w.put('%dH' % len(p['bones']), *p['bones'])
        for key in ('vmap', 'weights'):
            v = p[key]
            w.put('B', v is not None)
            if v is not None:
                if key == 'vmap':
                    w.put('%dH' % len(v), *v)
                else:
                    w.raw(v)
        w.put('%dH' % len(p['strips']), *p['strips'])
        w.put('B', p['faces'] is not None)
        if p['faces'] is not None:
            w.raw(p['faces'])
        w.put('B', p['bidx'] is not None)
        if p['bidx'] is not None:
            w.raw(p['bidx'])
        w.put('BBQ', p['lod'], p['global'], p['desc'])
        w.raw(p['tris'])


def lighting_r(r, size):
    start = r.p
    f = {'shader_type': r.one('I')}
    _net_r(r, f)
    f['flags1'], f['flags2'] = r.take('II')
    f['uv'] = list(r.take('4f'))
    f['texset'] = r.one('i')
    f['emissive'] = list(r.take('4f'))
    f['clamp'] = r.one('I')
    f['common'] = list(r.take('9f'))     # alpha, refraction, glossiness, specular colour (3), strength, lighting 1, 2
    f['tail'] = list(r.take('%df' % ((size - (r.p - start)) // 4)))  # by shader type: hair tint colour (6), eye centres (16)…
    return f


def lighting_w(w, f):
    w.put('I', f['shader_type'])
    _net_w(w, f)
    w.put('II', f['flags1'], f['flags2'])
    w.put('4f', *f['uv'])
    w.put('i', f['texset'])
    w.put('4f', *f['emissive'])
    w.put('I', f['clamp'])
    w.put('9f', *f['common'])
    w.put('%df' % len(f['tail']), *f['tail'])


def texset_r(r, size):
    return {'textures': [r.sized() for _ in range(r.one('i'))]}


def texset_w(w, f):
    w.put('i', len(f['textures']))
    for t in f['textures']:
        w.sized(t)


def alpha_r(r, size):
    f = {}
    _net_r(r, f)
    f['flags'], f['threshold'] = r.take('HB')
    return f


def alpha_w(w, f):
    _net_w(w, f)
    w.put('HB', f['flags'], f['threshold'])


def subindex_r(r, size):
    """BSSubIndexTriShape as distant object tiles (.bto) hold it: a BSTriShape, then its segments (flags u8, first
    INDEX (3 x the first triangle; 0 when empty), triangles u32). At level 4 one segment a cell of the tile, column x 4
    + row, trailing empty ones left out: the game hides a cell's part once the cell itself is loaded."""
    f = shape_r(r, size, False)
    f['segments'] = [r.take('BII') for _ in range(r.one('I'))]
    return f


def subindex_w(w, f):
    shape_w(w, f, False)
    w.put('I', len(f['segments']))
    for s in f['segments']:
        w.put('BII', *s)


def mbnode_r(r, size):
    f = node_r(r, size)
    f['multibound'], f['culling'] = r.take('iI')
    return f


def mbnode_w(w, f):
    node_w(w, f)
    w.put('iI', f['multibound'], f['culling'])


def largeref_r(r, size):
    return {'name': r.string(), 'on': r.one('B')}


def largeref_w(w, f):
    w.string(f['name'])
    w.put('B', f['on'])


LAYOUTS = {
    'BSSubIndexTriShape': (subindex_r, subindex_w),
    'BSMultiBoundNode': (mbnode_r, mbnode_w),
    'BSMultiBound': (lambda r, s: {'data': r.one('i')}, lambda w, f: w.put('i', f['data'])),
    'BSMultiBoundAABB': (lambda r, s: {'box': list(r.take('6f'))}, lambda w, f: w.put('6f', *f['box'])),
    'BSDistantObjectLargeRefExtraData': (largeref_r, largeref_w),
    'NiNode': (node_r, node_w), 'BSFadeNode': (node_r, node_w), 'BSFaceGenNiNode': (node_r, node_w),
    'BSLeafAnimNode': (node_r, node_w),     # (a tree's or bush's root: a plain node's layout; the game's trees need it)
    'BSTriShape': (lambda r, s: shape_r(r, s, False), lambda w, f: shape_w(w, f, False)),
    'BSDynamicTriShape': (lambda r, s: shape_r(r, s, True), lambda w, f: shape_w(w, f, True)),
    'NiSkinInstance': (lambda r, s: skin_r(r, s, False), lambda w, f: skin_w(w, f, False)),
    'BSDismemberSkinInstance': (lambda r, s: skin_r(r, s, True), lambda w, f: skin_w(w, f, True)),
    'NiSkinData': (skindata_r, skindata_w),
    'NiSkinPartition': (partition_r, partition_w),
    'BSLightingShaderProperty': (lighting_r, lighting_w),
    'BSShaderTextureSet': (texset_r, texset_w),
    'NiAlphaProperty': (alpha_r, alpha_w),
}
RAW = (lambda r, s: {'raw': r.raw(s)}, lambda w, f: w.raw(f['raw']))
# where each type points at other blocks: single fields and lists (a raw block's references aren't known: it isn't
# copied from one file to another)
REFS = {'NiNode': (('extra', 'controller', 'collision'), ('children', 'effects')),
        'BSTriShape': (('controller', 'collision', 'skin', 'shader', 'alpha'), ('extra',)),
        'NiSkinInstance': (('data', 'partition', 'root'), ('bones',)),
        'NiSkinData': ((), ()), 'NiSkinPartition': ((), ()),
        'BSLightingShaderProperty': (('controller', 'texset'), ('extra',)),
        'BSShaderTextureSet': ((), ()), 'NiAlphaProperty': (('controller',), ('extra',))}
REFS['NiNode'] = (('controller', 'collision'), ('extra', 'children', 'effects'))
for _t in ('BSFadeNode', 'BSFaceGenNiNode', 'BSLeafAnimNode'):
    REFS[_t] = REFS['NiNode']
REFS['BSDynamicTriShape'] = REFS['BSSubIndexTriShape'] = REFS['BSTriShape']
REFS['BSMultiBoundNode'] = (('controller', 'collision', 'multibound'), ('extra', 'children', 'effects'))
REFS['BSMultiBound'] = (('data',), ())
REFS['BSMultiBoundAABB'] = REFS['BSDistantObjectLargeRefExtraData'] = ((), ())
REFS['BSDismemberSkinInstance'] = REFS['NiSkinInstance']


def remap(block, fn):
    """Every reference in a block through fn(old) -> new (-1 stays -1; in a list, what maps to -1 is dropped)."""
    one, many = REFS.get(block.type, ((), ()))
    for k in one:
        if block.f[k] >= 0:
            block.f[k] = fn(block.f[k])
    for k in many:
        block.f[k] = [x for x in (fn(v) if v >= 0 else v for v in block.f[k]) if x >= 0]


class Nif:
    def __init__(self, blocks=None, roots=(0,), user=12, bsver=100, author=b'\x01\x00', process=b'\x01\x00',
                 export=b'\x01\x00'):
        self.blocks = list(blocks or [])
        self.roots = list(roots)
        self.user, self.bsver = user, bsver
        self.author, self.process, self.export = author, process, export    # short strings, raw (length byte first)


def _short(d, p):
    n = d[p]
    return bytes(d[p:p + 1 + n]), p + 1 + n


def read(data):
    """A Nif from bytes; NifError for anything not SE or holding a block this doesn't know."""
    if not data.startswith(HEADER):
        raise NifError('not a Gamebryo 20.2.0.7 file')
    p = len(HEADER)
    version, endian, user, n, bsver = struct.unpack_from('<IBIII', data, p)
    p += 17
    if version != VERSION or bsver != 100:
        raise NifError('only Special Edition meshes (Bethesda version 100), not %d' % bsver)
    author, p = _short(data, p)
    process, p = _short(data, p)
    export, p = _short(data, p)
    r = _R(data, p, [])
    types = [r.sized() for _ in range(r.one('H'))]
    idx = r.take('%dH' % n)
    sizes = r.take('%dI' % n)
    nstr = r.one('I')
    r.one('I')
    r.strings = [r.sized() for _ in range(nstr)]
    if r.one('I'):
        raise NifError('groups not handled')
    blocks = []
    for k in range(n):
        t = types[idx[k] & 0x7FFF]
        lay = LAYOUTS.get(t, RAW)        # (a block this doesn't know is kept as its bytes: extra data on a part's root…)
        start = r.p
        f = lay[0](r, sizes[k])
        if r.p != start + sizes[k]:
            raise NifError('%s block %d read %d bytes of %d' % (t, k, r.p - start, sizes[k]))
        blocks.append(Block(t, f))
    roots = r.ref_list()
    out = Nif(blocks, roots, user, bsver, author, process, export)
    # (the file's own string table, in its order: a block kept as bytes names its strings by their place in it. A
    # weapon's BSXFlags 'BSX', BSInvMarker 'INV' and NiStringExtraData 'Prn' are such blocks: written back with the
    # table rebuilt from the known blocks alone, they pointed at other strings and the game took the weapon for
    # scenery, 19 Dec 2026)
    out.strings = list(r.strings)
    return out


def write(nif):
    """The file's bytes: types in the order blocks first use them; strings as the file had them (read), any new
    ones after, or in the order blocks first use them for a Nif put together here."""
    strings, at = [], {}
    for s0 in getattr(nif, 'strings', None) or ():
        at.setdefault(s0, len(strings))
        strings.append(s0)

    def sid(s):
        if s not in at:
            at[s] = len(strings)
            strings.append(s)
        return at[s]

    bodies = []
    for b in nif.blocks:
        w = _W(sid)
        LAYOUTS.get(b.type, RAW)[1](w, b.f)
        bodies.append(w.bytes())
    types, tix = [], {}
    for b in nif.blocks:
        if b.type not in tix:
            tix[b.type] = len(types)
            types.append(b.type)
    h = _W(None)
    h.raw(HEADER)
    h.put('IBIII', VERSION, 1, nif.user, len(nif.blocks), nif.bsver)
    h.raw(nif.author + nif.process + nif.export)
    h.put('H', len(types))
    for t in types:
        h.sized(t)
    h.put('%dH' % len(nif.blocks), *[tix[b.type] for b in nif.blocks])
    h.put('%dI' % len(bodies), *[len(x) for x in bodies])
    enc = [s.encode('cp1252') for s in strings]
    h.put('II', len(strings), max([len(e) for e in enc] or [0]))
    for s in strings:
        h.sized(s)
    h.put('I', 0)
    h.raw(b''.join(bodies))
    h.ref_list(nif.roots)
    return h.bytes()

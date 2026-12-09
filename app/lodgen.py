"""Distant land (terrain LOD) for a worldspace, as the Creation Kit's World LOD tool makes it for Skyrim SE.

Measured from the game's own files (Skyrim - Meshes0/1.bsa, Textures5-7.bsa; 28 Nov 2026):

- lodsettings\\<world>.lod, 16 bytes: int16 south-west cell x, int16 south-west cell y, int16 stride (cells a side,
  a power of two), int16 0, int32 lowest level (4), int32 highest level (32; 16 for Japhet's Folly, whose stride is
  16). The south-west cell is the world's NAM0 / 4096 (Tamriel's is -96, -96 with stride 256, a hand-made square);
  the stride is the smallest power of two at least NAM9 - NAM0 - 1 cells (Blackreach 33 wide -> 32, Skuldafn 65 -> 64).
- Tiles: level L covers L x L cells; tile x, y = south-west + k * L (not aligned to 0: Japhet's are -9 + 4k). A level
  has a tile wherever there's land (Tamriel 2304 / 576 / 144 / 36 at 4 / 8 / 16 / 32), every one of the stride's
  square in the small worlds.
- meshes\\terrain\\<world>\\<world>.<L>.<x>.<y>.btr (NIF 20.2.0.7, user 12, Bethesda 100, author/scripts empty):
  BSMultiBoundNode 'chunk' (flags 14) -> BSTriShape 'land' (scale L, no translation: the game places the tile by
  its name; vertices in 0..4096 across the tile, z = height / L; vertex descriptor 0x0000300000000405: position as
  three floats, 4 unused bytes, UV as two halves, u = x / 4096, v = 1 - y / 4096; about 1000 vertices and 2000
  triangles, counter-clockwise from above), its BSLightingShaderProperty (type 18, flags 0x80401000 / 0x3, the same
  100 bytes in every tile) and BSShaderTextureSet ('Data\\Textures\\Terrain\\<World>\\<World>.<L>.<x>.<y>.DDS' and
  '..._n.DDS', world in its editor ID's case, 9 slots). Each border vertex is repeated below itself as a skirt:
  1000 / 2000 / 3000 units down at 4 / 8 / 16 (4000 taken at 32). With water: a second BSMultiBoundNode 'WATER' ->
  a shape with no shader and no name (descriptor 0x0000100000000004, position only), one quad a cell at that cell's
  water height. Then BSMultiBound + BSMultiBoundAABB (centre and half size in world units from the tile's corner)
  for WATER, then for the root (the land's box). Bound spheres: the box's middle, radius to the furthest vertex.
  Footer: one root, block 0. Tiles without water have six blocks.
- textures\\terrain\\<world>\\<world>.<L>.<x>.<y>.dds: 256 x 256, 8 mipmaps (down to 2 x 2), plain 32-bit X8R8G8B8
  (no alpha), what the ground looks like from far off; _n.dds: 256 x 256, 8 mipmaps, DXT5 (alpha 255), the ground's
  slope in model space: red = x (east), green = z (up), blue = y (north). Top of the picture = north.
- Object LOD (BTO) and trees (BTT, .lst): see OBJECT_LOD below; not made here.

What Skyrim's LAND gives a tile: heights (33 x 33 points a cell, 128 apart), the painted textures (each LTEX's picture,
taken here as its average colour) and the vertex colours. The CK's own diffuse is a full render of the textures; this
one is their average colours blended by the painted strengths and tinted by the vertex colours."""
import math
import struct

import dds

VERSION = 0x14020007
LEVELS = (4, 8, 16, 32)
SKIRT = {4: 1000.0, 8: 2000.0, 16: 3000.0, 32: 4000.0}
GRID = 32                   # quads along a tile's side (the game's ~1000 vertices a tile)
TEX = 256                   # pixels along a tile's texture
MIPS = 8                    # 256 down to 2
PTS = 32                    # land points along a cell (33 with the edge it shares)
CELL = 4096.0
# The CK's far-off colours against the textures' average colours mixed as painted and tinted by the vertex colours:
# a straight line a channel, fitted over 24,000 pixels of 8 of Tamriel's level-4 tiles (r 0.97-0.98; about twice as
# bright, a little more contrast). Without it the distant land came out half as bright as the game's own.
CALIBRATE = ((2.48, -28.7), (2.37, -25.5), (2.22, -15.4))

OBJECT_LOD = """Object LOD (BTO), measured (28 Nov and 3 Dec 2026, over Tamriel's 717 tiles):
- meshes\\terrain\\<world>\\objects\\<world>.<L>.<x>.<y>.bto at levels 4, 8 and 16 (Tamriel 517 / 152 / 48).
- A root NiNode, then one group a look: BSMultiBoundNode -> BSSubIndexTriShape (+ BSDistantObjectLargeRefExtraData
  for the large references' group), BSLightingShaderProperty, BSShaderTextureSet (shared by later groups of the same
  textures), BSMultiBound + BSMultiBoundAABB. Group names seen: 'Obj' (the world atlas, textures\\terrain\\<world>
  \\objects\\<world>.objects.dds), 'objsnow', and plain textures (Textures\\Landscape\\Mountains\\MountainSlab02.dds
  with tiling UVs): so a tile may use an object's own textures; no atlas is needed. 23 distinct block layouts.
- BSSubIndexTriShape (Bethesda 100) = BSTriShape (u16 triangles, u16 vertices, u32 data size, packed vertices,
  triangles, u32 particle size 0) then u32 number of segments and that many 9 bytes: u8 flags (always 0), u32 first
  triangle, u32 triangles; they add up to all the shape's triangles (all 1,743 shapes). Vertex descriptors
  0x1b00000650407 (1,131 shapes) and 0x3b00007650408 (612, with vertex colours).
- BSDistantObjectLargeRefExtraData: 5 bytes, the name and a byte 1 (all 1,142).
- What a STAT gives: MNAM, 4 x 260 bytes, the LOD model for levels 4, 8, 16, 32 ('' none): 812 of the game's 9,908
  statics have one (meshes\\lod\\...).
Made by objlod.py (segments: one a cell at level 4, see there); not yet: the large references' group (the game
puts some objects in a group of their own with BSDistantObjectLargeRefExtraData; added objects go in plain groups)."""


# ---------- where things are ----------

def stride_for(cells):
    """The lodsettings stride for a world `cells` wide: the smallest power of two that holds it (at least 4)."""
    s = 4
    while s < cells:
        s *= 2
    return s


def levels_for(stride):
    return [lv for lv in LEVELS if lv <= stride]


def settings(sw, stride, levels=None):
    levels = levels or levels_for(stride)
    return struct.pack('<hhhhii', sw[0], sw[1], stride, 0, min(levels), max(levels))


def read_settings(data):
    x, y, s, _z, lo, hi = struct.unpack_from('<hhhhii', data)
    return {'sw': (x, y), 'stride': s, 'levels': [lv for lv in LEVELS if lo <= lv <= hi]}


def tile_of(cx, cy, sw, level):
    return (sw[0] + (cx - sw[0]) // level * level, sw[1] + (cy - sw[1]) // level * level)


def mesh_path(edid, level, x, y):
    e = edid.lower()
    return 'meshes\\terrain\\%s\\%s.%d.%d.%d.btr' % (e, e, level, x, y)


def tex_path(edid, level, x, y, normal=False):
    e = edid.lower()
    return 'textures\\terrain\\%s\\%s.%d.%d.%d%s.dds' % (e, e, level, x, y, '_n' if normal else '')


def settings_path(edid):
    return 'lodsettings\\%s.lod' % edid.lower()


# ---------- the mesh (.btr) ----------

SHADER = bytes.fromhex('12000000ffffffff00000000ffffffff001040800300000000000000000000000000803f0000803f03000000'
                       '0000000000000000000000000000803f000000000000803f000000000000803f0000803f0000803f0000803f'
                       '0000803f0000000000000000')
DESC_LAND = 0x0000300000000405
DESC_WATER = 0x0000100000000004


def _sized(s):
    b = s.encode('cp1252', 'replace')
    return struct.pack('<I', len(b)) + b


def nif_file(types, blocks, strings):
    """A whole NIF file (SE: 20.2.0.7, user 12, Bethesda 100) from its blocks' types and bytes, one root (block 0)."""
    names = list(dict.fromkeys(types))
    n = len(blocks)
    out = [b'Gamebryo File Format, Version 20.2.0.7\n', struct.pack('<IBIII', VERSION, 1, 12, n, 100), b'\x01\x00' * 3,
           struct.pack('<H', len(names)), b''.join(_sized(t) for t in names),
           struct.pack('<%dH' % n, *[names.index(t) for t in types]), struct.pack('<%dI' % n, *[len(b) for b in blocks]),
           struct.pack('<II', len(strings), max([len(s) for s in strings] or [0])), b''.join(_sized(s) for s in strings),
           struct.pack('<I', 0)]
    return b''.join(out) + b''.join(blocks) + struct.pack('<II', 1, 0)


def _av(name, scale=1.0):
    return struct.pack('<iIiI3f9ffi', name, 0, -1, 14, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, scale, -1)


def _mb_node(name, children, multibound):
    return (_av(name) + struct.pack('<I%di' % len(children), len(children), *children) +
            struct.pack('<Iii', 0, multibound, 1))


_F = struct.Struct('<f')


def _f32(x):
    return _F.unpack(_F.pack(x))[0]


def _radius(verts, mid):
    """The furthest vertex from mid, worked in 32-bit floats as the game's tools do (to the last bit of theirs)."""
    best = 0.0
    for k in range(len(verts) // 3):
        dx, dy, dz = _f32(verts[3 * k] - mid[0]), _f32(verts[3 * k + 1] - mid[1]), _f32(verts[3 * k + 2] - mid[2])
        d = _f32(_f32(_f32(dx * dx) + _f32(dy * dy)) + _f32(dz * dz))
        best = max(best, d)
    return _f32(math.sqrt(best))


def _box(verts):
    xs, ys, zs = verts[0::3], verts[1::3], verts[2::3]
    lo = (min(xs), min(ys), min(zs))
    hi = (max(xs), max(ys), max(zs))
    return lo, hi


def _shape(name, scale, verts, uvs, tris, shader, bitangent=None):
    """A BSTriShape (Bethesda 100): verts flat [x, y, z, ...] in the tile's units, uvs flat [u, v, ...] or None."""
    n = len(verts) // 3
    lo, hi = _box(verts)
    mid = [(a + b) / 2 for a, b in zip(lo, hi)]
    r = _radius(verts, mid)
    desc = DESC_LAND if uvs is not None else DESC_WATER
    stride = (desc & 0xF) * 4
    ntri = len(tris) // 3
    head = _av(name, scale) + struct.pack('<4fiiiQHHI', mid[0], mid[1], mid[2], r, -1, shader, -1, desc, ntri, n,
                                          n * stride + ntri * 6)
    bt = bitangent or [0] * n
    if uvs is not None:
        data = b''.join(struct.pack('<3fI2e', verts[3 * k], verts[3 * k + 1], verts[3 * k + 2], bt[k], uvs[2 * k], uvs[2 * k + 1])
                        for k in range(n))
    else:
        data = b''.join(struct.pack('<3fI', verts[3 * k], verts[3 * k + 1], verts[3 * k + 2], bt[k]) for k in range(n))
    return head + data + struct.pack('<%dH' % len(tris), *tris) + struct.pack('<I', 0), (lo, hi)


def _aabb(box, scale):
    lo, hi = box
    hi = (hi[0], hi[1], max(hi[2], 0.0))       # (boxes reach up to 0 at least: every game tile below sea level has it so)
    if hi[2] == lo[2]:
        hi = (hi[0], hi[1], lo[2] + 2.0 ** -126)    # (a flat box keeps the least height a float has: the game's water at 0)
    return struct.pack('<6f', *([(a + b) / 2 * scale for a, b in zip(lo, hi)] + [(b - a) / 2 * scale for a, b in zip(lo, hi)]))


def texset(paths):
    return struct.pack('<I', 9) + b''.join(_sized(p) for p in paths) + struct.pack('<I', 0) * (9 - len(paths))


def water_segments(verts, tris):
    """A level-4 tile's water as the game keeps it: a BSSubIndexTriShape whose 16 segments are the tile's cells
    (column x 4 + row), each (flags 0, first INDEX = 3 x its first triangle, 2 triangles: its quad) or (0, 0, 0) where
    the cell has no water. The game hides a cell's water once the cell is loaded, by its segment: written as a plain
    BSTriShape (as Skyforge did until 4 Dec 2026) the game crashed when the player came into such a tile's cells.
    Measured over all 1,444 level-4 water shapes of Tamriel, 17,958 segments. The quads come in that order."""
    segs = [(0, 0, 0)] * 16
    for q in range(len(tris) // 6):
        v = tris[6 * q]
        col, row = int(verts[3 * v] // 1024), int(verts[3 * v + 1] // 1024)
        segs[col * 4 + row] = (0, 6 * q, 2)
    return struct.pack('<I', 16) + b''.join(struct.pack('<BII', *s) for s in segs)


def water_levels(verts, tris):
    """The water quads split by height, lowest first: [(verts, tris)], each re-numbered from 0, quads in their order."""
    by = {}
    for q in range(len(tris) // 6):
        idx = tris[6 * q:6 * q + 6]
        z = verts[3 * idx[0] + 2]
        by.setdefault(z, []).append(idx)
    out = []
    for z in sorted(by):
        gv, gt, at = [], [], {}
        for idx in by[z]:
            for v in idx:
                if v not in at:
                    at[v] = len(gv) // 3
                    gv += verts[3 * v:3 * v + 3]
                gt.append(at[v])
        out.append((gv, gt))
    return out


def btr(level, land, water=None, textures=None, bitangents=None, name='land'):
    """A .btr's bytes. land: (verts, uvs, tris) in the tile's units; water: (verts, tris) or None; textures: the
    diffuse and normal paths as the texture set names them."""
    lv, luv, ltri = land
    shape, lbox = _shape(1, float(level), lv, luv, ltri, 2, (bitangents or {}).get('land'))
    blocks = [None, shape, SHADER, texset(textures)]
    types = ['BSMultiBoundNode', 'BSTriShape', 'BSLightingShaderProperty', 'BSShaderTextureSet']
    if water and water[1]:
        # (level 4: one segmented shape a water height, lowest first, as the game's 41 tiles with more than one level
        # have it; above it one plain shape)
        groups = water_levels(water[0], water[1]) if level == 4 else [water]
        shapes, wtype = [], 'BSSubIndexTriShape' if level == 4 else 'BSTriShape'
        for gv, gt in groups:
            sh, _b = _shape(-1, float(level), gv, None, gt, -1, (bitangents or {}).get('water'))
            shapes.append(sh + water_segments(gv, gt) if level == 4 else sh)
        _s, wbox = _shape(-1, float(level), water[0], None, water[1], -1)
        k = len(shapes)
        blocks += [_mb_node(2, list(range(5, 5 + k)), 5 + k)] + shapes + [struct.pack('<i', 6 + k), _aabb(wbox, level)]
        types += ['BSMultiBoundNode'] + [wtype] * k + ['BSMultiBound', 'BSMultiBoundAABB']
        blocks[0] = _mb_node(0, [1, 4], 7 + k)
        strings = ['chunk', name, 'WATER']
    else:
        blocks[0] = _mb_node(0, [1], 4)
        strings = ['chunk', name]
    blocks += [struct.pack('<i', len(blocks) + 1), _aabb(lbox, level)]
    types += ['BSMultiBound', 'BSMultiBoundAABB']
    return nif_file(types, blocks, strings)


def texture_names(world_edid, level, x, y):
    """The texture set's paths as the CK writes them: 'Data\\Textures\\Terrain\\<World>\\<World>.<L>.<x>.<y>.DDS'."""
    base = 'Data\\Textures\\Terrain\\%s\\%s.%d.%d.%d' % (world_edid, world_edid, level, x, y)
    return [base + '.DDS', base + '_n.DDS']


# ---------- the ground, as LOD reads it ----------

class Ground:
    """A worldspace's ground for LOD. heights(cx, cy) -> 1089 heights or None; looks(cx, cy) -> land.decode's shape
    (for its textures and colours) or None; water(cx, cy) -> level or None; colour(path, key) -> (r, g, b) 0-255."""

    def __init__(self, heights, looks, water, colour, default=-2048.0):
        self._heights, self._looks, self.water, self._colour = heights, looks, water, colour
        self.default = default
        self._h, self._c = {}, {}

    # (cells kept read at once: a world of ~100 x 120 cells held every cell's heights and colours, gigabytes; the
    # tiles are made a square at a time (Job.make), so only the cells round the last ones are wanted again)
    KEEP_H, KEEP_C = 3072, 512

    @staticmethod
    def _trim(d, most):
        if len(d) > most:
            for k in list(d)[:len(d) - most // 2]:
                del d[k]

    def cell_heights(self, cx, cy):
        k = (cx, cy)
        if k not in self._h:
            self._trim(self._h, self.KEEP_H)
            self._h[k] = self._heights(cx, cy)
        return self._h[k]

    def height(self, gx, gy):
        """The height at land point (gx, gy) of the world's grid (cell x * 32 + column)."""
        cx, k = divmod(gx, PTS)
        cy, r = divmod(gy, PTS)
        for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
            if (dx and k) or (dy and r):
                continue
            h = self.cell_heights(cx + dx, cy + dy)
            if h:
                return h[(r - dy * PTS) * 33 + (k - dx * PTS)]
        return self.default

    def cell_colours(self, cx, cy):
        k = (cx, cy)
        if k not in self._c:
            self._trim(self._c, self.KEEP_C)
            self._c[k] = self._colours(cx, cy)
        return self._c[k]

    def _colours(self, cx, cy):
        d = self._looks(cx, cy)
        if not d:
            return None
        vc = bytes.fromhex(d['c']) if d.get('c') else None
        bases = [self._colour(q.get('base'), q.get('bkey')) for q in d['q']]
        layers = [[(self._colour(l.get('tex'), l.get('key')), l['a']) for l in q.get('layers', [])] for q in d['q']]
        out = []
        for r in range(33):
            for c in range(33):
                q = (1 if c >= 16 else 0) + (2 if r >= 16 else 0)
                i = (r - 16 * (q >> 1)) * 17 + (c - 16 * (q & 1))
                cr, cg, cb = bases[q]
                for (lr, lg, lb), a in layers[q]:
                    t = a[i]
                    if t > 0:
                        t = min(1.0, t)
                        cr, cg, cb = cr + (lr - cr) * t, cg + (lg - cg) * t, cb + (lb - cb) * t
                if vc:
                    o = (r * 33 + c) * 3
                    cr, cg, cb = cr * vc[o] / 255.0, cg * vc[o + 1] / 255.0, cb * vc[o + 2] / 255.0
                out.append((cr, cg, cb))
        return out

    def colour(self, gx, gy):
        cx, k = divmod(gx, PTS)
        cy, r = divmod(gy, PTS)
        for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
            if (dx and k) or (dy and r):
                continue
            c = self.cell_colours(cx + dx, cy + dy)
            if c:
                return c[(r - dy * PTS) * 33 + (k - dx * PTS)]
        return (90.0, 90.0, 90.0)


# (9 Dec 2026: at GRID 32 a level-4 tile kept one land point in four each way, 512 units apart: a karst mountain's
# ledges and gullies became smooth mounds at a distance. DETAIL_GRID gives a level its own grid: level 4 every land
# point (the near ground's own shape), level 8 every second. Set for a world of one's own (lodserve), not a game world
# patched over the game's tiles.)
DETAIL_GRID = {}


def grid_for(level):
    return DETAIL_GRID.get(level, GRID)


def land_mesh(ground, level, tx, ty):
    """(verts, uvs, tris, bitangent-free) of a tile's ground: a (GRID+1)^2 grid on the land points, skirts below its
    border."""
    GRID = grid_for(level)
    step = level * PTS // GRID                  # land points between vertices
    gx0, gy0 = tx * PTS, ty * PTS
    unit = 4096.0 / GRID
    verts, uvs = [], []
    for j in range(GRID + 1):
        for i in range(GRID + 1):
            z = ground.height(gx0 + i * step, gy0 + j * step)
            verts += (i * unit, j * unit, z / level)
            uvs += (i / GRID, 1.0 - j / GRID)
    tris = []
    w = GRID + 1
    for j in range(GRID):
        for i in range(GRID):
            a, b, c, d = j * w + i, j * w + i + 1, (j + 1) * w + i, (j + 1) * w + i + 1
            tris += (a, b, d, a, d, c)
    # the border, walked counter-clockwise (south, east, north, west), and a skirt hung below it
    ring = [i for i in range(GRID)] + [j * w + GRID for j in range(GRID)] + \
           [GRID * w + i for i in range(GRID, 0, -1)] + [j * w for j in range(GRID, 0, -1)]
    drop = SKIRT[level] / level
    first = len(verts) // 3
    for k in ring:
        verts += (verts[3 * k], verts[3 * k + 1], verts[3 * k + 2] - drop)
        uvs += (uvs[2 * k], uvs[2 * k + 1])
    n = len(ring)
    for m in range(n):
        a, b = ring[m], ring[(m + 1) % n]
        a2, b2 = first + m, first + (m + 1) % n
        tris += (a, a2, b2, a, b2, b)
    return verts, uvs, tris


def water_mesh(ground, level, tx, ty):
    """(verts, tris): a quad a cell at its water height, for the tile's cells with water."""
    verts, tris = [], []
    unit = 4096.0 / level
    # (level 4: column by column, as the game's segments go: segment column x 4 + row; above it, row by row)
    order = ([(cx, cy) for cx in range(tx, tx + level) for cy in range(ty, ty + level)] if level == 4 else
             [(cx, cy) for cy in range(ty, ty + level) for cx in range(tx, tx + level)])
    for cx, cy in order:
            w = ground.water(cx, cy)
            if w is None:
                continue
            x0, y0, z = (cx - tx) * unit, (cy - ty) * unit, w / level
            n = len(verts) // 3
            verts += (x0, y0, z, x0 + unit, y0, z, x0, y0 + unit, z, x0 + unit, y0 + unit, z)
            tris += (n, n + 1, n + 2, n + 1, n + 3, n + 2)
    return verts, tris


# ---------- the textures ----------

def _grid(ground, tx, ty, level, fn, pad):
    """fn over the land points of a level-4 tile and pad points round it: rows from the south."""
    side = level * PTS + 1 + 2 * pad
    return [fn(tx * PTS + i - pad, ty * PTS + j - pad) for j in range(side) for i in range(side)], side


def set_tex(n):
    """Pixels along a tile's pictures for the next job (256 the game's; 512 for a world of one's own with numpy: see
    DETAIL). Every part of a job reads TEX, so it's set once before the job."""
    global TEX, MIPS
    TEX = int(n)
    MIPS = max(1, TEX.bit_length() - 1)          # (down to 2 x 2: 256 -> 8, as the game's; 512 -> 9)


# (9 Dec 2026, the owner on Black Marsh: mountains "look great up close and then like smooth mounds sprinkled with
# blobs at a distance". The far picture was each point's textures' AVERAGE colours, blended: a painted mountain of five
# greys became one grey. DETAIL bakes what makes a mountain read from afar, from the ground's own shape, in world
# coordinates so tiles join: hollows and folds darker, ridges lighter (cavity over CAV_D points), steep ground darker
# and drawn with faint bedding lines that follow the height (BED units apart, wavering), and a fine grain there.
# numpy only; without it the plain picture as before.)
DETAIL = True
CAV_D = 2               # land points (256 units) to the sides for the cavity
CAV_K = 0.0028          # darkening per unit of hollow
BED = 190.0             # bedding lines apart (units of height)


def _base_images_np(ground, tx, ty, level, np):
    span = level * PTS
    pad = CAV_D + 1
    hs, side = _grid(ground, tx, ty, level, ground.height, pad)
    cs, _ = _grid(ground, tx, ty, level, ground.colour, pad)
    H = np.asarray(hs, float).reshape(side, side)               # rows from the south
    C = np.asarray(cs, float).reshape(side, side, 3)
    # pixel centres in point units (the pad point grid)
    per = span / float(TEX)
    col = (np.arange(TEX) + 0.5) * per + pad
    row = (TEX - np.arange(TEX) - 0.5) * per + pad                # (rows from the north)
    X, Y = np.meshgrid(col, row)
    x0, y0 = np.floor(X).astype(int), np.floor(Y).astype(int)
    fx, fy = X - x0, Y - y0

    def bil(A):
        a00, a10, a01, a11 = A[y0, x0], A[y0, x0 + 1], A[y0 + 1, x0], A[y0 + 1, x0 + 1]
        if A.ndim == 3:
            fx_, fy_ = fx[..., None], fy[..., None]
        else:
            fx_, fy_ = fx, fy
        return a00 * (1 - fx_) * (1 - fy_) + a10 * fx_ * (1 - fy_) + a01 * (1 - fx_) * fy_ + a11 * fx_ * fy_
    # slope (per point) and normals
    gx = np.zeros_like(H)
    gy = np.zeros_like(H)
    gx[:, 1:-1] = (H[:, 2:] - H[:, :-2]) / 256.0
    gy[1:-1, :] = (H[2:, :] - H[:-2, :]) / 256.0
    k = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    Nx, Ny, Nz = -gx * k, -gy * k, k
    diff = bil(C)
    a = np.array([c[0] for c in CALIBRATE])
    b = np.array([c[1] for c in CALIBRATE])
    diff = diff * a + b
    if DETAIL:
        d = CAV_D
        cav = np.zeros_like(H)
        cav[d:-d, d:-d] = (H[d:-d, :-2 * d] + H[d:-d, 2 * d:] + H[:-2 * d, d:-d] + H[2 * d:, d:-d]) / 4 - H[d:-d, d:-d]
        steep = np.clip((1.0 / np.maximum(k, 1e-6) - 1.25) / 1.2, 0, 1)   # (0 under ~37 degrees, 1 past ~60)
        Hp, cp, sp = bil(H), bil(cav), bil(steep)
        shade = 1.0 - np.clip(cp * CAV_K, -0.22, 0.38)            # (hollows darker, ridges lighter)
        # world position of each pixel (units), for grain and wavering bedding that join across tiles
        wx = (tx * PTS + X - pad) * 128.0
        wy = (ty * PTS + Y - pad) * 128.0
        wav = 40.0 * np.sin(wx / 731.0 + np.sin(wy / 517.0) * 1.7) + 25.0 * np.sin(wy / 389.0 - wx / 911.0)
        ph = (Hp + wav) / BED
        line = np.clip(1.0 - np.abs(ph - np.round(ph)) * 7.0, 0, 1)    # (thin dark bands)
        grain = (np.sin(wx * 0.031 + np.sin(wy * 0.017) * 2.0) * np.sin(wy * 0.029 - wx * 0.013)) * 0.5
        shade = shade * (1.0 - sp * (0.04 + 0.13 * line - 0.06 * grain))
        diff = diff * shade[..., None]
    dif = np.clip(np.rint(diff), 0, 255).astype(np.uint8)
    out_d = np.concatenate([dif, np.full((TEX, TEX, 1), 255, np.uint8)], 2)
    nx, ny, nz = bil(Nx), bil(Ny), bil(Nz)
    ln = 127.5 / np.sqrt(nx * nx + ny * ny + nz * nz)
    out_n = np.stack([(nx * ln + 128).astype(int), (nz * ln + 128).astype(int), (ny * ln + 128).astype(int),
                      np.full(nx.shape, 255)], 2)
    out_n = np.clip(out_n, 0, 255).astype(np.uint8)
    return bytearray(out_d.tobytes()), bytearray(out_n.tobytes())


def base_images(ground, tx, ty, level=4, plain=False):
    """(diffuse, normal) RGBA bytes, TEX x TEX, rows from the north, straight from the land points (level 4: two
    pixels a point at 256, each the mix of the four points round its middle). With numpy and not plain (a game world's
    changed cells are laid into the game's own pictures: kept like them), the DETAIL picture."""
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None and not plain:
        return _base_images_np(ground, tx, ty, level, np)
    span = level * PTS                          # land points across the tile
    side = span + 3
    hs, _ = _grid(ground, tx, ty, level, ground.height, 1)
    cs, _ = _grid(ground, tx, ty, level, ground.colour, 1)
    # each point's slope, from the heights either side (as the game's own land normals are)
    nrm = [None] * (side * side)
    for j in range(1, side - 1):
        for i in range(1, side - 1):
            o = j * side + i
            dx = (hs[o + 1] - hs[o - 1]) / 256.0
            dy = (hs[o + side] - hs[o - side]) / 256.0
            k = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
            nrm[o] = (-dx * k, -dy * k, k)
    per = span / float(TEX)                     # points a pixel
    diff = bytearray(TEX * TEX * 4)
    norm = bytearray(TEX * TEX * 4)
    for row in range(TEX):
        fy = (TEX - row - 0.5) * per + 1        # (+1: the pad point)
        y0 = int(fy)
        ty_ = fy - y0
        for col in range(TEX):
            fx = (col + 0.5) * per + 1
            x0 = int(fx)
            tx_ = fx - x0
            o = y0 * side + x0
            w00, w10, w01, w11 = (1 - tx_) * (1 - ty_), tx_ * (1 - ty_), (1 - tx_) * ty_, tx_ * ty_
            c00, c10, c01, c11 = cs[o], cs[o + 1], cs[o + side], cs[o + side + 1]
            p = (row * TEX + col) * 4
            for ch in range(3):
                a, b = CALIBRATE[ch]
                v = (c00[ch] * w00 + c10[ch] * w10 + c01[ch] * w01 + c11[ch] * w11) * a + b
                diff[p + ch] = 0 if v < 0 else 255 if v > 255 else int(v + 0.5)
            diff[p + 3] = 255
            n00, n10, n01, n11 = nrm[o], nrm[o + 1], nrm[o + side], nrm[o + side + 1]
            nx = n00[0] * w00 + n10[0] * w10 + n01[0] * w01 + n11[0] * w11
            ny = n00[1] * w00 + n10[1] * w10 + n01[1] * w01 + n11[1] * w11
            nz = n00[2] * w00 + n10[2] * w10 + n01[2] * w01 + n11[2] * w11
            k = 127.5 / math.sqrt(nx * nx + ny * ny + nz * nz)
            norm[p] = int(nx * k + 128)
            norm[p + 1] = int(nz * k + 128)     # (green is up, blue is north: model space as the game keeps it)
            norm[p + 2] = int(ny * k + 128)
            norm[p + 3] = 255
    return diff, norm


def join_children(kids):
    """A level's picture from its four children's (south-west, south-east, north-west, north-east), each 256 x 256:
    put side by side (north at the top) and halved."""
    big = bytearray(TEX * 2 * TEX * 2 * 4)
    row = TEX * 2 * 4
    for q, px in enumerate(kids):
        ox = (q & 1) * TEX
        oy = 0 if q & 2 else TEX                # (the northern two on top)
        for r in range(TEX):
            s = r * TEX * 4
            d = (oy + r) * row + ox * 4
            big[d:d + TEX * 4] = px[s:s + TEX * 4]
    half, _w, _h = dds._half(bytes(big), TEX * 2, TEX * 2)
    return bytearray(half)


def renormalize(px):
    """A normal map's pixels made unit length again (halving shortens them)."""
    out = bytearray(px)
    for p in range(0, len(px), 4):
        x, y, z = px[p] - 127.5, px[p + 1] - 127.5, px[p + 2] - 127.5
        k = 127.5 / (math.sqrt(x * x + y * y + z * z) or 1.0)
        out[p], out[p + 1], out[p + 2] = int(x * k + 128), int(y * k + 128), int(z * k + 128)
    return out


def _chain(px, w, h, n):
    out = [(w, h, bytes(px))]
    while len(out) < n:
        px, w, h = dds._half(out[-1][2], out[-1][0], out[-1][1])
        out.append((w, h, px))
    return out


def diffuse_dds(px):
    """256 x 256 RGBA -> the game's plain 32-bit X8R8G8B8 DDS with 8 mipmaps (no alpha)."""
    levels = _chain(px, TEX, TEX, MIPS)
    head = b'DDS ' + struct.pack('<7I', 124, 0x2100F, TEX, TEX, TEX * 4, 0, MIPS) + b'\0' * 44
    head += struct.pack('<2I4s5I', 32, 0x40, b'\0\0\0\0', 32, 0xFF0000, 0xFF00, 0xFF, 0)
    head += struct.pack('<5I', 0x401008, 0, 0, 0, 0)
    body = []
    for w, h, p in levels:
        bgra = bytearray(p)
        bgra[0::4], bgra[2::4] = p[2::4], p[0::4]
        body.append(bytes(bgra))
    return head + b''.join(body)


def _dxt5_offsets(w, h, n):
    out, o = [], 128
    for m in range(n):
        mw, mh = max(1, w >> m), max(1, h >> m)
        out.append(o)
        o += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * 16
    return out


ALPHA_255 = struct.pack('<BB', 255, 255) + b'\0' * 6


def normal_dds(px, keep=None, old=None):
    """256 x 256 RGBA -> DXT5 with 8 mipmaps, as the game's _n files. keep(m, bx, by) -> True copies that block
    from old (the game's own file) instead of encoding it again (a few changed cells leave the rest exactly)."""
    levels = _chain(px, TEX, TEX, MIPS)
    offs = _dxt5_offsets(TEX, TEX, MIPS) if old else None
    out = []
    for m, (w, h, p) in enumerate(levels):
        bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
        for by in range(bh):
            for bx in range(bw):
                if old and keep and keep(m, bx, by):
                    o = offs[m] + (by * bw + bx) * 16
                    out.append(old[o:o + 16])
                    continue
                blk = []
                for y in range(4):
                    yy = min(by * 4 + y, h - 1)
                    for x in range(4):
                        q = (yy * w + min(bx * 4 + x, w - 1)) * 4
                        blk.append(p[q:q + 4])
                out.append(ALPHA_255 + dds._colour_block(blk, True))
    head = b'DDS ' + struct.pack('<7I', 124, 0xA1007, TEX, TEX, TEX * TEX, 0, MIPS) + b'\0' * 44
    head += struct.pack('<2I4s5I', 32, 4, b'DXT5', 0, 0, 0, 0, 0)
    head += struct.pack('<5I', 0x401008, 0, 0, 0, 0)
    return head + b''.join(out)


# ---------- a whole job ----------

class Job:
    """The files of a world's distant land: make(tiles) -> {path under Data: bytes}.

    ground: Ground; edid: the world's editor ID; sw, stride: its lodsettings square; levels: the levels to make.
    For a game world, `game(path)` gives its own file's bytes (or None) and `dirty_looks` / `dirty_slope` the cells
    whose textures / heights changed: pictures start from the game's own and only those cells are drawn again."""

    def __init__(self, ground, edid, sw, stride, levels=None, game=None, dirty_looks=None, dirty_slope=None, progress=None):
        self.g, self.edid, self.sw, self.stride = ground, edid, tuple(sw), stride
        self.levels = levels or levels_for(stride)
        self.game = game
        self.dl, self.ds = dirty_looks, dirty_slope
        self.progress = progress or (lambda done, total, what: None)
        self._img = {}

    # which pixels of a tile belong to changed cells
    def _mask(self, level, tx, ty, cells):
        if cells is None:
            return None
        per = TEX // level                      # pixels a cell
        hit = [(cx - tx, cy - ty) for cx, cy in cells if tx <= cx < tx + level and ty <= cy < ty + level]
        if not hit:
            return set()
        return {(i, level - 1 - j) for i, j in hit}, per     # (cell column, cell row from the north)

    def _touches(self, level, tx, ty, cells):
        return cells is None or any(tx <= cx < tx + level and ty <= cy < ty + level for cx, cy in cells)

    def images(self, level, tx, ty):
        """(diffuse, normal) pixels of a tile, from the game's own pictures where nothing changed."""
        k = (level, tx, ty)
        if k in self._img:
            return self._img[k]
        if level == 4 or level <= min(self.levels):
            fresh = base_images(self.g, tx, ty, level, plain=bool(self.game))
        else:
            h = level // 2
            kids = [self.images(h, tx + (q & 1) * h, ty + (q >> 1) * h) if
                    (self._touches(h, tx + (q & 1) * h, ty + (q >> 1) * h, self._either())) else None for q in range(4)]
            if any(k_ is None for k_ in kids):
                blank = bytearray(TEX * TEX * 4)
                kids = [k_ or (blank, blank) for k_ in kids]
            fresh = (join_children([k_[0] for k_ in kids]), renormalize(join_children([k_[1] for k_ in kids])))
        if self.game:
            fresh = (self._patch(level, tx, ty, fresh[0], False, self.dl), self._patch(level, tx, ty, fresh[1], True, self.ds))
        self._img[k] = fresh
        return fresh

    def _either(self):
        if self.dl is None or self.ds is None:
            return None
        return set(self.dl) | set(self.ds)

    def _old_pixels(self, level, tx, ty, normal):
        data = self.game(tex_path(self.edid, level, tx, ty, normal)) if self.game else None
        if not data:
            return None, None
        got = dds.decode(data, TEX)
        if not got or got[0] != TEX or got[1] != TEX:
            return None, None
        return bytearray(got[2]), data

    def _patch(self, level, tx, ty, fresh, normal, cells):
        old, _data = self._old_pixels(level, tx, ty, normal)
        m = self._mask(level, tx, ty, cells)
        if old is None or m is None:
            return fresh
        if not m:
            return old
        hit, per = m
        for ci, cj in hit:
            for r in range(cj * per, (cj + 1) * per):
                a = (r * TEX + ci * per) * 4
                old[a:a + per * 4] = fresh[a:a + per * 4]
        return old

    def _keep(self, level, tx, ty, cells):
        """keep(m, bx, by) for normal_dds: blocks of mipmap m wholly outside the changed cells."""
        m = self._mask(level, tx, ty, cells)
        if not m:
            return None
        hit, per = m

        def keep(mip, bx, by):
            size = 4 << mip                     # top-level pixels a block covers
            x0, y0 = bx * size, by * size
            for ci, cj in hit:
                if x0 < (ci + 1) * per and ci * per < x0 + size and y0 < (cj + 1) * per and cj * per < y0 + size:
                    return False
            return True
        return keep

    def tiles_for(self, cells):
        """{level: [(x, y)]} of the tiles covering these cells."""
        out = {}
        for lv in self.levels:
            out[lv] = sorted({tile_of(cx, cy, self.sw, lv) for cx, cy in cells})
        return out

    def make(self, cells, with_settings=True, emit=None):
        """{path: bytes} of every tile over the cells (and the lodsettings); with emit(path, bytes) each file goes there
        as it's made instead (nothing kept: a big world's tiles are hundreds of MB). Tiles are made a top-level square
        at a time, children before parents, and a child's pictures are let go once its parent has them."""
        tiles = self.tiles_for(cells)
        want = {lv: set(v) for lv, v in tiles.items()}
        total = sum(len(v) for v in tiles.values())
        files = {}
        put = emit or files.__setitem__
        done = [0]
        lo, hi = min(self.levels), max(self.levels)

        def visit(lv, tx, ty):
            kids = []
            if lv > lo:
                h = lv // 2
                for q in range(4):
                    kx, ky = tx + (q & 1) * h, ty + (q >> 1) * h
                    if (kx, ky) in want[h] or self._touches(h, kx, ky, self._either()):
                        visit(h, kx, ky)
                        kids.append((h, kx, ky))
            if (tx, ty) in want[lv]:
                self.progress(done[0], total, 'level %d tile %d, %d' % (lv, tx, ty))
                for path, data in self.tile(lv, tx, ty).items():
                    put(path, data)
                done[0] += 1
            elif lv < hi:
                self.images(lv, tx, ty)
            for k in kids:
                self._img.pop(k, None)
        for tx, ty in tiles[hi]:
            visit(hi, tx, ty)
            self._img.pop((hi, tx, ty), None)
        if with_settings:
            put(settings_path(self.edid), settings(self.sw, self.stride, self.levels))
        self.progress(total, total, 'done')
        return files

    def paths(self, cells, with_settings=True):
        """The paths make() writes, before it runs."""
        out = [p for lv, ts in self.tiles_for(cells).items() for tx, ty in ts
               for p in (mesh_path(self.edid, lv, tx, ty), tex_path(self.edid, lv, tx, ty), tex_path(self.edid, lv, tx, ty, True))]
        return out + ([settings_path(self.edid)] if with_settings else [])

    def tile(self, level, tx, ty):
        mesh = land_mesh(self.g, level, tx, ty)
        water = water_mesh(self.g, level, tx, ty)
        d, n = self.images(level, tx, ty)
        out = {mesh_path(self.edid, level, tx, ty): btr(level, mesh, water, texture_names(self.edid, level, tx, ty))}
        out[tex_path(self.edid, level, tx, ty)] = diffuse_dds(d)
        old = None
        if self.game:
            old = self.game(tex_path(self.edid, level, tx, ty, True))
        keep = self._keep(level, tx, ty, self.ds) if old else None
        out[tex_path(self.edid, level, tx, ty, True)] = normal_dds(n, keep, old)
        return out


# ---------- the load order's worlds ----------

def texture_colours(gd):
    """colour(path, key) for Ground: a landscape texture's average colour (its LTEX's picture), read once."""
    import land
    seen, tex = {}, {}

    def colour(path, key):
        if not path and key:
            try:
                path = land.texture_of_fid(gd, gd.from_key(key), tex)
            except (KeyError, ValueError):
                path = None
        path = path or land.DEFAULT_TEXTURE
        if path not in seen:
            c = None
            try:
                c = dds.average_colour(gd.read_file(path), 16)
            except (OSError, KeyError, ValueError, struct.error):
                c = None
            seen[path] = tuple(float(v) for v in c) if c else (90.0, 90.0, 90.0)
        return seen[path]
    return colour


def game_ground(gd, world, edited=None, colour=None):
    """A Ground over a world of the load order; edited {(x, y): land.decode's shape} lays unsaved ground over."""
    import land
    import outside
    edited = edited or {}

    def heights(cx, cy):
        if (cx, cy) in edited:
            return edited[(cx, cy)]['h']
        e = gd.land_at(world, cx, cy)
        if not e:
            return None
        v = gd.plugins[e[0]].fields(e[1]).get('VHGT')
        return land.heights_of(v) if v else None

    tex = {}

    def looks(cx, cy):
        if (cx, cy) in edited:
            return edited[(cx, cy)]
        # (decoded here, not through outside.land_of: that keeps every cell it's asked for, for the view, and a
        # saved a height-map world's 12,100 cells took the LOD job from 1 GB to over 2.3 (6 Dec 2026). Ground keeps the
        # recent ones itself)
        e = gd.land_at(world, cx, cy)
        return land.decode(gd, e, tex) if e else None

    grid = gd.grid(world)

    def water(cx, cy):
        # (a cell's distant water only where some of its ground lies under it, as the CK's tiles have it: 97.6% of
        # 2,380 cells of Tamriel's level-4 tiles agree, 25% when every cell with the water flag got a quad: inland
        # cells with the world's sea far under their ground)
        c = grid.get((cx, cy))
        w = outside.water_of(gd, world, c) if c is not None else None
        if w is None:
            return None
        h = heights(cx, cy)
        return w if h is None or min(h) < w else None

    default = outside.world_water(gd, world)[0]
    return Ground(heights, looks, water, colour or texture_colours(gd), default)


def game_settings(gd, edid):
    """The game's own lodsettings for a world, or None."""
    try:
        return read_settings(gd.read_file(settings_path(edid)))
    except (OSError, KeyError, struct.error):
        return None


def looks_key(d):
    """What a cell's ground looks like, as something to compare (textures and strengths, vertex colours)."""
    if not d:
        return None
    return (d.get('c'), tuple((q.get('bkey') or q.get('base'), tuple((l.get('key') or l.get('tex'), tuple(l['a']))
                                                                   for l in q.get('layers', []))) for q in d['q']))

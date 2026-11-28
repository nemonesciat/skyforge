"""Skyrim SE navmeshes (NAVM's NVNM): where people can walk.

The layout, checked against every navmesh in the game (decode, then encode gives the same bytes):
  version u32 (12), magic u32 (0xA5E9A03C), worldspace u32 (0 inside), then the parent cell u32 inside, or grid
  y i16, x i16 outside;
  vertices: count u32, x y z f32 each;
  triangles: count u32, each vertices 3 x i16, edges 3 x i16 (the triangle across each edge, -1 none: 0-1, 1-2,
    2-0), flags u16, cover u16;
  edge links (to another navmesh, across a cell edge or portal): count u32, each type u32, navmesh u32 (form ID),
    triangle i16 (10 bytes: all 20,224 of the game's navmeshes read so; none with an 11th "edge index" byte);
  door triangles: count u32, each triangle i16, door CRC u32, door reference u32;
  cover triangles: count u32, i16 each;
  the lookup grid: divisor u32, cell size x, y f32, bounds min xyz, max xyz f32, then divisor x divisor cells, each a
    count u32 and that many triangle i16.
Form IDs are as the file wrote them (re-pointed by fidmap when copied).
"""
import struct

MAGIC = 0xA5E9A03C
VERSION = 12

# triangle flags (as xEdit names them)
TRI_EDGE_LINK = (0x0001, 0x0002, 0x0004)       # edge 0-1, 1-2, 2-0 links to another navmesh
TRI_DELETED = 0x0008
TRI_NO_LARGE = 0x0010
TRI_OVERLAPPING = 0x0020
TRI_PREFERRED = 0x0040
TRI_WATER = 0x0200
TRI_DOOR = 0x0400
TRI_FOUND = 0x0800


class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def take(self, fmt):
        v = struct.unpack_from('<' + fmt, self.b, self.p)
        self.p += struct.calcsize('<' + fmt)
        return v if len(v) > 1 else v[0]


def decode(b):
    """NVNM bytes -> a dict (see the module's notes). Raises ValueError when the bytes aren't consumed exactly."""
    r = Reader(b)
    out = {}
    out['version'], out['magic'], out['world'] = r.take('III')
    if out['world']:
        out['grid'] = r.take('hh')                  # (y, x)
        out['cell'] = None
    else:
        out['cell'] = r.take('I')
        out['grid'] = None
    n = r.take('I')
    out['verts'] = [r.take('fff') for _ in range(n)]
    n = r.take('I')
    out['tris'] = [list(r.take('hhhhhhHH')) for _ in range(n)]
    n = r.take('I')
    out['links'] = [list(r.take('IIh')) for _ in range(n)]
    n = r.take('I')
    out['doors'] = [list(r.take('hII')) for _ in range(n)]
    n = r.take('I')
    out['cover'] = [r.take('h') for _ in range(n)]
    out['divisor'] = r.take('I')
    out['grid_size'] = r.take('ff')
    out['bounds'] = r.take('ffffff')
    cells = []
    for _ in range(out['divisor'] * out['divisor']):
        k = r.take('I')
        cells.append([r.take('h') for _ in range(k)] if k else [])
    out['cells'] = cells
    if r.p != len(b):
        raise ValueError('NVNM: %d bytes left over' % (len(b) - r.p))
    return out


def encode(d):
    o = [struct.pack('<III', d['version'], d['magic'], d['world'])]
    o.append(struct.pack('<hh', *d['grid']) if d['world'] else struct.pack('<I', d['cell']))
    o.append(struct.pack('<I', len(d['verts'])) + b''.join(struct.pack('<fff', *v) for v in d['verts']))
    o.append(struct.pack('<I', len(d['tris'])) + b''.join(struct.pack('<hhhhhhHH', *t) for t in d['tris']))
    o.append(struct.pack('<I', len(d['links'])) + b''.join(struct.pack('<IIh', *l) for l in d['links']))
    o.append(struct.pack('<I', len(d['doors'])) + b''.join(struct.pack('<hII', *x) for x in d['doors']))
    o.append(struct.pack('<I', len(d['cover'])) + b''.join(struct.pack('<h', c) for c in d['cover']))
    o.append(struct.pack('<I', d['divisor']) + struct.pack('<ff', *d['grid_size']) + struct.pack('<6f', *d['bounds']))
    for c in d['cells']:
        o.append(struct.pack('<I', len(c)) + b''.join(struct.pack('<h', t) for t in c))
    return b''.join(o)

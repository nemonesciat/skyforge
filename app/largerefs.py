"""Large references: a world's big placed things the game keeps drawing in full detail out to uLargeRefLODGridSize
cells (11 x 11 by default) instead of swapping to their far-off (LOD) model past the loaded 5 x 5. The Creation Kit
writes them into the world record as RNAM fields; Skyforge does the same at Save (8 Dec 2026, the owner: big cliffs and
canopy trees turning into far versions a few cells away).

Layout, read from Skyrim.esm's Tamriel (8,455 RNAM, 160,247 entries, 34,034 references):
  RNAM = grid y i16, grid x i16, count u32, then count x (reference u32, y i16, x i16)
  the header is a cell; its list holds every large reference whose placed bounds reach into that cell (a thing two
  cells wide is listed under both: Tamriel's references are listed 1, 2, 4, 9... times); each entry's y, x is the
  reference's own cell. No header holds more than 100 (the game's own maximum: kept).
What Bethesda marked, measured: half their large references are >= 1,685 units across as placed (90% >= 877); about
three quarters of their statics >= 1,500 across are marked; about 3 a cell over Tamriel.

In Skyforge the marks are kept per world as edits '$largerefs|<world key>' = {reference key: True / False} over what
the world record already lists; Save works the cells out again from where everything stands then."""
import math
import struct

MAX_PER_CELL = 100
CELL = 4096.0
DEFAULT_MIN = 1500.0       # (units across as placed: about Bethesda's choice)


def decode(rnams):
    """[RNAM bytes] -> {reference form id (file-local u32): [(cell x, cell y) it's listed under]} and its own cells."""
    out, own = {}, {}
    for d in rnams:
        if len(d) < 8:
            continue
        hy, hx, n = struct.unpack_from('<hhI', d)
        for k in range(n):
            if 8 + 8 * k + 8 > len(d):
                break
            f, y, x = struct.unpack_from('<Ihh', d, 8 + 8 * k)
            out.setdefault(f, []).append((hx, hy))
            own[f] = (x, y)
    return out, own


def encode(entries):
    """entries: [(form id u32, own cell (x, y), [cells (x, y) its bounds reach])] -> [RNAM bytes], sorted by cell
    (y, then x), at most MAX_PER_CELL a cell (the biggest kept: entries come biggest first)."""
    by = {}
    for fid, (ox, oy), cells in entries:
        for (cx, cy) in cells:
            lst = by.setdefault((cy, cx), [])
            if len(lst) < MAX_PER_CELL:
                lst.append((fid, oy, ox))
    out = []
    for (cy, cx) in sorted(by):
        lst = by[(cy, cx)]
        out.append(struct.pack('<hhI', cy, cx, len(lst)) + b''.join(struct.pack('<Ihh', f, y, x) for f, y, x in lst))
    return out


def _mat(rx, ry, rz):
    """The game's pose (local -> world), as place_mountains / meshmerge: three.js Euler XYZ of the negated angles."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [[cb * cc, -cb * sc, sb],
            [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
            [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb]]


SPHERE = 1.2               # (the bounding sphere round the OBND box, enlarged: see footprint)


def footprint(obnd, p, s):
    """The cells (x, y) a placed thing reaches, and its size across (largest side, scaled). The reach is a sphere round
    the middle of its OBND box (scaled, turned as placed), SPHERE times the box's half diagonal: measured against
    Skyrim.esm's 34,034 large references, a plain sphere lists the same cells as Bethesda for 80% and too few for 15%
    (the CK uses the model's own bounds); 1.2 times leaves 3% short for 15% more entries (a cell too many only draws a
    little extra; one too few lets the thing turn into its far version early). The own cell matched 100%."""
    x0, y0, z0, x1, y1, z1 = obnd
    m = _mat(p[3], p[4], p[5])
    c = ((x0 + x1) / 2 * s, (y0 + y1) / 2 * s, (z0 + z1) / 2 * s)
    cx = p[0] + m[0][0] * c[0] + m[0][1] * c[1] + m[0][2] * c[2]
    cy = p[1] + m[1][0] * c[0] + m[1][1] * c[1] + m[1][2] * c[2]
    r = SPHERE * 0.5 * math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) * s
    cells = []
    for gy in range(int(math.floor((cy - r) / CELL)), int(math.floor((cy + r) / CELL)) + 1):
        for gx in range(int(math.floor((cx - r) / CELL)), int(math.floor((cx + r) / CELL)) + 1):
            nx = min(max(cx, gx * CELL), gx * CELL + CELL)
            ny = min(max(cy, gy * CELL), gy * CELL + CELL)
            if (nx - cx) ** 2 + (ny - cy) ** 2 <= r * r:
                cells.append((gx, gy))
    size = max(x1 - x0, y1 - y0, z1 - z0) * s
    return cells, size

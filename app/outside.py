"""Outside: a worldspace's cells as the Render Window streams them, its map markers, and its map picture.

cells(): for each grid square asked for, its ground (land.decode: 33 x 33 heights, colours, painted textures),
its water level (the cell's own, XCLW, when it has water; the world's default otherwise; none for a cell that says
it has none), and its things (the server's cell_things, with the unsaved edits laid over).

world(): the worldspace's extent, default water, and its map markers (the places on the game's map: references
with map marker data, XMRK, named by their FULL), to jump to.

map_png(): the whole worldspace as one picture: each cell 16 pixels across, coloured by height (low green, high
rock, snow on the peaks), lit from the north-west, water drawn blue over land below its level. Made once and kept
in cache/ beside Skyforge; made again when the load order changes."""
import os
import struct
import threading
import zlib

import home
import land
import tes4

CELL = 4096
NO_WATER = 0x7F7FFFFF
PX = 16                         # map pixels a cell


def world_water(gd, world):
    """(default land height, default water height) of a worldspace (DNAM), following its parent's when it has none."""
    f = gd.fields(world)
    d = f.get('DNAM')
    if d and len(d) >= 8:
        return struct.unpack_from('<2f', d)
    parent = gd.parent_world(world, 8)
    return world_water(gd, parent) if parent is not None and parent != world else (-2048.0, 0.0)


def water_of(gd, world, cell):
    """A cell's water level, or None where it has none."""
    if cell is None:
        return world_water(gd, world)[1]
    f = gd.fields(cell)
    data = f.get('DATA', b'\0')
    flags = data[0] if data else 0
    if not flags & 0x2:
        return None
    w = f.get('XCLW')
    if w and len(w) >= 4 and struct.unpack_from('<I', w)[0] != NO_WATER:
        level = struct.unpack_from('<f', w)[0]
        # (some cells keep a huge number, 4294953216 and the like, meaning no water of their own)
        return round(level, 2) if abs(level) < 1e6 else None
    return world_water(gd, world)[1]


_land = {}


def land_of(gd, world, x, y):
    entry = gd.land_at(world, x, y)
    if not entry:
        return None
    k = (entry[0], entry[1].offset)
    if k not in _land:
        _land[k] = land.decode(gd, entry, {})
    return _land[k]


def hidden_quarters(gd, cell):
    """Which quarters of a cell's ground the game leaves undrawn (XCLC's land flags, bit q for quarter q: 0 south-west,
    1 south-east, 2 north-west, 3 north-east). The walled cities hide their ground where street and floor meshes
    stand in for it (Whiterun's 5,-2 hides all four); you still walk on it."""
    if cell is None:
        return 0
    f = gd.fields(cell).get('XCLC')
    return struct.unpack_from('<I', f, 8)[0] & 0xF if f and len(f) >= 12 else 0


def cells(gd, world, xys, things_of):
    """[{x, y, cell, land, water, things}] for grid squares of a worldspace (land['hide']: hidden quarters)."""
    grid = gd.grid(world)
    out = []
    parent = gd.parent_world(world, 1)      # (a walled city's world on its parent's ground: Whiterun's on Tamriel's)
    for x, y in xys:
        c = grid.get((x, y))
        lc = gd.land_cell(world, x, y)
        ground = land_of(gd, world, x, y)
        if ground is not None:
            ground = dict(ground, hide=hidden_quarters(gd, c))
        out.append({'x': x, 'y': y, 'cell': gd.key(c) if c is not None else None,
                    'land_cell': gd.key(lc) if lc is not None else None,
                    # (the city's own ground here, not its parent's: the game shows it only inside the walls; outside
                    # them it draws the parent world's, which an edit here doesn't change)
                    'city_own': gd.edid(parent) or 'the outside world' if parent is not None and c is not None and lc == c else None,
                    'land': ground, 'water': water_of(gd, world, c),
                    'things': things_of(c) if c is not None else []})
    return out


def markers(gd, world):
    """The map markers of a worldspace: [{name, p, kind}] (p: x, y, z, turn)."""
    out = []
    persistent = gd.world_persistent.get(world)
    seen = set()
    for c in [persistent] + list(gd.grid(world).values()):
        for rfid, (i, rec) in gd.cell_refs.get(c, {}).items():
            if rec.tag != 'REFR' or rfid in seen:
                continue
            data = gd.plugins[i].data(rec)
            if b'XMRK' not in data:
                continue
            seen.add(rfid)
            name, pos, kind = '', None, 0
            after_marker = False
            for tag, b in tes4.iter_subrecords(data):
                if tag == 'XMRK':
                    after_marker = True
                elif tag == 'FULL' and after_marker:
                    name = gd.text(i, 'REFR', 'FULL', b)
                elif tag == 'TNAM' and after_marker and len(b) >= 1:
                    kind = b[0]
                elif tag == 'DATA' and len(b) >= 24:
                    pos = struct.unpack_from('<6f', b)
            if pos and name:
                out.append({'name': name, 'p': [round(pos[0]), round(pos[1]), round(pos[2]), round(pos[5], 3)],
                            'kind': kind, 'key': gd.key(rfid)})
    out.sort(key=lambda m: m['name'].lower())
    return out


def world(gd, wkey):
    w = gd.from_key(wkey)
    grid = gd.grid(w)
    xs = [x for x, _y in grid] or [0]
    ys = [y for _x, y in grid] or [0]
    _land_h, water = world_water(gd, w)
    return {'id': wkey, 'edid': gd.edid(w), 'name': gd.name(w), 'bounds': [min(xs), min(ys), max(xs), max(ys)],
            'water': water, 'markers': markers(gd, w), 'cells': len(grid),
            'middle': [(min(xs) + max(xs) + 1) / 2 * CELL, (min(ys) + max(ys) + 1) / 2 * CELL]}


# ---------- the map picture ----------

def _png(w, h, rows):
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


# height colours: (height, r, g, b), blended between
_RAMP = [(-6000, 30, 40, 34), (-500, 52, 66, 46), (0, 70, 86, 56), (2500, 96, 104, 70), (6000, 112, 106, 88),
         (11000, 128, 122, 112), (16000, 184, 188, 194), (22000, 236, 240, 244)]


def _colour(z):
    for k in range(len(_RAMP) - 1):
        a, b = _RAMP[k], _RAMP[k + 1]
        if z <= b[0]:
            t = max(0.0, (z - a[0]) / (b[0] - a[0]))
            return [a[n] + (b[n] - a[n]) * t for n in (1, 2, 3)]
    return list(_RAMP[-1][1:])


_map_lock = threading.Lock()


def map_png(gd, wkey, stamp):
    """The worldspace's map picture (bytes), cached by the load order's stamp."""
    w = gd.from_key(wkey)
    cache = os.path.join(home.HOME, 'cache')
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, 'map-%s-%08x.png' % (wkey.replace(':', '-'), zlib.crc32(stamp.encode()) & 0xFFFFFFFF))
    with _map_lock:
        if os.path.exists(path):
            with open(path, 'rb') as f:
                return f.read()
        info = world(gd, wkey)
        x0, y0, x1, y1 = info['bounds']
        cw, ch = x1 - x0 + 1, y1 - y0 + 1
        W, H = cw * PX, ch * PX
        heights = [[None] * W for _ in range(H)]
        water = [[None] * W for _ in range(H)]
        for (cx, cy), c in gd.grid(w).items():
            entry = gd.land_at(w, cx, cy)
            wl = water_of(gd, w, c)
            if not entry:
                continue
            i, rec = entry
            vh = gd.plugins[i].fields(rec).get('VHGT')
            if not vh:
                continue
            put_cell(heights, water, land.heights_of(vh), (cx - x0) * PX, (y1 - cy) * PX, wl)   # (north up)
        png = relief_png(W, H, heights, water)
        with open(path, 'wb') as f:
            f.write(png)
        return png


def put_cell(heights, water, h, px0, py0, wl=None):
    """One cell's 33 x 33 heights into a map's pixel rows (PX a cell, north up) at (px0, py0), its top-left."""
    step = 32 // PX                               # (a land point every `step` points makes a pixel)
    for r in range(PX):
        row, wrow = heights[py0 + PX - 1 - r], water[py0 + PX - 1 - r]
        for c2 in range(PX):
            row[px0 + c2] = h[(r * step) * 33 + c2 * step]
            wrow[px0 + c2] = wl


def relief_png(W, H, heights, water):
    """A map picture from rows of heights (None: no ground) and water levels: coloured by height, lit from the
    north-west, water where the ground is under it."""
    out = []
    for y in range(H):
        row, line = heights[y], bytearray()
        up = heights[y - 1] if y else row
        wrow = water[y]
        for x in range(W):
            z = row[x]
            if z is None:
                line += b'\x14\x18\x1c'
                continue
            zl = row[x - 1] if x and row[x - 1] is not None else z
            zu = up[x] if up[x] is not None else z
            shade = max(0.55, min(1.35, 1.0 + ((zl - z) + (zu - z)) / 600.0))
            wl = wrow[x]
            if wl is not None and z < wl:
                d = min(1.0, (wl - z) / 1500.0)
                rgb = [44 - 20 * d, 78 - 30 * d, 96 - 22 * d]
            else:
                rgb = [v * shade for v in _colour(z)]
            line += bytes(max(0, min(255, int(v))) for v in rgb)
        out.append(line)
    return _png(W, H, out)

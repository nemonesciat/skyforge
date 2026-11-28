"""Distant land (terrain LOD) brought in line with edited ground.

Skyrim draws the ground beyond the loaded cells, and in the walled cities' worldspaces some of it near you too (the
city borrows Tamriel's LOD: DynDOLOD's "lowered terrain LOD can be seen instead"), from meshes made once from the
game's own ground: meshes/terrain/<world>/<world>.<L>.<x>.<y>.btr, L = 4, 8, 16, 32 cells a side, x y the
south-west cell. Each is a NIF with one 'land' BSTriShape whose points are full floats, scaled by its transform from
the block's south-west corner (the points x 4 at level 4 are the ground's heights, lowered a little under the cities).

Rather than make the meshes again, Skyforge takes the game's own (from its archives) and moves each point up or down
by what the edits changed under it (the edited height less the game's own, between the grid points). The layout,
textures and seams stay the game's. Files are written loose into Data, where the game looks first; a loose file
Skyforge didn't make is never written over (it says so instead). What it made is listed in lod-made.json.
"""
import json
import math
import os
import struct

import home
import land
import nif
import tes4

LEVELS = (4, 8, 16, 32)
CELL = 4096.0
MADE = os.path.join(home.HOME, 'lod-made.json')


def made():
    """{Data-relative path: plugin it was made for}."""
    try:
        with open(MADE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _keep_made(m):
    tmp = MADE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(m, f, indent=1)
    os.replace(tmp, MADE)


def lod_world(gd, world):
    """The world whose LOD meshes are drawn for `world` (its own, or its parent's when it uses the parent's LOD)."""
    seen = set()
    while world is not None and world not in seen:
        seen.add(world)
        parent = gd.parent_world(world, 2)
        if parent is None or parent == world:
            return world
        world = parent
    return world


def _heights(gd, entry):
    i, rec = entry
    f = dict(tes4.iter_subrecords(gd.plugins[i].data(rec)))
    return land.heights_of(f['VHGT']) if 'VHGT' in f else None


def changes(gd, ed, active=None):
    """{LOD world: {(x, y): [the game's own heights, the heights now]}} for every grid cell whose ground differs from
    the game's own: the unsaved edits, and what the active file already holds. Cells of a city (a child world with
    its own ground there) count over its parent's at the same place."""
    act = gd.names.index(active.lower()) if active and active.lower() in gd.names else None
    cells = {}
    for k, e in ed.land.items():
        key = k[1:]
        if not key.startswith('+C'):
            cells[gd.from_key(key)] = e['h']
    if act is not None:
        for c, (i, _rec) in gd.land.items():
            if i == act and c not in cells:
                cells[c] = None
    out = {}
    order = sorted(cells, key=lambda c: gd.parent_world(gd.ext_cells.get(c), 1) is not None)   # parents first
    for c in order:
        w = gd.ext_cells.get(c)
        xy = gd.cell_grid(c)
        if w is None or xy is None or c not in gd.land_base:
            continue
        base = _heights(gd, gd.land_base[c])
        now = cells[c] if cells[c] is not None else _heights(gd, gd.land[c])
        if not base or not now or all(abs(a - b) < 0.5 for a, b in zip(base, now)):
            continue
        out.setdefault(lod_world(gd, w), {})[tuple(xy)] = [base, [float(v) for v in now]]
    return out


def _delta_at(cells, wx, wy):
    """How far the ground moved at a world point (0 where nothing changed). A point on a cell's edge is shared with
    the cell next door: whichever of them changed gives it."""
    fx, fy = wx / CELL, wy / CELL
    xs = {math.floor(fx)} | ({round(fx) - 1, round(fx)} if abs(fx - round(fx)) < 1e-6 else set())
    ys = {math.floor(fy)} | ({round(fy) - 1, round(fy)} if abs(fy - round(fy)) < 1e-6 else set())
    for cx in xs:
        for cy in ys:
            hit = cells.get((cx, cy))
            if not hit:
                continue
            base, now = hit
            gx = min(32.0, max(0.0, (wx - cx * CELL) / 128.0))
            gy = min(32.0, max(0.0, (wy - cy * CELL) / 128.0))
            c0, r0 = min(31, int(gx)), min(31, int(gy))
            tx, ty = gx - c0, gy - r0

            def d(r, c):
                return now[r * 33 + c] - base[r * 33 + c]
            return ((d(r0, c0) * (1 - tx) + d(r0, c0 + 1) * tx) * (1 - ty) +
                    (d(r0 + 1, c0) * (1 - tx) + d(r0 + 1, c0 + 1) * tx) * ty)
    return 0.0


def adjust(data, x0, y0, cells):
    """A LOD mesh's bytes with its land points moved by the change under them, or None when nothing moved.
    x0, y0: the block's south-west cell."""
    n = nif.Nif(data)
    out = bytearray(data)
    moved = False
    root_s = 1.0
    root = n.block(0)
    if root and 's' in root:
        root_s = root['s']
    for i, t in enumerate(n.types):
        if t != 'BSTriShape':
            continue
        r = nif.Reader(data, n.offsets[i])
        b = {}
        nif._av_object(n, r, b)
        if b.get('name') != 'land':
            continue
        sphere = r.p
        r.p += 16
        if n.bsver >= 155:
            r.p += 24
        r.p += 12                                   # skin, shader, alpha
        desc = r.u64()
        r.u32() if n.bsver >= 130 else r.u16()      # triangles
        count = r.u16()
        size = r.u32()
        if not size or not (desc >> 44) & nif.VF_VERTEX:
            continue
        full = n.bsver < 130 or (desc >> 44) & nif.VF_FULLPREC
        if not full:
            continue                                # (half-float points: not the game's LOD layout)
        stride = (desc & 0xF) * 4
        s = b['s'] * root_s
        tx, ty, tz = b['t']
        start = r.p
        zs = []
        for k in range(count):
            p = start + k * stride
            lx, ly, lz = struct.unpack_from('<3f', data, p)
            wx = x0 * CELL + tx + s * lx
            wy = y0 * CELL + ty + s * ly
            dz = _delta_at(cells, wx, wy)
            if abs(dz) >= 0.5:
                lz += dz / s
                struct.pack_into('<f', out, p + 8, lz)
                moved = True
            zs.append(lz)
        if not moved:
            continue
        # the bounds grow to hold the moved points, or the game would leave them undrawn when they rise past them
        cx, cy, cz, rad = struct.unpack_from('<4f', data, sphere)
        for k in range(count):
            px, py, _pz = struct.unpack_from('<3f', out, start + k * stride)
            rad = max(rad, math.sqrt((px - cx) ** 2 + (py - cy) ** 2 + (zs[k] - cz) ** 2))
        struct.pack_into('<4f', out, sphere, cx, cy, cz, rad)
        lo, hi = min(zs) * s + tz, max(zs) * s + tz
        for j, tj in enumerate(n.types):
            if tj == 'BSMultiBoundAABB' and n.sizes[j] >= 24:
                px, py, pz, ex, ey, ez = struct.unpack_from('<6f', data, n.offsets[j])
                a, c = min(pz - ez, lo), max(pz + ez, hi)
                if (a, c) != (pz - ez, pz + ez):
                    struct.pack_into('<6f', out, n.offsets[j], px, py, (a + c) / 2, ex, ey, (c - a) / 2)
        break
    return bytes(out) if moved else None


def _land_shape(n, data):
    """(block index, its av-object dict, offsets) of a LOD mesh's 'land' BSTriShape, or None."""
    for i, t in enumerate(n.types):
        if t != 'BSTriShape':
            continue
        r = nif.Reader(data, n.offsets[i])
        b = {}
        nif._av_object(n, r, b)
        if b.get('name') != 'land':
            continue
        at = {'sphere': r.p}
        r.p += 16 + (24 if n.bsver >= 155 else 0)
        at['refs'] = r.p
        r.p += 12
        at['desc'] = r.p
        desc = r.u64()
        at['counts'] = r.p
        ntri = r.u32() if n.bsver >= 130 else r.u16()
        count = r.u16()
        r.u32()
        at['verts'] = r.p
        at['tris'] = r.p + (desc & 0xF) * 4 * count
        at['after'] = at['tris'] + 6 * ntri
        return i, b, desc, count, ntri, at
    return None


def _header_sizes_at(data):
    """Where a NIF's block-size table starts, and how many blocks (to give a rebuilt block its new size)."""
    nl = data.find(b'\n')
    r = nif.Reader(data, nl + 1)
    r.u32(); r.u8(); r.u32()
    n = r.u32()
    bsver = r.u32()
    r.short()
    if bsver > 130:
        r.u32()
    r.short(); r.short()
    if bsver == 130:
        r.short()
    for _ in range(r.u16()):
        r.sized()
    r.p += 2 * n
    return r.p, n


def rebuild_near(data, x0, y0, cells):
    """The level-4 mesh (the one seen close by, and inside the walled cities) made again at the ground's own detail
    (a point every 128 units, as the LAND grid), each point at the game's own LOD height there (Bethesda's lowering
    under the cities kept) plus what the edits changed. The rest of the file stays as it was. None if unchanged."""
    n = nif.Nif(data)
    got = _land_shape(n, data)
    if not got:
        return None
    i, b, desc, count, ntri, at = got
    if n.bsver >= 130 or not (desc >> 44) & nif.VF_VERTEX:
        return None
    stride = (desc & 0xF) * 4
    o_uv = ((desc >> 8) & 0xF) * 4
    root = n.block(0)
    s = b['s'] * (root['s'] if root and 's' in root else 1.0)
    tx, ty, tz = b['t']
    pts = [struct.unpack_from('<3f', data, at['verts'] + k * stride) for k in range(count)]
    extra = data[at['verts'] + 12:at['verts'] + o_uv] if o_uv > 12 else b''
    tris = struct.unpack_from('<%dH' % (3 * ntri), data, at['tris'])
    # the game's own LOD surface, to read its height anywhere: triangles sorted into a coarse grid
    B = 32
    span = max(max(p[0] for p in pts), max(p[1] for p in pts)) or 4096.0
    buckets = {}
    for k in range(ntri):
        a, bb, c = tris[3 * k:3 * k + 3]
        xs = (pts[a][0], pts[bb][0], pts[c][0])
        ys = (pts[a][1], pts[bb][1], pts[c][1])
        for gx in range(int(min(xs) / span * B), min(B - 1, int(max(xs) / span * B)) + 1):
            for gy in range(int(min(ys) / span * B), min(B - 1, int(max(ys) / span * B)) + 1):
                buckets.setdefault((gx, gy), []).append(k)

    def height(lx, ly):
        for k in buckets.get((min(B - 1, int(lx / span * B)), min(B - 1, int(ly / span * B))), ()):
            a, bb, c = tris[3 * k:3 * k + 3]
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts[a], pts[bb], pts[c]
            det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(det) < 1e-9:
                continue
            u = ((by - cy) * (lx - cx) + (cx - bx) * (ly - cy)) / det
            v = ((cy - ay) * (lx - cx) + (ax - cx) * (ly - cy)) / det
            w = 1 - u - v
            if u >= -1e-4 and v >= -1e-4 and w >= -1e-4:
                return u * az + v * bz + w * cz
        best = min(pts, key=lambda p: (p[0] - lx) ** 2 + (p[1] - ly) ** 2)
        return best[2]

    side = 129
    step = span / (side - 1)
    verts = bytearray()
    zs = []
    moved = False
    for r in range(side):
        for c in range(side):
            lx, ly = c * step, r * step
            dz = _delta_at(cells, x0 * CELL + tx + s * lx, y0 * CELL + ty + s * ly)
            moved = moved or abs(dz) >= 0.5
            lz = height(lx, ly) + dz / s
            zs.append(lz)
            v = struct.pack('<3f', lx, ly, lz) + extra
            v += struct.pack('<2e', lx / span, 1.0 - ly / span)
            verts += v + bytes(stride - len(v))
    if not moved:
        return None
    idx = []
    for r in range(side - 1):
        for c in range(side - 1):
            a = r * side + c
            idx += (a, a + 1, a + side + 1, a, a + side + 1, a + side)
    nt = len(idx) // 3
    # the new block: everything up to the counts as it was (bounds grown), then the new points and triangles
    head = bytearray(data[n.offsets[i]:at['counts']])
    cx, cy, cz, rad = struct.unpack_from('<4f', data, at['sphere'])
    for k in range(0, len(zs), 7):
        r, c = divmod(k, side)
        rad = max(rad, math.sqrt((c * step - cx) ** 2 + (r * step - cy) ** 2 + (zs[k] - cz) ** 2))
    rad = max(rad, max(abs(z - cz) for z in zs) + span * 0.75)
    struct.pack_into('<4f', head, at['sphere'] - n.offsets[i], cx, cy, cz, rad)
    body = struct.pack('<HHI', nt, side * side, len(verts) + 6 * nt) + bytes(verts) + struct.pack('<%dH' % len(idx), *idx)
    block = bytes(head) + body + data[at['after']:n.offsets[i] + n.sizes[i]]
    if nt > 0xFFFF:
        return None
    sizes_at, nblocks = _header_sizes_at(data)
    out = bytearray(data[:n.offsets[i]]) + block + data[n.offsets[i] + n.sizes[i]:]
    struct.pack_into('<I', out, sizes_at + 4 * i, len(block))
    # the multibound boxes reach as high and low as the new points
    shift = len(block) - n.sizes[i]
    lo, hi = min(zs) * s + tz, max(zs) * s + tz
    for j, tj in enumerate(n.types):
        if tj == 'BSMultiBoundAABB' and n.sizes[j] >= 24:
            o = n.offsets[j] + (shift if j > i else 0)
            px, py, pz, ex, ey, ez = struct.unpack_from('<6f', out, o)
            a, c = min(pz - ez, lo), max(pz + ez, hi)
            struct.pack_into('<6f', out, o, px, py, (a + c) / 2, ex, ey, (c - a) / 2)
    return bytes(out)


def _archived(gd, rel):
    """A file from the game's archives (the game's own LOD mesh), or None."""
    low = rel.lower()
    for a in reversed(gd.archives()):
        if low in a.files:
            return a.read(low)
    return None


def plan(gd, ed, active=None):
    """[(Data-relative path, new bytes)] for every LOD mesh the changed ground touches, and warnings."""
    files, warnings = [], []
    for world, cells in changes(gd, ed, active).items():
        folder = (gd.edid(world) or '').lower()
        if not folder:
            continue
        blocks = set()
        for (x, y) in cells:
            for L in LEVELS:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        blocks.add((L, (x + dx) // L * L, (y + dy) // L * L))
        for L, bx, by in sorted(blocks):
            rel = 'meshes\\terrain\\%s\\%s.%d.%d.%d.btr' % (folder, folder, L, bx, by)
            src = _archived(gd, rel)
            if src is None:
                continue
            try:
                got = (rebuild_near if L == 4 else adjust)(src, bx, by, cells)
            except (nif.NifError, struct.error) as e:
                warnings.append('%s: %s' % (rel, e))
                continue
            if got is not None:
                files.append((rel, got))
    return files, warnings


def put(files, data_dir, plugin=None, made_now=None, put_back=None):
    """Write planned LOD meshes into Data. plugin: the plugin they belong with (kept in lod-made.json); None for Play
    here's test copy, whose files go in made_now (taken away when the game closes) and whose overwritten files of
    Skyforge's own (from a Save) are copied aside first into put_back as [copy, path]. A loose file Skyforge didn't
    make is left alone. Returns (paths written, warnings)."""
    ours = made()
    written, warnings = [], []
    for rel, data in files:
        path = os.path.join(data_dir, rel)
        if os.path.exists(path):
            if rel not in ours:
                warnings.append('%s is already in Data (another tool made it): the distant land there is left as it '
                                'is.' % rel)
                continue
            if put_back is not None:
                keep = os.path.join(home.BACKUPS, 'play', 'lod', rel.replace('\\', '_'))
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                with open(path, 'rb') as f, open(keep, 'wb') as g:
                    g.write(f.read())
                put_back.append([keep, path])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, path)
        written.append(path)
        if plugin:
            ours[rel] = plugin
    if plugin:
        # this plugin's LOD files no longer needed (its ground back as the game had it) go
        keep = {rel for rel, _d in files}
        for rel, owner in list(ours.items()):
            if owner.lower() == plugin.lower() and rel not in keep:
                try:
                    os.remove(os.path.join(data_dir, rel))
                except OSError:
                    pass
                ours.pop(rel)
        _keep_made(ours)
    if made_now is not None:
        made_now.extend(p for p in written if p not in made_now)
    return written, warnings

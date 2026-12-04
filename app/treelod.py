"""Tree LOD (distant trees as billboards), as the game's own files have it (measured 3 Dec 2026 over Tamriel's 329 and
Solstheim's 24 tiles, all read back byte for byte):

- meshes\\terrain\\<world>\\trees\\<world>.lst: u32 count, then per tree type 32 bytes: u32 index, f32 width, f32
  height (the billboard's size in game units), f32 u0, v0, u1, v1 (where its picture lies in the world's billboard
  atlas, textures\\terrain\\<world>\\trees\\<world>treelod.dds), u32 0. Tamriel has 34 types.
- meshes\\terrain\\<world>\\trees\\<world>.4.<x>.<y>.btt, level 4 only (a tile = 4 x 4 cells, x and y its south-west
  cell): u32 number of types, then per type u32 type index, u32 count and that many trees of 32 bytes: f32 x, y, z
  (the placed tree's own position, in world units), f32 turn (radians, but NOT the tree's rotation: an angle the
  game's LOD tool picks for each billboard so they don't all look alike), f32 scale (the tree's XSCL: all 40,755
  measured), u64 the placed tree's form
  ID (as the master file writes it: Skyrim.esm's own IDs; 40,756 of 40,839 name a placed tree there, at that very
  spot), then 4 bytes nothing uses (leftover memory in the game's files: kept as read, 0 when made here).
- Each type is always the same TREE record (Tamriel's 34, learnt from which placed trees each type lists).
"""
import struct

LEVEL = 4
TYPE = struct.Struct('<I6fI')
TREE = struct.Struct('<5fQ4s')


def read_lst(b):
    """[(index, width, height, u0, v0, u1, v1, last)]"""
    n = struct.unpack_from('<I', b)[0]
    return [TYPE.unpack_from(b, 4 + k * TYPE.size) for k in range(n)]


def write_lst(types):
    return struct.pack('<I', len(types)) + b''.join(TYPE.pack(*t) for t in types)


def read_btt(b, tail=None):
    """[(type index, [(x, y, z, turn, scale, form id, rest)])]. Six of Solstheim's tiles carry more type blocks than
    their count says (the game reads only the counted ones): those bytes go into `tail` (a list) when one is given."""
    nt = struct.unpack_from('<I', b)[0]
    at, out = 4, []
    for _ in range(nt):
        ti, n = struct.unpack_from('<II', b, at)
        at += 8
        trees = []
        for _k in range(n):
            trees.append(TREE.unpack_from(b, at))
            at += TREE.size
        out.append((ti, trees))
    if at != len(b):
        if tail is None:
            raise ValueError('BTT: %d bytes left over' % (len(b) - at))
        tail.append(b[at:])
    return out


def write_btt(groups, tail=b''):
    out = [struct.pack('<I', len(groups))]
    for ti, trees in groups:
        out.append(struct.pack('<II', ti, len(trees)))
        out.extend(TREE.pack(*t) for t in trees)
    return b''.join(out) + tail


def lst_path(world):
    return 'meshes\\terrain\\%s\\trees\\%s.lst' % (world.lower(), world.lower())


def btt_path(world, x, y):
    return 'meshes\\terrain\\%s\\trees\\%s.%d.%d.%d.btt' % (world.lower(), world.lower(), LEVEL, x, y)


def tile_of(cx, cy, sw):
    """The level-4 tile a cell lies in (its south-west cell), counted from the world's south-west corner (lodgen)."""
    return sw[0] + (cx - sw[0]) // LEVEL * LEVEL, sw[1] + (cy - sw[1]) // LEVEL * LEVEL


# ---------- a plugin's changed tiles (World › Generate LOD) ----------
# Checked first (3 Dec 2026): rebuilding Tamriel's tiles from the placed trees gives 40,747 of the game's 40,839 trees
# (the rest stand in places such as persistent cells). So a changed tile starts from the game's own file and only the
# trees the plugin adds, moves or removes are taken out and put back where they now stand; every other tree keeps its
# bytes. Only the game's own tree types (those its .lst has a billboard for) can be drawn far off.

_INDEX = {}


def game_index(gd, world_edid):
    """({base TREE form: type}, {placed tree form: (tile, type, raw 32 bytes)}, {tile: (groups, tail)}) from the
    game's tiles of a world; made once a load (Tamriel: 329 files, a few seconds)."""
    key = (id(gd), world_edid.lower())
    if key in _INDEX:
        return _INDEX[key]
    pre = 'meshes\\terrain\\%s\\trees\\' % world_edid.lower()
    tiles = {}
    for a in gd.archives():
        for path in a.files:
            pl = path.lower()
            if pl.startswith(pre) and pl.endswith('.btt'):
                parts = pl.rsplit('\\', 1)[-1].split('.')
                try:
                    xy = (int(parts[2]), int(parts[3]))
                except (IndexError, ValueError):
                    continue
                tail = []
                tiles[xy] = (read_btt(a.read(path), tail), tail[0] if tail else b'')
    types, where = {}, {}
    for xy, (groups, _tail) in tiles.items():
        for ti, trees in groups:
            for t in trees:
                fid = t[5] & 0xFFFFFFFF
                where[fid] = (xy, ti, t)
                cell = gd.ref_cell.get(fid)
                ent = gd.cell_refs.get(cell, {}).get(fid) if cell is not None else None
                if ent:
                    i, f = gd.ref_fields(ent)
                    if 'NAME' in f:
                        types.setdefault(gd.to_global(i, struct.unpack_from('<I', f['NAME'])[0]), ti)
    _INDEX[key] = (types, where, tiles)
    return _INDEX[key]


def runtime_id(fid, slot):
    """A form ID as the running game numbers it: slot = ('full', n) or ('light', n) for the plugin it comes from."""
    kind, n = slot
    if kind == 'light':
        return 0xFE000000 | (n << 12) | (fid & 0xFFF)
    return (n << 24) | (fid & 0xFFFFFF)


def rebuild(tiles, sw, changes):
    """The tiles changes touch, rebuilt: {tile: (groups, tail)}. changes: {form ID: (old raw tree or None, old tile or
    None, new (type, x, y, z, turn, scale, u64 id) or None)}; a tree not drawn far off any more has new None."""
    out = {}
    touched = set()
    for fid, (_old, old_tile, new) in changes.items():
        if old_tile is not None:
            touched.add(old_tile)
        if new is not None:
            touched.add(tile_of(int(new[1] // 4096), int(new[2] // 4096), sw))
    gone = set(changes)
    for xy in sorted(touched):
        groups, tail = tiles.get(xy, ([], b''))
        kept = [(ti, [t for t in trees if (t[5] & 0xFFFFFFFF) not in gone]) for ti, trees in groups]
        by = {ti: trees for ti, trees in kept}
        order = [ti for ti, _t in kept]
        for fid, (old, _ot, new) in sorted(changes.items()):
            if new is None or tile_of(int(new[1] // 4096), int(new[2] // 4096), sw) != xy:
                continue
            ti, x, y, z, turn, scale, uid = new
            rest = old[6] if old is not None else bytes(4)
            if ti not in by:
                by[ti] = []
                order.append(ti)
            by[ti].append((x, y, z, turn, scale, uid, rest))
        out[xy] = ([(ti, by[ti]) for ti in order if by[ti]], tail)
    return out

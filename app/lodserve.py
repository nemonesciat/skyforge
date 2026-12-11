"""World > Generate LOD: the distant land of the world you're in, written beside the plugin (lodgen.py makes it).

A world of the plugin's own gets all of it: every tile at every level its size calls for, and its lodsettings. A
world of the game's (Tamriel...) gets only the tiles over cells whose ground the plugin changes, at each of the
game's levels; their pictures start from the game's own and only those cells are drawn again. The files go where the
plugin is (Data, or its mod folder through MO2) as loose files, which the game takes over its archives.

Safety: a file already there that Skyforge didn't make (its list: cache/lod-made.json) is never written over: the whole
job is refused, naming it. Files Skyforge made before are written over (they're made again from the plugin any time). Runs outside the
server's lock (a big world takes a while), one job at a time; GET /api/lod/progress says how far it is."""
import jobs
import hashlib
import json
import os
import shutil
import struct
import threading
import time

import home
import lodgen

PROGRESS = {'busy': False, 'done': 0, 'total': 0, 'what': ''}
_JOB = threading.Lock()


def _made_list():
    return os.path.join(home.HOME, 'cache', 'lod-made.json')


def _made():
    try:
        with open(_made_list()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_made(made):
    p = _made_list()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(made, f, indent=0, sort_keys=True)
    home.replace(tmp, p)


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


def _folder(srv):
    """(folder the plugin's files go in, None) or (None, why not)."""
    name = srv.ACTIVE or srv.NEW_NAME
    if not name:
        return None, 'Name the plugin first (File › New plugin): its distant land goes beside it.'
    p = srv.plugin_path(name)
    if p:
        return os.path.dirname(p), None
    if srv.LOADOUT and srv.LOADOUT.kind == 'folders':     # (extra folders: Data, or the folder marked for new plugins)
        try:
            return srv.LOADOUT.new_home(), None
        except ValueError as e:
            return None, str(e)
    if srv.LOADOUT:
        return None,'Save the plugin once first: through Mod Organizer 2 its files go in its own mod folder, made at the first Save.'
    return srv.GD.data_dir, None


def _cell_xy(gd, key):
    try:
        c = gd.from_key(key)
    except (KeyError, ValueError):
        return None, None
    w = gd.ext_cells.get(c)
    xy = gd.cell_grid(c) if w is not None else None
    return w, xy


def saved_ground(gd, active, world):
    """{(x, y): land as land.decode gives it (with 'hide')} for the cells of a game world whose LAND the active file
    has (the winning one, since the active file loads last)."""
    import land
    import outside
    name = (active or '').lower()
    act = next((i for i, n in enumerate(gd.names) if n.lower() == name), None) if name else None
    if act is None:
        return {}
    out = {}
    for c, entry in gd.land.items():
        if entry[0] != act or gd.ext_cells.get(c) != world:
            continue
        xy = gd.cell_grid(c)
        if xy is None:
            continue
        out[tuple(xy)] = dict(land.decode(gd, entry, {}), hide=outside.hidden_quarters(gd, c))
    return out


def plan(srv, wkey):
    """What Generate LOD would do for a world (read under the server's lock): the job's inputs, or {'error'}."""
    gd, ed = srv.GD, srv.ED
    folder, why = _folder(srv)
    import worldmapserve
    if wkey.startswith('+C'):
        pl = ed.places.get(wkey)
        if not pl or pl.get('kind') != 'world':
            return {'error': 'That worldspace is gone (undone or deleted).'}
        import relief
        bx0, by0, bx1, by1 = relief.bounds(pl)          # (a height map world's own size, else size x size)
        n = max(bx1 - bx0, by1 - by0) + 1
        cells = relief.cells(pl)
        edited = {}
        for x, y in cells:
            e = ed.land.get('#%s|%d,%d' % (wkey, x, y))
            if e:
                edited[(x, y)] = json.loads(json.dumps(e))
        tex = None
        if pl.get('ltex'):
            import land
            try:
                tex = land.texture_of_fid(gd, gd.from_key(pl['ltex']), {})
            except (KeyError, ValueError):
                tex = None
        return {'own': True, 'world': wkey, 'edid': pl['edid'], 'name': pl.get('name') or pl['edid'], 'cells': cells,
                'n': n, 'bounds': (bx0, by0, bx1, by1), 'height': float(pl.get('height') or 0.0), 'water': pl.get('water'),
                'ltex': pl.get('ltex'), 'tex': tex, 'edited': edited, 'sw': (bx0, by0), 'stride': lodgen.stride_for(n),
                'folder': folder, 'why': why, 'levels': lodgen.levels_for(lodgen.stride_for(n)),
                'objects': own_objects(srv, wkey, None), 'map': worldmapserve.has_map(srv, wkey),
                'place': json.loads(json.dumps(pl)),
                'trees': {'changes': {}, 'unsaved': own_trees_unsaved(srv, wkey)}}
    if worldmapserve.is_own(srv, wkey):
        return own_saved_plan(srv, wkey, folder, why)
    world = gd.from_key(wkey)
    edid = gd.edid(world)
    st = lodgen.game_settings(gd, edid)
    if not st:
        parent = gd.parent_world(world, 2)
        if parent is not None:
            return {'error': '%s shows %s\'s distant land: generate it there.' % (edid, gd.edid(parent))}
        return {'error': '%s has no distant land in the game to change.' % edid}
    # the cells whose ground the plugin changes: this world's, and those of worlds that show its ground (a walled
    # city's edit is laid on its parent's LAND too at Save, unless that cell is edited itself)
    edited, borrowed = {}, {}
    for k, e in ed.land.items():
        w, xy = _cell_xy(gd, k[1:])
        if xy is None:
            continue
        if w == world:
            edited[tuple(xy)] = json.loads(json.dumps(e))
        elif gd.parent_world(w, 1) == world:
            borrowed[tuple(xy)] = json.loads(json.dumps(e))
    for xy, e in borrowed.items():
        edited.setdefault(xy, e)
    # and the ground the active file itself carries (saved): after a Save the edits are empty, and the island or
    # mountain made before it would otherwise never get distant land (found by a coding agent, 4 Dec 2026)
    edited.update({xy: e for xy, e in saved_ground(gd, srv.ACTIVE, world).items() if xy not in edited})
    return {'own': False, 'world': wkey, 'edid': edid, 'name': gd.name(world) or edid, 'cells': sorted(edited),
            'edited': edited, 'sw': st['sw'], 'stride': st['stride'], 'levels': st['levels'], 'folder': folder, 'why': why,
            'trees': tree_plan(srv, world, edid, st['sw']),
            'objects': object_plan(srv, world, st['sw'], st['levels'])}


# ---------- a world of the plugin's own, saved (its WRLD made by the active file) ----------
# Before its first Save an own world is a place ('+C', above); after it, the active file holds the WRLD, its cells and
# LAND, and the game has nothing of it to start from: every tile is made, as for '+C', from what the plugin now holds
# (and the unsaved edits over it), with the distant trees and far-off objects of everything placed in it. The square
# is the one the Writer's bounds give (NAM0 / NAM9: the south-west cell, the size rounded up to a power of two), so the
# tiles made before the first Save and after it are the same ones.

def own_saved_plan(srv, wkey, folder, why):
    import math as _m
    import worldmapserve
    import worldprops
    gd, ed = srv.GD, srv.ED
    world = gd.from_key(wkey)
    cur = worldprops.current(gd, ed, wkey)
    edid = (ed.cellinfo.get('@' + wkey) or {}).get('edid') or gd.edid(world)
    grid = gd.grid(world)
    if cur.get('min_x') is not None and cur.get('max_x') is not None:
        x0, y0 = int(_m.floor(cur['min_x'] / 4096.0)), int(_m.floor(cur['min_y'] / 4096.0))
        n = max(int(_m.ceil(cur['max_x'] / 4096.0)) - x0, int(_m.ceil(cur['max_y'] / 4096.0)) - y0, 1)
    else:
        xs, ys = [x for x, _y in grid], [y for _x, y in grid]
        x0, y0 = min(xs), min(ys)
        n = max(max(xs) - x0, max(ys) - y0) + 1
    edited = {}
    for k, e in ed.land.items():
        w, xy = _cell_xy(gd, k[1:])
        if xy is not None and w == world:
            edited[tuple(xy)] = json.loads(json.dumps(e))
    cells = sorted({xy for xy, c in grid.items() if c in gd.land} | set(edited))
    sw = (x0, y0)
    return {'own': True, 'saved': True, 'world': wkey, 'edid': edid, 'name': gd.name(world) or edid, 'cells': cells,
            'edited': edited, 'sw': sw, 'stride': lodgen.stride_for(n), 'folder': folder, 'why': why,
            'levels': lodgen.levels_for(lodgen.stride_for(n)), 'map': worldmapserve.has_map(srv, wkey),
            'trees': own_tree_plan(srv, world, sw), 'objects': own_objects(srv, wkey, world)}


def _own_refs(srv, wkey, world):
    """Everything placed in a world of the plugin's own as it now stands: [(form ID or None if placed since Save,
    base form, [x, y, z, rx, ry, rz], scale)], left out what's removed, deleted or initially disabled."""
    import struct as _st
    gd, ed = srv.GD, srv.ED
    out = []
    in_world = set()
    if world is not None:
        in_world = set(gd.grid(world).values())
        pc = gd.world_persistent.get(world)
        if pc is not None:
            in_world.add(pc)
        for c in in_world:
            for fid, ent in gd.cell_refs.get(c, {}).items():
                if ent[1].tag != 'REFR':
                    continue
                i, f = gd.ref_fields(ent)
                if 'NAME' not in f:
                    continue
                state = ed.refs.get(gd.key(fid))
                props = (state or {}).get('props') or {}
                if state is not None and (state.get('removed') or (state.get('rflags') or 0) & 0x800 or props.get('disabled')):
                    continue
                if state is None or 'disabled' not in props:
                    if ent[1].flags & 0x820:
                        continue
                d = f.get('DATA')
                p_ = (state or {}).get('p') or (list(_st.unpack_from('<6f', d)) if d and len(d) >= 24 else None)
                if not p_:
                    continue
                x = f.get('XSCL')
                sc = (state or {}).get('s') or (_st.unpack_from('<f', x)[0] if x else 1.0)
                out.append((fid, gd.to_global(i, _st.unpack_from('<I', f['NAME'])[0]), list(p_), sc))
    for key, e in ed.new.items():
        cell = e.get('cell') or ''
        if world is None:
            if not cell.startswith(wkey + '|'):
                continue
        else:
            try:
                if gd.from_key(cell) not in in_world:
                    continue
            except (KeyError, ValueError):
                continue
        if (e.get('props') or {}).get('disabled') or not e.get('p'):
            continue
        try:
            base = srv._base_fid(e['base'])
        except (KeyError, ValueError, TypeError):
            continue
        out.append((None, base, list(e['p']), e.get('s') or 1.0))
    pl = ed.places.get(wkey) if world is None else None
    if pl and pl.get('dress'):              # (a dressed world's things: its file, the hand changes over it)
        import worlddress
        bases = {}
        for _k, b, p_, sc in worlddress.every(ed, wkey, pl):
            if b not in bases:
                try:
                    bases[b] = srv._base_fid(b)
                except (KeyError, ValueError, TypeError):
                    bases[b] = None
            if bases[b] is not None:
                out.append((None, bases[b], p_, sc))
    return out


def _static_look(gd, base, seen):
    """(model path, largest side of its bounds) of a STAT without a far-off model, or None."""
    if base in seen:
        return seen[base]
    got = None
    try:
        i, rec = gd.forms[base]
        if rec.tag == 'STAT':
            f = gd.plugins[i].fields(rec)
            m = (f.get('MODL') or b'').split(b'\0')[0].decode('latin-1').strip()
            if m and 'OBND' in f:
                b = struct.unpack_from('<6h', f['OBND'])
                got = (m, float(max(b[3] - b[0], b[4] - b[1], b[5] - b[2])))
    except (KeyError, struct.error):
        got = None
    seen[base] = got
    return got


RARE = 1000                # (a kind placed fewer times keeps its own far versions at every level: min_sizes)


def own_objects(srv, wkey, world):
    """Every far-off object of a world of the plugin's own, as object_plan's changes (nothing taken out: no game tiles).
    A static with no far-off model (MNAM) of its own gets one made from its model (objlod.auto_parts) where it's placed
    at least objlod.AUTO_MIN across: a plugin's own rocks and cliffs, which the game's (and their copies) never had."""
    import objlod
    gd = srv.GD
    models = objlod.lod_models_now(srv)
    mins = min_sizes(srv, wkey)
    refs = _own_refs(srv, wkey, world)
    # (a kind placed only a few times is a landmark: a building, a tower, a temple, a road run. Its own far versions
    # (MNAM) are kept at every level whatever its size; the size rule is for dressing placed by the thousand. Black
    # Marsh, 11 Dec 2026: every fort, hut and nest piece (700-1,000 across) and every far road strip fell under the
    # 2,500 / 4,000 / 8,000 rule though their far meshes were made for them)
    count = {}
    if mins:
        for _fid, base, _p, _sc in refs:
            count[base] = count.get(base, 0) + 1
    ch, seen, made, left = [], {}, 0, 0
    for _fid, base, p_, sc in refs:
        ms = models.get(base)
        if not ms:
            look = _static_look(gd, base, seen)
            if not look or look[1] * (sc or 1.0) < objlod.AUTO_MIN:
                continue
            ms = tuple(objlod.auto_path(lv, look[0]) for lv in objlod.LEVELS)
            made += 1
        elif count.get(base, 0) < RARE:
            ch.append((None, (ms, tuple(p_[:3]), tuple(p_[3:6]), sc)))
            continue
        if mins:
            # (the game's way: only big things are drawn far off. A level's far version left out where the thing, as
            # placed, is smaller than that level's size: 9.2 GB of Black Marsh's tiles were small rocks, 10 Dec 2026)
            look = _static_look(gd, base, seen)
            size = look[1] * (sc or 1.0) if look else 0.0
            ms = tuple(m if size >= mins.get(lv, 0) else '' for lv, m in zip(objlod.LEVELS, ms))
            if not any(ms):
                left += 1
                continue
        ch.append((None, (ms, tuple(p_[:3]), tuple(p_[3:6]), sc)))
    return {'changes': ch, 'made': made, 'left_out': left}


def min_sizes(srv, wkey):
    """{level: smallest size (units across, as placed) drawn far off} for a world, or {} (everything, as before)."""
    read = getattr(srv, '_settings', None)         # (a stand-in server, as tests and helpers use, has no settings)
    got = ((read() if read else {}).get('lod_min') or {}).get(wkey) or {}
    return {int(k): float(v) for k, v in got.items() if v}


def min_sizes_get(q):
    """GET /api/lod/minsize?world=: the world's smallest sizes drawn far off, by level."""
    w = q.get('world') or ''
    return {'world': w, 'sizes': {str(k): v for k, v in min_sizes(S_SRV[0], w).items()}, 'trees': _tree_min(S_SRV[0], w)}


def min_sizes_set(body):
    """POST /api/lod/minsize {world, sizes: {4: units, 8: units, 16: units}} (0 or none = everything at that level),
    trees?: the least height for a distant tree billboard (0 = the default): kept in Skyforge's settings (not the
    plugin: it only shapes World › Generate LOD)."""
    import home
    srv = S_SRV[0]
    world = body.get('world') or ''
    srv.GD.from_key(world)
    st = srv._settings()
    if 'sizes' in body or 'trees' not in body:
        sizes = {str(int(k)): max(0.0, float(v or 0)) for k, v in (body.get('sizes') or {}).items()
                 if int(k) in (4, 8, 16, 32)}
        allw = dict(st.get('lod_min') or {})
        allw[world] = {k: v for k, v in sizes.items() if v}
        st['lod_min'] = allw
    if 'trees' in body:
        tw = dict(st.get('lod_tree_min') or {})
        tw[world] = max(0.0, float(body.get('trees') or 0))
        st['lod_tree_min'] = {k: v for k, v in tw.items() if v}
    home.write_json(home.SETTINGS, st)
    return min_sizes_get({'world': world})


S_SRV = [None]


TREE_ATLAS_FROM = 'Tamriel'        # (whose tree billboards an own world's distant trees use: the .lst and its atlas)


def tree_atlas_path(world):
    return 'textures\\terrain\\%s\\trees\\%streelod.dds' % (world.lower(), world.lower())


def _tree_min(srv=None, wkey=''):
    """The least height (units, as placed) a tree of a world of one's own needs for a distant billboard: Skyforge's
    settings 'lod_tree_min' by world, else treebill.MIN_TOP (Black Marsh, 11 Dec 2026: 435,808 billboards at 300, ten
    times Tamriel's; only the big canopy kinds kept)."""
    import treebill
    read = getattr(srv, '_settings', None)
    try:
        v = float(((read() if read else {}).get('lod_tree_min') or {}).get(wkey) or 0)
    except (TypeError, ValueError):
        v = 0.0
    return int(v) if v > 0 else int(treebill.MIN_TOP)


def _tree_look(gd, base, seen):
    """(model path, top over its foot in game units) of a TREE record, or None."""
    if base in seen:
        return seen[base]
    got = None
    try:
        i, rec = gd.forms[base]
        if rec.tag == 'TREE':
            f = gd.plugins[i].fields(rec)
            m = (f.get('MODL') or b'').split(b'\0')[0].decode('latin-1').strip()
            if m:
                top = struct.unpack_from('<6h', f['OBND'])[5] if 'OBND' in f else 0
                got = (m, float(top))
    except (KeyError, struct.error):
        got = None
    seen[base] = got
    return got


def _tree_kind(gd, types, base, sc, seen, least=None):
    """('t', Tamriel's billboard), ('m', base: one to be drawn from its model), 'small' (a bush, a fern: none, as the
    game's) or None (not a tree)."""
    import treebill
    ti = types.get(base)
    if ti is not None:
        return ('t', ti)
    look = _tree_look(gd, base, seen)
    if look is None:
        return None
    if look[1] * (sc or 1.0) < (treebill.MIN_TOP if least is None else least):
        return 'small'
    return ('m', base)


def own_trees_unsaved(srv, wkey, world=None):
    import treelod
    types = treelod.game_index(srv.GD, TREE_ATLAS_FROM)[0]
    seen = {}
    least = _tree_min(srv, wkey)
    return sum(1 for fid, base, _p, sc in _own_refs(srv, wkey, world)
               if fid is None and isinstance(_tree_kind(srv.GD, types, base, sc, seen, least), tuple))


def own_tree_plan(srv, world, sw):
    """Every tree of a saved world of the plugin's own: those Tamriel's billboards draw, and the plugin's own trees,
    whose billboards are drawn from their models (treebill.py) when the files are made: {'full': {tile: [(type,
    [trees as .btt holds them])]}, 'made': [TREE keys, types after Tamriel's in that order], 'tamriel': whether any of
    Tamriel's are used, 'small', 'unsaved', 'nobillboard', 'off'}."""
    import treelod
    gd = srv.GD
    types = treelod.game_index(gd, TREE_ATLAS_FROM)[0]
    slots = _slots(srv)
    via = slots.pop('', None)
    full, unsaved, small, off = {}, 0, 0, False
    seen = {}
    least = _tree_min(srv, gd.key(world))
    for fid, base, p_, sc in _own_refs(srv, gd.key(world), world):
        kind = _tree_kind(gd, types, base, sc, seen, least)
        if kind is None:
            continue
        if kind == 'small':
            small += 1
            continue
        if fid is None:
            unsaved += 1
            continue
        slot = slots.get(gd.names[fid >> 24].lower())
        if slot is None:
            off = True
            continue
        turn = ((fid * 2654435761) & 0xFFFF) / 65536.0 * 6.283185
        tile = treelod.tile_of(int(p_[0] // 4096), int(p_[1] // 4096), sw)
        groups = full.setdefault(tile, {})
        groups.setdefault(kind, []).append((p_[0], p_[1], p_[2], turn, sc, treelod.runtime_id(fid, slot), bytes(4)))
    tam = {k[1] for g in full.values() for k in g if k[0] == 't'}
    made = sorted({k[1] for g in full.values() for k in g if k[0] == 'm'})
    n_tam = len(treelod.read_lst(bytes(gd.read_file(treelod.lst_path(TREE_ATLAS_FROM))))) if tam else 0
    index = {('t', i): i for i in tam}
    index.update({('m', b): n_tam + j for j, b in enumerate(made)})
    full = {t: sorted(((index[k], v) for k, v in g.items()), key=lambda kv: kv[0]) for t, g in full.items()}
    return {'changes': {}, 'full': full, 'unsaved': unsaved, 'nobillboard': 0, 'small': small, 'off': off,
            'made': [gd.key(b) for b in made], 'tamriel': bool(tam), 'via': via, 'least': least}


def own_tree_files(gd, p):
    """The distant-tree files of a saved own world: its .lst and billboard atlas (the game finds both by the world's
    editor ID) and a .btt a tile. Only Tamriel's kinds: Tamriel's two files under the world's name. The plugin's own
    trees: each drawn from its model (treebill.render) into the world's own atlas, under Tamriel's kept whole when its
    kinds are placed too."""
    import objlod
    import treebill
    import treelod
    tr = p.get('trees') or {}
    full = tr.get('full') or {}
    if not full:
        return {}
    made = tr.get('made') or []
    if not made:
        files = {treelod.lst_path(p['edid']): bytes(gd.read_file(treelod.lst_path(TREE_ATLAS_FROM))),
                 tree_atlas_path(p['edid']): bytes(gd.read_file(tree_atlas_path(TREE_ATLAS_FROM)))}
    else:
        def read(path):
            return bytes(gd.read_file(path))
        pics, failed, seen = [], [], {}
        for k in made:
            look = _tree_look(gd, gd.from_key(k), seen)
            pic = treebill.render(read, objlod.mesh_path(look[0])) if look else None
            if pic is None:
                failed.append(k)
                pic = treebill.blank()
            pics.append(pic)
        tam, base = [], None
        if tr.get('tamriel'):
            tam = treelod.read_lst(bytes(gd.read_file(treelod.lst_path(TREE_ATLAS_FROM))))
            base = treebill.read_base(bytes(gd.read_file(tree_atlas_path(TREE_ATLAS_FROM))))
        data, uvs, (us, vs) = treebill.atlas(pics, base)
        entries = [(i, w, h, u0 * us, v0 * vs, u1 * us, v1 * vs, z) for i, w, h, u0, v0, u1, v1, z in tam]
        for j, (pic, uv) in enumerate(zip(pics, uvs)):
            entries.append((len(tam) + j, pic['w'], pic['h'], uv[0], uv[1], uv[2], uv[3], 0))
        files = {treelod.lst_path(p['edid']): treelod.write_lst(entries), tree_atlas_path(p['edid']): data}
        p['tree_info'] = {'drawn': len(made) - len(failed), 'failed': [gd.edid(gd.from_key(k)) for k in failed]}
    for (x, y), groups in sorted(full.items()):
        files[treelod.btt_path(p['edid'], x, y)] = treelod.write_btt(groups)
    return files


# ---------- distant trees (treelod.py) ----------

def _slots(srv):
    """{plugin name lower: ('full' | 'light', n)} as the game numbers the plugins that are on (File › Load order)."""
    import loadorder
    try:
        lo = srv.LOADOUT if srv.LOADOUT and srv.LOADOUT.kind != 'folders' else None
        rows = loadorder.read(srv.GD.data_dir, srv.ACTIVE, lo).get('plugins', [])
    except Exception:
        return {}
    out = _numbered(loadorder.loads_as(rows))
    act = (srv.ACTIVE or '').lower()
    if act and act not in out and (lo is None or getattr(lo, 'kind', '') == 'folders'):
        # (Skyforge reading Data or extra folders while the game is started from an MO2 profile: a height-map world, 6 Dec
        # 2026, MyMod.esp is on only in the profile "MyMod", where the Creation Club's 74 files put it at
        # slot 15. The profiles that have the plugin on, if they all number it alike, say how the game will)
        got = _slots_mo2(srv.GD.data_dir, srv.ACTIVE)
        if got:
            out = got
    return out


def _numbered(rows):
    out, full, light = {}, 0, 0
    for r in rows:
        if r.get('light'):
            out[r['name'].lower()] = ('light', light)
            light += 1
        else:
            out[r['name'].lower()] = ('full', full)
            full += 1
    return out


def _slots_mo2(data_dir, active):
    """The numbering of the MO2 profiles that have `active` on, when they agree on its slot (with '' = the profiles'
    names, for the note), else None."""
    import loadorder
    import mo2
    act = active.lower()
    found, names = None, []
    try:
        choices = mo2.choices()
    except Exception:
        return None
    for c in choices:
        try:
            lo = mo2.open_loadout(c['folder'], c['profile'])
            got = _numbered(loadorder.loads_as(loadorder.read(data_dir, active, lo).get('plugins', [])))
        except Exception:
            continue
        if act not in got:
            continue
        if found is not None and found[act] != got[act]:
            return None
        found = found or got
        names.append(c.get('title') or c['profile'])
    if found is None:
        return None
    return dict(found, **{'': ', '.join(names)})


def _touched(srv, world):
    """(the active file's plugin index or None, every placed thing of the world it or the unsaved edits change, the
    world's cells): read under the server's lock."""
    gd, ed = srv.GD, srv.ED
    name = (srv.ACTIVE or '').lower()
    act = next((i for i, n in enumerate(gd.names) if n.lower() == name), None) if name else None
    cells = list(gd.grid(world).values())
    pc = gd.world_persistent.get(world)
    if pc is not None:
        cells.append(pc)
    touched = set()
    if act is not None:
        for c in cells:
            for fid, ent in gd.cell_refs.get(c, {}).items():
                if ent[0] == act:
                    touched.add(fid)
    in_world = set(cells)
    for key in ed.refs:
        try:
            fid = gd.from_key(key)
        except (KeyError, ValueError):
            continue
        if gd.ref_cell.get(fid) in in_world:
            touched.add(fid)
    return act, touched, in_world


def object_plan(srv, world, sw, levels):
    """The far-off objects (objlod.py) a game world's tiles must show differently: {'changes': [(old, new)], each
    (model paths a level, pos, rot, scale) or None, 'alpha'}: every placed thing with an LOD model that the plugin or
    the unsaved edits add, move, rescale or remove (things placed since Save count too: LOD needs no form ID)."""
    import struct as _st
    import objlod
    gd, ed = srv.GD, srv.ED
    models = objlod.lod_models_now(srv)
    act, touched, in_world = _touched(srv, world)

    def state_of(i, rec, f):
        if rec.flags & 0x820 or 'NAME' not in f:          # (deleted or initially disabled: not drawn far off)
            return None
        ms = models.get(gd.to_global(i, _st.unpack_from('<I', f['NAME'])[0]))
        d = f.get('DATA')
        if not ms or not d or len(d) < 24:
            return None
        v = _st.unpack_from('<6f', d)
        x = f.get('XSCL')
        return (ms, tuple(v[:3]), tuple(v[3:]), _st.unpack_from('<f', x)[0] if x else 1.0)
    changes = []
    for fid in touched:
        ent = gd.cell_refs.get(gd.ref_cell.get(fid), {}).get(fid)
        if not ent or ent[1].tag != 'REFR':
            continue
        # before: the last version from a file other than the active one (the game's tile shows that)
        before = [v for v in gd.versions.get(fid, [ent]) if v[0] != act]
        old = state_of(before[-1][0], before[-1][1], gd.plugins[before[-1][0]].fields(before[-1][1])) if before else None
        i, f = gd.ref_fields(ent)
        state = ed.refs.get(gd.key(fid))
        if state is None:
            new = state_of(i, ent[1], f)
        elif state.get('removed') or (state.get('rflags') or 0) & 0x800:
            new = None
        else:
            now = state_of(i, ent[1], f)          # (the winning record: its model, and whether it's drawn)
            if now is None:
                new = None
            else:
                p_ = state.get('p') or list(now[1]) + list(now[2])
                new = (now[0], tuple(p_[:3]), tuple(p_[3:6]), state.get('s') or 1.0)
        if old != new:
            changes.append((old, new))
    for key, e in ed.new.items():
        try:
            base, c = srv._base_fid(e['base']), gd.from_key(e['cell'])
        except (KeyError, ValueError, TypeError):
            continue
        ms = models.get(base)
        if ms and c in in_world and e.get('p'):
            changes.append((None, (ms, tuple(e['p'][:3]), tuple(e['p'][3:6]), e.get('s') or 1.0)))
    return {'changes': changes}


def object_tiles(p):
    """{(level, x, y): ([old], [new])} with (model, pos, rot, scale) for that level's model."""
    import math as _m
    import objlod
    out = {}
    ch = (p.get('objects') or {}).get('changes') or ()
    for lv in p.get('levels') or objlod.LEVELS:
        if lv not in objlod.LEVELS:
            continue
        k = objlod.LEVELS.index(lv)
        for old, new in ch:
            for side, st in ((0, old), (1, new)):
                if st is None or not st[0][k]:
                    continue
                cx, cy = int(_m.floor(st[1][0] / 4096.0)), int(_m.floor(st[1][1] / 4096.0))
                tx, ty = objlod.tile_of(cx, cy, p['sw'], lv)
                out.setdefault((lv, tx, ty), ([], []))[side].append((st[0][k], st[1], st[2], st[3]))
    return out


def tree_plan(srv, world, edid, sw):
    """The trees a game world's distant tiles must show differently ({'changes', 'unsaved', 'nobillboard', 'off'}):
    every placed tree the plugin adds, moves or removes, saved or not (read under the server's lock)."""
    import struct as _st
    import treelod
    gd, ed = srv.GD, srv.ED
    types, where, _tiles = treelod.game_index(gd, edid)
    if not types:
        return {'changes': {}, 'unsaved': 0, 'nobillboard': 0, 'off': False, 'none': True}
    act, touched, in_world = _touched(srv, world)
    unsaved = 0
    for key, e in ed.new.items():
        try:
            base, c = srv._base_fid(e['base']), gd.from_key(e['cell'])
        except (KeyError, ValueError, TypeError):
            continue
        if base in types and c in in_world:
            unsaved += 1          # (no form ID before Save: the game couldn't match its billboard to it)
    slots = _slots(srv)
    changes, nobill, off = {}, 0, False
    for fid in touched:
        ent = gd.cell_refs.get(gd.ref_cell.get(fid), {}).get(fid)
        if not ent or ent[1].tag != 'REFR':
            continue
        i, f = gd.ref_fields(ent)
        if 'NAME' not in f:
            continue
        base = gd.to_global(i, _st.unpack_from('<I', f['NAME'])[0])
        if base not in types:
            if base in gd.forms and gd.forms[base][1].tag == 'TREE':
                nobill += 1
            continue
        old = where.get(fid)
        state = ed.refs.get(gd.key(fid))
        if state is not None:
            present = not state.get('removed')
            p_, sc = state.get('p'), state.get('s') or 1.0
        else:
            present = not (ent[1].flags & 0x820)
            d = f.get('DATA')
            p_ = list(_st.unpack_from('<6f', d)) if d and len(d) >= 24 else None
            x = f.get('XSCL')
            sc = _st.unpack_from('<f', x)[0] if x else 1.0
        new = None
        if present and p_:
            if old is not None:
                uid = old[2][5]
            else:
                slot = slots.get(gd.names[fid >> 24].lower())
                if slot is None:
                    off = True
                    continue
                uid = treelod.runtime_id(fid, slot)
            # (the turn isn't the tree's rotation: the game's LOD tool gives each billboard an angle of its own so the
            # far-off trees don't all look alike (measured: trees at rotation 0 have turns from 0 to 6.28). A moved
            # tree keeps its own; a new one gets an angle worked out from its form ID, the same every time)
            turn = old[2][3] if old is not None else ((fid * 2654435761) & 0xFFFF) / 65536.0 * 6.283185
            new = (types[base], p_[0], p_[1], p_[2], turn, sc, uid)
        if old is None and new is None:
            continue
        changes[fid] = (old[2] if old else None, old[0] if old else None, new)
    return {'changes': changes, 'unsaved': unsaved, 'nobillboard': nobill, 'off': off}


def summary(p):
    """What the page shows before asking."""
    if p.get('error'):
        return p
    lv = p.get('levels') or lodgen.levels_for(p['stride'])
    job = lodgen.Job(None, p['edid'], p['sw'], p['stride'], lv)
    tiles = job.tiles_for(p['cells']) if p['cells'] else {}
    tr = p.get('trees') or {}
    ch = tr.get('changes') or {}
    full = tr.get('full') or {}
    notes = []
    if p['own'] and not p.get('saved') and tr.get('unsaved'):
        notes.append('Distant trees of a world of your own are made once it\'s saved: the game finds each by its form '
                     'ID (%d tree%s now).' % (tr['unsaved'], '' if tr['unsaved'] == 1 else 's'))
    elif tr.get('unsaved'):
        notes.append('%d tree%s placed since Save will show far off once saved (they have no form ID yet).' % (
            tr['unsaved'], '' if tr['unsaved'] == 1 else 's'))
    if tr.get('nobillboard'):
        notes.append('%d tree%s of a kind the game has no far-off picture for stay out of the distant trees.' % (
            tr['nobillboard'], '' if tr['nobillboard'] == 1 else 's'))
    if tr.get('via') and full:
        notes.append('Numbered as the game will load your plugin from MO2\'s %s (it isn\'t on in the load order '
                     'Skyforge reads).' % tr['via'])
    if tr.get('made'):
        notes.append('%d kind%s of tree with no far-off picture in the game get one drawn from their own model.' % (
            len(tr['made']), '' if len(tr['made']) == 1 else 's'))
    if tr.get('small'):
        notes.append('%d tree%s, bush%s and plant%s under %d units tall stay out of the distant trees.' % (
            tr['small'], *(('', '', '') if tr['small'] == 1 else ('s', 'es', 's')), tr.get('least') or _tree_min()))
    made_obj = (p.get('objects') or {}).get('made')
    if made_obj:
        notes.append('%d placed rock%s, cliff%s or other static%s with no far-off model of %s own get%s one made from '
                     'its model, drawn coarser.' % (made_obj, *(('', '', '', 'its', 's') if made_obj == 1 else
                                                               ('s', 's', 's', 'their', ''))))
    if p['own'] and p.get('map') is False:
        notes.append("Its world map isn't set yet: World properties › Map and LOD › Fit to the land, so the game's map "
                     'shows this land.')
    if tr.get('off'):
        notes.append('Your plugin isn\'t on in the load order, so its new trees can\'t be numbered as the game will: '
                     'switch it on in File › Load order and generate again.')
    return {'world': p['world'], 'edid': p['edid'], 'name': p['name'], 'own': p['own'], 'cells': len(p['cells']),
            'levels': lv, 'tiles': sum(len(v) for v in tiles.values()), 'folder': p['folder'], 'why': p['why'],
            'trees': len(ch) + sum(len(t) for g in full.values() for _ti, t in g), 'tree_tiles': len(_tree_tiles(p)),
            'notes': notes, 'saved': bool(p.get('saved')), 'map': p.get('map'),
            'objects': len((p.get('objects') or {}).get('changes') or ()), 'object_tiles': len(object_tiles(p))}


def _tree_tiles(p):
    import treelod
    tr = p.get('trees') or {}
    out = set(tr.get('full') or {})
    for _fid, (_old, old_tile, new) in (tr.get('changes') or {}).items():
        if old_tile is not None:
            out.add(old_tile)
        if new is not None:
            out.add(treelod.tile_of(int(new[1] // 4096), int(new[2] // 4096), p['sw']))
    return out


def _ground(gd, p):
    colour = lodgen.texture_colours(gd)
    if not p['own'] or p.get('saved'):
        return lodgen.game_ground(gd, gd.from_key(p['world']), p['edited'], colour)
    import relief
    x0, y0, x1, y1 = p['bounds']
    h = p['height']
    pl = p.get('place') or {}
    inside = lambda cx, cy: x0 <= cx <= x1 and y0 <= cy <= y1
    q = [{'base': p['tex'], 'bkey': p['ltex'], 'layers': []} for _ in range(4)]

    def heights(cx, cy):
        if not inside(cx, cy):
            return None
        e = p['edited'].get((cx, cy))
        return e['h'] if e and e.get('h') else relief.base_heights(pl, cx, cy)

    def looks(cx, cy):
        if not inside(cx, cy):
            return None
        # (a height map world's painted ground (relief.paint's texture file), as drawn cells and Save compose it)
        return p['edited'].get((cx, cy)) or {'h': heights(cx, cy), 'c': None,
                                             'q': relief.quarters(pl, cx, cy, lambda _k: None) or q}

    def water(cx, cy):
        # (as game_ground: a cell's distant water only where some of its ground lies under it. The Writer gives every
        # cell water, buried inland; the CK's tiles leave those out)
        if not inside(cx, cy) or p['water'] is None:
            return None
        return p['water'] if min(heights(cx, cy)) < p['water'] else None
    # (beyond the world's cells the game shows its default land height: the Writer's DNAM, the land height - 2048)
    return lodgen.Ground(heights, looks, water, colour, h - 2048.0)


def _dirty(gd, p):
    """(cells whose looks changed, cells whose slope changed: changed heights and the cells round them)."""
    import land
    import outside
    world = gd.from_key(p['world'])
    looks, slope = set(), set()
    for xy, e in p['edited'].items():
        orig = outside.land_of(gd, world, *xy)
        if lodgen.looks_key(orig) != lodgen.looks_key(e):
            looks.add(xy)
        ent = gd.land_at(world, *xy)
        v = gd.plugins[ent[0]].fields(ent[1]).get('VHGT') if ent else None
        old_h = land.heights_of(v) if v else None
        if not old_h or any(abs(a - b) > 0.01 for a, b in zip(old_h, e['h'])):
            slope.update((xy[0] + dx, xy[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    return looks, slope


def generate(gd, p, out_dir, progress=None, land=True):
    """Make the files ({path under Data: bytes}); nothing is written here. land=False leaves the land tiles out (run
    streams them: land_paths says which they'll be)."""
    files = {}
    if p['cells'] and land:
        files.update(_generate_land(gd, p, out_dir, progress))
    files.update(own_tree_files(gd, p))
    ch = (p.get('trees') or {}).get('changes')
    if ch:
        import treelod
        tiles = treelod.game_index(gd, p['edid'])[2]
        for (x, y), (groups, tail) in treelod.rebuild(tiles, p['sw'], ch).items():
            files[treelod.btt_path(p['edid'], x, y)] = treelod.write_btt(groups, tail)
    files.update(_generate_objects(gd, p, progress))
    return files


_GAME_BTO = {}


def _game_bto(gd, path):
    """The game's own object tile at a path, from the archives only (never a loose one, which may be ours from an
    earlier Generate): bytes or None."""
    if _GAME_BTO.get('gd') != id(gd):
        _GAME_BTO.clear()
        _GAME_BTO['gd'] = id(gd)
        idx = {}
        for a in gd.archives():
            for f in a.files:
                if f.lower().endswith('.bto'):
                    idx[f.lower()] = (a, f)
        _GAME_BTO['idx'] = idx
    got = _GAME_BTO['idx'].get(path.lower())
    return got[0].read(got[1]) if got else None


def _generate_objects(gd, p, progress=None):
    import meshmerge
    import objlod
    tiles = object_tiles(p)
    files = {}
    info = {'alpha': 0, 'missing': 0, 'taken': 0}

    def read_model(path):
        try:
            return gd.read_file(path)
        except (KeyError, OSError, ValueError):
            return None
    cache = {}          # (each model's parts made once for the whole job: a made far-off model takes a moment)
    if len(tiles) >= PARALLEL_MIN and (os.cpu_count() or 1) >= 4:
        got = _objects_parallel(gd, p, tiles, read_model, progress)
        if got is not None:
            files_, info_ = got
            p.setdefault('object_info', {}).update(info_)
            return files_
    for n, ((lv, x, y), (old, new)) in enumerate(sorted(tiles.items())):
        if progress:
            progress(n, len(tiles), 'object tile %d, %d (level %d)' % (x, y, lv))
        path = objlod.bto_path(p['edid'], lv, x, y)
        b, got = objlod.make_tile(None if p['own'] else _game_bto(gd, path), lv, (x, y), old, new, read_model,
                                  meshmerge.euler_matrix, cache)
        for k in info:
            info[k] += got[k]
        if b:
            files[path] = b
    p.setdefault('object_info', {}).update(info)
    return files


PARALLEL_MIN = 40          # (tiles: fewer are made here, in the server's own thread)
WORKERS = 6                # (helpers at most, unless Skyforge's settings say 'lod_workers': a 24-core PC that had
                           # frozen under heavy jobs got 16 before, 11 Dec 2026)


def _workers():
    srv = S_SRV[0]
    read = getattr(srv, '_settings', None)
    try:
        v = int((read() if read else {}).get('lod_workers') or 0)
    except (TypeError, ValueError):
        v = 0
    return max(1, min(16, v)) if v else WORKERS


def _objects_parallel(gd, p, tiles, read_model, progress=None):
    """The object tiles made by helper processes side by side (lodworker.py), at below-normal priority, at most
    cores - 4 of them (_workers(): 6 unless the settings say otherwise): each model read once here and handed to the batches that use it. Returns (files,
    info), or None when the helpers couldn't run (then the tiles are made here as before)."""
    import pickle
    import shutil
    import subprocess
    import sys
    import tempfile
    import objlod
    order = sorted(tiles.items())
    n = max(1, min(_workers(), (os.cpu_count() or 4) - 4, len(order) // 8))
    batches = [order[k::n] for k in range(n)]
    tmp = tempfile.mkdtemp(prefix='skyforge-lod-')
    procs = []
    try:
        for k, batch in enumerate(batches):
            models = {}
            jobs = []
            for (lv, x, y), (old, new) in batch:
                for m, _pos, _rot, _sc in list(old) + list(new):
                    path = objlod.mesh_path(m[len(objlod.AUTO):].split(':', 1)[1]) if m.startswith(objlod.AUTO) else objlod.mesh_path(m)
                    if path not in models:
                        models[path] = read_model(path)
                path = objlod.bto_path(p['edid'], lv, x, y)
                jobs.append(((lv, x, y), old, new, None if p['own'] else _game_bto(gd, path)))
            jp = os.path.join(tmp, 'job%d.pkl' % k)
            with open(jp, 'wb') as f:
                pickle.dump({'edid': p['edid'], 'tiles': jobs, 'models': models}, f, protocol=pickle.HIGHEST_PROTOCOL)
            here = os.path.dirname(os.path.abspath(__file__))
            flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0     # (below normal, no window)
            procs.append(subprocess.Popen([sys.executable, os.path.join(here, 'lodworker.py'), jp,
                                           os.path.join(tmp, 'out%d.pkl' % k), os.path.join(tmp, 'prog%d.txt' % k)],
                                          creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE))
        total = len(order)
        while any(pr.poll() is None for pr in procs):
            done = 0
            for k in range(n):
                try:
                    with open(os.path.join(tmp, 'prog%d.txt' % k)) as f:
                        done += int(f.read() or 0)
                except (OSError, ValueError):
                    pass
            if progress:
                progress(done, total, 'object tiles, %d helpers side by side' % n)
            time.sleep(1.0)
        files, info = {}, {'alpha': 0, 'missing': 0, 'taken': 0}
        for k, pr in enumerate(procs):
            if pr.returncode != 0 or not os.path.exists(os.path.join(tmp, 'out%d.pkl.done' % k)):
                err = (pr.stderr.read() or b'').decode('utf-8', 'replace')[-600:]
                raise ValueError('A distant-land helper stopped: %s' % (err.strip() or 'no message'))
            with open(os.path.join(tmp, 'out%d.pkl.part' % k), 'rb') as f:
                for path, b, got in pickle.load(f):
                    for key in info:
                        info[key] += got[key]
                    if b:
                        files[path] = b
        return files, info
    except OSError:
        return None
    finally:
        for pr in procs:
            if pr.poll() is None:
                pr.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def _land_job(gd, p, progress=None, ground=None):
    if p['own']:
        return lodgen.Job(ground, p['edid'], p['sw'], p['stride'], progress=progress)
    return None


def land_paths(p):
    """The land files a job will write (before it runs)."""
    if not p['cells']:
        return []
    if p['own']:
        return lodgen.Job(None, p['edid'], p['sw'], p['stride']).paths(p['cells'])
    return lodgen.Job(None, p['edid'], p['sw'], p['stride'], p['levels']).paths(p['cells'], with_settings=False)


def _generate_land(gd, p, out_dir, progress=None, emit=None):
    ground = _ground(gd, p)
    if p['own']:
        # (a world of one's own, numpy at hand: far pictures 512 across with the DETAIL shading, level 4 drawn on every
        # land point and level 8 on every second (lodgen.DETAIL_GRID). Put back after, for game worlds' patched tiles)
        try:
            import numpy  # noqa: F401
            sharp = lodgen.DETAIL
        except ImportError:
            sharp = False
        if sharp:
            lodgen.set_tex(512)
            lodgen.DETAIL_GRID.update({4: 128, 8: 64})
        try:
            return _land_job(gd, p, progress, ground).make(p['cells'], emit=emit)
        finally:
            lodgen.set_tex(256)
            lodgen.DETAIL_GRID.clear()
    looks, slope = _dirty(gd, p)

    def game(path):
        try:
            return gd.read_file(path)
        except (OSError, KeyError):
            return None
    job = lodgen.Job(ground, p['edid'], p['sw'], p['stride'], p['levels'], game=game, dirty_looks=looks,
                     dirty_slope=slope, progress=progress)
    return job.make(p['cells'], with_settings=False, emit=emit)


def _check(paths, out_dir):
    """Refuses (ValueError, nothing written) if a file already at one of the paths wasn't made by Skyforge; backs up
    those it made. (made list, backup folder or None)."""
    made = _made()
    ours, theirs = [], []
    for rel in paths:
        path = os.path.join(out_dir, rel)
        if os.path.exists(path):
            (ours if _norm(path) in made else theirs).append(rel)
    if theirs:
        raise ValueError('%d file%s already there weren\'t made by Skyforge (%s%s): nothing was written.' % (
            len(theirs), '' if len(theirs) == 1 else 's', theirs[0], ', …' if len(theirs) > 1 else ''))
    # (no copies of Skyforge's own distant land: it's made again from the plugin any time, and a big world's copies
    # had taken 6.5 GB, 46,000 files, in a day (the owner, 6 Dec 2026). Copies earlier versions made are cleared.)
    old = os.path.join(home.BACKUPS, 'lod')
    if os.path.isdir(old):
        shutil.rmtree(old, ignore_errors=True)
    return made, None


def _write_one(made, out_dir, rel, data):
    path = os.path.join(out_dir, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    home.replace(tmp, path)
    made[_norm(path)] = hashlib.sha1(data).hexdigest()


def _drop_stale_objects(made, p, wrote):
    """A world of one's own gets every object tile made anew: one Skyforge made before that this run didn't write now
    holds nothing (what stood in it went, or is now too small to be drawn far off: World › Generate LOD's sizes) and
    is removed, only files on Skyforge's own list (10 Dec 2026: 75 of Black Marsh's tiles kept 3-4 MB of small rocks
    each after the sizes were set). Returns how many.
    The distant-tree tiles likewise when this run made the world's tree list (.lst) anew: an old .btt names the old
    list's kinds, so the game drew the wrong picture where it stood (Black Marsh, 11 Dec 2026: 43 tiles of trees now
    under the least height kept their 10 Dec files, a blurry far tree up close)."""
    import treelod
    e = p['edid'].lower()
    base = os.path.join(p['folder'], 'meshes', 'terrain', e)
    stale = [(_norm(os.path.join(base, 'objects')) + os.sep, '.bto')]
    if _norm(os.path.join(p['folder'], treelod.lst_path(p['edid']))) in wrote:
        stale.append((_norm(os.path.join(base, 'trees')) + os.sep, '.btt'))
    n = 0
    for path in [k for k in made if k not in wrote and any(k.startswith(r) and k.endswith(x) for r, x in stale)]:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError:
            continue
        made.pop(path, None)
        n += 1
    return n


def check_and_write(files, out_dir):
    """Write the files under out_dir: refused (nothing written) if one already there wasn't made by Skyforge; those it
    made before are backed up first. Returns {'written', 'backup'}."""
    made, backup = _check(list(files), out_dir)
    for rel, data in files.items():
        _write_one(made, out_dir, rel, data)
    _save_made(made)
    return {'written': len(files), 'backup': backup}


def run(srv, body):
    """POST /api/lod/generate {world, check?, land?, cells?}: check only says what it would do; cells [[x, y], ...]
    makes the ground's tiles over those cells only (a world of one's own: where its ground changed since the last
    run, minutes instead of two hours for Black Marsh); land false makes the object and
    distant-tree tiles only, the ground's tiles left as they are (World > Generate LOD's "Ground too"). Black Marsh,
    11 Dec 2026: its 1,055 ground tiles take over two hours on one core, its objects and trees five minutes, and a
    far model set on 151 road strips needed only the objects made again."""
    with srv._lock:
        p = plan(srv, body.get('world') or '')
        gd = srv.GD
    if not p.get('error'):
        # (check says what this run would make: the ground's tiles over the cells asked for, or none)
        if body.get('land') is False:
            p['cells'] = []
        elif body.get('cells') is not None:
            keep = {(int(c[0]), int(c[1])) for c in body['cells']}
            p['cells'] = [c for c in p['cells'] if tuple(c) in keep]
    if p.get('error') or body.get('check'):
        return summary(p)
    if not p['folder']:
        return {'error': p['why']}
    if not p['cells'] and not (p.get('trees') or {}).get('changes') and not (p.get('trees') or {}).get('full') and \
            not (p.get('objects') or {}).get('changes'):
        return {'error': 'You haven\'t changed any ground, trees or far-off buildings in %s: its distant land is the '
                         'game\'s own.' % p['edid']}
    if not _JOB.acquire(blocking=False):
        return {'error': 'Distant land is already being made.'}
    t = time.time()
    try:
        PROGRESS.update(busy=True, done=0, total=0, what='starting', left=None, left_said='')
        jobs.start('lod', 'Distant land for %s' % (p.get('edid') or p['world']))

        def progress(done, total, what):
            jobs.step('lod', done, total, what)
            j = next((x for x in jobs.running() if x['name'] == 'lod'), None) or {}
            PROGRESS.update(done=done, total=total, what=what, left=j.get('left'), left_said=j.get('left_said', ''))
        # (the land streams to disk as it's made: a big world's tiles are hundreds of MB. Everything is checked
        # first, so a file Skyforge didn't make still stops the whole job before anything is written)
        files = generate(gd, p, p['folder'], progress, land=False)
        lands = land_paths(p)
        made, backup = _check(lands + list(files), p['folder'])
        count = [0]
        wrote = set()

        def emit(rel, data):
            _write_one(made, p['folder'], rel, data)
            wrote.add(_norm(os.path.join(p['folder'], rel)))
            count[0] += 1
        gone = 0
        try:
            if p['cells']:
                _generate_land(gd, p, p['folder'], progress, emit)
            for rel, data in files.items():
                emit(rel, data)
            if p.get('own'):
                gone = _drop_stale_objects(made, p, wrote)
        finally:
            _save_made(made)
        got = {'written': count[0], 'backup': backup, 'removed': gone}
        files = dict.fromkeys(lands + list(files))
    finally:
        PROGRESS.update(busy=False)
        jobs.end('lod')
        _JOB.release()
    tiles = sum(1 for k in files if k.endswith('.btr'))
    return dict(got, world=p['world'], edid=p['edid'], tiles=tiles, tree_tiles=sum(1 for k in files if k.endswith('.btt')),
                object_tiles=sum(1 for k in files if k.endswith('.bto')), object_info=p.get('object_info') or {},
                tree_info=p.get('tree_info') or {},
                folder=p['folder'], seconds=round(time.time() - t, 1), own=p['own'], map=p.get('map'))


def made_for(out_dir, edid):
    """The LOD files Skyforge made for a world under a folder (for Get ready to share and the page)."""
    root = _norm(out_dir)
    e = edid.lower()
    out = []
    for p in _made():
        if p.startswith(root + os.sep):
            rel = p[len(root) + 1:]
            parts = rel.split(os.sep)
            if (len(parts) > 2 and parts[1] == 'terrain' and parts[2] == e) or rel == os.path.normcase(lodgen.settings_path(edid)):
                out.append(rel)
    return out


def plugin_files(data_dir, name):
    """[(path on disk, path in the archive)] of the distant land Skyforge made in data_dir for the plugin's
    worldspaces (its own and the game's it changes), for Get ready to share."""
    import tes4
    try:
        p = tes4.PluginFile(os.path.join(data_dir, name))
    except (OSError, ValueError):            # (missing, empty or not a plugin: it has no distant land of ours)
        return []
    try:
        worlds = {tes4.zstr(p.fields(r).get('EDID', b'')) for r, _g in p.walk() if r.tag == 'WRLD'}
    finally:
        p.close()
    out = []
    for e in sorted(w for w in worlds if w):
        for rel in made_for(data_dir, e):
            path = os.path.join(data_dir, rel)
            if os.path.isfile(path):
                out.append((path, rel.replace(os.sep, '/')))
    return out

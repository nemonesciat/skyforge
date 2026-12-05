"""World > Generate LOD: the distant land of the world you're in, written beside the plugin (lodgen.py makes it).

A world of the plugin's own gets all of it: every tile at every level its size calls for, and its lodsettings. A
world of the game's (Tamriel...) gets only the tiles over cells whose ground the plugin changes, at each of the
game's levels; their pictures start from the game's own and only those cells are drawn again. The files go where the
plugin is (Data, or its mod folder through MO2) as loose files, which the game takes over its archives.

Safety: a file already there that Skyforge didn't make (its list: cache/lod-made.json) is never written over: the whole
job is refused, naming it. Files Skyforge made before are copied to backups/lod/<time>/ first. Runs outside the
server's lock (a big world takes a while), one job at a time; GET /api/lod/progress says how far it is."""
import hashlib
import json
import os
import shutil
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
    if wkey.startswith('+C'):
        pl = ed.places.get(wkey)
        if not pl or pl.get('kind') != 'world':
            return {'error': 'That worldspace is gone (undone or deleted).'}
        n = int(pl['size'])
        x0 = -(n // 2)
        cells = [(x, y) for y in range(x0, x0 + n) for x in range(x0, x0 + n)]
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
                'n': n, 'x0': x0, 'height': float(pl['height']), 'water': pl.get('water'), 'ltex': pl.get('ltex'),
                'tex': tex, 'edited': edited, 'sw': (x0, x0), 'stride': lodgen.stride_for(n),
                'folder': folder, 'why': why}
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


# ---------- distant trees (treelod.py) ----------

def _slots(srv):
    """{plugin name lower: ('full' | 'light', n)} as the game numbers the plugins that are on (File › Load order)."""
    import loadorder
    try:
        lo = srv.LOADOUT if srv.LOADOUT and srv.LOADOUT.kind != 'folders' else None
        rows = loadorder.read(srv.GD.data_dir, srv.ACTIVE, lo).get('plugins', [])
    except Exception:
        return {}
    out, full, light = {}, 0, 0
    for r in loadorder.loads_as(rows):
        if r.get('light'):
            out[r['name'].lower()] = ('light', light)
            light += 1
        else:
            out[r['name'].lower()] = ('full', full)
            full += 1
    return out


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
    models = objlod.lod_models(gd)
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
    notes = []
    if p['own']:
        notes.append('Distant trees and far-off buildings for a world of your own aren\'t made yet.')
    if tr.get('unsaved'):
        notes.append('%d tree%s placed since Save will show far off once saved (they have no form ID yet).' % (
            tr['unsaved'], '' if tr['unsaved'] == 1 else 's'))
    if tr.get('nobillboard'):
        notes.append('%d tree%s of a kind the game has no far-off picture for stay out of the distant trees.' % (
            tr['nobillboard'], '' if tr['nobillboard'] == 1 else 's'))
    if tr.get('off'):
        notes.append('Your plugin isn\'t on in the load order, so its new trees can\'t be numbered as the game will: '
                     'switch it on in File › Load order and generate again.')
    return {'world': p['world'], 'edid': p['edid'], 'name': p['name'], 'own': p['own'], 'cells': len(p['cells']),
            'levels': lv, 'tiles': sum(len(v) for v in tiles.values()), 'folder': p['folder'], 'why': p['why'],
            'trees': len(ch), 'tree_tiles': len(_tree_tiles(p)), 'notes': notes,
            'objects': len((p.get('objects') or {}).get('changes') or ()), 'object_tiles': len(object_tiles(p))}


def _tree_tiles(p):
    import treelod
    tr = p.get('trees') or {}
    out = set()
    for _fid, (_old, old_tile, new) in (tr.get('changes') or {}).items():
        if old_tile is not None:
            out.add(old_tile)
        if new is not None:
            out.add(treelod.tile_of(int(new[1] // 4096), int(new[2] // 4096), p['sw']))
    return out


def _ground(gd, p):
    colour = lodgen.texture_colours(gd)
    if not p['own']:
        return lodgen.game_ground(gd, gd.from_key(p['world']), p['edited'], colour)
    n, x0, h = p['n'], p['x0'], p['height']
    inside = lambda cx, cy: x0 <= cx < x0 + n and x0 <= cy < x0 + n
    flat_h = [h] * 1089
    flat = {'h': flat_h, 'c': None, 'q': [{'base': p['tex'], 'bkey': p['ltex'], 'layers': []} for _ in range(4)]}
    heights = lambda cx, cy: (p['edited'].get((cx, cy)) or flat)['h'] if inside(cx, cy) else None
    looks = lambda cx, cy: (p['edited'].get((cx, cy)) or flat) if inside(cx, cy) else None
    water = lambda cx, cy: p['water'] if inside(cx, cy) and p['water'] is not None else None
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


def generate(gd, p, out_dir, progress=None):
    """Make the files ({path under Data: bytes}); nothing is written here."""
    files = {}
    if p['cells']:
        files.update(_generate_land(gd, p, out_dir, progress))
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
    for n, ((lv, x, y), (old, new)) in enumerate(sorted(tiles.items())):
        if progress:
            progress(n, len(tiles), 'object tile %d, %d (level %d)' % (x, y, lv))
        path = objlod.bto_path(p['edid'], lv, x, y)
        b, got = objlod.make_tile(_game_bto(gd, path), lv, (x, y), old, new, read_model, meshmerge.euler_matrix)
        for k in info:
            info[k] += got[k]
        if b:
            files[path] = b
    p.setdefault('object_info', {}).update(info)
    return files


def _generate_land(gd, p, out_dir, progress=None):
    ground = _ground(gd, p)
    if p['own']:
        job = lodgen.Job(ground, p['edid'], p['sw'], p['stride'], progress=progress)
        return job.make(p['cells'])
    looks, slope = _dirty(gd, p)

    def game(path):
        try:
            return gd.read_file(path)
        except (OSError, KeyError):
            return None
    job = lodgen.Job(ground, p['edid'], p['sw'], p['stride'], p['levels'], game=game, dirty_looks=looks,
                     dirty_slope=slope, progress=progress)
    return job.make(p['cells'], with_settings=False)


def check_and_write(files, out_dir):
    """Write the files under out_dir: refused (nothing written) if one already there wasn't made by Skyforge; those it
    made before are backed up first. Returns {'written', 'backup'}."""
    made = _made()
    ours, theirs = [], []
    for rel in files:
        path = os.path.join(out_dir, rel)
        if os.path.exists(path):
            (ours if _norm(path) in made else theirs).append(rel)
    if theirs:
        raise ValueError('%d file%s already there weren\'t made by Skyforge (%s%s): nothing was written.' % (
            len(theirs), '' if len(theirs) == 1 else 's', theirs[0], ', …' if len(theirs) > 1 else ''))
    backup = None
    if ours:
        backup = os.path.join(home.BACKUPS, 'lod', time.strftime('%Y%m%d-%H%M%S'))
        for rel in ours:
            dst = os.path.join(backup, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(out_dir, rel), dst)
    for rel, data in files.items():
        path = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        home.replace(tmp, path)
        made[_norm(path)] = hashlib.sha1(data).hexdigest()
    _save_made(made)
    return {'written': len(files), 'backup': backup}


def run(srv, body):
    """POST /api/lod/generate {world, check?}: check only says what it would do."""
    with srv._lock:
        p = plan(srv, body.get('world') or '')
        gd = srv.GD
    if p.get('error') or body.get('check'):
        return summary(p)
    if not p['folder']:
        return {'error': p['why']}
    if not p['cells'] and not (p.get('trees') or {}).get('changes') and not (p.get('objects') or {}).get('changes'):
        return {'error': 'You haven\'t changed any ground, trees or far-off buildings in %s: its distant land is the '
                         'game\'s own.' % p['edid']}
    if not _JOB.acquire(blocking=False):
        return {'error': 'Distant land is already being made.'}
    t = time.time()
    try:
        PROGRESS.update(busy=True, done=0, total=0, what='starting')

        def progress(done, total, what):
            PROGRESS.update(done=done, total=total, what=what)
        files = generate(gd, p, p['folder'], progress)
        got = check_and_write(files, p['folder'])
    finally:
        PROGRESS.update(busy=False)
        _JOB.release()
    tiles = sum(1 for k in files if k.endswith('.btr'))
    return dict(got, world=p['world'], edid=p['edid'], tiles=tiles, tree_tiles=sum(1 for k in files if k.endswith('.btt')),
                object_tiles=sum(1 for k in files if k.endswith('.bto')), object_info=p.get('object_info') or {},
                folder=p['folder'], seconds=round(time.time() - t, 1), own=p['own'])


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

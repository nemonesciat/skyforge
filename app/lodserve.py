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
    return {'own': False, 'world': wkey, 'edid': edid, 'name': gd.name(world) or edid, 'cells': sorted(edited),
            'edited': edited, 'sw': st['sw'], 'stride': st['stride'], 'levels': st['levels'], 'folder': folder, 'why': why}


def summary(p):
    """What the page shows before asking."""
    if p.get('error'):
        return p
    lv = p.get('levels') or lodgen.levels_for(p['stride'])
    job = lodgen.Job(None, p['edid'], p['sw'], p['stride'], lv)
    tiles = job.tiles_for(p['cells']) if p['cells'] else {}
    return {'world': p['world'], 'edid': p['edid'], 'name': p['name'], 'own': p['own'], 'cells': len(p['cells']),
            'levels': lv, 'tiles': sum(len(v) for v in tiles.values()), 'folder': p['folder'], 'why': p['why'],
            'objects': 'Object LOD (buildings and rocks far off) isn\'t made yet.'}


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
    if not p['cells']:
        return {'error': 'You haven\'t changed any ground in %s: its distant land is the game\'s own.' % p['edid']}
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
    return dict(got, world=p['world'], edid=p['edid'], tiles=tiles, folder=p['folder'], seconds=round(time.time() - t, 1),
                own=p['own'])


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

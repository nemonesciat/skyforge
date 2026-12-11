"""Water flow maps (CK parity, 4 Dec 2026: the Creation Kit's landscape Water Flow Mode, its Adjust Flow Direction /
Speed / Scale brushes).

What the game has, measured: one 64 x 64 picture a cell, Textures\\Water\\<world's file>\\Flow.<x>.<y>.dds (the format
string in SkyrimSE.exe and CreationKit.exe; the CK also writes a .tga beside it), plain 32-bit with 6 smaller copies:
641 of them for Tamriel in Skyrim - Textures7.bsa (textures\\water\\skyrim.esm\\flow.<x>.<y>.dds). Channels, from the
game's water shader as Community Shaders publishes it (Water.hlsl: color.xy * 2 - 1 a direction, sqrt(1.01 - color.z),
color.w scaling the scroll) and checked against the game's own: R, G the direction the water moves, east = R * 2 - 1
and north = G * 2 - 1 (length 1 in the game's maps); the picture's first row is the cell's north edge (162 Tamriel
waterfalls: 88.6% of the pixels past their feet point within 60 degrees of the way they fall, the next reading 48%);
B the size of the pattern (the shader shrinks it as B grows; every game pixel 255); A how fast it moves. Untouched
water in the game's maps is (120, 0, 255, 255).

Edits: ED.meta['$flow'] {'<folder>|x,y': base64 of 64 * 64 RGBA, rows from the north} (one Undo a stroke, kept in
recovery); <folder> is the file of the world's WRLD, lowercase ('skyrim.esm'), '+' for a world of one's own (the plugin
being saved). Save writes each into the plugin's folder as Textures\\Water\\<folder>\\Flow.<x>.<y>.dds, never over a
file Skyforge didn't put there (cache/flow-made.json), its own earlier copy to backups/flow first.

Part of the server (server.py binds it at start: `S` is server.py)."""
import base64
import json
import os
import shutil
import time

import dds
import home

S = None
SIDE = 64
STILL = bytes((120, 0, 255, 255))
MADE = os.path.join(home.HOME, 'cache', 'flow-made.json')
OWNER = os.path.join(home.HOME, 'cache', 'flow-owner.json')   # ({path: plugin}: for Get ready to share)


def bind(server):
    global S
    S = server


def folder_of(world):
    """The folder a world's flow maps go in: its WRLD's file, lowercase; '+' for a world of one's own."""
    if str(world).startswith('+C'):
        return '+'
    return str(world).split(':')[0].lower()


def _path(folder, x, y):
    return 'textures\\water\\%s\\flow.%d.%d.dds' % (folder, x, y)


def _game(folder, x, y):
    """The load order's flow map for a cell as RGBA bytes (rows from the north), or None."""
    if folder == '+':
        return None
    try:
        data = S.GD.read_file(_path(folder, x, y))
    except (FileNotFoundError, KeyError, OSError):
        return None
    got = dds.decode(data, SIDE) if data else None
    if not got or got[0] != SIDE or got[1] != SIDE:
        return None
    return bytes(got[2])


def _water_type(world, x, y):
    """The water type a cell's water is (its XCWT, else its world's NAM2, a parent world's when it has none), and
    whether that type has Enable flowmap (FNAM 0x08): (key, name, on) or None. Unsaved edits count: the cell's own
    water type as Cell properties set it (a new '+R' water type too) and the type's flags."""
    import struct
    import cellprops
    if str(world).startswith('+C'):
        return None
    gd = S.GD
    wf = gd.from_key(world)
    cell = gd.grid(wf).get((x, y))
    if cell is not None:
        ch = cellprops.stored(S.ED, gd.key(cell))
        if ch.get('water_type'):                # (set since Save: Black Marsh's flowing rivers, 11 Dec 2026, read as
            return _type_flags(ch['water_type'])    # the world's still DefaultWater until saved)
        if 'water_type' in ch:
            cell = None                         # (taken off since Save: the world's type)

    def fid_in(form, tag):
        if form is None or form not in gd.forms:
            return None
        b = gd.fields(form).get(tag)
        if not b or len(b) < 4:
            return None
        g = gd.to_global(gd.forms[form][0], struct.unpack_from('<I', b)[0])
        return g if g in gd.forms else None
    wt = fid_in(cell, 'XCWT')
    w, hops = wf, 0
    while wt is None and w is not None and hops < 8:
        wt = fid_in(w, 'NAM2')
        nxt = gd.parent_world(w, 8)
        w, hops = (nxt if nxt != w else None), hops + 1
    if wt is None:
        return None
    return _type_flags(gd.key(wt))


def _type_flags(key):
    """(key, name, Enable flowmap) of a water type by its key, a new record's ('+R…') read from what it copies, its
    unsaved flags laid over; None when it's gone."""
    gd = S.GD
    ch = S.ED.records.get('%' + key) or {}
    src = ch.get('_from') if key.startswith('+R') else key
    try:
        wt = gd.from_key(src)
    except (KeyError, ValueError, TypeError):
        return None
    if wt not in gd.forms:
        return None
    flags = (gd.fields(wt).get('FNAM') or bytes(1))[0]
    if isinstance(ch.get('FNAM.flags'), int):
        flags = ch['FNAM.flags']
    name = ch.get('EDID') if key.startswith('+R') else gd.edid(wt)
    return key, name or key, bool(flags & 8)


def waterflow_get(world, cells):
    """GET /api/waterflow?world=&cells=x,y;x,y: each cell's flow map {'x,y': {px: base64, game, edited}} (a cell with
    none: still water, game false)."""
    folder = folder_of(world)
    mine = S.ED.meta.get('$flow') or {}
    out = {}
    for c in cells:
        x, y = (int(v) for v in c.split(','))
        k = '%s|%d,%d' % (folder, x, y)
        if k in mine:
            out['%d,%d' % (x, y)] = {'px': mine[k], 'game': _game(folder, x, y) is not None, 'edited': True}
            continue
        px = _game(folder, x, y)
        out['%d,%d' % (x, y)] = {'px': base64.b64encode(px or STILL * (SIDE * SIDE)).decode('ascii'),
                                 'game': px is not None, 'edited': False}
    for c in out:
        x, y = (int(v) for v in c.split(','))
        wt = _water_type(world, x, y)
        if wt:
            out[c]['water'] = {'key': wt[0], 'name': wt[1], 'flowmap': wt[2]}
    return {'folder': folder, 'cells': out}


def waterflow_set(body):
    """POST /api/waterflow {world, cells: {'x,y': base64 RGBA}, label}: one Undo. A cell put back exactly as the game
    has it is dropped from the edits."""
    folder = folder_of(body['world'])
    cur = dict(S.ED.meta.get('$flow') or {})
    n = 0
    for c, b64 in (body.get('cells') or {}).items():
        x, y = (int(v) for v in c.split(','))
        raw = base64.b64decode(b64)
        if len(raw) != SIDE * SIDE * 4:
            raise ValueError('A flow map is 64 x 64 points.')
        k = '%s|%d,%d' % (folder, x, y)
        game = _game(folder, x, y)
        if raw == (game or STILL * (SIDE * SIDE)):
            cur.pop(k, None)
        else:
            cur[k] = base64.b64encode(raw).decode('ascii')
        n += 1
    if not n:
        raise ValueError('Nothing painted.')
    S.ED.apply(body.get('label') or 'Water flow (%d cell%s)' % (n, '' if n == 1 else 's'), {'$flow': cur or None})
    return {'edits': S.ED.summary()}


def write_files(flow, folder, plugin, warnings):
    """At Save: each painted cell's flow map into the plugin's folder (Textures\\Water\\<world's file>\\Flow.x.y.dds), never
    over a file Skyforge didn't put there; its own earlier copy to backups/flow first. Returns the paths written."""
    made, done = _made(), []
    for k, b64 in sorted((flow or {}).items()):
        world_file, xy = k.split('|')
        x, y = (int(v) for v in xy.split(','))
        rel = _path(plugin.lower() if world_file == '+' else world_file, x, y)
        dst = os.path.join(folder, *rel.split('\\'))
        data = dds.encode(SIDE, SIDE, base64.b64decode(b64))
        if os.path.exists(dst):
            if os.path.normcase(dst) not in made:
                with open(dst, 'rb') as f:
                    if f.read() == data:
                        continue
                warnings.append('%s is there already and Skyforge didn\'t put it there: not written over.' % rel)
                continue
            keep = os.path.join(home.BACKUPS, 'flow', time.strftime('%Y%m%d-%H%M%S'), *rel.split('\\'))
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(dst, keep)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + '.skyforge-new'
        with open(tmp, 'wb') as f:
            f.write(data)
        home.replace(tmp, dst)
        made.add(os.path.normcase(dst))
        done.append(dst)
    if done:
        os.makedirs(os.path.dirname(MADE), exist_ok=True)
        home.write_json(MADE, sorted(made))
        owner = _owners()
        owner.update({os.path.normcase(p): plugin.lower() for p in done})
        home.write_json(OWNER, owner)
    return done


def _owners():
    try:
        with open(OWNER, encoding='utf-8') as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def plugin_files(data_dir, name):
    """The flow maps Skyforge saved for plugin name inside data_dir, as (path on disk, path in the archive): for
    File › Get ready to share."""
    out = []
    root = os.path.normcase(os.path.abspath(data_dir))
    for p, plugin in sorted(_owners().items()):
        if plugin == name.lower() and p.startswith(root + os.sep) and os.path.isfile(p):
            out.append((p, os.path.relpath(p, root).replace(os.sep, '/')))
    return out


def _made():
    try:
        with open(MADE, encoding='utf-8') as f:
            return set(json.load(f))
    except (OSError, ValueError):
        return set()

"""What the Render Window draws: a cell's things, markers, lights, placed-but-unsaved things, meshes, people and textures.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import os
import struct
import threading

import actors
import assets
import bsa
import dds
import havok
import madeforms
import markers
import nif
import rooms
import schema

S = None            # (server.py)


def bind(server):
    global S
    S = server


def is_marker(btype, edid, model):
    """Editor-only things the game never draws (as the Creation Kit shows with markers switched on): statics named as
    markers, and anything whose mesh is a marker's (furniture markers to sit or lean at, spawn and impact markers)."""
    path = model.lower().replace('/', '\\')
    name = path.rsplit('\\', 1)[-1]
    if btype == 'NPC_':
        return False
    return ('marker' in name or path.startswith('markers\\') or '\\markers\\' in path
            or (btype in ('STAT', 'IDLM', 'TXST') and 'marker' in edid.lower()))


def light_of(fid, rkey=None):
    """A light's radius, colour and flags as the Render Window draws it, with the unsaved changes to its record (or
    to the new record rkey made from it) laid over: a changed light shows at once, not only after Save."""
    data = S.GD.fields(fid).get('DATA', b'')
    if len(data) < 32:
        return None
    _t, radius, r, g, b, _x, flags = struct.unpack_from('<iIBBBBI', data)
    for ch in (S.ED.records.get('%' + S.GD.key(fid)) if S.ED else None, S.ED.records.get('%' + rkey) if S.ED and rkey else None):
        if ch:
            radius, r, g, b, flags = (ch.get('DATA.radius', radius), ch.get('DATA.r', r), ch.get('DATA.g', g),
                                      ch.get('DATA.b', b), ch.get('DATA.flags', flags))
    flags = int(flags or 0)
    # (fade: FNAM, how bright; FOV: DATA @20, a spotlight's cone, degrees)
    fn = S.GD.fields(fid).get('FNAM', b'')
    fade = struct.unpack('<f', fn[:4])[0] if len(fn) >= 4 else 1.0
    fov = struct.unpack_from('<f', data, 20)[0] if len(data) >= 24 else 0.0
    for ch in (S.ED.records.get('%' + S.GD.key(fid)) if S.ED else None, S.ED.records.get('%' + rkey) if S.ED and rkey else None):
        if ch and isinstance(ch.get('FNAM.fade'), (int, float)):
            fade = ch['FNAM.fade']
    fade = fade if fade == fade else 1.0
    fov = fov if fov == fov else 0.0
    out = {'radius': radius, 'color': [r, g, b], 'off': bool(flags & 0x20), 'negative': bool(flags & 0x4),
           'fade': round(float(fade), 3), 'fov': round(float(fov), 2), 'spot': bool(flags & 0x600)}
    # (how it moves, drawn with View › Update lighting and effects: flicker 8, flicker slow 64, pulse 128, pulse slow
    # 256; DATA @28 period (s), @32 intensity amplitude, @36 movement amplitude)
    if flags & (8 | 64 | 128 | 256) and len(data) >= 40:
        period, amp, move = struct.unpack_from('<3f', data, 28)
        ok = lambda v, d: round(float(v), 3) if v == v and abs(v) < 1e6 else d
        out['flicker'] = {'kind': 'pulse' if flags & (128 | 256) else 'flicker', 'slow': bool(flags & (64 | 256)),
                          'period': ok(period, 1.0), 'amp': ok(amp, 0.2), 'move': ok(move, 0.0)}
    return out


def thing(key, base, p, s, state='', leads=False, cell=None):
    """A placed thing as the Render Window draws it."""
    btype, edid, name, model = S.GD.describe(base)
    t = {'key': key, 'bkey': S.GD.key(base), 'base': edid, 'type': btype, 'name': name,
         'model': S.GD.model_path(btype, model) if model else '', 'p': [float(v) for v in p], 's': s,
         'marker': S.is_marker(btype, edid, model), 'state': state}
    if cell:
        t['cell'] = cell
    if model.lower().replace('/', '\\').lstrip('\\').startswith('effects\\'):
        t['fx'] = True                      # (a mesh from the game's effects: birds, smoke, sparks: an Effects thing)
    if btype in S.ACTORS:
        t['actor'] = True
    if btype == 'TXST':
        d = S.decal_of(base)                # (a placed decal: drawn as its picture where it projects)
        if d:
            t['decal'] = d
    if btype == 'LIGH':
        t['light'] = S.light_of(base)
        if not model:
            t['marker'] = True              # (a light with no lamp: its bulb shows with the markers, as in the Creation Kit)
    if leads:
        t['door'] = True
    # (the reference's "Don't Havok Settle" (record flag 0x20000000, the CK's Reference window): Run Havok Sim leaves it
    # where it was put, as the game does)
    rf = ((S.ED.get(key) or {}).get('props') or {}).get('rflags')        # (as the Reference window last set it)
    if rf is not None:
        if rf & 0x20000000:
            t['nosettle'] = True
    elif not key.startswith('+'):
        try:
            if S.GD.forms[S.GD.from_key(key)][1].flags & 0x20000000:
                t['nosettle'] = True
        except (KeyError, ValueError):
            pass
    if btype in S.ACTORS:                   # (a saved ragdoll pose: the page asks for its meshes bent to it)
        x = ragdoll_of(key)
        if x:
            import zlib
            t['ragdoll'] = '%08x' % zlib.crc32(x)
        if starts_dead(key):
            t['dead'] = True                # (falls as a ragdoll in Run Havok Sim)
    S._edited_model(t)
    if edid in rooms.BASES:
        rooms.annotate(t, S.GD, S.ED)       # (room bounds, portals, occlusion planes: drawn as see-through boxes)
    elif not model and btype != 'LIGH' and btype not in S.ACTORS and not t.get('decal'):
        S._meshless_marker(t, key, btype)
    if t['marker'] and 'prim' not in t:
        t['mk'] = markers.kind(btype, edid, model)     # (View › Markers shows or hides each kind on its own)
    return t


def _meshless_marker(t, key, btype):
    """A marker with no mesh of its own, drawn as the Creation Kit does: an idle marker or a sound with its editor
    mesh, a trigger, collision box or sound volume as its primitive box (XPRM; a small box when it has none)."""
    t['marker'] = True
    b = None
    if btype in markers.BOXED and not key.startswith('+'):
        try:
            b = markers.box(S.GD.fields(S.GD.from_key(key)))
        except (KeyError, ValueError):
            b = None
    if btype == 'IDLM':
        t['model'] = markers.IDLE_MESH
    elif b:
        t['box'] = b
    elif btype == 'SOUN':
        t['model'] = markers.SOUND_MESH
    else:
        t['box'] = {'b': [32.0, 32.0, 32.0], 'shape': 1, 'color': [0.8, 0.3, 0.2]}


def new_thing(key, e, cell):
    """A reference placed since Save as the Render Window draws it. Its base may be a new record (drawn as the
    record it copies, named as itself); None when that record is gone."""
    b = e['base']
    if not b.startswith('+R'):
        t = S.thing(key, S.GD.from_key(b), e['p'], e['s'], 'new', bool(e.get('tel')), cell)
        if e.get('dress'):
            t['dress'] = e['dress']         # (laid by Dress it on that piece: its right-click says Dress again)
        return t
    rec = S.ED.records.get('%' + b)
    if rec is None:
        return None
    t = S.thing(key, S.GD.from_key(rec['_from']), e['p'], e['s'], 'new', bool(e.get('tel')), cell)
    t.update(bkey=b, base=rec['EDID'], name=S._rec_name(S._rfid(b)))
    S._edited_model(t)
    alt = _alt_textures(rec)
    if alt:
        t['alt'] = alt                      # (its own alternate textures: drawn as the game will, a look's records)
    if rec.get('_model'):                   # (a static collection or merged static: its own made mesh)
        t['model'] = 'meshes\\' + rec['_model']
    return t


def _alt_textures(rec):
    """[[shape place, diffuse, normal map]] for a new record's own Alternate Textures (MODS), its texture sets' paths
    read from the edits (a set made since Save) or the load order."""
    rows = rec.get('MODS')
    if not isinstance(rows, list) or not rows:
        return None
    out = []
    for r in rows:
        st = r.get('set')
        k = st[0] if isinstance(st, list) and st else st
        if not k:
            continue
        paths = {}
        if str(k).startswith('+R'):
            e = S.ED.records.get('%' + k) or {}
            src = S.GD.fields(S.GD.from_key(e['_from'])) if e.get('_from') else {}
            for tag in ('TX00', 'TX01'):
                if tag in e:
                    paths[tag] = e[tag] or ''
                elif tag in src:
                    paths[tag] = src[tag].rstrip(b'\0').decode('cp1252', 'replace')
        else:
            try:
                f = S.GD.fields(S.GD.from_key(k))
            except (KeyError, ValueError):
                continue
            for tag in ('TX00', 'TX01'):
                if tag in f:
                    paths[tag] = f[tag].rstrip(b'\0').decode('cp1252', 'replace')
        if paths.get('TX00'):
            fix = lambda p: ('textures\\' + p) if p and not p.lower().startswith('textures') else p
            out.append([int(r.get('index') or 0), fix(paths['TX00']), fix(paths.get('TX01') or '')])
    return out or None


def _base_fid(key):
    """The load order's record a base key draws as: itself, or the one a new record copies."""
    return S.GD.from_key(S._new_rec(key)['_from']) if key.startswith('+R') else S.GD.from_key(key)


def drawable(base):
    btype, _e, _n, model = S.GD.describe(base)
    return (bool(model) or btype in S.ACTORS or btype == 'LIGH' or _e in rooms.BASES or btype in ('IDLM', 'SOUN', 'ASPC')
            or btype in ('ACTI', 'STAT') or (btype == 'TXST' and bool(S.decal_of(base))))      # (no mesh: an idle or sound marker's editor mesh, or its primitive box)


def cell_things(fid):
    """The cell's references with the unsaved edits laid over them, and the ones placed since."""
    out = []
    ckey = S.GD.key(fid)
    # (things whose record the active plugin makes or changes: "mine", for View › Select only my plugin's things)
    mine_i = S.GD.names.index(S.ACTIVE.lower()) if S.ACTIVE and S.ACTIVE.lower() in S.GD.names else -1
    for r in S.GD.refs(fid):
        if r['base'] not in S.GD.forms or not r['pos'] or not S.drawable(r['base']):
            continue
        key = S.GD.key(r['ref'])
        e = S.ED.refs.get(key)
        if e and e.get('cell') and e['cell'] != ckey:
            continue                                # (moved to another cell: drawn there)
        if e:
            leads = bool(e['tel']) if 'tel' in e else r['leads']
            t = S.thing(key, S._base_fid(e['base']) if e.get('base') else r['base'], e['p'], e['s'], 'removed' if e.get('removed') else 'moved', leads, ckey)
            if e.get('base', '').startswith('+R'):       # (replaced by a new record: named as itself)
                t.update(bkey=e['base'], base=S.ED.records['%' + e['base']]['EDID'], name=S._rec_name(S._rfid(e['base'])))
                if t.get('light'):
                    t['light'] = S.light_of(S._base_fid(e['base']), e['base'])
            out.append(t)
        else:
            out.append(S.thing(key, r['base'], list(r['pos']) + list(r['rot']), r['scale'], '', r['leads'], ckey))
        if r.get('plugin') == mine_i:
            out[-1]['mine'] = True
        _enable_parent(out[-1], r.get('parent'), e)
        _own_radius(out[-1], r['ref'], e)
    for key, e in S.ED.new.items():
        if e['cell'] == ckey:
            t = S.new_thing(key, e, ckey)
            if t:
                _enable_parent(t, None, e)
                _own_radius(t, None, e)
                out.append(t)
    out += _moved_in(ckey, {t['key'] for t in out})
    return out


def _enable_parent(t, game, e):
    """A thing's enable parent for the page: t['ep'] its key, t['epo'] when it's the opposite of it. The unsaved
    edits' properties win over the game's XESP (props 'parent' None = taken off)."""
    props = (e or {}).get('props') or {}
    if 'parent' in props:
        v = props['parent']
        ep, opp = (v.get('ref'), bool(v.get('opposite'))) if v else (None, False)
    elif game:
        try:
            ep, opp = S.GD.key(game[0]), game[1]
        except (KeyError, ValueError, IndexError):
            ep, opp = None, False
    else:
        ep, opp = None, False
    if ep:
        t['ep'] = ep
        if opp:
            t['epo'] = True


def _own_radius(t, ref, e):
    """A placed light's own radius (the reference's XRDS, the CK's Reference window Radius) over its base's, so the
    Render Window lights and rings it as the game does: t['light'] gets 'radius' (its own when it has one), 'base' (the
    base's) and 'own'. The unsaved edits' properties win (props 'radius' None = the base's again)."""
    L = t.get('light')
    if not L:
        return
    props = (e or {}).get('props') or {}
    if 'radius' in props:
        own = props['radius']
    elif ref is not None:
        try:
            x = S.GD.fields(ref).get('XRDS', b'')
            own = struct.unpack('<f', x[:4])[0] if len(x) >= 4 else None
        except (KeyError, ValueError, struct.error):
            own = None
    else:
        own = None
    L = t['light'] = dict(L, base=L['radius'])
    if own is not None and own == own and own > 0:
        L['radius'], L['own'] = round(float(own), 2), True
    # (XLIG: FOV and fade offsets over the base's, the CK's Alt+S and Ctrl+Alt+S drags)
    if 'light' in props:
        lg = props['light']
    elif ref is not None:
        try:
            x = S.GD.fields(ref).get('XLIG', b'')
            lg = dict(zip(('fov', 'fade', 'cap', 'bias'), struct.unpack_from('<4f', x))) if len(x) >= 16 else None
        except (KeyError, ValueError, struct.error):
            lg = None
    else:
        lg = None
    L['fadeBase'], L['fovBase'] = L.get('fade', 1.0), L.get('fov', 0.0)
    if lg:
        ok = lambda v: float(v) if isinstance(v, (int, float)) and v == v else 0.0
        L['xlig'] = {k: ok(lg.get(k)) for k in ('fov', 'fade', 'cap', 'bias')}
        L['fade'] = round(L['fadeBase'] + L['xlig']['fade'], 3)
        L['fov'] = round(L['fovBase'] + L['xlig']['fov'], 2)


def _moved_in(ckey, have=()):
    """The game's placements moved into this cell from another (Move to another cell): drawn here, not there."""
    out = []
    for key, e in S.ED.refs.items():
        if e.get('cell') != ckey or e.get('removed') or key in have:
            continue                                # (have: already drawn here, as a world's persistent things are)
        try:
            fid = S.GD.from_key(key)
            if S.GD.key(S.GD.ref_cell[fid]) == ckey:
                continue
            base = S._base_fid(e['base']) if e.get('base') else S._base_of(key)
        except (KeyError, ValueError):
            continue
        out.append(S.thing(key, base, e['p'], e.get('s', 1.0), 'moved', bool(e.get('tel')), ckey))
    return out


def cell_block(fid):
    """The cells the Render Window shows for a cell: itself, and outside the eight round it."""
    world = S.GD.ext_cells.get(fid)
    if world is None:
        return [fid]
    x, y = S.GD.cell_grid(fid)
    grid = S.GD.grid(world)
    return [fid] + [grid[(x + dx, y + dy)] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    if (dx or dy) and (x + dx, y + dy) in grid]


def cell(key):
    if key.startswith('+C'):
        info = S.place_info(key)
        things = []
        for k, e in S.ED.new.items():
            if e['cell'] == key:
                t = S.new_thing(k, e, key)
                if t:
                    _enable_parent(t, None, e)
                    _own_radius(t, None, e)
                    things.append(t)
        if '|' in key:                      # (a cell of a dressed world of one's own: its file's things, hand changes over)
            import worlddress
            wk, xy = key.split('|', 1)
            pl = S.ED.places.get(wk) or {}
            if pl.get('dress') and ',' in xy:
                x, y = (int(v) for v in xy.split(','))
                for k, e in worlddress.cell_things(S.ED, wk, pl, x, y):
                    t = S.new_thing(k, e, key)
                    if t:
                        _enable_parent(t, None, e)
                        things.append(t)
        return dict(info, things=things + _moved_in(key))
    fid = S.GD.from_key(key)
    things = []
    for c in S.cell_block(fid):
        things += S.cell_things(c)
    world = S.GD.ext_cells.get(fid)
    return {'id': key, 'edid': S.GD.edid(fid), 'name': S.GD.name(fid), 'interior': fid in S.GD.interiors,
            'world': S.GD.key(world) if world is not None else None, 'things': things}


def model_bytes(path, gd=None):
    """A mesh's bytes by its path ('meshes\\…'): one imported this session (assets.py) or made (madeforms), else the
    load order's. FileNotFoundError when there's none."""
    return assets.staged(path) or madeforms.staged(path) or face_staged(path) or (gd or S.GD).read_file(path)


def _edited_model(t):
    """A placed thing drawn with its base record's model as edited (Model field, Choose… / Import…), not the saved one."""
    e = S.ED.records.get('%' + t.get('bkey', ''))
    if not e:
        return
    for tag in ('MODL', 'MOD2'):
        v = e.get(tag)
        if v is not None and (tag == 'MODL' or t.get('type') == 'ARMO'):
            p = v.get('path', '') if isinstance(v, dict) else v
            if isinstance(p, str):
                t['model'] = 'meshes' + chr(92) + p.lstrip(chr(92) + '/') if p else ''
            return


def mesh_find(q):
    """Choose…'s list: mesh paths (as MODL has them) with every word of q."""
    return {'meshes': assets.find_meshes(S.GD, q)}


def model_import(body):
    """Import… ({name, data: base64 .nif, textures: [{name, data}]}): kept in Skyforge's cache until Save (assets.py),
    drawn from there at once; one Undo (ED.meta '$assets'). Returns {model: the MODL path, missing: textures}."""
    import base64
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): its models go in a folder named after it.')
    data = base64.b64decode(body.get('data') or '')

    def exists(p):
        try:
            S.GD.read_file(p)
            return True
        except (FileNotFoundError, OSError):
            return False
    got = assets.import_model(plugin, body.get('name') or 'model.nif', data, assets.decode_files(body.get('textures')), exists)
    have = dict(S.ED.meta.get('$assets') or {})
    have.update({p: True for p in got['paths']})
    S.ED.apply('Import ' + os.path.basename(got['model']), {'$assets': have})
    assets._MESHES.clear()
    S._meshes.pop('meshes' + chr(92) + got['model'], None)
    S._collisions.pop('meshes' + chr(92) + got['model'], None)
    return {'edits': S.ED.summary(), 'model': got['model'], 'missing': got['missing'], 'kept': got['paths']}


def ragdoll_of(key):
    """A placed character's saved ragdoll pose: the bytes of its XRGD (unsaved props 'ragdoll', base64, first), or
    None."""
    import base64
    st = (S.ED.get(key) or {}) if S.ED else {}
    props = st.get('props') or {}
    if 'ragdoll' in props:
        return base64.b64decode(props['ragdoll']) if props['ragdoll'] else None
    if str(key).startswith('+'):
        return None
    try:
        fid = S.GD.from_key(key)
        i, rec = S.GD.forms[fid]
    except (KeyError, ValueError):
        return None
    if rec.tag != 'ACHR':
        return None
    return S.GD.plugins[i].fields(rec).get('XRGD')


def skeleton_of(key):
    """The ragdoll.Skeleton of a placed character's race and sex (RACE's ANAM after its MNAM / FNAM), or None."""
    import actors
    import ragdoll
    import tes4
    gd = S.GD
    try:
        base = S._base_fid((S.ED.get(key) or {}).get('base')) if str(key).startswith('+') else \
            gd.to_global(gd.forms[gd.from_key(key)][0], struct.unpack('<I', gd.fields(gd.from_key(key))['NAME'])[0])
    except (KeyError, ValueError, struct.error):
        return None
    npc = actors._resolve(gd, base, ('NPC_',))
    if npc is None:
        return None
    f = gd.fields(npc)
    acbs = f.get('ACBS') or b''
    female = bool(len(acbs) >= 4 and struct.unpack_from('<I', acbs)[0] & 1)
    race = gd.to_global(gd.forms[npc][0], struct.unpack('<I', f['RNAM'])[0]) if f.get('RNAM') else None
    if race not in gd.forms:
        return None
    i, rec = gd.forms[race]
    fields = list(tes4.iter_subrecords(gd.plugins[i].data(rec)))
    n = schema._race_model_at(fields, 'ANAM', 'female' if female else 'male')
    if n is None and female:
        n = schema._race_model_at(fields, 'ANAM', 'male')
    if n is None:
        return None
    return ragdoll.skeleton(gd, tes4.zstr(fields[n][1]))


def pose_of(key):
    """{bone name: (R, t, s)} of a placed character's saved ragdoll pose on its skeleton, or None."""
    x = ragdoll_of(key)
    if not x:
        return None
    sk = skeleton_of(key)
    return sk.pose(x) if sk else None


def starts_dead(key):
    """Whether a placed character starts dead (ACHR record flag 0x200, the Reference window's Starts dead; unsaved
    flags first)."""
    rf = ((S.ED.get(key) or {}).get('props') or {}).get('rflags')
    if rf is not None:
        return bool(rf & 0x200)
    if str(key).startswith('+'):
        return False
    try:
        i, rec = S.GD.forms[S.GD.from_key(key)]
    except (KeyError, ValueError):
        return False
    return rec.tag == 'ACHR' and bool(rec.flags & 0x200)


def ragdoll_def(key):
    """GET /api/ragdoll?key=: a placed character's ragdoll for Run Havok Sim: ragdoll.Skeleton.ragdoll() with each
    body's node at rest in the character's own space (R rows, t; the sim starts it standing there)."""
    sk = skeleton_of(key)
    if not sk or not sk.bodies:
        raise ValueError('Skyforge can\'t find this character\'s skeleton.')
    r = sk.ragdoll()
    rest = sk.world()
    for b in r['bodies']:
        R, t, _s = rest[b['node']]
        b['R'], b['t'] = [list(x) for x in R], list(t)
    r['key'] = key
    return r


def ragdoll_set(body):
    """POST /api/ragdoll {key, p: [x, y, z, rx, ry, rz], nodes: {node: [R rows, t]} in the character's space}: the
    pose a fall left (Run Havok Sim's Keep) saved as the character's XRGD (ragdoll.Skeleton.encode, the old one's
    leading bytes kept) and the character moved to where its middle came to rest. One Undo."""
    import base64
    key = body['key']
    sk = skeleton_of(key)
    if not sk:
        raise ValueError('Skyforge can\'t find this character\'s skeleton.')
    nodes = {nm: (tuple(tuple(r) for r in v[0]), tuple(v[1])) for nm, v in (body.get('nodes') or {}).items()}
    if not nodes:
        raise ValueError('No pose to keep.')
    x = sk.encode(nodes, keep=ragdoll_of(key))
    st = dict(S._ref_state(key))
    st['p'] = [float(v) for v in body['p']]
    st['props'] = dict(st.get('props') or {}, ragdoll=base64.b64encode(x).decode('ascii'))
    S.ED.apply(body.get('label') or 'Havok sim: fell as a ragdoll', {key: st})
    return {'edits': S.ED.summary()}


def mesh(path, gd=None, pose=None):
    """A mesh's shapes for the view (kept once read). gd: the GameData read from when asked without the lock
    (/api/mesh); what an older load read isn't kept once another load has taken its place. pose: a placed
    character's key: its skinned shapes bent to its saved ragdoll pose (pose_of), kept by path and pose."""
    gd = gd or S.GD
    ck = path if not pose else (path, pose)
    got = S._meshes.get(ck)
    if got is None:
        try:
            bones = pose_of(pose.split('@')[0]) if pose else None
            got = {'shapes': nif.mesh_from_nif(S.model_bytes(path, gd), pose=bones,
                                               markers=is_marker('', '', path))}
        except FileNotFoundError:
            got = {'shapes': [], 'error': 'not found'}
        except Exception as e:
            got = {'shapes': [], 'error': str(e)}
        if gd is S.GD:
            S._meshes[ck] = got
    return got


def _round(v):
    return [round(x, 2) for x in v]


def collision(path, gd=None):
    """A mesh's Havok collision for the page's physics (havok.py: bodies, shapes in game units in the model's space),
    numbers rounded to a hundredth of a unit, kept once read like the view's meshes."""
    gd = gd or S.GD
    got = S._collisions.get(path)
    if got is None:
        try:
            c = havok.collision(S.model_bytes(path, gd))
            for b in c['bodies']:
                b['center'] = _round(b['center'])
                for s in b['shapes']:
                    s['R'] = [[round(x, 5) for x in r] for r in s['R']]
                    s['t'] = _round(s['t'])
                    if 'box' in s:
                        s['box'] = _round(s['box'])
                    elif 'hull' in s:
                        s['hull'] = [_round(v) for v in s['hull']]
                    elif 'capsule' in s:
                        a, b2, r = s['capsule']
                        s['capsule'] = [_round(a), _round(b2), round(r, 2)]
                    elif 'mesh' in s:
                        s['mesh']['v'] = _round(s['mesh']['v'])
                    if 'radius' in s:
                        s['radius'] = round(s['radius'], 2)
            got = c
        except FileNotFoundError:
            got = {'bodies': [], 'error': 'not found'}
        except Exception as e:
            got = {'bodies': [], 'error': str(e)}
        if gd is S.GD:
            S._collisions[path] = got
    return got


def actor_now(got):
    """/api/actor's answer: what actors.parts found, with the hair colour as the character's unsaved HCLF has it
    (the head mesh itself is the game's until Save makes it again) and 'looks' as a key."""
    got = dict(got)
    lk = got.get('looks')
    if isinstance(lk, int):
        key = S.GD.key(lk)
        ch = S.ED.records.get('%' + key) or {}
        if 'HCLF' in ch or 'RNAM' in ch:
            try:
                got['hair'] = actors.hair_color(S.GD, lk, S._rfid(ch['HCLF']) if ch.get('HCLF') else (0 if 'HCLF' in ch else None))
            except (KeyError, ValueError):
                pass
        got['looks'] = key
        head = face_preview(key, ch)
        if head:
            got['parts'] = [p for p in got.get('parts', []) if not p.get('face')] + [{'model': head, 'face': True}]
    return got


# A character's face as its unsaved changes make it (the owner, 5 Dec 2026: "how will a modder know their changes
# worked if it doesnt show up on screen when you hit apply?"): built as Save will bake it, kept under a path of its
# own (the hash of what it's made from, so the page fetches a new one after each change) that model_bytes serves.
FACE_TAGS = ('PNAM', 'HCLF', 'FTST', 'QNAM', 'NAM9', 'NAMA', 'NAM7', 'RNAM', 'ACBS', '_sculpt')
FACE_DIR = 'meshes' + chr(92) + 'skyforge face preview' + chr(92)
_faces = {}                             # key -> (signature, path, bytes)
_faces_by_path = {}                     # path -> bytes


def face_preview(key, ch=None):
    """The path of the head made from a character's unsaved face changes, or None when it has none (the game's
    or the saved FaceGen head is drawn then) or the head can't be made."""
    import hashlib
    import json
    import facegen
    import faceserve
    ch = S.ED.records.get('%' + key) if ch is None else ch
    if not ch or not any(k.split('.')[0] in FACE_TAGS for k in ch):
        return None
    try:
        fields = faceserve._fields(key)
        f = dict(fields)
        acbs = f.get('ACBS', b'')
        if f.get('TPLT') and len(acbs) >= 24 and struct.unpack_from('<H', acbs, 22)[0] & facegen.USE_TRAITS:
            return None                 # (its looks are its template's)
        sculpt = faceserve.sculpt_now(key)
        sig = hashlib.sha1(json.dumps([[t, b.hex()] for t, b in fields if t in FACE_TAGS], sort_keys=True).encode()
                           + json.dumps(sculpt, sort_keys=True).encode()).hexdigest()[:12]
        had = _faces.get(key)
        if had and had[0] == sig:
            return had[1]
        mesh, _tint = facegen.build(faceserve._source(), S._rfid(key), fields, lambda v: v, faceserve._plugin(key),
                                    {}, sculpt=sculpt, tint_too=False)
    except Exception:                   # (a face that can't be made: the saved head stays)
        return None
    path = FACE_DIR + '%s %s.nif' % (key.replace(':', ' '), sig)
    if had:
        _faces_by_path.pop(had[1].lower(), None)
    _faces[key] = (sig, path, mesh)
    _faces_by_path[path.lower()] = mesh
    return path


def face_staged(path):
    return _faces_by_path.get(path.lower()) if path.lower().startswith(FACE_DIR) else None


_asset_lock = threading.Lock()


GEOMETRY = ('BSTriShape', 'NiTriShape', 'NiTriStrips', 'BSDynamicTriShape', 'BSLODTriShape', 'BSSubIndexTriShape',
            'BSMeshLODTriShape')


def model_shapes(path, gd=None):
    """A mesh's shapes by name, in the order an alternate texture's index counts them (measured: in all 401 of the
    game's statics, furniture, containers… checked, the index is the shape's place among the mesh's shapes)."""
    m = nif.Nif(S.model_bytes(path, gd))
    names = []
    for k, t in enumerate(m.types):
        if t in GEOMETRY:
            names.append((m.block(k) or {}).get('name') or '')
    return {'path': path, 'shapes': names}


def model_graph(path, gd=None):
    """GET /api/model/graph?path=: a mesh's scene graph as the CK's Show Scene Graph lists it: from the root, each
    block's type, name and what it holds (children, collision, shader and its textures, alpha, geometry data, skin,
    controllers, extra data), with a short note (a shape's points and triangles, a shader's texture, a node's place).
    Read only. At most 3,000 blocks; a block met again is listed once."""
    m = nif.Nif(S.model_bytes(path, gd))
    seen, count = set(), [0]

    def note(i, b):
        t = m.types[i]
        if not b:
            return ''
        if 'verts' in b or 'tris' in b:
            return '%d points, %d triangles' % (len(b.get('verts') or ()) // 3, len(b.get('tris') or ()) // 3)
        if t == 'BSEffectShaderProperty':
            return b.get('file') or ''
        if t == 'BSShaderTextureSet':
            return ', '.join(x for x in b.get('textures', []) if x)[:200]
        if 'flags' in b and t == 'NiAlphaProperty':
            return 'flags %04X, threshold %d' % (b['flags'], b.get('threshold', 0))
        if 't' in b and isinstance(b['t'], (list, tuple)) and len(b['t']) == 3:
            return 'at %s' % ', '.join('%g' % round(v, 2) for v in b['t'])
        return ''

    def walk(i, depth=0):
        if not 0 <= i < len(m.types) or i in seen or count[0] >= 3000 or depth > 64:
            return None
        seen.add(i)
        count[0] += 1
        try:
            b = m.block(i)
        except Exception:
            b = None
        kids = []
        if b:
            refs = list(b.get('children', ()))
            for k in ('collision', 'shader', 'texset', 'alpha_prop', 'data', 'skin', 'controller'):
                v = b.get(k)
                if isinstance(v, int):
                    refs.append(v)
            refs += list(b.get('extra', ()))
            for r in refs:
                got = walk(r, depth + 1)
                if got:
                    kids.append(got)
        out = {'i': i, 'type': m.types[i], 'name': (b or {}).get('name') or '', 'note': note(i, b)}
        if b and b.get('flags', 0) & nif.APP_CULLED and m.types[i] not in ('NiAlphaProperty',):
            out['hidden'] = True
        if kids:
            out['kids'] = kids
        return out
    return {'path': path, 'blocks': len(m.types), 'root': walk(0)}


def asset_answer(route, path, gd, pose=None, plain=False, most=None):
    """/api/mesh or /api/file read from gd without the editing lock (a Place, an Undo, the cell asked again go on
    meanwhile), but one at a time among themselves: several threads reading meshes at once fought over Python's own
    lock and drew Castle Volkihar's hall in 25 s instead of 13. (body, content type); FileNotFoundError."""
    with S._asset_lock:
        if route == '/api/mesh':
            return S.mesh(path, gd, pose), 'application/json'
        if route == '/api/collision':
            return S.collision(path, gd), 'application/json'
        if route == '/api/model/shapes':
            return model_shapes(path, gd), 'application/json'
        if route == '/api/model/graph':
            return model_graph(path, gd), 'application/json'
        path = bsa.norm(path)
        if path.endswith('.dds') and not path.startswith('textures\\'):
            path = 'textures\\' + path         # (some meshes name their textures without the folder)
        return (S.texture_file(path, gd, plain, most) if path.endswith('.dds') else gd.read_file(path)), 'application/octet-stream'


def texture_file(path, gd=None, plain=False, most=None):
    """A texture as the page's DDS loader can read it: DXT1/3/5 as they are; BC7, BC4, BC5 and the rest decoded
    and sent as a plain 32-bit DDS (at most 512 across: the view needs no more). plain: DXT1/3/5 decoded too, for a
    graphics driver without S3TC (WEBGL_compressed_texture_s3tc: software renderers, some Linux and Wine set-ups),
    where a compressed texture draws black (a tester, 6 Dec 2026: half the textures black, the rest fine). most: at
    most this many across (64..1024): the view's normal maps come at 512, a quarter of the memory (7 Dec 2026)."""
    most = max(64, min(1024, int(most))) if most else 1024
    data = assets.staged(path) or (gd or S.GD).read_file(path)
    info = dds.info(data)
    if not plain and info and info['format'] in ('DXT1', 'DXT3', 'DXT5') and data[84:88] != b'DX10':
        return dds.trim(data, most)         # (a mod's 4096 / 8192 texture: its 1024 level, as the view needs no more)
    got = dds.decode(data, min(512, most))
    if not got:
        raise FileNotFoundError(path)
    w, h, px = got
    return dds.encode(w, h, px)


SKY_TYPES = ('WTHR', 'CLMT', 'REGN')


def _sky_edits():
    """The unsaved edits as sky.py reads them: weathers, climates and regions with their changes laid over (new ones
    too), so the sky in the Render Window and the Weather window shows a change at once, not after Save."""
    def tag_of(fid):
        if fid >> 24 == S.NEW_TOP:
            e = S.ED.records.get('%' + S._rkey(fid)) or {}
            try:
                src = S.GD.from_key(e['_from'])
            except (KeyError, ValueError):
                return None
            return S.GD.forms[src][1].tag if src in S.GD.forms else None
        return S.GD.forms[fid][1].tag if fid in S.GD.forms else None

    def fields(fid):
        key = S._rkey(fid)
        if '%' + key not in S.ED.records or tag_of(fid) not in SKY_TYPES:
            return None
        return S._record_fields(key)

    def has(fid):
        return fid >> 24 == S.NEW_TOP and tag_of(fid) in SKY_TYPES

    def edid(fid):
        e = S.ED.records.get('%' + S._rkey(fid)) or {}
        return e.get('EDID') or (S.GD.edid(fid) if fid in S.GD.forms else S._rkey(fid))
    return {'fields': fields, 'has': has, 'key': S._rkey, 'edid': edid}


def sky_here(world, x, y, first=None):
    """The sky over a worldspace's cell x, y (sky.py): the climate from World properties as they now are (unsaved
    changes and worlds of one's own too; a world that uses its parent's climate takes the parent's); the weathers,
    climates and regions with their unsaved changes. first: a weather key to show first (the Weather window)."""
    import sky
    import worldprops
    gd = S.GD
    props = worldprops.current(gd, S.ED, world)
    clmt = S._rfid(props['climate']) if props.get('climate') else None
    if props.get('use_climate') and props.get('parent'):
        clmt = sky.climate_of(gd, gd.from_key(props['parent']))
    cell = None if world.startswith('+C') else gd.grid(gd.from_key(world)).get((int(x), int(y)))
    return sky.sky(gd, clmt, cell, props.get('no_sky'), edit=_sky_edits(), first=S._rfid(first) if first else None)


def weather_uses(key):
    """Weather window: the climates and weather regions a weather can come up in (unsaved changes counted)."""
    import sky
    t = S._types()[0]
    new = {'CLMT': [], 'REGN': []}
    for k, e in S.ED.records.items():
        if k.startswith('%+R') and isinstance(e, dict) and e.get('_from'):
            try:
                tag = S.GD.forms[S.GD.from_key(e['_from'])][1].tag
            except (KeyError, ValueError):
                continue
            if tag in new:
                new[tag].append(S._rfid(k[1:]))
    return {'uses': sky.uses(S.GD, S._rfid(key), list(t.get('CLMT', [])) + new['CLMT'],
                             list(t.get('REGN', [])) + new['REGN'], edit=_sky_edits())}


def view_refresh():
    """View › Refresh (the Creation Kit's F5 in its Render Window): meshes and collision read again from the files, for
    a mesh or texture changed on disk while Skyforge runs (the page asks for them again with a new version)."""
    n = len(S._meshes)
    S._meshes.clear()
    S._collisions.clear()
    assets._MESHES.clear()
    return {'meshes': n}


def grass_of(keys):
    """View › Show › Grass: the grass each landscape texture grows (LTEX GNAM -> GRAS), as the game does at run time
    (no GRAS is ever placed: 0 of the game's 950,610 placements). Per texture key [{model, density (% of the spots),
    min, max (slope in degrees), pos (how far from its spot), height (size varies by this share), flags (2 uniform
    scale, 4 fit to slope)}]; measured: every GRAS DATA is 32 bytes."""
    import tes4
    gd, out, seen = S.GD, {}, {}
    for k in keys[:200]:
        try:
            fid = gd.from_key(k)
            i, rec = gd.forms[fid]
        except (KeyError, ValueError):
            continue
        got = []
        for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
            if t != 'GNAM' or len(b) < 4:
                continue
            g = gd.to_global(i, struct.unpack_from('<I', b)[0])
            if g not in seen:
                seen[g] = None
                try:
                    gi, gr = gd.forms[g]
                    f = gd.plugins[gi].fields(gr)
                    d, m = f.get('DATA', b''), f.get('MODL')
                    if m and len(d) >= 29:
                        pos, height = struct.unpack_from('<2f', d, 12)
                        seen[g] = {'key': gd.key(g), 'model': gd.model_path('GRAS', tes4.zstr(m)), 'density': d[0],
                                   'min': d[1], 'max': d[2], 'pos': round(pos, 2), 'height': round(height, 3), 'flags': d[28]}
                except (KeyError, struct.error):
                    pass
            if seen[g]:
                got.append(seen[g])
        out[k] = got
    return out


def texture_report(paths):
    """For the texture report (right-click a thing › Texture report; a tester's black rocks on Linux, 6 Dec 2026: the
    cause was in files only they had): per texture, where it comes from (a loose file's path, so an MO2 mod by its
    folder, or the archive), its format, size and levels as stored, what Skyforge sends the page, and the average colour
    of that picture as decoded here (black here = a decoding fault; black only on their screen = the graphics side)."""
    import bsa
    gd = S.GD
    out = []
    for path in paths[:24]:
        row = {'path': path}
        try:
            rel = bsa.norm(path)
            if rel.endswith('.dds') and not rel.startswith('textures\\'):
                rel = 'textures\\' + rel
            p = (gd.overlay.path(rel) if getattr(gd, 'overlay', None) else None) or gd.loose_path(rel)
            if p and os.path.isfile(p):
                row['from'] = 'loose file ' + p
            else:
                a = next((a for a in reversed(gd.archives()) if rel in a.files), None)
                row['from'] = ('archive ' + os.path.basename(a.path)) if a else 'NOT FOUND'
            if row['from'] == 'NOT FOUND':
                out.append(row)
                continue
            data = gd.read_file(rel)
            i = dds.info(data) or {}
            row['stored'] = {'format': i.get('format'), 'w': i.get('w'), 'h': i.get('h'), 'mips': i.get('mips'),
                             'bytes': len(data), 'dx10': data[84:88] == b'DX10' if len(data) > 88 else False}
            try:
                sent = texture_file(rel, gd)
                j = dds.info(sent) or {}
                row['sent'] = {'format': j.get('format'), 'w': j.get('w'), 'h': j.get('h'), 'mips': j.get('mips'), 'bytes': len(sent)}
                got = dds.decode(sent, 64)
                if got:
                    w, h, px = got
                    n = w * h
                    row['average'] = [round(sum(px[k::4]) / n) for k in range(4)]
                else:
                    row['average'] = 'Skyforge can\'t decode this format'
            except Exception as e:
                row['sent'] = 'not sent: %s: %s' % (type(e).__name__, e)
        except Exception as e:
            row['error'] = '%s: %s' % (type(e).__name__, e)
        out.append(row)
    return {'textures': out}

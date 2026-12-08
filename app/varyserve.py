"""Tools › Vary: families of variants of a model (vary.py), made, found, remade and deleted in Skyforge's window
(web/vary.js; the design and the lessons it follows: docs/vary.md in the worktree that made it, 6 Dec 2026).

A family is a base record and siblings, each a copy of the base's record whose model is the base's mesh reshaped
from a seed. Its recipe, {family, base: {key, edid, model, size}, members: [{edid, key, model, seed, amounts}]}, is a
small file beside the siblings' meshes (meshes\\<plugin>\\Vary\\<family>.vary.json): it goes with the plugin at Save
like the meshes (the game ignores it), and Skyforge reads it back from Data, so a family is found again next week, its
siblings remade from it when the base changed (flagged: the base mesh's size and checksum are in the recipe), and a
sibling deleted with its placements moved to another sibling.

Routes: GET /api/vary/source?key= (what a record's model is: its kind, how its collision behaves, a preset),
POST /api/vary/preview {model, seed, amounts} (the variant's shapes for the window's tiles, from memory: nothing is
written), POST /api/vary/keep {key, family, members: [{seed, amounts}]} (files, records and recipe: one Undo),
GET /api/vary/families, POST /api/vary/remake {family}, POST /api/vary/delete {key, to} (one Undo each)."""
import json
import os
import re
import zlib

import assets
import nif
import vary

S = None            # (server.py)

PRESETS = {         # (what a swamp world's families were made with, 6 Dec 2026: docs/vary.md lesson 2)
    'tree': {'bend': 0.12, 'twist': 30, 'wave': 0.04, 'lean': 4, 'noise': 0.015},
    'plant': {'bend': 0.25, 'twist': 70, 'wave': 0.08, 'taper': 0.25, 'lean': 8, 'noise': 0.03},
    'grass': {'bend': 0.3, 'twist': 90, 'wave': 0.1, 'taper': 0.3},
    'tall': {'bend': 0.15, 'twist': 20, 'wave': 0.05, 'taper': 0.3, 'lean': 6},
    'rock': {'twist': 10, 'taper': 0.05},
    'piece': {'sx': 2.0},                  # (a building piece: stretched only, its collision made again to fit)
}
NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,55}$')
_PREVIEW = {}       # (model, seed, amounts) -> answer, the last few


def bind(server):
    global S
    S = server


def _folder():
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): its variants go in a folder named after it.')
    return assets.safe_stem(os.path.splitext(plugin)[0])


def _bytes(model):
    rel = model if model.lower().startswith('meshes' + chr(92)) else 'meshes' + chr(92) + model
    return S.model_bytes(rel)


def _collision(n):
    """'none', 'bends' (convex solids: they bend with it) or 'held' (Havok's compressed mesh: kept, foot still)."""
    if not any(t.startswith('bhk') for t in n.types):
        return 'none'
    return 'bends' if vary._hulls_bendable(n) else 'held'


def _record(key):
    r = S.record(key)
    if not r.get('model'):              # (a record new in these edits shows its model only in its Model field)
        r['model'] = next((f.get('value') for f in r.get('plain') or [] if f.get('path') == 'MODL'), '') or ''
    if not r.get('model'):
        raise ValueError('%s has no model to vary.' % (r.get('edid') or key))
    m = r['model'].replace('/', chr(92))     # (a game record's comes with meshes\ in front, a new one's without:
    if m.lower().startswith('meshes' + chr(92)):  # one form, under meshes\, for the page and the recipes)
        m = m[7:]
    r['model'] = m
    return r


def source(key):
    """What a record's model is, for the window: its kind of preset, its collision, its size and triangles."""
    r = _record(key)
    data = _bytes(r['model'])
    n = nif.Nif(data)
    shapes = nif.mesh_from_nif(data)
    pts = [s['p'][k:k + 3] for s in shapes for k in range(0, len(s['p']), 3)]
    if not pts:
        raise ValueError('%s has nothing drawn to vary.' % r['model'])
    lo = [min(p[a] for p in pts) for a in range(3)]
    hi = [max(p[a] for p in pts) for a in range(3)]
    size = [round(hi[a] - lo[a], 1) for a in range(3)]
    coll = _collision(n)
    if r.get('type') == 'GRAS':
        kind = 'grass'
    elif r['model'].lower().replace('/', '\\').startswith(('architecture\\', 'dungeons\\')):
        kind = 'piece'
    elif r.get('type') == 'TREE':
        kind = 'tree'
    elif coll == 'held':
        kind = 'rock'
    elif size[2] > 500:
        kind = 'tree'
    elif size[2] > 300:
        kind = 'tall'
    else:
        kind = 'plant'
    notes = []
    if kind == 'piece':
        notes.append('A building piece: stretch it along X, Y or Z for a longer, wider or taller one. '
                     'Its collision is made again as boxes to fit.')
    elif coll == 'held':
        notes.append("Its collision is Havok's compressed mesh, which Skyforge can't reshape: the parts touching it "
                     'hold still (a trunk keeps its solid), the rest varies. A rock is solid all over: it varies best '
                     'by its turn and scale where it is placed.')
    elif coll == 'bends':
        notes.append('Its collision is convex solids: they bend with it.')
    fam = next((f for f in families()['families'] if f['base']['key'] == key or
                any(m['key'] == key for m in f['members'])), None)
    return {'key': key, 'edid': r.get('edid'), 'type': r.get('type'), 'model': r['model'], 'size': size,
            'tris': sum(len(s['i']) // 3 for s in shapes), 'bytes': len(data), 'collision': coll, 'kind': kind,
            'preset': ({'sx' if size[0] >= size[1] else 'sy': 2.0} if kind == 'piece' else PRESETS[kind]), 'presets': PRESETS, 'notes': notes, 'family': fam['family'] if fam else None,
            'limits': {k: list(v) for k, v in vary.LIMITS.items()}}


def _amounts(a):
    out = {}
    for k, v in (a or {}).items():
        if k not in vary.LIMITS:
            raise ValueError('Vary has no %s.' % k)
        if v not in (None, ''):
            out[k] = float(v)
    return out


def preview(body):
    """The variant's shapes as /api/mesh gives them, and what the seed chose (nothing written)."""
    model, seed, amt = body['model'], int(body.get('seed') or 1), _amounts(body.get('amounts'))
    ck = (model, seed, tuple(sorted(amt.items())))
    got = _PREVIEW.get(ck)
    if got is None:
        data = _bytes(model)
        new, info = vary.vary(data, seed, **amt)
        shapes = nif.mesh_from_nif(new)
        info['tris'] = sum(len(s['i']) // 3 for s in shapes)
        info['bytes'] = len(new)
        got = {'shapes': shapes, 'info': info}
        if len(_PREVIEW) > 24:
            _PREVIEW.pop(next(iter(_PREVIEW)))
        _PREVIEW[ck] = got
    return got


# ---------- recipes ----------

def _recipe_path(folder, family):
    return 'meshes' + chr(92) + '%s' % folder + chr(92) + 'Vary' + chr(92) + '%s.vary.json' % family


def _read(rel):
    b = assets.staged(rel)
    if b is None:
        try:
            b = S.GD.read_file(rel)
        except (FileNotFoundError, OSError, KeyError):
            return None
    try:
        return json.loads(b.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None


def _stage(rel, data):
    assets._stage(rel, data)
    have = dict(S.ED.meta.get('$assets') or {})
    have[assets.norm(rel)] = True
    return have


def _checksum(data):
    return '%08x' % (zlib.crc32(data) & 0xFFFFFFFF)


def _placed(key):
    """How many times a record is placed: in the plugin's own edits, and in the load order (the shelf's index)."""
    n = sum(1 for v in list(S.ED.new.values()) + list(S.ED.refs.values()) if v.get('base') == key)
    if key and not str(key).startswith('+'):
        try:
            import shelfserve
            ix = shelfserve.index()
            n += (ix['uses'].get(S.GD.from_key(key), 0) if ix else 0)
        except Exception:
            pass
    return n


def _record_exists(key, edid):
    if key and str(key).startswith('+R'):
        return ('%' + key) in S.ED.records
    try:
        fid = S.GD.from_key(key) if key else None
    except (KeyError, ValueError):
        fid = None
    if fid is not None and fid in S.GD.forms:
        return not (S.ED.records.get('%' + key) or {}).get('_deleted')
    return bool(edid) and S._edid_taken(edid)


def families():
    """Every family of the plugin's own: its members as they are now (record still there, placed how often), and
    whether its base's mesh changed since they were made."""
    try:
        folder = _folder()
    except ValueError:
        return {'families': []}
    names = set()
    vdir = ('meshes' + chr(92) + folder + chr(92) + 'Vary' + chr(92)).lower()
    for p in S.ED.meta.get('$assets') or {}:
        if p.lower().startswith(vdir) and p.lower().endswith('.vary.json'):
            names.add(p[len(vdir):-len('.vary.json')])
    for d in _data_dirs():
        full = os.path.join(d, 'meshes', folder, 'Vary')
        if os.path.isdir(full):
            for f in os.listdir(full):
                if f.lower().endswith('.vary.json'):
                    names.add(f[:-len('.vary.json')])
    out = []
    for name in sorted(names, key=str.lower):
        r = _read(_recipe_path(folder, name))
        if not r:
            continue
        try:
            now = _checksum(_bytes(r['base']['model']))
        except (FileNotFoundError, OSError, KeyError):
            now = None
        members = []
        for m in r.get('members', []):
            members.append(dict(m, placed=_placed(m.get('key')), there=_record_exists(m.get('key'), m.get('edid'))))
        out.append({'family': r['family'], 'base': dict(r['base'], placed=_placed(r['base'].get('key'))),
                    'members': members, 'stale': bool(now and now != r['base'].get('checksum')),
                    'recipe': _recipe_path(folder, name)})
    return {'families': out}


def _data_dirs():
    dirs = []
    d = getattr(S.GD, 'data_dir', None)
    if d:
        dirs.append(d)
    for x in getattr(S.GD, 'extra_dirs', None) or []:
        if x not in dirs:
            dirs.append(x)
    return dirs


# ---------- keep, remake, delete (one Undo each) ----------

def _steps(label, fn):
    """fn() made as one Undo step, whatever it applied."""
    n0 = len(S.ED.undo)
    try:
        out = fn()
    except Exception:
        while len(S.ED.undo) > n0:            # (nothing half-done is left: the steps taken are taken back)
            S.ED.do_undo()
            S.ED.redo.clear()
        raise
    S.ED.merge_last(len(S.ED.undo) - n0, label)
    return out


def keep(body):
    """New siblings of a record: {key, family, members: [{seed, amounts}]}. Each a mesh under the plugin's
    meshes\\Vary\\ and a copy of the record with it; the family's recipe written beside them. One Undo."""
    key, family = body['key'], str(body.get('family') or '').strip()
    if not NAME.match(family):
        raise ValueError('Name the family: letters, digits and _, starting with a letter (SwampCypress).')
    want = body.get('members') or []
    if not 1 <= len(want) <= 24:
        raise ValueError('Keep 1 to 24 variants at a time.')
    folder = _folder()
    base = _record(key)
    data = _bytes(base['model'])
    rp = _recipe_path(folder, family)
    recipe = _read(rp) or {'family': family, 'base': {'key': key, 'edid': base.get('edid'), 'model': base['model']},
                           'members': []}
    if recipe['base'].get('key') != key:
        raise ValueError('%s is a family of %s already: name this one apart.' % (family, recipe['base'].get('edid')))
    recipe['base'].update(checksum=_checksum(data), bytes=len(data))
    used = {m['edid'] for m in recipe['members']}
    k = 1
    made = []

    def run():
        nonlocal k
        for w in want:
            while True:
                edid = '%s%02d' % (family, k)
                k += 1
                if edid not in used and not S._edid_taken(edid):
                    break
            seed, amt = int(w.get('seed') or 1), _amounts(w.get('amounts'))
            new, info = vary.vary(data, seed, **amt)
            rel = 'meshes' + chr(92) + folder + chr(92) + 'Vary' + chr(92) + edid + '.nif'
            S.ED.apply('Mesh %s' % edid, {'$assets': _stage(rel, new)})
            got = S.record_new({'from': key})
            S.record_edit({'key': got['key'], 'set': {'EDID': edid, 'MODL': rel[7:]}})
            m = {'edid': edid, 'key': got['key'], 'model': rel[7:], 'seed': seed, 'amounts': amt,
                 'moved': info['moved'], 'collision': info.get('collision', '')}
            recipe['members'].append(m)
            made.append(m)
        S.ED.apply('Recipe %s' % family, {'$assets': _stage(rp, json.dumps(recipe, indent=1).encode('utf-8'))})
    _steps('Vary: %d of %s' % (len(want), base.get('edid') or key), run)
    _clear_meshes([m['model'] for m in made])
    return {'edits': S.ED.summary(), 'made': made, 'family': family, 'recipe': rp}


def remake(body):
    """A family's siblings made again from their recipe, from the base's mesh as it is now (one Undo): records and
    placements keep pointing where they did."""
    folder = _folder()
    rp = _recipe_path(folder, body['family'])
    recipe = _read(rp)
    if not recipe:
        raise ValueError('No family %s.' % body['family'])
    data = _bytes(recipe['base']['model'])

    def run():
        for m in recipe['members']:
            new, info = vary.vary(data, int(m['seed']), **_amounts(m.get('amounts')))
            S.ED.apply('Mesh %s' % m['edid'], {'$assets': _stage('meshes' + chr(92) + m['model'], new)})
            m['moved'] = info['moved']
        recipe['base'].update(checksum=_checksum(data), bytes=len(data))
        S.ED.apply('Recipe %s' % recipe['family'], {'$assets': _stage(rp, json.dumps(recipe, indent=1).encode('utf-8'))})
    _steps('Vary: remake %s' % recipe['family'], run)
    _clear_meshes([m['model'] for m in recipe['members']])
    return {'edits': S.ED.summary(), 'remade': len(recipe['members'])}


def delete(body):
    """A sibling taken out of its family (one Undo): where it is placed, its placements go to sibling `to` first (or
    nothing is done, and the answer says how often it's placed). The record goes, its mesh isn't copied at Save."""
    key = body['key']
    folder = _folder()
    fam = next((f for f in families()['families'] if any(m['key'] == key for m in f['members'])), None)
    if not fam:
        raise ValueError('%s isn\'t a sibling in a family of this plugin.' % key)
    m = next(x for x in fam['members'] if x['key'] == key)
    to = body.get('to')
    placed = [(k, v) for k, v in list(S.ED.new.items()) + list(S.ED.refs.items()) if v.get('base') == key]
    if (placed or m['placed']) and not to:
        return {'ask': '%s is placed %d time%s: choose a sibling to put there instead.' % (
            m['edid'], m['placed'], '' if m['placed'] == 1 else 's'), 'placed': m['placed']}
    if m['placed'] > len(placed) and not str(key).startswith('+'):
        raise ValueError('%s is placed in the load order\'s own cells too (%d): Skyforge moves only the placements in '
                         'these edits. Use Search and replace (base) first.' % (m['edid'], m['placed'] - len(placed)))
    rp = fam['recipe']
    recipe = _read(rp)

    def run():
        if placed:
            S.ED.apply('Placed %s -> sibling' % m['edid'], {k: dict(v, base=to) for k, v in placed})
        S.record_delete({'key': key, 'sure': True})
        recipe['members'] = [x for x in recipe['members'] if x['key'] != key]
        have = dict(S.ED.meta.get('$assets') or {})
        have.pop(assets.norm('meshes' + chr(92) + m['model']), None)
        have[assets.norm(rp)] = True
        assets._stage(rp, json.dumps(recipe, indent=1).encode('utf-8'))
        S.ED.apply('Recipe %s' % recipe['family'], {'$assets': have})
    _steps('Vary: take %s out' % m['edid'], run)
    return {'edits': S.ED.summary(), 'moved': len(placed)}


def _clear_meshes(models):
    assets._MESHES.clear()
    for mdl in models:
        for c in (S._meshes, S._collisions):
            c.pop('meshes' + chr(92) + mdl, None)
    _PREVIEW.clear()

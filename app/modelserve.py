"""Model Maker (Tools › Model Maker…): models made in Skyforge from a kind and its sliders (modelkinds.py), written as
Skyrim SE meshes with collision by nifmake, checked, and kept with the plugin's imported files until Save.

Preview: the model built and read back as the Render Window reads meshes (nif.mesh_from_nif), its collision's hulls,
its counts and the check's findings; a picture Skyforge paints for it (the lily pads' leaf) is kept in its cache under
textures\\skyforge\\modelmaker\\ for the view only (never written beside the plugin).

Make: the mesh as meshes\\<plugin>\\<name>.nif, its painted pictures as textures\\<plugin>\\<name>_<slot>.dds, one
Undo with them, and (unless asked not to) a Static record using it. Its recipe (kind, numbers, textures) is kept in
cache\\modelmaker\\<plugin>\\<name>.json, so Model Maker opens it again to change it.

Part of the server (bound like the others: `S` is server.py as it runs)."""
import json
import math
import os
import re

import assets
import dds
import havok
import home
import modelfit
import modelkinds
import nif
import nifmake

S = None            # (server.py)
PREVIEW = 'textures\\skyforge\\modelmaker\\'
_PAINTED = {}       # (kind, slot, seed) -> (w, h, rgba)
_NORMALS = {}       # texture path -> its normal map or None


def bind(server):
    global S
    S = server


def _exists(path):
    try:
        return assets.staged(path) is not None or bool(S.GD.read_file(path))
    except (FileNotFoundError, OSError, KeyError):
        return False


def normal_of(tex):
    """The game's normal map beside a texture (x.dds -> x_n.dds) when there is one."""
    k = tex.lower()
    if k not in _NORMALS:
        n = tex[:-4] + '_n.dds' if k.endswith('.dds') else None
        _NORMALS[k] = n if n and _exists(n) else None
    return _NORMALS[k]


def _painted(kind, slot, seed):
    k = (kind, slot, int(seed))
    if k not in _PAINTED:
        if len(_PAINTED) > 24:
            _PAINTED.clear()
        _PAINTED[k] = modelkinds.paint(kind, slot, seed)
    return _PAINTED[k]


def _dds(kind, slot, got):
    w, h, px = got
    return dds.compress(dds.encode(w, h, px, cut=modelkinds.painted_cut(kind, slot)))


def build(recipe, painted_at=None, glow_at=None):
    """(nif bytes, shapes, solids, the recipe in full, each part's box, painted {path: dds bytes}). recipe: {parts,
    dirt, steps, fit} (modelkinds.recipe_of; fit: modelfit's spots, light point, glow spots) or one kind's {kind,
    params, textures}. painted_at(part, kind, slot, seed) -> the path a painted picture is kept at (the preview's cache
    folder by default); glow_at(shape, fit) the same for a shape's glow map."""
    painted = {}

    def at(n, kind, slot, seed):
        path = painted_at(n, kind, slot, seed) if painted_at else '%s%s_%s_%d.dds' % (PREVIEW, kind, slot, seed)
        if path not in painted:
            painted[path] = _dds(kind, slot, _painted(kind, slot, seed))
        return path
    try:
        shapes, solids, r, boxes = modelkinds.compose(recipe, normal_of=normal_of, painted_for=at)
        fit = modelfit.clean(recipe.get('fit'))
        painted.update(modelfit.apply_glow(shapes, fit, lambda k: glow_at(k, fit) if glow_at else
                                           '%sglow_%s_%d.dds' % (PREVIEW, modelfit.key_of(fit), k)))
        data = nifmake.build('Model', shapes, solids, markers=modelfit.markers(fit), nodes=modelfit.nodes(fit))
    except nifmake.MakeError as e:
        raise ValueError('The model can\'t be made with these numbers: %s.' % e)
    if fit:
        r = dict(r, fit=fit)
    return data, shapes, solids, r, boxes, painted


def kinds(q=None):
    return {'kinds': modelkinds.kinds(), 'recipes': recipes(), 'own': own_kinds(), 'brushes': modelkinds.BRUSHES}


def _hulls(data):
    out = []
    for b in havok.collision(data).get('bodies', []):
        for h in b['shapes']:
            out.append(hull_faces(h['hull'], h.get('material_name') or ''))
    return out


def hull_faces(points, material=''):
    """A convex solid's faces to draw ({p, i, material}): the hull round its corners."""
    planes, corners = nifmake.convex_planes(points)
    P, T = [], []
    for pl in planes:
        ring = [c for c, on in corners if pl in on]
        if len(ring) < 3:
            continue
        c = [sum(q[a] for q in ring) / len(ring) for a in range(3)]
        u = nifmake._unit(nifmake._sub(ring[0], c))
        v = nifmake._cross(pl[:3], u)
        ring.sort(key=lambda q: math.atan2(nifmake._dot(nifmake._sub(q, c), v), nifmake._dot(nifmake._sub(q, c), u)))
        base = len(P) // 3
        for q in ring:
            P += [round(x, 2) for x in q]
        for k in range(1, len(ring) - 1):
            T += [base, base + k, base + k + 1]
    return {'p': P, 'i': T, 'material': material}


def preview(body):
    """{parts, dirt, steps} or {kind, params, textures}: the model as the Render Window would draw it ({shapes} as
    /api/mesh), its collision's hulls, each part's box, triangle and shape counts, size, what the check found, and the
    recipe it was made from (numbers held to their sliders' ranges)."""
    data, shapes, solids, r, boxes, painted = build(body)
    for at, b in painted.items():
        if assets.staged(at) != b:
            assets._stage(at, b)            # (kept for the view only: never in the plugin's $assets)
    wrong = nifmake.check(data, shapes, solids)
    drawn = nif.mesh_from_nif(data)
    box = [min(min(s['p'][a::3]) for s in drawn) for a in range(3)] + [max(max(s['p'][a::3]) for s in drawn) for a in range(3)]
    missing = sorted({s['tex'] for s in shapes if s['tex'] not in painted and not _exists(s['tex'])})
    return {'shapes': drawn, 'hulls': _hulls(data) if solids else [], 'tris': sum(len(s['i']) // 3 for s in drawn),
            'parts': len(drawn), 'solids': len(solids), 'bytes': len(data), 'bounds': [round(x, 1) for x in box],
            'boxes': [[round(x, 1) for x in b] for b in boxes], 'check': wrong, 'missing': missing, 'recipe': r}


# ---------- textures to choose from, with pictures ----------

_TEX = {}
_NOT_COLOUR = re.compile(r'_(n|m|s|g|e|p|b|bl|sk|msn|em|envmask|mask|h|rim|d)\.dds$')


def all_textures():
    """Sorted colour textures (not normal, glow or other maps) the load order and the plugin's imports hold."""
    got = _TEX.get(id(S.GD))
    if got is None:
        seen = set()
        for a in S.GD.archives():
            for p in a.files:
                if p.endswith('.dds') and p.startswith('textures\\') and not _NOT_COLOUR.search(p):
                    seen.add(p)
        for root in (os.path.join(S.GD.data_dir, 'textures'), os.path.join(assets.STAGE, 'textures')):
            if os.path.isdir(root):
                base = os.path.dirname(root)
                for dp, _dn, fn in os.walk(root):
                    for f in fn:
                        p = assets.norm(os.path.relpath(os.path.join(dp, f), base))
                        if p.endswith('.dds') and not _NOT_COLOUR.search(p) and not p.startswith(PREVIEW):
                            seen.add(p)
        got = sorted(seen)
        _TEX.clear()
        _TEX[id(S.GD)] = got
    return got


def textures(q):
    """Texture Choose…: paths with every word of q (the first 200)."""
    words = [w for w in assets.norm(q.get('q', '')).replace('\\', ' ').split() if w]
    out = []
    for p in all_textures():
        if all(w in p for w in words):
            out.append(p)
            if len(out) >= 200:
                break
    return {'textures': out}


def texture_picture(q):
    """A texture as a small .png (base64) for Choose…'s pictures."""
    import base64
    path = assets.norm(q['path'])
    try:
        data = assets.staged(path) or S.GD.read_file(path)
        w, h, px = dds.decode(data, int(q.get('size') or 96))
    except (FileNotFoundError, OSError, KeyError, ValueError, TypeError):
        return {'png': None}
    return {'png': base64.b64encode(_png(w, h, px)).decode('ascii'), 'w': w, 'h': h}


def _png(w, h, rgba):
    import struct
    import zlib
    raw = b''.join(b'\x00' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


# ---------- kinds of one's own: a set of parts (and its sculpting) kept to start from again ----------

def _own_dir():
    return os.path.join(home.HOME, 'cache', 'modelmaker', '_kinds')


def own_kinds():
    d = _own_dir()
    out = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith('.json'):
                try:
                    with open(os.path.join(d, f), encoding='utf-8') as fh:
                        out.append(json.load(fh))
                except (OSError, ValueError):
                    pass
    return out


def own_kind_save(body):
    """{label, recipe}: kept as a kind of one's own (any plugin), replacing one of the same label."""
    label = (body.get('label') or '').strip()
    if not label or len(label) > 60:
        raise ValueError('Give it a name (60 letters at most).')
    r = modelkinds.recipe_of(body.get('recipe'))
    path = os.path.join(_own_dir(), assets.safe_stem(label) + '.json')
    os.makedirs(_own_dir(), exist_ok=True)
    home.write_json(path, {'label': label, 'recipe': r})
    return {'own': own_kinds()}


def own_kind_delete(body):
    path = os.path.join(_own_dir(), assets.safe_stem(body.get('label') or '') + '.json')
    if os.path.isfile(path):
        os.remove(path)
    return {'own': own_kinds()}


_NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,59}$')


def _folder():
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): its models go in a folder named after it.')
    return plugin, assets.safe_stem(os.path.splitext(plugin)[0])


def _recipe_path(plugin, name):
    return os.path.join(home.HOME, 'cache', 'modelmaker', assets.safe_stem(os.path.splitext(plugin)[0]), name + '.json')


def recipes():
    """The plugin's models made here, newest first: [{name, kind, model}] (to open again and change)."""
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        return []
    d = os.path.dirname(_recipe_path(plugin, 'x'))
    out = []
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith('.json'):
                try:
                    with open(os.path.join(d, f), encoding='utf-8') as fh:
                        r = json.load(fh)
                    r['_t'] = os.path.getmtime(os.path.join(d, f))
                    out.append(r)
                except (OSError, ValueError):
                    pass
    out.sort(key=lambda r: -r.pop('_t'))
    return out


def make(body):
    """{parts, dirt, steps (or kind, params, textures), name, record (default true), edid?}: the mesh and its painted
    pictures kept with the
    plugin's imported files (one Undo; Save copies them beside the plugin), the recipe kept, and a new Static record
    using the mesh (a second Undo). Made again under the same name, the mesh is replaced (the same path, so things
    already placed show the new one) and no second record is made. Returns {model, key, edid, tris, solids, check}."""
    name = (body.get('name') or '').strip()
    if not _NAME.match(name):
        raise ValueError('Name it with letters and digits (and _), starting with a letter: MarshHut01.')
    plugin, folder = _folder()
    names = {}

    def painted_at(n, kind, slot, seed):         # (one picture a kind, slot and seed: TestPads_leaf, TestPads_leaf2...)
        k = (kind, slot, seed)
        if k not in names:
            same = sum(1 for x in names if x[1] == slot)
            names[k] = 'textures\\%s\\%s_%s%s.dds' % (folder, name, slot, same + 1 if same else '')
        return names[k]
    data, shapes, solids, r, _boxes, painted = build(
        body, painted_at=painted_at, glow_at=lambda k, fit: 'textures\\%s\\%s%s_g.dds' % (folder, name, k + 1 if k else ''))
    wrong = nifmake.check(data, shapes, solids)
    if wrong:
        raise ValueError('The model didn\'t pass its check, so it isn\'t kept: ' + '; '.join(wrong[:3]))
    missing = sorted({s['tex'] for s in shapes if not _exists(s['tex']) and s['tex'] not in painted})
    if missing:
        raise ValueError('These textures aren\'t in the game or the plugin: %s. Choose others (or import them first).'
                         % ', '.join(missing))
    rel = 'meshes\\%s\\%s.nif' % (folder, name)
    have = dict(S.ED.meta.get('$assets') or {})
    for at, b in painted.items():
        assets._stage(at, b)
        have[assets.norm(at)] = True
    assets._stage(rel, data)
    have[assets.norm(rel)] = True
    S.ED.apply('Model Maker: ' + name, {'$assets': have})
    assets._MESHES.clear()
    S._meshes.pop(rel, None)                    # (made again: the view draws the new one)
    S._collisions.pop(rel, None)
    model = rel[len('meshes\\'):]
    recipe = dict(r, name=name, model=model, kind=r['parts'][0]['kind'])
    rp = _recipe_path(plugin, name)
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    home.write_json(rp, recipe)
    out = {'model': model, 'tris': sum(len(s['i']) // 3 for s in shapes), 'solids': len(solids), 'bytes': len(data),
           'painted': sorted(painted), 'key': None, 'edid': None}
    if body.get('record', True):
        out.update(made_record(model, (body.get('edid') or name).strip(), r.get('fit') or {}, body.get('record_kind')))
    out['edits'] = S.ED.summary()
    return out


def made_record(model, edid, fit, kind=None):
    """The record using a made model: a Static, or (with spots) Furniture copied from the game's chair, bed or lean
    marker with the spots as its markers, or (with a light point) a Light copied from the game's LightSpellLightStatic
    with the point's colour and radius. Made again, the record that already uses the model is kept, its markers or
    light brought up to date. {key, edid, kind, again?}."""
    kind = kind or modelfit.record_kind(fit)
    if kind not in ('STAT', 'FURN', 'LIGH'):
        raise ValueError('A made model\'s record is a Static, Furniture or a Light.')
    if kind == 'FURN' and not fit.get('spots'):
        raise ValueError('Furniture needs a spot to sit, sleep or lean on: add one first.')
    if kind == 'LIGH' and not fit.get('lights'):
        raise ValueError('A Light needs a light point: add one first.')
    extra = {}
    if kind == 'FURN':
        rows, mn = modelfit.furniture(fit)
        extra = {'FNPR': rows, 'MNAM.markers': mn}
    elif kind == 'LIGH':
        extra = modelfit.light_values(fit)
    key = _record_using(model)
    if key:
        have = S._new_rec(key).get('_type')
        if extra and have == kind:
            S.record_edit({'key': key, 'set': extra})
        return {'key': key, 'edid': S._new_rec(key).get('EDID') if key.startswith('+R') else None, 'kind': have, 'again': True}
    edid = _free_edid(edid)
    if kind == 'STAT':
        got = S.record_blank({'type': 'STAT', 'edid': edid})
        S.record_edit({'key': got['key'], 'set': {'MODL': model}})
        return {'key': got['key'], 'edid': S._new_rec(got['key']).get('EDID'), 'kind': kind}
    spots = fit.get('spots') or []
    tname = modelfit.TEMPLATE['light' if kind == 'LIGH' else
                              'sleep' if any(s['kind'] == 'sleep' for s in spots) else spots[0]['kind']]
    import scriptserve
    fids = [f for f in scriptserve._edid_all().get(tname.lower(), []) if S.GD.forms[f][1].tag == kind]
    if not fids:
        raise ValueError('The game\'s %s (to copy a %s from) isn\'t loaded.' % (tname, 'Light' if kind == 'LIGH' else 'Furniture'))
    got = S.record_new({'from': S._rkey(fids[0]), 'set': dict({'EDID': edid, 'MODL': model}, **extra)})
    return {'key': got['key'], 'edid': edid, 'kind': kind}


def _free_edid(edid):
    base, n = edid, 1
    while S._edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    return edid


def _record_using(model):
    """A new record of this plugin's that already uses the model (made again: it isn't made twice)."""
    low = model.lower()
    for k, e in S.ED.records.items():
        if not k.startswith('%+R') or not isinstance(e, dict):
            continue
        v = e.get('MODL')
        p = v.get('path') if isinstance(v, dict) else v
        if isinstance(p, str) and p.lower().lstrip('\\') == low:
            return k[1:]
    return None


GET = {'/api/modelmaker/kinds': kinds, '/api/modelmaker/textures': textures, '/api/modelmaker/texpic': texture_picture}
POST = {'/api/modelmaker/preview': preview, '/api/modelmaker/make': make, '/api/modelmaker/kind/save': own_kind_save,
        '/api/modelmaker/kind/delete': own_kind_delete}

"""Make far versions: a static's distant models made from its own near model (farmodel.py), kept in Skyforge's import
cache and named on the record (MNAM levels 4, 8, 16) with "Has distant LOD" set, one Undo; Save writes the files
beside the plugin as any imported model (assets.write_files). Then World › Generate LOD draws them far off.
POST /api/model/far {key, detail?: 'normal' | 'high' | 'light'}; the Record panel's Distant models card and the
Object Window's right-click offer it; agent route the same."""
import os

import assets
import farmodel
import schema

S = None
LEVELS = (4, 8, 16)
DETAIL = {'light': (400, 140, 50), 'normal': farmodel.BUDGETS, 'high': (1800, 600, 180)}
HAS_LOD = 0x8000


def bind(server):
    global S
    S = server


def make_far(body):
    key = body.get('key') or ''
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): far versions go in a folder named after it.')
    new = key.startswith('+R')
    fid = S.GD.from_key(S._new_rec(key)['_from']) if new else S.GD.from_key(key)
    rec = S.GD.forms[fid][1]
    if rec.tag != 'STAT':
        raise ValueError('Far versions are for statics (rocks, buildings, cliffs): this is a %s.' % rec.tag)
    rows = S.record_plain(key)
    rows = rows.get('plain', []) if isinstance(rows, dict) else rows
    plain = {r['path']: r.get('value') for r in rows if isinstance(r, dict) and 'path' in r}
    model = plain.get('MODL') or ''
    if isinstance(model, dict):
        model = model.get('path') or ''
    if not model:
        raise ValueError('This static has no model to make far versions from.')
    try:
        data = S.model_bytes('meshes' + chr(92) + model)
    except (FileNotFoundError, OSError):
        raise ValueError('Its model, meshes\\%s, can\'t be read.' % model)
    budgets = DETAIL.get(body.get('detail') or 'normal', farmodel.BUDGETS)
    stem = assets.safe_stem(model)
    try:
        fars = farmodel.make(data, budgets=budgets, moss=_moss(plain), name=stem)
    except ImportError:
        raise ValueError('Far versions need numpy: Skyforge fetches it once (Tools › Packages).')
    folder = assets.safe_stem(os.path.splitext(plugin)[0])
    have = dict(S.ED.meta.get('$assets') or {})
    sets, made = {}, []
    for lv, b in zip(LEVELS, fars):
        rel = 'meshes\\%s\\far\\%s_%d.nif' % (folder, stem, lv)
        assets._stage(rel, b)
        have[assets.norm(rel)] = True
        sets['MNAM.%d' % lv] = rel[len('meshes\\'):]
        made.append({'level': lv, 'path': rel, 'triangles': farmodel.triangles(b)})
    flags = S.ED.records.get('%' + key, {}).get('_rflags')
    if flags is None:
        flags = rec.flags & schema.base_flags_mask('STAT')
    sets['_rflags'] = int(flags) | HAS_LOD
    got = S.record_edit({'key': key, 'set': sets, 'label': 'Far versions of %s' % (plain.get('EDID') or key),
                         'extra': {'$assets': have}})
    assets._MESHES.clear()
    return dict(got, made=made)


def _moss(plain):
    """The record's directional material (snow/dirt/moss coat on its upper faces) as (colour, angle) for far versions,
    or None. Its colour: the material's own texture's average, when it can be read; a soft green-grey otherwise."""
    ang = plain.get('DNAM.angle')
    mat = plain.get('DNAM.material')
    if not mat or not ang:
        return None
    colour = (0.80, 0.92, 0.70)
    return (colour, float(ang))


GET = {}
POST = {'/api/model/far': make_far}

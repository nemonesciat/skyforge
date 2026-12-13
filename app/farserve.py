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
        raise ValueError('Far versions need numpy: Skyforge asks to fetch it when you make them.')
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


FAR_SIZE = 256          # (smaller than this across is never drawn far off: not offered)


def far_missing(q=None):
    """The plugin's own statics with no far versions of their own (World › Far versions for my models…; 11 Dec 2026,
    Black Marsh: temples had none and vanished at a distance, and cliff entrances copied from a Nordic platform kept
    ITS far versions, so they showed far off as a Nordic platform). {rows: [{key, edid, model, size, why: 'none' |
    'borrowed', far}], plugin}: why 'borrowed' = far versions named for another model (a copy's source's)."""
    import struct
    plugin = S.ACTIVE or S.NEW_NAME
    keys = [k[1:] for k, e in S.ED.records.items() if k.startswith('%+R') and e.get('_type') == 'STAT' and not e.get('_deleted')]
    if S.ACTIVE:
        low = S.ACTIVE.lower()
        for fid, (i, rec) in S.GD.forms.items():
            if rec.tag == 'STAT' and S.fname(i).lower() == low and S.GD.key(fid).lower().startswith(low + ':'):
                keys.append(S.GD.key(fid))
    rows = []
    for key in keys[:4000]:
        try:
            pl = S.record_plain(key)
        except Exception:
            continue
        pl = pl.get('plain', []) if isinstance(pl, dict) else pl
        plain = {r['path']: r.get('value') for r in pl if isinstance(r, dict) and 'path' in r}
        model = plain.get('MODL') or ''
        if isinstance(model, dict):
            model = model.get('path') or ''
        if not model:
            continue
        far = [plain.get('MNAM.%d' % lv) for lv in LEVELS]
        far = [(f.get('path') if isinstance(f, dict) else f) or '' for f in far]
        stem = os.path.splitext(os.path.basename(model.replace('/', chr(92)).split(chr(92))[-1]))[0].lower()
        if not any(far):
            why = 'none'
        elif not any(stem and stem in f.lower() for f in far if f):
            why = 'borrowed'
        else:
            continue
        try:
            import assets as _a
            b = _a.bounds(S.model_bytes('meshes' + chr(92) + model))
            size = max(b[3] - b[0], b[4] - b[1], b[5] - b[2])
        except Exception:
            size = None
        if size is not None and size < FAR_SIZE:
            continue
        rows.append({'key': key, 'edid': plain.get('EDID') or key, 'model': model, 'size': size and round(size),
                     'why': why, 'far': next((f for f in far if f), '')})
    rows.sort(key=lambda r: -(r['size'] or 0))
    return {'rows': rows, 'plugin': plugin}


def _moss(plain):
    """The record's directional material (snow/dirt/moss coat on its upper faces) as (colour, angle) for far versions,
    or None. Its colour: the material's own texture's average, when it can be read; a soft green-grey otherwise."""
    ang = plain.get('DNAM.angle')
    mat = plain.get('DNAM.material')
    if not mat or not ang:
        return None
    colour = (0.80, 0.92, 0.70)
    return (colour, float(ang))


GET = {'/api/model/far/missing': far_missing}
POST = {'/api/model/far': make_far}

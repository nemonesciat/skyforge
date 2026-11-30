"""Records Skyforge makes whole rather than copies: a static collection (SCOL) and a merged static (a STAT pointing at
a mesh Skyforge baked, meshmerge.py). Both replace a selection of placed statics with one placed reference, one Undo.

A new record here is ED.records['%+R…'] = {'_from': a STAT of the pieces (its masters, header version), '_type',
'EDID', '_build': 'scol' | 'stat', '_model': the mesh path under meshes\\, '_obnd': six ints, '_dnam': hex (stat),
'_parts': [[STAT key, [[x, y, z, rx, ry, rz, scale]…]]…] (scol)}. espwrite's _write_new_record asks build() for its
fields instead of copying _from's.

SCOL as xEdit defines Skyrim's (wbDefinitionsTES5.pas, dev-4.1.6, read 28 Nov 2026): EDID, OBND (wbObjectBounds:
six int16), the model (wbGenericModel(True): MODL required, MODT, MODS), then Parts: ONAM (a STAT only) and DATA
(wbStaticPartPlacements: an array of placements, each position 3 floats, rotation 3 floats (wbFloatAngle: radians in
the file, as a reference's DATA), scale float = 28 bytes). The load order has no SCOL at all and Skyrim's Creation
Kit doesn't make them, so whether Skyrim SE draws one is UNTESTED IN GAME: the owner has to check it (Save first:
the made meshes reach Data only at Save, so Play here before a Save shows nothing of them).
Its MODL is a merged mesh of the same pieces, so the collection shows whichever way the game draws it.

Meshes are made when the record is (kept in Skyforge's cache/made-meshes until Save, drawn from there in the Render
Window) and written at Save into the plugin's own folder: <plugin's folder>\\meshes\\<plugin>\\<EDID>.nif, never
over a file Skyforge didn't make (cache/made-meshes.json lists what it made)."""
import json
import os
import shutil
import struct
import time

import fidmap
import home
import meshmerge
import schema
import tes4

# (a SCOL copied or overridden later goes through fidmap like any record: its form IDs are each part's ONAM)
schema.FIDS.setdefault('SCOL', dict(schema._COMMON, ONAM=schema.AT0, DATA=None))
fidmap.LAYOUTS.setdefault('SCOL', schema.FIDS['SCOL'])

STAGE = os.path.join(home.HOME, 'cache', 'made-meshes')
MADE = os.path.join(home.HOME, 'cache', 'made-meshes.json')
UNTESTED = ('Static collections are untested in Skyrim SE: the game\'s own files have none and the Creation Kit '
            'doesn\'t make them. Check it in game before relying on it.')


def _norm(path):
    p = path.replace('/', '\\').lstrip('\\').lower()
    return p if p.startswith('meshes\\') else 'meshes\\' + p


def stage(model, data):
    """Keep a made mesh until Save (model: the path under meshes\\, as MODL has it)."""
    path = os.path.join(STAGE, *_norm(model).split('\\'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def staged(path):
    """A made mesh's bytes by its path ('meshes\\…'), or None."""
    p = os.path.join(STAGE, *_norm(path).split('\\'))
    if os.path.isfile(p):
        with open(p, 'rb') as f:
            return f.read()
    return None


def build(e, fid_of):
    """The fields of a made record (form IDs through fid_of(key)), and its type."""
    fields = []
    if e.get('EDID'):
        fields.append(('EDID', e['EDID'].encode('ascii') + b'\0'))
    lo_hi = [max(-32768, min(32767, int(v))) for v in e['_obnd']]
    fields.append(('OBND', struct.pack('<6h', *lo_hi)))
    fields.append(('MODL', tes4.name_bytes(e['_model'], 'model path')))
    if e['_build'] == 'scol':
        for base, places in e['_parts']:
            fields.append(('ONAM', struct.pack('<I', fid_of(base))))
            fields.append(('DATA', b''.join(struct.pack('<7f', *pl) for pl in sorted(places))))
    elif e['_build'] == 'stat':
        fields.append(('DNAM', bytes.fromhex(e.get('_dnam') or '0000b44200000000')))
    else:
        raise ValueError('unknown made record %s' % e['_build'])
    return e['_type'], fields


def parse_scol(fields):
    """A SCOL's parts read back: [(ONAM form ID as written, [(x, y, z, rx, ry, rz, s)…])]."""
    out, cur = [], None
    for t, b in fields:
        if t == 'ONAM':
            cur = [struct.unpack('<I', b)[0], []]
            out.append(cur)
        elif t == 'DATA' and cur is not None:
            cur[1] = [struct.unpack_from('<7f', b, k) for k in range(0, len(b), 28)]
    return out


def _made():
    try:
        with open(MADE, encoding='utf-8') as f:
            return set(json.load(f))
    except (OSError, ValueError):
        return set()


def write_meshes(records, folder):
    """At Save: every made record's mesh copied from the cache into folder (the plugin's own: Data, or its MO2 mod),
    never over a file Skyforge didn't make (that one is skipped and named in the warnings); its own earlier copy is
    put in backups/made-meshes first. Returns (written paths, warnings)."""
    made, done, warn = _made(), [], []
    for _k, e in sorted(records.items()):
        if not e.get('_build') or not e.get('_model'):
            continue
        rel = _norm(e['_model'])
        src = os.path.join(STAGE, *rel.split('\\'))
        if not os.path.isfile(src):
            warn.append('The mesh for %s is gone from the cache: make it again.' % e.get('EDID'))
            continue
        dst = os.path.join(folder, *rel.split('\\'))
        if os.path.exists(dst):
            if os.path.normcase(dst) not in made:
                warn.append('%s is there already and Skyforge didn\'t make it: not written over (%s has no mesh).'
                            % (rel, e.get('EDID')))
                continue
            keep = os.path.join(home.BACKUPS, 'made-meshes', time.strftime('%Y%m%d-%H%M%S'), *rel.split('\\'))
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(dst, keep)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        made.add(os.path.normcase(dst))
        done.append(dst)
    if done:
        os.makedirs(os.path.dirname(MADE), exist_ok=True)
        home.write_json(MADE, sorted(made))
    return done, warn


# ---------- making them from a selection (server functions: S is the server module, under its lock) ----------

def _pieces(S, keys):
    """The selected references as (key, base key, base form, state) with their STAT base; refuses anything else."""
    out = []
    for k in keys:
        st = S._ref_state(k)
        if st.get('removed'):
            continue
        if k.startswith('+'):
            bkey = st['base']
            if bkey.startswith('+R'):
                raise ValueError('%s is a record made since Save: save first, then make it.' % S.ED.records['%' + bkey].get('EDID'))
            base = S.GD.from_key(bkey)
        else:
            base = S._base_of(k)
            bkey = S.GD.key(base)
        btype, edid, _n, model = S.GD.describe(base)
        if btype != 'STAT':
            raise ValueError('%s is a %s: only statics (STAT) go into a collection or a merged mesh.' % (edid or bkey, btype))
        if not model:
            raise ValueError('%s has no mesh.' % edid)
        out.append({'key': k, 'bkey': bkey, 'base': base, 'edid': edid, 'model': S.GD.model_path(btype, model),
                    'p': [float(v) for v in st['p']], 's': float(st.get('s', 1.0)), 'cell': st.get('cell')})
    if len(out) < 2:
        raise ValueError('Select two or more statics first.')
    return out


def _cell_for(S, pc, origin):
    """The cell the one new reference goes in: the first piece's (outside, the grid cell its middle lands in)."""
    if pc['key'].startswith('+'):
        return S.ED.new[pc['key']]['cell']
    c = S.GD.ref_cell[S.GD.from_key(pc['key'])]
    world = S.GD.ext_cells.get(c)
    if world is None:
        return S.GD.key(c)
    if c == S.GD.world_persistent.get(world):
        return S.GD.key(c)
    got = S.GD.grid(world).get((int(origin[0] // S.GD.CELL_SIZE), int(origin[1] // S.GD.CELL_SIZE)))
    return S.GD.key(got if got is not None else c)


def _edid(S, base):
    """A free editor ID; one whose mesh was made before (then undone) isn't reused, so a path never draws an old mesh."""
    n = 1
    while True:
        e = '%s%02d' % (base, n)
        if not S._edid_taken(e) and staged('%s\\%s.nif' % (_stem(S), e)) is None:
            return e
        n += 1


def _stem(S):
    name = S.ACTIVE or S.NEW_NAME or 'Skyforge'
    return os.path.splitext(name)[0]


def make(S, body, kind):
    """kind 'scol' (Make a static collection) or 'stat' (Merge into one mesh): the selection's statics become one
    new record and one placed reference where they stood. One Undo."""
    pcs = _pieces(S, body.get('keys') or [])
    xs, ys, zs = [p['p'][0] for p in pcs], [p['p'][1] for p in pcs], [p['p'][2] for p in pcs]
    origin = [round((min(xs) + max(xs)) / 2, 2), round((min(ys) + max(ys)) / 2, 2), round(min(zs), 2)]
    rel = []
    for p in pcs:
        q = p['p']
        rel.append({'model': p['model'], 'label': p['edid'], 's': p['s'],
                    'p': [q[0] - origin[0], q[1] - origin[1], q[2] - origin[2], q[3], q[4], q[5]]})
    name = (body.get('edid') or '').strip()
    if name:
        if not name.replace('_', '').isalnum() or not name[0].isalpha():
            raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
        if S._edid_taken(name):
            raise ValueError('%s is taken.' % name)
        edid = name
    else:
        edid = _edid(S, _stem(S).replace(' ', '') + ('Collection' if kind == 'scol' else 'Merged'))
    model = '%s\\%s.nif' % (_stem(S), edid)
    data, info = meshmerge.merge(rel, S.GD.read_file, edid)
    stage(model, data)
    for k in [k for k in S._meshes if _norm(k) == _norm(model)]:
        S._meshes.pop(k, None)              # (made again after an Undo: the same name, a new mesh)
    e = {'_from': pcs[0]['bkey'], '_type': 'SCOL' if kind == 'scol' else 'STAT', 'EDID': edid, '_build': kind,
         '_model': model, '_obnd': meshmerge.obnd(info)}
    if kind == 'scol':
        parts = {}
        for p, r in zip(pcs, rel):
            parts.setdefault(p['bkey'], []).append([round(v, 4) for v in r['p'][:3]] + [round(v, 6) for v in r['p'][3:]] + [p['s']])
        e['_parts'] = [[k, v] for k, v in parts.items()]
    else:
        dn = {bytes(S.GD.fields(p['base']).get('DNAM', b'')).hex() for p in pcs}
        e['_dnam'] = dn.pop() if len(dn) == 1 and '' not in dn else '0000b44200000000'
        # (its pieces, so it can be taken apart again: in the edits until Save, and kept per plugin after: takeapart.py)
        kept = {}
        for p, r in zip(pcs, rel):
            kept.setdefault(p['bkey'], []).append([float(v) for v in r['p']] + [p['s']])
        e['_pieces'] = [[k, v] for k, v in kept.items()]
        import takeapart
        takeapart.remember(_stem(S), model, edid, e['_pieces'])
    rkey = S.ED.new_record_key()
    ref = S.ED.new_key()
    changes = {'%' + rkey: e,
               ref: {'base': rkey, 'cell': _cell_for(S, pcs[0], origin), 'p': origin + [0.0, 0.0, 0.0], 's': 1.0}}
    for p in pcs:
        if p['key'].startswith('+'):
            changes[p['key']] = None
        else:
            changes[p['key']] = dict(S._ref_state(p['key']), removed=True)
    label = ('Make a static collection: ' if kind == 'scol' else 'Merge into one mesh: ') + edid
    S.ED.apply(label, changes)
    out = {'record': rkey, 'edid': edid, 'keys': [ref], 'model': model, 'pieces': len(pcs), 'info': info,
           'edits': S.ED.summary()}
    if kind == 'scol':
        out['untested'] = UNTESTED
    return out

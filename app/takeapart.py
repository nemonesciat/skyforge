"""Take apart: a placed static collection (SCOL) or merged mesh (a STAT whose mesh Skyforge baked) replaced by its
pieces again, exactly where they were (each piece's base, position, turn, scale), one Undo.

A SCOL keeps its own parts (ONAM + DATA placements), so any SCOL can be taken apart, also one another tool or mod
made. A merged mesh's pieces aren't in the record (a STAT has nowhere to keep them): madeforms.make keeps them in
the made record's edits ('_pieces': [[base key, [x, y, z, rx, ry, rz, scale]]…] from the merged mesh's origin, as a
SCOL's '_parts') and in a file Skyforge keeps per plugin, home/made/<plugin>.json {"pieces": {model: {...}}} keyed
by the mesh path ('meshes\\<plugin>\\<EDID>.nif', lower case), which survives Save and restarts. A merged mesh made
before that has no list and is said so.

The pieces go where the reference's own place (turn and scale too) puts them: piece = reference x part (three.js's
XYZ order, as the Render Window and meshmerge.py). The record is left in the plugin; when nothing placed uses it any
more the answer says so and the page offers to remove it (another Undo). Its mesh is never deleted."""
import json
import math
import os
import struct
import time

import home
import madeforms
import meshmerge
import tes4

DIR = os.path.join(home.HOME, 'made')        # (per plugin: <stem>.json)


def _model_key(model):
    return madeforms._norm(model)


# ---------- the kept lists ----------

def _file(stem):
    return os.path.join(DIR, '%s.json' % stem)


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(stem, model, edid, pieces):
    """Keep a merged mesh's pieces (at Make) in the plugin's file, so they outlive Save and a restart."""
    os.makedirs(DIR, exist_ok=True)
    path = _file(stem)
    got = _read(path)
    got.setdefault('pieces', {})[_model_key(model)] = {'edid': edid, 'pieces': pieces,
                                                         'made': time.strftime('%Y-%m-%d %H:%M:%S')}
    home.write_json(path, got)


def recall(model, stem=None):
    """A merged mesh's pieces by its mesh path, or None: the plugin's own file first, then any other."""
    want = _model_key(model)
    files = []
    if stem:
        files.append(_file(stem))
    if os.path.isdir(DIR):
        files += sorted(os.path.join(DIR, n) for n in os.listdir(DIR) if n.lower().endswith('.json'))
    for path in files:
        hit = _read(path).get('pieces', {}).get(want)
        if hit and hit.get('pieces'):
            return hit['pieces']
    return None


def _made_models():
    """Every mesh path Skyforge baked (cache/made-meshes.json and what waits in the cache), lower case."""
    out = set()
    for p in madeforms._made():
        low = p.replace('/', '\\').lower()
        at = low.rfind('\\meshes\\')
        if at >= 0:
            out.add(low[at + 1:])
    if os.path.isdir(madeforms.STAGE):
        for root, _d, names in os.walk(madeforms.STAGE):
            for n in names:
                rel = os.path.relpath(os.path.join(root, n), madeforms.STAGE)
                out.add(_model_key(rel))
    return out


# ---------- what a base is made of ----------

def _rotate(ref, part):
    """(x, y, z, rx, ry, rz, s) of a part placed by the reference's (x, y, z, rx, ry, rz) and scale."""
    rp, rs = ref
    x, y, z, rx, ry, rz, s = part
    if not (rp[3] or rp[4] or rp[5]) and rs == 1.0:
        return [rp[0] + x, rp[1] + y, rp[2] + z, rx, ry, rz, s]      # (as made: the parts' own numbers back)
    R, t, sc = meshmerge.compose((meshmerge.euler_matrix(*rp[3:6]), tuple(rp[:3]), rs),
                                 (meshmerge.euler_matrix(rx, ry, rz), (x, y, z), s))
    if not (rp[3] or rp[4] or rx or ry):
        e = (0.0, 0.0, (rp[5] + rz) % (2 * math.pi))                  # (turned only: the turn added, no drift)
    else:
        e = meshmerge.matrix_euler(R)
    return [t[0], t[1], t[2], e[0], e[1], e[2], sc]


def _own_plugin(S, key):
    """True when a record key is the active plugin's own form (saved), not a master's."""
    return bool(S.ACTIVE) and not key.startswith('+') and key.rsplit(':', 1)[0].lower() == S.ACTIVE.lower()


def parts_of(S, bkey):
    """What a base key is made of: (kind 'scol' | 'stat', edid, model, [[piece base key, [x, y, z, rx, ry, rz, s]]…]).
    Raises ValueError in sentences when it can't be taken apart."""
    if bkey.startswith('+R'):
        e = S._new_rec(bkey)
        edid, model = e.get('EDID') or bkey, e.get('_model') or ''
        if e.get('_build') == 'scol':
            return 'scol', edid, model, [[b, [list(pl) for pl in places]] for b, places in e['_parts']]
        if e.get('_build') == 'stat':
            pcs = e.get('_pieces') or recall(model, madeforms._stem(S))
            if not pcs:
                raise ValueError('%s is a merged mesh made before Skyforge kept its pieces: it can\'t be taken apart. '
                                 'Undo back past the merge to get the pieces back.' % edid)
            return 'stat', edid, model, pcs
        raise ValueError('%s isn\'t a static collection or a merged mesh: nothing to take apart.' % edid)
    fid = S.GD.from_key(bkey)
    i, rec = S.GD.forms[fid]
    btype, edid, _n, model = S.GD.describe(fid)
    if rec.tag == 'SCOL':
        fields = list(tes4.iter_subrecords(S.GD.plugins[i].data(rec)))
        out = []
        for raw, places in madeforms.parse_scol(fields):
            g = S.GD.to_global(i, raw)
            if g not in S.GD.forms:
                raise ValueError('%s has a part (%08X) that isn\'t in this load order: not taken apart.' % (edid, raw))
            out.append([S.GD.key(g), [list(pl) for pl in places]])
        if not out:
            raise ValueError('%s is a static collection with no parts: nothing to take apart.' % edid)
        return 'scol', edid, model, out
    if rec.tag == 'STAT' and model:
        pcs = recall(model, madeforms._stem(S))
        if pcs:
            return 'stat', edid, model, pcs
        if _model_key(model) in _made_models():
            raise ValueError('%s is a merged mesh made before Skyforge kept its pieces: it can\'t be taken apart.' % edid)
    raise ValueError('%s isn\'t a static collection or a merged mesh: nothing to take apart.' % (edid or bkey))


def known(S):
    """For the page's menus: mesh paths ('meshes\\…', lower case) that can be taken apart, and made meshes with no
    kept list ('old': merged meshes made before their pieces were kept; a saved collection's own mesh shows here too,
    harmless: the page goes by a SCOL's type, and asks 'old' only of statics)."""
    can, old = set(), set()
    if os.path.isdir(DIR):
        for n in os.listdir(DIR):
            if n.lower().endswith('.json'):
                can.update(_read(os.path.join(DIR, n)).get('pieces', {}))
    for e in S.ED.records.values():
        if e.get('_build') and e.get('_model'):
            m = _model_key(e['_model'])
            if e['_build'] == 'scol' or e.get('_pieces'):
                can.add(m)
            elif m not in can:
                old.add(m)
    old |= _made_models() - can
    return {'models': sorted(can), 'old': sorted(old)}


# ---------- taking it apart (server functions: S is the server module, under its lock) ----------

def _cell_at(S, cell, p):
    """The cell a piece at p goes in: the reference's (outside, the grid cell it lands in)."""
    if cell.startswith('+C'):
        if '|' not in cell:
            return cell
        return '%s|%d,%d' % (cell.split('|')[0], int(p[0] // S.GD.CELL_SIZE), int(p[1] // S.GD.CELL_SIZE))
    c = S.GD.from_key(cell)
    world = S.GD.ext_cells.get(c)
    if world is None:
        if c in S.GD.world_persistent.values():
            world = next(w for w, pc in S.GD.world_persistent.items() if pc == c)
        else:
            return cell
    got = S.GD.grid(world).get((int(p[0] // S.GD.CELL_SIZE), int(p[1] // S.GD.CELL_SIZE)))
    return S.GD.key(got) if got is not None else cell


def _ref_of(S, key):
    """(base key, cell key, place [x, y, z, rx, ry, rz], scale) of a placed reference, the edits laid over."""
    st = S._ref_state(key)
    if st.get('removed'):
        raise ValueError('That one is removed already.')
    if key.startswith('+'):
        return st['base'], st['cell'], [float(v) for v in st['p']], float(st.get('s', 1.0))
    base = st.get('base') or S.GD.key(S._base_of(key))
    cell = S.GD.key(S.GD.ref_cell[S.GD.from_key(key)])
    return base, cell, [float(v) for v in st['p']], float(st.get('s', 1.0))


def placed_count(S, bkey):
    """How many placed references use a base now: the unsaved edits, then the active plugin's own references."""
    n = sum(1 for v in S.ED.new.values() if v.get('base') == bkey)
    if bkey.startswith('+R') or not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        return n
    target = S.GD.from_key(bkey)
    me = S.GD.names.index(S.ACTIVE.lower())
    p = S.GD.plugins[me]
    for rec, _path in p.walk():
        if rec.tag not in ('REFR',) or rec.flags & tes4.DELETED:
            continue
        f = p.fields(rec)
        if 'NAME' not in f or S.GD.to_global(me, struct.unpack_from('<I', f['NAME'])[0]) != target:
            continue
        k = S.GD.key(S.GD.to_global(me, rec.formid))
        st = S.ED.refs.get(k)
        if st and (st.get('removed') or (st.get('base') and st['base'] != bkey)):
            continue
        n += 1
    for k, st in S.ED.refs.items():                 # (a reference of a master's swapped onto it)
        if st.get('base') == bkey and not st.get('removed') and not _own_plugin(S, k):
            n += 1
    return n


def mesh_place(S, model):
    """Where a made mesh is now, in words: in Skyforge's cache until Save, then beside the plugin."""
    rel = _model_key(model)
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        folder = os.path.dirname(S.GD.plugins[S.GD.names.index(S.ACTIVE.lower())].path)
        dst = os.path.join(folder, *rel.split('\\'))
        if os.path.isfile(dst):
            return dst
    return os.path.join(madeforms.STAGE, *rel.split('\\'))


def take_apart(S, body):
    """{keys: [placed references]}: each static collection or merged mesh among them replaced by its pieces, all in
    one Undo. Returns the pieces' keys and, per record nothing placed uses any more, an offer to remove it."""
    keys = [k for k in (body.get('keys') or []) if k]
    if not keys:
        raise ValueError('Select a static collection or a merged mesh first.')
    changes, out_keys, done, errs = {}, [], [], []
    for k in keys:
        try:
            bkey, cell, rp, rs = _ref_of(S, k)
            kind, edid, model, parts = parts_of(S, bkey)
        except (ValueError, KeyError) as e:
            errs.append(str(e).strip("'"))
            continue
        made = []
        for pb, places in parts:
            for pl in places:
                p = _rotate((rp, rs), [float(v) for v in pl])
                nk = S.ED.new_key()
                changes[nk] = {'base': pb, 'cell': _cell_at(S, cell, p),
                               'p': [round(v, 4) for v in p[:3]] + [round(v, 6) for v in p[3:6]],
                               's': round(p[6], 6)}
                made.append(nk)
        changes[k] = None if k.startswith('+') else dict(S._ref_state(k), removed=True)
        out_keys += made
        done.append({'key': k, 'record': bkey, 'edid': edid, 'kind': kind, 'model': model, 'pieces': made})
    if not done:
        raise ValueError(errs[0] if len(errs) == 1 else ' '.join(errs[:3]))
    label = 'Take apart: ' + (done[0]['edid'] if len(done) == 1 else '%d things' % len(done))
    S.ED.apply(label, changes)
    unused = []
    for d in done:
        rk = d['record']
        own = rk.startswith('+R') or _own_plugin(S, rk)
        if not own or any(u['record'] == rk for u in unused) or placed_count(S, rk):
            continue
        unused.append({'record': rk, 'edid': d['edid'], 'kind': d['kind'], 'saved': not rk.startswith('+R'),
                       'mesh': mesh_place(S, d['model']) if d['model'] else ''})
    return {'keys': out_keys, 'done': done, 'unused': unused, 'skipped': errs, 'edits': S.ED.summary()}


def remove_record(S, body):
    """{record}: a made record nothing uses any more taken out of the plugin (one Undo). One made since Save goes
    (and its mesh isn't written); a saved one is marked deleted at the next Save, as the Creation Kit deletes.
    Its mesh file stays where it is."""
    rk = body.get('record') or ''
    if rk.startswith('+R'):
        return S.record_delete({'key': rk})
    if not _own_plugin(S, rk):
        raise ValueError('That record belongs to another plugin: it stays.')
    n = placed_count(S, rk)
    if n:
        raise ValueError('%s is still placed %d time%s: it stays.' % (S.GD.edid(S.GD.from_key(rk)), n, '' if n == 1 else 's'))
    S.ED.apply('Remove %s' % S.GD.edid(S.GD.from_key(rk)), {'%' + rk: dict(S.ED.records.get('%' + rk) or {}, _deleted=True)})
    return {'edits': S.ED.summary()}


def get(S, path, q):
    if path == '/api/takeapart/known':
        return known(S)
    return None


def post(S, path, body):
    fn = {'/api/takeapart': take_apart, '/api/takeapart/remove': remove_record}.get(path)
    if fn is None:
        return None
    try:
        return fn(S, body)
    except ValueError as e:                 # (said in a sentence, nothing changed)
        return {'error': str(e)}

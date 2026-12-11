"""World › Check models (the Creation Kit's World Testing: test models and textures, update model bounds; CK parity,
4 Dec 2026). Over the records the plugin writes (the active file's own and its overrides, and the unsaved new or
changed ones) that have a model: the mesh missing, a texture it names missing, or bounds (OBND) not those of the drawn
mesh. Update bounds sets them from the mesh (one Undo), as the CK's. Bound like the other parts of the server."""
import struct

import assets
import nif
import schema

S = None
BOUND_SLACK = 2              # (units either way before bounds count as wrong: the game's own are rounded out)


def bind(server):
    global S
    S = server


def _model_records():
    """[(key, fid or None, type, model path, edid)] of the plugin's records with a model."""
    out, seen = [], set()
    for k, e in S.ED.records.items():
        key = k[1:]
        if key.startswith('+R'):
            fid = None
            src = S.GD.from_key(e['_from'])
            rtype = e['_type']
        else:
            try:
                src = fid = S.GD.from_key(key)
            except Exception:
                continue
            rtype = S.GD.forms[fid][1].tag if fid in S.GD.forms else None
        if rtype not in schema.MODEL_KINDS:
            continue
        model = None
        v = e.get('MODL')
        if v is not None:
            model = v.get('path', '') if isinstance(v, dict) else v
        if model is None:
            b = S.GD.fields(src).get('MODL')
            model = b.rstrip(b'\0').decode('cp1252', 'replace') if b else ''
        own = fid is None or v is not None          # (a new record, or its model changed here: its bounds are the plugin's)
        out.append((key, fid, rtype, model, e.get('EDID') or S.GD.edid(src), own))
        seen.add(key)
    act = (S.ACTIVE or '').lower()
    if act in S.GD.names:
        ai = S.GD.names.index(act)
        for fid, (i, rec) in S.GD.forms.items():
            if i != ai or rec.tag not in schema.MODEL_KINDS:
                continue
            key = S.GD.key(fid)
            if key in seen:
                continue
            b = S.GD.fields(fid).get('MODL')
            if b:
                # (the plugin's own form, not an override of a master's (only one file has it): its bounds are its own)
                own = fid not in S.GD.versions
                out.append((key, fid, rec.tag, b.rstrip(b'\0').decode('cp1252', 'replace'), S.GD.edid(fid), own))
    return out


def _model_obnd(key, fid):
    e = S.ED.records.get('%' + key) or {}
    if e.get('_obnd'):
        return list(e['_obnd'])
    src = fid if fid is not None else S.GD.from_key(e['_from'])
    b = S.GD.fields(src).get('OBND')
    return list(struct.unpack('<6h', b)) if b and len(b) == 12 else None


def collision_unlike_game(data):
    """Problems with a mesh's Havok collision that none of the game's own meshes has, as sentences.

    Measured 7 Dec 2026 over every mesh in the game's archives (game and DLC): all 8,187 bhkCompressedMeshShape blocks
    have the model's root as their target, those under a collision hung on a side node too (498 meshes). A mod's moss
    boulder that made Skyrim close while loading a cell had its compressed mesh pointing at its side node; rebuilt on a
    game boulder's collision it loaded. That one case proves no cause, so this is a warning, not a verdict."""
    out = []
    try:
        import nifwrite
        nf = nifwrite.read(data)
    except Exception:
        return out
    for b in nf.blocks:
        if b.type != 'bhkCompressedMeshShape':
            continue
        raw = b.f.get('raw')
        if not isinstance(raw, (bytes, bytearray)) or len(raw) < 4:
            continue
        t = struct.unpack_from('<i', raw)[0]
        if t > 0:
            name = nf.blocks[t].f.get('name') if t < len(nf.blocks) and isinstance(nf.blocks[t].f, dict) else None
            out.append('its collision mesh points at %s, not the model\'s root; none of the game\'s 8,187 do, and one '
                       'such mesh made Skyrim close while loading a cell: rebuild its collision on the root'
                       % ('"%s"' % name if name else 'block %d' % t))
            break
    return out


def models_check(q=None):
    """{rows: [{key, edid, type, model, problems: [text], bounds: [6] when they differ}], checked}."""
    rows, n = [], 0
    for key, fid, rtype, model, edid, own in _model_records():
        if not model:
            continue
        n += 1
        path = 'meshes\\' + model.lstrip('\\/')
        problems, fix = [], None
        try:
            data = S.model_bytes(path)
        except (FileNotFoundError, OSError, KeyError):
            rows.append({'key': key, 'edid': edid, 'type': rtype, 'model': model, 'problems': ['the mesh isn\'t there: ' + path]})
            continue
        # (a model imported since Save lives only in Skyforge's own folder: the game can't see it yet (a Play here
        # before Save once had the game load a mesh that wasn't there, 7 Dec 2026); Save copies it beside the plugin)
        try:
            if assets.staged(path) is not None and not S.GD.find_file(path):
                problems.append('only in Skyforge\'s import folder: Save copies it beside the plugin; the game doesn\'t see it before then')
        except Exception:
            pass
        try:
            shapes = nif.mesh_from_nif(data)
        except Exception as ex:                      # (a mesh Skyforge can't read is said, not fatal)
            rows.append({'key': key, 'edid': edid, 'type': rtype, 'model': model, 'problems': ['the mesh can\'t be read (%s)' % ex]})
            continue
        missing = []
        for sh in shapes:
            tex = sh.get('tex')
            for t in ([tex] if isinstance(tex, str) else list(tex or [])[:1]):
                if not t or sh.get('fx'):
                    continue
                tp = t if t.lower().startswith('textures') else 'textures\\' + t
                if tp not in missing and assets.staged(tp) is None:
                    try:
                        if not S.GD.find_file(tp):
                            missing.append(tp)
                    except Exception:
                        missing.append(tp)
        if missing:
            problems.append('texture%s not found: %s' % ('s' if len(missing) > 1 else '', ', '.join(missing[:3]) + (' …' if len(missing) > 3 else '')))
        if own:
            problems += collision_unlike_game(data)
        # (bounds only where the plugin made them: measured over 769 of the game's own, 17% are far from their mesh's
        # on purpose: all zero (ore veins), the whole range, effect meshes' big boxes)
        have = _model_obnd(key, fid) if own and 'effects' not in model.lower() else None
        if have is not None and (not any(have) or have == [-32768, -32768, -32768, 32767, 32767, 32767]):
            have = None
        want = assets.bounds(data) if have is not None else None
        if have is not None and any(abs(a - b) > BOUND_SLACK for a, b in zip(have, want)):
            problems.append('bounds %s, the mesh %s' % (have, want))
            fix = want
        if problems:
            rows.append({'key': key, 'edid': edid, 'type': rtype, 'model': model, 'problems': problems, 'bounds': fix})
    return {'rows': rows, 'checked': n}


def models_bounds(body):
    """Update bounds: the records' OBND from their meshes ({keys}), one Undo."""
    keys = body.get('keys') or []
    found = {r['key']: r for r in models_check()['rows'] if r.get('bounds')}
    changes = {}
    for k in keys:
        r = found.get(k)
        if not r:
            continue
        e = dict(S.ED.records.get('%' + k) or {})
        e['_obnd'] = r['bounds']
        changes['%' + k] = e
    if not changes:
        raise ValueError('Nothing to update: the bounds already match.')
    S.ED.apply('Update bounds (%d)' % len(changes) if len(changes) > 1 else 'Update bounds', changes)
    return {'edits': S.ED.summary(), 'updated': len(changes)}


GET = {'/api/check/models': lambda q: models_check(q)}
POST = {'/api/check/models/bounds': models_bounds}

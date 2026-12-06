"""The server's side of the Face window (web/face.js; right-click a person › Face…): a character's face as the
Creation Kit's Character Gen tab has it, a live head to draw it on, sculpting, and the import kit.

- GET /api/face?key= : the face's values (schema 'face' at NAM9: sliders, presets, skin colour, tint layers; PNAM
  head parts; HCLF hair colour; FTST complexion; NAM7 weight; the sculpt), what may be picked for the race and sex,
  and the head (facegen.preview: each part's shape with no sliders, what each slider end and thinness move).
- POST /api/face/sculpt {key, sculpt | null, label}: the brush's offsets, one Undo ('_sculpt' beside the record's
  changes; facegen.apply_sculpt bakes it at Save).
- POST /api/face/copy {key, from, race}: another character's face (any of the load order, unsaved changes too).
- GET /api/face/preset?key= / POST /api/face/preset {key, preset, race}: a face as a file (JSON) and back.
- POST /api/face/nif {key, data (base64)}: a head mesh made elsewhere, fitted as a sculpt of the face part.
Every change is one Undo, checked by laying it over the record first (as record_edit does).

The sliders' names are the game's own: the RaceSex menu's settings sRSM… (read from CreationKit.exe's settings table,
30 Nov 2026), matched to NAM9's 18 values through the chargen morphs facegen.SLIDERS learnt from the baked heads:
NoseLong = sRSMNoseLength, NoseUp = sRSMNoseHeight, JawDown = sRSMJawHeight, ... ChinMoveDown = sRSMChinLength,
Underbite = sRSMChinForward, EyesForward = sRSMEyeDepth. RaceMenu (.jslot) presets aren't read: no sample of the
format was at hand to learn it from."""
import base64
import json
import math
import struct

import facegen
import schema
import tes4

S = None            # server.py, as it runs
FEMALE = 0x1
# NAM9's sliders in order: (the game's name for it, its setting, the end at -1, the end at +1)
SLIDERS = (('Nose Length', 'sRSMNoseLength', 'short', 'long'), ('Nose Height', 'sRSMNoseHeight', 'down', 'up'),
           ('Jaw Height', 'sRSMJawHeight', 'up', 'down'), ('Jaw Width', 'sRSMJawWidth', 'narrow', 'wide'),
           ('Jaw Forward', 'sRSMJawForward', 'back', 'forward'),
           ('Cheekbone Height', 'sRSMCheekboneHeight', 'down', 'up'),
           ('Cheekbone Width', 'sRSMCheekboneWidth', 'in', 'out'), ('Eye Height', 'sRSMEyeHeight', 'down', 'up'),
           ('Eye Width', 'sRSMEyeWidth', 'in', 'out'), ('Brow Height', 'sRSMBrowHeight', 'down', 'up'),
           ('Brow Width', 'sRSMBrowWidth', 'in', 'out'), ('Brow Forward', 'sRSMBrowForward', 'back', 'forward'),
           ('Mouth Height', 'sRSMMouthHeight', 'down', 'up'), ('Mouth Forward', 'sRSMMouthForward', 'in', 'out'),
           ('Chin Width', 'sRSMChinWidth', 'thin', 'wide'), ('Chin Length', 'sRSMChinLength', 'up', 'down'),
           ('Chin Forward', 'sRSMChinForward', 'overbite', 'underbite'), ('Eye Depth', 'sRSMEyeDepth', 'back', 'forward'))
PRESETS = (('nose', 'Nose Type'), ('eyes', 'Eye Shape'), ('lips', 'Mouth Shape'))
MAX_SCULPT = 50.0           # (units a vertex may move: a head is about 25 across)
MAX_NIF = 32 << 20


def bind(server):
    global S
    S = server


def _base(key):
    """(the record's form ID in the load order (a new one's source), its tag)."""
    fid = S.GD.from_key(S._new_rec(key)['_from']) if key.startswith('+R') else S.GD.from_key(key)
    if fid not in S.GD.forms:
        raise ValueError('%s isn\'t loaded.' % key)
    return fid, S.GD.forms[fid][1].tag


def _fields(key, changes=None):
    """A character's fields as Save would write them (form IDs global), its changes laid over."""
    fid, tag = _base(key)
    if tag != 'NPC_':
        raise ValueError('Only characters (NPC_) have a face to edit.')
    now = S.ED.records.get('%' + key, {}) if changes is None else changes
    fields = S._global_fields(fid)
    if now:
        fields = schema.apply('NPC_', fields, now, lambda k: S._rfid(k) if k else 0, lambda t: t.encode('utf-8') + b'\0')
    return fields


def _source():
    """facegen's source with the unsaved changes: a head part made (Duplicate) or changed since Save draws as it is
    now, not as the game's files have it."""
    def own(fid):
        key = S._rkey(fid)
        e = S.ED.records.get('%' + key)
        if not e or key.startswith('+R') and '_from' not in e:
            return None
        fields = S._record_fields(key)
        if fields is None:
            return None
        tag = e['_type'] if key.startswith('+R') else S.GD.forms[fid][1].tag
        return tag, fields, lambda v: v
    return facegen.Source(S.GD, own)


def _val(plain, path, default=None):
    return next((f['value'] for f in plain if f['path'] == path), default)


def _named(plain, path):
    """A link field as [key, name], or None."""
    f = next((f for f in plain if f['path'] == path), None)
    k = _link(f['value']) if f else None
    return [k, f.get('name') or k] if k else None


def _link(v):
    return v[0] if isinstance(v, list) else v


def _race_lists(race, female):
    """The race's hair colours and complexions for the sex: [[key, name]] each (its head data)."""
    head = _val(S.record_plain(race), 'NAM0') or {}
    mine = head.get('female' if female else 'male') or {}
    return mine.get('hairs') or [], mine.get('faces') or []


def face(q):
    key = q['key']
    fields = _fields(key)
    plain = S.record_plain(key)
    race = _link(_val(plain, 'RNAM'))
    flags = _val(plain, 'ACBS.flags') or 0
    female = bool(flags & FEMALE)
    own = [_link(x) for x in (_val(plain, 'PNAM') or [])]
    out = {'key': key, 'edid': _val(plain, 'EDID') or key, 'name': _val(plain, 'FULL') or _val(plain, 'EDID') or key,
           'race': _val(plain, 'RNAM'), 'female': female, 'weight': _val(plain, 'NAM7.weight'),
           'value': _val(plain, 'NAM9'), 'parts': own, 'hair': _named(plain, 'HCLF'), 'complexion': _named(plain, 'FTST'),
           'sliders': [list(s) for s in SLIDERS], 'presets': [list(p) for p in PRESETS],
           'sculpt': sculpt_now(key)}
    f = dict(fields)
    acbs = f.get('ACBS', b'')
    out['templated'] = bool(f.get('TPLT')) and len(acbs) >= 24 and bool(struct.unpack_from('<H', acbs, 22)[0] & facegen.USE_TRAITS)
    if race:
        out['choices'] = S.race_head_parts(race, female, own)
        out['hairs'], out['faces'] = _race_lists(race, female)
    try:
        out['head'] = facegen.preview(_source(), S._rfid(key), fields, lambda v: v, _plugin(key))
    except (facegen.FaceGenError, FileNotFoundError, struct.error, KeyError, ValueError) as e:
        out['head'], out['head_error'] = None, str(e)
    return out


def _plugin(key):
    fid = S._rfid(key)
    top = fid >> 24
    return S.GD.names[top] if top < len(S.GD.names) else (S.ACTIVE or S.NEW_NAME or 'Skyforge.esp')


# ---------- changes, each one Undo ----------

def _lay(key, set_, label):
    """set_ ({path: value}, '_sculpt' too; None takes a path away) laid over the record's changes, checked, one Undo."""
    now = dict(S.ED.records.get('%' + key, {}))
    for k, v in set_.items():
        if v is None and k.startswith('_'):
            now.pop(k, None)
        else:
            now[k] = v
    _fields(key, now)                       # (refused here if a value can't be written)
    keep = now if (now and set(now) - {'_sculpt'}) or now.get('_sculpt') or key.startswith('+R') else None
    S.ED.apply(label, {'%' + key: keep})
    return {'edits': S.ED.summary()}


def _check_sculpt(sc):
    if sc is None:
        return None
    if not isinstance(sc, dict) or not isinstance(sc.get('part'), str) or not isinstance(sc.get('nv'), int):
        raise ValueError('A sculpt names its face part and its vertex count.')
    idx, d = sc.get('i') or [], sc.get('d') or []
    if len(d) != 3 * len(idx) or len(set(idx)) != len(idx):
        raise ValueError('A sculpt has three numbers for each vertex it moves.')
    for v in idx:
        if not isinstance(v, int) or not 0 <= v < sc['nv']:
            raise ValueError('A sculpt moves a vertex the face part hasn\'t got.')
    for x in d:
        if not isinstance(x, (int, float)) or not math.isfinite(x) or abs(x) > MAX_SCULPT:
            raise ValueError('A sculpt moves a vertex too far.')
    if not idx:
        return None
    return {'part': sc['part'], 'nv': sc['nv'], 'i': list(idx), 'd': [round(float(x), 5) for x in d]}


def _kept_sculpt(key):
    """The sculpting saved with this character's head (facegen.keep_sculpt), or None."""
    import facegen
    if key.startswith('+') or ':' not in key:
        return None
    plugin, fid = key.rsplit(':', 1)
    try:
        return facegen.kept_sculpt(facegen.FACEGEOM % (plugin, int(fid, 16)))
    except ValueError:
        return None


def sculpt_now(key):
    """A character's sculpting as it stands: the unsaved one (None there = cleared), else the one Save kept with the
    head. (The Face window read only the unsaved one: after a Save it opened with no sculpting while the head and the
    Render Window had it: the owner, test44, 5 Dec 2026.)"""
    e = S.ED.records.get('%' + key) or {}
    return e['_sculpt'] if '_sculpt' in e else _kept_sculpt(key)


def sculpt_set(body):
    key = body['key']
    _base(key)
    sc = _check_sculpt(body.get('sculpt'))
    label = body.get('label') or ('Sculpt the face' if sc else 'Clear the sculpting')
    if sc is None and _kept_sculpt(key):
        # (a saved sculpting cleared on purpose: said in the changes, so Save makes the head without it rather than
        # laying the kept copy on again)
        now = dict(S.ED.records.get('%' + key, {}), _sculpt=None)
        _fields(key, now)
        S.ED.apply(label, {'%' + key: now})
        return {'edits': S.ED.summary()}
    return _lay(key, {'_sculpt': sc}, label)


def _face_of(key):
    """A character's face as values: {race, female, value, parts, hair, complexion, weight, sculpt} (keys)."""
    plain = S.record_plain(key)
    v = json.loads(json.dumps(_val(plain, 'NAM9') or {}))
    for row in v.get('layers') or []:
        row.pop('_n', None)                 # (rows of another record: their own TINC bytes aren't this one's)
    return {'race': _link(_val(plain, 'RNAM')), 'female': bool((_val(plain, 'ACBS.flags') or 0) & FEMALE),
            'value': v, 'parts': [_link(x) for x in (_val(plain, 'PNAM') or [])], 'hair': _link(_val(plain, 'HCLF')) or '',
            'complexion': _link(_val(plain, 'FTST')) or '', 'weight': _val(plain, 'NAM7.weight'),
            'sculpt': sculpt_now(key),
            'name': _val(plain, 'FULL') or _val(plain, 'EDID') or key}


def _put_face(key, got, take_race, label):
    """Lay a face (_face_of's shape) on a character: one Undo. Without its race (take_race False, the races or sexes
    differ) only what fits any race goes over: shape, presets, skin, weight; and tint layers and head parts the
    character's race has. {edits, left: [what wasn't taken]}."""
    mine = _face_of(key)
    plain = S.record_plain(key)
    same = got['race'] == mine['race'] and got['female'] == mine['female']
    v = dict(got['value'] or {})
    if v.get('presets') is None and (mine['value'] or {}).get('presets') is not None:
        v['presets'] = {'nose': 0, 'eyes': 0, 'lips': 0}     # (none: no preset morph, as NoseType0 isn't one)
    set_, left = {}, []
    race, female = mine['race'], mine['female']
    if take_race and not same:
        race, female = got['race'], got['female']
        set_['RNAM'] = race
        set_['ACBS.flags'] = ((_val(plain, 'ACBS.flags') or 0) & ~FEMALE) | (FEMALE if female else 0)
        same = True
    if not same:
        ch = S.race_head_parts(race, female, got['parts'] + mine['parts'])
        indexes = {t['index'] for t in ch.get('tints', [])}
        kept = [r for r in v.get('layers') or [] if r.get('index') in indexes]
        if len(kept) < len(v.get('layers') or []):
            left.append('%d tint layers its race hasn\'t got' % (len(v['layers']) - len(kept)))
        v['layers'] = kept
        ok = {c['key'] for rows in ch.get('choices', {}).values() for c in rows}
        parts = [p for p in got['parts'] if p in ok]
        if len(parts) < len(got['parts']):
            left.append('%d head parts not made for its race' % (len(got['parts']) - len(parts)))
        types = {ch['have'].get(p) for p in parts}           # (each type it brings replaces the character's own)
        set_['PNAM'] = [p for p in mine['parts'] if ch['have'].get(p) not in types] + parts
        if got['hair']:
            set_['HCLF'] = got['hair']
        left.append('its complexion' if got['complexion'] else '')
    else:
        set_['PNAM'] = got['parts']
        set_['HCLF'] = got['hair'] or ''
        set_['FTST'] = got['complexion'] or ''
    set_['NAM9'] = v
    if got.get('weight') is not None and mine.get('weight') is not None:
        set_['NAM7.weight'] = got['weight']
    set_['_sculpt'] = _check_sculpt(got.get('sculpt')) if same else None
    out = _lay(key, set_, label)
    out['left'] = [x for x in left if x]
    return out


def copy(body):
    key, frm = body['key'], body['from']
    if frm == key:
        raise ValueError('That is the same character.')
    if _base(frm)[1] != 'NPC_':
        raise ValueError('Pick a character (NPC_) to copy the face of.')
    got = _face_of(frm)
    return _put_face(key, got, bool(body.get('race')), 'Copy %s\'s face' % got['name'])


# ---------- a face as a file ----------

def _ref(k):
    if not k:
        return None
    try:
        fid = S._rfid(k)
    except (KeyError, ValueError):
        return {'key': k}
    return {'key': k, 'edid': S.GD.edid(fid) if fid in S.GD.forms else ''}


def preset_get(q):
    got = _face_of(q['key'])
    return {'skyforge': 'face', 'version': 1, 'name': got['name'], 'race': _ref(got['race']), 'female': got['female'],
            'face': got['value'], 'weight': got['weight'], 'parts': [_ref(p) for p in got['parts']],
            'hair': _ref(got['hair']), 'complexion': _ref(got['complexion']), 'sculpt': got['sculpt']}


def _find(ref, want):
    """A preset's link back to a record key: its key when that record is loaded and of the kind, else by editor ID."""
    if not ref:
        return ''
    k = ref.get('key') if isinstance(ref, dict) else str(ref)
    try:
        fid = S.GD.from_key(k) if k and not k.startswith('+R') else None
    except (KeyError, ValueError):
        fid = None
    if fid in S.GD.forms and S.GD.forms[fid][1].tag == want:
        return k
    edid = (ref.get('edid') or '').lower() if isinstance(ref, dict) else ''
    if edid:
        for e, f, t in S._types()[1]:
            if e == edid and t == want:
                return S.GD.key(f)
    return None


def preset_set(body):
    p = body.get('preset')
    if not isinstance(p, dict) or p.get('skyforge') != 'face':
        raise ValueError('That isn\'t a Skyforge face file.')
    missing = []

    def find(ref, want, what):
        got = _find(ref, want)
        if got is None:
            missing.append('%s %s' % (what, (ref or {}).get('edid') or (ref or {}).get('key')))
        return got or ''
    face_v = p.get('face') or {}
    for name in ('sliders', 'layers'):
        if not isinstance(face_v.get(name, []), list):
            raise ValueError('The face file\'s %s aren\'t a list.' % name)
    got = {'race': find(p.get('race'), 'RACE', 'race'), 'female': bool(p.get('female')), 'value': face_v,
           'parts': [x for x in (find(r, 'HDPT', 'head part') for r in p.get('parts') or []) if x],
           'hair': find(p.get('hair'), 'CLFM', 'hair colour') if p.get('hair') else '',
           'complexion': find(p.get('complexion'), 'TXST', 'complexion') if p.get('complexion') else '',
           'weight': p.get('weight'), 'sculpt': p.get('sculpt')}
    if not got['race']:
        got['race'] = _face_of(body['key'])['race']
    out = _put_face(body['key'], got, bool(body.get('race')), 'Face from %s' % (p.get('name') or 'a face file'))
    out['left'] = out.get('left', []) + ['not loaded: ' + ', '.join(missing)] if missing else out.get('left', [])
    return out


def from_nif(body):
    key = body['key']
    data = base64.b64decode(body.get('data') or '')
    if not data or len(data) > MAX_NIF:
        raise ValueError('That file is empty or too big for a head mesh.')
    now = dict(S.ED.records.get('%' + key, {}))
    now.pop('_sculpt', None)
    fields = _fields(key, now)
    sc = facegen.sculpt_from_head(_source(), S._rfid(key), fields, lambda v: v, data, _plugin(key))
    sc = _check_sculpt(sc)
    out = _lay(key, {'_sculpt': sc}, 'Face from ' + (body.get('name') or 'a head mesh'))
    out['moved'] = len(sc['i']) if sc else 0
    return out


# ---------- Character › Update NPC Body Tint Colors (the Creation Kit's; CK parity, 4 Dec 2026) ----------
# A character's body tint (QNAM, three floats) as the game's own have it: the race's skin-tone layer (TINP 6) for the
# sex, its colour x amount + grey 126/255 x (1 - amount). Measured over the load order: 2,928 of the 2,934 characters
# with a skin-tone layer agree (the 2,687 at amount 100 exactly the layer's colour). Characters without one keep theirs.
GREY = 126 / 255


def _skin_index(race, female, memo):
    if (race, female) not in memo:
        head = _val(S.record_plain(race), 'NAM0') or {}
        tints = (head.get('female' if female else 'male') or {}).get('tints') or []
        memo[(race, female)] = next((t['index'] for t in tints if t.get('kind') == 6), None)
    return memo[(race, female)]


def body_tint_of(fields, memo):
    """(the QNAM it should have as 3 floats, the one it has) or None when there's no skin-tone layer."""
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    if 'RNAM' not in f or 'ACBS' not in f:
        return None
    race = S.GD.key(struct.unpack('<I', f['RNAM'])[0])
    female = bool(struct.unpack_from('<I', f['ACBS'], 0)[0] & FEMALE)
    skin = _skin_index(race, female, memo)
    if skin is None:
        return None
    lay = next((x for x in schema._face_decode(fields)['layers'] if x['index'] == skin), None)
    if not lay:
        return None
    v = max(0, min(100, lay['value'])) / 100
    want = [c / 255 * v + GREY * (1 - v) for c in schema._unhex(lay['color'])]
    q = f.get('QNAM')
    have = list(struct.unpack_from('<3f', q)) if q and len(q) >= 12 else None
    return want, have


def body_tints(body):
    """The plugin's characters (its own and its overrides, and the unsaved new or changed ones) given the body tint
    their face's skin layer makes: one Undo. {changed, checked}."""
    keys = set()
    for k, e in S.ED.records.items():
        try:
            if _base(k[1:])[1] == 'NPC_':
                keys.add(k[1:])
        except (ValueError, KeyError):
            pass
    act = (S.ACTIVE or '').lower()
    if act in S.GD.names:
        ai = S.GD.names.index(act)
        keys |= {S.GD.key(f) for f, (i, rec) in S.GD.forms.items() if i == ai and rec.tag == 'NPC_'}
    memo, changes, checked = {}, {}, 0
    for key in sorted(keys):
        got = body_tint_of(_fields(key), memo)
        if not got:
            continue
        checked += 1
        want, have = got
        if have is None or max(abs(a - b) for a, b in zip(want, have)) > 0.002:
            e = dict(S.ED.records.get('%' + key) or {})
            e['_qnam'] = [round(x, 6) for x in want]
            changes['%' + key] = e
    if changes:
        S.ED.apply('Update body tint colours (%d)' % len(changes) if len(changes) > 1 else 'Update body tint colour', changes)
    return {'edits': S.ED.summary(), 'changed': len(changes), 'checked': checked}


GET = {'/api/face': face, '/api/face/preset': preset_get}
POST = {'/api/face/bodytint': body_tints, '/api/face/sculpt': sculpt_set, '/api/face/copy': copy, '/api/face/preset': preset_set, '/api/face/nif': from_nif}

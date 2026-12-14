"""Scripts on records and references (VMAD), Auto-fill, and fragments: quest stages, responses, perks, packages, scenes.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import copy
import json
import os
import time

import fragments
import schema
import scripts
import vmad

S = None            # (server.py)


def bind(server):
    global S
    S = server
    scripts.ARCHIVED = archived_sources


_ARCH = {}


def archived_sources():
    """{script name lower: (archive, path)} for every script source (.psc) packed in the load order's archives, the
    last archive in load order winning; made once a load. Mods often pack their sources beside their compiled scripts
    (Source\\Scripts or Scripts\\Source inside the BSA)."""
    g = getattr(S, 'GD', None) if S else None
    if g is None:
        return {}
    k = id(g)
    if k in _ARCH:
        return _ARCH[k]
    # (any folder: a tester's mod keeps its sources in "another folder" of its BSA; the standard two win over the rest,
    # and a later archive over an earlier one)
    out, std = {}, {}
    for a in g.archives():
        for rel in a.files:
            if not rel.endswith('.psc'):
                continue
            name = rel.rsplit('\\', 1)[-1][:-4]
            here = rel.startswith('source\\scripts\\') or rel.startswith('scripts\\source\\')
            if here or not std.get(name):
                out[name] = (a, rel)
                std[name] = std.get(name) or here
    _ARCH.clear()
    _ARCH[k] = out
    return out


# ---------- scripts attached to records and references (vmad.py) ----------
SCRIPTABLE = {'ACTI', 'ALCH', 'AMMO', 'ARMO', 'BOOK', 'CONT', 'DOOR', 'FLOR', 'FURN', 'INGR', 'KEYM', 'LIGH', 'MGEF',
              'MISC', 'NPC_', 'SCRL', 'SLGM', 'TREE', 'WEAP', 'MSTT', 'APPA'}


def _vmad_of(fields, rtype=None):
    b = next((b for t, b in fields if t == 'VMAD'), None)
    if b is None:
        return {'version': 5, 'objfmt': 2, 'scripts': []}
    return vmad.decode(b, lambda v: S._rkey(v) if v >> 24 == S.NEW_TOP or v in S.GD.forms or (v >> 24) < len(S.GD.plugins) else '',
                       S._rec_name, rtype)


def vmad_get(key):
    """The scripts on a record or a reference, with the unsaved edits laid over. editable: False (with why) for
    what can't be changed here."""
    out = {'key': key, 'editable': True}
    if key.startswith('+R'):
        e = S._new_rec(key)
        got = e.get('VMAD') or S._vmad_of(S._global_fields(S.GD.from_key(e['_from'])), e['_type'])
        if e['_type'] not in S.SCRIPTABLE:
            out.update(editable=False, why='%s records don\'t take scripts here.' % e['_type'])
    elif key.startswith('+'):
        e = S.new_entry(key)
        if e is None:
            raise KeyError(key)
        got = e.get('vmad') or {'version': 5, 'objfmt': 2, 'scripts': []}
    else:
        fid = S.GD.from_key(key)
        rec = S.GD.forms[fid][1]
        if rec.tag in ('REFR', 'ACHR'):
            st = S.ED.refs.get(key)
            got = st['vmad'] if st and 'vmad' in st else S._vmad_of(S._global_fields(fid))
        else:
            ch = S.ED.records.get('%' + key, {})
            got = ch['VMAD'] if 'VMAD' in ch else S._vmad_of(S._global_fields(fid), rec.tag)
            if rec.tag == 'INFO':
                out.update(editable=False, blocks=False, why='A response\'s script is its fragments: change them in the '
                           'Papyrus card above (When the line starts / When the line ends).')
            elif rec.tag not in S.SCRIPTABLE or not schema.editable(rec.tag):
                out.update(editable=False, why='%s records\' scripts can\'t be changed here yet.' % rec.tag)
            if rec.tag not in S.SCRIPTABLE:
                out['blocks'] = False       # (Blocks can't go on it: no button for it on the card)
    if got is None:
        got = {'version': 5, 'objfmt': 2, 'scripts': []}
        out.update(editable=False, why='Its scripts carry quest or dialogue fragments: they can\'t be changed here yet.')
    out['vmad'] = got
    return out


def quest_variables(key):
    """Source-backed suggestions only. Missing sources must not erase existing CIS2 names."""
    tag = S._new_rec(key)['_type'] if key.startswith('+R') else S.GD.forms[S.GD.from_key(key)][1].tag
    if tag != 'QUST':
        return {'error': 'Choose a quest record first.'}
    rows, missing, seen = [], [], set()
    for attached in vmad_get(key)['vmad']['scripts']:
        name = attached['name']
        while name and name.lower() not in seen and name.lower() != 'quest':
            seen.add(name.lower())
            try:
                text = scripts.read(name)['text']
            except (scripts.ScriptError, OSError):
                missing.append(name)
                break
            rows.extend(dict(row, script=name) for row in scripts.condition_variables(text))
            parent = scripts.EXTENDS.search(text)
            name = parent.group(1) if parent else None
    return dict(variables=rows, missing=missing)


def vmad_set(body):
    """The scripts on a record or a reference ({key, vmad: vmad.py's shape}): one Undo."""
    key, v = body['key'], body['vmad']
    label = body.get('label') or 'Change scripts'
    for k in vmad.keys_in(v):
        if k.startswith('+') and not k.startswith('+R'):
            raise ValueError('A thing placed since the last Save has no form ID yet: Save, then point a script at it.')
    if not S.vmad_get(key)['editable']:
        raise ValueError(S.vmad_get(key).get('why') or 'Its scripts can\'t be changed here.')
    vmad.encode(v, lambda k: S._rfid(k) if k else 0)          # (checked now, not at Save)
    for s in v['scripts']:
        if not scripts.NAME.match(s['name']):
            raise ValueError('%s isn\'t a script name.' % s['name'])
    if key.startswith('+R') or (not key.startswith('+') and S.GD.forms[S.GD.from_key(key)][1].tag not in ('REFR', 'ACHR')):
        return S.record_edit({'key': key, 'set': {'VMAD': v}, 'label': label})
    for k in vmad.keys_in(v):
        if not k.startswith('+R'):
            f = S.GD.from_key(k)
            if not (f in S.GD.forms or (f & 0xFFFFFF) < 0x800):
                raise ValueError('%s isn\'t loaded.' % k)
    if key.startswith('+'):
        S.ED.apply(label, {key: dict(S.new_entry(key), vmad=v)})
    else:
        S.ED.apply(label, {key: dict(S._ref_state(key), vmad=v)})
    return {'edits': S.ED.summary(), 'vmad': S.vmad_get(key)['vmad']}


# ---------- Auto-fill (the CK's Properties › Auto-Fill All): a property named like a record's editor ID gets it ----------
# Papyrus types to the record types a property of that type holds (a script type of one's own, extending one of
# these, isn't known here: then any record but a placed thing). ObjectReference / Actor take placed things.
PAPYRUS_TYPES = {
    'actor': ('ACHR',), 'objectreference': ('REFR', 'ACHR'), 'actorbase': ('NPC_',), 'quest': ('QUST',),
    'globalvariable': ('GLOB',), 'keyword': ('KYWD',), 'locationreftype': ('LCRT',), 'formlist': ('FLST',),
    'miscobject': ('MISC',), 'weapon': ('WEAP',), 'armor': ('ARMO',), 'ammo': ('AMMO',), 'spell': ('SPEL',),
    'faction': ('FACT',), 'message': ('MESG',), 'book': ('BOOK',), 'key': ('KEYM',), 'potion': ('ALCH',),
    'ingredient': ('INGR',), 'location': ('LCTN',), 'sound': ('SNDR',), 'static': ('STAT',), 'activator': ('ACTI',),
    'container': ('CONT',), 'door': ('DOOR',), 'light': ('LIGH',), 'outfit': ('OTFT',), 'leveleditem': ('LVLI',),
    'leveledactor': ('LVLN',), 'leveledspell': ('LVSP',), 'package': ('PACK',), 'scene': ('SCEN',),
    'topic': ('DIAL',), 'topicinfo': ('INFO',), 'encounterzone': ('ECZN',), 'imagespacemodifier': ('IMAD',),
    'perk': ('PERK',), 'race': ('RACE',), 'class': ('CLAS',), 'shout': ('SHOU',), 'wordofpower': ('WOOP',),
    'visualeffect': ('RFCT',), 'effectshader': ('EFSH',), 'explosion': ('EXPL',), 'projectile': ('PROJ',),
    'hazard': ('HAZD',), 'magiceffect': ('MGEF',), 'enchantment': ('ENCH',), 'scroll': ('SCRL',),
    'soulgem': ('SLGM',), 'furniture': ('FURN',), 'flora': ('FLOR',), 'idle': ('IDLE',), 'musictype': ('MUSC',),
    'worldspace': ('WRLD',), 'cell': ('CELL',), 'camerashot': ('CAMS',), 'impactdataset': ('IPDS',),
    'shaderparticlegeometry': ('SPGD',), 'textureset': ('TXST',), 'voicetype': ('VTYP',),
    'weather': ('WTHR',), 'headpart': ('HDPT',), 'art': ('ARTO',), 'colorform': ('CLFM',), 'constructibleobject': ('COBJ',),
    'apparatus': ('APPA',), 'associationtype': ('ASTP',), 'combatstyle': ('CSTY',), 'equipslot': ('EQUP',),
    'tree': ('TREE',), 'talkingactivator': ('TACT',), 'form': None,
}


def _fits_papyrus(of, rtype):
    """A record of this type can stand in a property declared as `of` (a type of one's own: anything not placed)."""
    want = S.PAPYRUS_TYPES.get(of.lower(), ())
    return want is None or (rtype in want if want else rtype not in ('REFR', 'ACHR'))
_EDID_ALL = {}


def _edid_all():
    """{editor ID lower case: [form IDs]} of every form loaded, placed things too (made once a load)."""
    if S._EDID_ALL.get('gd') is not S.GD:
        idx = {}
        for fid in S.GD.forms:
            e = S.GD.edid(fid)
            if e:
                idx.setdefault(e.lower(), []).append(fid)
        S._EDID_ALL.clear()
        S._EDID_ALL.update(gd=S.GD, idx=idx)
    return S._EDID_ALL['idx']


def script_autofill(body):
    """{key}: every Object property of the scripts on it that isn't set, filled with the record (or placed thing)
    whose editor ID is the property's name and whose kind its type takes, as the CK's Auto-Fill All: one Undo.
    {filled: [names], left: [names with no match], edits, vmad}."""
    key = body['key']
    got = S.vmad_get(key)
    if not got['editable']:
        raise ValueError(got.get('why') or 'Its scripts can\'t be changed here.')
    v = json.loads(json.dumps(got['vmad']))
    idx = S._edid_all()
    mine = {(e.get('EDID') or '').lower(): k[1:] for k, e in S.ED.records.items() if '_from' in e and e.get('EDID')}
    filled, left = [], []
    for s in v['scripts']:
        have = {p['name'].lower() for p in s['props']}
        for d in scripts.properties(s['name']):
            if d['type'] != 1 or d['name'].lower() in have:
                continue
            low = d['name'].lower()
            pick = mine[low] if low in mine and S._fits_papyrus(d['of'], S._rec_type(mine[low])) else None
            for fid in idx.get(low, ()):
                if pick:
                    break
                if S._fits_papyrus(d['of'], S.GD.forms[fid][1].tag):
                    pick = S.GD.key(fid)
            if pick:
                s['props'].append({'name': d['name'], 'type': 1, 'status': 1, 'value': [pick, S._label(pick), -1]})
                filled.append(d['name'])
            else:
                left.append(d['name'])
    if not filled:
        return {'filled': [], 'left': left, 'edits': S.ED.summary(), 'vmad': got['vmad']}
    r = S.vmad_set({'key': key, 'vmad': v, 'label': 'Auto-fill %d propert%s' % (len(filled), 'y' if len(filled) == 1 else 'ies')})
    return dict(r, filled=filled, left=left)


# ---------- quest stage fragments (fragments.py): the CK's QF_ script, compiled, and the quest's VMAD ----------
def _quest_shape(key):
    """(the quest's scripts as they are now, with fragments; its editor ID; its form ID's low part or None)."""
    if key.startswith('+R'):
        e = S._new_rec(key)
        if e['_type'] != 'QUST':
            raise ValueError('That isn\'t a quest.')
        shape = e.get('VMAD') or S._vmad_of(S._global_fields(S.GD.from_key(e['_from'])), 'QUST')
        return shape, e['EDID'], None
    fid = S.GD.from_key(key)
    if S.GD.forms[fid][1].tag != 'QUST':
        raise ValueError('That isn\'t a quest.')
    ch = S.ED.records.get('%' + key, {})
    shape = ch['VMAD'] if 'VMAD' in ch else S._vmad_of(S._global_fields(fid), 'QUST')
    if shape is None:
        raise ValueError('This quest\'s script data can\'t be read.')
    return shape, S.GD.edid(fid), fid & 0xFFFFFF


def no_source_why(name):
    """Why a fragment script's code can't be shown: no source (.psc) for it anywhere Skyforge looks. Says where its
    compiled script (.pex) is when it has one: mods often ship only that, packed in their archive (a tester's Rigmor
    dialogue, 8 Dec 2026, was told to unpack the game's sources, which hold no mod's scripts)."""
    where = None
    try:
        where = S.GD.find_file('scripts/%s.pex' % name)
    except Exception:
        pass
    sep = chr(92)
    if where:
        place = 'in ' + where if where not in ('loose', 'your mod') else 'loose in Data' + sep + 'Scripts'
        return ("%s has no source here, only its compiled script (%s). Mods often ship scripts that way: without the "
                "source (%s.psc in Data%sSource%sScripts) Skyforge can't show or change its code. Ask the mod's author "
                "for it, or make one from the .pex with a Papyrus decompiler." % (name, place, name, sep, sep))
    return ("%s has no source here and no compiled script either: what was written in it can't be shown. Writing "
            "code here makes a new %s." % (name, name))


def quest_fragments(key):
    """A quest's stage fragments: its fragment script's name, and per fragment its stage, log entry, function and
    code (read from the script's source; '' when there's no source here)."""
    shape, edid, low = S._quest_shape(key)
    q = shape.get('quest') or {}
    name = q.get('file') or fragments.script_name(edid, low)
    try:
        parsed = fragments.parse(scripts.read(name)['text'])
        have = True
    except scripts.ScriptError:
        parsed, have = {'fragments': {}}, False
    return {'script': name, 'source': have, 'why': '' if have else no_source_why(name), 'fragments': [
        {'stage': f['stage'], 'log': f['log'], 'function': f['function'],
         'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} for f in q.get('fragments', [])]}


def _info_shape(key):
    """(a response's scripts as they are now, with its fragments; its form ID's low part or None)."""
    if key.startswith('+R'):
        e = S._new_rec(key)
        if e['_type'] != 'INFO':
            raise ValueError('That isn\'t a response.')
        shape = e.get('VMAD') or S._vmad_of(S._global_fields(S.GD.from_key(e['_from'])), 'INFO')
        if not e.get('VMAD') and e.get('_only') is not None and 'VMAD' not in e['_only']:
            shape = {'version': 5, 'objfmt': 2, 'scripts': []}      # (made from a template: its scripts not taken)
        return shape, None
    fid = S.GD.from_key(key)
    if S.GD.forms[fid][1].tag != 'INFO':
        raise ValueError('That isn\'t a response.')
    ch = S.ED.records.get('%' + key, {})
    shape = ch['VMAD'] if 'VMAD' in ch else S._vmad_of(S._global_fields(fid), 'INFO')
    if shape is None:
        raise ValueError('This response\'s script data can\'t be read.')
    return shape, fid & 0xFFFFFF


def _info_script_name(key, shape, low):
    i = shape.get('info') or {}
    if i.get('file'):
        return i['file']
    if low is not None:
        return 'TIF__%08X' % low
    # (an unsaved new response has no form ID yet: a name of its own that won't come round again)
    return 'TIF__SF%08X' % (int(time.time() * 1000) & 0xFFFFFFFF)


def info_fragments(key):
    """A response's Begin and End fragments: {script, begin: {function, code} | None, end, missing (no source)}."""
    shape, low = S._info_shape(key)
    name = S._info_script_name(key, shape, low)
    i = shape.get('info') or {}
    try:
        parsed = fragments.parse(scripts.read(name)['text'])
        missing = False
    except scripts.ScriptError:
        parsed, missing = {'fragments': {}}, bool(i.get('begin') or i.get('end'))
    out = {'script': name, 'missing': missing, 'why': no_source_why(name) if missing else ''}
    for w in ('begin', 'end'):
        f = i.get(w)
        out[w] = {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} if f else None
    return out


def info_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A response's Begin or End fragment ({key, which, code}; no code takes it away): its TIF__ script written the
    CK's way, saved and compiled; only when it compiles does the response change (one Undo)."""
    key, which, code = body['key'], body['which'], body.get('code', '')
    if which not in ('begin', 'end'):
        raise ValueError('Begin or end?')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, low = S._info_shape(key)
    shape = copy.deepcopy(shape)
    name = S._info_script_name(key, shape, low)
    i = shape.setdefault('info', {'extra': 2, 'flags': 0, 'file': name})
    try:
        old = fragments.parse(scripts.read(name)['text'])
    except scripts.ScriptError:
        if i.get('begin') or i.get('end'):
            raise ValueError('%s\'s source isn\'t here: unpack the game\'s sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 0, 'tail': ''}
    nxt = old.get('next', 0)
    if code.strip():
        if not i.get(which):
            i[which] = {'unknown': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
    else:
        i.pop(which, None)
    codes = {}
    for w in ('begin', 'end'):
        if i.get(w):
            fn = i[w]['function']
            codes[fn] = code if w == which else (old['fragments'].get(fn) or {}).get('code', '')
    text = fragments.build_info(name, codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    i['file'] = name
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not (i.get('begin') or i.get('end')):
        shape.pop('info', None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = S.record_edit({'key': key, 'set': {'VMAD': shape}, 'label': 'Response fragment'})
    return dict(out, ok=True, errors=got['errors'], script=name)


def quest_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """One stage's log entry's fragment ({key, stage, log, code}; no code takes it away): the quest's fragment
    script written the CK's way (its aliases' properties, every fragment), saved and compiled; only when it
    compiles does the quest's VMAD change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    key, stage, log, code = body['key'], int(body['stage']), int(body.get('log', 0)), body.get('code', '')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))   # (before writing anything)
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, edid, low = S._quest_shape(key)
    shape = copy.deepcopy(shape)
    q = shape.setdefault('quest', {'extra': 2, 'file': '', 'fragments': [], 'aliases': []})
    name = q.get('file') or fragments.script_name(edid, low)
    read_from = name
    if key.startswith('+R') and name.lower() != fragments.script_name(edid).lower():
        # (a copy of another quest still names that quest's script: it gets one of its own, so the other's stays)
        name = fragments.script_name(edid)
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for f in q['fragments']:
            f['script'] = name
    try:
        old = fragments.parse(scripts.read(read_from)['text'])
    except scripts.ScriptError:
        if q['fragments']:
            raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                             'sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 1, 'tail': ''}
    nxt = old.get('next', 1)
    frags = [dict(f) for f in q['fragments']]
    mine = next((f for f in frags if f['stage'] == stage and f['log'] == log), None)
    if code.strip():
        if mine is None:
            fn = 'Fragment_%d' % nxt
            nxt += 1
            mine = {'stage': stage, 'unknown': 0, 'log': log, 'flag': 1, 'script': name, 'function': fn}
            frags.append(mine)
    elif mine is not None:
        frags.remove(mine)
        mine = None
    codes = {}
    for f in frags:
        codes[f['function']] = code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
    aliases = next((p['value'] for p in S.record_plain(key) if p['kind'] == 'aliases'), [])
    text = fragments.build(name, [(a['name'], a['location']) for a in aliases], codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    q['file'], q['fragments'] = name, frags
    entry = next((s for s in shape['scripts'] if s['name'].lower() == name.lower()), None)
    if entry is None:
        entry = {'name': name, 'status': 0, 'props': []}
        shape['scripts'].insert(0, entry)
    own = [fragments.alias_property(a['name']).lower() for a in aliases]
    entry['props'] = [p for p in entry['props'] if not p['name'].lower().startswith('alias_') or p['name'].lower() in own]
    for a in aliases:
        pn = fragments.alias_property(a['name'])
        p = next((p for p in entry['props'] if p['name'].lower() == pn.lower()), None)
        val = [key, '', int(a['id'])]
        if p is None:
            entry['props'].append({'name': pn, 'type': 1, 'status': 1, 'value': val})
        else:
            p['value'] = val
    out = S.record_edit({'key': key, 'set': {'VMAD': shape}, 'label': 'Stage %d fragment' % stage})
    return dict(out, ok=True, errors=got['errors'], script=name)


# ---------- perk fragments (fragments.build_perk): an Activate entry point's script, the CK's PRKF_ one ----------
ACTIVATE_CHOICE = 9                         # (schema.PERK_FUNCTIONS: the entry point function that runs a fragment)


def _perk_shape(key):
    """(the perk's scripts as they are now, with its fragments; its effects as rows to send back; its editor ID; its
    form ID's low part or None)."""
    if key.startswith('+R'):
        e = S._new_rec(key)
        if e['_type'] != 'PERK':
            raise ValueError('That isn\'t a perk.')
        shape, edid, low = e.get('VMAD') or S._vmad_of(S._global_fields(S.GD.from_key(e['_from'])), 'PERK'), e['EDID'], None
    else:
        fid = S.GD.from_key(key)
        if S.GD.forms[fid][1].tag != 'PERK':
            raise ValueError('That isn\'t a perk.')
        ch = S.ED.records.get('%' + key, {})
        shape = ch['VMAD'] if 'VMAD' in ch else S._vmad_of(S._global_fields(fid), 'PERK')
        edid, low = S.GD.edid(fid), fid & 0xFFFFFF
    if shape is None:
        raise ValueError('This perk\'s script data can\'t be read.')
    k = lambda v: v[0] if isinstance(v, list) else v
    rows = [dict(r, **{w: k(r[w]) for w in ('quest', 'ability', 'form') if w in r})
            for p in S.record_plain(key) if p['kind'] == 'perkfx' for r in p['value']]
    return shape, rows, edid, low


def perk_fragments(key):
    """A perk's Activate fragments: {script, missing (no source here), effects: [{n (the effect's place), fragment,
    function, code}]} for each effect that adds an activate choice."""
    shape, rows, edid, low = S._perk_shape(key)
    k = shape.get('perk') or {}
    name = k.get('file') or fragments.perk_script_name(edid, low)
    try:
        parsed, missing = fragments.parse(scripts.read(name)['text']), False
    except scripts.ScriptError:
        parsed, missing = {'fragments': {}}, bool(k.get('fragments'))
    by = {f['index']: f for f in k.get('fragments', [])}
    out = []
    for n, r in enumerate(rows):
        if r.get('type') == 2 and r.get('function') == S.ACTIVATE_CHOICE:
            f = by.get(r.get('fragment')) if 'fragment' in r else None
            out.append({'n': n, 'fragment': r.get('fragment'), 'function': f['function'] if f else None,
                        'code': (parsed['fragments'].get(f['function']) or {}).get('code', '') if f else ''})
    return {'script': name, 'missing': missing, 'why': no_source_why(name) if missing else '', 'effects': out}


def perk_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """An Activate effect's fragment ({key, n: the effect's place, code}; no code takes it away): the perk's PRKF_
    script written the CK's way, saved and compiled; only when it compiles do the perk's VMAD and the effect's
    fragment index (EPF3) change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    key, n, code = body['key'], int(body['n']), body.get('code', '')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, rows, edid, low = S._perk_shape(key)
    shape = copy.deepcopy(shape)
    if not (0 <= n < len(rows)) or rows[n].get('type') != 2 or rows[n].get('function') != S.ACTIVATE_CHOICE:
        raise ValueError('Only an entry point that adds an activate choice runs a fragment.')
    k = shape.setdefault('perk', {'extra': 2, 'file': '', 'fragments': []})
    name = k.get('file') or fragments.perk_script_name(edid, low)
    read_from = name
    if key.startswith('+R') and name.lower() != fragments.perk_script_name(edid).lower():
        name = fragments.perk_script_name(edid)     # (a copy gets a script of its own, so the other perk's stays)
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for f in k['fragments']:
            f['script'] = name
    try:
        old = fragments.parse(scripts.read(read_from)['text'])
    except scripts.ScriptError:
        if k['fragments']:
            raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                             'sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 0, 'tail': ''}
    nxt = old.get('next', 0)
    frags = [dict(f) for f in k['fragments']]
    row = rows[n]
    mine = next((f for f in frags if 'fragment' in row and f['index'] == row['fragment']), None)
    if code.strip():
        if mine is None:
            used = {f['index'] for f in frags} | {r['fragment'] for r in rows if 'fragment' in r and r is not row}
            idx = row['fragment'] if 'fragment' in row and row['fragment'] not in used else max(used, default=-1) + 1
            mine = {'index': idx, 'unknown': 0, 'unknown2': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
            frags.append(mine)
            row['fragment'] = idx
            row.setdefault('flags', 0)
    elif mine is not None:
        frags.remove(mine)
        mine = None
    codes = {f['function']: code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
             for f in frags}
    text = fragments.build_perk(name, codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    k['file'], k['fragments'] = name, frags
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not frags:
        shape.pop('perk', None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = S.record_edit({'key': key, 'set': {'VMAD': shape, 'PRKE': rows}, 'label': 'Perk fragment'})
    return dict(out, ok=True, errors=got['errors'], script=name)


# ---------- package and scene fragments (fragments.build_package / build_scene): the CK's PF_ and SF_ scripts ----------
# A package's On Begin / On End / On Change fragments sit in its VMAD as a response's do (vmad 'info', flags 1 / 2 / 4);
# a scene's Begin / End, then its phases' start (1) and end (2) ones by phase number (vmad 'scene'). Skyrim's scene
# actions have none. As the quest's: ready() first, the script rebuilt and compiled, only then the record (one Undo).
FRAG_KINDS = {'PACK': ('package', 'info', fragments.package_script_name, fragments.build_package),
              'SCEN': ('scene', 'scene', fragments.scene_script_name, fragments.build_scene)}


def _frag_shape(key, rtype):
    """(the record's scripts as they are now, the edits laid over, with its fragments; its editor ID; its form ID's
    low part or None for a new record)."""
    if key.startswith('+R'):
        e = S._new_rec(key)
        src, t, edid, low = S.GD.from_key(e['_from']), e['_type'], e.get('EDID') or '', None
    else:
        src = S.GD.from_key(key)
        t, e, edid, low = S.GD.forms[src][1].tag, S.ED.records.get('%' + key, {}), S.GD.edid(src) or '', src & 0xFFFFFF
    if t != rtype:
        raise ValueError('That isn\'t a%s %s.' % ('n' if rtype == 'PACK' else '', S.FRAG_KINDS[rtype][0]))
    fields = S._global_fields(src)
    if e:
        fields = schema.apply(t, fields, e, lambda k: S._rfid(k) if k else 0, lambda s: s.encode('utf-8') + b'\0')
    shape = S._vmad_of(fields, rtype)
    if shape is None:
        raise ValueError('This %s\'s script data can\'t be read.' % S.FRAG_KINDS[rtype][0])
    return shape, edid, low


def _frag_name(key, rtype, shape, edid, low):
    """(the fragment script's name, the one to read the old source from): a Duplicate'd record's copy still names
    the other record's script, so it gets one of its own (the other's stays as it was)."""
    _w, part, named, _b = S.FRAG_KINDS[rtype]
    have = (shape.get(part) or {}).get('file')
    name = have or named(edid, low)
    if key.startswith('+R') and name.lower() != named(edid).lower():
        return named(edid), name
    return name, name


def _frag_entries(rtype, block):
    """The fragments a scripts block names: [(slot, entry)], slot 'begin' / 'end' / 'change' or ('phase', n, flags)."""
    out = [(w, block[w]) for w in ('begin', 'end', 'change') if block.get(w)]
    if rtype == 'SCEN':
        out += [(('phase', ph['phase'], ph['flags']), ph) for ph in block.get('phases', [])]
    return out


def _frag_read(name, folder=None):
    """(the fragment script's source parsed, missing: no source here). folder: where a test saves its scripts."""
    mine = os.path.join(folder, name + '.psc') if folder else None
    if mine and os.path.isfile(mine):
        return fragments.parse(open(mine, encoding='cp1252', errors='replace').read()), False
    try:
        return fragments.parse(scripts.read(name)['text']), False
    except scripts.ScriptError:
        return {'fragments': {}, 'next': 0, 'tail': ''}, True


def package_fragments(key, folder=None):
    """A package's fragments: {script, missing (no source here), begin / end / change: {function, code} | None}."""
    shape, edid, low = S._frag_shape(key, 'PACK')
    name, read_from = S._frag_name(key, 'PACK', shape, edid, low)
    i = shape.get('info') or {}
    parsed, missing = S._frag_read(read_from, folder)
    out = {'script': name, 'missing': missing and bool(S._frag_entries('PACK', i))}
    out['why'] = no_source_why(name) if out['missing'] else ''
    for w in ('begin', 'end', 'change'):
        f = i.get(w)
        out[w] = {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} if f else None
    return out


def scene_fragments(key, folder=None):
    """A scene's fragments: {script, missing, begin / end: {function, code} | None, phases: [{name, start, end}] one a
    phase (start / end: {function, code} | None), other: how many name a phase the scene hasn't got (kept)}."""
    shape, edid, low = S._frag_shape(key, 'SCEN')
    name, read_from = S._frag_name(key, 'SCEN', shape, edid, low)
    sc = shape.get('scene') or {}
    parsed, missing = S._frag_read(read_from, folder)
    code = lambda f: {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')}
    phases = next((p['value']['phases'] for p in S.record_plain(key) if p['kind'] == 'scene'), [])
    out = {'script': name, 'missing': missing and bool(S._frag_entries('SCEN', sc)), 'why': '',
           'begin': code(sc['begin']) if sc.get('begin') else None, 'end': code(sc['end']) if sc.get('end') else None,
           'phases': [{'name': ph.get('name', ''), 'start': None, 'end': None} for ph in phases], 'other': 0}
    if out['missing']:
        out['why'] = no_source_why(name)
    for ph in sc.get('phases', []):
        w = {1: 'start', 2: 'end'}.get(ph['flags'])
        if w and ph['phase'] < len(out['phases']):
            out['phases'][ph['phase']][w] = code(ph)
        else:
            out['other'] += 1
    return out


def _frag_set(key, rtype, slot, code, label, folder, extra_imports, out_dir):
    """One fragment of a package or scene changed (no code: taken away): the record's fragment script rebuilt the
    CK's way with every other fragment's code and its own properties and functions kept, saved and compiled; only
    when it compiles does the record's VMAD change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    imports = ([folder] if folder else []) + list(extra_imports)
    try:
        scripts.ready(extra_imports=imports)                # (before writing anything)
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    _what, part, _named, build = S.FRAG_KINDS[rtype]
    shape, edid, low = S._frag_shape(key, rtype)
    shape = copy.deepcopy(shape)
    name, read_from = S._frag_name(key, rtype, shape, edid, low)
    block = shape.setdefault(part, {'extra': 2, 'flags': 0, 'file': name})
    if rtype == 'SCEN':
        block.setdefault('phases', [])
    if name != read_from:
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for _s, f in S._frag_entries(rtype, block):
            f['script'] = name
    old, missing = S._frag_read(read_from, folder)
    if missing and S._frag_entries(rtype, block):
        raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                         'sources first (Scripts panel).' % read_from)
    nxt = old.get('next', 0)
    mine = next((f for s, f in S._frag_entries(rtype, block) if s == slot), None)
    if code.strip():
        if mine is None:
            mine = {'unknown': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
            if isinstance(slot, tuple):
                mine.update(flags=slot[2], phase=slot[1], unknown=0, unknown2=0, unknown3=1)
                block['phases'].append(mine)
            else:
                block[slot] = mine
    elif mine is not None:
        if isinstance(slot, tuple):
            block['phases'] = [f for f in block['phases'] if f is not mine]
        else:
            block.pop(slot)
        mine = None
    codes = {f['function']: code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
             for _s, f in S._frag_entries(rtype, block)}
    text = build(name, codes, nxt, old.get('tail', ''), old)
    at = os.path.join(folder or scripts.where()['source'], name + '.psc')
    was = open(at, 'rb').read() if os.path.isfile(at) else None
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=imports, out_dir=out_dir)
    if not got['ok']:
        # (the source goes back as it was, so the fragment that didn't compile isn't carried into the next change)
        if was is None:
            os.remove(at)
        else:
            with open(at, 'wb') as f:
                f.write(was)
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    block['file'] = name
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not S._frag_entries(rtype, block):
        shape.pop(part, None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = S.record_edit({'key': key, 'set': {'VMAD': shape}, 'label': label})
    return dict(out, ok=True, errors=got['errors'], script=name)


def package_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A package's On Begin / On End / On Change fragment ({key, which: begin | end | change, code})."""
    which = body.get('which')
    if which not in ('begin', 'end', 'change'):
        raise ValueError('Begin, end or change?')
    words = {'begin': 'On Begin', 'end': 'On End', 'change': 'On Change'}[which]
    return S._frag_set(body['key'], 'PACK', which, body.get('code', ''), 'Package %s fragment' % words, folder,
                     extra_imports, out_dir)


def scene_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A scene's Begin / End fragment ({key, which: begin | end, code}) or a phase's ({key, which: start | end,
    phase: its place, from 0, code})."""
    key, which = body['key'], body.get('which')
    if body.get('phase') is not None:
        n = int(body['phase'])
        phases = next((p['value']['phases'] for p in S.record_plain(key) if p['kind'] == 'scene'), [])
        if not 0 <= n < min(len(phases), 256):
            raise ValueError('The scene hasn\'t got that phase.')
        if which not in ('start', 'end'):
            raise ValueError('Start or end?')
        slot, label = ('phase', n, 1 if which == 'start' else 2), 'Phase %d %s fragment' % (n + 1, which)
    else:
        if which not in ('begin', 'end'):
            raise ValueError('Begin or end?')
        slot, label = which, 'Scene %s fragment' % which
    return S._frag_set(key, 'SCEN', slot, body.get('code', ''), label, folder, extra_imports, out_dir)


def _scene_follow(key, sets):
    """A scene's phases changed in the Record panel ({phases: rows}, each row's _at where it stood before): its phase
    fragments go with them (a taken-out phase's go), in the same Undo. Rows without _at (another caller) are matched
    by _n, where they stood in the record as the game has it; a new phase has neither."""
    v = sets.get('HNAM')
    if not isinstance(v, dict) or not isinstance(v.get('phases'), list):
        return
    v = sets['HNAM'] = dict(v, phases=[dict(r) for r in v['phases']])
    ats = [r.pop('_at', None) for r in v['phases']]
    if 'VMAD' in sets:
        return
    shape, _e, _l = S._frag_shape(key, 'SCEN')
    if not (shape.get('scene') or {}).get('phases'):
        return
    if any(a is not None for a in ats):
        moved = {a: k for k, a in enumerate(ats) if isinstance(a, int)}
    else:
        now = next((p['value']['phases'] for p in S.record_plain(key) if p['kind'] == 'scene'), [])
        was = {r.get('_n'): k for k, r in enumerate(now) if r.get('_n') is not None}
        moved = {was[r['_n']]: k for k, r in enumerate(v['phases']) if r.get('_n') in was}
    sets['VMAD'] = vmad.scene_phases_moved(shape, moved)


def script_post(path, body):
    """Save a script's source, compile it (saving first when the text comes with it), or unpack the game's sources."""
    if path == '/api/scripts/unpack':
        return dict(scripts.unpack(), status=scripts.status())
    name = body.get('name', '')
    out = {}
    if 'text' in body:
        out['saved'] = scripts.save(name, body['text'])
    if path == '/api/script/compile':
        out.update(scripts.compile(name))
    return out

"""A placed reference's properties, as the Creation Kit's Reference window edits them: owner, lock, enable parent,
linked references, activate parents, location ref types, encounter zone, persistence and initially disabled, count,
health, charge, level modifier, a light's radius and fade, map marker data, ignored by sandbox.

A reference's edit state (edits.py ED.refs / ED.new) holds 'props': {name: value} for the ones changed; a name
missing keeps what the record has. decode() reads them from a record's fields (form IDs as keys), encode() writes
one back over the copied fields (espwrite Writer._set_props), keeping bytes no value covers (padding the game's
files carry, a lock's tail, XLIG's fifth float).

Layouts measured over the whole load order's 930,645 placed references (28 Nov 2026; xEdit's names):
  XOWN 4 (FACT 6,180 or NPC_ 2,789), XRNK 4 (int; only with a faction: 4 in the game)
  XLOC 20: level u8 (1/0 Novice, 25, 50, 75, 100, 255 requires key), 3 pad, key u32, flags u8 (0x04 leveled), 3 pad,
           8 zero bytes; on DOOR (901) and CONT (682) only
  XESP 8: parent u32, flags u8 (1 opposite, 2 pop in), 3 pad (often junk: kept)
  XLKR 8: keyword u32, reference u32 (14 old ones are 4: the reference alone); several a reference (3,619 have more)
  XAPD 1: flags (1 parent activate only); XAPR 8: reference u32, delay f32, one a parent (617 have more)
  XLRT 4: a location ref type (LCRT; never more than one in the game)
  XEZN 4, XCNT 4 (int, ammunition only), XCHG 4 f32 (none in the game), XHLP 4 f32 health (none in the game; XHTW
  is head-tracking weight, one STAT), XLCM 4 (int 0-3: easy, medium, hard, very hard; mostly actors)
  XRDS 4 f32 radius; XLIG 16 or 20: FOV offset, fade offset, end distance cap, shadow depth bias f32 (+4 kept)
  map markers (base Skyrim.esm:000010): XMRK 0, FNAM 1 (1 visible, 2 can travel to, 4 show all hidden), FULL text,
  TNAM 2 (type u8 + 1 pad): types below, checked against the game's 493 markers' names
  XIS2 0: ignored by sandbox (IDLM, FURN mostly)
The game's references keep no single field order (the CK writes them as their extra data comes), so a field a
reference lacked goes where xEdit's order has it."""
import base64
import struct

PERSISTENT = 0x400
DISABLED = 0x800
# The Reference window's other flags: the record header's bits, which depend on the base's kind (xEdit's
# wbDefinitionsTES5 REFR table, dev-4.1.6, and its ACHR list; checked against the bits the game's own 930k placements
# carry, 3 Dec 2026: e.g. bit 9 on 19,817 statics, 15 on 16,102, lights' 8/9/16/17, doors' 8). Persistent and
# Initially disabled have their own boxes; 0x20 deleted and 0x40000 compressed are never the user's.
_LOD = (16, 'Is Full LOD', 'Its full model is drawn at any distance in its world (not LOD)')
_WATER = (28, 'Reflected by auto water', 'Water set to reflect what\'s near shows it')
_SETTLE = (29, 'Don\'t Havok Settle', 'Starts where it lies, not settled by the game\'s physics as the cell loads')
_RESPAWN = (30, 'No respawn', 'Taken or killed, it doesn\'t come back when the cell resets')
_MULTI = (31, 'Multibound', 'Part of a multibound (drawn with its group)')
_NAV = [(26, 'Navmesh filter', 'Navmesh made round it: filter (Collision Geometry)'),
        (27, 'Navmesh bounding box', 'Navmesh made round its bounding box (Collision Geometry)'),
        (30, 'Navmesh ground', 'Navmesh made on top of it, as ground')]
_HIDE = (9, 'Hidden from local map', 'Not drawn on the local map')
_ACQ = (25, 'No AI acquire', 'People won\'t pick it up or take it')
FLAG_LISTS = {
    'ACTI': [_HIDE, _LOD] + _NAV + [_WATER, _SETTLE, _MULTI],
    'other': [_LOD, _WATER, _SETTLE, _RESPAWN, _MULTI],
    'item': [_LOD, _ACQ, _WATER, _SETTLE, _RESPAWN, _MULTI],
    'CONT': [_LOD, _ACQ] + _NAV + [_WATER, _SETTLE, _MULTI],
    'DOOR': [(6, 'Hidden from local map', 'Not drawn on the local map'),
             (8, 'Inaccessible', 'Shown as a door that can\'t be used (no way through on the map)'), _LOD, _WATER, _SETTLE,
             _RESPAWN, _MULTI],
    'LIGH': [(8, 'Doesn\'t light water', ''), (9, 'Casts shadows', 'A shadow-casting light (the game allows only a few at once)'),
             (16, 'Never fades', 'Stays lit at any distance'), (17, 'Doesn\'t light landscape', ''), _ACQ, _WATER, _SETTLE,
             _RESPAWN, _MULTI],
    'MSTT': [(9, 'Motion blur', '')] + [_LOD] + _NAV + [_WATER, _SETTLE, _MULTI],
    'SCOL': [(15, 'Visible when distant', 'Drawn from far away (in its world\'s LOD)'), _LOD] + _NAV + [_WATER, _SETTLE, _MULTI],
    'STAT': [_HIDE, (13, 'Sky marker', 'Marks where the sky is drawn from'), (15, 'Visible when distant',
             'Drawn from far away (in its world\'s LOD)'), _LOD] + _NAV + [_WATER, _SETTLE, _MULTI],
    'TREE': [_HIDE, (15, 'Visible when distant', 'Drawn from far away (in its world\'s LOD)'), _LOD, _WATER, _SETTLE,
             _RESPAWN, _MULTI],
    'ACHR': [(9, 'Starts dead', 'Placed dead'), (15, 'Visible when distant', ''), _ACQ, _SETTLE],
}
FLAG_KIND = {'ACTI': 'ACTI', 'CONT': 'CONT', 'DOOR': 'DOOR', 'LIGH': 'LIGH', 'MSTT': 'MSTT', 'SCOL': 'SCOL', 'STAT': 'STAT',
             'TREE': 'TREE', 'NPC_': 'ACHR'}
for _t in ('ADDN', 'ARTO', 'ASPC', 'FLOR', 'FURN', 'IDLM', 'SOUN', 'TACT', 'TXST'):
    FLAG_KIND[_t] = 'other'
for _t in ('ALCH', 'AMMO', 'APPA', 'ARMO', 'BOOK', 'INGR', 'KEYM', 'MISC', 'SCRL', 'SLGM', 'WEAP'):
    FLAG_KIND[_t] = 'item'
NOT_MINE = 0x20 | 0x400 | 0x800 | 0x40000       # (deleted, persistent, disabled, compressed: never through 'rflags')


def flag_list(base_type):
    """[(bit, name, tip)] the Reference window shows for a placed thing whose base is of this type."""
    return sorted(FLAG_LISTS.get(FLAG_KIND.get(base_type, ''), []))
MAP_MARKER = 'Skyrim.esm:000010'

LOCK_LEVELS = [(1, 'Novice'), (25, 'Apprentice'), (50, 'Adept'), (75, 'Expert'), (100, 'Master'), (255, 'Requires key')]
LEVEL_MODS = ['Easy', 'Medium', 'Hard', 'Very hard']
MARKER_FLAGS = {1: 'Visible', 2: 'Can travel to', 4: 'Show all hidden'}
MARKER_TYPES = ['None', 'City', 'Town', 'Settlement', 'Cave', 'Camp', 'Fort', 'Nordic ruin', 'Dwemer ruin', 'Shipwreck',
                'Grove', 'Landmark', 'Dragon lair', 'Farm', 'Wood mill', 'Mine', 'Imperial camp', 'Stormcloak camp',
                'Doomstone', 'Wheat mill', 'Smelter', 'Stable', 'Imperial tower', 'Clearing', 'Pass', 'Altar', 'Rock',
                'Lighthouse', 'Orc stronghold', 'Giant camp', 'Shack', 'Nordic tower', 'Nordic dwelling', 'Docks',
                'Shrine', 'Riften castle', 'Riften capital', 'Windhelm castle', 'Windhelm capital', 'Whiterun castle',
                'Whiterun capital', 'Solitude castle', 'Solitude capital', 'Markarth castle', 'Markarth capital',
                'Winterhold castle', 'Winterhold capital', 'Morthal castle', 'Morthal capital', 'Falkreath castle',
                'Falkreath capital', 'Dawnstar castle', 'Dawnstar capital', 'Temple of Miraak', 'Raven Rock',
                'Beast stone', 'Tel Mithryn', 'To Skyrim', 'To Solstheim']

# (xEdit's order of a placed reference's fields)
ORDER = ['EDID', 'VMAD', 'NAME', 'XMBO', 'XPRM', 'XPOD', 'XPTL', 'XRMR', 'LNAM', 'INAM', 'XLRM', 'XMBP', 'XRGD',
         'XRGB', 'XRDS', 'XEMI', 'XLIG', 'XALP', 'XTEL', 'XTNM', 'XWCN', 'XWCS', 'XWCU', 'XCVL', 'XCZR', 'XCZA', 'XCZC',
         'XSCL', 'XSPC', 'XAPD', 'XAPR', 'XLIB', 'XLCM', 'XLCN', 'XTRI', 'XLOC', 'XEZN', 'XNDP', 'XLRT', 'XIS2', 'XLRL',
         'XOWN', 'XRNK', 'XCNT', 'XCHG', 'XLKR', 'XESP', 'XATR', 'XPPA', 'XPRD', 'PDTO', 'XPWR', 'XLTW', 'XMRK', 'FNAM',
         'FULL', 'TNAM', 'XACT', 'XHTW', 'XFVC', 'ONAM', 'XHLP', 'XDCR', 'XLOD', 'XOCP', 'XHOR', 'XMRC', 'XIBS', 'XHLT',
         'XRFG', 'XWEM', 'XSAD', 'XMBR', 'DATA']
RANK = {t: n for n, t in enumerate(ORDER)}

# name: the fields it is written in (record flags for persistent / disabled)
TAGS = {
    'owner': ('XOWN', 'XRNK'), 'lock': ('XLOC',), 'parent': ('XESP',), 'linked': ('XLKR',),
    'activate': ('XAPD', 'XAPR'), 'loctypes': ('XLRT',), 'zone': ('XEZN',), 'count': ('XCNT',), 'health': ('XHLP',),
    'charge': ('XCHG',), 'levelmod': ('XLCM',), 'radius': ('XRDS',), 'light': ('XLIG',),
    'marker': ('XMRK', 'FNAM', 'FULL', 'TNAM'), 'sandbox': ('XIS2',), 'persistent': (), 'disabled': (),
    'opendefault': ('ONAM',), 'rflags': (),
    # (CK parity, 4 Dec 2026: the Reference window's Emittance (a light or region whose light it gives off), its
    # Multibound (the multibound reference it belongs to) and Attach Ref)
    'emittance': ('XEMI',), 'multibound': ('XMBR',), 'attach': ('XATR',),
    # (the CK's Patrol Data: idle time, idle animation, topics. Measured over the game's 4,583: always XPRD XPPA INAM,
    # 64 with old script data (SCHR, SCTX) kept as it is, then PDTO a topic; INAM nowhere else on those references)
    'patrol': ('XPRD', 'XPPA', 'INAM', 'SCHR', 'SCDA', 'SCTX', 'QNAM', 'SCRO', 'PDTO'),
    # (the Reference window's Editor ID: what scripts' properties, the console and other tools find it by)
    'edid': ('EDID',),
    # (a character's saved ragdoll pose: XRGD as it is, base64; ragdoll.py reads and writes it)
    'ragdoll': ('XRGD',),
}
NAMES = list(TAGS)
# what each takes, for checking what the page sends: the record types a key must be
KINDS = {'owner': ('FACT', 'NPC_'), 'lock': ('KEYM',), 'linked.keyword': ('KYWD',), 'loctypes': ('LCRT',),
         'zone': ('ECZN',), 'emittance': ('LIGH', 'REGN'), 'patrol.idle': ('IDLE',), 'patrol.topic': ('DIAL',)}


def _u32(b, o=0):
    return struct.unpack_from('<I', b, o)[0]


def _f(b, o=0):
    return round(struct.unpack_from('<f', b, o)[0], 4)


def decode(subs, key_of, flags, text_of=None):
    """{name: value} for every property, from a reference's fields [(tag, bytes)] (key_of: a form ID as written
    there -> its key, or None), record flags and text_of(bytes) -> a FULL's text (localized or not)."""
    f = {}
    for t, b in subs:
        f.setdefault(t, []).append(b)
    one = lambda t: f[t][0] if t in f else None
    k = lambda v: key_of(v) if v else None
    out = {'persistent': bool(flags & PERSISTENT), 'disabled': bool(flags & DISABLED), 'rflags': flags & ~NOT_MINE}
    own = one('XOWN')
    rank = one('XRNK')
    out['owner'] = {'owner': k(_u32(own)), 'rank': struct.unpack('<i', rank[:4])[0] if rank and len(rank) >= 4 else None} \
        if own and len(own) >= 4 else None
    lk = one('XLOC')
    out['lock'] = {'level': lk[0], 'key': k(_u32(lk, 4)), 'leveled': bool(lk[8] & 4)} if lk and len(lk) >= 9 else None
    es = one('XESP')
    out['parent'] = {'ref': k(_u32(es)), 'opposite': bool(es[4] & 1), 'popin': bool(es[4] & 2)} \
        if es and len(es) >= 5 else None
    out['linked'] = []
    for b in f.get('XLKR', []):
        if len(b) >= 8:
            out['linked'].append({'keyword': k(_u32(b)), 'ref': k(_u32(b, 4))})
        elif len(b) >= 4:
            out['linked'].append({'keyword': None, 'ref': k(_u32(b))})
    apd = one('XAPD')
    refs = [{'ref': k(_u32(b)), 'delay': _f(b, 4)} for b in f.get('XAPR', []) if len(b) >= 8]
    out['activate'] = {'parent_only': bool(apd and apd[0] & 1), 'refs': refs} if refs or apd else None
    out['loctypes'] = [k(_u32(b, o)) for b in f.get('XLRT', []) for o in range(0, len(b) - 3, 4)]
    ez = one('XEZN')
    out['zone'] = k(_u32(ez)) if ez and len(ez) >= 4 else None
    pr = one('XPRD')
    if pr and len(pr) >= 4:
        idle = one('INAM')
        topics = []
        for b in f.get('PDTO', []):
            if len(b) >= 8:
                kind = _u32(b)
                topics.append({'type': kind, 'topic': k(_u32(b, 4)) if kind == 0 else None,
                               'subtype': b[4:8].rstrip(b'\0').decode('cp1252', 'replace') if kind == 1 else ''})
        out['patrol'] = {'time': struct.unpack_from('<f', pr)[0], 'idle': k(_u32(idle)) if idle and len(idle) >= 4 else None, 'topics': topics}
    else:
        out['patrol'] = None
    for name, tag in (('emittance', 'XEMI'), ('multibound', 'XMBR'), ('attach', 'XATR')):
        b = one(tag)
        out[name] = k(_u32(b)) if b and len(b) >= 4 else None
    for name, tag, fl in (('count', 'XCNT', False), ('health', 'XHLP', True), ('charge', 'XCHG', True),
                          ('levelmod', 'XLCM', False), ('radius', 'XRDS', True)):
        b = one(tag)
        out[name] = (_f(b) if fl else struct.unpack('<i', b[:4])[0]) if b and len(b) >= 4 else None
    lg = one('XLIG')
    out['light'] = dict(zip(('fov', 'fade', 'cap', 'bias'), [_f(lg, o) for o in (0, 4, 8, 12)])) \
        if lg and len(lg) >= 16 else None
    if 'XMRK' in f:
        fn, tn, full = one('FNAM'), one('TNAM'), one('FULL')
        name = (text_of(full) if text_of else full.rstrip(b'\0').decode('cp1252', 'replace')) if full else ''
        out['marker'] = {'flags': fn[0] if fn else 0, 'type': tn[0] if tn else 0, 'name': name}
    else:
        out['marker'] = None
    ed = one('EDID')
    out['edid'] = ed.split(b'\0', 1)[0].decode('ascii', 'replace') if ed else None
    rg = one('XRGD')
    out['ragdoll'] = base64.b64encode(rg).decode('ascii') if rg else None
    out['sandbox'] = 'XIS2' in f
    out['opendefault'] = 'ONAM' in f            # (a door's Open by default: an empty ONAM)
    return out


def keys_in(props):
    """Every key a reference's changed properties point at."""
    out = []
    if not props:
        return out
    for name in ('owner', 'lock', 'parent'):
        v = props.get(name)
        if v:
            out.append(v.get('owner') if name == 'owner' else v.get('key') if name == 'lock' else v.get('ref'))
    for x in props.get('linked') or []:
        out += [x.get('keyword'), x.get('ref')]
    for x in (props.get('activate') or {}).get('refs', []):
        out.append(x.get('ref'))
    out += props.get('loctypes') or []
    out += [props.get('zone'), props.get('emittance'), props.get('multibound'), props.get('attach')]
    pt = props.get('patrol') or {}
    out += [pt.get('idle')] + [x.get('topic') for x in pt.get('topics') or []]
    return [x for x in out if x]


def refs_in(props):
    """The keys among keys_in that are placed references (the rest are records)."""
    if not props:
        return []
    out = [(props.get('parent') or {}).get('ref')]
    out += [x.get('ref') for x in props.get('linked') or []]
    out += [x.get('ref') for x in (props.get('activate') or {}).get('refs', [])]
    out += [props.get('multibound'), props.get('attach')]
    return [x for x in out if x]


def encode(name, v, old, fid, text):
    """The fields [(tag, bytes)] for property name with value v; old: {tag: [bytes]} the reference had (bytes no
    value covers are kept from them); fid(key) -> form ID as the plugin writes it; text(str) -> zstring bytes."""
    if v is None or v is False or v == [] or name in ('persistent', 'disabled', 'rflags'):
        return []
    first = lambda t: (old.get(t) or [None])[0]
    if name == 'owner':
        if not v.get('owner'):
            return []
        out = [('XOWN', struct.pack('<I', fid(v['owner'])))]
        if v.get('rank') is not None:
            out.append(('XRNK', struct.pack('<i', int(v['rank']))))
        return out
    if name == 'lock':
        b = bytearray(first('XLOC') or bytes(20))
        b[0] = int(v.get('level', 1)) & 0xFF
        struct.pack_into('<I', b, 4, fid(v['key']) if v.get('key') else 0)
        b[8] = (b[8] | 4) if v.get('leveled') else (b[8] & ~4)
        return [('XLOC', bytes(b))]
    if name == 'parent':
        if not v.get('ref'):
            return []
        b = bytearray(first('XESP') or bytes(8))
        struct.pack_into('<I', b, 0, fid(v['ref']))
        b[4] = (1 if v.get('opposite') else 0) | (2 if v.get('popin') else 0) | (b[4] & ~3)
        return [('XESP', bytes(b))]
    if name == 'linked':
        return [('XLKR', struct.pack('<II', fid(x['keyword']) if x.get('keyword') else 0, fid(x['ref'])))
                for x in v if x.get('ref')]
    if name == 'activate':
        refs = [x for x in v.get('refs', []) if x.get('ref')]
        if not refs:
            return []
        return [('XAPD', bytes([1 if v.get('parent_only') else 0]))] + \
            [('XAPR', struct.pack('<If', fid(x['ref']), float(x.get('delay') or 0))) for x in refs]
    if name == 'loctypes':
        return [('XLRT', b''.join(struct.pack('<I', fid(x)) for x in v if x))]
    if name == 'zone':
        return [('XEZN', struct.pack('<I', fid(v)))]
    if name == 'patrol':
        out = [('XPRD', struct.pack('<f', float(v.get('time') or 0))), ('XPPA', b''),
               ('INAM', struct.pack('<I', fid(v['idle']) if v.get('idle') else 0))]
        for t in ('SCHR', 'SCDA', 'SCTX', 'QNAM', 'SCRO'):       # (old script data, kept)
            out += [(t, b) for b in old.get(t, [])]
        for x in v.get('topics') or []:
            if int(x.get('type') or 0) == 1:
                out.append(('PDTO', struct.pack('<I', 1) + str(x.get('subtype') or '').encode('cp1252', 'replace')[:4].ljust(4, b'\0')))
            else:
                out.append(('PDTO', struct.pack('<II', 0, fid(x['topic']) if x.get('topic') else 0)))
        return out
    if name in ('emittance', 'multibound', 'attach'):
        return [(TAGS[name][0], struct.pack('<I', fid(v)))]
    if name in ('count', 'levelmod'):
        return [(TAGS[name][0], struct.pack('<i', int(v)))]
    if name in ('health', 'charge', 'radius'):
        return [(TAGS[name][0], struct.pack('<f', float(v)))]
    if name == 'light':
        b = bytearray(first('XLIG') or bytes(16))
        struct.pack_into('<4f', b, 0, *[float(v.get(x) or 0) for x in ('fov', 'fade', 'cap', 'bias')])
        return [('XLIG', bytes(b))]
    if name == 'marker':
        # (a part not given keeps the reference's own: flags alone leave its name and type as they were)
        tn = bytearray(first('TNAM') or bytes(2))
        if 'type' in v:
            tn[0] = int(v['type'] or 0) & 0xFF
        fl = int(v['flags'] or 0) & 0xFF if 'flags' in v else (first('FNAM') or b'\0')[0]
        out = [('XMRK', b''), ('FNAM', bytes([fl]))]
        if 'name' not in v:
            out += [('FULL', b) for b in old.get('FULL', [])[:1]]
        elif v['name']:
            out.append(('FULL', text(v['name'])))
        return out + [('TNAM', bytes(tn))]
    if name == 'edid':
        return [('EDID', str(v).encode('ascii') + b'\0')]
    if name == 'ragdoll':
        return [('XRGD', base64.b64decode(v))]
    if name == 'sandbox':
        return [('XIS2', b'')]
    if name == 'opendefault':
        return [('ONAM', b'')]
    raise ValueError(name)


def apply(fields, props, fid, text):
    """A reference's fields [(tag, bytes)] with its changed properties laid over: each one's old fields go, its new
    ones go where xEdit's order puts them (the place the old ones had, when there were)."""
    if not props:
        return fields
    for name in NAMES:
        if name not in props or not TAGS[name]:
            continue
        tags = TAGS[name]
        old = {}
        for t, b in fields:
            if t in tags:
                old.setdefault(t, []).append(b)
        new = encode(name, props[name], old, fid, text)
        at = next((n for n, (t, _b) in enumerate(fields) if t in tags), None)
        fields = [(t, b) for t, b in fields if t not in tags]
        if not new:
            continue
        if at is None or at > len(fields):
            r = RANK[tags[0]]
            at = next((n for n, (t, _b) in enumerate(fields) if RANK.get(t, -1) > r), len(fields))
        fields[at:at] = new
    return fields


def record_flags(flags, props):
    """The record flags with persistent / initially disabled as the properties say (when changed)."""
    if not props:
        return flags
    for name, bit in (('persistent', PERSISTENT), ('disabled', DISABLED)):
        if name in props:
            flags = (flags | bit) if props[name] else (flags & ~bit)
    if props.get('rflags') is not None:
        flags = (flags & NOT_MINE) | (int(props['rflags']) & ~NOT_MINE)
    return flags

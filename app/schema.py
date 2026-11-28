"""Record types in plain fields: what each field holds, for showing and editing in the Record panel, and where its
form IDs are, for copying a record into a plugin (fidmap).

Layouts after UESP's Skyrim Mod File Format pages and xEdit's record definitions (names and layouts only), checked
against every record of these types in Skyrim.esm, Update.esm, the DLC and Creation Club (each field and size seen).

A field's `fids` (for fidmap): None (no form IDs), a tuple of byte offsets, 'array' (every 4 bytes), 'lstring',
'vmad', 'mods' (alternate textures), 'ctda' (a condition).
A field's `show`: [(name, struct format, offset, label, kind)] where kind is int | float | fid | text | lstring |
enum:{...} | flags:{...}; or a list type ('list') for repeated fields (LVLO, CNTO, KWDA)."""
import struct

AT0 = (0,)

# ---------- where the form IDs are, by type (every field these types use) ----------
_COMMON = {
    'EDID': None, 'VMAD': 'vmad', 'OBND': None, 'FULL': 'lstring', 'DESC': 'lstring', 'MODL': None, 'MODT': None,
    'MODS': 'mods', 'MOD2': None, 'MO2T': None, 'MO2S': 'mods', 'MOD4': None, 'MO4T': None, 'MO4S': 'mods',
    'ICON': None, 'MICO': None, 'ICO2': None, 'MIC2': None, 'KSIZ': None, 'KWDA': 'array', 'YNAM': AT0, 'ZNAM': AT0,
    'EITM': AT0, 'EAMT': None, 'ETYP': AT0, 'BIDS': AT0, 'BAMT': AT0, 'DATA': None, 'COED': (0, 4),
}
FIDS = {
    'WEAP': dict(_COMMON, INAM=AT0, WNAM=AT0, TNAM=AT0, NAM9=AT0, NAM8=AT0, CNAM=AT0, SNAM=AT0, UNAM=AT0, XNAM=AT0,
                 DNAM=None, CRDT=(16,), VNAM=None, NNAM=None),
    'ARMO': dict(_COMMON, MODL=AT0, RNAM=AT0, TNAM=AT0, BOD2=None, BODT=None, DNAM=None),
    'AMMO': dict(_COMMON, DATA=(0,), ONAM='lstring'),
    'BOOK': dict(_COMMON, DATA=(4,), INAM=AT0, CNAM='lstring'),
    'KEYM': dict(_COMMON),
    'MISC': dict(_COMMON),
    'SLGM': dict(_COMMON, SOUL=None, SLCP=None, NAM0=AT0),
    'LVLI': dict(_COMMON, LVLD=None, LVLF=None, LLCT=None, LVLO=(4,), LVLG=AT0),
    'COBJ': dict(_COMMON, COCT=None, CNTO=AT0, CTDA='ctda', CIS1=None, CIS2=None, CNAM=AT0, BNAM=AT0, NAM1=None),
    'CONT': dict(_COMMON, COCT=None, CNTO=AT0, SNAM=AT0, QNAM=AT0),
}
TYPES = tuple(FIDS)

# ---------- the plain fields ----------
BODY = {0x1: 'Head', 0x2: 'Hair', 0x4: 'Body', 0x8: 'Hands', 0x10: 'Forearms', 0x20: 'Amulet', 0x40: 'Ring',
        0x80: 'Feet', 0x100: 'Calves', 0x200: 'Shield', 0x400: 'Tail', 0x800: 'Long hair', 0x1000: 'Circlet',
        0x2000: 'Ears'}
SKILLS = {-1: 'None', 6: 'One-handed', 7: 'Two-handed', 8: 'Archery', 9: 'Block', 10: 'Smithing', 11: 'Heavy armor',
          12: 'Light armor', 13: 'Pickpocket', 14: 'Lockpicking', 15: 'Sneak', 16: 'Alchemy', 17: 'Speech',
          18: 'Alteration', 19: 'Conjuration', 20: 'Destruction', 21: 'Illusion', 22: 'Restoration', 23: 'Enchanting'}
NAME = ('FULL', 'Name', 'lstring')
VALUE_WEIGHT = [('value', '<I', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float')]
SHOW = {
    'WEAP': [NAME, ('DATA', [('value', '<I', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float'),
                             ('damage', '<H', 8, 'Damage', 'int')]),
             ('DNAM', [('speed', '<f', 4, 'Speed', 'float'), ('reach', '<f', 8, 'Reach', 'float')]),
             ('CRDT', [('crit', '<H', 0, 'Critical damage', 'int'), ('critmult', '<f', 4, 'Critical chance ×', 'float')]),
             ('EITM', 'Enchantment', 'fid'), ('KWDA', 'Keywords', 'fids'), ('DESC', 'Description', 'lstring')],
    'ARMO': [NAME, ('DATA', [('value', '<i', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float')]),
             ('DNAM', [('rating', '<i', 0, 'Armor rating ×100', 'int')]),
             ('BOD2', [('slots', '<I', 0, 'Body slots', 'flags', BODY),
                       ('kind', '<I', 4, 'Type', 'enum', {0: 'Light armor', 1: 'Heavy armor', 2: 'Clothing'})]),
             ('EITM', 'Enchantment', 'fid'), ('MODL', 'Looks (ARMA)', 'fid'), ('KWDA', 'Keywords', 'fids'),
             ('DESC', 'Description', 'lstring')],
    'AMMO': [NAME, ('DATA', [('projectile', '<I', 0, 'Projectile', 'fid'), ('damage', '<f', 8, 'Damage', 'float'),
                             ('value', '<I', 12, 'Value', 'int'), ('weight', '<f', 16, 'Weight', 'float')]),
             ('KWDA', 'Keywords', 'fids'), ('DESC', 'Description', 'lstring')],
    'BOOK': [NAME, ('DATA', [('value', '<I', 8, 'Value', 'int'), ('weight', '<f', 12, 'Weight', 'float'),
                             ('skill', '<i', 4, 'Teaches (skill)', 'enum', SKILLS)]),
             ('DESC', 'Book text', 'lstring'), ('KWDA', 'Keywords', 'fids')],
    'KEYM': [NAME, ('DATA', VALUE_WEIGHT), ('KWDA', 'Keywords', 'fids')],
    'MISC': [NAME, ('DATA', VALUE_WEIGHT), ('KWDA', 'Keywords', 'fids')],
    'SLGM': [NAME, ('DATA', VALUE_WEIGHT),
             ('SOUL', [('soul', '<B', 0, 'Soul inside', 'enum', {0: 'Empty', 1: 'Petty', 2: 'Lesser', 3: 'Common', 4: 'Greater', 5: 'Grand'})]),
             ('SLCP', [('cap', '<B', 0, 'Holds up to', 'enum', {1: 'Petty', 2: 'Lesser', 3: 'Common', 4: 'Greater', 5: 'Grand'})])],
    'LVLI': [('LVLD', [('none', '<B', 0, 'Chance of nothing (%)', 'int')]),
             ('LVLF', [('flags', '<B', 0, 'How it picks', 'flags', {1: 'From all levels up to the player\'s', 2: 'Each of the count', 4: 'Use all'})]),
             ('LVLO', 'Entries', 'list', [('level', '<H', 0, 'Level', 'int'), ('item', '<I', 4, 'Item', 'fid'), ('count', '<H', 8, 'Count', 'int')])],
    'COBJ': [('CNAM', 'Makes', 'fid'), ('NAM1', [('count', '<H', 0, 'How many', 'int')]), ('BNAM', 'At (workbench keyword)', 'fid'),
             ('CNTO', 'Needs', 'list', [('item', '<I', 0, 'Item', 'fid'), ('count', '<i', 4, 'Count', 'int')])],
    'CONT': [NAME, ('CNTO', 'Contents', 'list', [('item', '<I', 0, 'Item', 'fid'), ('count', '<i', 4, 'Count', 'int')]),
             ('DATA', [('flags', '<B', 0, 'Flags', 'flags', {2: 'Respawns'})])],
}
LIST_COUNT = {'LVLO': 'LLCT', 'CNTO': 'COCT', 'KWDA': 'KSIZ'}
LIST_SIZE = {'LVLO': 12, 'CNTO': 8}


def editable(rtype):
    return rtype in SHOW


def _mods(b, fn):
    """Alternate textures: count u32, then per one a name (u32 length + text), a texture set form ID, an index u32."""
    b = bytearray(b)
    n = struct.unpack_from('<I', b, 0)[0] if len(b) >= 4 else 0
    p = 4
    for _ in range(n):
        ln = struct.unpack_from('<I', b, p)[0]
        p += 4 + ln
        struct.pack_into('<I', b, p, fn(struct.unpack_from('<I', b, p)[0]))
        p += 8
    return bytes(b)


def _ctda(b, fn):
    """A condition: the comparison value is a global's form ID when flag 4 is set; the two parameters and the
    reference it runs on may be form IDs (a value that isn't one has a top byte of 0, which re-pointing leaves as
    it is: the game's own file is always the first master)."""
    b = bytearray(b)
    offs = [12, 16, 24] + ([4] if b and b[0] & 0x04 else [])
    for o in offs:
        if o + 4 <= len(b):
            v = struct.unpack_from('<I', b, o)[0]
            if v >> 24:
                struct.pack_into('<I', b, o, fn(v))
    return bytes(b)


def decode(rtype, fields, name_of, key_of, text_of):
    """The record's fields as the page shows them: [{path, label, kind, value…}]. fields: [(tag, bytes)] as the
    load order has them, form IDs global. name_of(fid) -> text, key_of(fid) -> key, text_of(tag, bytes) -> str."""
    by = {}
    for t, b in fields:
        by.setdefault(t, []).append(b)
    out = []
    for spec in SHOW.get(rtype, []):
        tag = spec[0]
        if isinstance(spec[1], list):
            b = (by.get(tag) or [None])[0]
            if b is None:
                continue
            for m in spec[1]:
                name, fmt, off, label, kind = m[:5]
                if off + struct.calcsize(fmt) > len(b):
                    continue
                v = struct.unpack_from(fmt, b, off)[0]
                item = {'path': tag + '.' + name, 'label': label, 'kind': kind, 'value': v}
                if kind in ('enum', 'flags'):
                    item['choices'] = [[k, n] for k, n in m[5].items()]
                if kind == 'fid':
                    item['value'], item['name'] = (key_of(v), name_of(v)) if v else ('', '')
                out.append(item)
            continue
        label, kind = spec[1], spec[2]
        if kind == 'lstring':
            out.append({'path': tag, 'label': label, 'kind': 'text', 'value': text_of(tag, (by.get(tag) or [b''])[0]),
                        'long': tag in ('DESC', 'CNAM') and rtype != 'COBJ'})
        elif kind == 'fid':
            b = (by.get(tag) or [None])[0]
            v = struct.unpack_from('<I', b)[0] if b and len(b) >= 4 else 0
            out.append({'path': tag, 'label': label, 'kind': 'fid', 'value': key_of(v) if v else '', 'name': name_of(v) if v else ''})
        elif kind == 'fids':
            vs = [x for b in by.get(tag, []) for x in struct.unpack('<%dI' % (len(b) // 4), b)]
            out.append({'path': tag, 'label': label, 'kind': 'fids', 'value': [[key_of(v), name_of(v)] for v in vs]})
        elif kind == 'list':
            members = spec[3]
            rows = []
            for b in by.get(tag, []):
                row = {}
                for name, fmt, off, _lab, mk in members:
                    v = struct.unpack_from(fmt, b, off)[0] if off + struct.calcsize(fmt) <= len(b) else 0
                    row[name] = [key_of(v), name_of(v)] if mk == 'fid' else v
                rows.append(row)
            out.append({'path': tag, 'label': label, 'kind': 'list', 'value': rows,
                        'columns': [[n, lab, mk] for n, _f, _o, lab, mk in members]})
    return out


def apply(rtype, fields, changes, fid_of, text_bytes):
    """fields ([(tag, bytes)], form IDs as the plugin writes them) with changes ({path: value}) laid in.
    fid_of(key) -> form ID as written; text_bytes(str) -> a text field's bytes."""
    fields = list(fields)
    specs = {s[0]: s for s in SHOW.get(rtype, [])}

    def put(tag, b, at_end=True):
        for n, (t, _x) in enumerate(fields):
            if t == tag:
                fields[n] = (tag, b)
                return
        fields.append((tag, b))
    for path, value in changes.items():
        tag, _, member = path.partition('.')
        spec = specs.get(tag)
        if spec is None:
            raise ValueError('%s %s can\'t be changed here.' % (rtype, path))
        if member:
            m = next(m for m in spec[1] if m[0] == member)
            _n, fmt, off, _l, kind = m[:5]
            cur = next((b for t, b in fields if t == tag), None)
            if cur is None:
                raise ValueError('%s has no %s to change.' % (rtype, tag))
            b = bytearray(cur)
            v = fid_of(value) if kind == 'fid' else (float(value) if fmt.endswith('f') else int(value))
            struct.pack_into(fmt, b, off, v)
            put(tag, bytes(b))
        elif spec[2] == 'lstring':
            put(tag, text_bytes(str(value)))
        elif spec[2] == 'fid':
            if value:
                put(tag, struct.pack('<I', fid_of(value)))
            else:
                fields = [(t, b) for t, b in fields if t != tag]
        elif spec[2] in ('fids', 'list'):
            rows = value
            if spec[2] == 'fids':
                new = [('KWDA', b''.join(struct.pack('<I', fid_of(k)) for k in rows))] if rows else []
            else:
                size = LIST_SIZE[tag]
                new = []
                for row in rows:
                    b = bytearray(size)
                    for name, fmt, off, _lab, mk in spec[3]:
                        v = row.get(name, 0)
                        struct.pack_into(fmt, b, off, fid_of(v) if mk == 'fid' else int(v))
                    new.append((tag, bytes(b)))
            count_tag = LIST_COUNT[tag]
            # (the list replaces the old one where it stood; its count field just before it)
            at = next((n for n, (t, _b) in enumerate(fields) if t in (tag, count_tag)), len(fields))
            fields = [(t, b) for t, b in fields if t not in (tag, count_tag) and not (tag in ('LVLO', 'CNTO') and t == 'COED')]
            fmt = '<B' if count_tag == 'LLCT' else '<I'
            n = len(rows)
            block = ([(count_tag, struct.pack(fmt, n))] if n else []) + new
            fields[at:at] = block
    return fields

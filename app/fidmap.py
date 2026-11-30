"""Where the form IDs are in the records Skyforge copies into a plugin, so each can be re-pointed.

A form ID inside a plugin is relative to that plugin's own master list (its top byte says which master, or the plugin
itself after the last one). Copying a record from one plugin into another, as the Creation Kit does when you change a
reference that a master placed, means re-pointing every form ID in it at the new plugin's masters. That needs to
know which bytes are form IDs: this table says so for the records an edit in the Render Window copies (references,
cells, worldspaces). A field not in the table stops the copy (`Unknown`) rather than guess: a wrong guess would
write a broken link.

Layouts after UESP's Skyrim Mod File Format pages and xEdit's record definitions (names and layouts only)."""
import struct


class Unknown(ValueError):
    """A record has a field Skyforge doesn't know the layout of, so it can't copy it safely."""


AT0 = (0,)

# Placed references: REFR, ACHR and the placed projectiles / hazards / beams, which share the layout
_REF = {
    'EDID': None, 'VMAD': 'vmad', 'NAME': AT0, 'XMBO': None, 'XPRM': None, 'XPOD': 'array', 'XPTL': None,
    'XRMR': None, 'LNAM': AT0, 'INAM': AT0, 'XLRM': AT0, 'XMBP': None, 'XRGD': None, 'XRGB': None, 'XRDS': None,
    'XEMI': AT0, 'XLIG': None, 'XALP': None, 'XTEL': 'xtel', 'XTNM': AT0, 'XWCN': None, 'XWCS': None, 'XWCU': None,
    'XCVL': None, 'XCZR': AT0, 'XCZA': None, 'XCZC': AT0, 'XSCL': None, 'XSPC': AT0, 'XAPD': None, 'XAPR': 'pairs8',
    'XLIB': AT0, 'XLCM': None, 'XLCN': AT0, 'XTRI': None, 'XLOC': (4,), 'XEZN': AT0, 'XNDP': AT0, 'XLRT': 'array',
    'XIS2': None, 'XLRL': AT0, 'XOWN': AT0, 'XRNK': None, 'XCNT': None, 'XCHG': None, 'XLKR': 'xlkr', 'XESP': AT0,
    'XATR': AT0, 'XPPA': None, 'XPWR': AT0, 'XLTW': AT0, 'XMRK': None, 'FNAM': None, 'FULL': 'lstring',
    'TNAM': None, 'XACT': None, 'XHTW': None, 'XFVC': None, 'ONAM': None, 'XHLP': None, 'XDCR': AT0, 'XLOD': None,
    'XOCP': None, 'XHOR': AT0, 'XPRD': None, 'PDTO': 'pdto', 'XMRC': AT0, 'XIBS': None, 'XHLT': None,
    'XRFG': None, 'DATA': None, 'XWEM': None, 'XSAD': None, 'XMBR': AT0,
    # (leftover script data from Oblivion's format on a few of Skyrim.esm's references)
    'SCHR': None, 'SCTX': None, 'SCDA': None, 'SCRO': AT0,
}
LAYOUTS = {t: _REF for t in ('REFR', 'ACHR', 'PGRE', 'PMIS', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA', 'PHZD')}

LAYOUTS['CELL'] = {
    'EDID': None, 'FULL': 'lstring', 'DATA': None, 'XCLC': None, 'XCLL': None, 'TVDT': None, 'MHDT': None,
    'LTMP': AT0, 'LNAM': None, 'XCLW': None, 'XNAM': None, 'XCLR': 'array', 'XLCN': AT0, 'XWCN': None,
    'XWCS': None, 'XWCU': None, 'XCWT': AT0, 'XOWN': AT0, 'XRNK': None, 'XILL': AT0, 'XWEM': None, 'XCCM': AT0,
    'XCAS': AT0, 'XEZN': AT0, 'XCMO': AT0, 'XCIM': AT0, 'XCGD': None,
}
LAYOUTS['WRLD'] = {
    'EDID': None, 'RNAM': 'rnam', 'MHDT': None, 'FULL': 'lstring', 'WCTR': None, 'LTMP': AT0, 'XEZN': AT0,
    'XLCN': AT0, 'WNAM': AT0, 'PNAM': None, 'CNAM': AT0, 'NAM2': AT0, 'NAM3': AT0, 'NAM4': None, 'DNAM': None,
    'MODL': None, 'MODT': None, 'MNAM': None, 'NAMA': None, 'DATA': None, 'NAM0': None, 'NAM9': None, 'ZNAM': AT0,
    'NNAM': None, 'XNAM': None, 'TNAM': None, 'UNAM': None, 'ICON': None, 'OFST': None, 'CLSZ': None,
    'XWEM': None, 'INAM': AT0, 'ONAM': None,
}


import vmad as _vm
import schema as _schema               # (items, leveled lists, recipes, containers: schema.py says where)
for _t, _layout in _schema.FIDS.items():
    LAYOUTS[_t] = _layout
# head parts (merging another plugin in copies them): every field of the load order's 814; PNAM and NAM0 are a part's
# type and its files' types (small numbers), the forms are its extra parts, texture set, colour and race list
LAYOUTS.setdefault('HDPT', {'EDID': None, 'FULL': 'lstring', 'MODL': None, 'MODT': None, 'MODS': 'mods', 'DATA': None,
                            'PNAM': None, 'HNAM': AT0, 'NAM0': None, 'NAM1': None, 'TNAM': AT0, 'CNAM': AT0, 'RNAM': AT0})


def _vmad(b, fn):
    """Scripts on a reference: each property that points at an object (or a list of them) holds a form ID.
    version i16, object format i16 (1: form ID first; 2: form ID last), script count u16; per script a name
    (u16 length + text), status u8, property count u16; per property a name, type u8, status u8, value."""
    b = bytearray(b)
    _ver, fmt, n = struct.unpack_from('<hhH', b, 0)
    p = 6

    def wstr(p):
        return p + 2 + struct.unpack_from('<H', b, p)[0]

    def obj(p):
        at = p if fmt == 1 else p + 4
        struct.pack_into('<I', b, at, fn(struct.unpack_from('<I', b, at)[0]))
        return p + 8

    for _ in range(n):
        p = wstr(p)
        p += 1
        props = struct.unpack_from('<H', b, p)[0]
        p += 2
        for _ in range(props):
            p = wstr(p)
            ptype = b[p]
            p += 2
            if ptype == 1:
                p = obj(p)
            elif ptype == 2:
                p = wstr(p)
            elif ptype in (3, 4):
                p += 4
            elif ptype == 5:
                p += 1
            elif ptype in (11, 12, 13, 14, 15):
                count = struct.unpack_from('<I', b, p)[0]
                p += 4
                for _ in range(count):
                    if ptype == 11:
                        p = obj(p)
                    elif ptype == 12:
                        p = wstr(p)
                    elif ptype in (13, 14):
                        p += 4
                    else:
                        p += 1
            else:
                raise Unknown('script property of type %d' % ptype)
    if p != len(b):
        raise Unknown('script data with %d bytes after its scripts (fragments)' % (len(b) - p))
    return bytes(b)


def _fids_at(b, offsets, fn):
    b = bytearray(b)
    for o in offsets:
        if o + 4 <= len(b):
            struct.pack_into('<I', b, o, fn(struct.unpack_from('<I', b, o)[0]))
    return bytes(b)


def field(rtype, tag, b, fn, lstring=None):
    """One subrecord with every form ID in it passed through fn. lstring(b) turns a localized string ID into text
    (copying from a localized plugin into one that isn't)."""
    layout = LAYOUTS.get(rtype)
    if layout is None:
        raise Unknown('%s records' % rtype)
    if tag not in layout:
        raise Unknown('the %s field of a %s record' % (tag, rtype))
    spec = layout[tag]
    if spec is None:
        return b
    if isinstance(spec, tuple) and spec and spec[0] == 'every':     # (an array of n-byte entries: these offsets in each)
        _e, size, offs = spec
        return _fids_at(b, [k + o for k in range(0, len(b) - size + 1, size) for o in offs], fn)
    if isinstance(spec, tuple):
        return _fids_at(b, spec, fn)
    if spec == 'array':
        return _fids_at(b, range(0, len(b) - 3, 4), fn)
    if spec == 'pairs8at4':                     # (MGEF SNDD: a type, then a sound)
        return _fids_at(b, range(4, len(b) - 3, 8), fn)
    if spec == 'pairs8':
        return _fids_at(b, range(0, len(b) - 3, 8), fn)
    if spec == 'xtel':
        return _fids_at(b, (0, 32) if len(b) >= 36 else (0,), fn)
    if spec == 'xlkr':
        return _fids_at(b, (0, 4) if len(b) >= 8 else (0,), fn)
    if spec == 'pdto':
        return _fids_at(b, (4,), fn) if len(b) >= 8 and struct.unpack_from('<I', b)[0] == 0 else b
    if spec == 'rnam':
        n = struct.unpack_from('<I', b, 4)[0] if len(b) >= 8 else 0
        return _fids_at(b, range(8, 8 + 8 * n, 8), fn)
    if spec == 'vmad':
        if rtype in ('QUST', 'INFO', 'PACK', 'SCEN', 'PERK'):   # (fragments after the scripts: vmad.py reads these)
            d = _vm.decode(b, lambda v: v, lambda v: '', rtype)
            if d is None:
                raise Unknown('quest script data it can\'t read')
            return _vm.encode(d, lambda k: fn(k) if k else 0)
        return _vmad(b, fn)
    if spec == 'mods':
        return _schema._mods(b, fn)
    if spec == 'ctda':
        return _schema._ctda(b, fn)
    if spec in ('pldt', 'ptda'):            # (a package's location / target: a form only for some of their kinds)
        return _schema._typed_fid(b, fn, spec)
    # (a package: CNAM before PKCU is its combat style, after it a bool / number data value)
    if spec == 'pkdt':
        _PACK['data'] = False
        return b
    if spec == 'pkcu':
        _PACK['data'] = True
        return _fids_at(b, (4,), fn)
    if spec == 'pkcnam':
        return _fids_at(b, AT0, fn) if not _PACK['data'] and len(b) == 4 else b
    # (a perk's effects, field by field in order: EPFT says whether the EPFD after it holds a form)
    if spec == 'prke':
        _PERK['epft'] = None
        return b
    if spec == 'epft':
        _PERK['epft'] = b[0] if b else None
        return b
    if spec == 'epfd':
        if _PERK['epft'] in (4, 5) and len(b) == 4:
            return _fids_at(b, AT0, fn)
        if _PERK['epft'] == 7 and len(b) == 4:
            return lstring(b, tag) if lstring else b
        return b
    if spec == 'perkdata':                  # (a quest stage's (8 bytes) or an ability's (4): the perk's own is 5)
        return _fids_at(b, AT0, fn) if len(b) in (4, 8) else b
    if spec == 'lstring':
        return lstring(b, tag) if lstring else b
    # (a game setting: its DATA is text, localized, only when its editor ID starts with s)
    if spec == 'gmstedid':
        _GMST['text'] = b[:1] in (b's', b'S')
        return b
    if spec == 'gmstdata':
        return lstring(b, tag) if lstring and _GMST['text'] else b
    raise Unknown(spec)


_PERK = {'epft': None}
_PACK = {'data': True}
_GMST = {'text': False}


def encode(fields):
    """[(tag, bytes)] back to subrecord bytes, with XXXX before any field over 65535 bytes."""
    out = []
    for tag, b in fields:
        if len(b) > 0xFFFF:
            out.append(struct.pack('<4sHI', b'XXXX', 4, len(b)))
            out.append(struct.pack('<4sH', tag.encode('ascii'), 0))
        else:
            out.append(struct.pack('<4sH', tag.encode('ascii'), len(b)))
        out.append(b)
    return b''.join(out)

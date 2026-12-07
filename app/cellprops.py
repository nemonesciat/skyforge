"""A cell's properties as the Creation Kit's Cell window shows them: lighting, water, sound, music, image space,
encounter zone, location, owner, regions and flags, read from its CELL record and written back as an override.

Measured over the whole load order (the game, its DLC and the Creation Club: 78,103 CELL records, 28 Nov 2026):
  DATA      u16 flags (331 old cells have one byte): 0x1 interior, 0x2 has water, 0x4 can't travel from here,
            0x8 no LOD water, 0x20 public place, 0x40 hand changed, 0x80 show sky, 0x100 use sky lighting
  XCLL      92 bytes (one cell has the old 64): ambient, directional, fog near colours (r g b + an unused byte, always
            0); fog near, fog far; directional turn xy, z (i32 degrees); directional fade, clip distance, fog power;
            directional ambient x+ x- y+ y- z+ z- and specular colours, fresnel power; fog far colour, fog max; light
            fade begin, end; which parts come from the lighting template (u32: bit 0 ambient, 1 directional, 2 fog
            near colour, 3 fog near, 4 fog far, 5 directional turn, 6 directional fade, 7 clip distance, 8 fog power,
            9 fog max, 10 light fade distances). Only interiors have it.
  LTMP      every cell has one (0 = no lighting template); every one that isn't 0 points at an LGTM (1,079).
  XCLW      every cell has one, f32 water height; 0x7F7FFFFF = none (75,187).
  XCWT XCAS XCMO XCIM XEZN XLCN XOWN  one form ID each (water type, acoustic space, music, image space,
            encounter zone, location, owner); XRNK (owner's faction rank, i32) is in none of the game's cells.
  XCLR      region form IDs, never twice the same.
Their order after XCLR differs from cell to cell (XCIM before XCMO 178 times, after 51), so a field is changed where
it stands and a new one goes after the last field that comes before it in ORDER (the order most cells keep).
Changing a value rewrites only its own bytes: anything not shown (the unused colour byte, an old 64-byte XCLL, a one
byte DATA) stays as it was, and laying a cell's own values back gives the same bytes (tests: every CELL above)."""
import struct

ORDER = ('EDID FULL DATA XCLC XCLL TVDT MHDT LTMP LNAM XCLW XNAM XCLR XCIM XLCN XWCN XWCS XWCU XCWT XOWN XRNK XILL '
         'XWEM XCCM XEZN XCMO XCAS').split()

FLAGS = [(0x1, 'interior'), (0x2, 'has_water'), (0x4, 'no_travel'), (0x8, 'no_lod_water'), (0x20, 'public'),
         (0x40, 'hand_changed'), (0x80, 'show_sky'), (0x100, 'sky_lighting')]

# XCLL: (name, offset, kind) kind 'c' colour, 'f' f32, 'i' i32, 'u' u32
LIGHT = [('ambient', 0, 'c'), ('directional', 4, 'c'), ('fog_near_colour', 8, 'c'), ('fog_near', 12, 'f'),
         ('fog_far', 16, 'f'), ('turn_xy', 20, 'i'), ('turn_z', 24, 'i'), ('fade', 28, 'f'), ('clip', 32, 'f'),
         ('fog_power', 36, 'f'), ('amb_xp', 40, 'c'), ('amb_xn', 44, 'c'), ('amb_yp', 48, 'c'), ('amb_yn', 52, 'c'),
         ('amb_zp', 56, 'c'), ('amb_zn', 60, 'c'), ('specular', 64, 'c'), ('fresnel', 68, 'f'),
         ('fog_far_colour', 72, 'c'), ('fog_max', 76, 'f'), ('fade_begin', 80, 'f'), ('fade_end', 84, 'f'),
         ('inherit', 88, 'u')]
LIGHT_SIZE = 92
# the parts a lighting template can give (XCLL inherit bits), in the Creation Kit's words
INHERIT = [(0x1, 'Ambient colour'), (0x2, 'Directional colour'), (0x4, 'Fog colour'), (0x8, 'Fog near'),
           (0x10, 'Fog far'), (0x20, 'Directional rotation'), (0x40, 'Directional fade'), (0x80, 'Clip distance'),
           (0x100, 'Fog power'), (0x200, 'Fog max'), (0x400, 'Light fade distances')]

FORMS = {'XCWT': 'water_type', 'XCAS': 'acoustic', 'XCMO': 'music', 'XCIM': 'imagespace', 'XEZN': 'zone',
         'XLCN': 'location', 'XOWN': 'owner', 'LTMP': 'template'}
FORM_TYPES = {'water_type': ['WATR'], 'acoustic': ['ASPC'], 'music': ['MUSC'], 'imagespace': ['IMGS'],
              'zone': ['ECZN'], 'location': ['LCTN'], 'owner': ['NPC_', 'FACT'], 'template': ['LGTM'],
              'regions': ['REGN']}
NO_WATER = b'\xff\xff\x7f\x7f'
KEEP_EMPTY = ('LTMP',)          # (every cell has one: 0 rather than none)


def _f32(b, o):
    return struct.unpack_from('<f', b, o)[0]


def _colour(b, o):
    return '#%02x%02x%02x' % (b[o], b[o + 1], b[o + 2])


def _put_colour(b, o, v):
    v = v.lstrip('#')
    b[o:o + 3] = bytes(int(v[k:k + 2], 16) for k in (0, 2, 4))


def decode(fields, to_key):
    """{name: value} for every property the cell has (to_key: a form ID as the fields hold it -> a record key, or
    None for 0). 'light' is None when the cell has no XCLL."""
    f = dict(fields)
    d = {}
    data = f.get('DATA', b'\x00\x00')
    flags = data[0] | (data[1] << 8 if len(data) > 1 else 0)
    d['flags'] = flags
    for bit, name in FLAGS:
        d[name] = bool(flags & bit)
    x = f.get('XCLL')
    if x is None:
        d['light'] = None
    else:
        L = {}
        for name, o, kind in LIGHT:
            if o + 4 > len(x):
                continue
            L[name] = _colour(x, o) if kind == 'c' else _f32(x, o) if kind == 'f' else \
                struct.unpack_from('<i' if kind == 'i' else '<I', x, o)[0]
        d['light'] = L
    w = f.get('XCLW')
    d['water'] = None if w is None or w == NO_WATER or abs(_f32(w, 0)) > 1e30 else _f32(w, 0)
    for tag, name in FORMS.items():
        d[name] = to_key(struct.unpack('<I', f[tag])[0]) if tag in f else None
    d['rank'] = struct.unpack('<i', f['XRNK'])[0] if 'XRNK' in f else None
    xr = f.get('XCLR', b'')
    d['regions'] = [to_key(v) for v in struct.unpack('<%dI' % (len(xr) // 4), xr[:len(xr) // 4 * 4])]
    return d


def _same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return struct.pack('<f', float(a)) == struct.pack('<f', float(b))
        except (TypeError, ValueError, OverflowError):
            return False
    return a == b


def _equal(a, b):
    """Whether a value as decode gave it and one from the page are the same (colours in any case, floats as f32)."""
    if isinstance(a, str) and isinstance(b, str):
        return a.lower() == b.lower()
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return _same(a, b)
    return a == b


def encode_light(old, changes, force=False):
    """XCLL bytes with these of its parts ('ambient', 'fog_near'…) changed; force writes even an equal value."""
    b = bytearray(old if old else bytes(LIGHT_SIZE))
    for name, o, kind in LIGHT:
        if name not in changes:
            continue
        if o + 4 > len(b):
            b.extend(bytes(o + 4 - len(b)))
        v = changes[name]
        if kind == 'c':
            if force or _colour(b, o) != v.lower():
                _put_colour(b, o, v)
        elif kind == 'f':
            if force or not _same(_f32(b, o), v):
                struct.pack_into('<f', b, o, float(v))
        else:
            fmt = '<i' if kind == 'i' else '<I'
            if force or struct.unpack_from(fmt, b, o)[0] != int(v):
                struct.pack_into(fmt, b, o, int(v))
    return bytes(b)


def _place(fields, tag, b):
    """fields with tag's subrecord set to b (where it stands, else after what comes before it in ORDER); b None takes
    it away."""
    out = [(t, x) for t, x in fields]
    at = next((n for n, (t, _x) in enumerate(out) if t == tag), None)
    if b is None:
        return [(t, x) for t, x in out if t != tag]
    if at is not None:
        out[at] = (tag, b)
        return out
    rank = ORDER.index(tag)
    after = [n for n, (t, _x) in enumerate(out) if t in ORDER and ORDER.index(t) < rank]
    out.insert(after[-1] + 1 if after else 0, (tag, b))
    return out


def apply(fields, props, to_fid, force=False):
    """The cell's fields with these properties laid over (names as decode gives them, light parts as 'light.<part>'
    or a whole 'light' dict); to_fid turns a record key into the form ID the fields should hold (None -> 0)."""
    f = dict(fields)
    out = list(fields)
    fid = lambda k: to_fid(k) if k else 0
    flags = props.get('flags')
    for bit, name in FLAGS:
        if name in props and name != 'interior':
            base = flags if flags is not None else (decode(out, lambda v: v)['flags'])
            flags = (base | bit) if props[name] else (base & ~bit)
    if flags is not None:
        old = f.get('DATA', b'\x00\x00')
        now = old[0] | (old[1] << 8 if len(old) > 1 else 0)
        if force or now != flags:
            b = struct.pack('<H', flags) if len(old) > 1 or flags > 0xFF else bytes([flags])
            out = _place(out, 'DATA', b)
    light = dict(props.get('light') or {})
    light.update({k[6:]: v for k, v in props.items() if k.startswith('light.')})
    if light:
        out = _place(out, 'XCLL', encode_light(f.get('XCLL'), light, force))
    if 'water' in props:
        v = props['water']
        old = f.get('XCLW')
        b = NO_WATER if v is None else struct.pack('<f', float(v))
        none_now = old is not None and (old == NO_WATER or abs(_f32(old, 0)) > 1e30)   # (28 cells say none as -max)
        if v is None and none_now:
            pass
        elif force or old is None or not (old == b or (v is not None and not none_now and _same(_f32(old, 0), v))):
            out = _place(out, 'XCLW', b)
    for tag, name in FORMS.items():
        if name not in props:
            continue
        v = fid(props[name])
        old = f.get(tag)
        if not v and tag not in KEEP_EMPTY:
            out = _place(out, tag, None)
        elif force or old is None or struct.unpack('<I', old)[0] != v:
            out = _place(out, tag, struct.pack('<I', v))
    if 'rank' in props:
        v = props['rank']
        out = _place(out, 'XRNK', None if v is None else struct.pack('<i', int(v)))
    if 'regions' in props:
        ids = [fid(k) for k in props['regions'] if k]
        b = struct.pack('<%dI' % len(ids), *ids) if ids else None
        if force or f.get('XCLR') != b:
            out = _place(out, 'XCLR', b)
    return out


def keys_in(props):
    """Record keys a set of changed properties points at (for the plugin's masters)."""
    ks = [props.get(n) for n in FORMS.values()] + list(props.get('regions') or [])
    return [k for k in ks if isinstance(k, str) and k and not k.startswith('+')]


# ---------- the server's side (server.py hands in its GameData and Edits) ----------

LOOK_TAGS = ('DATA', 'XCLL', 'LTMP', 'LNAM', 'XCAS', 'XCMO', 'XCIM', 'XCWT', 'XCLW')   # (what a new interior copies)


def base_fields(gd, ed, key):
    """(fields as global form IDs, how to read one back) for a cell key as the load order has it, or a place of the
    mod's own as Save would first make it (its style cell's look)."""
    if key.startswith('+C'):
        pl = ed.places.get(key)
        if pl is None or pl.get('kind') != 'interior':
            raise ValueError('Only interiors of your own and the game\'s cells have properties here.')
        fields = []
        if pl.get('like'):
            fields = [(t, b) for t, b in _global_fields(gd, gd.from_key(pl['like'])) if t in LOOK_TAGS]
        if not any(t == 'DATA' for t, _b in fields):
            fields.insert(0, ('DATA', struct.pack('<H', 0x1)))
        return fields
    return _global_fields(gd, gd.from_key(key))


def _global_fields(gd, g):
    """A record's fields with its CELL form IDs made global (record keys need them so)."""
    i, rec = gd.forms[g]
    out = []
    import tes4
    for tag, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
        if tag in FORMS or tag == 'XCLR':
            n = len(b) // 4
            b = struct.pack('<%dI' % n, *[gd.to_global(i, v) if v else 0 for v in struct.unpack('<%dI' % n, b[:n * 4])])
        out.append((tag, b))
    return out


def stored(ed, key):
    """The unsaved changes to a cell's properties."""
    if key.startswith('+C'):
        return dict((ed.places.get(key) or {}).get('props') or {})
    return dict((ed.cellinfo.get('@' + key) or {}).get('props') or {})


NEW_TOP = 0xFE     # (a new record not saved yet: '+R000801', the server's stand-in form ID FE000801)


def rec_fid(gd, k):
    """A record key as a form ID: the load order's, or a new record's stand-in."""
    return (NEW_TOP << 24) | int(k[2:], 16) if k.startswith('+R') else gd.from_key(k)


def rec_key(gd, v):
    """A form ID back as a key: '+R…' for a new record's stand-in."""
    if not v:
        return None
    if v >> 24 == NEW_TOP:
        return '+R%06X' % (v & 0xFFFFFF)
    return gd.key(v) if v in gd.forms else '%08X' % v


def current(gd, ed, key):
    """The cell's properties as they are now: the load order's, unsaved changes laid over."""
    to_key = lambda v: rec_key(gd, v)
    fields = base_fields(gd, ed, key)
    ch = stored(ed, key)
    if ch:
        fields = apply(fields, ch, lambda k: rec_fid(gd, k) if k else 0)
    return decode(fields, to_key)


# which inherit bit gives each lighting part (the directional ambient colours, specular and fresnel go with ambient)
_BIT = {'ambient': 0x1, 'amb_xp': 0x1, 'amb_xn': 0x1, 'amb_yp': 0x1, 'amb_yn': 0x1, 'amb_zp': 0x1, 'amb_zn': 0x1,
        'specular': 0x1, 'fresnel': 0x1, 'directional': 0x2, 'fog_near_colour': 0x4, 'fog_far_colour': 0x4,
        'fog_near': 0x8, 'fog_far': 0x10, 'turn_xy': 0x20, 'turn_z': 0x20, 'fade': 0x40, 'clip': 0x80,
        'fog_power': 0x100, 'fog_max': 0x200, 'fade_begin': 0x400, 'fade_end': 0x400}


def template_light(gd, key):
    """A lighting template's (LGTM) parts by the XCLL names: its DATA has the XCLL's layout up to the inherit word
    (92 of the game's 97 templates have all 92 bytes, the rest 64 or 72); its directional ambient colours are in
    DALC (6 colours, specular, fresnel; their place in DATA is zeros in some, ThalmorInterior). None if unreadable."""
    try:
        f = gd.fields(gd.from_key(key))
    except (KeyError, ValueError, AttributeError, TypeError):
        return None
    x = f.get('DATA')
    if not x:
        return None
    L = {}
    for name, o, kind in LIGHT:
        if name == 'inherit' or o + 4 > len(x):
            continue
        L[name] = _colour(x, o) if kind == 'c' else _f32(x, o) if kind == 'f' else struct.unpack_from('<i', x, o)[0]
    dalc = f.get('DALC') or b''
    for k, name in enumerate(('amb_xp', 'amb_xn', 'amb_yp', 'amb_yn', 'amb_zp', 'amb_zn', 'specular')):
        if 4 * k + 4 <= len(dalc):
            L[name] = _colour(dalc, 4 * k)
    if len(dalc) >= 32:
        L['fresnel'] = _f32(dalc, 28)
    return L


def look(gd, p):
    """The lighting an interior is drawn with in the game: its own XCLL, and from its lighting template (LTMP) every
    part the inherit bits say comes from there, or all of it when the cell has no XCLL (591 of the game's interiors
    take some of it from a template, most their ambient and directional colours). None outside or with neither."""
    if not p.get('interior'):
        return None
    own = p.get('light')
    tpl = template_light(gd, p['template']) if p.get('template') and not str(p['template']).startswith('+R') else None
    if not own and not tpl:
        return None
    L = dict(own or {})
    inherit = L.get('inherit', 0) if own else 0xFFFFFFFF
    if tpl:
        for name, v in tpl.items():
            if inherit & _BIT.get(name, 0) or name not in L:
                L[name] = v
    L.pop('inherit', None)
    L['from_template'] = bool(tpl) and bool(inherit & 0x7FF)
    return L


def view(gd, ed, key, name_of):
    """What the Cell properties card shows: {id, edid, name, interior, props, names: {key: label}, types, inherit,
    look (the lighting the game draws it with, its template's parts laid in: look())}."""
    if '|' in key:
        raise ValueError('A cell of a worldspace of your own has no properties of its own yet.')
    p = current(gd, ed, key)
    if key.startswith('+C'):
        pl = ed.places[key]
        edid, name = pl['edid'], pl.get('name', '')
    else:
        g = gd.from_key(key)
        ci = ed.cellinfo.get('@' + key) or {}
        edid, name = ci.get('edid', gd.edid(g)), ci.get('name', gd.name(g))
    ks = [p[n] for n in FORMS.values() if p.get(n)] + [k for k in p['regions'] if k]
    return {'id': key, 'edid': edid, 'name': name, 'interior': p['interior'], 'own': key.startswith('+C'),
            'props': p, 'names': {k: name_of(k) for k in ks}, 'types': FORM_TYPES,
            'inherit': [[bit, lab] for bit, lab in INHERIT], 'changed': sorted(stored(ed, key)),
            'look': look(gd, p)}


def set_props(gd, ed, body, edid_ok):
    """One Undo: {id, props: {name: value…}, edid?, name?}. Light parts may come as 'light.<part>'. edid_ok(edid,
    key) says whether an editor ID may be used (raises ValueError)."""
    key = body['id']
    if '|' in key:
        raise ValueError('A cell of a worldspace of your own has no properties of its own yet.')
    now = current(gd, ed, key)
    ch = stored(ed, key)
    for k, v in (body.get('props') or {}).items():
        if k == 'interior':
            raise ValueError('Whether a cell is inside or outside can\'t change: it decides where the game keeps it.')
        if k.startswith('light.'):
            part = k[6:]
            if part not in dict((n, 1) for n, _o, _k in LIGHT):
                raise ValueError('No lighting part %s' % part)
        elif k not in now and k not in ('flags',):
            raise ValueError('No cell property %s' % k)
        if k in FORMS.values() and v:
            if str(v).startswith('+R'):
                if '%' + v not in ed.records:               # (a new record, made before Save)
                    raise ValueError('%s isn\'t a record here.' % v)
            else:
                gd.from_key(v)                              # (a real record)
        ch[k] = v
    # (a value set back to the load order's is no change any more; nothing changed at all is no Undo step)
    base = decode(base_fields(gd, ed, key), lambda v: gd.key(v) if v and v in gd.forms else (None if not v else '%08X' % v))
    for k in list(ch):
        if k.startswith('light.'):
            if not base['light'] or k[6:] not in base['light']:
                continue
            was = base['light'][k[6:]]
        elif k in base:
            was = base[k]
        else:
            continue
        if _equal(was, ch[k]):
            del ch[k]
    same_text = (not body.get('edid') or body['edid'] == (ed.places[key]['edid'] if key.startswith('+C') else
                 (ed.cellinfo.get('@' + key) or {}).get('edid', gd.edid(gd.from_key(key))))) and \
        ('name' not in body or body['name'] == (ed.places[key].get('name', '') if key.startswith('+C') else
                                                (ed.cellinfo.get('@' + key) or {}).get('name', gd.name(gd.from_key(key)))))
    if same_text and ch == stored(ed, key):
        return
    label = body.get('label') or 'Cell properties'
    if key.startswith('+C'):
        pl = dict(ed.places[key])
        if body.get('edid') and body['edid'] != pl['edid']:
            edid_ok(body['edid'], key)
            pl['edid'] = body['edid']
        if 'name' in body:
            pl['name'] = body['name']
        pl['props'] = ch
        ed.apply(label + ' ' + pl['edid'], {key: pl})
        return
    g = gd.from_key(key)
    if g not in gd.forms or gd.forms[g][1].tag != 'CELL':
        raise ValueError('%s is not a cell' % key)
    ci = dict(ed.cellinfo.get('@' + key) or {})
    if body.get('edid') and body['edid'] != ci.get('edid', gd.edid(g)):
        edid_ok(body['edid'], key)
        ci['edid'] = body['edid']
    if 'name' in body and body['name'] != ci.get('name', gd.name(g)):
        ci['name'] = body['name']
        ci.setdefault('edid', gd.edid(g))
    ci['props'] = ch
    ed.apply(label + ' ' + (ci.get('edid') or gd.edid(g) or key), {'@' + key: ci})

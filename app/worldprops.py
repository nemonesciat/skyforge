"""A worldspace's properties as the Creation Kit's World Spaces window shows them: its parent and what it takes from
it, climate, water, music, location, encounter zone, flags, default heights, map, world map offset, bounds and LOD,
read from its WRLD record and written back as an override (a world of one's own keeps them in its own record).

Measured over the load order (the game, its DLC and the Creation Club: 160 WRLD records, 3 Dec 2026), the fields in
the order they stand: EDID RNAM MHDT FULL WCTR LTMP XEZN XLCN WNAM PNAM CNAM NAM2 NAM3 NAM4 DNAM MODL MODT MNAM ONAM
NAMA DATA NAM0 NAM9 ZNAM TNAM UNAM XWEM OFST (xEdit's order; NNAM and XNAM are in none of the game's).
  WNAM      parent worldspace (89); PNAM u16 what comes from it (89, only with WNAM): 0x1 land, 0x2 LOD, 0x4 map,
            0x8 water, 0x10 climate, 0x20 image space (unused), 0x40 sky cell
  CNAM      climate (101), NAM2 water (138), NAM3 LOD water (131), NAM4 f32 LOD water height (131)
  DNAM      f32 default land height, f32 default water height (131)
  MNAM      28 bytes (73): i32 usable width, height; i16 north-west cell x, y; i16 south-east cell x, y; f32 camera
            lowest, highest, starting pitch
  ONAM      16 bytes (all): f32 world map scale, offset x, y, z
  NAMA      f32 distant LOD multiplier (all); DATA u8 flags (all, one byte): 0x1 small world, 0x2 can't fast travel,
            0x4 (unknown), 0x8 no LOD water, 0x10 no landscape, 0x20 no sky, 0x40 fixed dimensions, 0x80 no grass
  NAM0/NAM9 f32 x, y: the world's south-west and north-east corners (all); WCTR i16 x, y: fixed dimensions' middle
  ZNAM      music (140), XLCN location (94), XEZN encounter zone (41), LTMP interior lighting (22)
  TNAM/UNAM HD LOD diffuse / normal texture (87), XWEM water environment map (4): text
Changing a value rewrites only its own bytes; a field the world hasn't got goes in after the last field that comes
before it in ORDER, and laying a world's own values back gives the same bytes (tests: every WRLD above)."""
import base64
import struct

ORDER = ('EDID RNAM MHDT FULL WCTR LTMP XEZN XLCN WNAM PNAM CNAM NAM2 NAM3 NAM4 DNAM MODL MODT MNAM ONAM NAMA DATA '
         'NAM0 NAM9 ZNAM NNAM XNAM TNAM UNAM XWEM OFST').split()

FLAGS = [(0x01, 'small_world'), (0x02, 'no_fast_travel'), (0x08, 'no_lod_water'), (0x10, 'no_landscape'),
         (0x20, 'no_sky'), (0x40, 'fixed_dimensions'), (0x80, 'no_grass')]
USE = [(0x01, 'use_land'), (0x02, 'use_lod'), (0x04, 'use_map'), (0x08, 'use_water'), (0x10, 'use_climate'),
       (0x40, 'use_sky')]

FORMS = {'WNAM': 'parent', 'CNAM': 'climate', 'NAM2': 'water', 'NAM3': 'lod_water', 'ZNAM': 'music',
         'XLCN': 'location', 'XEZN': 'zone', 'LTMP': 'lighting'}
FORM_TYPES = {'parent': ['WRLD'], 'climate': ['CLMT'], 'water': ['WATR'], 'lod_water': ['WATR'], 'music': ['MUSC'],
              'location': ['LCTN'], 'zone': ['ECZN'], 'lighting': ['LGTM']}

# fields of numbers: tag -> [(name, struct code, offset)], and the field's size
PARTS = {
    'WCTR': [('centre_x', 'h', 0), ('centre_y', 'h', 2)],
    'NAM4': [('lod_water_height', 'f', 0)],
    'DNAM': [('land_height', 'f', 0), ('water_height', 'f', 4)],
    'MNAM': [('map_w', 'i', 0), ('map_h', 'i', 4), ('nw_x', 'h', 8), ('nw_y', 'h', 10), ('se_x', 'h', 12),
             ('se_y', 'h', 14), ('cam_min', 'f', 16), ('cam_max', 'f', 20), ('cam_pitch', 'f', 24)],
    'ONAM': [('map_scale', 'f', 0), ('map_x', 'f', 4), ('map_y', 'f', 8), ('map_z', 'f', 12)],
    'NAMA': [('lod_multiplier', 'f', 0)],
    'NAM0': [('min_x', 'f', 0), ('min_y', 'f', 4)],
    'NAM9': [('max_x', 'f', 0), ('max_y', 'f', 4)],
}
SIZE = {'WCTR': 4, 'NAM4': 4, 'DNAM': 8, 'MNAM': 28, 'ONAM': 16, 'NAMA': 4, 'NAM0': 8, 'NAM9': 8}
HEIGHTS = 'max_heights'            # (MHDT whole, base64: flyheight.py makes it; decode leaves it out, view says its size)
PART_TAG = {name: tag for tag, parts in PARTS.items() for name, _c, _o in parts}
TEXTS = {'TNAM': 'lod_diffuse', 'UNAM': 'lod_normal', 'XWEM': 'env_map'}


def _same(a, b):
    try:
        return struct.pack('<f', float(a)) == struct.pack('<f', float(b))
    except (TypeError, ValueError, OverflowError):
        return False


def _equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, (str, list)):
        return a == b
    if isinstance(a, float) or isinstance(b, float):
        return _same(a, b) or (a != a and b != b)
    return a == b


def _text(b):
    return b.split(b'\0', 1)[0].decode('cp1252', 'replace')


def decode(fields, to_key):
    """{name: value} for every property (to_key: a form ID as the fields hold it -> a record key, or None for 0).
    A part of a field the world hasn't got is None; so is a form it hasn't got."""
    f = dict(fields)
    d = {}
    data = f.get('DATA', b'\x00')
    d['flags'] = data[0] if data else 0
    for bit, name in FLAGS:
        d[name] = bool(d['flags'] & bit)
    pn = f.get('PNAM')
    d['use'] = struct.unpack_from('<H', pn)[0] if pn and len(pn) >= 2 else 0
    for bit, name in USE:
        d[name] = bool(d['use'] & bit)
    for tag, name in FORMS.items():
        d[name] = to_key(struct.unpack('<I', f[tag])[0]) if tag in f and len(f[tag]) >= 4 else None
    for tag, parts in PARTS.items():
        b = f.get(tag)
        for name, code, o in parts:
            d[name] = struct.unpack_from('<' + code, b, o)[0] if b is not None and o + struct.calcsize(code) <= len(b) else None
    for tag, name in TEXTS.items():
        d[name] = _text(f[tag]) if tag in f else None
    return d


def _place(fields, tag, b):
    """fields with tag's subrecord set to b (where it stands, else after what comes before it in ORDER); b None takes
    it away."""
    out = list(fields)
    if b is None:
        return [(t, x) for t, x in out if t != tag]
    at = next((n for n, (t, _x) in enumerate(out) if t == tag), None)
    if at is not None:
        out[at] = (tag, b)
        return out
    rank = ORDER.index(tag)
    after = [n for n, (t, _x) in enumerate(out) if t in ORDER and ORDER.index(t) < rank]
    out.insert(after[-1] + 1 if after else 0, (tag, b))
    return out


def apply(fields, props, to_fid):
    """The world's fields with these properties laid over (names as decode gives them); to_fid turns a record key
    into the form ID the fields should hold. A form set to None takes its field away (the parent takes PNAM with it);
    a number part set on a field the world hasn't got makes the field, its other parts 0."""
    f = dict(fields)
    out = list(fields)
    fid = lambda k: to_fid(k) if k else 0
    # flags
    flags = props.get('flags')
    for bit, name in FLAGS:
        if name in props:
            base = flags if flags is not None else (f.get('DATA', b'\x00')[0] if f.get('DATA') else 0)
            flags = (base | bit) if props[name] else (base & ~bit)
    if flags is not None:
        old = f.get('DATA')
        if old is None or old[0] != flags:
            out = _place(out, 'DATA', bytes([flags & 0xFF]) + (old[1:] if old else b''))
    use = props.get('use')
    for bit, name in USE:
        if name in props:
            base = use if use is not None else (struct.unpack_from('<H', f['PNAM'])[0] if len(f.get('PNAM') or b'') >= 2 else 0)
            use = (base | bit) if props[name] else (base & ~bit)
    for tag, name in FORMS.items():
        if name not in props:
            continue
        v = fid(props[name])
        old = f.get(tag)
        if not v:
            if old is not None and len(old) >= 4 and struct.unpack_from('<I', old)[0] == 0:
                continue                    # (a field holding 0 says none already)
            out = _place(out, tag, None)
            if tag == 'WNAM':
                out = _place(out, 'PNAM', None)
                use = None
        elif old is None or struct.unpack('<I', old)[0] != v:
            out = _place(out, tag, struct.pack('<I', v))
    if use is not None and any(t == 'WNAM' for t, _b in out):
        old = f.get('PNAM')
        if old is None or len(old) < 2 or struct.unpack_from('<H', old)[0] != use:
            out = _place(out, 'PNAM', struct.pack('<H', use & 0xFFFF) + (old[2:] if old else b''))
    for tag, parts in PARTS.items():
        mine = [(n, c, o) for n, c, o in parts if n in props and props[n] is not None]
        if not mine:
            continue
        old = dict(out).get(tag)
        b = bytearray(old if old is not None else bytes(SIZE[tag]))
        if len(b) < SIZE[tag]:
            b.extend(bytes(SIZE[tag] - len(b)))
        changed = old is None
        for name, code, o in mine:
            v = props[name]
            now = struct.unpack_from('<' + code, b, o)[0]
            if code == 'f':
                if _same(now, v):
                    continue
                struct.pack_into('<f', b, o, float(v))
            else:
                if now == int(v):
                    continue
                struct.pack_into('<' + code, b, o, int(v))
            changed = True
        if changed:
            out = _place(out, tag, bytes(b))
    for tag, name in TEXTS.items():
        if name not in props:
            continue
        v = props[name]
        old = f.get(tag)
        if not v:
            out = _place(out, tag, None)
        elif old is None or _text(old) != v:
            out = _place(out, tag, v.encode('cp1252', 'replace') + b'\0')
    if HEIGHTS in props:
        out = _place(out, 'MHDT', base64.b64decode(props[HEIGHTS]) if props[HEIGHTS] else None)
    return out


def keys_in(props):
    """Record keys a set of changed properties points at (for the plugin's masters)."""
    return [props[n] for n in FORMS.values() if isinstance(props.get(n), str) and props[n] and not props[n].startswith('+')]


# ---------- the server's side (server.py hands in its GameData and Edits) ----------

WORLD_KEEP = ('CNAM', 'NAM2', 'NAM3', 'NAM4', 'ZNAM', 'NAMA', 'DATA', 'LTMP', 'INAM')   # (espwrite.Writer's)


def _global_fields(gd, g):
    """A WRLD's fields with its form IDs made global (record keys need them so)."""
    import tes4
    i, rec = gd.forms[g]
    out = []
    for tag, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
        if tag in FORMS and len(b) >= 4:
            v = struct.unpack_from('<I', b)[0]
            b = struct.pack('<I', gd.to_global(i, v) if v else 0) + b[4:]
        out.append((tag, b))
    return out


def own_fields(gd, pl):
    """The fields a world of one's own gets at Save before its properties (espwrite.Writer._world_build's), with
    global form IDs."""
    import relief
    h = float(pl['height'])
    water = pl.get('water')
    x0, y0, x1, y1 = relief.bounds(pl)
    fields = []
    if pl.get('like'):
        fields = [(t, b) for t, b in _global_fields(gd, gd.from_key(pl['like'])) if t in WORLD_KEEP]
    if not pl.get('relief'):                # (a small world; a whole landmass keeps its model's flags)
        fields = [(t, b) for t, b in fields if t != 'DATA'] + [('DATA', b'\x01')]
    fields += [('DNAM', struct.pack('<2f', h - 2048, water if water is not None else -14000.0)),
               ('NAM0', struct.pack('<2f', x0 * 4096.0, y0 * 4096.0)),
               ('NAM9', struct.pack('<2f', (x1 + 1) * 4096.0, (y1 + 1) * 4096.0))]
    return fields


def _is_world(gd, ed, key):
    if key.startswith('+C'):
        pl = ed.places.get(key)
        if pl is None:
            raise ValueError('%s is gone (undone or deleted).' % key)
        if pl.get('kind') != 'world':
            raise ValueError('%s is an interior: it has Cell properties.' % pl.get('edid', key))
        return
    g = gd.from_key(key)
    if g not in gd.forms or gd.forms[g][1].tag != 'WRLD':
        raise ValueError('%s is not a worldspace.' % key)


def base_fields(gd, ed, key):
    if key.startswith('+C'):
        return own_fields(gd, ed.places[key])
    return _global_fields(gd, gd.from_key(key))


def stored(ed, key):
    """The unsaved changes to a world's properties."""
    if key.startswith('+C'):
        return dict((ed.places.get(key) or {}).get('wprops') or {})
    return dict((ed.cellinfo.get('@' + key) or {}).get('wprops') or {})


def current(gd, ed, key):
    import cellprops
    fields = base_fields(gd, ed, key)
    ch = stored(ed, key)
    if ch:
        fields = apply(fields, ch, lambda k: cellprops.rec_fid(gd, k) if k else 0)
    return decode(fields, lambda v: cellprops.rec_key(gd, v))


def _texts(gd, ed, key):
    if key.startswith('+C'):
        pl = ed.places[key]
        return pl['edid'], pl.get('name', '')
    g = gd.from_key(key)
    ci = ed.cellinfo.get('@' + key) or {}
    return ci.get('edid', gd.edid(g)), ci.get('name', gd.name(g))


def view(gd, ed, key, name_of):
    """What the World properties card shows: {id, edid, name, own, props, names: {key: label}, types, changed,
    children: other worlds whose parent this is}."""
    _is_world(gd, ed, key)
    p = current(gd, ed, key)
    edid, name = _texts(gd, ed, key)
    had = dict(base_fields(gd, ed, key)).get('MHDT')
    now = stored(ed, key).get(HEIGHTS)
    ks = [p[n] for n in FORMS.values() if p.get(n)]
    kids = []
    if not key.startswith('+C'):
        g = gd.from_key(key)
        for w in gd.worlds():
            if w == g:
                continue
            wn = dict(_global_fields(gd, w)).get('WNAM')
            if wn and struct.unpack_from('<I', wn)[0] == g:
                kids.append(gd.key(w))
    for k in kids:
        ks.append(k)
    return {'id': key, 'edid': edid, 'name': name, 'own': key.startswith('+C'), 'props': p,
            'names': {k: name_of(k) for k in ks}, 'types': FORM_TYPES, 'children': kids,
            'changed': sorted(stored(ed, key)), 'max_heights': bool(now or had)}


NAMES = set(n for _b, n in FLAGS) | set(n for _b, n in USE) | set(FORMS.values()) | set(PART_TAG) | \
    set(TEXTS.values()) | {'flags', 'use', HEIGHTS}


def set_props(gd, ed, body, edid_ok):
    """One Undo: {id, props: {name: value…}, edid?, name?}. edid_ok(edid, key) says whether an editor ID may be used
    (raises ValueError)."""
    import cellprops
    key = body['id']
    _is_world(gd, ed, key)
    ch = stored(ed, key)
    for k, v in (body.get('props') or {}).items():
        if k not in NAMES:
            raise ValueError('No world property %s' % k)
        if k in FORMS.values() and v:
            if str(v).startswith('+R'):
                if '%' + v not in ed.records:
                    raise ValueError('%s isn\'t a record here.' % v)
            elif str(v).startswith('+C'):
                raise ValueError('A world of your own can\'t be a parent until it\'s saved.')
            else:
                gd.from_key(v)
            if k == 'parent' and v == key:
                raise ValueError('A worldspace can\'t be its own parent.')
        if k in PART_TAG and v is not None:
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise ValueError('%s takes a number.' % k)
            if v != v or abs(v) > 3.4e38:
                raise ValueError('%s takes a number.' % k)
            code = next(c for n, c, _o in PARTS[PART_TAG[k]] if n == k)
            if code != 'f':
                v = int(round(v))
                lim = 32767 if code == 'h' else 2 ** 31 - 1
                if abs(v) > lim:
                    raise ValueError('%s is a whole number up to %d.' % (k, lim))
        if k in TEXTS.values() and v is not None:
            v = str(v).strip()
            try:
                v.encode('cp1252')
            except UnicodeEncodeError:
                raise ValueError('A file path in plain letters only.')
        ch[k] = v
    # (a value set back to the load order's is no change any more; nothing changed at all is no Undo step)
    base = decode(base_fields(gd, ed, key), lambda v: cellprops.rec_key(gd, v))
    for k in list(ch):
        if k in base and _equal(base[k], ch[k] if not (k in TEXTS.values() and ch[k] == '') else None):
            del ch[k]
    edid, name = _texts(gd, ed, key)
    new_edid = body.get('edid') if body.get('edid') and body['edid'] != edid else None
    new_name = body['name'] if 'name' in body and body['name'] != name else None
    if new_edid is None and new_name is None and ch == stored(ed, key):
        return
    label = (body.get('label') or 'World properties') + ' ' + (new_edid or edid or key)
    if new_edid:
        edid_ok(new_edid, key)
    if key.startswith('+C'):
        pl = dict(ed.places[key])
        if new_edid:
            pl['edid'] = new_edid
        if new_name is not None:
            pl['name'] = new_name
        pl['wprops'] = ch
        ed.apply(label, {key: pl})
        return
    g = gd.from_key(key)
    ci = dict(ed.cellinfo.get('@' + key) or {})
    if new_edid:
        ci['edid'] = new_edid
    if new_name is not None:
        ci['name'] = new_name
        ci.setdefault('edid', gd.edid(g))
    if ch:
        ci['wprops'] = ch
    else:
        ci.pop('wprops', None)
    ed.apply(label, {'@' + key: ci or None})

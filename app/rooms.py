"""Room bounds, portals and occlusion planes: references of the editor-only statics RoomMarker (Skyrim.esm 00001F),
PortalMarker (000020) and PlaneMarker (000017), which have no mesh. The game culls an interior by them: what is in a
room is drawn when the room (or one seen through a portal from it) is; an occlusion plane hides what is behind it.

Measured over the whole load order (28 Nov 2026; 4,533 rooms, 3,341 portals, 1,322 planes):
  XPRM  32 bytes on every one: half the size along x, y, z (rooms laid side by side are exactly the sum of their
        halves apart), a colour (r g b f32: rooms 0, .5, 1; portals 0, 0, 0; planes 1, 1, 1), a float (rooms .2,
        portals .25, planes .15) and the shape (u32: 1 box, 3 plane; portals always 3, planes 1 or 3); a plane's
        thin side is y (half size 1).
  XMBO  rooms (all) and 2 planes: 12 bytes, the same three halves as XPRM (3,561 of 3,563 rooms).
  XRMR  rooms with links or a look of their own (2,541): u8 how many XLRM follow, u8 flags (0x80 it has LNAM, a
        lighting template; 0x40 it has INAM, an image space), then two bytes kept as they are (the third is 0 or 1).
  XLRM  one a linked room (another RoomMarker reference), after XRMR LNAM INAM.
  XPOD  portals (3,316): two references, the rooms it joins (origin, destination; 18 have none for the second).
  XOCP  38 planes: 9 floats, half width and half height (XPRM x and z), its position (DATA's) and a turn as an axis
        and angle (0, 0, ±1, the z turn, in every one measured).
  XLRT is a location's reference types, not a link: rooms don't use it.
Field order, as all of them keep it: NAME XMBO XPRM XOCP XPOD XPTL XRMR LNAM INAM XLRM ... DATA.

A reference's edit state may hold 'prim' {'b': [x, y, z] halves}, 'rooms' [linked room keys], 'pod' [room, room],
'rlight' (LNAM key or None), 'rims' (INAM key or None); espwrite's Writer lays them over its fields."""
import math
import struct

BASES = {'RoomMarker': 'room', 'PortalMarker': 'portal', 'PlaneMarker': 'plane'}
ORDER = ['EDID', 'VMAD', 'NAME', 'XMBO', 'XPRM', 'XOCP', 'XPOD', 'XPTL', 'XRMR', 'LNAM', 'INAM', 'XLRM']
DEFAULT = {   # (half sizes, colour, float, shape) as most of the game's own are made
    'room': ([256.0, 256.0, 192.0], (0.0, 0.5, 1.0), 0.2, 1),
    'portal': ([128.0, 1.0, 128.0], (0.0, 0.0, 0.0), 0.25, 3),
    'plane': ([256.0, 1.0, 256.0], (1.0, 1.0, 1.0), 0.15, 3),
}
STATE_KEYS = ('prim', 'rooms', 'pod', 'rlight', 'rims')


def kind_of_base(edid):
    return BASES.get(edid)


def decode(fields, to_key, kind=None):
    """{kind, b, shape, rooms, pod, rlight, rims, xocp} from a reference's fields (to_key: a form ID as the fields
    hold it -> a key, None for 0)."""
    f = {}
    rooms = []
    for t, b in fields:
        if t == 'XLRM':
            rooms.append(to_key(struct.unpack('<I', b)[0]))
        else:
            f.setdefault(t, b)
    d = {'kind': kind}
    if 'XPRM' in f:
        v = struct.unpack_from('<3f3ffI', f['XPRM'])
        d['b'], d['shape'] = [v[0], v[1], v[2]], v[7]
    elif kind:
        d['b'], d['shape'] = list(DEFAULT[kind][0]), DEFAULT[kind][3]
    d['rooms'] = [k for k in rooms if k]
    d['pod'] = [to_key(x) for x in struct.unpack('<2I', f['XPOD'])] if 'XPOD' in f else None
    d['rlight'] = to_key(struct.unpack('<I', f['LNAM'])[0]) if 'LNAM' in f else None
    d['rims'] = to_key(struct.unpack('<I', f['INAM'])[0]) if 'INAM' in f else None
    d['xocp'] = 'XOCP' in f
    return d


def _set(fields, tag, values):
    """fields with every tag subrecord replaced by values (a list of bytes; [] takes them away), placed where the
    first one stood, else after what comes before it in ORDER."""
    at = next((n for n, (t, _b) in enumerate(fields) if t == tag), None)
    out = [(t, b) for t, b in fields if t != tag]
    if not values:
        return out
    if at is None:
        rank = ORDER.index(tag)
        after = [n for n, (t, _b) in enumerate(out) if t in ORDER and ORDER.index(t) < rank]
        at = after[-1] + 1 if after else min(1, len(out))
    return out[:at] + [(tag, v) for v in values] + out[at:]


def _xocp(b, p):
    """An occlusion plane's XOCP for half sizes b and place p, when its turn is about z only (as every one in the
    game is); None when it is turned otherwise (it is then left out rather than guessed)."""
    if abs(p[3]) > 1e-4 or abs(p[4]) > 1e-4:
        return None
    a = p[5] % (2 * math.pi)
    return struct.pack('<9f', b[0], b[2], p[0], p[1], p[2], 0.0, 0.0, 1.0, a)


def apply(fields, entry, to_fid, kind=None, new=False):
    """A reference's fields with its room/portal/plane state laid over. to_fid(key) -> form ID as written (0 for
    None). kind: the base's kind; new: placed since Save (it gets an XPRM of its own, as the game's all have)."""
    has = {t for t, _b in fields}
    if not any(k in entry for k in STATE_KEYS) and not (new and kind and 'XPRM' not in has):
        return fields
    kind = kind or ('room' if 'XMBO' in has and 'XPRM' in has and 'XPOD' not in has else None)
    out = list(fields)
    f = dict(out)
    fid = lambda k: to_fid(k) if k else 0
    same = lambda a, b: struct.pack('<f', float(a)) == struct.pack('<f', float(b))
    dk = DEFAULT.get(kind or 'plane')
    old = f.get('XPRM') or struct.pack('<3f3ffI', *dk[0], *dk[1], dk[2], dk[3])
    b = bytearray(old)
    want = (entry.get('prim') or {}).get('b')
    moved = False
    if want:
        for n in range(3):
            if not same(struct.unpack_from('<f', b, n * 4)[0], want[n]):
                struct.pack_into('<f', b, n * 4, float(want[n]))
                moved = True
    if moved or (new and 'XPRM' not in has):
        out = _set(out, 'XPRM', [bytes(b)])
        if 'XMBO' in f or kind == 'room':
            out = _set(out, 'XMBO', [bytes(b[:12])])
    if 'XOCP' in f and 'p' in entry:
        p = [float(v) for v in entry['p']]
        was = struct.unpack('<6f', f['DATA']) if len(f.get('DATA', b'')) == 24 else None
        if moved or was is None or any(not same(a, c) for a, c in zip(was, p)):
            x = _xocp(struct.unpack_from('<3f', b), p)
            out = _set(out, 'XOCP', [x] if x else [])
    if 'pod' in entry:
        pod = entry['pod']
        out = _set(out, 'XPOD', [struct.pack('<2I', fid(pod[0]), fid(pod[1]))] if pod and any(pod) else [])
    if any(k in entry for k in ('rooms', 'rlight', 'rims')):
        rooms = entry['rooms'] if 'rooms' in entry else [x for x in decode(fields, lambda v: v)['rooms']]
        rooms = [fid(k) if isinstance(k, str) else k for k in rooms]
        rooms = [r for r in rooms if r]
        if 'rlight' in entry:
            out = _set(out, 'LNAM', [struct.pack('<I', fid(entry['rlight']))] if entry['rlight'] else [])
        if 'rims' in entry:
            out = _set(out, 'INAM', [struct.pack('<I', fid(entry['rims']))] if entry['rims'] else [])
        now = {t for t, _b in out}
        old = f.get('XRMR')
        flags = (old[1] if old else 0) & ~0xC0 | (0x80 if 'LNAM' in now else 0) | (0x40 if 'INAM' in now else 0)
        if old or rooms or flags:
            x = bytes([len(rooms), flags]) + (old[2:4] if old else b'\x00\x00')
            out = _set(out, 'XRMR', [x])
        out = _set(out, 'XLRM', [struct.pack('<I', r) for r in rooms])
    return out


def keys_in(entry):
    """References and records a reference's room state points at (for the plugin's masters)."""
    ks = list(entry.get('rooms') or []) + list(entry.get('pod') or []) + [entry.get('rlight'), entry.get('rims')]
    return [k for k in ks if isinstance(k, str) and k and not k.startswith('+')]


# ---------- the server's side ----------

def state_of(gd, ed, key, kind):
    """The room/portal/plane as it is now: the load order's reference with its unsaved edit laid over."""
    to_key = lambda v: gd.key(v) if v and v in gd.forms else None
    e = ed.get(key) or {}
    if key.startswith('+'):
        d = decode([], to_key, kind)
    else:
        import tes4
        g = gd.from_key(key)
        i, rec = gd.forms[g]
        loc = lambda v: to_key(gd.to_global(i, v)) if v else None
        d = decode(list(tes4.iter_subrecords(gd.plugins[i].data(rec))), loc, kind)
    if 'prim' in e:
        d['b'] = list(e['prim']['b'])
    for k in ('rooms', 'pod', 'rlight', 'rims'):
        if k in e:
            d[k] = e[k]
    return d


def annotate(t, gd, ed):
    """A drawn thing gets 'prim' when it is a room, portal or occlusion plane: {kind, b, shape, rooms, pod}."""
    kind = BASES.get(t.get('base'))
    if not kind:
        return t
    try:
        d = state_of(gd, ed, t['key'], kind)
    except (KeyError, ValueError):
        d = {'kind': kind, 'b': list(DEFAULT[kind][0]), 'shape': DEFAULT[kind][3], 'rooms': [], 'pod': None}
    t['prim'] = {'kind': kind, 'b': d['b'], 'shape': d.get('shape', DEFAULT[kind][3]), 'rooms': d.get('rooms') or [],
                 'pod': d.get('pod'), 'rlight': d.get('rlight'), 'rims': d.get('rims'),
                 'names': {k: _edid(gd, k) for k in (d.get('rlight'), d.get('rims')) if k}}
    t['marker'] = True
    return t


def _edid(gd, k):
    try:
        return gd.edid(gd.from_key(k)) or k
    except (KeyError, ValueError):
        return k


def room_set(gd, ed, body, game_state, kind_of):
    """One Undo: {key, b?: [x, y, z] halves, rooms?: [keys], pod?: [a, b], rlight?, rims?, label?}. game_state(key):
    a load-order reference's whole edit state; kind_of(key): 'room' | 'portal' | 'plane' | None."""
    changes = {}
    for c in body.get('changes') or [body]:
        key = c['key']
        kind = kind_of(key)
        if not kind:
            raise ValueError('%s is not a room, portal or occlusion plane' % key)
        cur = ed.get(key)
        if cur is None:
            if key.startswith('+'):
                raise KeyError(key)
            cur = game_state(key)
        st = dict(changes.get(key) or cur)
        if 'b' in c:
            b = [float(v) for v in c['b']]
            if len(b) != 3 or any(not (0 < v < 1e6) for v in b):
                raise ValueError('A size is three numbers above 0.')
            st['prim'] = {'b': b}
        if 'rooms' in c:
            if kind != 'room':
                raise ValueError('Only a room links to other rooms.')
            rs = []
            for k in c['rooms']:
                if k and k != key and k not in rs:
                    if kind_of(k) != 'room':
                        raise ValueError('%s is not a room' % k)
                    rs.append(k)
            st['rooms'] = rs
        if 'pod' in c:
            if kind != 'portal':
                raise ValueError('Only a portal joins two rooms.')
            pod = list(c['pod'] or [None, None])[:2] + [None] * (2 - len(c['pod'] or []))
            for k in pod:
                if k and kind_of(k) != 'room':
                    raise ValueError('%s is not a room' % k)
            st['pod'] = pod
        for k in ('rlight', 'rims'):
            if k in c:
                if kind != 'room':
                    raise ValueError('Only a room has a lighting template or image space of its own.')
                if c[k]:
                    gd.from_key(c[k])
                st[k] = c[k] or None
        changes[key] = st
    ed.apply(body.get('label') or 'Room bounds', changes)

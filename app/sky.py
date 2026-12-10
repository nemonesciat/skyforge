"""The sky as the game shows it over a place: the weathers it can have there and their colours by time of day.

The game picks a weather from the weather region of the cell the player stands in (a REGN with an RDAT 3 section, named
in the cell's XCLR; the highest priority wins), else from the worldspace's climate (WRLD CNAM, or the parent world's
when PNAM's use-climate bit 0x10 is set: Whiterun's city world takes Tamriel's). Measured over the load order (3 Dec
2026): every WTHR has NAM0 of 272 bytes (17 colours x 4 times, 100 of them) or 224 (14 colours, 10), four DALC of 32
bytes and FNAM of 32; every CLMT's TNAM is 6 bytes (sunrise begin, end, sunset begin, end, in tens of minutes;
volatility; moons). Times are dawn, day, dusk, night, in that order everywhere.
"""
import struct

import tes4

# (NAM0 rows the Render Window uses: xEdit's names)
ROWS = {'upper': 0, 'fognear': 1, 'ambient': 3, 'sunlight': 4, 'sun': 5, 'lower': 7, 'horizon': 8, 'fogfar': 12}
TIMES = ('dawn', 'day', 'dusk', 'night')
KINDS = {0x1: 'pleasant', 0x2: 'cloudy', 0x4: 'rainy', 0x8: 'snowy'}


# (unsaved edits, set for one call by sky() / uses(): fields(fid) -> the record's fields with every form ID global and
# the changes laid over, or None for a record not edited; has / key / edid know new records ('+R…', not in gd.forms))
_EDIT = {}


def _subs(gd, fid):
    f = _EDIT.get('fields')
    got = f(fid) if f else None
    if got is not None:
        return None, got                 # (i None: form IDs in it are global already)
    i, rec = gd.forms[fid]
    return i, list(tes4.iter_subrecords(gd.plugins[i].data(rec)))


def _has(gd, fid):
    return fid in gd.forms or bool(_EDIT.get('has') and _EDIT['has'](fid))


def _key(gd, fid):
    return _EDIT['key'](fid) if _EDIT.get('key') else gd.key(fid)


def _edid(gd, fid):
    return _EDIT['edid'](fid) if _EDIT.get('edid') else gd.edid(fid)


def _first(subs, tag):
    return next((d for t, d in subs if t == tag), None)


def _fid(gd, i, b, at=0):
    if not b or len(b) < at + 4:
        return None
    v = struct.unpack_from('<I', b, at)[0]
    if not v:
        return None
    return v if i is None else gd.to_global(i, v)


def _hex(b, at):
    return '#%02x%02x%02x' % (b[at], b[at + 1], b[at + 2])


def climate_of(gd, world):
    """The climate a worldspace's weather comes from (its parent's when it uses the parent's climate)."""
    seen = set()
    while world and world not in seen and world in gd.forms:
        seen.add(world)
        i, subs = _subs(gd, world)
        pnam, wnam = _first(subs, 'PNAM'), _first(subs, 'WNAM')
        if wnam and pnam and struct.unpack_from('<H', pnam.ljust(2, b'\0'))[0] & 0x10:
            world = _fid(gd, i, wnam)
            continue
        return _fid(gd, i, _first(subs, 'CNAM'))
    return None


def climate_times(gd, clmt):
    """Sunrise begin and end, sunset begin and end, in hours (the game's own defaults when there's no climate)."""
    tn = None
    if clmt and _has(gd, clmt):
        tn = _first(_subs(gd, clmt)[1], 'TNAM')
    b = tn if tn and len(tn) >= 4 else bytes([33, 60, 96, 123])
    return [round(v / 6, 3) for v in b[:4]]


def _weather_list(gd, i, b):
    """[(weather, chance)] from a WLST or RDWT (12 bytes an entry: weather, chance, global)."""
    out = []
    for k in range(0, len(b) - 11, 12):
        w = _fid(gd, i, b, k)
        if w and _has(gd, w):
            out.append((w, struct.unpack_from('<i', b, k + 4)[0]))
    return out


def region_weathers(gd, cell):
    """(region, [(weather, chance)]) of the weather region with the highest priority among the cell's, or None."""
    if not cell or cell not in gd.forms:
        return None
    ci, cs = _subs(gd, cell)
    x = _first(cs, 'XCLR') or b''
    best = None
    for k in range(len(x) // 4):
        r = _fid(gd, ci, x, 4 * k)
        if not r or r not in gd.forms or gd.forms[r][1].tag != 'REGN':
            continue
        ri, rs = _subs(gd, r)
        kind = prio = None
        for t, d in rs:
            if t == 'RDAT' and len(d) >= 6:
                kind, prio = struct.unpack_from('<I', d)[0], d[5]
            elif t == 'RDWT' and kind == 3:
                got = _weather_list(gd, ri, d)
                if got and (best is None or prio > best[0]):
                    best = (prio, r, got)
    return (best[1], best[2]) if best else None


def weather(gd, fid, chance=None):
    """A weather's colours ({row: [hex a time]}), fog distances and ambient light from above / below by time."""
    i, subs = _subs(gd, fid)
    out = {'key': _key(gd, fid), 'edid': _edid(gd, fid), 'chance': chance, 'edited': i is None, 'colours': {}, 'fog': None, 'ambient': None}
    nam0 = _first(subs, 'NAM0') or b''
    rows = len(nam0) // 16
    for name, r in ROWS.items():
        if r < rows:
            out['colours'][name] = [_hex(nam0, (r * 4 + t) * 4) for t in range(4)]
    fnam = _first(subs, 'FNAM')
    if fnam and len(fnam) >= 16:
        dn, df, nn, nf = struct.unpack_from('<4f', fnam)
        out['fog'] = {'day': [round(dn), round(df)], 'night': [round(nn), round(nf)]}
    dalc = [d for t, d in subs if t == 'DALC' and len(d) >= 24]
    if len(dalc) >= 4:
        # (six directions +X -X +Y -Y +Z -Z: the Render Window lights with a sky above and a ground below)
        out['ambient'] = {'above': [_hex(d, 16) for d in dalc[:4]], 'below': [_hex(d, 20) for d in dalc[:4]]}
    data = _first(subs, 'DATA')
    if data and len(data) > 11:
        out['kind'] = next((n for b, n in KINDS.items() if data[11] & b), '')
    return out


def sky(gd, clmt, cell=None, no_sky=False, edit=None, first=None):
    """What the Render Window needs for a sky over a worldspace's cell (clmt: the world's climate, as climate_of
    gives it): the weathers there (most likely first), where they come from, and the climate's sunrise and sunset.
    edit: the unsaved edits (_EDIT's shape). first: a weather to put first even if it can't happen here (the Weather
    window's preview)."""
    _EDIT.clear()
    _EDIT.update(edit or {})
    try:
        return _sky(gd, clmt, cell, no_sky, first)
    finally:
        _EDIT.clear()


def _sky(gd, clmt, cell, no_sky, first):
    got = region_weathers(gd, cell)
    if got:
        src, pairs = got
        where = {'kind': 'region', 'key': gd.key(src), 'edid': gd.edid(src)}
    else:
        pairs, where = [], None
        if clmt and _has(gd, clmt):
            ci, cs = _subs(gd, clmt)
            for t, d in cs:
                if t == 'WLST':
                    pairs += _weather_list(gd, ci, d)
            where = {'kind': 'climate', 'key': _key(gd, clmt), 'edid': _edid(gd, clmt)}
    seen, out = set(), []
    pairs = sorted(pairs, key=lambda p: -p[1])
    if first and _has(gd, first):
        ch = next((c for w, c in pairs if w == first), None)
        pairs = [(first, ch)] + [p for p in pairs if p[0] != first]
    for w, ch in pairs:
        if w in seen:
            continue
        seen.add(w)
        try:
            out.append(weather(gd, w, ch))
        except (KeyError, struct.error):
            continue
    return {'from': where, 'times': climate_times(gd, clmt), 'weathers': out, 'no_sky': bool(no_sky)}


def uses(gd, weather, climates, regions, edit=None):
    """Where a weather can come up: the climates (WLST) and weather regions (RDWT) that list it, with its chance."""
    _EDIT.clear()
    _EDIT.update(edit or {})
    out = []
    try:
        for kind, fids, tag in (('climate', climates, 'WLST'), ('region', regions, 'RDWT')):
            for f in fids:
                try:
                    i, subs = _subs(gd, f)
                except KeyError:
                    continue
                for t, d in subs:
                    if t == tag:
                        for w, ch in _weather_list(gd, i, d):
                            if w == weather:
                                out.append({'kind': kind, 'key': _key(gd, f), 'edid': _edid(gd, f), 'chance': ch})
    finally:
        _EDIT.clear()
    return out

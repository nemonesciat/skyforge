"""Weathers of one's own (10 Dec 2026; the owner on Black Marsh: "the hazy white fog of skyrim should give way to
something a little more foreboding"). Make a variant: a copy of any weather with its look turned by a few plain
settings, one Undo:
  tint, amount   every colour of its sky, fog, light, clouds and water (NAM0's rows at sunrise, day, sunset and night)
                 and its ambient light from each side (DALC) moved toward the tint's hue by `amount`, each keeping its
                 own brightness, so the day still lightens and the night still darkens
  dark           all of them made darker (< 1) or lighter (> 1)
  fog            its fog distances (FNAM day/night near and far) times this: < 1 nearer, thicker
The sun, stars and glare keep theirs (NAM0 rows 5, 6, 15, 16). Rain, clouds, sounds and image spaces come with the
copy. A world uses weathers through its climate (World properties › Climate) or its regions.
POST /api/weather/variant {from, edid, tint '#rrggbb', amount 0-1, dark 0.3-1.5, fog 0.2-2}; the Record panel's
Make a variant… on a weather."""
import re

S = None
KEEP_ROWS = {5, 6, 15, 16}          # (NAM0: sun, stars, sun glare, moon glare)


def bind(server):
    global S
    S = server


def _rgb(h):
    h = h.lstrip('#')
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def _hex(c):
    return '#' + ''.join('%02x' % max(0, min(255, int(round(v * 255)))) for v in c)


def _lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def turn(h, tint, amount, dark):
    """One '#rrggbb' moved toward the tint's hue (at its own brightness) by amount, then times dark."""
    if not isinstance(h, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', h):
        return h
    c = _rgb(h)
    L = _lum(c)
    t = tint
    tl = _lum(t) or 1e-6
    hue = [v * L / tl for v in t]
    m = max(hue + [1e-6])
    if m > 1.0:                                       # (a bright colour can't take the hue past white: scaled into range)
        hue = [v / m for v in hue]
    out = [(1 - amount) * a + amount * b for a, b in zip(c, hue)]
    return _hex([v * dark for v in out])


def _walk(v, f):
    if isinstance(v, list):
        return [_walk(x, f) for x in v]
    return f(v)


def variant(plain, tint, amount, dark, fog):
    """{path: value} of the changed fields, from the weather's plain fields."""
    tint = _rgb(tint)
    f = lambda h: turn(h, tint, amount, dark)
    out = {}
    if 'NAM0' in plain:
        out['NAM0'] = [row if i in KEEP_ROWS else _walk(row, f) for i, row in enumerate(plain['NAM0'])]
    if 'DALC' in plain:
        out['DALC'] = _walk(plain['DALC'], f)
    for k in ('daynear', 'dayfar', 'nightnear', 'nightfar'):
        p = 'FNAM.' + k
        if isinstance(plain.get(p), (int, float)):
            out[p] = float(plain[p]) * fog
    return out


def make_variant(body):
    frm = body.get('from') or ''
    rows = S.record_plain(frm)
    rows = rows.get('plain', []) if isinstance(rows, dict) else rows
    plain = {r['path']: r.get('value') for r in rows if isinstance(r, dict) and 'path' in r}
    if 'NAM0' not in plain:
        raise ValueError('That isn\'t a weather (it has no sky colours).')
    tint = body.get('tint') or '#6f7a5a'
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', tint):
        raise ValueError('The tint is a colour like #6f7a5a.')
    amount = max(0.0, min(1.0, float(body.get('amount', 0.4))))
    dark = max(0.3, min(1.5, float(body.get('dark', 1.0))))
    fog = max(0.2, min(2.0, float(body.get('fog', 1.0))))
    sets = variant(plain, tint, amount, dark, fog)
    if body.get('edid'):
        sets['EDID'] = body['edid']
    got = S.record_new({'from': frm, 'set': sets})
    return got


GET = {}
POST = {'/api/weather/variant': make_variant}

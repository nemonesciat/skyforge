"""What a made model is fitted with (Model Maker and Import a model; the owner, 10 Dec 2026): furniture spots (where
a person sits, sleeps or leans), a light point (where a Light record's light sits) and glow spots (parts of the model
that shine by themselves: eyes, runes, embers).

A model's 'fit' (in Model Maker's recipe, Import's settings, the agent's import_model):
  {'spots':  [{'p': [x, y, z], 'kind': 'sit' | 'sleep' | 'lean', 'facing': degrees (0 = the sitter looks along +y,
               turning clockwise seen from above, as the game turns), 'sides': ['front', 'behind', 'left', 'right', 'up']}],
   'lights': [{'p': [x, y, z], 'colour': [r, g, b] 0-255, 'radius': units}]   (the first is the mesh's AttachLight)
   'glows':  [{'p': [x, y, z], 'size': units, 'colour': [r, g, b], 'bright': 0.5-8}]}
Game units in the made model's own frame (z up, the origin where it is placed).

Measured from the game (Skyrim.esm + Update.esm): a chair's mesh holds a 'FRN' BSFurnitureMarkerNode (nifmake
build's markers); its FURN record lists one FNPR a spot (type 1 sit, 2 sleep, 4 lean; entry points front 1, behind 2,
right 4, left 8, up 16) and MNAM = a bit a spot + 0x40000000 sit / 0x80000000 sleep / 0x10000000 lean (beds also
0x08000000). New records copy CommonChair01, CommonBed01 or WallLeanMarker, and a lit one LightSpellLightStatic (a
Light record with a model that isn't carried: the light at the mesh's AttachLight). Glow: nifmake's glow shader (type
2, emissive white x the glow map, glow_mult); the glow map is painted over the shapes' own texture coordinates, so it
lines up with whatever picture the model has."""
import hashlib
import json
import math

import dds

SIDES = {'front': 1, 'behind': 2, 'right': 4, 'left': 8, 'up': 16}
ANIM = {'sit': 1, 'sleep': 2, 'lean': 3}            # (the mesh marker's animation type)
FNPR = {'sit': 1, 'sleep': 2, 'lean': 4}            # (the record's marker type)
MNAM_KIND = {'sit': 0x40000000, 'sleep': 0x80000000, 'lean': 0x10000000}
TEMPLATE = {'sit': 'CommonChair01', 'sleep': 'CommonBed01', 'lean': 'WallLeanMarker', 'light': 'LightSpellLightStatic'}
MOST = {'spots': 24, 'lights': 1, 'glows': 16}
GLOW_SIZE = 512


class FitError(ValueError):
    pass


def _num(v, lo, hi, what):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise FitError('%s is a number.' % what)
    if not math.isfinite(x):
        raise FitError('%s is a number.' % what)
    return min(hi, max(lo, x))


def _point(v, what):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise FitError('%s is three numbers: x, y, z.' % what)
    return [round(_num(x, -100000, 100000, what), 2) for x in v]


def _colour(v, default):
    if v is None:
        return list(default)
    if isinstance(v, str):
        s = v.lstrip('#')
        if len(s) != 6:
            raise FitError('A colour is #rrggbb or three numbers 0-255.')
        return [int(s[i:i + 2], 16) for i in (0, 2, 4)]
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise FitError('A colour is #rrggbb or three numbers 0-255.')
    return [int(_num(x, 0, 255, 'A colour')) for x in v]


def clean(fit):
    """The fit as it's kept: every value checked and held to its range; {} when there's nothing."""
    if not fit:
        return {}
    if not isinstance(fit, dict):
        raise FitError('Spots and lights are {spots, lights, glows}.')
    out = {}
    spots = []
    for s in fit.get('spots') or []:
        kind = s.get('kind') or 'sit'
        if kind not in ANIM:
            raise FitError('A spot is sit, sleep or lean (not %r).' % kind)
        sides = s.get('sides')
        sides = ['front'] if sides is None else [x for x in SIDES if x in sides]
        if not sides:
            raise FitError('A spot needs a side to get on from.')
        spots.append({'p': _point(s.get('p'), 'A spot\'s place'), 'kind': kind,
                      'facing': round(_num(s.get('facing', 0), -3600, 3600, 'Facing') % 360, 2), 'sides': sides})
    lights = [{'p': _point(s.get('p'), 'A light point\'s place'), 'colour': _colour(s.get('colour'), (255, 200, 140)),
               'radius': int(_num(s.get('radius', 300), 16, 4096, 'A light\'s radius'))} for s in fit.get('lights') or []]
    glows = [{'p': _point(s.get('p'), 'A glow spot\'s place'), 'size': round(_num(s.get('size', 6), 0.5, 400, 'A glow\'s size'), 2),
              'colour': _colour(s.get('colour'), (255, 120, 40)), 'bright': round(_num(s.get('bright', 2), 0.2, 10, 'Brightness'), 2)}
             for s in fit.get('glows') or []]
    for k, v in (('spots', spots), ('lights', lights), ('glows', glows)):
        if len(v) > MOST[k]:
            raise FitError('A model holds %d %s at most.' % (MOST[k], {'spots': 'spots', 'lights': 'light point',
                                                                       'glows': 'glow spots'}[k]))
        if v:
            out[k] = v
    return out


def record_kind(fit):
    """What record Make makes for it by default: FURN with spots, LIGH with a light point, else STAT."""
    if fit.get('spots'):
        return 'FURN'
    if fit.get('lights'):
        return 'LIGH'
    return 'STAT'


def markers(fit):
    """nifmake.build's markers."""
    return [{'p': tuple(s['p']), 'heading': math.radians(s['facing']), 'anim': ANIM[s['kind']],
             'entry': sum(SIDES[x] for x in s['sides'])} for s in fit.get('spots') or []]


def nodes(fit):
    """nifmake.build's nodes: the first light point as the mesh's AttachLight."""
    return [{'name': 'AttachLight', 'p': tuple(s['p'])} for s in (fit.get('lights') or [])[:1]]


def furniture(fit):
    """The FURN record's marker rows (schema 'furnmarkers') and MNAM."""
    spots = fit.get('spots') or []
    rows = [{'type': FNPR[s['kind']], 'points': sum(SIDES[x] for x in s['sides']), 'disabled': 0, 'keyword': ''} for s in spots]
    mn = 0
    for k, s in enumerate(spots):
        mn |= (1 << k) | MNAM_KIND[s['kind']]
    if any(s['kind'] == 'sleep' for s in spots):
        mn |= 0x08000000
    return rows, mn


def key_of(fit):
    """A short name for the glow spots as they are (a preview's glow map gets a path of its own each time they
    change, so the view never draws one it kept from before)."""
    return hashlib.sha1(json.dumps(fit.get('glows') or [], sort_keys=True).encode()).hexdigest()[:10]


# ---------- glow map ----------

def _strength(d, size):
    """How much a point d from a glow spot's middle shines: full inside 0.55 of its size, fading out to its edge."""
    if d >= size:
        return 0.0
    t = max(0.0, (d / size - 0.55) / 0.45)
    return 1.0 - t * t * (3 - 2 * t)


def glow_picture(shapes, glows, size=GLOW_SIZE):
    """{shape index: RGBA size x size} for the shapes a glow spot reaches (their texture coordinates; 'p' in the
    model's frame), painted where their surface lies within a glow's size, a pixel's border grown round it so the
    picture's filtering doesn't darken the edges."""
    out = {}
    for k, s in enumerate(shapes):
        P, I, UV = s['p'], s['i'], s.get('uv')
        if not UV:
            continue
        near = []
        for g in glows:
            gx, gy, gz = g['p']
            r = g['size']
            near.append((gx, gy, gz, r, g['colour']))
        px = None
        for t in range(0, len(I), 3):
            a, b, c = I[t], I[t + 1], I[t + 2]
            A, B, C = P[3 * a:3 * a + 3], P[3 * b:3 * b + 3], P[3 * c:3 * c + 3]
            cx, cy, cz = (A[0] + B[0] + C[0]) / 3, (A[1] + B[1] + C[1]) / 3, (A[2] + B[2] + C[2]) / 3
            rad = max(math.dist((cx, cy, cz), A), math.dist((cx, cy, cz), B), math.dist((cx, cy, cz), C))
            hits = [g for g in near if math.dist((cx, cy, cz), g[:3]) <= g[3] + rad]
            if not hits:
                continue
            if px is None:
                px = bytearray(size * size * 4)
            ua, va = UV[2 * a] * size, UV[2 * a + 1] * size
            ub, vb = UV[2 * b] * size, UV[2 * b + 1] * size
            uc, vc = UV[2 * c] * size, UV[2 * c + 1] * size
            # (a picture repeated across the shape: the triangle taken back into the first repeat)
            su, sv = math.floor(min(ua, ub, uc) / size) * size, math.floor(min(va, vb, vc) / size) * size
            ua, ub, uc, va, vb, vc = ua - su, ub - su, uc - su, va - sv, vb - sv, vc - sv
            den = (vb - vc) * (ua - uc) + (uc - ub) * (va - vc)
            if abs(den) < 1e-9:
                continue
            x0, x1 = max(0, int(math.floor(min(ua, ub, uc))) - 1), min(size - 1, int(math.ceil(max(ua, ub, uc))) + 1)
            y0, y1 = max(0, int(math.floor(min(va, vb, vc))) - 1), min(size - 1, int(math.ceil(max(va, vb, vc))) + 1)
            for y in range(y0, y1 + 1):
                fy = y + 0.5
                for x in range(x0, x1 + 1):
                    fx = x + 0.5
                    w0 = ((vb - vc) * (fx - uc) + (uc - ub) * (fy - vc)) / den
                    w1 = ((vc - va) * (fx - uc) + (ua - uc) * (fy - vc)) / den
                    w2 = 1 - w0 - w1
                    if w0 < -0.02 or w1 < -0.02 or w2 < -0.02:
                        continue
                    q = (A[0] * w0 + B[0] * w1 + C[0] * w2, A[1] * w0 + B[1] * w1 + C[1] * w2, A[2] * w0 + B[2] * w1 + C[2] * w2)
                    o = 4 * (y * size + x)
                    for gx, gy, gz, r, col in hits:
                        v = _strength(math.dist(q, (gx, gy, gz)), r)
                        if v <= 0:
                            continue
                        for ch in range(3):
                            px[o + ch] = max(px[o + ch], int(col[ch] * v + 0.5))
                        px[o + 3] = 255
        if px is not None:
            out[k] = _grow(px, size)
    return out


def _grow(px, size, steps=2):
    """Painted pixels spread into unpainted neighbours (steps rings), looked at only round what's painted."""
    on = [i // 4 for i in range(3, len(px), 4) if px[i]]
    if not on:
        return px
    xs, ys = [i % size for i in on], [i // size for i in on]
    bx0, bx1 = max(0, min(xs) - steps), min(size - 1, max(xs) + steps)
    by0, by1 = max(0, min(ys) - steps), min(size - 1, max(ys) + steps)
    for _ in range(steps):
        src = bytes(px)
        for y in range(by0, by1 + 1):
            row = y * size
            for x in range(bx0, bx1 + 1):
                o = 4 * (row + x)
                if src[o + 3]:
                    continue
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < size and 0 <= ny < size:
                        n = 4 * (ny * size + nx)
                        if src[n + 3]:
                            px[o:o + 3] = src[n:n + 3]
                            px[o + 3] = 254
                            break
    return px


def apply_glow(shapes, fit, path_for, size=GLOW_SIZE):
    """Gives the shapes a glow spot reaches their glow map ('glow' path, 'glow_mult' the brightest spot's); returns
    {path: dds bytes}. path_for(shape index) -> the texture path its glow map is kept at."""
    glows = fit.get('glows') or []
    if not glows:
        return {}
    got = {}
    bright = max(g['bright'] for g in glows)
    for k, px in glow_picture(shapes, glows, size).items():
        path = path_for(k)
        got[path] = dds.compress(dds.encode(size, size, bytes(px)))
        shapes[k]['glow'] = path
        shapes[k]['glow_mult'] = bright
    return got


def light_values(fit):
    """The LIGH record's DATA values for the first light point."""
    li = (fit.get('lights') or [None])[0]
    if not li:
        return {}
    r, g, b = li['colour']
    return {'DATA.radius': li['radius'], 'DATA.r': r, 'DATA.g': g, 'DATA.b': b}

"""Distant-tree pictures (billboards) for trees the game has none for: a plugin's own trees, drawn from their own model
and textures, laid in the world's billboard atlas beside its .lst (treelod.py has the formats).

What the game's look like (Tamriel's tamrieltreelod.dds, measured 6 Dec 2026): a 1024 x 1024 plain 32-bit DDS with its
full chain of smaller copies; each of its 34 kinds of tree (pines and aspens only: no Reach tree, bush or driftwood has
one) a picture about 256 pixels tall, seen from the side, lit, the clear parts coloured as the tree is (so its edges
don't darken as it shrinks). Its .lst size is the tree's in game units: height = the model's top over its own z 0
(TreeAspen01 1,439 → 1,440; TreeAspen03 989 → 995), width = its spread seen from the side; the picture stands on the
tree's foot, centred on it.

Drawn here in plain Python (no numpy: Skyforge's own Python has none): every triangle of the model's solid and cut-out
shapes, seen from the south, nearest wins, cut-outs cut at their own alpha test, each face lit from the south-west and
above (both sides of a leaf card alike), the texture's colour times its corners' colours."""
import math

import dds
import nif

PX = 256                # (Tamriel's: 233-256 pixels tall)
MAX_W = 512
MIN_TOP = 300.0         # (game units: a smaller tree (a bush, a fern) gets no billboard: the game's are trees only)
CUT = 128               # (where a billboard's pixels show, 0-255)
LIGHT = (-0.35, -0.55, 0.76)


def _norm(v):
    m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


L = _norm(LIGHT)


def top_of(shapes):
    """(half width seen from the south, top) of a model's drawn parts over its own z 0."""
    hw, top = 0.0, 0.0
    for s in shapes:
        if s.get('alpha') in ('fx', 'water'):
            continue
        p = s['p']
        for k in range(0, len(p), 3):
            if p[k + 2] >= 0.0:
                hw = max(hw, abs(p[k]))
                top = max(top, p[k + 2])
    return hw, top


def render(read_file, model, px=PX):
    """{'w', 'h' (game units), 'pw', 'ph' (pixels), 'rgba' (rows from the top)} of a tree's model seen from the side,
    or None when it can't be read. read_file(path under Data) -> bytes."""
    try:
        shapes = nif.mesh_from_nif(read_file(model))
    except Exception:
        return None
    hw, top = top_of(shapes)
    if top <= 0 or hw <= 0:
        return None
    W, H = 2.0 * hw, top
    k = min(px / H, MAX_W / W)
    pw, ph = max(4, int(math.ceil(W * k))), max(4, int(math.ceil(H * k)))
    # (drawn at twice the size: a leaf card far smaller than a pixel is mostly missed by one sample a pixel, which
    # thinned an aspen's crown to half the game's own picture; a pixel shows where any of its four does)
    big = bytearray(4 * pw * ph * 4)
    dep = [1e30] * (4 * pw * ph)
    texes = {}
    for s in shapes:
        if s.get('alpha') in ('fx', 'water') or not s.get('i'):
            continue
        t = s.get('tex') or ''
        if t not in texes:
            got = None
            if t:
                try:
                    got = dds.decode(read_file(t), 512)
                except Exception:
                    got = None
            texes[t] = got
        _draw(s, texes[t], big, dep, 2 * pw, 2 * ph, 2 * k, hw, H)
    col = bytearray(pw * ph * 4)
    bw = 2 * pw
    for y in range(ph):
        for x in range(pw):
            n = r = g = b = 0
            for o in ((2 * y * bw + 2 * x) * 4, (2 * y * bw + 2 * x + 1) * 4, ((2 * y + 1) * bw + 2 * x) * 4,
                      ((2 * y + 1) * bw + 2 * x + 1) * 4):
                if big[o + 3]:
                    r += big[o]
                    g += big[o + 1]
                    b += big[o + 2]
                    n += 1
            if n:
                q = (y * pw + x) * 4
                col[q:q + 4] = bytes((r // n, g // n, b // n, 255))
    # (the clear parts take the tree's own mean colour, as the game's do)
    n = r = g = b = 0
    for o in range(0, len(col), 4):
        if col[o + 3]:
            r += col[o]
            g += col[o + 1]
            b += col[o + 2]
            n += 1
    if not n:
        return None
    mean = bytes((r // n, g // n, b // n, 0))
    for o in range(0, len(col), 4):
        if not col[o + 3]:
            col[o:o + 4] = mean
    return {'w': W, 'h': H, 'pw': pw, 'ph': ph, 'rgba': bytes(col)}


def _draw(s, tex, col, dep, pw, ph, k, hw, H):
    p, uv, idx = s['p'], s.get('uv') or [], s['i']
    vc = s.get('c')
    va = s.get('a')
    cut = s.get('alpha') in ('test', 'blend')
    thr = s.get('at', 0.5) if cut else -1.0
    if tex:
        tw, th, tp = tex
    else:
        tw = th = 1
        tp = bytes((128, 128, 128, 255))
    nv = len(p) // 3
    sx = [(p[3 * i] + hw) * k for i in range(nv)]
    sy = [(H - p[3 * i + 2]) * k for i in range(nv)]
    sd = [p[3 * i + 1] for i in range(nv)]
    has_uv = len(uv) >= 2 * nv
    for t in range(0, len(idx) - 2, 3):
        a, b, c = idx[t], idx[t + 1], idx[t + 2]
        if a >= nv or b >= nv or c >= nv:
            continue
        ax, ay, bx, by, cx, cy = sx[a], sy[a], sx[b], sy[b], sx[c], sy[c]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(0, int(min(ax, bx, cx))), min(pw - 1, int(max(ax, bx, cx)))
        y0, y1 = max(0, int(min(ay, by, cy))), min(ph - 1, int(max(ay, by, cy)))
        if x0 > x1 or y0 > y1:
            continue
        # (lit by its face, both sides alike)
        e1 = (p[3 * b] - p[3 * a], p[3 * b + 1] - p[3 * a + 1], p[3 * b + 2] - p[3 * a + 2])
        e2 = (p[3 * c] - p[3 * a], p[3 * c + 1] - p[3 * a + 1], p[3 * c + 2] - p[3 * a + 2])
        nrm = _norm((e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]))
        shade = 0.62 + 0.45 * abs(nrm[0] * L[0] + nrm[1] * L[1] + nrm[2] * L[2])
        inv = 1.0 / area
        da, db, dc = sd[a], sd[b], sd[c]
        if has_uv:
            ua, va_, ub, vb, uc, vcc = uv[2 * a], uv[2 * a + 1], uv[2 * b], uv[2 * b + 1], uv[2 * c], uv[2 * c + 1]
        else:
            ua = va_ = ub = vb = uc = vcc = 0.0
        if vc and len(vc) >= 3 * nv:
            ca = [(vc[3 * a + m] + vc[3 * b + m] + vc[3 * c + m]) / 3.0 for m in range(3)]
        else:
            ca = (1.0, 1.0, 1.0)
        aa = 1.0
        if va and len(va) >= nv:
            aa = (va[a] + va[b] + va[c]) / 3.0
        mr, mg, mb = shade * ca[0], shade * ca[1], shade * ca[2]
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px_ = x + 0.5
                w0 = ((bx - px_) * (cy - py) - (by - py) * (cx - px_)) * inv
                w1 = ((cx - px_) * (ay - py) - (cy - py) * (ax - px_)) * inv
                w2 = 1.0 - w0 - w1
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                d = w0 * da + w1 * db + w2 * dc
                o = y * pw + x
                if d >= dep[o]:
                    continue
                u = w0 * ua + w1 * ub + w2 * uc
                v = w0 * va_ + w1 * vb + w2 * vcc
                tx = int((u - math.floor(u)) * tw) % tw
                ty = int((v - math.floor(v)) * th) % th
                q = (ty * tw + tx) * 4
                if thr >= 0 and tp[q + 3] * aa < thr * 255.0:
                    continue
                dep[o] = d
                o4 = o * 4
                col[o4] = min(255, int(tp[q] * mr))
                col[o4 + 1] = min(255, int(tp[q + 1] * mg))
                col[o4 + 2] = min(255, int(tp[q + 2] * mb))
                col[o4 + 3] = 255


def pack(pictures, base=None, width=1024):
    """An atlas of pictures [{'pw', 'ph', 'rgba'}] (rows of pictures, shelf by shelf) under `base` (w, h, rgba: the
    game's atlas kept whole at the top) when given: (atlas w, h, rgba, [(x, y) of each picture], base's height)."""
    W = max([width] + [pc['pw'] for pc in pictures] + ([base[0]] if base else []))
    y = base[1] if base else 0
    spots, x, shelf = [], 0, 0
    for pc in pictures:
        if x + pc['pw'] > W:
            y, x, shelf = y + shelf, 0, 0
        spots.append((x, y))
        x += pc['pw']
        shelf = max(shelf, pc['ph'])
    need = y + shelf
    H = 1
    while H < need:
        H *= 2
    out = bytearray(W * H * 4)
    if base:
        bw, bh, brgba = base
        for r in range(bh):
            out[r * W * 4:r * W * 4 + bw * 4] = brgba[r * bw * 4:(r + 1) * bw * 4]
    for pc, (sx, sy) in zip(pictures, spots):
        rw = pc['pw'] * 4
        for r in range(pc['ph']):
            o = ((sy + r) * W + sx) * 4
            out[o:o + rw] = pc['rgba'][r * rw:(r + 1) * rw]
    return W, H, bytes(out), spots, (base[1] if base else 0)


def atlas(pictures, base=None):
    """(DDS bytes, [(u0, v0, u1, v1)] of each picture, (u, v) scale for the base's own entries)."""
    W, H, rgba, spots, bh = pack(pictures, base)
    uvs = [(x / float(W), y / float(H), (x + pc['pw']) / float(W), (y + pc['ph']) / float(H))
           for pc, (x, y) in zip(pictures, spots)]
    return dds.encode(W, H, rgba, cut=CUT), uvs, ((base[0] / float(W), bh / float(H)) if base else (1.0, 1.0))


def blank():
    """A picture that shows nothing (a tree whose model couldn't be read keeps its place in the .lst)."""
    return {'w': 1.0, 'h': 1.0, 'pw': 4, 'ph': 4, 'rgba': bytes(64)}


def read_base(data):
    """The game's atlas (a plain 32-bit DDS) as (w, h, rgba), or None."""
    lv = dds._levels_plain(data)
    return lv[0] if lv else None

"""The look of a model brought in from elsewhere (meshtidy.py makes its shape): a picture of its own laid over it, its
carving kept in a normal map, and its collision. Standard library only.

A model with texture coordinates and a picture keeps them. One without (picture-to-3D output is often shape only)
gets a picture of its own: `atlas` cuts the reduced mesh into charts (triangles facing the same one of six sides,
joined), lays each flat as seen from that side and packs them into one square picture; `bake` then paints each pixel
from the chosen texture laid on in the world (from the side it faces, blended at corners, so a stone texture runs on
over the edges) or the model's corner colours, and writes the full model's surface direction there into a normal map:
the carving the reduced mesh no longer has comes back as light and shade.

Normal maps are the game's kind: red the way the picture's u grows, green the way v grows (down the picture,
DirectX's), blue out of the surface; alpha the shine (specular) mask. nifmake gives each corner its frame from the
texture coordinates (_directions); `bake` uses the very same frame, so what is baked is what the game lights.

`normal_from_picture` makes a normal map from any colour picture (its brightness taken as height, Sobel) and
`seamless` makes a picture repeat without a visible join (each way in turn: blended with itself moved by half)."""
import math
from collections import deque

import nifmake


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / ln, v[1] / ln, v[2] / ln) if ln > 0 else (0.0, 0.0, 1.0)


def smooth_normals(p, T, place=None):
    """Area-weighted normals, one a corner, shared by every corner at one place (so a texture seam isn't a crease)."""
    n = len(p) // 3
    if place is None:
        place = list(range(n))
    acc = {}
    for k in range(0, len(T), 3):
        a, b, c = T[k], T[k + 1], T[k + 2]
        A, B, C = p[3 * a:3 * a + 3], p[3 * b:3 * b + 3], p[3 * c:3 * c + 3]
        nm = _cross(_sub(B, A), _sub(C, A))
        for i in (a, b, c):
            s = acc.get(place[i])
            if s is None:
                acc[place[i]] = [nm[0], nm[1], nm[2]]
            else:
                s[0] += nm[0]
                s[1] += nm[1]
                s[2] += nm[2]
    out = []
    for i in range(n):
        out.extend(_unit(acc.get(place[i], (0.0, 0.0, 1.0))))
    return out


# ---------- an atlas: charts from six sides, packed ----------

_AXES = [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]          # (axis, sign) a label


def _frame(label):
    """(right, up) seen from outside the side a label faces: the chart's picture u runs right, v down (-up)."""
    axis, sign = _AXES[label]
    N = [0.0, 0.0, 0.0]
    N[axis] = float(sign)
    W = (0.0, 0.0, 1.0) if axis != 2 else (0.0, 1.0, 0.0)
    if axis == 2 and sign < 0:
        W = (0.0, -1.0, 0.0)
    R = _cross(W, N)
    return R, W


def atlas(m, size=1024, pad=None, place=None):
    """A new mesh (corners split where charts meet) with texture coordinates of its own, no two charts overlapping in
    the picture: {p, i, uv, n, place, charts, fill (share of the picture used), texel (units a pixel)}."""
    p, T = m['p'], m['i']
    nt = len(T) // 3
    if pad is None:
        pad = max(2, size // 256)               # (2 px round each chart at 512, 4 at 1024: the gutter's bleed fills it)
    if place is None:
        import meshtidy
        place, _n = meshtidy.weld(m)
    tn, area = [], []
    for t in range(nt):
        a, b, c = T[3 * t:3 * t + 3]
        nm = _cross(_sub(p[3 * b:3 * b + 3], p[3 * a:3 * a + 3]), _sub(p[3 * c:3 * c + 3], p[3 * a:3 * a + 3]))
        ln = math.sqrt(_dot(nm, nm))
        area.append(ln / 2)
        tn.append((nm[0] / ln, nm[1] / ln, nm[2] / ln) if ln > 0 else (0.0, 0.0, 1.0))

    def best(n):
        ax = max(range(3), key=lambda a: abs(n[a]))
        return 2 * ax + (0 if n[ax] >= 0 else 1)
    label = [best(n) for n in tn]
    # (triangles across each edge)
    edges = {}
    for t in range(nt):
        g = [place[x] for x in T[3 * t:3 * t + 3]]
        for j in range(3):
            a, b = g[j], g[(j + 1) % 3]
            edges.setdefault((a, b) if a < b else (b, a), []).append(t)
    nbr = [[] for _ in range(nt)]
    for lst in edges.values():
        # (an edge of three or more triangles (a non-manifold mesh's) links each pair of them: charts still only take
        # in what faces their way)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                nbr[lst[i]].append(lst[j])
                nbr[lst[j]].append(lst[i])
    # (charts grown from the biggest triangles out over neighbours facing within 60 degrees of the seed's side: a rough
    # carved surface stays in few big charts instead of crumbs)
    chart = [-1] * nt
    charts = []
    for t in sorted(range(nt), key=lambda t: -area[t]):
        if chart[t] >= 0:
            continue
        cid = len(charts)
        lb = label[t]
        axis, sign = _AXES[lb]
        chart[t] = cid
        q, members = deque([t]), []
        while q:
            x = q.popleft()
            members.append(x)
            for o in nbr[x]:
                if chart[o] < 0 and tn[o][axis] * sign > 0.5:
                    chart[o] = cid
                    q.append(o)
        charts.append((lb, members))
    # (a chart of one or two triangles joins a neighbouring chart it faces at all: fewer islands to pack)
    for cid, (lb, members) in enumerate(charts):
        if len(members) > 2:
            continue
        for t in members:
            for o in nbr[t]:
                oc = chart[o]
                if oc != cid and len(charts[oc][1]) > 2:
                    axis, sign = _AXES[charts[oc][0]]
                    if all(tn[x][axis] * sign > 0.15 for x in members):
                        charts[oc][1].extend(members)
                        for x in members:
                            chart[x] = oc
                        charts[cid] = (lb, [])
                        break
            if not charts[cid][1]:
                break
    charts = [c for c in charts if c[1]]
    for cid, (_lb, members) in enumerate(charts):
        for t in members:
            chart[t] = cid
    # (each chart flat as seen from its side; its corners: one per place in it)
    flat = []
    total = 0.0
    bases = []
    for lb, members in charts:
        R, W = _frame(lb)
        for turn in (False, True):
            if turn:
                R, W = (-W[0], -W[1], -W[2]), R      # (a quarter turn, never a mirror: the frames stay right)
            pts = {}
            for t in members:
                for x in T[3 * t:3 * t + 3]:
                    g = place[x]
                    if g not in pts:
                        P = p[3 * x:3 * x + 3]
                        pts[g] = (_dot(P, R), -_dot(P, W), x)
            us = [v[0] for v in pts.values()]
            vs = [v[1] for v in pts.values()]
            u0, v0 = min(us), min(vs)
            w, h = max(us) - u0, max(vs) - v0
            if w >= h:                              # (charts lie on their long side: the shelves pack evenly)
                break
        bases.append((R, W))
        flat.append((pts, u0, v0, w, h))
        total += (w + 1e-9) * (h + 1e-9)
    # (packed in shelves, tallest first: the biggest scale that fits, found by halving the gap between one that fits
    # and one that doesn't)
    order = sorted(range(len(flat)), key=lambda c: -flat[c][4])

    def pack(scale):
        """Skyline packing: each chart, tallest first, where its bottom lands lowest on what's placed (ties: left)."""
        at = [None] * len(flat)
        sky = [(0, 0, size)]                    # (x, height, width) along the top of what's placed
        for c in order:
            w = int(math.ceil(flat[c][3] * scale)) + 2 * pad
            h = int(math.ceil(flat[c][4] * scale)) + 2 * pad
            if w > size:
                return None
            best = None
            for i in range(len(sky)):
                x = sky[i][0]
                if x + w > size:
                    break
                top, span, j = 0, 0, i
                while span < w:
                    top = max(top, sky[j][1])
                    span += sky[j][2]
                    j += 1
                if top + h <= size and (best is None or top < best[1]):
                    best = (x, top)
            if best is None:
                return None
            x, y = best
            at[c] = (x + pad, y + pad)
            new, x1 = [], x + w
            for sx, sy, sw in sky:
                if sx + sw <= x or sx >= x1:
                    new.append((sx, sy, sw))
                    continue
                if sx < x:
                    new.append((sx, sy, x - sx))
                if sx + sw > x1:
                    new.append((x1, sy, sx + sw - x1))
            new.append((x, y + h, w))
            new.sort()
            sky = []
            for seg in new:                     # (neighbours at one height joined)
                if sky and sky[-1][1] == seg[1] and sky[-1][0] + sky[-1][2] == seg[0]:
                    sky[-1] = (sky[-1][0], seg[1], sky[-1][2] + seg[2])
                else:
                    sky.append(seg)
        return at
    hi = math.sqrt(size * size / max(total, 1e-12))
    lo = None
    s_try = hi * 0.6
    for _try in range(60):
        if pack(s_try):
            lo = s_try
            break
        s_try *= 0.8
    if lo is None:
        raise ValueError('The model\'s pieces don\'t fit in one picture: give it more pixels or fewer triangles.')
    for _try in range(14):
        mid = (lo + hi) / 2
        if pack(mid):
            lo = mid
        else:
            hi = mid
    scale = lo
    at = pack(scale)
    used = sum((f[3] * scale) * (f[4] * scale) for f in flat) / (size * size)
    # (the new mesh; each chart's map from a world point to the picture kept for the bake)
    out_p, out_uv, out_i, out_place, maps = [], [], [], [], []
    corner = {}
    for c, (lb, members) in enumerate(charts):
        pts, u0, v0, _w, _h = flat[c]
        ox, oy = at[c]
        R, W = bases[c]
        maps.append((R, W, u0, v0, ox, oy, scale))
        for t in members:
            for x in T[3 * t:3 * t + 3]:
                g = place[x]
                k = (g, c)
                if k not in corner:
                    corner[k] = len(out_place)
                    u, v, src = pts[g]
                    out_p.extend(p[3 * src:3 * src + 3])
                    out_uv.extend(((ox + (u - u0) * scale) / size, (oy + (v - v0) * scale) / size))
                    out_place.append(g)
                out_i.append(corner[k])
    out = {'p': out_p, 'i': out_i, 'uv': out_uv, 'place': out_place, 'charts': len(charts), 'fill': round(used, 3),
           'texel': 1.0 / scale, 'maps': maps, 'size': size,
           'tchart': [c for c in range(len(charts)) for _t in charts[c][1]]}
    out['n'] = _edge_normals(p, T, place, tn, area, chart, corner, len(out_place))
    if m.get('part'):
        out['part'] = [m['part'][t] for c in range(len(charts)) for t in charts[c][1]]
    return out


def _edge_normals(p, T, place, tn, area, chart, corner, n):
    """A corner's normal: its chart's triangles round its place, and the other charts' that face within 60 degrees of
    them. So a chart's border over a smooth surface shades smooth, and one along a sharp edge (a block's corner, a
    carved band) stays sharp: the shading splits only where the picture does."""
    round_ = {}
    for t in range(len(T) // 3):
        for x in T[3 * t:3 * t + 3]:
            round_.setdefault(place[x], []).append(t)
    out = [0.0] * (3 * n)
    for (g, c), k in corner.items():
        own = [0.0, 0.0, 0.0]
        for t in round_[g]:
            if chart[t] == c:
                for a in range(3):
                    own[a] += tn[t][a] * area[t]
        mine = _unit(own)
        acc = list(own)
        for t in round_[g]:
            if chart[t] != c and _dot(tn[t], mine) > 0.5:
                for a in range(3):
                    acc[a] += tn[t][a] * area[t]
        out[3 * k:3 * k + 3] = _unit(acc)
    return out


# ---------- baking: the full model projected onto the reduced one's picture ----------

def _closest_on_tri(P, A, B, C):
    """The point of triangle ABC nearest P (Ericson, Real-Time Collision Detection 5.1.5)."""
    ab, ac, ap = _sub(B, A), _sub(C, A), _sub(P, A)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return A
    bp = _sub(P, B)
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return B
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1 - d3)
        return (A[0] + v * ab[0], A[1] + v * ab[1], A[2] + v * ab[2])
    cp = _sub(P, C)
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return C
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return (A[0] + w * ac[0], A[1] + w * ac[1], A[2] + w * ac[2])
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return (B[0] + w * (C[0] - B[0]), B[1] + w * (C[1] - B[1]), B[2] + w * (C[2] - B[2]))
    den = 1.0 / (va + vb + vc)
    v, w = vb * den, vc * den
    return (A[0] + ab[0] * v + ac[0] * w, A[1] + ab[1] * v + ac[1] * w, A[2] + ab[2] * v + ac[2] * w)


def _nearest_charts(low, hp):
    """For each of the full model's corners, the chart of the reduced model's triangle nearest it."""
    p, T, tch = low['p'], low['i'], low['tchart']
    nt = len(T) // 3
    tot = 0.0
    for t in range(min(nt, 3000)):
        a, b = T[3 * t], T[3 * t + 1]
        tot += math.dist(p[3 * a:3 * a + 3], p[3 * b:3 * b + 3])
    cell = max(1e-6, 2.0 * tot / max(1, min(nt, 3000)))
    inv = 1.0 / cell
    grid = {}
    for t in range(nt):
        cx = sum(p[3 * T[3 * t + j]] for j in range(3)) / 3
        cy = sum(p[3 * T[3 * t + j] + 1] for j in range(3)) / 3
        cz = sum(p[3 * T[3 * t + j] + 2] for j in range(3)) / 3
        grid.setdefault((math.floor(cx * inv), math.floor(cy * inv), math.floor(cz * inv)), []).append(t)
    tri = [(tuple(p[3 * T[3 * t]:3 * T[3 * t] + 3]), tuple(p[3 * T[3 * t + 1]:3 * T[3 * t + 1] + 3]),
            tuple(p[3 * T[3 * t + 2]:3 * T[3 * t + 2] + 3])) for t in range(nt)]
    out = []
    for k in range(len(hp) // 3):
        P = (hp[3 * k], hp[3 * k + 1], hp[3 * k + 2])
        ix, iy, iz = math.floor(P[0] * inv), math.floor(P[1] * inv), math.floor(P[2] * inv)
        # (the point's own cell first, widening only while nothing is found: which chart matters, not the exact
        # nearest triangle, and a near miss is put right by the bake's nearest-surface test)
        best, bt = None, -1
        r = 0
        while bt < 0 and r <= 6:
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if r > 0 and max(abs(dx), abs(dy), abs(dz)) < r:
                            continue
                        for t in grid.get((ix + dx, iy + dy, iz + dz), ()):
                            q = _closest_on_tri(P, *tri[t])
                            d = (q[0] - P[0]) ** 2 + (q[1] - P[1]) ** 2 + (q[2] - P[2]) ** 2
                            if best is None or d < best:
                                best, bt = d, t
            r += 1
        out.append(tch[bt] if bt >= 0 else -1)
    return out


def _cavity(p, T, nm):
    """A corner's hollowness: how far its neighbours rise above it along its normal (in edges), smoothed twice.
    Above 0 in a groove or crease, below on a ridge."""
    n = len(p) // 3
    import meshtidy
    place, ng = meshtidy.weld({'p': p, 'i': T})
    nb = [set() for _ in range(ng)]
    for k in range(0, len(T), 3):
        a, b, c = place[T[k]], place[T[k + 1]], place[T[k + 2]]
        nb[a].update((b, c))
        nb[b].update((a, c))
        nb[c].update((a, b))
    pos = [None] * ng
    nrm = [None] * ng
    for i in range(n):
        if pos[place[i]] is None:
            pos[place[i]] = (p[3 * i], p[3 * i + 1], p[3 * i + 2])
            nrm[place[i]] = (nm[3 * i], nm[3 * i + 1], nm[3 * i + 2])
    cav = [0.0] * ng
    for g in range(ng):
        if not nb[g]:
            continue
        P, N = pos[g], nrm[g]
        sx = sy = sz = el = 0.0
        for o in nb[g]:
            q = pos[o]
            sx += q[0]
            sy += q[1]
            sz += q[2]
            el += math.dist(P, q)
        k = len(nb[g])
        cav[g] = ((sx / k - P[0]) * N[0] + (sy / k - P[1]) * N[1] + (sz / k - P[2]) * N[2]) / max(el / k, 1e-9)
    for _ in range(2):
        cav = [(cav[g] + sum(cav[o] for o in nb[g])) / (1 + len(nb[g])) for g in range(ng)]
    return [cav[place[i]] for i in range(n)]


def _sample(tex, u, v):
    w, h, px = tex
    o = ((int(v * h) % h) * w + int(u * w) % w) * 4
    return px[o], px[o + 1], px[o + 2]


def bake(low, high, size, texture=None, tex_units=128.0, colour=(0.55, 0.53, 0.5), shine=40, progress=None,
         crevices=0.6, strength=1.0):
    """(colour RGBA, normal-map RGBA) pictures size x size for the atlased mesh `low` (atlas()'s, its charts' maps
    kept) from the full model `high` ({p, i, c?}). Each of the full model's triangles is drawn into the chart its
    corners lie nearest, through that chart's own map, so every pixel gets the full surface right over it (the
    nearest one to the reduced surface where it folds): its direction into the normal map, in the very frame nifmake
    gives the corners. The colour: texture (w, h, RGBA bytes) laid on in the world a repeat every tex_units (its
    pattern at `strength` 0-1: lower blends it toward its own average colour, so a busy picture doesn't hide the
    carving), else the
    full model's corner colours, else `colour`; shaded darker in grooves and hollows (crevices 0-1): by how far the
    full surface lies below the reduced one, and by how hollow it is round each corner. shine: the normal map's
    alpha (the game's shine mask)."""
    from array import array
    say = progress or (lambda share: None)
    p, T, UV, NM = low['p'], low['i'], low['uv'], low['n']
    tch, maps = low['tchart'], low['maps']
    scale_px = size / float(low.get('size') or size)
    tg, bt = nifmake._directions(p, UV, T, NM)
    N = size * size
    nt = len(T) // 3
    # 1. the reduced model drawn into the picture: each pixel's triangle and where in it
    owner = array('i', [-1]) * N
    b0 = array('f', [0.0]) * N
    b1 = array('f', [0.0]) * N
    for t in range(nt):
        a, b, c = T[3 * t:3 * t + 3]
        xa, ya, xb, yb, xc, yc = (UV[2 * a] * size, UV[2 * a + 1] * size, UV[2 * b] * size, UV[2 * b + 1] * size,
                                  UV[2 * c] * size, UV[2 * c + 1] * size)
        den = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
        if abs(den) < 1e-12:
            continue
        inv = 1.0 / den
        for y in range(max(0, int(min(ya, yb, yc))), min(size - 1, int(max(ya, yb, yc))) + 1):
            py = y + 0.5
            for x in range(max(0, int(min(xa, xb, xc))), min(size - 1, int(max(xa, xb, xc))) + 1):
                px_ = x + 0.5
                l0 = ((yb - yc) * (px_ - xc) + (xc - xb) * (py - yc)) * inv
                l1 = ((yc - ya) * (px_ - xc) + (xa - xc) * (py - yc)) * inv
                if l0 < -1e-4 or l1 < -1e-4 or l0 + l1 > 1.0001:
                    continue
                k = y * size + x
                if owner[k] < 0:
                    owner[k], b0[k], b1[k] = t, l0, l1
    say(0.1)
    # 2. the full model drawn over it, chart by chart
    hp, hT = high['p'], high['i']
    hn = smooth_normals(hp, hT, __import__('meshtidy').weld(high)[0])
    hcav = _cavity(hp, hT, hn)
    hcol = high.get('c') if not texture else None
    near = _nearest_charts(low, hp)
    say(0.3)
    lpl = []                                        # (each reduced triangle's plane: n, d)
    for t in range(nt):
        A, B, C = (p[3 * x:3 * x + 3] for x in T[3 * t:3 * t + 3])
        nn = _unit(_cross(_sub(B, A), _sub(C, A)))
        lpl.append((nn, _dot(nn, A)))
    b = [min(hp[a::3]) for a in range(3)] + [max(hp[a::3]) for a in range(3)]
    far = 0.06 * max(b[3] - b[0], b[4] - b[1], b[5] - b[2])
    best = array('f', [far]) * N
    depth = array('f', [0.0]) * N
    gn = array('f', [0.0]) * (3 * N)
    gc = array('f', [0.0]) * N
    gcol = array('f', [0.0]) * (3 * N) if hcol else None
    hit = bytearray(N)
    nh = len(hT) // 3
    for t in range(nh):
        if t % 5000 == 0:
            say(0.3 + 0.5 * t / max(1, nh))
        ia, ib, ic = hT[3 * t:3 * t + 3]
        cs = {near[ia], near[ib], near[ic]}
        cs.discard(-1)
        A, B, C = hp[3 * ia:3 * ia + 3], hp[3 * ib:3 * ib + 3], hp[3 * ic:3 * ic + 3]
        for ch in cs:
            R, W, u0, v0, ox, oy, sc = maps[ch]
            f = sc * scale_px
            pts = [((ox + (_dot(Q, R) - u0) * sc) * scale_px, (oy + (-_dot(Q, W) - v0) * sc) * scale_px) for Q in (A, B, C)]
            (xa, ya), (xb, yb), (xc, yc) = pts
            den = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
            if abs(den) < 1e-12 * f * f:
                continue
            inv = 1.0 / den
            for y in range(max(0, int(min(ya, yb, yc))), min(size - 1, int(max(ya, yb, yc))) + 1):
                py = y + 0.5
                for x in range(max(0, int(min(xa, xb, xc))), min(size - 1, int(max(xa, xb, xc))) + 1):
                    k = y * size + x
                    o = owner[k]
                    if o < 0 or tch[o] != ch:
                        continue
                    px_ = x + 0.5
                    l0 = ((yb - yc) * (px_ - xc) + (xc - xb) * (py - yc)) * inv
                    l1 = ((yc - ya) * (px_ - xc) + (xa - xc) * (py - yc)) * inv
                    l2 = 1.0 - l0 - l1
                    if l0 < -0.02 or l1 < -0.02 or l2 < -0.02:
                        continue
                    Ph = (A[0] * l0 + B[0] * l1 + C[0] * l2, A[1] * l0 + B[1] * l1 + C[1] * l2,
                          A[2] * l0 + B[2] * l1 + C[2] * l2)
                    nn, dd = lpl[o]
                    d = _dot(nn, Ph) - dd
                    if abs(d) >= best[k]:
                        continue
                    best[k] = abs(d)
                    depth[k] = d
                    hit[k] = 1
                    for a in range(3):
                        gn[3 * k + a] = hn[3 * ia + a] * l0 + hn[3 * ib + a] * l1 + hn[3 * ic + a] * l2
                    gc[k] = hcav[ia] * l0 + hcav[ib] * l1 + hcav[ic] * l2
                    if gcol is not None:
                        for a in range(3):
                            gcol[3 * k + a] = hcol[4 * ia + a] * l0 + hcol[4 * ib + a] * l1 + hcol[4 * ic + a] * l2
    say(0.8)
    # 3. each pixel: its direction in the reduced surface's frame; its colour, shaded in hollows
    hits = [k for k in range(N) if hit[k]]
    dscale = 2.0 * (sum(abs(depth[k]) for k in hits) / len(hits)) if hits else 1.0
    cscale = 2.0 * (sum(abs(gc[k]) for k in hits) / len(hits)) if hits else 1.0
    col = bytearray(N * 4)
    nrm = bytearray(N * 4)
    filled = bytearray(N)
    base = tuple(int(255 * c) for c in colour)
    ts = 1.0 / tex_units
    strength = max(0.0, min(1.0, float(strength)))
    if texture:
        tw, th, tpx = texture
        step = max(1, (tw * th) // 65536)
        avg = [sum(tpx[c::4 * step]) / len(tpx[c::4 * step]) for c in range(3)]
    for k in range(N):
        t = owner[k]
        if t < 0:
            continue
        filled[k] = 1
        l0, l1 = b0[k], b1[k]
        l2 = 1.0 - l0 - l1
        a, b_, c = T[3 * t:3 * t + 3]
        P = (p[3 * a] * l0 + p[3 * b_] * l1 + p[3 * c] * l2, p[3 * a + 1] * l0 + p[3 * b_ + 1] * l1 + p[3 * c + 1] * l2,
             p[3 * a + 2] * l0 + p[3 * b_ + 2] * l1 + p[3 * c + 2] * l2)
        Nn = _unit((NM[3 * a] * l0 + NM[3 * b_] * l1 + NM[3 * c] * l2, NM[3 * a + 1] * l0 + NM[3 * b_ + 1] * l1 + NM[3 * c + 1] * l2,
                    NM[3 * a + 2] * l0 + NM[3 * b_ + 2] * l1 + NM[3 * c + 2] * l2))
        Va, Vb, Vc, Ua, Ub, Uc = tg[a], tg[b_], tg[c], bt[a], bt[b_], bt[c]
        V = (Va[0] * l0 + Vb[0] * l1 + Vc[0] * l2, Va[1] * l0 + Vb[1] * l1 + Vc[1] * l2, Va[2] * l0 + Vb[2] * l1 + Vc[2] * l2)
        U = (Ua[0] * l0 + Ub[0] * l1 + Uc[0] * l2, Ua[1] * l0 + Ub[1] * l1 + Uc[1] * l2, Ua[2] * l0 + Ub[2] * l1 + Uc[2] * l2)
        if hit[k]:
            H = _unit((gn[3 * k], gn[3 * k + 1], gn[3 * k + 2]))
            # (hollowness leads; depth below the reduced surface adds only past half its usual size, or broad
            # faces lying a little under it would darken in patches)
            occ = min(1.0, max(0.0, gc[k] / cscale) * 0.8 + max(0.0, -depth[k] / dscale - 0.5) * 0.5)
        else:
            H, occ = Nn, 0.0
        r, g, bl = _unit((_dot(H, U), _dot(H, V), _dot(H, Nn)))
        o = 4 * k
        nrm[o] = int((r + 1) * 127.5)
        nrm[o + 1] = int((g + 1) * 127.5)
        nrm[o + 2] = int((max(bl, 0.0) + 1) * 127.5)
        nrm[o + 3] = shine
        if texture:
            # (laid on from the three sides, blended by how much the full surface faces each)
            wx, wy, wz = H[0] ** 4, H[1] ** 4, H[2] ** 4
            s = wx + wy + wz
            cr = cg = cb = 0.0
            if wx > 0.01 * s:
                q = _sample(texture, P[1] * ts * (1 if H[0] >= 0 else -1), -P[2] * ts)
                cr += q[0] * wx
                cg += q[1] * wx
                cb += q[2] * wx
            if wy > 0.01 * s:
                q = _sample(texture, -P[0] * ts * (1 if H[1] >= 0 else -1), -P[2] * ts)
                cr += q[0] * wy
                cg += q[1] * wy
                cb += q[2] * wy
            if wz > 0.01 * s:
                q = _sample(texture, P[0] * ts, -P[1] * ts * (1 if H[2] >= 0 else -1))
                cr += q[0] * wz
                cg += q[1] * wz
                cb += q[2] * wz
            cr, cg, cb = cr / s, cg / s, cb / s
            if strength < 1.0:
                cr = avg[0] + (cr - avg[0]) * strength
                cg = avg[1] + (cg - avg[1]) * strength
                cb = avg[2] + (cb - avg[2]) * strength
        elif gcol is not None and hit[k]:
            cr, cg, cb = (min(255.0, gcol[3 * k + a] * 255) for a in range(3))
        else:
            cr, cg, cb = base
        sh = 1.0 - crevices * 0.75 * occ
        col[o], col[o + 1], col[o + 2], col[o + 3] = int(cr * sh), int(cg * sh), int(cb * sh), 255
    say(0.95)
    # (the gaps between charts filled from the nearest painted pixel, so smaller copies don't bleed the background in)
    _bleed(size, filled, (col, nrm), 12)
    return col, nrm


def _bleed(size, filled, pics, most):
    q = deque(k for k in range(size * size) if filled[k])
    dist = bytearray(filled)
    rounds = 0
    while q and rounds < most:
        rounds += 1
        nxt = deque()
        for k in q:
            y, x = divmod(k, size)
            for kk in ((k - 1) if x > 0 else -1, (k + 1) if x < size - 1 else -1, k - size, k + size):
                if 0 <= kk < size * size and not dist[kk]:
                    dist[kk] = 1
                    for pic in pics:
                        pic[4 * kk:4 * kk + 4] = pic[4 * k:4 * k + 4]
                    nxt.append(kk)
        q = nxt
    # (what's still empty: the colour picture's average colour, the normal map flat)
    n = sum(filled) or 1
    first = pics[0]
    chans = [first[c::4] for c in range(3)]
    avg = bytes(sum(v for v, f in zip(ch, filled) if f) // n for ch in chans) + b'\xff'
    for k in range(size * size):
        if not dist[k]:
            for pic in pics:
                pic[4 * k:4 * k + 4] = avg if pic is first else b'\x80\x80\xff' + bytes((pic[3],))


# ---------- pictures ----------

def resize(w, h, px, nw, nh):
    """RGBA bytes made nw x nh (box average down, nearest up)."""
    if (w, h) == (nw, nh):
        return bytes(px)
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        sy0, sy1 = y * h // nh, max(y * h // nh + 1, (y + 1) * h // nh)
        for x in range(nw):
            sx0, sx1 = x * w // nw, max(x * w // nw + 1, (x + 1) * w // nw)
            acc = [0, 0, 0, 0]
            n = 0
            for yy in range(sy0, sy1):
                row = yy * w
                for xx in range(sx0, sx1):
                    o = (row + xx) * 4
                    acc[0] += px[o]
                    acc[1] += px[o + 1]
                    acc[2] += px[o + 2]
                    acc[3] += px[o + 3]
                    n += 1
            o = (y * nw + x) * 4
            out[o:o + 4] = bytes(v // n for v in acc)
    return bytes(out)


def game_size(w, h, most=2048):
    """The nearest power-of-two size at most `most` across (what the game's textures are)."""
    f = lambda v: max(4, min(most, 1 << max(0, round(math.log2(max(v, 1))))))
    return f(w), f(h)


def normal_from_picture(w, h, px, strength=2.0, shine=40, wrap=True):
    """A normal map (RGBA bytes, the game's kind) from a colour picture: its brightness taken as height."""
    lum = [0.0] * (w * h)
    for k in range(w * h):
        o = 4 * k
        lum[k] = (0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2]) / 255.0
    out = bytearray(w * h * 4)
    s = strength
    for y in range(h):
        ym = (y - 1) % h if wrap else max(0, y - 1)
        yp = (y + 1) % h if wrap else min(h - 1, y + 1)
        r0, r1, r2 = ym * w, y * w, yp * w
        for x in range(w):
            xm = (x - 1) % w if wrap else max(0, x - 1)
            xp = (x + 1) % w if wrap else min(w - 1, x + 1)
            # (Sobel: how fast the height grows to the right (u) and down (v))
            du = (lum[r0 + xp] + 2 * lum[r1 + xp] + lum[r2 + xp]) - (lum[r0 + xm] + 2 * lum[r1 + xm] + lum[r2 + xm])
            dv = (lum[r2 + xm] + 2 * lum[r2 + x] + lum[r2 + xp]) - (lum[r0 + xm] + 2 * lum[r0 + x] + lum[r0 + xp])
            nx, ny, nz = -du * s, -dv * s, 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            o = 4 * (r1 + x)
            out[o] = int((nx / ln + 1) * 127.5)
            out[o + 1] = int((ny / ln + 1) * 127.5)
            out[o + 2] = int((nz / ln + 1) * 127.5)
            out[o + 3] = shine
    return bytes(out)


def flip_green(px):
    """A normal map made the other kind (OpenGL's green up <-> DirectX's green down): glTF's are OpenGL's."""
    out = bytearray(px)
    out[1::4] = bytes(255 - v for v in px[1::4])
    return bytes(out)


def seamless(w, h, px, share=0.25):
    """The picture made to repeat without a visible join: across, then down, it's blended with itself moved by half,
    the moved copy showing near the edges (where the plain one meets its next repeat) and the plain one in the middle
    (where the moved copy's join is). share: how far in from each edge the blend reaches (0.05-0.5)."""
    share = max(0.05, min(0.5, share))
    cur = bytearray(px)

    def ramp(i, n):
        d = min(i + 0.5, n - i - 0.5) / (n * share)
        if d >= 1:
            return 1.0
        return d * d * (3 - 2 * d)
    # (across)
    out = bytearray(len(cur))
    wx = [ramp(x, w) for x in range(w)]
    for y in range(h):
        row = y * w
        for x in range(w):
            a = wx[x]
            o, o2 = 4 * (row + x), 4 * (row + (x + w // 2) % w)
            for c in range(4):
                out[o + c] = int(cur[o + c] * a + cur[o2 + c] * (1 - a) + 0.5)
    cur = out
    out = bytearray(len(cur))
    for y in range(h):
        a = ramp(y, h)
        row, row2 = y * w, ((y + h // 2) % h) * w
        for x in range(w):
            o, o2 = 4 * (row + x), 4 * (row2 + x)
            for c in range(4):
                out[o + c] = int(cur[o + c] * a + cur[o2 + c] * (1 - a) + 0.5)
    return bytes(out)


# ---------- collision ----------

def _directions(n=42):
    out = []
    g = math.pi * (3 - math.sqrt(5))
    for k in range(n):
        z = 1 - 2 * (k + 0.5) / n
        r = math.sqrt(max(0.0, 1 - z * z))
        out.append((r * math.cos(g * k), r * math.sin(g * k), z))
    return out + [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]


def hulls(p, count=1, material='stone', most=40):
    """Convex solids round the model for nifmake: `count` of them, slabs along its longest side (each a little into the
    next, so nothing falls between them), each round the points in it as seen from 48 directions (at most `most`
    corners, as nifmake takes them)."""
    n = len(p) // 3
    lo = [min(p[a::3]) for a in range(3)]
    hi = [max(p[a::3]) for a in range(3)]
    axis = max(range(3), key=lambda a: hi[a] - lo[a])
    count = max(1, min(8, int(count)))
    span = hi[axis] - lo[axis]
    dirs = _directions()
    out = []
    for k in range(count):
        a0 = lo[axis] + span * k / count - (span * 0.02 if k else 1)
        a1 = lo[axis] + span * (k + 1) / count + (span * 0.02 if k < count - 1 else 1)
        pts = [p[3 * i:3 * i + 3] for i in range(n) if a0 <= p[3 * i + axis] <= a1]
        if len(pts) < 4:
            continue
        pick = []
        for d in dirs:
            q = max(pts, key=lambda v: v[0] * d[0] + v[1] * d[1] + v[2] * d[2])
            if all(math.dist(q, r) > 0.5 for r in pick):
                pick.append(tuple(q))
        pick = pick[:most]
        if len(pick) >= 4:
            out.append({'points': pick, 'material': material})
    return out

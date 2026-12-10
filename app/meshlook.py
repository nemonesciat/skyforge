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


def atlas(m, size=1024, pad=4, place=None):
    """A new mesh (corners split where charts meet) with texture coordinates of its own, no two charts overlapping in
    the picture: {p, i, uv, n, place, charts, fill (share of the picture used), texel (units a pixel)}."""
    p, T = m['p'], m['i']
    nt = len(T) // 3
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
    # (each chart flat as seen from its side; its corners: one per place in it)
    flat = []
    total = 0.0
    for lb, members in charts:
        R, W = _frame(lb)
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
        flat.append((pts, u0, v0, w, h))
        total += (w + 1e-9) * (h + 1e-9)
    # (packed in shelves, tallest first; the scale shrunk until everything fits)
    order = sorted(range(len(flat)), key=lambda c: -flat[c][4])
    scale = math.sqrt(size * size * 0.6 / max(total, 1e-12))
    for _try in range(40):
        at = [None] * len(flat)
        x = y = shelf = pad
        ok = True
        for c in order:
            w = flat[c][3] * scale + 2 * pad
            h = flat[c][4] * scale + 2 * pad
            if w > size:
                ok = False
                break
            if x + w > size:
                x, y, shelf = 0, y + shelf, 0
            if y + h > size:
                ok = False
                break
            at[c] = (x + pad, y + pad)
            x += w
            shelf = max(shelf, h)
        if ok:
            break
        scale *= 0.93
    else:
        raise ValueError('The model\'s pieces don\'t fit in one picture: give it more pixels or fewer triangles.')
    used = sum((f[3] * scale) * (f[4] * scale) for f in flat) / (size * size)
    # (the new mesh)
    out_p, out_uv, out_i, out_place = [], [], [], []
    corner = {}
    for c, (lb, members) in enumerate(charts):
        pts, u0, v0, _w, _h = flat[c]
        ox, oy = at[c]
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
           'texel': 1.0 / scale}
    out['n'] = smooth_normals(out_p, out_i, out_place)
    if m.get('part'):
        out['part'] = [m['part'][t] for c in range(len(charts)) for t in charts[c][1]]
    return out


# ---------- the full model's surface, looked up by place ----------

class _Field:
    """The full model's normals (and colours) summed in cells about a corner's spacing across; looked up blended from
    the eight cells round a point (trilinear), or searched along a direction when the point is off the surface."""

    def __init__(self, p, T, colours=None):
        n = len(p) // 3
        nm = smooth_normals(p, T)
        tot, cnt = 0.0, 0
        for k in range(0, min(len(T), 30000), 3):
            a, b = T[k], T[k + 1]
            tot += math.dist(p[3 * a:3 * a + 3], p[3 * b:3 * b + 3])
            cnt += 1
        self.cell = max(1e-6, 1.25 * tot / max(cnt, 1))
        inv = 1.0 / self.cell
        self.inv = inv
        cells = {}
        for i in range(n):
            # (a corner adds to the eight cells round it, weighted as it lies, so looking up is smooth)
            fx, fy, fz = p[3 * i] * inv - 0.5, p[3 * i + 1] * inv - 0.5, p[3 * i + 2] * inv - 0.5
            ix, iy, iz = math.floor(fx), math.floor(fy), math.floor(fz)
            k = (ix, iy, iz)
            s = cells.get(k)
            if s is None:
                s = cells[k] = [0.0] * (7 if colours else 3)
            s[0] += nm[3 * i]
            s[1] += nm[3 * i + 1]
            s[2] += nm[3 * i + 2]
            if colours:
                s[3] += colours[4 * i]
                s[4] += colours[4 * i + 1]
                s[5] += colours[4 * i + 2]
                s[6] += 1.0
        self.cells = cells
        self.colours = bool(colours)

    def at(self, P, N):
        """(normal, colour or None) of the full model near P; searched along +-N (half a cell a step) when nothing is
        within a cell of P. None when nothing is found."""
        inv, cells = self.inv, self.cells
        for step in (0, 1, -1, 2, -2, 3, -3, 4, -4, 6, -6):
            x = P[0] + N[0] * step * 0.5 * self.cell
            y = P[1] + N[1] * step * 0.5 * self.cell
            z = P[2] + N[2] * step * 0.5 * self.cell
            fx, fy, fz = x * inv - 0.5, y * inv - 0.5, z * inv - 0.5
            ix, iy, iz = math.floor(fx), math.floor(fy), math.floor(fz)
            dx, dy, dz = fx - ix, fy - iy, fz - iz
            sx = sy = sz = 0.0
            cr = cg = cb = cn = 0.0
            got = False
            for ox, wx in ((0, 1 - dx), (1, dx)):
                for oy, wy in ((0, 1 - dy), (1, dy)):
                    for oz, wz in ((0, 1 - dz), (1, dz)):
                        s = cells.get((ix + ox, iy + oy, iz + oz))
                        if s is not None:
                            w = wx * wy * wz
                            # (only the side facing the way the reduced surface faces: a thin part's far side isn't mixed in)
                            if s[0] * N[0] + s[1] * N[1] + s[2] * N[2] < 0:
                                continue
                            sx += s[0] * w
                            sy += s[1] * w
                            sz += s[2] * w
                            if self.colours:
                                cr += s[3] * w
                                cg += s[4] * w
                                cb += s[5] * w
                                cn += s[6] * w
                            got = True
            if got and (sx or sy or sz):
                ln = math.sqrt(sx * sx + sy * sy + sz * sz)
                col = (cr / cn, cg / cn, cb / cn) if cn > 0 else None
                return (sx / ln, sy / ln, sz / ln), col
        return None, None


def _sample(tex, u, v):
    w, h, px = tex
    o = ((int(v * h) % h) * w + int(u * w) % w) * 4
    return px[o], px[o + 1], px[o + 2]


def bake(low, high, size, texture=None, tex_units=128.0, colour=(0.55, 0.53, 0.5), shine=40, progress=None):
    """(colour RGBA, normal-map RGBA) pictures size x size for the atlased mesh `low` ({p, i, uv, n}) from the full
    model `high` ({p, i, c?}). texture: (w, h, RGBA bytes) laid on in the world, a repeat every tex_units; else the
    full model's corner colours; else `colour`. shine: the normal map's alpha (the game's shine mask), 0-255."""
    p, T, UV, NM = low['p'], low['i'], low['uv'], low['n']
    field = _Field(high['p'], high['i'], high.get('c') if not texture else None)
    tg, bt = nifmake._directions(p, UV, T, NM)          # (the game's frame: v's direction, u's direction a corner)
    col = bytearray(size * size * 4)
    nrm = bytearray(size * size * 4)
    filled = bytearray(size * size)
    base = tuple(int(255 * c) for c in colour)
    ts = 1.0 / tex_units
    nt = len(T) // 3
    for t in range(nt):
        if progress and t % 400 == 0:
            progress(t / nt)
        a, b, c = T[3 * t:3 * t + 3]
        xa, ya = UV[2 * a] * size, UV[2 * a + 1] * size
        xb, yb = UV[2 * b] * size, UV[2 * b + 1] * size
        xc, yc = UV[2 * c] * size, UV[2 * c + 1] * size
        den = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
        if abs(den) < 1e-12:
            continue
        x0, x1 = max(0, int(min(xa, xb, xc))), min(size - 1, int(max(xa, xb, xc)))
        y0, y1 = max(0, int(min(ya, yb, yc))), min(size - 1, int(max(ya, yb, yc)))
        A, B, C = p[3 * a:3 * a + 3], p[3 * b:3 * b + 3], p[3 * c:3 * c + 3]
        Na, Nb, Nc = NM[3 * a:3 * a + 3], NM[3 * b:3 * b + 3], NM[3 * c:3 * c + 3]
        Va, Vb, Vc, Ua, Ub, Uc = tg[a], tg[b], tg[c], bt[a], bt[b], bt[c]
        inv = 1.0 / den
        e = -1e-4
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px_ = x + 0.5
                l0 = ((yb - yc) * (px_ - xc) + (xc - xb) * (py - yc)) * inv
                l1 = ((yc - ya) * (px_ - xc) + (xa - xc) * (py - yc)) * inv
                l2 = 1.0 - l0 - l1
                if l0 < e or l1 < e or l2 < e:
                    continue
                k = y * size + x
                if filled[k]:
                    continue
                filled[k] = 1
                P = (A[0] * l0 + B[0] * l1 + C[0] * l2, A[1] * l0 + B[1] * l1 + C[1] * l2,
                     A[2] * l0 + B[2] * l1 + C[2] * l2)
                N = _unit((Na[0] * l0 + Nb[0] * l1 + Nc[0] * l2, Na[1] * l0 + Nb[1] * l1 + Nc[1] * l2,
                           Na[2] * l0 + Nb[2] * l1 + Nc[2] * l2))
                hn, hc = field.at(P, N)
                if hn is None:
                    hn = N
                V = (Va[0] * l0 + Vb[0] * l1 + Vc[0] * l2, Va[1] * l0 + Vb[1] * l1 + Vc[1] * l2,
                     Va[2] * l0 + Vb[2] * l1 + Vc[2] * l2)
                U = (Ua[0] * l0 + Ub[0] * l1 + Uc[0] * l2, Ua[1] * l0 + Ub[1] * l1 + Uc[1] * l2,
                     Ua[2] * l0 + Ub[2] * l1 + Uc[2] * l2)
                r, g, bl = _unit((_dot(hn, U), _dot(hn, V), _dot(hn, N)))
                o = 4 * k
                nrm[o] = int((r + 1) * 127.5)
                nrm[o + 1] = int((g + 1) * 127.5)
                nrm[o + 2] = int((max(bl, 0.0) + 1) * 127.5)
                nrm[o + 3] = shine
                if texture:
                    # (laid on from the three sides, blended by how much the full surface faces each)
                    wx, wy, wz = hn[0] ** 4, hn[1] ** 4, hn[2] ** 4
                    s = wx + wy + wz
                    cr = cg = cb = 0.0
                    if wx > 0.01 * s:
                        q = _sample(texture, P[1] * ts * (1 if hn[0] >= 0 else -1), -P[2] * ts)
                        cr += q[0] * wx
                        cg += q[1] * wx
                        cb += q[2] * wx
                    if wy > 0.01 * s:
                        q = _sample(texture, -P[0] * ts * (1 if hn[1] >= 0 else -1), -P[2] * ts)
                        cr += q[0] * wy
                        cg += q[1] * wy
                        cb += q[2] * wy
                    if wz > 0.01 * s:
                        q = _sample(texture, P[0] * ts, -P[1] * ts * (1 if hn[2] >= 0 else -1))
                        cr += q[0] * wz
                        cg += q[1] * wz
                        cb += q[2] * wz
                    col[o], col[o + 1], col[o + 2] = int(cr / s), int(cg / s), int(cb / s)
                elif hc is not None:
                    col[o], col[o + 1], col[o + 2] = (min(255, int(v * 255)) for v in hc)
                else:
                    col[o], col[o + 1], col[o + 2] = base
                col[o + 3] = 255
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

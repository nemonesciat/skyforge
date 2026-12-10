"""Makes a model from elsewhere (an AI tool's, Blender's: gltf.py reads them) fit for the game: one welded mesh, loose
crumbs and thin stray bits taken off, stood on the ground at its middle at a chosen size, and reduced to a triangle
budget by quadric edge collapse. Standard library only (an AI model's 150,000 triangles reduce in well under a minute).

The mesh here is {p: [x, y, z...], i: [triangle corners...], uv?, c?, n?}: one list of corners; corners that share a
place but not a texture coordinate (a seam) stay apart, and `weld` finds which share a place.

Thin bits: a picture-to-3D model often carries a thin sheet or frame made from the picture's edge, sometimes touching
the model itself. `drop_thin` finds what a ball of the given radius can't fit inside (a morphological opening of the
model's solid on a voxel grid, done on Python integers as bit sets, so a grid of a million cells takes a fraction of a
second) and keeps the triangles of the biggest solid piece that's left.

Reduce: Garland and Heckbert's quadrics with half-edge collapses (a corner moves onto a neighbour, so texture
coordinates and colours stay exactly as they were); edges along the mesh's open borders and along texture seams are
weighted to keep their line, a seam corner only moves along its seam, and a collapse that would turn a triangle over
or make a sliver isn't done."""
import heapq
import math
import time


class TidyError(ValueError):
    pass


# ---------- small vector helpers ----------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def bounds(p):
    return [min(p[0::3]), min(p[1::3]), min(p[2::3]), max(p[0::3]), max(p[1::3]), max(p[2::3])]


def join(shapes):
    """Several shapes as one mesh (attributes a shape lacks filled: uv 0, colour white); each triangle's shape kept in
    'part' (a list, one a triangle)."""
    out = {'p': [], 'i': [], 'part': []}
    has_uv = any(s.get('uv') for s in shapes)
    has_c = any(s.get('c') for s in shapes)
    if has_uv:
        out['uv'] = []
    if has_c:
        out['c'] = []
    for k, s in enumerate(shapes):
        base = len(out['p']) // 3
        n = len(s['p']) // 3
        out['p'] += s['p']
        out['i'] += [base + x for x in s['i']]
        out['part'] += [k] * (len(s['i']) // 3)
        if has_uv:
            out['uv'] += s.get('uv') or [0.0] * (2 * n)
        if has_c:
            out['c'] += s.get('c') or [1.0] * (4 * n)
    return out


def weld(m, tol=None):
    """{corner: place id}: corners at the same place (within tol, default a millionth of the model's size) share an
    id, whatever their texture coordinates. Also drops triangles with two corners in one place."""
    p = m['p']
    b = bounds(p)
    size = max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) or 1.0
    q = 1.0 / (tol or size * 1e-6)
    ids, place = {}, []
    for k in range(len(p) // 3):
        key = (round(p[3 * k] * q), round(p[3 * k + 1] * q), round(p[3 * k + 2] * q))
        place.append(ids.setdefault(key, len(ids)))
    return place, len(ids)


def compact(m, keep_tris):
    """The mesh with only the triangles whose index is in keep_tris (a list of bools), unused corners dropped."""
    T = m['i']
    used, out_i = {}, []
    for t in range(len(T) // 3):
        if keep_tris[t]:
            for x in T[3 * t:3 * t + 3]:
                if x not in used:
                    used[x] = len(used)
                out_i.append(used[x])
    order = sorted(used, key=used.get)
    out = {'i': out_i, 'p': [v for x in order for v in m['p'][3 * x:3 * x + 3]]}
    for key, w in (('uv', 2), ('c', 4), ('n', 3)):
        if m.get(key):
            out[key] = [v for x in order for v in m[key][w * x:w * x + w]]
    if m.get('part'):
        out['part'] = [m['part'][t] for t in range(len(T) // 3) if keep_tris[t]]
    return out


def _clean_degenerate(m, place):
    T = m['i']
    keep = [not (place[T[k]] == place[T[k + 1]] or place[T[k]] == place[T[k + 2]] or place[T[k + 1]] == place[T[k + 2]])
            for k in range(0, len(T), 3)]
    return m if all(keep) else compact(m, keep)


def pieces(m, place=None):
    """Connected pieces (triangles that share a place): [list of triangle indices], biggest first."""
    if place is None:
        place, _n = weld(m)
    T = m['i']
    par = list(range(max(place) + 1 if place else 0))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for k in range(0, len(T), 3):
        a, b, c = find(place[T[k]]), find(place[T[k + 1]]), find(place[T[k + 2]])
        if b != a:
            par[b] = a
        c = find(c)
        if c != a:
            par[c] = a
    groups = {}
    for t in range(len(T) // 3):
        groups.setdefault(find(place[T[3 * t]]), []).append(t)
    return sorted(groups.values(), key=len, reverse=True)


def drop_loose(m, share=0.02):
    """Keeps the pieces with at least `share` of the biggest one's triangles. Returns (mesh, pieces dropped)."""
    ps = pieces(m)
    if len(ps) < 2:
        return m, 0
    least = len(ps[0]) * share
    keep = [False] * (len(m['i']) // 3)
    dropped = 0
    for g in ps:
        if len(g) >= least:
            for t in g:
                keep[t] = True
        else:
            dropped += 1
    return (compact(m, keep) if dropped else m), dropped


# ---------- thin bits: an opening of the model's solid on a voxel grid of bits ----------

def drop_thin(m, radius, most_cells=110):
    """Takes off parts thinner than 2 x radius (model units) that a ball of that radius can't get into: a frame, a
    sheet, hairs. Keeps the triangles near the biggest solid piece left. Returns (mesh, triangles dropped)."""
    p, T = m['p'], m['i']
    b = bounds(p)
    span = max(b[3] - b[0], b[4] - b[1], b[5] - b[2])
    if span <= 0 or radius <= 0:
        return m, 0
    cell = max(radius / 1.5, span / most_cells)
    steps = max(1, int(round(radius / cell)))
    nx, ny, nz = (int(math.ceil((b[3 + a] - b[a]) / cell)) + 5 for a in range(3))
    sx, sy = 1, nx
    sz = nx * ny
    total = nx * ny * nz
    ox, oy, oz = b[0] - 2 * cell, b[1] - 2 * cell, b[2] - 2 * cell
    inv = 1.0 / cell

    def cell_of(x, y, z):
        return int((x - ox) * inv) + nx * (int((y - oy) * inv) + ny * int((z - oz) * inv))
    # (the surface: points over every triangle, close enough that no cell it crosses is missed)
    surf = bytearray((total + 7) // 8)
    for t in range(0, len(T), 3):
        a, bb, c = T[t], T[t + 1], T[t + 2]
        A, B, C = p[3 * a:3 * a + 3], p[3 * bb:3 * bb + 3], p[3 * c:3 * c + 3]
        e = max(abs(A[0] - B[0]), abs(A[1] - B[1]), abs(A[2] - B[2]), abs(A[0] - C[0]), abs(A[1] - C[1]),
                abs(A[2] - C[2]), abs(B[0] - C[0]), abs(B[1] - C[1]), abs(B[2] - C[2]))
        k = int(e * inv * 2) + 1
        if k == 1:
            for P in (A, B, C):
                i = cell_of(*P)
                surf[i >> 3] |= 1 << (i & 7)
            continue
        for u in range(k + 1):
            for v in range(k + 1 - u):
                w = k - u - v
                x = (A[0] * u + B[0] * v + C[0] * w) / k
                y = (A[1] * u + B[1] * v + C[1] * w) / k
                z = (A[2] * u + B[2] * v + C[2] * w) / k
                i = cell_of(x, y, z)
                surf[i >> 3] |= 1 << (i & 7)
    S = int.from_bytes(surf, 'little')
    # (inner cells: every cell but the grid's outermost layer, so a shift never wraps a row into the next)
    inner = 0
    row = ((1 << (nx - 2)) - 1) << 1
    plane = 0
    for y in range(1, ny - 1):
        plane |= row << (y * nx)
    for z in range(1, nz - 1):
        inner |= plane << (z * sz)
    shifts = (sx, sy, sz)

    def grow(X):
        out = X
        for s in shifts:
            out |= (X << s) | (X >> s)
        return out & inner

    def shrink(X):
        out = X
        for s in shifts:
            out &= (X << s) & (X >> s)
        return out
    # (outside: flooded in from the grid's rim through empty cells; the solid is what it never reaches)
    empty = inner & ~S
    full = (1 << total) - 1
    out = full & ~inner
    while True:
        nxt = out | (grow(out) & empty)
        if nxt == out:
            break
        out = nxt
    solid = full & ~out
    opened = solid
    for _ in range(steps):
        opened = shrink(opened)
    if not opened:
        return m, 0
    # (the biggest solid piece left: each piece flooded from one of its cells)
    best, best_n, rest = 0, 0, opened
    for _ in range(64):
        if not rest or rest.bit_count() <= best_n:
            break
        seed = rest & -rest
        piece = seed
        while True:
            nxt = piece | (grow(piece) & rest)
            if nxt == piece:
                break
            piece = nxt
        n = piece.bit_count()
        if n > best_n:
            best, best_n = piece, n
        rest &= ~piece
    near = best
    for _ in range(steps + 2):
        near = grow(near)
    bits = near.to_bytes((total + 7) // 8, 'little')
    keep = []
    for t in range(0, len(T), 3):
        a, bb, c = T[t], T[t + 1], T[t + 2]
        i = cell_of((p[3 * a] + p[3 * bb] + p[3 * c]) / 3, (p[3 * a + 1] + p[3 * bb + 1] + p[3 * c + 1]) / 3,
                    (p[3 * a + 2] + p[3 * bb + 2] + p[3 * c + 2]) / 3)
        keep.append(bool(bits[i >> 3] >> (i & 7) & 1))
    dropped = keep.count(False)
    if not dropped:
        return m, 0
    return compact(m, keep), dropped


# ---------- standing it up ----------

def place(m, height=None, longest=None):
    """Moved so its middle is over the origin and its lowest point on the ground (z 0), scaled to the height (or its
    longest side to `longest`). Returns the scale used."""
    p = m['p']
    b = bounds(p)
    k = 1.0
    if height:
        k = height / max(b[5] - b[2], 1e-9)
    elif longest:
        k = longest / max(b[3] - b[0], b[4] - b[1], b[5] - b[2], 1e-9)
    cx, cy, z0 = (b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]
    p[0::3] = [(v - cx) * k for v in p[0::3]]
    p[1::3] = [(v - cy) * k for v in p[1::3]]
    p[2::3] = [(v - z0) * k for v in p[2::3]]
    return k


# ---------- reduce: quadric edge collapse ----------

def _plane_q(n, d, w):
    a, b, c = n
    return [w * a * a, w * a * b, w * a * c, w * a * d, w * b * b, w * b * c, w * b * d, w * c * c, w * c * d, w * d * d]


def _q_err(q, x, y, z):
    return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z
            + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9])


def reduce(m, target, seam_weight=1.0, border_weight=1.0, deadline=None, progress=None):
    """Reduces the mesh to about `target` triangles (in place: returns the new mesh). Texture coordinates and colours
    stay on the corners that are kept. progress(done share) is called now and then."""
    p, T = m['p'], m['i']
    nt = len(T) // 3
    if nt <= target:
        return m
    place, ng = weld(m)
    # (each place: its position, its corners; each triangle: its places)
    pos = [None] * ng
    for k, g in enumerate(place):
        if pos[g] is None:
            pos[g] = (p[3 * k], p[3 * k + 1], p[3 * k + 2])
    tri_g = [[place[T[3 * t]], place[T[3 * t + 1]], place[T[3 * t + 2]]] for t in range(nt)]
    tri_c = [[T[3 * t], T[3 * t + 1], T[3 * t + 2]] for t in range(nt)]
    alive = [True] * nt
    around = [[] for _ in range(ng)]            # place -> triangles (may hold dead ones: skipped)
    for t, (a, b, c) in enumerate(tri_g):
        if a == b or b == c or a == c:
            alive[t] = False
            continue
        around[a].append(t)
        around[b].append(t)
        around[c].append(t)
    b = bounds(p)
    size = max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) or 1.0
    Q = [[0.0] * 10 for _ in range(ng)]
    normal = [None] * nt
    for t in range(nt):
        if not alive[t]:
            continue
        a, b_, c = tri_g[t]
        n = _cross(_sub(pos[b_], pos[a]), _sub(pos[c], pos[a]))
        ln = math.sqrt(_dot(n, n))
        if ln <= 0:
            normal[t] = (0.0, 0.0, 0.0)
            continue
        n = (n[0] / ln, n[1] / ln, n[2] / ln)
        normal[t] = n
        q = _plane_q(n, -_dot(n, pos[a]), ln * 0.5)
        for g in (a, b_, c):
            qq = Q[g]
            for i in range(10):
                qq[i] += q[i]
    # (open borders and texture seams: a plane square to the triangle through the edge, weighted, keeps their line)
    edge_tris = {}
    for t in range(nt):
        if not alive[t]:
            continue
        g, c = tri_g[t], tri_c[t]
        for j in range(3):
            a, b_ = g[j], g[(j + 1) % 3]
            key = (a, b_) if a < b_ else (b_, a)
            edge_tris.setdefault(key, []).append((t, c[j], c[(j + 1) % 3], a))
    seam_place = [False] * ng
    border_place = [False] * ng
    for (a, b_), lst in edge_tris.items():
        kind = None
        if len(lst) == 1:
            kind, w = 'border', border_weight
        elif len(lst) == 2:
            (t1, c1a, c1b, s1), (t2, c2a, c2b, s2) = lst
            # (the same place's corners on either side: a seam when they differ)
            x1 = {place[c1a]: c1a, place[c1b]: c1b}
            x2 = {place[c2a]: c2a, place[c2b]: c2b}
            if x1[a] != x2[a] or x1[b_] != x2[b_]:
                kind, w = 'seam', seam_weight
        # (more than two triangles on an edge (a surface-net mesher's output has thousands, all over): collapsed like
        # any other, or the reduced model keeps them all as hard lines and its triangles pile up there)
        if not kind:
            continue
        for t, *_r in lst:
            n = normal[t]
            e = _sub(pos[b_], pos[a])
            ln = math.sqrt(_dot(e, e))
            if ln <= 0 or not n:
                continue
            side = _cross(e, n)
            sl = math.sqrt(_dot(side, side))
            if sl <= 0:
                continue
            side = (side[0] / sl, side[1] / sl, side[2] / sl)
            q = _plane_q(side, -_dot(side, pos[a]), w * ln * ln * 4)
            for g in (a, b_):
                qq = Q[g]
                for i in range(10):
                    qq[i] += q[i]
        flag = seam_place if kind == 'seam' else border_place
        flag[a] = flag[b_] = True
    special_edge = {k for k, lst in edge_tris.items() if len(lst) == 1} | {
        k for k in edge_tris if seam_place[k[0]] and seam_place[k[1]] and len(edge_tris[k]) == 2 and _is_seam(
            edge_tris[k], place, k)}
    del edge_tris
    stamp = [0] * ng
    heap = []
    norm_err = 1.0 / (size * size)

    def cost(u, v):
        qu, qv = Q[u], Q[v]
        x, y, z = pos[v]
        return (_q_err(qu, x, y, z) + _q_err(qv, x, y, z)) * norm_err

    def push_place(u):
        nb = set()
        for t in around[u]:
            if alive[t]:
                nb.update(tri_g[t])
        nb.discard(u)
        for v in nb:
            heapq.heappush(heap, (cost(u, v), u, v, stamp[u], stamp[v]))
    for u in range(ng):
        if around[u]:
            push_place(u)
    live = sum(alive)
    t0 = time.time()
    done0 = live
    tick = 0
    while live > target and heap:
        c, u, v, su, sv = heapq.heappop(heap)
        if su != stamp[u] or sv != stamp[v]:
            continue
        tick += 1
        if progress and tick % 2000 == 0:
            progress(min(0.99, (done0 - live) / max(1, done0 - target)))
        if deadline and tick % 500 == 0 and time.time() > deadline:
            raise TidyError('Reducing took longer than %d s: choose fewer triangles or a smaller model.'
                            % int(deadline - t0))
        # (rules: a border or seam place moves only along its border or seam, onto another of it)
        if border_place[u] or seam_place[u]:
            key = (u, v) if u < v else (v, u)
            if key not in special_edge:
                continue
        ts = [t for t in around[u] if alive[t]]
        shared = [t for t in ts if v in tri_g[t]]
        if not shared:
            continue
        # (each of u's corners must go to v's corner in a triangle they share; u's corners all accounted for)
        cmap = {}
        ok = True
        for t in shared:
            g, cc = tri_g[t], tri_c[t]
            cu, cv = cc[g.index(u)], cc[g.index(v)]
            if cmap.setdefault(cu, cv) != cv:
                ok = False
                break
        if not ok:
            continue
        for t in ts:
            if tri_c[t][tri_g[t].index(u)] not in cmap:
                ok = False
                break
        if not ok:
            continue
        # (the link condition: u and v share exactly the neighbours of the triangles on their edge, or the mesh tears)
        nu = set()
        for t in ts:
            nu.update(tri_g[t])
        nv = set()
        for t in around[v]:
            if alive[t]:
                nv.update(tri_g[t])
        common = (nu & nv) - {u, v}
        opp = set()
        for t in shared:
            opp.update(x for x in tri_g[t] if x != u and x != v)
        if common != opp:
            continue
        # (no triangle turned over or made a sliver)
        P = pos[v]
        for t in ts:
            if t in shared:
                continue
            g = tri_g[t]
            a, b_, c_ = (P if x == u else pos[x] for x in g)
            n = _cross(_sub(b_, a), _sub(c_, a))
            ln = math.sqrt(_dot(n, n))
            old = normal[t]
            if ln <= 1e-20 or _dot(n, old) < 0.25 * ln:
                ok = False
                break
            # (a sliver: its area small against its longest edge squared)
            e2 = max(_dot(_sub(b_, a), _sub(b_, a)), _dot(_sub(c_, b_), _sub(c_, b_)), _dot(_sub(a, c_), _sub(a, c_)))
            if ln < 0.02 * e2:
                ok = False
                break
        if not ok:
            continue
        # (collapse)
        for t in shared:
            alive[t] = False
            live -= 1
        for t in ts:
            if not alive[t]:
                continue
            g, cc = tri_g[t], tri_c[t]
            j = g.index(u)
            g[j] = v
            cc[j] = cmap[cc[j]]
            around[v].append(t)
            a, b_, c_ = (pos[x] for x in g)
            n = _cross(_sub(b_, a), _sub(c_, a))
            ln = math.sqrt(_dot(n, n)) or 1.0
            normal[t] = (n[0] / ln, n[1] / ln, n[2] / ln)
        around[u] = []
        qv, qu = Q[v], Q[u]
        for i in range(10):
            qv[i] += qu[i]
        if border_place[u]:
            border_place[v] = True
        if seam_place[u]:
            seam_place[v] = True
        # (edges u had on a border or seam now run from v)
        for x in nu:
            if x in (u, v):
                continue
            k_old = (u, x) if u < x else (x, u)
            if k_old in special_edge:
                special_edge.discard(k_old)
                special_edge.add((v, x) if v < x else (x, v))
        # (only edges at v changed cost: they're asked again both ways; the rest stand as they were)
        stamp[u] += 1
        stamp[v] += 1
        around[v] = [t for t in around[v] if alive[t]]
        nb = set()
        for t in around[v]:
            nb.update(tri_g[t])
        nb.discard(v)
        for x in nb:
            heapq.heappush(heap, (cost(v, x), v, x, stamp[v], stamp[x]))
            heapq.heappush(heap, (cost(x, v), x, v, stamp[x], stamp[v]))
        for x in opp:
            around[x] = [t for t in around[x] if alive[t]]
    # (a triangle on the same three places as one kept (stacked by collapses through a non-manifold mesh) is dropped)
    out_t, out_part, seen = [], [], set()
    parts = m.get('part')
    for t in range(nt):
        if alive[t]:
            k = frozenset(tri_g[t])
            if len(k) < 3 or k in seen:
                continue
            seen.add(k)
            out_t.extend(tri_c[t])
            if parts:
                out_part.append(parts[t])
    m2 = dict(m, i=out_t)
    m2.pop('part', None)
    if parts:
        m2['part'] = out_part
    keep = [True] * (len(out_t) // 3)
    return compact(m2, keep)


def _is_seam(lst, place, key):
    (t1, c1a, c1b, s1), (t2, c2a, c2b, s2) = lst
    x1 = {place[c1a]: c1a, place[c1b]: c1b}
    x2 = {place[c2a]: c2a, place[c2b]: c2b}
    return x1[key[0]] != x2[key[0]] or x1[key[1]] != x2[key[1]]


def triangles(m):
    return len(m['i']) // 3

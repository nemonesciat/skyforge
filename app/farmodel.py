"""Far versions (LOD models) made from a model's own near mesh, so the switch from near to far doesn't show (10 Dec 2026;
the owner on Black Marsh's rocks: "they should match the general features of their close counterparts so their
version switching doesn't jump out at the user").

A far version that only averages its corners on a grid (objlod.auto_parts, and the showcase's first rock LODs) rounds a
rock off: ledges, edges and its outline go, and its colour is guessed. Here:
  shape   the near mesh's solid shapes welded and simplified by quadric clustering: each grid cell keeps ONE point,
          placed where it best fits the planes of every face round it (Garland-Heckbert quadrics, Lindstrom's
          clustering), so creases and ledges stay where they were; the grid is searched until the triangle count is
          near the budget; folded, doubled and back-to-back triangles dropped.
  look    every far triangle takes the near triangle nearest it and maps its corners through it: the same texture and
          normal map, UVs and corner colours (baked shade) carried over by that triangle's own mapping, so the stone
          sits at the same scale and the shading in the same places.
  plants  cut-out leaves (alpha) can't be drawn far off (the game's object LOD has none): their masses become a few
          small solid clumps where they grow, shaded from the leaves' own texture colour, darker.
  moss    a record's directional material (the rock records' moss coat, MATO / DNAM angle) isn't in the mesh: moss=
          (colour, angle) tints up-facing faces as the game does near, softly.
numpy only. make(data, budgets) -> [bytes a level]."""
import math

import nif
import nifmake

BUDGETS = (900, 300, 90)            # triangles at levels 4, 8, 16 for a big model (scaled down for small ones)
CLUMPS = (10, 4, 1)
UV_TOL = 0.06                        # (picture units: a hair's difference between two faces' mapping at one corner)


def _solid_mesh(np, shapes):
    """Welded positions, triangles, and each triangle's source (shape, corner indices) for the solid shapes."""
    P, T, src = [], [], []
    off = 0
    for si, s in enumerate(shapes):
        p = np.asarray(s['p'], float).reshape(-1, 3)
        t = np.asarray(s['i'], int).reshape(-1, 3)
        P.append(p)
        T.append(t + off)
        src.append(np.c_[np.full(len(t), si), t])
        off += len(p)
    P, T, src = np.vstack(P), np.vstack(T), np.vstack(src)
    key = np.round(P, 2)
    _u, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    W = np.zeros((inv.max() + 1, 3))
    np.add.at(W, inv, P)
    W /= np.bincount(inv)[:, None]
    return W, inv[T], src


def _welded_colours(np, shapes, W):
    """Each welded near point's colour (the mean of its corners'), or None when no shape has colours."""
    if not any(s.get('c') for s in shapes):
        return None
    P, C = [], []
    for s in shapes:
        p = np.asarray(s['p'], float).reshape(-1, 3)
        nv = len(p)
        if s.get('c'):
            cc = np.asarray(s['c'], float).reshape(nv, -1)
            if cc.shape[1] == 3:
                cc = np.c_[cc, np.ones(nv)]
            if cc.max() > 1.5:
                cc = cc / 255.0
        else:
            cc = np.ones((nv, 4))
        P.append(p)
        C.append(cc)
    P, C = np.vstack(P), np.vstack(C)
    _u, inv = np.unique(np.round(P, 2), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    out = np.zeros((inv.max() + 1, 4))
    np.add.at(out, inv, C)
    return out / np.bincount(inv)[:, None]


def _smooth_colours(np, pts, W, CW, k=12):
    """Colours at points: the mean of the k nearest welded near points' (smooth across far faces, as the near
    rock's own shade is)."""
    out = np.zeros((len(pts), 4))
    for s0 in range(0, len(pts), 512):
        d = ((pts[s0:s0 + 512, None, :] - W[None]) ** 2).sum(2)
        nn = np.argpartition(d, min(k, d.shape[1] - 1), axis=1)[:, :k]
        out[s0:s0 + 512] = CW[nn].mean(1)
    return out


def _quadrics(np, P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    ok = area > 1e-9
    n = np.where(ok[:, None], n / np.maximum(area, 1e-9)[:, None], 0)
    d = -(n * a).sum(1)
    w = area * 0.5
    A = np.einsum('ti,tj->tij', n, n) * w[:, None, None]
    B = n * d[:, None] * w[:, None]
    Q = np.zeros((len(P), 3, 3))
    bq = np.zeros((len(P), 3))
    for k in range(3):
        np.add.at(Q, T[:, k], A)
        np.add.at(bq, T[:, k], B)
    return Q, bq


def _cluster(np, P, T, Q, bq, cell):
    lo = P.min(0)
    g = np.floor((P - lo) / cell).astype(np.int64)
    key = (g[:, 0] * 73856093) ^ (g[:, 1] * 19349663) ^ (g[:, 2] * 83492791)
    _u, cid = np.unique(key, return_inverse=True)
    cid = cid.reshape(-1)
    k = cid.max() + 1
    QQ = np.zeros((k, 3, 3))
    BB = np.zeros((k, 3))
    M = np.zeros((k, 3))
    np.add.at(QQ, cid, Q)
    np.add.at(BB, cid, bq)
    np.add.at(M, cid, P)
    cnt = np.bincount(cid, minlength=k)[:, None]
    M /= cnt
    # the point that best fits every plane round it, kept inside its own cell (else the cell's mean)
    X = M.copy()
    eye = np.eye(3) * 1e-6 * (cell * cell)
    try:
        sol = np.linalg.solve(QQ + eye, -BB[..., None])[..., 0]
    except np.linalg.LinAlgError:
        sol = M
    gmin = np.full((k, 3), np.inf)
    gmax = np.full((k, 3), -np.inf)
    np.minimum.at(gmin, cid, P)
    np.maximum.at(gmax, cid, P)
    pad = 0.25 * cell
    inside = np.all((sol >= gmin - pad) & (sol <= gmax + pad), axis=1) & np.all(np.isfinite(sol), axis=1)
    X[inside] = sol[inside]
    t = cid[T]
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t = t[keep]
    # doubled and back-to-back pairs (a sheet folded onto itself)
    s = np.sort(t, 1)
    _v, first, cnts = np.unique(s, axis=0, return_index=True, return_counts=True)
    t = t[first[cnts == 1]]
    return X, t


def _manifold(np, X, t):
    """Flaps the clustering made (an edge shared by three or four triangles) taken off: while an edge has more than
    two, the smallest triangle on it goes. What that opens, _fill_holes closes."""
    area = 0.5 * np.linalg.norm(np.cross(X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]]), axis=1)
    alive = np.ones(len(t), bool)
    for _ in range(len(t)):
        uses = {}
        for f in np.flatnonzero(alive):
            a, b, c = t[f]
            for u, v in ((a, b), (b, c), (c, a)):
                uses.setdefault((min(u, v), max(u, v)), []).append(f)
        bad = [fs for fs in uses.values() if len(fs) > 2]
        if not bad:
            break
        for fs in bad:
            live = [f for f in fs if alive[f]]
            if len(live) > 2:
                alive[min(live, key=lambda f: area[f])] = False
    return X, t[alive]


def _fill_holes(np, X, t, most=64):
    """Holes the clustering opened (a thin part folded onto itself and dropped) closed again: each rim of edges used by
    one triangle only, followed edge by edge (so a rim touching itself at a corner still closes), filled with a fan
    from its middle (the rim's points' mean), wound as its neighbours are. A far model must never be open on a side
    (the owner, 8 Dec 2026)."""
    # (rim = edges one triangle uses, counted either way round: a triangle the clustering turned over shares its edge
    # in the same direction as its neighbour, which a directed test took for a rim and missed the real one)
    uses = {}
    for a, b, c in t.tolist():
        for u, v in ((a, b), (b, c), (c, a)):
            uses.setdefault((min(u, v), max(u, v)), []).append((u, v))
    rim = [(v, u) for es in uses.values() if len(es) == 1 for (u, v) in es]   # (filled the other way round)
    if not rim:
        return X, t
    # rims grouped by what joins them (no walk round: one with its directions disagreeing stalled it); each rim edge
    # filled to its group's middle, wound against its own triangle
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for u, v in rim:
        parent[find(u)] = find(v)
    groups = {}
    for u, v in rim:
        groups.setdefault(find(u), []).append((u, v))
    pts, tris = list(map(tuple, X)), t.tolist()
    for loops, es in enumerate(groups.values()):
        if loops >= most or len(es) < 3:
            continue
        c = len(pts)
        vs = sorted({u for e in es for u in e})
        pts.append(tuple(np.mean([pts[i] for i in vs], 0)))
        for u, v in es:
            tris.append([u, v, c])
    return np.asarray(pts, float), np.asarray(tris, int)


def simplify(np, P, T, budget):
    """(points, triangles) of about `budget` triangles."""
    if len(T) <= budget:
        return P, T
    Q, bq = _quadrics(np, P, T)
    L = float(np.ptp(P, 0).max()) or 1.0
    lo, hi = L / 400.0, L / 2.0
    best = None
    for _ in range(16):
        c = math.sqrt(lo * hi)
        X, t = _cluster(np, P, T, Q, bq, c)
        if best is None or abs(len(t) - budget) < abs(len(best[1]) - budget):
            best = (X, t)
        if len(t) > budget:
            lo = c
        else:
            hi = c
        if abs(len(t) - budget) < budget * 0.08:
            break
    X, t = best
    for _ in range(3):                      # (a rim through one corner twice is closed on a later pass)
        X, t = _manifold(np, X, t)
        X, t = _fill_holes(np, X, t)
    used = np.unique(t)
    re = np.full(len(X), -1)
    re[used] = np.arange(len(used))
    return X[used], re[t]


def _carry(np, X, t, P0, src, shapes):
    """Far triangles' corners mapped through the nearest near triangle: [(shape index, far corner points (n,3), uv (n,2),
    colours (n,4) or None)] grouped by the near shape they took."""
    a = X[t[:, 0]]; b = X[t[:, 1]]; c = X[t[:, 2]]
    fc = (a + b + c) / 3
    near_p = []
    for si, s in enumerate(shapes):
        near_p.append(np.asarray(s['p'], float).reshape(-1, 3))
    # near triangle corners (by source)
    S0 = np.array([near_p[s][i] for s, i in zip(src[:, 0], src[:, 1])])
    S1 = np.array([near_p[s][i] for s, i in zip(src[:, 0], src[:, 2])])
    S2 = np.array([near_p[s][i] for s, i in zip(src[:, 0], src[:, 3])])
    nc = (S0 + S1 + S2) / 3
    fn = np.cross(b - a, c - a)
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
    nn = np.cross(S1 - S0, S2 - S0)
    nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
    best = np.zeros(len(t), int)
    for s0 in range(0, len(t), 256):
        d = ((fc[s0:s0 + 256, None, :] - nc[None]) ** 2).sum(2)
        # facing the same way counts: a ledge's top and its underside are near each other
        face = fn[s0:s0 + 256] @ nn.T
        d = d * (1.0 + 3.0 * np.clip(1.0 - face, 0, 2))
        best[s0:s0 + 256] = np.argmin(d, 1)
    out = {}
    for f in range(len(t)):
        k = best[f]
        si = int(src[k, 0])
        s = shapes[si]
        ids = src[k, 1:]
        q0, q1, q2 = S0[k], S1[k], S2[k]
        e1, e2 = q1 - q0, q2 - q0
        m = np.array([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]])
        try:
            mi = np.linalg.inv(m)
        except np.linalg.LinAlgError:
            mi = np.zeros((2, 2))
        uv = np.asarray(s.get('uv') or [0.0] * (2 * (len(s['p']) // 3)), float).reshape(-1, 2)[ids]
        col = None
        if s.get('c'):
            cc = np.asarray(s['c'], float)
            nv = len(s['p']) // 3
            cc = cc.reshape(nv, -1)
            if cc.shape[1] == 3:
                cc = np.c_[cc, np.ones(nv)]
            if cc.max() > 1.5:                      # (0-255 from some readers)
                cc = cc / 255.0
            col = cc[ids]
        cs, us, ks = [], [], []
        for p in (X[t[f, 0]], X[t[f, 1]], X[t[f, 2]]):
            r = p - q0
            v, w = mi @ np.array([r @ e1, r @ e2])
            bc = np.array([1 - v - w, v, w])
            us.append(bc @ uv)
            if col is not None:
                bk = np.clip(bc, 0, None)
                bk = bk / (bk.sum() or 1.0)
                ks.append(bk @ col)
            cs.append(p)
        g = out.setdefault(si, ([], [], []))
        g[0].extend(cs)
        g[1].extend(us)
        if col is not None:
            g[2].extend(ks)
    return out


def _normals(np, X, t):
    n = np.zeros_like(X)
    fn = np.cross(X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]


def _clumps(np, leaves, k, shade):
    """Leaf cards' masses as k flattened 8-sided clumps (closed), [shape] with the leaves' texture, darker."""
    C, A, texs = [], [], {}
    for s in leaves:
        p = np.asarray(s['p'], float).reshape(-1, 3)
        t = np.asarray(s['i'], int).reshape(-1, 3)
        if not len(t):
            continue
        a_, b_, c_ = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
        C.append((a_ + b_ + c_) / 3)
        A.append(0.5 * np.linalg.norm(np.cross(b_ - a_, c_ - a_), axis=1))
        texs[s.get('tex')] = texs.get(s.get('tex'), 0) + float(A[-1].sum())
    if not C or k <= 0:
        return []
    C, A = np.vstack(C), np.concatenate(A)
    k = max(1, min(k, len(C) // 12))
    rng = np.random.default_rng(7)
    cen = C[rng.choice(len(C), k, replace=False, p=A / A.sum())]
    for _ in range(12):
        lab = np.argmin(((C[:, None] - cen[None]) ** 2).sum(2), 1)
        cen = np.array([np.average(C[lab == j], 0, A[lab == j]) if (lab == j).any() else cen[j] for j in range(k)])
    D = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
    F = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    P_all, F_all, n = [], [], 0
    for j in range(k):
        m = lab == j
        if m.sum() < 6:
            continue
        Q = C[m] - cen[j]
        w, V = np.linalg.eigh(np.cov(Q.T, aweights=A[m]) + np.eye(3) * 1e-3)
        r = np.clip(1.3 * np.sqrt(np.maximum(w, 0)), 8, None)
        P = (D * r) @ V.T + cen[j]
        f = F if np.linalg.det(V) > 0 else F[:, [0, 2, 1]]
        P_all.append(P)
        F_all.append(f + n)
        n += 6
    if not P_all:
        return []
    P, F = np.vstack(P_all), np.vstack(F_all)
    tex = max(texs, key=texs.get)
    nm = _normals(np, P, F)
    ax = np.argmax(np.abs(nm), 1)
    u = np.where(ax == 0, P[:, 1], P[:, 0]) / 200.0
    v = np.where(ax == 2, P[:, 1], P[:, 2]) / 200.0
    return [{'p': P.reshape(-1).tolist(), 'uv': np.c_[u, -v].reshape(-1).tolist(), 'i': F.reshape(-1).tolist(),
             'n': nm.reshape(-1).tolist(), 'c': [shade, shade, shade, 1.0] * len(P), 'tex': tex, 'specular': False}]


def make(data, budgets=None, clumps=None, moss=None, name='far'):
    """[far model bytes] a level (4, 8, 16) from a near model's bytes. moss = ((r, g, b) 0-1, angle degrees) tints
    faces turned up within the angle, as a directional material does near."""
    import numpy as np
    budgets = budgets or BUDGETS
    clumps = clumps or CLUMPS
    shapes = nif.mesh_from_nif(data)
    solid = [s for s in shapes if not s.get('alpha') and s.get('p') and s.get('i') and s.get('tex')]
    leaves = [s for s in shapes if s.get('alpha') and s.get('p') and s.get('i')]
    if not solid:
        raise ValueError('%s has no solid shapes to make a far version from.' % name)
    P, T, src = _solid_mesh(np, solid)
    CW = _welded_colours(np, solid, P)
    out = []
    for lv, budget in enumerate(budgets):
        X, t = simplify(np, P, T, budget)
        groups = _carry(np, X, t, P, src, solid)
        far = []
        for si, (cs, us, ks) in groups.items():
            s = solid[si]
            p = np.asarray(cs, float)
            n = len(p)
            tri = np.arange(n).reshape(-1, 3)
            # smooth normals over the welded far mesh (corners at one point share one normal)
            key = np.round(p, 2)
            _u, inv = np.unique(key, axis=0, return_inverse=True)
            nm = _normals(np, _u, inv.reshape(-1)[tri])[inv.reshape(-1)]
            col = _smooth_colours(np, p, P, CW) if CW is not None else np.ones((n, 4))
            if moss:
                (mr, mg, mb), ang = moss
                up = np.clip((nm[:, 2] - math.cos(math.radians(ang))) / 0.25, 0, 1) * 0.55
                col[:, 0] *= 1 - up + up * mr
                col[:, 1] *= 1 - up + up * mg
                col[:, 2] *= 1 - up + up * mb
            uv = np.asarray(us, float).reshape(-1, 2)
            col = np.clip(col, 0, 1)
            # corners shared where the point, its place on the picture and its colour agree (10 Dec 2026: three corners
            # a triangle made Black Marsh's distant rock tiles 28 GB, against ~4 GB before)
            # (each far face maps the picture through its own near face, so where faces meet their corners' places on
            # it differ by a hair: within UV_TOL they're one place, the mean; a real seam, where it jumps, stays two)
            pk = np.unique(np.round(p, 1), axis=0, return_inverse=True)[1].reshape(-1)
            order = np.argsort(pk, kind='stable')
            start = 0
            while start < len(order):
                end = start
                while end < len(order) and pk[order[end]] == pk[order[start]]:
                    end += 1
                idx = order[start:end]
                left = list(idx)
                while left:
                    a0 = left[0]
                    near = [i for i in left if abs(uv[i, 0] - uv[a0, 0]) < UV_TOL and abs(uv[i, 1] - uv[a0, 1]) < UV_TOL]
                    uv[near] = uv[near].mean(0)
                    col[near] = col[near].mean(0)
                    left = [i for i in left if i not in near]
                start = end
            ck = np.c_[np.round(p, 1), np.round(uv, 4), np.round(col[:, :3], 3)]
            _k, first, inv = np.unique(ck, axis=0, return_index=True, return_inverse=True)
            inv = inv.reshape(-1)
            p, uv, nm, col = p[first], uv[first], nm[first], col[first]
            tri = inv[tri]
            sh = {'p': p.reshape(-1).tolist(), 'uv': uv.reshape(-1).tolist(),
                  'i': tri.reshape(-1).tolist(), 'n': nm.reshape(-1).tolist(),
                  'c': col.reshape(-1).tolist(), 'tex': s['tex'], 'specular': False}
            if s.get('nm'):
                sh['normal'] = s['nm']
            far.append(sh)
        far += _clumps(np, leaves, clumps[lv] if lv < len(clumps) else 1, 0.55)
        out.append(nifmake.build('%s_LOD_%d' % (name, lv), far))
    return out


def triangles(data):
    return sum(len(s['i']) // 3 for s in nif.mesh_from_nif(data))

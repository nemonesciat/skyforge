"""Vary: a model's shape changed organically from a seed (bend, twist, wave, taper, lean, noise), so one plant, tree
or rock becomes a family of variants, alike and none the same. Skyrim SE meshes (BSTriShape and its kin), standard
library only.

How it works: every corner of every shape is moved by smooth functions of where it stands in the model (the model's
foot, its height and its size measured over all its shapes, with their nodes' turns and scales):
  bend    the top moves sideways this much (a share of the height), growing with height squared: a stem's lean
  twist   degrees the top turns round the model's upright axis, growing with height
  wave    a sine sway sideways (a share of the height) up the model, one to two waves, its foot still
  taper   the top's width this much bigger (+) or smaller (-) than now, growing with height
  lean    degrees the whole model tips over, round its foot
  noise   smooth lumps in every direction (a share of the model's size), three to the model's size: an organic wobble
Each amount is the most: the seed picks how much of it (half to all), which way (direction, turn, phase, wave count),
so seeds 1, 2, 3... give a family. The model's foot (its lowest corners' middle) stays where it is (noise aside).

Normals, tangents and bitangents are bent with the surface (through the deformation's own derivatives: a normal by
its cofactor matrix, a tangent by the matrix itself), bounding spheres and the root's bounds box (BSBound) are worked
out again; every other byte is kept. Refused: old (NiTriShape, NiTriStrips), skinned and face-moved shapes. Collision
(Havok) is kept as it was, so in a mesh with collision the lowest third holds still and the change grows in above
it (a tree's trunk still fits its solid); the answer says how far the lower third moved."""
import math
import random
import struct

import nif

I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

SHAPES = ('BSTriShape', 'BSMeshLODTriShape', 'BSSubIndexTriShape')
LIMITS = {'bend': (0.0, 1.0), 'twist': (-360.0, 360.0), 'wave': (0.0, 0.5), 'taper': (-0.9, 3.0), 'lean': (0.0, 45.0),
          'noise': (0.0, 0.3), 'sx': (0.25, 4.0), 'sy': (0.25, 4.0), 'sz': (0.25, 4.0)}
# Stretch (8 Dec 2026, a tester: a placed thing has one size, so a longer wall is a new model): sx, sy, sz times along
# the model's own x, y, z, exact (not picked by the seed), round its origin across and its foot upward, so it stays
# centred where it was and on the floor. A stretched model's compressed-mesh collision is made again as boxes
# (boxcoll.py); convex solids stretch with it.
STRETCH = ('sx', 'sy', 'sz')


class VaryError(ValueError):
    pass


# ---------- smooth noise from a seed ----------

def _hash(seed, x, y, z):
    h = (seed * 0x9E3779B1 + x * 0x85EBCA77 + y * 0xC2B2AE3D + z * 0x27D4EB2F) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x2C1B3C6D) & 0xFFFFFFFF
    h ^= h >> 12
    h = (h * 0x297A2D39) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / float(0x7FFFFF) - 1.0


def noise3(seed, x, y, z):
    """Smooth value noise, -1 .. 1, one feature a unit."""
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    sx, sy, sz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    v = 0.0
    for dx in (0, 1):
        wx = sx if dx else 1 - sx
        for dy in (0, 1):
            wy = sy if dy else 1 - sy
            for dz in (0, 1):
                wz = sz if dz else 1 - sz
                v += wx * wy * wz * _hash(seed, ix + dx, iy + dy, iz + dz)
    return v


# ---------- where every shape stands ----------

def _shapes(n):
    """[(block, R, t, s)] of every shape, placed through its nodes (the root's own transform left out, as the game
    draws a placed model)."""
    out = []
    seen = set()

    def visit(i, R, t, s, root):
        if i in seen:
            return
        seen.add(i)
        b = n.block(i)
        if not b:
            return
        if root:
            lR, lt, ls = I3, [0.0, 0.0, 0.0], 1.0
        else:
            lR, lt, ls = b['R'], b['t'], b['s']
        nR = nif._mul(R, lR)
        nt = [t[k] + s * v for k, v in enumerate(nif._apply(R, lt))]
        ns = s * ls
        if 'children' in b:
            for c in b['children']:
                visit(c, nR, nt, ns, False)
        elif b['type'] in SHAPES:
            out.append((i, b, nR, nt, ns))
    visit(0, I3, [0.0, 0.0, 0.0], 1.0, True)
    return out


def _layout(data, n, i):
    """Byte positions in a BSTriShape block: (bounding sphere, vertex descriptor, vertex count, first vertex)."""
    r = nif.Reader(data, n.offsets[i])
    r.i32(); r.many('i', r.u32()); r.i32(); r.u32()
    r.many('f', 13); r.i32()
    sph = r.p
    r.many('f', 4)
    r.i32(); r.i32(); r.i32()
    desc = r.u64()
    r.u16()
    nv = r.u16()
    size = r.u32()
    return sph, desc, nv if size else 0, r.p


def _byte_to(v):
    return v / 127.5 - 1.0


def _to_byte(v):
    return max(0, min(255, int(round((v + 1.0) * 127.5))))


def _unit(v):
    L = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / L, v[1] / L, v[2] / L) if L > 1e-12 else (0.0, 0.0, 1.0)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _tapply(R, v):
    return [R[0][i] * v[0] + R[1][i] * v[1] + R[2][i] * v[2] for i in range(3)]


# ---------- the change ----------

def settle(seed, amounts):
    """The numbers one seed picks from the most of each amount."""
    a = {}
    for k, (lo, hi) in LIMITS.items():
        v = amounts.get(k)
        v = float(v) if v not in (None, '') else (1.0 if k in STRETCH else 0.0)
        if not lo <= v <= hi:
            raise VaryError('%s is %g to %g (it is %g).' % (k, lo, hi, v))
        a[k] = v
    if not any(a[k] for k in a if k not in STRETCH) and all(a[k] == 1.0 for k in STRETCH):
        raise VaryError('Give at least one of bend, twist, wave, taper, lean, noise, or a stretch.')
    rng = random.Random(int(seed))
    pick = lambda v: v * rng.uniform(0.5, 1.0)
    return {'seed': int(seed), 'bend': pick(a['bend']), 'bend_dir': rng.uniform(0, 2 * math.pi),
            'twist': pick(a['twist']) * rng.choice((-1, 1)), 'wave': pick(a['wave']), 'wave_n': rng.uniform(1.0, 2.0),
            'wave_phase': rng.uniform(0, 2 * math.pi), 'wave_dir': rng.uniform(0, 2 * math.pi),
            'taper': pick(a['taper']), 'lean': pick(a['lean']), 'lean_dir': rng.uniform(0, 2 * math.pi),
            'noise': pick(a['noise']), 'noise_seed': rng.randrange(1, 1 << 30),
            'sx': a['sx'], 'sy': a['sy'], 'sz': a['sz']}


def stretched(p):
    return any(abs(p.get(k, 1.0) - 1.0) > 1e-9 for k in STRETCH)


def deformer(frame, p, still_foot=False):
    """f(x, y, z) -> (x, y, z) for a model's frame (foot x, y, z, height, size) and settled numbers p. still_foot:
    its foot holds still and the change grows in above it, full from 30% of its height (what stands on the ground
    stays on it: roots, knees, a stalk's base)."""
    fx, fy, z0, H, S = frame
    cb, sb = math.cos(p['bend_dir']), math.sin(p['bend_dir'])
    cw, sw = math.cos(p['wave_dir']), math.sin(p['wave_dir'])
    cl, sl = math.cos(p['lean_dir']), math.sin(p['lean_dir'])
    L = math.radians(p['lean'])
    cL, sL = math.cos(L), math.sin(L)
    tw = math.radians(p['twist'])
    wl = S / 3.0
    ns = p['noise_seed']

    def f(x, y, z, w=1.0):
        h = min(1.0, max(0.0, (z - z0) / H))
        g = w
        if still_foot:
            g = min(1.0, max(0.0, (h - 0.05) / 0.25))
            g = w * g * g * (3 - 2 * g)
        dx, dy = x - fx, y - fy
        k = 1.0 + p['taper'] * h
        dx, dy = dx * k, dy * k
        if tw:
            a = tw * h
            ca, sa = math.cos(a), math.sin(a)
            dx, dy = dx * ca - dy * sa, dx * sa + dy * ca
        b = p['bend'] * H * h * h
        w = p['wave'] * H * math.sin(2 * math.pi * p['wave_n'] * h + p['wave_phase']) * h
        dx += b * cb + w * cw
        dy += b * sb + w * sw
        dz = z - z0
        if L:
            u = dx * cl + dy * sl
            u2, dz = u * cL + dz * sL, -u * sL + dz * cL
            dx, dy = dx + (u2 - u) * cl, dy + (u2 - u) * sl
        x2, y2, z2 = x + g * (fx + dx - x), y + g * (fy + dy - y), z + g * (z0 + dz - z)
        if p['noise']:
            m = p['noise'] * S * g
            x2 += m * noise3(ns, x / wl, y / wl, z / wl)
            y2 += m * noise3(ns + 1, x / wl, y / wl, z / wl)
            z2 += m * noise3(ns + 2, x / wl, y / wl, z / wl)
        return x2 * sx, y2 * sy, z0 + (z2 - z0) * sz
    sx, sy, sz = p.get('sx', 1.0), p.get('sy', 1.0), p.get('sz', 1.0)
    return f


def vary(data, seed, **amounts):
    """(the mesh's bytes changed, info). amounts: bend, twist, wave, taper, lean, noise (see the module's words)."""
    n = nif.Nif(data)
    if n.bsver != 100:
        raise VaryError('Only Skyrim SE meshes are varied.')
    for i, t in enumerate(n.types):
        if t in ('NiTriShape', 'NiTriStrips', 'BSDynamicTriShape'):
            raise VaryError('The mesh has a %s (old or face-moved shapes are not varied).' % t)
    shapes = _shapes(n)
    if not shapes:
        raise VaryError('The mesh has no shapes to vary.')
    world = []                                          # [(block no., R, t, s, layout, [local points], [world points])]
    for i, b, R, t, s in shapes:
        if b.get('skin', -1) >= 0:
            raise VaryError('%s is skinned (it moves with bones): skinned shapes are not varied.' % (b.get('name') or i))
        sph, desc, nv, start = _layout(data, n, i)
        flags = desc >> 44
        if not nv or not flags & nif.VF_VERTEX:
            continue
        stride = (desc & 0xF) * 4
        loc = [struct.unpack_from('<3f', data, start + k * stride) for k in range(nv)]
        wp = [tuple(t[a] + s * v for a, v in enumerate(nif._apply(R, q))) for q in loc]
        world.append((i, R, t, s, (sph, desc, nv, start, stride), loc, wp))
    if not world:
        raise VaryError('The mesh has no vertices to vary.')
    allw = [q for w in world for q in w[6]]
    lo = [min(q[a] for q in allw) for a in range(3)]
    hi = [max(q[a] for q in allw) for a in range(3)]
    H = max(hi[2] - lo[2], 1.0)
    S = max(hi[0] - lo[0], hi[1] - lo[1], H, 1.0)
    foot = [q for q in allw if q[2] <= lo[2] + 0.1 * H]
    frame = (sum(q[0] for q in foot) / len(foot), sum(q[1] for q in foot) / len(foot), lo[2], H, S)
    p = settle(seed, amounts)
    bhk = [t for t in n.types if t.startswith('bhk')]
    solid = bool(bhk)
    hulls = solid and _hulls_bendable(n)
    f = deformer(frame, p, still_foot=True)        # (its foot on the ground: nothing floats off it or sinks in)
    rebuild = solid and not hulls and stretched(p)      # (a compressed mesh can't stretch: made again as boxes)
    near = _collision_near(data) if solid and not hulls and not rebuild else None
    if near:                            # (the parts touching the solid hold still, the rest varies: a game tree's trunk
        f = deformer(frame, p, still_foot=True)   # keeps its collision, its crown bends; a rock, solid all over, hardly
                                        # moves; its foot still too, so roots on the ground neither float nor sink)
    eps = max(S * 1e-3, 0.01)
    out = bytearray(data)
    moved_low = moved = 0.0
    new_world = []
    for i, R, t, s, (sph, desc, nv, start, stride), loc, wp in world:
        flags = desc >> 44
        o_n, o_t = ((desc >> 16) & 0xF) * 4, ((desc >> 20) & 0xF) * 4
        has_n, has_t = bool(flags & nif.VF_NORMAL), bool(flags & nif.VF_TANGENT)
        newl = []
        for k, q in enumerate(wp):
            wq = near.weight(q) if near else 1.0
            q2 = f(*q, wq)
            d = math.dist(q, q2)
            moved = max(moved, d)
            if near and near(q):
                moved_low = max(moved_low, d)
            new_world.append(q2)
            lp = [(q2[a] - t[a]) / s for a in range(3)]
            lp = _tapply(R, lp)
            newl.append(lp)
            base = start + k * stride
            struct.pack_into('<3f', out, base, *lp)
            if not (has_n or has_t):
                continue
            # (the deformation's derivatives at this corner: columns ca, cb, cc)
            fx_ = f(q[0] + eps, q[1], q[2], wq)
            fy_ = f(q[0], q[1] + eps, q[2], wq)
            fz_ = f(q[0], q[1], q[2] + eps, wq)
            ca = [(fx_[a] - q2[a]) / eps for a in range(3)]
            cb = [(fy_[a] - q2[a]) / eps for a in range(3)]
            cc = [(fz_[a] - q2[a]) / eps for a in range(3)]
            bc, cA, ab = _cross(cb, cc), _cross(cc, ca), _cross(ca, cb)

            def bend_normal(v):
                w = nif._apply(R, v)
                r = [w[0] * bc[a] + w[1] * cA[a] + w[2] * ab[a] for a in range(3)]
                return _unit(_tapply(R, _unit(r)))

            def bend_dir(v):
                w = nif._apply(R, v)
                r = [w[0] * ca[a] + w[1] * cb[a] + w[2] * cc[a] for a in range(3)]
                return _unit(_tapply(R, _unit(r)))
            bx = struct.unpack_from('<f', data, base + 12)[0]
            by = _byte_to(data[base + o_n + 3]) if has_n else 0.0
            bz = _byte_to(data[base + o_t + 3]) if has_t else 0.0
            if has_t:
                B = bend_dir((bx, by, bz))
                struct.pack_into('<f', out, base + 12, B[0])
            else:
                B = (bx, by, bz)
            if has_n:
                N = bend_normal(tuple(_byte_to(x) for x in data[base + o_n:base + o_n + 3]))
                out[base + o_n:base + o_n + 4] = bytes((_to_byte(N[0]), _to_byte(N[1]), _to_byte(N[2]), _to_byte(B[1])))
            if has_t:
                T = bend_dir(tuple(_byte_to(x) for x in data[base + o_t:base + o_t + 3]))
                out[base + o_t:base + o_t + 4] = bytes((_to_byte(T[0]), _to_byte(T[1]), _to_byte(T[2]), _to_byte(B[2])))
        l0 = [min(q[a] for q in newl) for a in range(3)]
        l1 = [max(q[a] for q in newl) for a in range(3)]
        mid = [(l0[a] + l1[a]) / 2 for a in range(3)]
        rad = max(math.dist(q, mid) for q in newl)
        struct.pack_into('<4f', out, sph, *mid, rad)
    w0 = [min(q[a] for q in new_world) for a in range(3)]
    w1 = [max(q[a] for q in new_world) for a in range(3)]
    for i, t in enumerate(n.types):
        if t == 'BSBound':
            r = nif.Reader(data, n.offsets[i])
            r.i32()
            struct.pack_into('<6f', out, r.p, *[(w0[a] + w1[a]) / 2 for a in range(3)],
                             *[(w1[a] - w0[a]) / 2 for a in range(3)])
    info = {k: round(v, 3) if isinstance(v, float) else v for k, v in p.items() if not k.endswith('_seed')}
    info['moved'] = round(moved, 1)
    info['size'] = [round(hi[a] - lo[a], 1) for a in range(3)]
    if hulls:
        out = _bend_hulls(bytes(out), n, f)
        info['collision'] = 'bent with it (its convex solids reshaped)'
    elif rebuild:
        import boxcoll
        out, boxes = boxcoll.rebuild(bytes(out), f)
        info['collision'] = 'made again as %d boxes, stretched with it' % boxes
        info['boxes'] = boxes
    elif solid and near:
        info['collision'] = ("kept as it was (a kind Skyforge can't rebuild): the parts touching it held still%s"
                             % (', yet the surface moved up to %.0f units where it touches it: use smaller amounts'
                                % moved_low if moved_low > 8 else ''))
    elif solid:
        info['collision'] = ("kept as it was (a kind Skyforge can't rebuild, nor read here): its foot held still; "
                             'check it in game')
    return bytes(out), info


# ---------- collision that bends with the model ----------
# Convex solids (bhkConvexVerticesShape: Model Maker's, and many of the game's props) are their corners and the
# planes of their faces: the corners are moved as the model's surface is, the faces worked out again round them. Only
# when every solid hangs on one plain body (bhkRigidBody, no transform of its own) on the model's root; anything else
# (Havok's compressed meshes, which only Havok's tools can build) is kept, the model's foot held still.
HAVOK = 69.99125                # game units per Havok unit (Skyrim)
_BENDABLE = {'bhkCollisionObject', 'bhkRigidBody', 'bhkListShape', 'bhkConvexVerticesShape'}


def _hulls_bendable(n):
    bhk = [t for t in n.types if t.startswith('bhk')]
    if not set(bhk) <= _BENDABLE or bhk.count('bhkCollisionObject') != 1 or 'bhkConvexVerticesShape' not in bhk:
        return False
    root = n.block(0)
    return bool(root) and 0 <= root.get('collision', -1) < len(n.types) and \
        n.types[root['collision']] == 'bhkCollisionObject'


def _collision_near(data, reach=24.0, cell=48.0):
    """near(point) -> True when a point is within `reach` of the mesh's collision surface (game units): its corners and
    points along its triangles, kept in a coarse grid. None when there is none to read. (The solid's box took in half a
    tree's crown and called every tile off: 6 Dec 2026, the Vary window's first run.)"""
    try:
        import havok
        pts = []
        for b in havok.collision(data).get('bodies', []):
            for sh in b.get('shapes', []):
                m = sh.get('mesh') or {}
                v, tri = m.get('v') or [], m.get('i') or m.get('t') or []
                P = [v[k:k + 3] for k in range(0, len(v) - 2, 3)]
                pts += P
                for k in range(0, len(tri) - 2, 3):
                    a, b2, c = (P[tri[k + j]] for j in range(3)) if max(tri[k:k + 3]) < len(P) else (None,) * 3
                    if a is None:
                        continue
                    for u, w in ((1 / 3, 1 / 3), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)):
                        pts.append([a[x] + u * (b2[x] - a[x]) + w * (c[x] - a[x]) for x in range(3)])
                pts += [list(q) for q in sh.get('hull') or []]
        if not pts:
            return None
    except Exception:
        return None
    grid = {}
    for q in pts:
        grid.setdefault(tuple(int(math.floor(q[a] / cell)) for a in range(3)), []).append(q)
    r2 = reach * reach

    def dist(q, cap=96.0):
        c0 = [int(math.floor(q[a] / cell)) for a in range(3)]
        k = int(math.ceil(cap / cell))
        best = cap * cap
        for dx in range(-k, k + 1):
            for dy in range(-k, k + 1):
                for dz in range(-k, k + 1):
                    for p in grid.get((c0[0] + dx, c0[1] + dy, c0[2] + dz), ()):
                        d2 = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2
                        if d2 < best:
                            best = d2
        return math.sqrt(best)

    def weight(q):
        t = min(1.0, max(0.0, (dist(q) - 16.0) / 64.0))
        return t * t * (3 - 2 * t)

    def near(q):
        c0 = [int(math.floor(q[a] / cell)) for a in range(3)]
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for p in grid.get((c0[0] + dx, c0[1] + dy, c0[2] + dz), ()):
                        if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 <= r2:
                            return True
        return False
    near.weight = weight
    near.dist = dist
    return near


def _collision_box(data):
    """The box round a mesh's collision in game units ((lo xyz), (hi xyz)), or None."""
    try:
        import havok
        pts = []
        for b in havok.collision(data).get('bodies', []):
            for s in b.get('shapes', []):
                v = (s.get('mesh') or {}).get('v') or []
                pts += [v[k:k + 3] for k in range(0, len(v) - 2, 3)]
                pts += [list(q) for q in s.get('hull') or []]
        if not pts:
            return None
        return ([min(q[a] for q in pts) for a in range(3)], [max(q[a] for q in pts) for a in range(3)])
    except Exception:
        return None


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def hull_planes(points):
    """The faces of the convex hull round points: [(nx, ny, nz, d)] with n.p + d <= 0 inside, and the points on the
    hull (its corners). Every plane through three points with all the others behind it (a solid's few dozen corners)."""
    pts = []
    for q in points:
        if all(math.dist(q, r) > 1e-5 for r in pts):
            pts.append(tuple(q))
    if len(pts) < 4:
        raise VaryError('a solid lost its shape (fewer than four corners)')
    size = max(math.dist(q, pts[0]) for q in pts) or 1.0
    tol = 1e-6 * max(size, 1.0) * 10
    planes = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            e1 = [pts[j][a] - pts[i][a] for a in range(3)]
            for k in range(j + 1, len(pts)):
                nm = _cross(e1, [pts[k][a] - pts[i][a] for a in range(3)])
                ln = math.sqrt(_dot(nm, nm))
                if ln < 1e-9 * size * size:
                    continue
                nm = (nm[0] / ln, nm[1] / ln, nm[2] / ln)
                d = -_dot(nm, pts[i])
                side = [_dot(nm, q) + d for q in pts]
                if max(side) <= tol:
                    pl = (nm[0], nm[1], nm[2], d)
                elif min(side) >= -tol:
                    pl = (-nm[0], -nm[1], -nm[2], -d)
                else:
                    continue
                if not any(_dot(pl, q) > 1 - 1e-7 and abs(pl[3] - q[3]) < tol for q in planes):
                    planes.append(pl)
    if len(planes) < 4:
        raise VaryError('a solid went flat')
    corners = [q for q in pts if sum(1 for pl in planes if abs(_dot(pl, q) + pl[3]) <= tol) >= 3]
    return planes, corners


def _bend_hulls(data, n, f):
    """data with every convex solid's corners moved by f (game units, the model's own space: a plain body on the
    root) and its planes made again, the solid's radius kept (the planes the radius outside the corners, as Havok
    keeps them); the header's block sizes follow a block that grew or shrank."""
    blocks = [(i, n.offsets[i], n.sizes[i]) for i, t in enumerate(n.types) if t == 'bhkConvexVerticesShape']
    sizes = list(n.sizes)
    table = data.find(struct.pack('<%dI' % len(sizes), *sizes))
    if table < 0:
        raise VaryError('the mesh\'s block table wasn\'t found')
    out = data
    for i, o, size in reversed(blocks):
        head = data[o:o + 32]                       # (material, radius, two properties)
        radius = struct.unpack_from('<f', data, o + 4)[0]
        nv = struct.unpack_from('<I', data, o + 32)[0]
        core = [struct.unpack_from('<3f', data, o + 36 + 16 * k) for k in range(nv)]
        moved = [tuple(c / HAVOK for c in f(*(x * HAVOK for x in q))) for q in core]
        planes, corners = hull_planes(moved)
        planes = [(a, b, c, d - radius) for a, b, c, d in planes]    # (the outer surface, the radius out)
        blk = (head + struct.pack('<I', len(corners)) + b''.join(struct.pack('<4f', *q, 0.0) for q in corners)
               + struct.pack('<I', len(planes)) + b''.join(struct.pack('<4f', *pl) for pl in planes))
        out = out[:o] + blk + out[o + size:]
        sizes[i] = len(blk)
    return out[:table] + struct.pack('<%dI' % len(sizes), *sizes) + out[table + 4 * len(sizes):]

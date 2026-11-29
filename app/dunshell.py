"""Is a dungeon sealed? Every face of its pieces (sloped vaults and small ones included, unlike survey.Geometry), filed
by grid square, and a walk over its floor at standing height from a point inside:
  - a step onto floor (no higher than STEP up, no lower than DROP down) is walked on;
  - where there's no floor to step to, something must stand in the way (a face crossing the step at knee or chest
    height), else it is an edge into the void: a leak;
  - every spot walked on must have something over it (within SKY), else it is open to the void above: a leak.
check() gives the counts and where the leaks are, for New dungeon to refuse a build that has any (calibrated on the
game's own dungeons: the same walk over them)."""
import math

import nif

GRID = 128.0
STEP = 40.0         # (a stair's rise a person walks up)
DROP = 700.0        # (a ledge a person may drop from to a floor below: further is a fall into nothing)
SKY = 4000.0
SPACE = 48.0        # (how far apart the walk's spots are)


class Shapes:
    """Every face of a model, in its own frame, read once."""

    def __init__(self, gd):
        self.gd, self.models = gd, {}

    def get(self, model):
        got = self.models.get(model)
        if got is None:
            tris = []
            try:
                shapes = nif.mesh_from_nif(self.gd.read_file('meshes\\' + model), max_verts=80000)
            except Exception:
                shapes = []
            for sh in shapes:
                if sh.get('alpha') in ('fx', 'blend'):
                    continue
                v, idx = sh['p'], sh['i']
                for k in range(0, len(idx) - 2, 3):
                    i0, i1, i2 = 3 * idx[k], 3 * idx[k + 1], 3 * idx[k + 2]
                    tris.append(((v[i0], v[i0 + 1], v[i0 + 2]), (v[i1], v[i1 + 1], v[i1 + 2]), (v[i2], v[i2 + 1], v[i2 + 2])))
            got = self.models[model] = tris
        return got


def _rot(rx, ry, rz):
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rxm = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    rym = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rzm = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    mul = lambda m, n: tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(rxm, rym), rzm)


class Shell:
    def __init__(self):
        self.grid = {}

    def add(self, tris, pos, rot, scale=1.0):
        R = _rot(*rot)
        px, py, pz = pos
        for tri in tris:
            w = []
            for x, y, z in tri:
                x, y, z = x * scale, y * scale, z * scale
                w.append((R[0][0] * x + R[0][1] * y + R[0][2] * z + px, R[1][0] * x + R[1][1] * y + R[1][2] * z + py,
                          R[2][0] * x + R[2][1] * y + R[2][2] * z + pz))
            xs, ys = [p[0] for p in w], [p[1] for p in w]
            t = (w[0], w[1], w[2], min(p[2] for p in w), max(p[2] for p in w))
            for gx in range(int(math.floor(min(xs) / GRID)), int(math.floor(max(xs) / GRID)) + 1):
                for gy in range(int(math.floor(min(ys) / GRID)), int(math.floor(max(ys) / GRID)) + 1):
                    self.grid.setdefault((gx, gy), []).append(t)

    def column(self, x, y):
        """Heights where the upright line through (x, y) meets a face, low to high."""
        out = []
        for a, b, c, _lo, _hi in self.grid.get((int(math.floor(x / GRID)), int(math.floor(y / GRID))), ()):
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
            if l1 < -1e-4:
                continue
            l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
            l3 = 1 - l1 - l2
            if l2 < -1e-4 or l3 < -1e-4:
                continue
            out.append(l1 * a[2] + l2 * b[2] + l3 * c[2])
        out.sort()
        return out

    def floor_at(self, x, y, z):
        """The highest face under (x, y) at most STEP above z (with a hair to each side for seams), or None."""
        for dx, dy in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
            hs = [h for h in self.column(x + dx, y + dy) if h <= z + STEP]
            if hs:
                return hs[-1]
        return None

    def blocked(self, x0, y0, x1, y1, z):
        """Does a face cross the level segment from (x0, y0) to (x1, y1) at height z?"""
        seen = set()
        for gx in range(int(math.floor(min(x0, x1) / GRID)), int(math.floor(max(x0, x1) / GRID)) + 1):
            for gy in range(int(math.floor(min(y0, y1) / GRID)), int(math.floor(max(y0, y1) / GRID)) + 1):
                for t in self.grid.get((gx, gy), ()):
                    if id(t) in seen or t[3] > z or t[4] < z:
                        continue
                    seen.add(id(t))
                    if _seg_tri(x0, y0, x1, y1, z, t):
                        return True
        return False


def _seg_tri(x0, y0, x1, y1, z, t):
    """Möller–Trumbore for the level segment against a triangle."""
    a, b, c = t[0], t[1], t[2]
    dx, dy = x1 - x0, y1 - y0
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    # p = d x e2 with d = (dx, dy, 0)
    px, py, pz = dy * e2[2], -dx * e2[2], dx * e2[1] - dy * e2[0]
    det = e1[0] * px + e1[1] * py + e1[2] * pz
    if abs(det) < 1e-9:
        return False
    inv = 1.0 / det
    sx, sy, sz = x0 - a[0], y0 - a[1], z - a[2]
    u = (sx * px + sy * py + sz * pz) * inv
    if u < 0 or u > 1:
        return False
    qx, qy, qz = sy * e1[2] - sz * e1[1], sz * e1[0] - sx * e1[2], sx * e1[1] - sy * e1[0]
    v = (dx * qx + dy * qy) * inv
    if v < 0 or u + v > 1:
        return False
    s = (e2[0] * qx + e2[1] * qy + e2[2] * qz) * inv
    return 0.0 <= s <= 1.0


def start_near(shell, x, y, z, reach=400):
    """A spot near (x, y, z) standing on a floor with room overhead (a door's own step, say), or None."""
    for r in range(0, int(reach) + 1, 24):
        for a in range(0, 360, 30 if r else 360):
            px, py = x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))
            f = shell.floor_at(px, py, z + 60)
            if f is None or abs(f - z) > 120:
                continue
            hs = [h for h in shell.column(px, py) if h > f + 5]
            if not hs or hs[0] > f + 150:
                return (px, py, f)
    return None


def check(shell, start, limit=60000, radius=None):
    """Walk from start (x, y, z: a point standing on the floor inside), within radius of it when given. {spots, edges, open, leaks: [(x, y, z, why)]}."""
    sx, sy, sz = start
    f = shell.floor_at(sx, sy, sz + 20)
    if f is None:
        return {'spots': 0, 'edges': 0, 'open': 0, 'leaks': [(sx, sy, sz, 'no floor at the start')]}
    key = lambda x, y: (int(round(x / SPACE)), int(round(y / SPACE)))
    seen = {key(sx, sy): f}
    todo = [(sx, sy, f)]
    leaks, edges, open_ = [], 0, 0
    while todo and len(seen) < limit:
        x, y, z = todo.pop()
        hs = [h for h in shell.column(x, y) if h > z + 90]
        if not hs or hs[0] > z + SKY:
            open_ += 1
            leaks.append((x, y, z, 'open above'))
        for dx, dy in ((SPACE, 0), (-SPACE, 0), (0, SPACE), (0, -SPACE)):
            nx, ny = x + dx, y + dy
            k = key(nx, ny)
            if k in seen:
                continue
            if radius and math.hypot(nx - sx, ny - sy) > radius:
                continue
            # (a wall or a step too high in the way: not walked through)
            if shell.blocked(x, y, nx, ny, z + 60) or shell.blocked(x, y, nx, ny, z + 120):
                continue
            g = shell.floor_at(nx, ny, z)
            if g is not None and g < z - DROP:
                # (a drop onto something far below: a fall, not a way out; not walked)
                seen[k] = None
                continue
            if g is None:
                edges += 1
                leaks.append((nx, ny, z, 'edge into nothing'))
                seen[k] = None
                continue
            seen[k] = g
            todo.append((nx, ny, g))
    return {'spots': sum(1 for v in seen.values() if v is not None), 'edges': edges, 'open': open_, 'leaks': leaks}

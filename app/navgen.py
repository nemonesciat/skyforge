"""Navmesh generation: where a person can walk in a cell, from its solid geometry, as a navmesh the game reads.

A heightfield like Recast's, in plain Python: the room's triangles (world positions) are sampled on a grid of CS
units. Flat-enough surfaces (up to MAX_SLOPE) are floor candidates; every surface, steep ones sampled over their area,
is solid. A floor point is walkable when nothing solid is between CLIMB and HEIGHT above it (head room; a table top,
a bed or a wall stands in the way). Walkable points next to each other join when their heights differ by at most
CLIMB (stairs, ramps, rugs). The edge of the walkable area is pulled back ERODE steps from walls and drops; only the
parts a door reaches are kept (or, with no doors, the biggest), and small islands go.

The result is laid out as the game's own navmeshes are (measured over the game's 20,224, 28 Nov 2026): triangles
wound counter-clockwise seen from above, edge k joining vertex k and k+1 and naming the triangle across it (-1 none),
flags 0x0800 (0x0C00 on a door's triangle, with the door CRC 0xE48B73F3), the lookup grid's divisor from the triangle
count (1 up to 16, then 2 up to 49, then one more each 50, at most 12), its squares the bounds' extent / divisor,
each listing every triangle whose outline touches it.

Quads of equal height are merged into larger rectangles (fanned from a centre point, so no edge ends half way along
another and every edge stays shared), which keeps triangle counts near the game's own.
"""
import math

import navmesh

CS = 12.0            # grid step (units): fine enough that a steep stair puts one step face in a column
HEIGHT = 110.0       # head room a person needs
CLIMB = 36.0         # the most a step may rise
MAX_SLOPE = 50.0     # degrees
ERODE = 1            # grid steps kept clear of walls and drops (12 units: two cut narrow stairs in half)
MIN_REGION = 40      # walkable points: smaller islands are dropped
DOOR_REACH = 200.0   # how far from a door its triangle may be
DOOR_CRC = 0xE48B73F3
FLAG_FOUND, FLAG_DOOR, FLAG_WATER = 0x0800, 0x0400, 0x0200
WATER_DEPTH = 0.0    # a triangle whose highest point is this far under the water's surface is water (as the game's)
COVER_MIN = 64.0     # a wall at least this high beside an open edge gives cover (heights 4..15 in steps of 16)
COVER_LOW = 40.0     # one from this high up to COVER_MIN low cover, height 2 (the game's exteriors: 2, never 3)
CS_OUT = 32.0        # outside: 4096 / 32 = 128 steps a cell, its border on grid points
MIN_REGION_OUT = 150 # outside: smaller walkable patches (a roof, a rock top, a tree) are left out
MIN_REGION_SEAM = 12 # outside: a patch at least this big is kept when it runs on into a neighbour's navmesh
PLANK_GAP = 10.0     # outside: a grid point this near a floor's edge, floor either side of it, stands over a gap between planks
DOOR_STEPS = 64      # outside: how far from a door its own deck is followed (grid steps) when trimming cut it off
TOL_OUT = 8.0        # outside: how far a point may stand off the plane of the face it is merged into


class Grid:
    def __init__(self, x0, y0, nx, ny, cs=CS):
        self.x0, self.y0, self.nx, self.ny, self.cs = x0, y0, nx, ny, cs
        self.clip = False
        self.floor = {}     # (i, j) -> [z]
        self.solid = {}     # (i, j) -> [z]
        self.beside = {}    # (i, j) -> [(z, direction x, y)] floor edges within PLANK_GAP of a point (outside)

    def col(self, x, y):
        return int(math.floor((x - self.x0) / self.cs + 0.5)), int(math.floor((y - self.y0) / self.cs + 0.5))


def _raster(grid, tris):
    """tris: [(a, b, c)] of (x, y, z). Fills the grid's floor and solid samples."""
    cos_max = math.cos(math.radians(MAX_SLOPE))
    floor, solid = grid.floor, grid.solid
    x0, y0, CS = grid.x0, grid.y0, grid.cs
    # (a fixed area, outside: nothing kept past its edges, so a cell's border points are the next cell's too)
    lim = grid.nx - 1, grid.ny - 1
    for a, b, c in tris:
        if grid.clip and (max(a[0], b[0], c[0]) < x0 - CS or min(a[0], b[0], c[0]) > x0 + (lim[0] + 1) * CS or
                          max(a[1], b[1], c[1]) < y0 - CS or min(a[1], b[1], c[1]) > y0 + (lim[1] + 1) * CS):
            continue
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln < 1e-6:
            continue
        if abs(nz) / ln >= cos_max:
            # flat enough: every grid point inside its outline, at the plane's height there
            gap = PLANK_GAP if grid.clip else 0.0
            i0 = int(math.ceil((min(a[0], b[0], c[0]) - gap - x0) / CS)); i1 = int(math.floor((max(a[0], b[0], c[0]) + gap - x0) / CS))
            j0 = int(math.ceil((min(a[1], b[1], c[1]) - gap - y0) / CS)); j1 = int(math.floor((max(a[1], b[1], c[1]) + gap - y0) / CS))
            if grid.clip:
                i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, lim[0]), min(j1, lim[1])
            den = uy * vx - ux * vy
            if abs(den) < 1e-9:
                continue
            for i in range(i0, i1 + 1):
                px = x0 + i * CS - a[0]
                for j in range(j0, j1 + 1):
                    py = y0 + j * CS - a[1]
                    s = (py * vx - px * vy) / den
                    t = (px * uy - py * ux) / den
                    if s < -1e-6 or t < -1e-6 or s + t > 1 + 1e-6:
                        if gap:
                            e = _edge(x0 + i * CS, y0 + j * CS, a, b, c, gap)
                            if e:
                                grid.beside.setdefault((i, j), []).append(e)
                        continue
                    z = a[2] + s * uz + t * vz
                    floor.setdefault((i, j), []).append(z)
                    solid.setdefault((i, j), []).append(z)
        else:
            # steep (walls, the sides of things): sampled over its area, each sample solid at its height
            lu = math.sqrt(ux * ux + uy * uy + uz * uz); lv = math.sqrt(vx * vx + vy * vy + vz * vz)
            nu = max(1, int(lu / (CS * 0.5)) + 1); nv = max(1, int(lv / (CS * 0.5)) + 1)
            for p in range(nu + 1):
                s = p / nu
                for q in range(nv + 1):
                    t = q / nv
                    if s + t > 1:
                        break
                    x = a[0] + s * ux + t * vx; y = a[1] + s * uy + t * vy; z = a[2] + s * uz + t * vz
                    k = (int(math.floor((x - x0) / CS + 0.5)), int(math.floor((y - y0) / CS + 0.5)))
                    if grid.clip and not (0 <= k[0] <= lim[0] and 0 <= k[1] <= lim[1]):
                        continue
                    solid.setdefault(k, []).append(z)


def _edge(x, y, a, b, c, reach):
    """Where a triangle's outline comes nearest a point beside it: (height, direction x, y), or None past reach."""
    best, bd = None, reach * reach
    for p, q in ((a, b), (b, c), (c, a)):
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / n)) if n else 0.0
        ex, ey = p[0] + t * dx - x, p[1] + t * dy - y
        d = ex * ex + ey * ey
        if d <= bd:
            best, bd = (p[2] + t * (q[2] - p[2]), ex, ey), d
    if best is None:
        return None
    n = math.sqrt(bd) or 1.0
    return best[0], best[1] / n, best[2] / n


def _planks(grid):
    """Outside: floor added at the points that fell between two planks. The grid is 32 units wide and a deck's planks lie
    some 5 to 15 apart, so a point over a gap read as a hole and cut a gangway in two (Black Marsh's stilt walkways, 12
    Dec 2026). Only a point with floor within PLANK_GAP of it on two opposite sides, at about one height."""
    for k, es in grid.beside.items():
        have = grid.floor.get(k, ())
        best = None
        for n, (z, x, y) in enumerate(es):
            for zz, xx, yy in es[n + 1:]:
                if abs(z - zz) <= 12 and x * xx + y * yy < -0.5 and (best is None or max(z, zz) > best):
                    best = max(z, zz)
        if best is not None and not any(abs(z - best) <= 24 for z in have):
            grid.floor.setdefault(k, []).append(best)


def _walkable(grid):
    """{(i, j): [z]} walkable floor heights a column."""
    out = {}
    for k, zs in grid.floor.items():
        zs = sorted(zs)
        sol = sorted(grid.solid.get(k, []))
        keep = []
        for z in zs:
            if keep and z - keep[-1] < 6:
                keep[-1] = max(keep[-1], z)          # (a rug on a floor: one surface)
                continue
            keep.append(z)
        ok = []
        for z in keep:
            if any(z + CLIMB < s <= z + HEIGHT for s in sol):
                continue
            if ok and z - ok[-1] <= CLIMB:
                ok[-1] = z                  # (two surfaces a step apart in one column: you stand on the higher;
                continue                    # both kept, their faces overlapped and an edge served three, 28 Nov 2026)
            ok.append(z)
        if ok:
            out[k] = ok
    return out


def _near(walk, k, z):
    """The walkable height at column k joining z (within CLIMB), or None."""
    best = None
    for zz in walk.get(k, ()):
        d = abs(zz - z)
        if d <= CLIMB and (best is None or d < abs(best - z)):
            best = zz
    return best


N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def _erode(walk, steps, solid=None):
    """Pull the walkable edge back from walls and things standing in the way (a neighbour with something solid
    above what a step may rise, up to head height), not from open drops or the next stair step: the game's navmeshes run to a ledge or a stair's open side,
    and trimming those cut narrow stairs in two (Breezehome's, 28 Nov 2026)."""
    for _ in range(steps):
        gone = []
        for (i, j), zs in walk.items():
            for z in zs:
                for di, dj in N8:
                    n = (i + di, j + dj)
                    if _near(walk, n, z) is not None:
                        continue
                    if solid is None or any(z + CLIMB < s <= z + HEIGHT for s in solid.get(n, ())):
                        gone.append(((i, j), z))
                        break
        for k, z in gone:
            walk[k] = [x for x in walk[k] if x != z]
            if not walk[k]:
                del walk[k]
    return walk


def _regions(walk):
    """[[(i, j, z)]] joined walkable points, biggest first."""
    seen, out = set(), []
    for k, zs in walk.items():
        for z in zs:
            if (k, z) in seen:
                continue
            reg, stack = [], [(k, z)]
            seen.add((k, z))
            while stack:
                (i, j), zz = stack.pop()
                reg.append((i, j, zz))
                for di, dj in N4:
                    n = (i + di, j + dj)
                    z2 = _near(walk, n, zz)
                    if z2 is not None and (n, z2) not in seen:
                        seen.add((n, z2))
                        stack.append((n, z2))
            out.append(reg)
    out.sort(key=len, reverse=True)
    return out


def _door_decks(raw, kept, doors, grid):
    """Outside: the floor a door opens on that isn't in any kept patch, as patches to keep however small. A house on
    stilts has a deck of about 140 grid points, under MIN_REGION_OUT, and trimming 32 units off it at walls, rails and
    posts left 6 to 41, so its door never got any navmesh (Black Marsh, 12 Dec 2026: 22 homes). From the door the
    untrimmed floor (raw) is followed to the kept ground, DOOR_STEPS steps at most, so a narrow deck or gangway
    reaches the shore where one leads there."""
    x0, y0, cs = grid.x0, grid.y0, grid.cs
    cols = {}
    for r in kept:
        for i, j, z in r:
            cols.setdefault((i, j), []).append(z)
    # (ground: kept points joined by whole quads into patches of MIN_REGION_OUT or more. A row of single points, all
    # trimming leaves of a narrow gangway, makes no navmesh, so it joins nothing)
    links = {}
    for (i, j), zs in cols.items():
        for z in zs:
            q = [(i, j, z)] + [(i + a, j + b, _near(cols, (i + a, j + b), z)) for a, b in ((1, 0), (0, 1), (1, 1))]
            if all(c[2] is not None for c in q):
                for c in q[1:]:
                    links.setdefault(q[0], []).append(c)
                    links.setdefault(c, []).append(q[0])
    have, seen = set(), set()
    for p in links:
        if p in seen:
            continue
        patch, stack = [], [p]
        seen.add(p)
        while stack:
            c = stack.pop()
            patch.append(c)
            for n in links[c]:
                if n not in seen:
                    seen.add(n)
                    stack.append(n)
        if len(patch) >= MIN_REGION_OUT:
            have.update(patch)
    out = []
    for d in doors:
        x, y, z = d[4] if len(d) > 4 and d[4] else d[:3]
        ci, cj = grid.col(x, y)
        near = [(math.hypot(x0 + i * cs - x, y0 + j * cs - y) + abs(zz - z) * 0.5, i, j, zz)
                for i in range(ci - 3, ci + 4) for j in range(cj - 3, cj + 4) for zz in raw.get((i, j), ())
                if abs(zz - z) <= CLIMB * 2]
        if not near or any((i, j, zz) in have and abs(zz - z) <= CLIMB for _o, i, j, zz in near):
            continue                            # (no floor there at all, or it's in a kept patch already)
        _o, i, j, zz = min(near)
        new, seen, edge = [], {(i, j, zz)}, [(i, j, zz)]
        for _step in range(DOOR_STEPS):
            nxt = []
            for i, j, zz in edge:
                new.append((i, j, zz))
                for di, dj in N4:
                    z2 = _near(raw, (i + di, j + dj), zz)
                    q = (i + di, j + dj, z2)
                    if z2 is not None and q not in seen:
                        seen.add(q)
                        if q not in have:       # (the kept ground is reached: no further that way)
                            nxt.append(q)
            edge = nxt
            if not edge:
                break
        if len(new) >= 4:
            out.append(new)
            have.update(new)
    return out


def _tri_off(x, y, a, b, c):
    """(how far a point is from a triangle seen from above, the triangle's height nearest it): 0 off when over it."""
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) > 1e-9:
        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        if u >= 0 and v >= 0 and u + v <= 1:
            return 0.0, u * a[2] + v * b[2] + (1 - u - v) * c[2]
    best = None
    for p, q in ((a, b), (b, c), (c, a)):
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / n)) if n else 0.0
        off = math.hypot(p[0] + t * dx - x, p[1] + t * dy - y)
        if best is None or off < best[0]:
            best = off, p[2] + t * (q[2] - p[2])
    return best


def door_triangle(verts, tris, at, taken=(), reach=DOOR_REACH):
    """The triangle a door is tied to: the one under the point `at` (where the door lets people out), else the nearest
    to it within reach and 150 up or down; None when there's none. Measured to the triangle itself, not its centre:
    open ground is big triangles whose centres are far off, and a tiny walled-in patch (the bare ground inside a hollow
    house) had won the door, so nobody could walk in or out (12 Dec 2026: 30 of a world's 171 houses, and 30 more had
    no door triangle at all)."""
    x, y, z = at
    best, bs = None, None
    for i, t in enumerate(tris):
        if i in taken or t[6] & navmesh.TRI_DELETED:
            continue
        a, b, c = (verts[v] for v in t[:3])
        if (min(a[0], b[0], c[0]) - x > reach or x - max(a[0], b[0], c[0]) > reach
                or min(a[1], b[1], c[1]) - y > reach or y - max(a[1], b[1], c[1]) > reach):
            continue
        off, h = _tri_off(x, y, a, b, c)
        if off >= reach or abs(h - z) >= 150:
            continue
        score = off + abs(h - z) * 0.5
        if best is None or score < bs:
            best, bs = i, score
    return best


def generate(tris, doors=(), cell=0, area=None, water=None, seams=None, cover=True, ground=None, simplify=True,
             stands=()):
    """tris: [(a, b, c)] world triangles of the cell's solid things; doors: [(x, y, z, door ref form ID as the plugin
    writes it[, (x, y, z) where it lets people out])]. Outside, area = (x0, y0, size) the cell's square: a coarser grid (CS_OUT) laid exactly on it, so the
    next cell's navmesh has the same points along the shared edge; every walkable patch of MIN_REGION_OUT points or
    more kept, and the floor a door opens on however small (_door_decks). seams {side (0 west, 1 east, 2 south, 3 north): [(lo, zlo, hi, zhi)]}: a neighbour's border edges
    along that side (a navmesh not made now): this cell's border there takes the neighbour's points, so the two join
    one to one (_seam). Ground under water is kept, its triangles flagged as water (the game's lie on the river bed).
    ground: outside, the cell's 33 x 33 land heights: open ground is then simplified toward the game's density
    (_simplify).
    Open edges at the foot of a wall get cover. Returns (navmesh dict for navmesh.encode, stats) or (None, stats)."""
    stats = {'triangles_in': len(tris)}
    if not tris:
        return None, dict(stats, why='Nothing solid in this cell to stand on.')
    if area:
        CS = CS_OUT
        x0, y0, size = area
        grid = Grid(x0, y0, int(round(size / CS)) + 1, int(round(size / CS)) + 1, CS)
        grid.clip = True
    else:
        CS = globals()['CS']
        xs = [p[0] for t in tris for p in t]; ys = [p[1] for t in tris for p in t]
        x0, y0 = math.floor(min(xs) / CS) * CS, math.floor(min(ys) / CS) * CS
        grid = Grid(x0, y0, int((max(xs) - x0) / CS) + 2, int((max(ys) - y0) / CS) + 2)
        grid.clip = False
    _raster(grid, tris)
    if area:
        _planks(grid)
    walk = _walkable(grid)
    stats['walkable_points'] = sum(len(v) for v in walk.values())
    raw = {k: list(v) for k, v in walk.items()} if area and (doors or stands) else None
    walk = _erode(walk, ERODE, grid.solid)
    regs = [r for r in _regions(walk) if len(r) >= MIN_REGION]
    if area:
        # (a smaller patch is kept too where it runs on into a neighbour's navmesh across a seamed side)
        onward = _onward(seams, grid) if seams else (lambda r: False)
        kept = [r for r in regs if len(r) >= MIN_REGION_OUT or (len(r) >= MIN_REGION_SEAM and onward(r))] or regs[:1]
        if doors or stands:
            # (stands: where people and furniture stand, (x, y, z). A walk-in hut's room is a patch of 80 to 190 points
            # behind a doorway that trimming closes, so the people living in it had no navmesh under them and couldn't
            # leave: Black Marsh's reed huts, 13 Dec 2026. Their floor is kept and followed out like a door's deck)
            kept = kept + _door_decks(raw, kept, list(doors) + [tuple(p[:3]) for p in stands], grid)
    elif doors:
        def reached(r):
            for dx, dy, dz in (d[:3] for d in doors):
                for i, j, z in r:
                    if abs(x0 + i * CS - dx) < DOOR_REACH and abs(y0 + j * CS - dy) < DOOR_REACH and abs(z - dz) < 150:
                        return True
            return False
        kept = [r for r in regs if reached(r)] or regs[:1]
    else:
        kept = regs[:1]
    pts = {}
    for r in kept:
        for i, j, z in r:
            pts.setdefault((i, j), []).append(z)
    stats['kept_points'] = sum(len(v) for v in pts.values())
    if not pts:
        return None, dict(stats, why='No floor with room to stand was found.')

    # (heights snapped to 2 units, so a floor that's flat to the eye merges, and every face agrees on a shared point)
    pts = {k: sorted(set(round(z / 2.0) * 2.0 for z in zs)) for k, zs in pts.items()}
    # quads: a point and its three neighbours up and right, all joined
    quads = {}
    for (i, j), zs in pts.items():
        for z in zs:
            zr = _near(pts, (i + 1, j), z); zu = _near(pts, (i, j + 1), z)
            zd = _near(pts, (i + 1, j + 1), z)
            if zr is None or zu is None or zd is None:
                continue
            if abs(zd - zr) > CLIMB or abs(zd - zu) > CLIMB:
                continue
            quads[(i, j, round(z, 1))] = (z, zr, zu, zd)

    verts, vat = [], {}

    def vert(i, j, z):
        key = (i, j, round(z, 1))
        if key not in vat:
            vat[key] = len(verts)
            verts.append((x0 + i * CS, y0 + j * CS, z))
        return vat[key]

    # Runs of quads on one plane (flat floors, and outside the ground's slopes) merged into rectangles, greedy, up
    # to MAX_RECT a side: every corner within TOL of the plane the first quad sets. A rectangle's border keeps its
    # corners and any point where another face has a corner (so no edge ends half way along another and every edge
    # stays shared); with just its corners it's two triangles, else a fan from its centre. Border points keep their
    # own sampled heights, so faces either side of an edge agree exactly.
    MAX_RECT = 48
    TOL = TOL_OUT if area else 1.0
    seams = seams if area else None
    last_q = grid.nx - 2

    def seam_row(i, j):
        """Which seamed sides a quad lies along (its triangles are rebuilt to take the neighbour's points)."""
        if not seams:
            return ()
        return tuple(s for s, hit in ((0, i == 0), (1, i == last_q), (2, j == 0), (3, j == last_q)) if hit and s in seams)

    def wet(q):
        return water is not None and max(q) < water - WATER_DEPTH
    by_col = {}
    for (i, j, zk) in quads:
        by_col.setdefault((i, j), []).append(zk)
    used, rects = set(), []

    def fits(i, j, zk, z0, gi, gj, di, dj):
        q = quads.get((i, j, zk))
        if q is None or (i, j, zk) in used or seam_row(i, j) or wet(q) != wet0[0]:
            return False
        z, zr, zu, zd = q
        p = z0 + gi * di + gj * dj
        return (abs(z - p) <= TOL and abs(zr - (p + gi)) <= TOL and abs(zu - (p + gj)) <= TOL and
                abs(zd - (p + gi + gj)) <= TOL)

    def at(i, j, z0, gi, gj, di, dj):
        p = z0 + gi * di + gj * dj
        for zk in by_col.get((i, j), ()):
            if fits(i, j, zk, z0, gi, gj, di, dj):
                return zk
        return None

    wet0 = [False]
    for (i, j, zk) in sorted(quads):
        if (i, j, zk) in used or seam_row(i, j):
            continue
        z, zr, zu, zd = quads[(i, j, zk)]
        wet0[0] = wet(quads[(i, j, zk)])
        gi, gj = zr - z, zu - z
        if abs(zd - (z + gi + gj)) > TOL:
            continue                                    # (not a plane by itself: two triangles of its own, below)
        cells = {(0, 0): zk}
        used.add((i, j, zk))
        w = 1
        while w < MAX_RECT:
            k = at(i + w, j, z, gi, gj, w, 0)
            if k is None:
                break
            cells[(w, 0)] = k
            used.add((i + w, j, k))
            w += 1
        h = 1
        while h < MAX_RECT:
            row = [at(i + a2, j + h, z, gi, gj, a2, h) for a2 in range(w)]
            if any(k is None for k in row):
                break
            for a2, k in enumerate(row):
                cells[(a2, h)] = k
                used.add((i + a2, j + h, k))
            h += 1
        rects.append((i, j, w, h, z, gi, gj))
    slopes = [(i, j, z, zr, zu, zd) for (i, j, zk), (z, zr, zu, zd) in sorted(quads.items()) if (i, j, zk) not in used]

    def point_z(pi, pj, pred):
        """The sampled height at a grid point nearest the plane's prediction (the point's own, shared by every face)."""
        got = _near(pts, (pi, pj), pred)
        return pred if got is None else got

    rect_ring = []
    corners = set()
    for i, j, w, h, z, gi, gj in rects:
        border = [(a2, 0) for a2 in range(w)] + [(w, b2) for b2 in range(h)] +                  [(w - a2, h) for a2 in range(w)] + [(0, h - b2) for b2 in range(h)]
        ring = [(i + a2, j + b2, point_z(i + a2, j + b2, z + gi * a2 + gj * b2)) for a2, b2 in border]
        rect_ring.append(ring)
        for a2, b2 in ((0, 0), (w, 0), (w, h), (0, h)):
            corners.add((i + a2, j + b2, round(point_z(i + a2, j + b2, z + gi * a2 + gj * b2), 1)))
    for i, j, z, zr, zu, zd in slopes:
        corners.update(((i, j, round(z, 1)), (i + 1, j, round(zr, 1)), (i + 1, j + 1, round(zd, 1)), (i, j + 1, round(zu, 1))))
    if area:
        # (outside, every point along the cell's edge is a corner: the next cell has the same points, so the edges
        # either side of the border are the same pieces and join one to one)
        last = grid.nx - 1
        for (i, j), zs in pts.items():
            if i in (0, last) or j in (0, last):
                for z in zs:
                    corners.add((i, j, round(z, 1)))

    tris_out = []

    def emit(a, b, c):
        tris_out.append([a, b, c])

    for (i, j, w, h, z, gi, gj), ring in zip(rects, rect_ring):
        keep = [vert(pi, pj, pz) for pi, pj, pz in ring if (pi, pj, round(pz, 1)) in corners]
        if len(keep) == 4:
            emit(keep[0], keep[1], keep[2]); emit(keep[0], keep[2], keep[3])
            continue
        c = len(verts)
        verts.append((x0 + (i + w / 2) * CS, y0 + (j + h / 2) * CS, z + gi * w / 2 + gj * h / 2))
        for k in range(len(keep)):
            emit(c, keep[k], keep[(k + 1) % len(keep)])
    strip = {}                                          # (quads along a seamed side: rebuilt by _seam)
    for i, j, z, zr, zu, zd in slopes:
        p00, p10, p11, p01 = vert(i, j, z), vert(i + 1, j, zr), vert(i + 1, j + 1, zd), vert(i, j + 1, zu)
        rows = seam_row(i, j)
        if len(rows) == 1:
            strip.setdefault(rows[0], []).append((i, j, p00, p10, p11, p01, len(tris_out)))
        emit(p00, p10, p11); emit(p00, p11, p01)
    if strip:
        tris_out = _seam(verts, tris_out, strip, seams, x0, y0, CS, grid.nx - 1)
    # (over the game's 32,767 a navmesh is cut into separate ones afterwards: navgame.cut; past this many something
    # is wrong with the input, and holding it all would take too much memory)
    if len(tris_out) > MOST_TRIS:
        return None, dict(stats, why='Too many triangles to walk (%d): is the place one level of floors?' % len(tris_out))

    if area and ground is not None and simplify:
        n0 = len(tris_out)
        verts, tris_out = _simplify(verts, tris_out, area, ground, water, seams or {})
        stats['triangles_before_simplify'] = n0

    # edges: the triangle across each one
    at = {}
    for t, tri in enumerate(tris_out):
        for k in range(3):
            a, b = tri[k], tri[(k + 1) % 3]
            at.setdefault((min(a, b), max(a, b)), []).append(t)
    out_tris = []
    for t, (a, b, c) in enumerate(tris_out):
        e = []
        for p, q in ((a, b), (b, c), (c, a)):
            other = [x for x in at[(min(p, q), max(p, q))] if x != t]
            e.append(other[0] if other else -1)
        out_tris.append([a, b, c, e[0], e[1], e[2], FLAG_FOUND, 0])
    if water is not None:
        for t in out_tris:
            if max(verts[v][2] for v in t[:3]) < water - WATER_DEPTH:
                t[6] |= FLAG_WATER
    if cover:
        _cover(verts, out_tris, grid, area)

    # doors: each tied to the triangle where it lets people out, flagged and listed (door_triangle)
    door_list, door_of, taken = [], [], set()
    for n, d in enumerate(doors):
        at = (d[4] if len(d) > 4 else None) or d[:3]
        best = door_triangle(verts, out_tris, at, taken)
        if best is not None:
            out_tris[best][6] |= FLAG_DOOR
            taken.add(best)
            door_list.append([best, DOOR_CRC, d[3]])
            door_of.append(n)

    nm = {'version': navmesh.VERSION, 'magic': navmesh.MAGIC, 'world': 0, 'cell': cell, 'grid': None,
          'verts': [tuple(round(c, 4) for c in v) for v in verts], 'tris': out_tris, 'links': [], 'doors': door_list,
          'cover': []}
    lay_grid(nm)
    nm['cover'] = [n for n, t in enumerate(out_tris) if t[7] & 0x0FFF]
    stats.update(triangles=len(out_tris), vertices=len(verts), doors=len(door_list), doors_wanted=len(doors),
                 door_of=door_of,
                 water=sum(1 for t in out_tris if t[6] & FLAG_WATER), cover=len(nm['cover']))
    return nm, stats


# ---------- outside: open ground simplified toward the game's density (6 Dec 2026) ----------
# Measured on Tamriel's open ground (Whiterun tundra, the Rift's forest, Hjaalmarch's marsh; 6 x 6 cells each): the
# game's navmeshes have 360-590 triangles a cell (median), their largest triangles' longest edge ~1,000 (at most
# ~1,550), and stand a median 12 off the land (p90 63-98). The grid above gave ~8,500 a cell on rolling ground (every
# square that isn't a plane two triangles): a whole a height-map world plugin of ~1 GB.
SIMPLIFY_TOL = 32.0     # how far the simplified navmesh may stand off the land (under CLIMB: a step a person takes)
SIMPLIFY_ON = 8.0       # a point this near the land stands on it; only those are taken out (rocks, things kept)
MAX_EDGE_OUT = 1280.0   # the longest edge a simplified triangle may have
SIMPLIFY_WATER = True   # the bed under water simplified too (among water triangles only; the water's edge kept)
OBJECTS_SIMPLIFY = True  # outside: navmesh on things (rocks, roots, logs) simplified against its own points too
OUTLINE_TOL = 32      # outside: how far a straightened outline may stand off the outline points it stands for
                        # (under CS_OUT, the margin kept from walls and drops; 0 keeps every outline point)
_COS_SLOPE = math.cos(math.radians(MAX_SLOPE))


def _simplify(verts, tris, area, ground, water, seamed=None):
    """Open ground's triangles merged by edge collapses (a point standing on the land moved onto a neighbour), each
    only where the surface left stays within SIMPLIFY_TOL of the land (at the land's own points inside it and along its
    edges), no triangle turns over, grows steeper than MAX_SLOPE or longer than MAX_EDGE_OUT, and water stays water.
    Never moved: points on the cell's edge (the neighbour has the same: joins still match one to one), on the outline
    of the walkable area (holes, drops, walls: the area walked is the same), of water triangles, or off the land (on
    rocks and things). A collapse replaces a point's ring of triangles inside that same ring, so no floor is added and
    head room is as it was. Returns (verts, tris), compacted."""
    x0, y0, size = area
    step = size / 32.0
    h = ground
    wet_z = None if water is None else water - WATER_DEPTH

    def gz(x, y):
        fx = min(32.0, max(0.0, (x - x0) / step))
        fy = min(32.0, max(0.0, (y - y0) / step))
        i, j = min(31, int(fx)), min(31, int(fy))
        u, v = fx - i, fy - j
        h00, h10, h01, h11 = h[j * 33 + i], h[j * 33 + i + 1], h[(j + 1) * 33 + i], h[(j + 1) * 33 + i + 1]
        if u >= v:                                  # (the land's own two triangles a square, as _nav_input_out lays them)
            return h00 + (h10 - h00) * u + (h11 - h10) * v
        return h00 + (h11 - h01) * u + (h01 - h00) * v

    V = [list(p) for p in verts]
    T = [list(t) for t in tris]
    alive = [True] * len(T)
    vt = [set() for _ in V]
    for n, t in enumerate(T):
        for a in t:
            vt[a].add(n)
    count = {}
    for t in T:
        for k in range(3):
            a, b = t[k], t[(k + 1) % 3]
            e = (a, b) if a < b else (b, a)
            count[e] = count.get(e, 0) + 1
    fixed = [False] * len(V)
    for (a, b), c in count.items():
        if c != 2:
            fixed[a] = fixed[b] = True
    # (a point on a thing, off the land: kept only when OBJECTS_SIMPLIFY is off; else it simplifies against the
    # navmesh's own points it stands for, as the land's points stand for the open ground)
    offl = [False] * len(V)
    for n, (x, y, z) in enumerate(V):
        if abs(x - x0) < 0.5 or abs(x - x0 - size) < 0.5 or abs(y - y0) < 0.5 or abs(y - y0 - size) < 0.5:
            fixed[n] = True
        elif abs(z - gz(x, y)) > SIMPLIFY_ON:
            offl[n] = True
            if not OBJECTS_SIMPLIFY:
                fixed[n] = True
    absorbed = [[] for _ in V]                      # (the navmesh points a point stands for, taken out into it)

    def wet(t):
        return wet_z is not None and max(V[a][2] for a in t) < wet_z
    # (water's edge kept where it is: points of both wet and dry triangles; the bed under the water simplifies among
    # its own triangles, staying water, unless SIMPLIFY_WATER is off)
    wetv, dryv = set(), set()
    for t in T:
        (wetv if wet(t) else dryv).update(t)
    for a in (wetv if not SIMPLIFY_WATER else wetv & dryv):
        fixed[a] = True

    def area2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])

    def tri_ok(a, b, c):
        """The quick checks: wound as the game's (not turned over), edges, slope. The plane's normal, or None."""
        if area2(a, b, c) <= 1.0:
            return None
        for p, q in ((a, b), (b, c), (c, a)):
            if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > MAX_EDGE_OUT * MAX_EDGE_OUT:
                return None
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        if nz <= _COS_SLOPE * math.sqrt(nx * nx + ny * ny + nz * nz):
            return None
        return nx, ny, nz

    memo = {}

    def tri_error(a, b, c, extra, tol):
        """The most the plane of a, b, c stands off the land over it (None: over tol, or not allowed)."""
        nx, ny, nz = tri_ok(a, b, c)

        def plane(x, y):
            return a[2] - (nx * (x - a[0]) + ny * (y - a[1])) / nz
        worst = 0.0
        # (the land's points inside the triangle)
        i0, i1 = max(0, math.ceil((min(a[0], b[0], c[0]) - x0) / step)), min(32, math.floor((max(a[0], b[0], c[0]) - x0) / step))
        j0, j1 = max(0, math.ceil((min(a[1], b[1], c[1]) - y0) / step)), min(32, math.floor((max(a[1], b[1], c[1]) - y0) / step))
        for j in range(j0, j1 + 1):
            py = y0 + j * step
            for i in range(i0, i1 + 1):
                px = x0 + i * step
                p = (px, py)
                if area2(a, b, p) >= -0.5 and area2(b, c, p) >= -0.5 and area2(c, a, p) >= -0.5:
                    d = abs(plane(px, py) - h[j * 33 + i])
                    if d > worst:
                        if d > tol:
                            return None
                        worst = d
        # (and along its edges, where they cross the land's squares)
        for p, q in ((a, b), (b, c), (c, a)):
            n = int(math.hypot(q[0] - p[0], q[1] - p[1]) / step)
            for k in range(1, n + 1):
                f = k / (n + 1)
                x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                d = abs(p[2] + (q[2] - p[2]) * f - gz(x, y))
                if d > worst:
                    if d > tol:
                        return None
                    worst = d
        for x, y, z in extra:
            if area2(a, b, (x, y)) >= -0.5 and area2(b, c, (x, y)) >= -0.5 and area2(c, a, (x, y)) >= -0.5:
                d = abs(plane(x, y) - z)
                if d > worst:
                    if d > tol:
                        return None
                    worst = d
        return worst

    def obj_error(a, b, c, pts, tol):
        """On things: the most the plane of a, b, c stands off the navmesh points it now covers (None: over tol)."""
        n = tri_ok(a, b, c)
        if n is None:
            return None
        nx, ny, nz = n
        worst = 0.0
        for x, y, z in pts:
            if area2(a, b, (x, y)) >= -0.5 and area2(b, c, (x, y)) >= -0.5 and area2(c, a, (x, y)) >= -0.5:
                d = abs(a[2] - (nx * (x - a[0]) + ny * (y - a[1])) / nz - z)
                if d > tol:
                    return None
                worst = max(worst, d)
        return worst

    def collapse_cost(u, v, tol):
        tu, tv = vt[u], vt[v]
        shared = tu & tv
        if len(shared) != 2:
            return None
        new = []
        for n in tu - shared:
            t = [v if a == u else a for a in T[n]]
            if tri_ok(V[t[0]], V[t[1]], V[t[2]]) is None or wet(t) != wet(T[n]):
                return None
            new.append(t)
        opp = set()
        for n in shared:
            opp.update(T[n])
        opp -= {u, v}
        nu = set(a for n in tu for a in T[n])
        nu.discard(u)
        nv = set(a for n in tv for a in T[n])
        nv.discard(v)
        if (nu & nv) != opp:                        # (the link condition: the mesh stays one sheet)
            return None
        worst = 0.0
        if offl[u] or offl[v] or any(offl[a] for t in new for a in t):
            pts = absorbed[u] + [V[u]]
            for t in new:
                e = obj_error(V[t[0]], V[t[1]], V[t[2]], pts, tol)
                if e is None:
                    return None
                worst = max(worst, e)
            return worst
        for t in new:
            key = (t[0], t[1], t[2], u)
            e = memo.get(key, -1)
            if e == -1 or (e is None and memo.get(key + ('tol',), 0) < tol):
                e = tri_error(V[t[0]], V[t[1]], V[t[2]], (V[u],), tol)
                memo[key] = e
                memo[key + ('tol',)] = tol
            if e is None or e > tol:
                return None
            worst = max(worst, e)
        return worst

    def border_remove(u, axis, line):
        """A point on the cell's edge taken out: its ring of triangles filled again without it (ear clipping: the ring
        is a simple polygon, the point lying on the edge between its two neighbours along it), so it always goes and
        the floor covered stays the same. False only when its triangles don't make one fan (stacked floors)."""
        nxt, has_in = {}, set()
        for n in vt[u]:
            t = T[n]
            k = t.index(u)
            p, q = t[(k + 1) % 3], t[(k + 2) % 3]
            if p in nxt:
                return False
            nxt[p] = q
            has_in.add(q)
        start = [p for p in nxt if p not in has_in]
        if len(start) != 1:
            return False
        ring = [start[0]]
        while ring[-1] in nxt and len(ring) <= len(nxt):
            ring.append(nxt[ring[-1]])
        if len(ring) != len(nxt) + 1:
            return False
        # (only a point between two others on the same edge: the ring then closes along the edge, the floor the same)
        if abs(V[ring[0]][axis] - line) >= 0.5 or abs(V[ring[-1]][axis] - line) >= 0.5:
            return False
        poly = list(ring)
        out = []
        guard = 0
        while len(poly) > 3 and guard < 400:
            guard += 1
            cut = False
            for k in range(len(poly)):
                a, b, c = poly[k - 1], poly[k], poly[(k + 1) % len(poly)]
                if area2(V[a], V[b], V[c]) <= 1e-6:
                    continue
                if any(m not in (a, b, c) and area2(V[a], V[b], V[m]) >= 0 and area2(V[b], V[c], V[m]) >= 0 and
                       area2(V[c], V[a], V[m]) >= 0 for m in poly):
                    continue
                out.append([a, b, c])
                poly.pop(k)
                cut = True
                break
            if not cut:
                return False
        if len(poly) == 3:
            if area2(V[poly[0]], V[poly[1]], V[poly[2]]) <= 1e-6:
                return False
            out.append(list(poly))
        for n in list(vt[u]):
            alive[n] = False
            for x in T[n]:
                vt[x].discard(n)
        for t in out:
            T.append(t)
            alive.append(True)
            for x in t:
                vt[x].add(len(T) - 1)
        vt[u] = set()
        fixed[u] = True
        return True

    def apply(u, v):
        absorbed[v] += absorbed[u] + [tuple(V[u])]
        absorbed[u] = []
        tu = vt[u]
        for n in list(tu):
            t = T[n]
            if v in t:
                alive[n] = False
                for a in t:
                    if a != u:
                        vt[a].discard(n)
            else:
                T[n] = [v if a == u else a for a in t]
                vt[v].add(n)
        vt[u] = set()
        fixed[u] = True

    # the cell's edge first: along each side not laid on a neighbour's points (seamed), points dropped by a rule that
    # reads only the land along the line and the points on it, which the cell on the other side has the same: so both
    # drop the same ones, also when they are made at once, and their edges still join one to one
    line_of = {0: (0, x0), 1: (0, x0 + size), 2: (1, y0), 3: (1, y0 + size)}
    seamed = seamed or {}
    for side, (axis, line) in line_of.items():
        o = 1 - axis
        on = sorted((V[n][o], n) for n in range(len(V)) if vt[n] and abs(V[n][axis] - line) < 0.5)
        if len(on) < 3:
            continue
        if side in seamed:
            # (laid on a neighbour made before: this cell's own points inside one of its edges go (_seam keeps them in
            # the corner squares), so every piece of this side is one of the neighbour's)
            for t, u in on[1:-1]:
                for lo, zl, hi, zh in seamed[side]:
                    if lo + 0.5 < t < hi - 0.5 and abs(zl + (zh - zl) * (t - lo) / max(hi - lo, 1e-6) - V[u][2]) < SEAM_Z:
                        border_remove(u, axis, line)
                        break
            continue

        def land_on(t):                             # (the land along the line at t)
            return gz(line, t) if axis == 0 else gz(t, line)

        def under(n):
            return wet_z is not None and V[n][2] < wet_z

        def free(n, before, after):
            """Only from the line (the cell over the edge decides the same): on the land, and on the same side of the
            water as the points either side of it."""
            return abs(V[n][2] - land_on(V[n][o])) <= SIMPLIFY_ON and under(n) == under(before) == under(after)

        def joined(a, b):                           # (consecutive points along the line, an edge between them)
            e = (a, b) if a < b else (b, a)
            return count.get(e) == 1

        def straight(a, b, inner):
            ta, tb = V[a][o], V[b][o]
            if tb - ta > MAX_EDGE_OUT:
                return False
            lerp = lambda t: V[a][2] + (V[b][2] - V[a][2]) * (t - ta) / (tb - ta)
            for n in inner:
                if abs(lerp(V[n][o]) - V[n][2]) > SIMPLIFY_TOL:
                    return False
            base = y0 if axis == 0 else x0
            k = math.floor((ta - base) / step) + 1
            while base + k * step < tb:
                t = base + k * step
                if abs(lerp(t) - land_on(t)) > SIMPLIFY_TOL:
                    return False
                k += 1
            return True
        pts = [n for _t, n in on]
        plan = []
        k = 0
        while k < len(pts) - 1:
            if not joined(pts[k], pts[k + 1]):
                k += 1
                continue
            best, m = k + 1, k + 2
            while (m < len(pts) and joined(pts[m - 1], pts[m]) and free(pts[m - 1], pts[m - 2], pts[m]) and
                   straight(pts[k], pts[m], pts[k + 1:m])):
                best = m
                m += 1
            plan.append((k, best))
            k = best
        for k, best in plan:
            for u in pts[k + 1:best]:
                border_remove(u, axis, line)        # (kept only on stacked floors: the other side may join it in part)

    def inner_pass(tol):
        changed = 0
        for u in range(len(V)):
            if fixed[u] or not vt[u]:
                continue
            best = None
            for v in set(a for n in vt[u] for a in T[n]) - {u}:
                c = collapse_cost(u, v, tol)
                if c is not None and (best is None or c < best[0]):
                    best = (c, v)
            if best:
                apply(u, best[1])
                changed += 1
        return changed

    # the outline straightened (Black Marsh, 11 Dec 2026: every tree, rock and plant cut a hole stepped on the 32-unit
    # grid, every step a kept point, and the cells came out 5 times the game's own triangles): a point of the walkable
    # area's outline, on the land and off the cell's edge, goes into a neighbour along the outline when the straight
    # outline left stays within OUTLINE_TOL of every outline point it now stands for (the ones taken out before
    # included), so the area walked moves by less than the margin kept from walls (CS_OUT); its ring of triangles
    # passes the same checks as inside (not turned over, not too steep or long, water stays water, on the land)
    stands_for = {}                                 # (outline edge a, b) -> outline points taken out between them

    def outline_pass():
        bnext, bprev, bcount = {}, {}, {}
        for n, t in enumerate(T):
            if not alive[n]:
                continue
            for k in range(3):
                a, b = t[k], t[(k + 1) % 3]
                e = (a, b) if a < b else (b, a)
                bcount[e] = bcount.get(e, 0) + 1
        for n, t in enumerate(T):
            if not alive[n]:
                continue
            for k in range(3):
                a, b = t[k], t[(k + 1) % 3]
                if bcount[(a, b) if a < b else (b, a)] == 1:
                    if a in bnext or b in bprev:        # (a point on two outlines: left as it is)
                        bnext[a] = bprev[b] = None
                    else:
                        bnext[a], bprev[b] = b, a
        changed = 0
        for u in list(bnext):
            w, v = bprev.get(u), bnext.get(u)
            if w is None or v is None or not vt[u] or u in (w, v) or w == v:
                continue
            x, y, z = V[u]
            if (abs(x - x0) < 0.5 or abs(x - x0 - size) < 0.5 or abs(y - y0) < 0.5 or abs(y - y0 - size) < 0.5 or
                    (not OBJECTS_SIMPLIFY and abs(z - gz(x, y)) > SIMPLIFY_ON) or (wetv & {u} and dryv & {u})):
                continue
            pts = stands_for.get((w, u), []) + [V[u]] + stands_for.get((u, v), [])
            a, b = V[w], V[v]
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln < 1.0 or ln > MAX_EDGE_OUT:
                continue
            if any(abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / ln > OUTLINE_TOL for p in pts):
                continue
            if any(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (ln * ln) < -0.05 or
                   ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (ln * ln) > 1.05 for p in pts):
                continue
            shared = vt[u] & vt[v]
            if len(shared) != 1:
                continue
            new, bad = [], False
            for n in vt[u] - shared:
                t = [v if q == u else q for q in T[n]]
                if tri_ok(V[t[0]], V[t[1]], V[t[2]]) is None or wet(t) != wet(T[n]):
                    bad = True
                    break
                new.append(t)
            if bad:
                continue
            opp = set(T[next(iter(shared))]) - {u, v}
            nu = set(q for n in vt[u] for q in T[n]) - {u}
            nv = set(q for n in vt[v] for q in T[n]) - {v}
            if (nu & nv) != opp:
                continue
            if offl[u] or any(offl[q] for t in new for q in t):
                if any(obj_error(V[t[0]], V[t[1]], V[t[2]], absorbed[u] + [V[u]], SIMPLIFY_TOL) is None for t in new):
                    continue
            elif any(tri_error(V[t[0]], V[t[1]], V[t[2]], (V[u],), SIMPLIFY_TOL) is None for t in new):
                continue
            apply(u, v)
            stands_for[(w, v)] = pts
            bnext[w], bprev[v] = v, w
            bnext[u] = bprev[u] = None
            changed += 1
        return changed

    for rnd in range(10):
        changed = inner_pass(SIMPLIFY_TOL)
        if OUTLINE_TOL > 0:
            changed += outline_pass()
        if not changed:
            break
    used = sorted(set(a for n, t in enumerate(T) if alive[n] for a in t))
    at = {a: k for k, a in enumerate(used)}
    return [tuple(V[a]) for a in used], [[at[a] for a in t] for n, t in enumerate(T) if alive[n]]


def _onward(seams, grid):
    """r -> whether a walkable patch has a point on a seamed side within a neighbour's border edge there (at its
    height: SEAM_Z): the patch carries on in the neighbour's navmesh."""
    last = grid.nx - 1

    def onward(r):
        for i, j, z in r:
            for side, hit, t in ((0, i == 0, j), (1, i == last, j), (2, j == 0, i), (3, j == last, i)):
                if not hit or side not in seams:
                    continue
                t = (grid.y0 if side < 2 else grid.x0) + t * grid.cs
                for lo, zl, hi, zh in seams[side]:
                    if lo - grid.cs <= t <= hi + grid.cs:
                        f = min(max((t - lo) / max(hi - lo, 1e-6), 0.0), 1.0)
                        if abs(zl + (zh - zl) * f - z) < SEAM_Z:
                            return True
        return False
    return onward


MOST_TRIS = 850000   # (more than this: refused; up to it a navmesh is cut into separate ones, navgame.cut. Was 400,000; at 800,000 a
                     # ten-chamber cave took the server past 20 GB, 19 Dec 2026)
SEAM_Z = 48.0       # outside: a neighbour's border edge this near in height is the same ground


def _seam(verts, tris_out, strip, seams, x0, y0, CS, last):
    """Along each seamed side, the row of quads at the edge is taken out and the strip rebuilt between the row's
    inner points and the border points: this cell's own ends of each run, the neighbour's points between (at their
    heights), and this cell's own points where the neighbour has no edge. Each piece of the new border is then a
    piece of the neighbour's, so the two join one to one. Returns the triangles."""
    gone = set()
    for side, quads in strip.items():
        axis = 1 if side < 2 else 0                     # (the coordinate that runs along the side)
        line = (x0, x0 + last * CS, y0, y0 + last * CS)[side]
        # (which corners lie on the line and which inside, each pair in order along the side)
        pick = {0: lambda q: ((q[2], q[5]), (q[3], q[4])), 1: lambda q: ((q[3], q[4]), (q[2], q[5])),
                2: lambda q: ((q[2], q[3]), (q[5], q[4])), 3: lambda q: ((q[5], q[4]), (q[2], q[3]))}[side]
        along = (lambda q: q[1]) if side < 2 else (lambda q: q[0])
        # (corner quads stay as they are: the side next to it may be seamed too)
        quads = sorted((q for q in quads if 0 < along(q) < last - 1), key=along)
        runs, prev = [], None
        for q in quads:
            (l0, _l1), (n0, _n1) = pick(q)
            if prev and along(prev) + 1 == along(q) and pick(prev)[0][1] == l0 and pick(prev)[1][1] == n0:
                runs[-1].append(q)
            else:
                runs.append([q])
            prev = q
        edges = seams[side]
        t_of = lambda v: verts[v][axis]
        for run in runs:
            L = [pick(run[0])[0][0]] + [pick(q)[0][1] for q in run]
            I = [pick(run[0])[1][0]] + [pick(q)[1][1] for q in run]
            ta, tb = t_of(L[0]), t_of(L[-1])

            def our_z(t):
                for a, b in zip(L, L[1:]):
                    if t_of(a) - 1e-6 <= t <= t_of(b) + 1e-6:
                        f = (t - t_of(a)) / max(t_of(b) - t_of(a), 1e-6)
                        return verts[a][2] + (verts[b][2] - verts[a][2]) * f
                return verts[L[-1]][2]
            def same(lo, zl, hi, zh):
                # (heights compared at the neighbour's ends that fall in this run: a long edge down a slope is a chord,
                # its middle well off the ground between; the middle only when neither end does)
                at = [(t, z) for t, z in ((lo, zl), (hi, zh)) if ta - 0.5 <= t <= tb + 0.5]
                if not at:
                    m = min(max((lo + hi) / 2, ta), tb)
                    at = [(m, zl + (zh - zl) * (m - lo) / max(hi - lo, 1e-6))]
                return all(abs(z - our_z(t)) < SEAM_Z for t, z in at)
            near = [(lo, zl, hi, zh) for lo, zl, hi, zh in edges if hi > ta + 0.5 and lo < tb - 0.5 and same(lo, zl, hi, zh)]
            if not near:
                continue
            pts = []
            for lo, zl, hi, zh in near:
                for t, z in ((lo, zl), (hi, zh)):
                    if ta + 0.5 < t < tb - 0.5:
                        pts.append((t, z, None))
            for v in L[1:-1]:
                t = t_of(v)
                if not any(lo + 0.5 < t < hi - 0.5 for lo, _zl, hi, _zh in near) and \
                        not any(abs(t - p[0]) < 0.5 for p in pts):
                    pts.append((t, verts[v][2], v))
            pts.sort(key=lambda p: p[0])
            O = [L[0]]
            for t, z, v in pts:
                if abs(t - t_of(O[-1])) < 0.5 or tb - t < 0.5:
                    continue
                if v is None:
                    v = len(verts)
                    verts.append((line, round(t, 4), round(z, 4)) if side < 2 else (round(t, 4), line, round(z, 4)))
                O.append(v)
            O.append(L[-1])
            for q in run:
                gone.update((q[6], q[6] + 1))
            # (a zipper between the two rows: both run the same way along the side, so no triangle crosses another)
            i = o = 0
            while i < len(I) - 1 or o < len(O) - 1:
                if o < len(O) - 1 and (i == len(I) - 1 or t_of(O[o + 1]) <= t_of(I[i + 1])):
                    tri = [O[o], O[o + 1], I[i]]
                    o += 1
                else:
                    tri = [O[o], I[i + 1], I[i]]
                    i += 1
                a, b, c = (verts[v] for v in tri)
                if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
                    tri = [tri[0], tri[2], tri[1]]
                tris_out.append(tri)
    return [t for n, t in enumerate(tris_out) if n not in gone]


def _cover(verts, tris, grid, area):
    """Cover on open edges at the foot of a wall: just outside the edge something solid rises at least COVER_MIN
    over the floor all along it (COVER_LOW: low cover, height 2) (sampled at a quarter, half and three quarters, one and two grid steps out). Never
    along a cell's own edge outside (the next cell's navmesh carries on there)."""
    import navgame
    cs = grid.cs
    for t in tris:
        edges, height = [], 999.0
        for k in range(3):
            if t[3 + k] != -1:
                continue
            a, b = verts[t[k]], verts[t[(k + 1) % 3]]
            if area:
                x0, y0, size = area
                if (abs(a[0] - b[0]) < 0.5 and (abs(a[0] - x0) < 0.5 or abs(a[0] - x0 - size) < 0.5)) or \
                        (abs(a[1] - b[1]) < 0.5 and (abs(a[1] - y0) < 0.5 or abs(a[1] - y0 - size) < 0.5)):
                    continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln < 1e-3:
                continue
            nx, ny = dy / ln, -dx / ln              # (outwards: the triangle lies to the left, wound counter-clockwise)
            hs = []
            for f in (0.25, 0.5, 0.75):
                # (one and two grid steps out: the edge stands back from the wall by the erosion)
                pz = a[2] + (b[2] - a[2]) * f
                sol = [z - pz for step in (1, 2) for z in grid.solid.get(grid.col(a[0] + dx * f + nx * cs * step,
                                                                                    a[1] + dy * f + ny * cs * step), ())
                       if pz + CLIMB < z <= pz + 400]
                hs.append(max(sol) if sol else 0)
            h = min(hs)
            if h >= COVER_LOW:
                edges.append(k)
                height = min(height, h if h >= COVER_MIN else 32.0)
        if edges:
            navgame.set_cover(t, edges, height / 16.0)


def lay_grid(nm):
    """The lookup grid as the game's navmeshes have it: divisor from the triangle count, squares the bounds' extent
    over the divisor, each listing every triangle whose outline touches it (a superset is safe: it's for finding)."""
    n = len(nm['tris'])
    div = 1 if n < 17 else min(12, 2 + max(0, (n - 50) // 50 + 1) if n >= 50 else 2)
    v = nm['verts']
    mn = [min(p[k] for p in v) for k in range(3)]
    mx = [max(p[k] for p in v) for k in range(3)]
    gx = max((mx[0] - mn[0]) / div, 1e-3); gy = max((mx[1] - mn[1]) / div, 1e-3)
    cells = [[] for _ in range(div * div)]
    for t, tri in enumerate(nm['tris']):
        xs = [v[i][0] for i in tri[:3]]; ys = [v[i][1] for i in tri[:3]]
        a0 = min(div - 1, max(0, int((min(xs) - mn[0]) / gx))); a1 = min(div - 1, max(0, int((max(xs) - mn[0]) / gx)))
        b0 = min(div - 1, max(0, int((min(ys) - mn[1]) / gy))); b1 = min(div - 1, max(0, int((max(ys) - mn[1]) / gy)))
        for b in range(b0, b1 + 1):
            for a in range(a0, a1 + 1):
                cells[b * div + a].append(t)
    nm.update(divisor=div, grid_size=(gx, gy), bounds=tuple(mn + mx), cells=cells)
    return nm

"""What the game's own interiors teach the generators (after Morrowind Workshop's surveys: counting and geometry, no AI,
nothing online). Read once a load order, in the background, kept in cache/ as JSON; the plugin being made is left
out, so Skyforge never learns its own habits back.

  places    each interior's kind (its location's LocType keywords, else 'none') and kit (the folder most of its
            architecture's meshes come from)
  contents  for each kind: in how many cells each furnishing base stands, and how many in all
  bykit     the same for each kit, whatever the kind (a Nord cottage and an Orc longhouse are both houses)
  placement for each furnishing base: what it rests on (the floor, or which base: a table, a shelf), its height over
            that, how far its origin stands from the nearest wall and which way it faces from it, in a corner or not,
            how far a hanging light hangs below the ceiling
  together  for each big furnishing (furniture, containers, activators, statics): what stands next to it (within
            NEAR), and where, in its own frame
  surfaces  for each base things rest on: which things, and where on it, in its own frame (height from its origin,
            so a shelf's levels stay apart)
  lights    for each furnishing that gives light (Geometry.glows: a candle, a torch, a hearth) and has the game's
            lights by it: in how many of its places a light (a LIGH without a mesh: what lights the room) is within
            LIT_NEAR, which light is nearest and where, in its frame ('at': [light, x, y, dz]). In contents: 'lamps'
            each kind's lights (an ice cave's aren't an inn's); 'fill' the lights by nothing (how many, which, their
            height over the floor); 'things' the furnishings counted, to scale by
  owners    in contents: 'owned' for each base how many of its references are owned (their own XOWN, or the cell's);
            'rented': the beds innkeepers rent out (an NPC's RentRoomScript Bed), their bases and whose they are

Architecture is what walls, floors and ceilings are made of: statics (and static collections) whose meshes are under
architecture\\, dungeons\\ or landscape\\. A furnishing is any other drawn thing that isn't a marker, a door, a person
or an effect."""
import home
import json
import math
import os
import struct
import sys
import time

if __name__ == '__main__':          # (run by the server as its own process: the bundled Python adds no script folder)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nif  # noqa: E402

VERSION = 7
ARCH_TYPES = ('STAT', 'MSTT', 'SCOL')
ARCH_FOLDERS = ('architecture\\', 'dungeons\\', 'landscape\\')
FURNISH = {'FURN', 'CONT', 'LIGH', 'MISC', 'BOOK', 'WEAP', 'ARMO', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL',
           'APPA', 'FLOR', 'ACTI', 'STAT', 'MSTT'}
BIG = {'FURN', 'CONT', 'ACTI', 'STAT', 'MSTT'}      # (things others stand round: a table and its chairs)
NEAR = 160.0                                         # (next to: within this of its origin)
WALL = 90.0                                          # (a wall within this of the origin: against it)
CELL = 128.0                                         # (the grid faces are filed in)
SAMPLES = 24                                         # (positions kept a pair or a surface: enough to pick from)
LIT_NEAR = 150.0                                     # (a light this near a furnishing is by it)
LIT_KEEP = 0.25                                      # (lights kept for a thing with one by it this often)


def _norm(m):
    m = (m or '').lower().replace('/', '\\')
    return m[7:] if m.startswith('meshes\\') else m


def _rot(rx, ry, rz):
    """As server._rot (the Render Window's turn: R = Rx(-rx) . Ry(-ry) . Rz(-rz))."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rxm = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    rym = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rzm = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    mul = lambda m, n: tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(rxm, rym), rzm)


class Geometry:
    """A model's faces sorted by which way they face, in its own frame, read once a model; faces too small to stand
    anything on or measure from (trim, rivets, beams' ends) are left out. Also how far it reaches from its origin, and
    whether it gives light (glows(): a flame: an add-on node (a candle's, a torch's), a particle system (a fire))."""
    MIN_UP = 40.0          # (square units: an upward or downward face at least this big)
    MIN_SIDE = 300.0       # (an upright face at least this big)
    GLOW = (b'AddOnNode', b'NiParticleSystem')         # (not effect shaders alone: blades and levers have them)

    def __init__(self, gd):
        self.gd = gd
        self.models = {}
        self.glow = {}

    def glows(self, model):
        if model not in self.glow:
            self.get(model)
        return self.glow.get(model, False)

    def get(self, model):
        got = self.models.get(model)
        if got is None:
            up, down, side = [], [], []
            reach = 0.0
            try:
                data = self.gd.read_file('meshes\\' + model)
                self.glow[model] = any(k in data for k in self.GLOW)
                shapes = nif.mesh_from_nif(data, max_verts=60000)
            except Exception:
                shapes = []
            for sh in shapes:
                if sh.get('alpha') in ('fx', 'blend'):
                    continue
                v, idx = sh['p'], sh['i']
                for k in range(0, len(v) - 2, 3):
                    r = v[k] * v[k] + v[k + 1] * v[k + 1] + v[k + 2] * v[k + 2]
                    if r > reach:
                        reach = r
                for k in range(0, len(idx) - 2, 3):
                    i0, i1, i2 = 3 * idx[k], 3 * idx[k + 1], 3 * idx[k + 2]
                    a = (v[i0], v[i0 + 1], v[i0 + 2])
                    b = (v[i1], v[i1 + 1], v[i1 + 2])
                    c = (v[i2], v[i2 + 1], v[i2 + 2])
                    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
                    wx, wy, wz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
                    nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
                    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
                    if ln / 2 < self.MIN_UP:
                        continue
                    nz /= ln
                    if abs(nz) > 0.7:
                        # (level: a floor seen from above and a ceiling from below; the game's meshes don't all wind
                        # their faces the same way, so which way it 'faces' says nothing)
                        up.append((a, b, c))
                        down.append((a, b, c))
                    elif abs(nz) < 0.35 and ln / 2 >= self.MIN_SIDE:
                        side.append((a, b, c))
            got = self.models[model] = (up, down, side, math.sqrt(reach))
        return got


class Room:
    """A cell's architecture (and what things rest on) in world space, filed by grid square, for the questions the
    survey asks: what's under a point, what's over it, the nearest wall (walls as lines in plan with a height)."""

    def __init__(self):
        self.up, self.down, self.side = {}, {}, {}

    @staticmethod
    def _file(grid, xs, ys, item):
        for gx in range(int(math.floor(min(xs) / CELL)), int(math.floor(max(xs) / CELL)) + 1):
            for gy in range(int(math.floor(min(ys) / CELL)), int(math.floor(max(ys) / CELL)) + 1):
                grid.setdefault((gx, gy), []).append(item)

    def add(self, geo, pos, rot, scale, tag, walls=True):
        R = _rot(*rot)
        px, py, pz = pos
        flat = abs(rot[0]) < 1e-3 and abs(rot[1]) < 1e-3
        r00, r01, r02, r10, r11, r12, r20, r21, r22 = (R[0][0], R[0][1], R[0][2], R[1][0], R[1][1], R[1][2],
                                                       R[2][0], R[2][1], R[2][2])

        def w(p):
            x, y, z = p[0] * scale, p[1] * scale, p[2] * scale
            return (r00 * x + r01 * y + r02 * z + px, r10 * x + r11 * y + r12 * z + py, r20 * x + r21 * y + r22 * z + pz)
        up, down, side, _r = geo
        for src, grid in ((up, self.up), (down, self.down)):
            for tri in src:
                t = (w(tri[0]), w(tri[1]), w(tri[2]))
                if not flat:            # (a tipped thing: is the face still level?)
                    a, b, c = t
                    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
                    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
                    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                    if abs(nz / ln) < 0.7:
                        continue
                self._file(grid, (t[0][0], t[1][0], t[2][0]), (t[0][1], t[1][1], t[2][1]), (t, tag))
        if not walls:
            return
        for tri in side:
            a, b, c = w(tri[0]), w(tri[1]), w(tri[2])
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny = uy * vz - uz * vy, uz * vx - ux * vz
            ln = math.hypot(nx, ny)
            if ln < 1e-6:
                continue
            # (seen from above an upright face is a line: its ends are the two corners farthest apart in plan)
            pts = (a, b, c)
            p0, p1 = max(((pts[0], pts[1]), (pts[1], pts[2]), (pts[0], pts[2])),
                         key=lambda q: (q[0][0] - q[1][0]) ** 2 + (q[0][1] - q[1][1]) ** 2)
            seg = (p0[0], p0[1], p1[0], p1[1], min(a[2], b[2], c[2]), max(a[2], b[2], c[2]), nx / ln, ny / ln,
                   (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
            self._file(self.side, (p0[0], p1[0]), (p0[1], p1[1]), seg)

    @staticmethod
    def _z_at(tri, x, y):
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            return None
        l1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
        if l1 < -1e-4:
            return None
        l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
        l3 = 1 - l1 - l2
        if l2 < -1e-4 or l3 < -1e-4:
            return None
        return l1 * az + l2 * bz + l3 * cz

    def below(self, x, y, z, skip=False, arch=False):
        """(height, what) of the highest upward face under (x, y) at most a little above z, or None. arch: the
        architecture's only (the floor under a table, not its top). A point on the seam between two pieces (their
        faces a hair apart) is looked for again a step to each side."""
        got = self._below(x, y, z, skip, arch)
        if got is None:
            for dx, dy in ((1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
                got = self._below(x + dx, y + dy, z, skip, arch)
                if got is not None:
                    break
        return got

    def _below(self, x, y, z, skip, arch):
        best = None
        for tri, tag in self.up.get((int(math.floor(x / CELL)), int(math.floor(y / CELL))), ()):
            if (skip is not False and tag == skip) or (arch and tag is not None):
                continue
            h = self._z_at(tri, x, y)
            if h is not None and h <= z + 6 and (best is None or h > best[0]):
                best = (h, tag)
        return best

    def above(self, x, y, z):
        best = None
        for tri, _tag in self.down.get((int(math.floor(x / CELL)), int(math.floor(y / CELL))), ()):
            h = self._z_at(tri, x, y)
            if h is not None and h > z + 1 and (best is None or h < best):
                best = h
        return best

    def walls(self, x, y, z0, z1, reach):
        """[(distance, angle out of the wall (radians, from +x))] for walls within reach of (x, y) between heights z0
        and z1, nearest first, one a direction."""
        out = []
        g0, g1 = int(math.floor((x - reach) / CELL)), int(math.floor((x + reach) / CELL))
        h0, h1 = int(math.floor((y - reach) / CELL)), int(math.floor((y + reach) / CELL))
        for gx in range(g0, g1 + 1):
            for gy in range(h0, h1 + 1):
                for ax, ay, bx, by, lo, hi, nx, ny, cx, cy in self.side.get((gx, gy), ()):
                    if hi < z0 or lo > z1:
                        continue        # (out of the height asked)
                    dx, dy = bx - ax, by - ay
                    ln = dx * dx + dy * dy
                    t = 0.0 if ln < 1e-9 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ln))
                    qx, qy = ax + t * dx, ay + t * dy
                    d = math.hypot(qx - x, qy - y)
                    if d <= reach:
                        # (square out of the wall line, on the point's side: from where the point is, not the face's
                        # winding, and not slanting off towards a wall's end)
                        ln = math.sqrt(ln) or 1.0
                        ux, uy = -dy / ln, dx / ln
                        if (x - qx) * ux + (y - qy) * uy < 0 or (d < 1e-3 and (x - cx) * nx + (y - cy) * ny < 0):
                            ux, uy = -ux, -uy
                        out.append((d, math.atan2(uy, ux)))
        out.sort()
        kept = []
        for d, a in out:
            if all(abs(_wrap(a - b)) > 0.6 for _d, b in kept):
                kept.append((d, a))
        return kept


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _local(dx, dy, rz):
    """(dx, dy) from a thing turned rz, in its own frame (the game turns clockwise)."""
    return dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)


def _bump(d, k, n=1):
    d[k] = d.get(k, 0) + n


def _sample(lst, item, seen):
    """At most SAMPLES items spread over all seen: the first SAMPLES, then every so often one replaces another."""
    if len(lst) < SAMPLES:
        lst.append(item)
    elif seen % (seen // SAMPLES + 1) == 0:
        lst[seen % SAMPLES] = item


def kinds_of(gd):
    """{location form: [its LocType keywords (without 'LocType'), its parent's when it has none]}."""
    kw_name = {}
    out = {f: None for f, (_i, rec) in gd.forms.items() if rec.tag == 'LCTN'}
    for f in out:
        seen, cur, names = set(), f, []
        while cur in out and cur not in seen and not names:
            seen.add(cur)
            fs = gd.fields(cur)
            kw = fs.get('KWDA', b'')
            i = gd.forms[cur][0]
            for k in struct.unpack('<%dI' % (len(kw) // 4), kw[:len(kw) // 4 * 4]):
                g = gd.to_global(i, k)
                if g not in kw_name:
                    kw_name[g] = gd.edid(g) if g in gd.forms else ''
                if kw_name[g].startswith('LocType'):
                    names.append(kw_name[g][7:])
            p = fs.get('PNAM')
            cur = gd.to_global(i, struct.unpack('<I', p)[0]) if p and len(p) == 4 else None
        out[f] = sorted(names)
    return out


def _u32(b):
    return struct.unpack('<I', b[:4])[0] if b and len(b) >= 4 else 0


def rented_beds(gd):
    """{bed reference: innkeeper}: the beds the game's innkeepers rent out (their RentRoomScript's Bed)."""
    import vmad
    out = {}
    for f, (i, rec) in gd.forms.items():
        if rec.tag != 'NPC_':
            continue
        v = gd.fields(f).get('VMAD')
        if not v or b'RentRoomScript' not in v:
            continue
        d = vmad.decode(v, lambda x: x, lambda x: '')
        for sc in (d or {}).get('scripts', []):
            if sc['name'].lower() != 'rentroomscript':
                continue
            for p in sc['props']:
                if p['name'].lower() == 'bed' and p['type'] == 1 and p['value'][0]:
                    out[gd.to_global(i, p['value'][0])] = f
    return out


def run(gd, skip_plugin=None, progress=None, part=(0, 1), limit=None):
    """Measure every interior of the load order (but what the plugin skip_plugin makes). progress(done, total, what).
    part (k, n): only every n-th cell from the k-th (one process's share; merge() puts the shares together)."""
    t0 = time.time()
    loc_kinds = kinds_of(gd)
    geo = Geometry(gd)
    desc = {}

    def d(b):
        if b not in desc:
            try:
                t, e, _n, m = gd.describe(b)
            except Exception:
                t, e, m = '', '', ''
            m = _norm(m)
            name = m.rsplit('\\', 1)[-1]
            marker = 'marker' in name or m.startswith('markers\\') or '\\markers\\' in m or \
                (t in ('STAT', 'IDLM', 'TXST') and 'marker' in (e or '').lower())
            arch = t in ARCH_TYPES and m.startswith(ARCH_FOLDERS)
            furn = (not arch and not marker and bool(m) and t in FURNISH and not m.startswith('effects\\')
                    and not m.startswith('fx'))
            desc[b] = (t, m, arch, furn)
        return desc[b]
    skip = gd.names.index(skip_plugin.lower()) if skip_plugin and skip_plugin.lower() in gd.names else None
    cells = sorted(c for c in gd.interiors if skip is None or gd.forms.get(c, (None,))[0] != skip)[:limit]
    total = len(cells)
    cells = cells[part[0]::part[1]]
    places, contents, placement, together, surfaces, bykit, lights = {}, {}, {}, {}, {}, {}, {}
    rented = rented_beds(gd)
    for n, c in enumerate(cells):
        if progress and n % 5 == 0:
            progress(n, len(cells), gd.edid(c) or '')
        refs = [r for r in gd.refs(c) if r['base'] in gd.forms and r['pos'] and r['rot']
                and (skip is None or gd.cell_refs[c][r['ref']][0] != skip)]
        if not refs:
            continue
        loc = gd.fields(c).get('XLCN')
        i = gd.forms[c][0]
        lf = gd.to_global(i, struct.unpack('<I', loc)[0]) if loc and len(loc) == 4 else None
        kind = '+'.join(loc_kinds.get(lf) or []) or 'none'
        co = _u32(gd.fields(c).get('XOWN'))
        cell_owner = gd.to_global(i, co) if co else None
        room = Room()
        kit, furn, arch, lamps = {}, [], [], []
        for r in refs:
            t, m, ar, fu = d(r['base'])
            if ar:
                arch.append((r, m))
                _bump(kit, m.rsplit('\\', 1)[0])
            elif fu:
                furn.append(r)
            elif t == 'LIGH' and not m:
                lamps.append(r)
        # (architecture only where it can matter: reaching within 300 of a furnishing)
        near = set((int(r['pos'][0] // 512), int(r['pos'][1] // 512)) for r in furn)
        for r, m in arch:
            g = geo.get(m)
            reach = g[3] * r['scale'] + 300
            gx0, gx1 = int((r['pos'][0] - reach) // 512), int((r['pos'][0] + reach) // 512)
            gy0, gy1 = int((r['pos'][1] - reach) // 512), int((r['pos'][1] + reach) // 512)
            if any((gx, gy) in near for gx in range(gx0, gx1 + 1) for gy in range(gy0, gy1 + 1)):
                room.add(g, r['pos'], r['rot'], r['scale'], None)
        for r in furn:
            if d(r['base'])[0] in BIG:
                # (what things rest on: a table's top, a shelf; not a wall to measure from)
                room.add(geo.get(d(r['base'])[1]), r['pos'], r['rot'], r['scale'], r['ref'], walls=False)
        by_ref = {r['ref']: r for r in furn}
        kit = max(kit, key=kit.get) if kit else ''
        places[gd.key(c)] = {'kind': kind, 'kit': kit, 'things': len(furn)}
        cn = contents.setdefault(kind, {'cells': 0, 'kits': {}, 'bases': {}})
        cn['cells'] += 1
        _bump(cn['kits'], kit)
        for k in ('owned', 'fill', 'lamps'):
            cn.setdefault(k, {})
        cn.setdefault('rented', {'n': 0, 'bases': {}, 'owner': {}})
        cn['things'] = cn.get('things', 0) + len(furn)
        cn['owner_cells'] = cn.get('owner_cells', 0) + bool(cell_owner)
        # (who owns what: a reference's own owner, else the cell's)
        for r in furn:
            ei, rf = gd.ref_fields(gd.cell_refs[c][r['ref']])
            own = _u32(rf.get('XOWN'))
            own = gd.to_global(ei, own) if own else None
            b = gd.key(r['base'])
            if own or cell_owner:
                e = cn['owned'].setdefault(b, [0, 0])
                e[0 if own else 1] += 1
            if r['ref'] in rented:
                rt = cn['rented']
                rt['n'] += 1
                _bump(rt['bases'], b)
                who = 'none' if not own else 'cell' if own == cell_owner else \
                    ('npc' if own in gd.forms and gd.forms[own][1].tag == 'NPC_' else 'faction')
                _bump(rt['owner'], who)
        # (the lights: by each furnishing, the nearest within LIT_NEAR, where; lights by no furnishing light the room)
        grid = {}
        for r in lamps:
            _bump(cn['lamps'], gd.key(r['base']))
            grid.setdefault((int(r['pos'][0] // LIT_NEAR), int(r['pos'][1] // LIT_NEAR)), []).append(r)
        used = set()
        for q in furn:
            gx, gy = int(q['pos'][0] // LIT_NEAR), int(q['pos'][1] // LIT_NEAR)
            best = None
            for ix in (gx - 1, gx, gx + 1):
                for iy in (gy - 1, gy, gy + 1):
                    for r in grid.get((ix, iy), ()):
                        dd = math.dist(q['pos'], r['pos'])
                        if dd <= LIT_NEAR:
                            used.add(r['ref'])
                            if best is None or dd < best[0]:
                                best = (dd, r)
            if best is None:
                continue
            r = best[1]
            lb = gd.key(r['base'])
            src = lights.get(gd.key(q['base']))
            if src is None:
                src = lights[gd.key(q['base'])] = {'n': 0, 'near': {}, 'at': [], 'glow': geo.glows(d(q['base'])[1])}
            src['n'] += 1
            _bump(src['near'], lb)
            lx, ly = _local(r['pos'][0] - q['pos'][0], r['pos'][1] - q['pos'][1], q['rot'][2])
            _sample(src['at'], [lb, round(lx, 1), round(ly, 1), round(r['pos'][2] - q['pos'][2], 1)], src['n'])
        for r in lamps:
            if r['ref'] in used:
                continue
            x, y, z = r['pos']
            fl = cn['fill']
            fl['n'] = fl.get('n', 0) + 1
            _bump(fl.setdefault('bases', {}), gd.key(r['base']))
            under = room.below(x, y, z, arch=True)
            if under is not None:
                _sample(fl.setdefault('h', []), round(z - under[0], 1), fl['n'])
        here = {}
        for r in furn:
            _bump(here, r['base'])
        ck = bykit.setdefault(kit, {'cells': 0, 'bases': {}})
        ck['cells'] += 1
        for b, k in here.items():
            for e in (cn['bases'].setdefault(gd.key(b), [0, 0]), ck['bases'].setdefault(gd.key(b), [0, 0])):
                e[0] += 1
                e[1] += k
        for r in furn:
            b = gd.key(r['base'])
            x, y, z = r['pos']
            rz = r['rot'][2]
            p = placement.setdefault(b, {'n': 0, 'on': {}, 'h': [], 'wall': 0, 'corner': 0, 'face': {}, 'wd': [],
                                         'hang': [], 'kinds': {}})
            p['n'] += 1
            _bump(p['kinds'], kind)
            under = room.below(x, y, z + 2, skip=r['ref'])
            floor = under[0] if under else None
            if under:
                on = gd.key(by_ref[under[1]]['base']) if under[1] in by_ref else 'floor'
                _bump(p['on'], on)
                _sample(p['h'], round(z - under[0], 1), p['n'])
                if on != 'floor':
                    # (on a surface: where, in the surface's frame)
                    s = by_ref[under[1]]
                    lx, ly = _local(x - s['pos'][0], y - s['pos'][1], s['rot'][2])
                    sf = surfaces.setdefault(on, {'n': 0, 'items': {}, 'at': []})
                    sf['n'] += 1
                    _bump(sf['items'], b)
                    _sample(sf['at'], [b, round(lx, 1), round(ly, 1), round(z - s['pos'][2], 1),
                                       round(math.degrees(_wrap(rz - s['rot'][2])))], sf['n'])
            else:
                _bump(p['on'], 'none')
            if floor is None or z - floor > 120:      # (high off the floor: hanging, or on a wall up high)
                top = room.above(x, y, z)
                if top is not None:
                    _sample(p['hang'], round(top - z, 1), p['n'])
            base_z = floor if floor is not None else z
            ws = room.walls(x, y, base_z + 20, base_z + 110, WALL + 60)
            if ws:
                _sample(p['wd'], round(ws[0][0], 1), p['n'])
                if ws[0][0] <= WALL:
                    p['wall'] += 1
                    # (which way it faces from the wall: its turn less the wall's outward direction, in 15s)
                    face = round(math.degrees(_wrap(-rz - (ws[0][1] - math.pi / 2))) / 15) * 15
                    _bump(p['face'], str(int(face) % 360))
                    if len(ws) > 1 and ws[1][0] <= WALL and abs(abs(_wrap(ws[0][1] - ws[1][1])) - math.pi / 2) < 0.35:
                        p['corner'] += 1
        # (what stands next to the big things, in their frame)
        for a in furn:
            if d(a['base'])[0] not in BIG:
                continue
            ka = gd.key(a['base'])
            tg = together.setdefault(ka, {'n': 0, 'near': {}})
            tg['n'] += 1
            ax, ay, az = a['pos']
            for q in furn:
                if q is a:
                    continue
                dx, dy, dz = q['pos'][0] - ax, q['pos'][1] - ay, q['pos'][2] - az
                if abs(dx) > NEAR or abs(dy) > NEAR or abs(dz) > 120 or dx * dx + dy * dy > NEAR * NEAR:
                    continue
                kq = gd.key(q['base'])
                e = tg['near'].setdefault(kq, {'n': 0, 'at': []})
                e['n'] += 1
                lx, ly = _local(dx, dy, a['rot'][2])
                _sample(e['at'], [round(lx, 1), round(ly, 1), round(dz, 1),
                                  round(math.degrees(_wrap(q['rot'][2] - a['rot'][2])))], e['n'])
    if progress:
        progress(len(cells), len(cells), 'done')
    got = {'version': VERSION, 'cells': len(cells), 'seconds': round(time.time() - t0, 1), 'models': len(geo.models),
           'places': places, 'contents': contents, 'placement': placement, 'together': together, 'surfaces': surfaces,
           'bykit': bykit, 'lights': lights}
    return finish(got) if part[1] == 1 else got


def finish(got):
    """Pairs seen once are chance, not habit: left out once every share is in. Lights are kept for the things that
    give light (Geometry.glows: a candle, a torch, a fire) with one by them in at least LIT_KEEP of their places: not
    for a tankard on a candle's table."""
    for tg in got['together'].values():
        tg['near'] = {k: v for k, v in tg['near'].items() if v['n'] >= 2}
    pl = got['placement']
    got['lights'] = {b: v for b, v in got.get('lights', {}).items()
                     if v.get('glow') and v['n'] >= 2 and b in pl and v['n'] >= LIT_KEEP * pl[b]['n']}
    return got


def _spread(lst):
    """At most SAMPLES of a longer list, evenly spread."""
    if len(lst) <= SAMPLES:
        return lst
    step = len(lst) / float(SAMPLES)
    return [lst[int(k * step)] for k in range(SAMPLES)]


def merge(parts):
    """The shares of several processes as one survey (counts added, samples spread over all of them)."""
    out = {'version': VERSION, 'cells': 0, 'seconds': 0, 'models': 0, 'places': {}, 'contents': {}, 'placement': {},
           'together': {}, 'surfaces': {}, 'bykit': {}, 'lights': {}}

    def add(dst, src):
        for k, v in src.items():
            dst[k] = dst.get(k, 0) + v
    for got in parts:
        out['cells'] += got['cells']
        out['seconds'] = max(out['seconds'], got['seconds'])
        out['models'] = max(out['models'], got['models'])
        out['places'].update(got['places'])
        for kind, cn in got['contents'].items():
            o = out['contents'].setdefault(kind, {'cells': 0, 'kits': {}, 'bases': {}})
            o['cells'] += cn['cells']
            add(o['kits'], cn['kits'])
            for k in ('things', 'owner_cells'):
                o[k] = o.get(k, 0) + cn.get(k, 0)
            add(o.setdefault('lamps', {}), cn.get('lamps', {}))
            ow = o.setdefault('owned', {})
            for b, (x, y) in cn.get('owned', {}).items():
                e = ow.setdefault(b, [0, 0])
                e[0] += x
                e[1] += y
            rt, srt = o.setdefault('rented', {'n': 0, 'bases': {}, 'owner': {}}), cn.get('rented') or {}
            rt['n'] += srt.get('n', 0)
            add(rt['bases'], srt.get('bases', {}))
            add(rt['owner'], srt.get('owner', {}))
            fl, sfl = o.setdefault('fill', {}), cn.get('fill') or {}
            if sfl:
                fl['n'] = fl.get('n', 0) + sfl.get('n', 0)
                add(fl.setdefault('bases', {}), sfl.get('bases', {}))
                fl['h'] = fl.get('h', []) + sfl.get('h', [])
            for b, (c, n) in cn['bases'].items():
                e = o['bases'].setdefault(b, [0, 0])
                e[0] += c
                e[1] += n
        for kit, ck in got['bykit'].items():
            o = out['bykit'].setdefault(kit, {'cells': 0, 'bases': {}})
            o['cells'] += ck['cells']
            for b, (c, n) in ck['bases'].items():
                e = o['bases'].setdefault(b, [0, 0])
                e[0] += c
                e[1] += n
        for b, p in got['placement'].items():
            o = out['placement'].setdefault(b, {'n': 0, 'on': {}, 'h': [], 'wall': 0, 'corner': 0, 'face': {}, 'wd': [],
                                                'hang': [], 'kinds': {}})
            for k in ('n', 'wall', 'corner'):
                o[k] += p[k]
            for k in ('on', 'face', 'kinds'):
                add(o[k], p[k])
            for k in ('h', 'wd', 'hang'):
                o[k] = o[k] + p[k]
        for a, tg in got['together'].items():
            o = out['together'].setdefault(a, {'n': 0, 'near': {}})
            o['n'] += tg['n']
            for q, e in tg['near'].items():
                oe = o['near'].setdefault(q, {'n': 0, 'at': []})
                oe['n'] += e['n']
                oe['at'] = oe['at'] + e['at']
        for src, e in got.get('lights', {}).items():
            o = out['lights'].setdefault(src, {'n': 0, 'near': {}, 'at': [], 'glow': e.get('glow', False)})
            o['n'] += e['n']
            add(o['near'], e['near'])
            o['at'] = o['at'] + e['at']
        for sf, e in got['surfaces'].items():
            o = out['surfaces'].setdefault(sf, {'n': 0, 'items': {}, 'at': []})
            o['n'] += e['n']
            add(o['items'], e['items'])
            o['at'] = o['at'] + e['at']
    for p in out['placement'].values():
        for k in ('h', 'wd', 'hang'):
            p[k] = _spread(p[k])
    for tg in out['together'].values():
        for e in tg['near'].values():
            e['at'] = _spread(e['at'])
    for e in out['surfaces'].values():
        e['at'] = _spread(e['at'])
    for e in out['lights'].values():
        e['at'] = _spread(e['at'])
    for cn in out['contents'].values():
        if cn.get('fill', {}).get('h'):
            cn['fill']['h'] = _spread(cn['fill']['h'])
    return finish(out)


def cache_name(gd, skip_plugin=None):
    """A name for the load order's survey: the plugins with their sizes and times (one changed: learn again)."""
    import hashlib
    h = hashlib.sha1()
    for p in gd.plugins:
        name = os.path.basename(p.path)
        if skip_plugin and name.lower() == skip_plugin.lower():
            continue
        try:
            st = os.stat(p.path)
            h.update(('%s|%d|%d;' % (name.lower(), st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.lower().encode('utf-8'))
    h.update(b'v%d' % VERSION)
    return 'survey-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    """The load order's survey if it has been made, else None."""
    path = os.path.join(folder, cache_name(gd, skip_plugin))
    try:
        with open(path, encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def load_or_run(gd, folder, skip_plugin=None, progress=None):
    got = cached(gd, folder, skip_plugin)
    if got is not None:
        return got
    got = run(gd, skip_plugin, progress)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, cache_name(gd, skip_plugin))
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(got, fh, separators=(',', ':'))
    home.replace(path + '.part', path)
    return got


def _free_mb():
    """Memory free now, in MB (Windows' own figure; elsewhere /proc/meminfo), or None."""
    try:
        if os.name == 'nt':
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [('len', ctypes.c_ulong), ('load', ctypes.c_ulong), ('total', ctypes.c_ulonglong),
                            ('avail', ctypes.c_ulonglong), ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong),
                            ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong), ('ave', ctypes.c_ulonglong)]
            m = MS()
            m.len = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.avail // (1024 * 1024)
        with open('/proc/meminfo') as fh:
            for line in fh:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) // 1024
    except Exception:
        return None
    return None


def helpers_wanted():
    """How many processes share the work: up to three, each needing about 2 GB free, and a core to spare."""
    free = _free_mb()
    n = min(3, max(1, (os.cpu_count() or 2) - 1))
    if free is None:
        return 1
    return max(1, min(n, int(free // 2500)))


def _put(path, **k):
    """How far it has got, for the server (or the first process) to read. On Windows the file can't be replaced while
    the reader has it open (WinError 5): tried again a few times, and a progress line that can't be written is skipped
    (the end state never is)."""
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(dict(k, pid=os.getpid(), when=time.time()), fh)
    final = k.get('state') != 'running'
    for n in range(40 if final else 5):
        try:
            home.replace(path + '.part', path)
            return
        except PermissionError:
            time.sleep(0.05 * (n + 1))
    if final:
        raise PermissionError('Could not write ' + path)


def _load(job):
    import gamedata
    gd = gamedata.GameData(job['data'], gamedata.job_plugins(job['plugins'], job.get('skip')))   # (never the one being made)
    if job.get('mo2'):
        import datafolders
        gd.view = datafolders.reopen(job['mo2'])   # (an MO2 profile, or extra folders)
    return gd


def main(job_path):
    """The survey as its own processes (the server starts this one at low priority, so the page stays quick): the
    job file says which plugins to load (and an MO2 profile to read through), what to leave out, where to keep the
    result and where to say how far it has got. This one starts helpers for the other shares, measures its own, then
    puts the shares together. A helper (job 'part') measures its share and leaves it in a file."""
    import subprocess
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    if hasattr(os, 'nice'):
        try:
            os.nice(10)
        except OSError:
            pass
    part = job.get('part')
    status = job['status']
    try:
        if part:
            k, n = part
            gd = _load(job)
            last = [0.0]

            def progress(done, total, what):
                if time.time() - last[0] > 0.5 or done == total:
                    last[0] = time.time()
                    _put(status, state='running', done=done, total=total, what=what)
            got = run(gd, job.get('skip'), progress, (k, n), job.get('limit'))
            with open(job['partial'] + '.part', 'w', encoding='utf-8') as fh:
                json.dump(got, fh, separators=(',', ':'))
            home.replace(job['partial'] + '.part', job['partial'])
            _put(status, state='ready', done=got['cells'], total=got['cells'], what='')
            return
        _put(status, state='running', done=0, total=0, what='Reading the plugins')
        n = job.get('helpers') or helpers_wanted()
        folder = job['out']
        helpers = []
        flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0
        for k in range(1, n):
            hj = dict(job, part=[k, n], status=os.path.join(folder, 'survey-status-%d.json' % k),
                      partial=os.path.join(folder, 'survey-part-%d.json' % k))
            for f in (hj['status'], hj['partial']):
                if os.path.isfile(f):
                    os.remove(f)
            jp = os.path.join(folder, 'survey-job-%d.json' % k)
            with open(jp, 'w', encoding='utf-8') as fh:
                json.dump(hj, fh)
            helpers.append((subprocess.Popen([sys.executable, os.path.abspath(__file__), jp], creationflags=flags,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), hj))
        gd = _load(job)
        name = cache_name(gd, job.get('skip'))
        last = [0.0]
        known = {}                  # (each helper's last count read: a file caught mid-write keeps the one before)

        def progress(done, total, what):
            # (how far all the shares have got together)
            if time.time() - last[0] < 0.5 and done != total:
                return
            last[0] = time.time()
            d, t = done, total
            for k, (_p, hj) in enumerate(helpers):
                try:
                    with open(hj['status'], encoding='utf-8') as fh:
                        st = json.load(fh)
                    if st.get('total'):
                        known[k] = (st.get('done', 0), st['total'])
                except (OSError, ValueError):
                    pass
                hd, ht = known.get(k, (0, total))
                d += hd
                t += ht
            _put(status, state='running', done=d, total=t, what=what)
        mine = run(gd, job.get('skip'), progress, (0, n), job.get('limit'))
        parts = [mine]
        for p, hj in helpers:
            while p.poll() is None:
                progress(mine['cells'], mine['cells'], 'the other shares')
                time.sleep(0.5)
            with open(hj['partial'], encoding='utf-8') as fh:
                parts.append(json.load(fh))
        # (the helpers' files go once every share is in: until then their counts make the percentage)
        for _p, hj in helpers:
            for f in (hj['partial'], hj['status']):
                try:
                    os.remove(f)
                except OSError:
                    pass
        got = merge(parts) if n > 1 else finish(mine)
        got['processes'] = n
        path = os.path.join(folder, name)
        with open(path + '.part', 'w', encoding='utf-8') as fh:
            json.dump(got, fh, separators=(',', ':'))
        home.replace(path + '.part', path)
        _put(status, state='ready', done=got['cells'], total=got['cells'], what='', seconds=got['seconds'])
    except Exception as e:
        import traceback
        traceback.print_exc()
        _put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])

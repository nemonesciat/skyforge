"""Learn the game's dungeons as sections that New dungeon puts together (owner, 29 Nov 2026: "use the features, rooms,
patterns etc that are seen in the game… make sure they for sure fit together and don't leave holes… all dungeon
styles").

For each style (the folder under meshes\\dungeons\\: nordic, imperial, dwemer, caves\\green, caves\\ice, mines,
riften…) and each of the game's cells built mostly from it:
  structure  its main pieces (rubble, clutter, rocks and the like aside), a graph of which touch which (boxes from
             OBND, turned as placed, within PAD);
  joints     a touching pair (a, b, where b stands from a) is a standard joint when it is seen in JOINT_CELLS cells or
             more: the kit's own connectors;
  sections   the graph cut at standard joints that are bridges (taking one away splits the cell: a passage one piece
             wide, the neck where a room meets a hall). Rooms come out as knit clumps, passages as single pieces.
             A style of few cells (FEW_CELLS: the DLC's castle, Apocrypha, Solstheim Dwemer) is also cut across seams
             (seam_cuts: at a standard joint, every touch crossing the plane between its two pieces), as its kit
             touches all round and no one joint is a bridge; where the game builds its cells with another kit too
             (companions: Solstheim's ruins with the mainland's Dwemer pieces) those pieces are its structure there;
  sockets    each cut is an opening of both sections: which piece, what stood across it and exactly where. New dungeon
             joins two sections only where both sides are what the game had there (the same two pieces at the same
             place), so a joint is always one of the game's own and can't open onto nothing;
  contents   everything else in the cell goes with the section it stands in: rocks and rubble (part of the shell),
             lights, furniture, containers, people, doors (load doors kept, without their link: they close openings);
             things linked to others (enable parents, linked refs, scripts) are left out;
  kinds      from what's in a section and its shape: entrance (a load door), boss (a boss chest, a word wall),
             treasure, burial, trap, flooded (under the cell's water), shaft (tall), passage, dead end, chamber.
Runs as its own low-priority process (main(job)); cache/dunsec-<load order>.json."""
import collections
import hashlib
import home
import json
import math
import os
import re
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import survey  # noqa: E402

VERSION = 6
PAD = 8.0
JOINT_CELLS = 3
FEW_CELLS = 15          # (a style of fewer cells is also cut across seams, seam_cuts: castle 8, Apocrypha 8, Solstheim
                        # Dwemer 10 cells, whose rooms otherwise came out one clump a cell, built 2-3 rooms at most)
SEAM_GROW = 64.0        # (how far round a joint a touch counts as part of its seam)
SEAM_MIN = 6            # (pieces each side of a seam at least)
COMPANION, COMPANION_CELLS = 0.25, 0.5
NOT_STRUCTURE = ('rubble', 'clutter', 'clutterkits', 'rocks', 'dirtmound', 'pipes', 'chandelier', 'roots', 'fx',
                 'trap', 'traps', 'puzzle', 'webs', 'exterior')
LABELS = {'nordic': 'Nordic tomb', 'imperial': 'Imperial fort', 'dwemer': 'Dwemer ruin', 'caves\\green': 'Cave',
          'caves\\ice': 'Ice cave', 'mines': 'Mine', 'riften': 'Ratway', 'ship': 'Ship', 'dlc01': 'Dawnguard',
          'dlc02': 'Solstheim', 'caves\\blackreach': 'Blackreach', 'dlc01\\castle': 'Vampire castle',
          'dlc02\\apocrypha': 'Apocrypha', 'dlc02\\dwemer': 'Dwemer ruin (Solstheim)'}
KIND_ORDER = ('entrance', 'boss', 'treasure', 'burial', 'trap', 'flooded', 'shaft', 'passage', 'dead end', 'chamber')
KIND_LABEL = {'entrance': 'Entrance', 'boss': 'Boss chamber', 'treasure': 'Treasure room', 'burial': 'Burial chamber',
              'trap': 'Trap hall', 'flooded': 'Flooded', 'shaft': 'Shaft', 'passage': 'Passage', 'dead end': 'Dead end',
              'chamber': 'Chamber'}
BURIAL = re.compile(r'coffin|sarcoph|urn|burial|ossuar|crypt|casket|tomb', re.I)
BOSS = re.compile(r'boss|wordwall', re.I)
TRAP = re.compile(r'trap', re.I)


FLOOR_CUT = ('caves\\', 'mines')       # (the Ratway's hall pieces join one to one: cut the usual way, 6 rooms vs 2)


def is_floor(family):
    """A family of pieces that's walked on (a cave's halls, rooms and shafts), not a wall or a pillar round them."""
    f = family or ''
    return ('hall' in f or 'room' in f or f in ('shafts', 'caveshaft')) and 'wall' not in f


# (architecture as the survey has it, and the DLC's own: Dawnguard's and Dragonborn's pieces are one folder deeper)
ARCH = survey.ARCH_FOLDERS + ('dlc01\\dungeons\\', 'dlc02\\dungeons\\', 'dlc01\\architecture\\',
                              'dlc02\\architecture\\', 'dlc01\\landscape\\', 'dlc02\\landscape\\')


def style_of(m):
    """(style, family) of a model under dungeons\\ (caves are two deep), or the DLC's dlc01\\dungeons\\<style>\\ and
    dlc02\\dungeons\\<style>\\ (style 'dlc01\\castle', …), else (None, None)."""
    parts = m.split('\\')
    if len(parts) >= 5 and parts[0] in ('dlc01', 'dlc02') and parts[1] == 'dungeons':
        return parts[0] + '\\' + parts[2], parts[3]
    if len(parts) < 4 or parts[0] != 'dungeons':
        return None, None
    if parts[1] in ('caves', 'dlc01', 'dlc02') and len(parts) >= 5:
        return parts[1] + '\\' + parts[2], parts[3]
    return parts[1], parts[2]


def rotm(rx, ry, rz):
    """The Render Window's turn (world.js: rotation (-rx, -ry, -rz), order XYZ) as a 3x3."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return ((cb * cc, -cb * sc, sb),
            (ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb),
            (sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb))


def euler(M):
    """rotm's inverse: (rx, ry, rz) for a 3x3."""
    b = math.asin(max(-1.0, min(1.0, M[0][2])))
    if abs(M[0][2]) < 0.99999:
        a = math.atan2(-M[1][2], M[2][2])
        c = math.atan2(-M[0][1], M[0][0])
    else:
        a = math.atan2(M[2][1], M[1][1])
        c = 0.0
    return (-a, -b, -c)


class Box:
    """A piece's OBND box as placed: centre, axes, half sizes, and the box round it."""
    __slots__ = ('c', 'ax', 'h', 'lo', 'hi', 'quarter')

    def __init__(self, bx, pos, rot, s):
        R = rotm(*rot)
        c = [(bx[k] + bx[k + 3]) / 2.0 * s for k in range(3)]
        self.h = [max(1.0, (bx[k + 3] - bx[k]) / 2.0 * s) for k in range(3)]
        self.c = tuple(sum(R[i][k] * c[k] for k in range(3)) + pos[i] for i in range(3))
        self.ax = tuple(tuple(R[i][k] for i in range(3)) for k in range(3))
        ext = [sum(abs(R[i][k]) * self.h[k] for k in range(3)) for i in range(3)]
        self.lo = tuple(self.c[i] - ext[i] for i in range(3))
        self.hi = tuple(self.c[i] + ext[i] for i in range(3))
        self.quarter = abs(rot[0]) < 1e-3 and abs(rot[1]) < 1e-3 and abs((rot[2] / (math.pi / 2)) - round(rot[2] / (math.pi / 2))) < 1e-3


def moved(b, theta, t):
    """A box turned theta about the upright (the game's way) and moved by t: a new Box."""
    n = Box.__new__(Box)
    c, s_ = math.cos(theta), math.sin(theta)
    y = lambda v: (c * v[0] + s_ * v[1], -s_ * v[0] + c * v[1], v[2])
    p = y(b.c)
    n.c = (p[0] + t[0], p[1] + t[1], p[2] + t[2])
    n.ax = tuple(y(a) for a in b.ax)
    n.h = b.h
    ext = [sum(abs(n.ax[k][i]) * n.h[k] for k in range(3)) for i in range(3)]
    n.lo = tuple(n.c[i] - ext[i] for i in range(3))
    n.hi = tuple(n.c[i] + ext[i] for i in range(3))
    q = theta / (math.pi / 2)
    n.quarter = b.quarter and abs(q - round(q)) < 1e-3
    return n


def touch(A, B, pad=PAD):
    """Do two boxes touch (or come within pad)? Box round them first, then the separating axes."""
    for i in range(3):
        if A.lo[i] - pad > B.hi[i] or B.lo[i] - pad > A.hi[i]:
            return False
    if A.quarter and B.quarter:
        return True
    t = [B.c[i] - A.c[i] for i in range(3)]
    axes = list(A.ax) + list(B.ax)
    for u in A.ax:
        for v in B.ax:
            cr = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            if cr[0] * cr[0] + cr[1] * cr[1] + cr[2] * cr[2] > 1e-6:
                axes.append(cr)
    for L in axes:
        n = math.sqrt(L[0] * L[0] + L[1] * L[1] + L[2] * L[2])
        L = (L[0] / n, L[1] / n, L[2] / n)
        ra = sum(A.h[k] * abs(A.ax[k][0] * L[0] + A.ax[k][1] * L[1] + A.ax[k][2] * L[2]) for k in range(3))
        rb = sum(B.h[k] * abs(B.ax[k][0] * L[0] + B.ax[k][1] * L[1] + B.ax[k][2] * L[2]) for k in range(3))
        if abs(t[0] * L[0] + t[1] * L[1] + t[2] * L[2]) > ra + rb + pad:
            return False
    return True


def _seam(a, b, grow=96.0):
    """The zone where two touching boxes meet (the overlap of the boxes round them, a little grown): a Box."""
    lo = [max(a.lo[k], b.lo[k]) for k in range(3)]
    hi = [min(a.hi[k], b.hi[k]) for k in range(3)]
    for k in range(3):
        if lo[k] > hi[k]:
            lo[k], hi[k] = hi[k], lo[k]
        lo[k] -= grow
        hi[k] += grow
    return Box((lo[0], lo[1], lo[2], hi[0], hi[1], hi[2]), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 1.0)


def rel(pa, ra, pb, rb):
    """Where b stands seen from a (both level): (lx, ly, dz, turn degrees), rounded so the kit's own connectors repeat
    exactly (4 units, 1 degree); None when either is tipped."""
    if abs(ra[0]) > 1e-3 or abs(ra[1]) > 1e-3 or abs(rb[0]) > 1e-3 or abs(rb[1]) > 1e-3:
        return None
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    rz = ra[2]
    lx, ly = dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)
    t = int(round(math.degrees(rb[2] - rz))) % 360
    return (int(round(lx / 4)) * 4, int(round(ly / 4)) * 4, int(round((pb[2] - pa[2]) / 4)) * 4, t)


def inverse(T):
    """a seen from b, when b stands at T from a."""
    lx, ly, dz, t = T
    a = math.radians(t)
    x, y = -lx, -ly
    bx, by = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    return (int(round(bx / 4)) * 4, int(round(by / 4)) * 4, -dz, (-t) % 360)


def bridges(n, adj):
    """Edges whose removal splits the graph (Tarjan, without recursion)."""
    disc, low, out, t = [-1] * n, [0] * n, set(), 0
    for s in range(n):
        if disc[s] >= 0:
            continue
        disc[s] = low[s] = t
        t += 1
        stack = [(s, -1, iter(adj[s]))]
        while stack:
            v, p, it = stack[-1]
            for w in it:
                if w == p:
                    continue
                if disc[w] < 0:
                    disc[w] = low[w] = t
                    t += 1
                    stack.append((w, v, iter(adj[w])))
                    break
                low[v] = min(low[v], disc[w])
            else:
                stack.pop()
                if stack:
                    u = stack[-1][0]
                    low[u] = min(low[u], low[v])
                    if low[v] > disc[u]:
                        out.add((min(u, v), max(u, v)))
    return out


def _comps(m, adj, removed):
    """Each piece's component once the removed touches are gone."""
    comp, n = [-1] * m, 0
    for s0 in range(m):
        if comp[s0] >= 0:
            continue
        stack = [s0]
        comp[s0] = n
        while stack:
            v = stack.pop()
            for w in adj[v]:
                if comp[w] < 0 and (min(v, w), max(v, w)) not in removed:
                    comp[w] = n
                    stack.append(w)
        n += 1
    return comp


def seam_cuts(rs, bx, adj, std, removed):
    """Seams where a cell comes apart though no one joint is a bridge (the DLC's castle, Apocrypha and Solstheim
    Dwemer: their kits touch all round, a room's walls against the hall's): at a standard joint, every touch near it
    that crosses the plane between its two pieces. Kept when that splits the cell (both sides SEAM_MIN pieces or
    more) and the seam's touches still join only those two sides once every seam is cut. [(i, j, touches)], the
    joint (i, j) being the opening."""
    m = len(rs)
    grid = collections.defaultdict(list)
    for u, b in enumerate(bx):
        for gx in range(int(b.lo[0] // 512), int(b.hi[0] // 512) + 1):
            for gy in range(int(b.lo[1] // 512), int(b.hi[1] // 512) + 1):
                grid[(gx, gy)].append(u)
    taken = set(removed)
    found = []
    for i in range(m):
        for j in adj[i]:
            if j <= i or (i, j) in taken:
                continue
            T = rel(rs[i]['pos'], rs[i]['rot'], rs[j]['pos'], rs[j]['rot'])
            if not T or (rs[i]['base'], rs[j]['base'], T) not in std:
                continue
            a, b = bx[i], bx[j]
            p0 = _seam(a, b, 0.0).c
            d = [b.c[k] - a.c[k] for k in range(3)]
            zone = _seam(a, b, SEAM_GROW)
            near = set()
            for gx in range(int(zone.lo[0] // 512), int(zone.hi[0] // 512) + 1):
                for gy in range(int(zone.lo[1] // 512), int(zone.hi[1] // 512) + 1):
                    near.update(u for u in grid.get((gx, gy), ()) if u not in near and touch(zone, bx[u], 0.0))
            side = {u: sum((bx[u].c[k] - p0[k]) * d[k] for k in range(3)) >= 0 for u in near}
            side[i], side[j] = False, True
            S = {(min(u, w), max(u, w)) for u in near for w in adj[u] if w in near and side[u] != side[w]}
            S -= removed
            if not S or S & taken or any(rel(rs[u]['pos'], rs[u]['rot'], rs[u]['pos'], rs[u]['rot']) is None
                                         for e in S for u in e):
                continue
            comp = _comps(m, adj, removed | S)
            if comp[i] == comp[j]:
                continue
            cnt = collections.Counter(comp)
            if cnt[comp[i]] < SEAM_MIN or cnt[comp[j]] < SEAM_MIN:
                continue
            found.append((i, j, S))
            taken |= S
    # (each seam's touches must still join just its two sides once all are cut: else it leans on a third part)
    while found:
        gone = removed.union(*[S for _i, _j, S in found])
        comp = _comps(m, adj, gone)
        keep = [(i, j, S) for i, j, S in found
                if comp[i] != comp[j] and
                {frozenset((comp[u], comp[w])) for u, w in S} == {frozenset((comp[i], comp[j]))}]
        if len(keep) == len(found):
            break
        found = keep
    return found


def companions(cells):
    """{style: (other styles)} for a style of few cells whose cells the game builds with another kit too: the other
    kit in most of them (COMPANION_CELLS) and COMPANION of their pieces or more (Solstheim's Dwemer ruins are a third
    the mainland's Dwemer pieces; the castle and Apocrypha are their own kit). Its pieces count as the style's there."""
    by = collections.defaultdict(list)
    for styles, style in cells:
        by[style].append(styles)
    out = {}
    for style, got in by.items():
        if len(got) >= FEW_CELLS:
            continue
        own = sum(s[style] for s in got)
        also = []
        for o in {k for s in got for k in s if k != style}:
            if sum(1 for s in got if s[o] >= 12) >= COMPANION_CELLS * len(got) and \
                    sum(s[o] for s in got) >= COMPANION * own:
                also.append(o)
        if also:
            out[style] = tuple(sorted(also))
    return out


def learn(gd, progress=None, skip_plugin=None, limit=None):
    t0 = time.time()
    skip = gd.names.index(skip_plugin.lower()) if skip_plugin and skip_plugin.lower() in gd.names else None
    desc, boxes = {}, {}

    def d(b):
        if b not in desc:
            try:
                t, e, _n, m = gd.describe(b)
            except Exception:
                t, e, m = '', '', ''
            desc[b] = (t, e or '', survey._norm(m))
        return desc[b]

    def obnd(b):
        if b not in boxes:
            f = gd.fields(b).get('OBND')
            boxes[b] = struct.unpack('<6h', f) if f and len(f) == 12 else None
        return boxes[b]

    cells = sorted(c for c in gd.interiors if skip is None or gd.forms[c][0] != skip)[:limit]
    # ---- each cell: its style, structure graph, everything in it ----
    per = {}
    joints = collections.defaultdict(lambda: collections.defaultdict(set))   # style: (a, b, T): cells
    found = []
    for n, c in enumerate(cells):
        if progress and n % 10 == 0:
            progress(n // 2, len(cells) * 2, gd.edid(c) or '')
        refs = []
        for r in gd.refs(c):
            if r['base'] not in gd.forms or not r['pos'] or not r['rot']:
                continue
            if skip is not None and gd.cell_refs[c][r['ref']][0] == skip:
                continue
            refs.append(r)
        styles = collections.Counter()
        for r in refs:
            t, _e, m = d(r['base'])
            if t in survey.ARCH_TYPES:
                st, fam = style_of(m)
                if st and fam not in NOT_STRUCTURE and obnd(r['base']):
                    styles[st] += 1
        if not styles:
            continue
        style, count = styles.most_common(1)[0]
        if count < 12:
            continue
        found.append((c, refs, styles, style))
    kits = companions([(styles, style) for _c, _r, styles, style in found])
    for n, (c, refs, styles, style) in enumerate(found):
        if progress and n % 10 == 0:
            progress(len(cells) // 2 + n * len(cells) // (2 * len(found)), len(cells) * 2, gd.edid(c) or '')
        kit = (style,) + kits.get(style, ())
        struct_refs, rest = [], []
        for r in refs:
            t, _e, m = d(r['base'])
            st, fam = style_of(m) if t in survey.ARCH_TYPES else (None, None)
            if st in kit and fam not in NOT_STRUCTURE and obnd(r['base']):
                struct_refs.append(r)
            else:
                rest.append(r)
        bx = [Box(obnd(r['base']), r['pos'], r['rot'], r['scale']) for r in struct_refs]
        hsh = collections.defaultdict(list)
        for i, b in enumerate(bx):
            for gx in range(int(b.lo[0] // 1024), int(b.hi[0] // 1024) + 1):
                for gy in range(int(b.lo[1] // 1024), int(b.hi[1] // 1024) + 1):
                    hsh[(gx, gy)].append(i)
        edges = set()
        for cellkey, ids in hsh.items():
            for x in range(len(ids)):
                for y in range(x + 1, len(ids)):
                    i, j = ids[x], ids[y]
                    if (min(i, j), max(i, j)) not in edges and touch(bx[i], bx[j]):
                        edges.add((min(i, j), max(i, j)))
        for i, j in edges:
            a, b = struct_refs[i], struct_refs[j]
            T = rel(a['pos'], a['rot'], b['pos'], b['rot'])
            if T:
                joints[style][(a['base'], b['base'], T)].add(c)
                joints[style][(b['base'], a['base'], inverse(T))].add(c)
        per[c] = (style, struct_refs, bx, edges, rest)
    # (tried, 29 Nov 2026: twice for styles of under 30 cells gave the DLC's more sections but fewer rooms built
    # (ice caves 9 -> 3, vampire castle 2 -> 1): three it stays)
    std = {st: {k for k, v in js.items() if len(v) >= JOINT_CELLS} for st, js in joints.items()}
    for st, also in kits.items():
        for o in also:                      # (the other kit's own connectors are standard in its pieces here too)
            std[st] = std.get(st, set()) | std.get(o, set())
    style_cells = collections.Counter(v[0] for v in per.values())
    # ---- sections: cut at standard joints that are bridges (and, in styles of few cells, across seams) ----
    out = {}
    for n, (c, (style, rs, bx, edges, rest)) in enumerate(sorted(per.items())):
        if progress and n % 10 == 0:
            progress(len(cells) + n * len(cells) // max(1, len(per)), len(cells) * 2, gd.edid(c) or '')
        S = out.setdefault(style, {'cells': 0, 'pieces': {}, 'sections': []})
        S['cells'] += 1
        m = len(rs)
        adj = [[] for _ in range(m)]
        for i, j in edges:
            adj[i].append(j)
            adj[j].append(i)
        # (caves are rock pieces overlapping all round, so a passage is never one piece wide there: they're cut along
        # their floor pieces (halls, rooms, shafts) only, and the walls, pillars and balconies go with the floor
        # piece they touch most)
        floor = None
        if style.startswith(FLOOR_CUT):
            floor = [is_floor(style_of(d(r['base'])[2])[1]) for r in rs]
        cadj = adj if floor is None else [[w for w in adj[v] if floor[w]] if floor[v] else [] for v in range(m)]
        cut = set()
        for i, j in bridges(m, cadj):
            T = rel(rs[i]['pos'], rs[i]['rot'], rs[j]['pos'], rs[j]['rot'])
            if T and (rs[i]['base'], rs[j]['base'], T) in std.get(style, ()):
                cut.add((i, j))
        removed = set(cut)          # (the touches taken away: a seam cut takes several, its joint is the opening)
        if floor is None and style_cells[style] < FEW_CELLS:
            for i, j, touches in seam_cuts(rs, bx, adj, std.get(style, ()), cut):
                cut.add((i, j))
                removed |= touches
        comp = [-1] * m
        groups = []
        for s0 in range(m):
            if comp[s0] >= 0 or (floor is not None and not floor[s0]):
                continue
            g = [s0]
            comp[s0] = len(groups)
            k = 0
            while k < len(g):
                v = g[k]
                k += 1
                for w in cadj[v]:
                    if comp[w] < 0 and (min(v, w), max(v, w)) not in removed:
                        comp[w] = len(groups)
                        g.append(w)
            groups.append(g)
        if floor is not None:
            for v in range(m):
                if floor[v]:
                    continue
                near = collections.Counter(comp[w] for w in adj[v] if floor[w])
                if near:
                    comp[v] = near.most_common(1)[0][0]
                elif groups:
                    comp[v] = min(range(len(groups)), key=lambda q: min(
                        sum((bx[v].c[k] - bx[w].c[k]) ** 2 for k in range(3)) for w in groups[q]))
                else:
                    comp[v] = 0
                    groups.append([])
                groups[comp[v]].append(v)
            # (a section's first piece is its frame: a floor piece)
            groups = [g for g in groups if g]
        # (what else stands in the cell goes with the section whose piece it is inside, else the nearest)
        contents = [[] for _ in groups]
        cell_water = None
        f = gd.fields(c)
        if f.get('DATA') and f['DATA'][0] & 0x2 and f.get('XCLW') and len(f['XCLW']) >= 4:
            w = struct.unpack_from('<f', f['XCLW'])[0]
            cell_water = w if abs(w) < 1e6 else None
        hs2 = collections.defaultdict(list)
        for i, b in enumerate(bx):
            hs2[(int(b.c[0] // 512), int(b.c[1] // 512))].append(i)
        for r in rest:
            t, e, mdl = d(r['base'])
            if t in ('NAVM', '') or not mdl and t not in ('LIGH', 'NPC_', 'LVLN'):
                continue
            if mdl.startswith('markers\\') or '\\markers\\' in mdl or 'marker' in mdl.rsplit('\\', 1)[-1]:
                continue
            pi_, rec_ = gd.cell_refs[c][r['ref']]
            if rec_.flags & 0x800:          # (initially disabled: something a quest or a trigger brings in)
                continue
            rf = gd.plugins[pi_].fields(rec_)
            door = t == 'DOOR'
            # (walls, statics and doors close the dungeon: they always go, without their links; furniture,
            # containers and people with links or scripts depend on them and are left out)
            if t not in survey.ARCH_TYPES and not door and                     any(k in rf for k in ('XESP', 'XLKR', 'VMAD', 'XAPR', 'XTEL', 'XPRD', 'XEMI')):
                continue
            x, y, z = r['pos']
            best, bd = None, 1e18
            for gx in (-1, 0, 1):
                for gy in (-1, 0, 1):
                    for i in hs2.get((int(x // 512) + gx, int(y // 512) + gy), ()):
                        b = bx[i]
                        inside = all(b.lo[k] - 32 <= r['pos'][k] <= b.hi[k] + 32 for k in range(3))
                        dd = (0 if inside else 1e9) + sum((b.c[k] - r['pos'][k]) ** 2 for k in range(3))
                        if dd < bd:
                            best, bd = i, dd
            if best is None:
                continue
            role = ('e' if door and 'XTEL' in rf else 'door' if door else 'l' if t == 'LIGH' else
                    'c' if t == 'CONT' else 'a' if t in ('NPC_', 'LVLN') else
                    'd' if t in survey.ARCH_TYPES and mdl.startswith(ARCH) else 'f')
            contents[comp[best]].append((r, role, e, t))
        # (a seam that a third section's piece also touches leans on it: in the game that piece helps close it, and
        # a build without that section could leave a gap there. Sections with such a seam aren't used.)
        dress, closers = [], []
        for k, items in enumerate(contents):
            for r, role, _e, t in items:
                if obnd(r['base']) and (role == 'd' or t in survey.ARCH_TYPES or t == 'DOOR'):
                    b = Box(obnd(r['base']), r['pos'], r['rot'], r['scale'])
                    closers.append((k, r, 'door' if role == 'e' else role, b))
                    if role == 'd':
                        dress.append((k, b))
        shared = set()
        seam_with = {}          # ((i, j): what of j's section touches the seam: it goes with the joint)
        for i, j in cut:
            own = (comp[i], comp[j])
            seam = _seam(bx[i], bx[j])
            seam_with[(i, j)] = [(r, role) for k, r, role, b in closers if k == comp[j] and touch(seam, b, 0.0)]
            seam_with[(j, i)] = [(r, role) for k, r, role, b in closers if k == comp[i] and touch(seam, b, 0.0)]
            if any(q != i and q != j and comp[q] not in own and touch(seam, bx[q], 0.0) for q in range(m)) or                     any(k not in own and touch(seam, b, 0.0) for k, b in dress):
                shared.add(comp[i])
                shared.add(comp[j])
        # (each section, in its own frame: the cell's coordinates less its first piece's place)
        sock = collections.defaultdict(list)
        for i, j in cut:
            sock[comp[i]].append((i, j))
            sock[comp[j]].append((j, i))
        for k, g in enumerate(groups):
            o = rs[g[0]]['pos']
            index = {}
            parts = []
            for i in g:
                r = rs[i]
                index[i] = len(parts)
                parts.append([gd.key(r['base'])] + [round(r['pos'][q] - o[q], 2) for q in range(3)] +
                             [round(v, 5) for v in r['rot']] + [round(r['scale'], 4), 's'])
                S['pieces'][gd.key(r['base'])] = list(obnd(r['base']))
            for r, role, e, t in contents[k]:
                parts.append([gd.key(r['base'])] + [round(r['pos'][q] - o[q], 2) for q in range(3)] +
                             [round(v, 5) for v in r['rot']] + [round(r['scale'], 4), role])
                if t in survey.ARCH_TYPES and obnd(r['base']):
                    S['pieces'][gd.key(r['base'])] = list(obnd(r['base']))
            sockets = []
            for i, j in sock.get(k, ()):
                T = rel(rs[i]['pos'], rs[i]['rot'], rs[j]['pos'], rs[j]['rot'])
                # (what stood across the seam and closed it: a door in the opening, a rock over the join)
                w = [[gd.key(r['base'])] + [round(r['pos'][q] - o[q], 2) for q in range(3)] +
                     [round(v, 5) for v in r['rot']] + [round(r['scale'], 4), role] for r, role in seam_with[(i, j)]]
                for r, _role in seam_with[(i, j)]:
                    S['pieces'][gd.key(r['base'])] = list(obnd(r['base']))
                sockets.append([index[i], gd.key(rs[j]['base'])] + list(T) + [w])
            lo = [min(bx[i].lo[q] for i in g) - o[q] for q in range(3)]
            hi = [max(bx[i].hi[q] for i in g) - o[q] for q in range(3)]
            # (the floor most of its pieces stand on, not the lowest foundation: water under the floor isn't a flood)
            bottoms = sorted(bx[i].lo[2] for i in g)
            floor = bottoms[len(bottoms) // 2]
            kinds = _kinds(contents[k], len(g), len(sockets), hi[2] - lo[2], cell_water, floor)
            S['sections'].append({'id': '%s#%d' % (gd.key(c), k), 'cell': gd.key(c), 'kinds': kinds, 'kind': kinds[0],
                                  'n': len(g), 'parts': parts, 'sockets': sockets,
                                  'box': [round(v) for v in lo + hi], 'o': [round(v, 2) for v in o],
                                  'shared': k in shared,
                                  'water': None if cell_water is None else round(cell_water - o[2], 1)})
    res = {'version': VERSION, 'seconds': round(time.time() - t0, 1), 'cells': len(cells), 'styles': {}}
    for st, S in out.items():
        # (a section with no opening can't be joined to anything: only the ones with openings are kept)
        S['sections'] = [s for s in S['sections'] if s['sockets'] and not s['shared']]
        if len(S['sections']) < 8:
            continue
        used = {p[0] for s in S['sections'] for p in s['parts']}
        S['pieces'] = {b: v for b, v in S['pieces'].items() if b in used}
        S['label'] = LABELS.get(st, st.split('\\')[-1].title())
        S['joints'] = len(std.get(st, ()))
        S['with'] = list(kits.get(st, ()))
        res['styles'][st] = S
    if progress:
        progress(len(cells) * 2, len(cells) * 2, '')
    return res


def _kinds(contents, n, nsock, height, water, floor):
    """What a section is, most telling first (KIND_ORDER): from what stands in it and its shape."""
    roles = collections.Counter(role for _r, role, _e, _t in contents)
    edids = [e for _r, _role, e, _t in contents]
    out = []
    if roles['e']:
        out.append('entrance')
    if any(BOSS.search(e) for _r, role, e, t in contents if t in ('CONT', 'ACTI', 'FURN')):
        out.append('boss')
    if roles['c'] >= 3:
        out.append('treasure')
    if sum(1 for e in edids if BURIAL.search(e)) >= 4:
        out.append('burial')
    if any(TRAP.search(e) for e in edids):
        out.append('trap')
    if water is not None and water > floor + 40:
        out.append('flooded')
    if height > 900:
        out.append('shaft')
    if n <= 3 and nsock == 2:
        out.append('passage')
    if n <= 3 and nsock == 1:
        out.append('dead end')
    out.append('chamber')
    return sorted(set(out), key=KIND_ORDER.index)


def cache_name(gd, skip_plugin=None):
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
    return 'dunsec-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    try:
        with open(os.path.join(folder, cache_name(gd, skip_plugin)), encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def main(job_path):
    """Learning as its own process: the job file says which plugins to load, what to leave out, where to keep the
    result and where to say how far it has got."""
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    status = job['status']
    try:
        survey._put(status, state='running', done=0, total=0, what='Reading the plugins')
        gd = survey._load(job)
        last = [0.0]

        def progress(done, total, what):
            if time.time() - last[0] > 0.5 or done == total:
                last[0] = time.time()
                survey._put(status, state='running', done=done, total=total, what=what)
        got = learn(gd, progress, job.get('skip'), job.get('limit'))
        path = os.path.join(job['out'], cache_name(gd, job.get('skip')))
        with open(path + '.part', 'w', encoding='utf-8') as fh:
            json.dump(got, fh, separators=(',', ':'))
        home.replace(path + '.part', path)
        survey._put(status, state='ready', done=1, total=1, what='', seconds=got['seconds'])
    except Exception as e:
        import traceback
        traceback.print_exc()
        survey._put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])

"""Check an interior (World › Check this interior; agent tool check_interior; GET /api/inside/check?cell=).

What Black Marsh's interiors kept getting wrong, found one by one by hand (10-11 Dec 2026), checked together:
- navmesh: the floor a person can walk (walked from the doors over the place's own pieces, dunshell.spots) against the
  navmesh triangles reached from its doors: caves had navmesh in the entrance room only, so their people stood still;
- void: openings where someone walking it sees out of the place (dunshell.holes, as find_holes): a cliff entrance with
  no back, a river cave running into nothing;
- doors: every door's arrival point (where its partner's teleport puts you) on the floor walked from the way in; a
  dungeon's door had been put behind an iron gate in a room below the hall;
- water: floor under the cell's water (a copied cell's water flooded a shrine's lower room).
Read only. {cell, walked, findings: [{kind, level ('fix' | 'look'), text, at: [x, y, z] | None, keys}], summary}."""
import math

import dunshell
import navmesh

S = None

NEAR_XY = 96.0          # (a spot and a navmesh triangle or arrival point count as one place within these)
NEAR_Z = 80.0
GRID = 512.0            # (unreached floor reported one place per square of this)


def bind(server):
    global S
    S = server


def _tri_grid(V, T, tris):
    g = {}
    for ti in tris:
        t = T[ti]
        ps = [V[t[k]] for k in range(3)]
        x0, x1 = min(p[0] for p in ps), max(p[0] for p in ps)
        y0, y1 = min(p[1] for p in ps), max(p[1] for p in ps)
        for gx in range(int(x0 // 128), int(x1 // 128) + 1):
            for gy in range(int(y0 // 128), int(y1 // 128) + 1):
                g.setdefault((gx, gy), []).append(ti)
    return g


def _over(V, T, ti, x, y):
    """The triangle's height at (x, y) when the point is over it, else None."""
    t = T[ti]
    a, b, c = (V[t[k]] for k in range(3))
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-6:
        return None
    l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
    l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
    l3 = 1 - l1 - l2
    e = -0.02
    if l1 < e or l2 < e or l3 < e:
        return None
    return l1 * a[2] + l2 * b[2] + l3 * c[2]


def _reached(nm, starts):
    """Triangles of one navmesh reached from its door triangles and those under the starts."""
    V, T = nm['verts'], nm['tris']
    live = [ti for ti, t in enumerate(T) if not t[6] & navmesh.TRI_DELETED and all(0 <= t[k] < len(V) for k in range(3))]
    grid = _tri_grid(V, T, live)
    seeds = {d[0] for d in nm.get('doors') or () if 0 <= d[0] < len(T)}
    for x, y, z in starts:
        for ti in grid.get((int(x // 128), int(y // 128)), ()):
            h = _over(V, T, ti, x, y)
            if h is not None and abs(h - z) < NEAR_Z * 2:
                seeds.add(ti)
    seen, todo = set(seeds), list(seeds)
    while todo:
        ti = todo.pop()
        t = T[ti]
        for k in range(3):
            n = t[3 + k]
            if t[6] & navmesh.TRI_EDGE_LINK[k] or not 0 <= n < len(T) or n in seen:
                continue
            seen.add(n)
            todo.append(n)
    return V, T, grid, seen, len(live)


FAR = 320.0            # (floor further than this from any reached navmesh corner is a place people can't get to: the
                       # game's own navmeshes leave gaps round furniture and along walls, measured in Breezehome)


def _reached_points(nav):
    g = {}
    for V, T, _grid, seen, _n in nav:
        for ti in seen:
            t = T[ti]
            for k in range(3):
                p = V[t[k]]
                g.setdefault((int(p[0] // FAR), int(p[1] // FAR)), []).append(p)
    return g


def _covered(pts, x, y, z):
    gx, gy = int(x // FAR), int(y // FAR)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for p in pts.get((gx + dx, gy + dy), ()):
                if abs(p[2] - z) <= 160 and (p[0] - x) ** 2 + (p[1] - y) ** 2 <= FAR * FAR:
                    return True
    return False


def _near_walked(spots_grid, p):
    gx, gy = int(p[0] // 128), int(p[1] // 128)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for q in spots_grid.get((gx + dx, gy + dy), ()):
                if math.hypot(q[0] - p[0], q[1] - p[1]) <= NEAR_XY and abs(q[2] - p[2]) <= NEAR_Z:
                    return True
    return False


def _clusters(points):
    """Points grouped one per GRID square: [(middle, count)], biggest first."""
    by = {}
    for p in points:
        by.setdefault((int(p[0] // GRID), int(p[1] // GRID), int(p[2] // 256)), []).append(p)
    out = []
    for ps in by.values():
        m = [round(sum(p[a] for p in ps) / len(ps), 1) for a in range(3)]
        out.append((m, len(ps)))
    return sorted(out, key=lambda c: -c[1])


def check(cell, holes=True):
    import dungeonserve
    sh, placed, starts, c = dungeonserve._cell_shell(cell)
    walked = dunshell.spots(sh, starts)
    findings = []

    def add(kind, level, text, at=None, keys=()):
        findings.append({'kind': kind, 'level': level, 'text': text, 'at': at, 'keys': list(keys)[:12]})

    spots_grid = {}
    for p in walked:
        spots_grid.setdefault((int(p[0] // 128), int(p[1] // 128)), []).append(p)

    # (doors: where each one puts you, on the floor walked from the way in)
    doors = [t for t in c['things'] if t.get('type') == 'DOOR' and not dungeonserve._gone(t)]
    arrivals = []
    for t in doors:
        a = S._door_arrival(t['key'])
        if a:
            arrivals.append((t, a))
    if arrivals:
        way_in = arrivals[0]
        start = dunshell.start_near(sh, way_in[1][0], way_in[1][1], way_in[1][2] + 8, 320)
        if not start:
            add('door', 'fix', 'Where the door %s puts you there is no floor to stand on (in the void, or inside a wall)'
                % (way_in[0].get('name') or way_in[0].get('base') or way_in[0]['key']), way_in[1], [way_in[0]['key']])
        else:
            from_in = dunshell.spots(sh, [start])
            g_in = {}
            for p in from_in:
                g_in.setdefault((int(p[0] // 128), int(p[1] // 128)), []).append(p)
            for t, a in arrivals[1:]:
                if not _near_walked(g_in, a):
                    add('door', 'look', 'The door %s can\'t be walked to from the way in (%s): behind a gate or a '
                        'wall (a lever or a puzzle may open it), or a floor apart' % (t.get('name') or t.get('base') or t['key'],
                                              way_in[0].get('name') or way_in[0].get('base') or way_in[0]['key']),
                        a, [t['key']])
    # (the navmesh: the floor walked against the triangles reached from the doors)
    nav = []
    import navserve
    for key, _plugin, nm in navserve._nav_decoded(cell):
        if nm is not None:
            nav.append(_reached(nm, starts))
    share = None
    if walked:
        if not nav:
            add('navmesh', 'fix', 'No navmesh: nobody can walk here (NavMesh › Generate navmesh)')
            share = 0.0
        else:
            pts = _reached_points(nav)
            off = [p for p in walked if not _covered(pts, *p)]
            share = round(1 - len(off) / len(walked), 3)
            if share < 0.93:
                for m, n in _clusters(off)[:8]:
                    add('navmesh', 'fix' if share < 0.6 else 'look', 'Floor the navmesh doesn\'t reach from the doors '
                        '(%d spots here): people can\'t walk to it' % n, m)
            loose = sum(n - len(seen) for _V, _T, _g, seen, n in nav)
            if loose > 0 and loose > 0.2 * sum(n for *_x, n in nav):
                add('navmesh', 'look', '%d navmesh triangles aren\'t joined to the doors\' (islands)' % loose)

    # (water over the floor)
    w = dungeonserve._water_of(cell)
    if w is not None and walked:
        wet = [p for p in walked if p[2] < w - 16]
        if len(wet) > 0.05 * len(walked):
            add('water', 'fix' if len(wet) > 0.3 * len(walked) else 'look', '%d%% of the floor is under the cell\'s water '
                '(height %.0f): switch water off or lower it in Cell properties if that isn\'t meant'
                % (round(100 * len(wet) / len(walked)), w), _clusters(wet)[0][0])

    # (openings into the void, as find_holes)
    if holes:
        # (the game's own interiors have windows and gaps the game never shows; measured in Breezehome: 21 'openings'.
        # In a place the plugin made they are what was wrong in Black Marsh's caves)
        own = cell.startswith('+C') or bool(S.ACTIVE) and cell.split(':')[0].lower() == S.ACTIVE.lower()
        got, _n = dunshell.holes(sh, starts, water=w)
        if not own:
            got = got[:3]
        for h in got[:20]:
            add('void', 'fix' if own else 'look', 'An opening into the void (%s)' % ('a wall seen from behind' if h.get('why') == 'back face'
                                                                   else 'nothing there'), h['at'])
        if len(got) > 20:
            add('void', 'fix', '%d more openings into the void' % (len(got) - 20))
    level = 'fix' if any(f['level'] == 'fix' for f in findings) else 'look' if findings else 'ok'
    return {'cell': cell, 'walked': len(walked), 'navmesh_share': share, 'level': level, 'findings': findings,
            'summary': ('Nothing found' if not findings else '%d to fix, %d to look at' % (
                sum(f['level'] == 'fix' for f in findings), sum(f['level'] == 'look' for f in findings)))}


GET = {'/api/inside/check': lambda q: check(q['cell'], q.get('holes', '1') != '0')}

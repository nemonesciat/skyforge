"""Which triangle a door is tied to in a generated navmesh (navgen.door_triangle)."""


def _flat(size=4096.0, n=32):
    s = size / n
    out = []
    for i in range(n):
        for j in range(n):
            p = [(i * s, j * s, 0.0), ((i + 1) * s, j * s, 0.0), ((i + 1) * s, (j + 1) * s, 0.0), (i * s, (j + 1) * s, 0.0)]
            out += [(p[0], p[1], p[2]), (p[0], p[2], p[3])]
    return out


def _wall(a, b, h=400.0):
    return [((a[0], a[1], -20.0), (b[0], b[1], -20.0), (b[0], b[1], h)), ((a[0], a[1], -20.0), (b[0], b[1], h), (a[0], a[1], h))]


def test_navmesh_door_of_a_hollow_house():
    """A house outside is a hollow model standing on the ground: the bare ground inside it gets navmesh too, walled in.
    Its door must be tied to the open ground it lets people out on, never to that patch (12 Dec 2026: 30 of a world's
    171 houses had the walled-in one, so nobody could walk in or out), also when the open ground's triangles are so
    big that their centres lie past the reach; with no such point given, the door still gets the nearest triangle."""
    import math
    import navgen
    x0, x1, y0, y1 = 1792.0, 2304.0, 1728.0, 2208.0
    tris = _flat()
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        tris += _wall(a, b)
    # (as such houses stand: a steep skirt either side of the doorstep keeps the open path off the door, nearer to the
    # middle of the small floor inside than to that of the open ground's big triangles)
    for off in (40.0, 130.0):
        tris += _wall((x0, y0 - off), (x1, y0 - off), 60.0)
    ground = [0.0] * (33 * 33)
    door = (2048.0, y0, 0.0)
    inside = lambda nm, t: x0 < sum(nm['verts'][v][0] for v in nm['tris'][t][:3]) / 3 < x1 and \
        y0 < sum(nm['verts'][v][1] for v in nm['tris'][t][:3]) / 3 < y1
    nm, st = navgen.generate(tris, [door + (7, (2048.0, y0 - 200.0, 0.0))], area=(0.0, 0.0, 4096.0), ground=ground)
    assert any(inside(nm, i) for i in range(len(nm['tris']))), 'the walled-in ground should have a navmesh of its own here'
    assert len(nm['doors']) == 1 and nm['doors'][0][2] == 7 and st['door_of'] == [0], (nm['doors'], st)
    t = nm['doors'][0][0]
    assert not inside(nm, t), 'the door is tied to the walled-in patch'
    off, h = navgen._tri_off(2048.0, y0 - 200.0, *(nm['verts'][v] for v in nm['tris'][t][:3]))
    assert off < 40 and abs(h) < 8, (off, h)
    # (every house on the open side of a wide plain: the triangle found however far its centre is)
    big = [(0.0, 0.0, 0.0), (3000.0, 0.0, 0.0), (0.0, 3000.0, 0.0)]
    tri = [[0, 1, 2, -1, -1, -1, navgen.FLAG_FOUND, 0]]
    assert math.hypot(1000 - 40, 1000 - 40) > navgen.DOOR_REACH
    assert navgen.door_triangle(big, tri, (40.0, 40.0, 0.0)) == 0
    assert navgen.door_triangle(big, tri, (40.0, 40.0, 0.0), taken={0}) is None
    assert navgen.door_triangle(big, tri, (40.0, 40.0, 400.0)) is None
    assert navgen.door_triangle(big, tri, (-navgen.DOOR_REACH - 5.0, 40.0, 0.0)) is None
    # (two doors never share a triangle, and each key stays with its own door)
    nm, st = navgen.generate(tris, [door + (7, (2048.0, y0 - 200.0, 0.0)), (2048.0, y1, 0.0, 9, (2048.0, y1 + 90.0, 0.0))],
                             area=(0.0, 0.0, 4096.0), ground=ground)
    assert [d[2] for d in nm['doors']] == [7, 9] and st['door_of'] == [0, 1] and nm['doors'][0][0] != nm['doors'][1][0]
    assert not inside(nm, nm['doors'][0][0]) and not inside(nm, nm['doors'][1][0])


def _board(x0, y0, x1, y1, z):
    """A deck: its top and underside."""
    a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
    return [tuple(q + (h,) for q in t) for h in (z, z - 12.0) for t in ((a, b, c), (a, c, d))]


def test_navmesh_door_on_a_small_deck():
    """A house on stilts over water: the small deck its door opens on gets navmesh however small, and the door is tied
    to it (12 Dec 2026: such decks, 140 grid points of the 150 a patch needed, were left out, so 22 homes had no way
    in); a deck with no door on it is still left out; a narrow gangway with rails joins the deck to the shore."""
    import navgen
    n, size = 33, 4096.0
    # (the lake bed 300 down, the shore at 0 from y = 3072 on)
    ground = [-300.0 if j < 24 else 0.0 for j in range(n) for i in range(n)]
    bed = []
    for i in range(32):
        for j in range(32):
            p = [(a * 128.0, b * 128.0, ground[b * n + a]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            bed += [(p[0], p[1], p[2]), (p[0], p[2], p[3])]
    deck = _board(1856.0, 1856.0, 2240.0, 2176.0, 0.0)
    rail = [[(p[0], p[1], p[2] + 0.0) for p in t] for a, b in (((1856.0, 1856.0), (1856.0, 2176.0)), ((2240.0, 1856.0), (2240.0, 2176.0)))
            for t in _wall(a, b, 70.0)]
    door = (2048.0, 1872.0, 0.0, 7, (2048.0, 1980.0, 0.0))
    kw = dict(area=(0.0, 0.0, size), water=-20.0, ground=ground)
    up = lambda nm: [i for i, t in enumerate(nm['tris']) if all(abs(nm['verts'][v][2]) < 8 for v in t[:3])
                     and max(nm['verts'][v][1] for v in t[:3]) < 2300]
    nm, st = navgen.generate(bed + deck + rail, [], **kw)
    assert not up(nm), 'a small deck with no door stays out'
    nm, st = navgen.generate(bed + deck + rail, [door], **kw)
    assert up(nm) and len(nm['doors']) == 1 and nm['doors'][0][0] in up(nm), ('the deck under the door has no navmesh', nm['doors'], len(up(nm)))
    # (a gangway 112 wide from the deck to the shore, railed both sides)
    way = _board(1992.0, 2176.0, 2104.0, 3120.0, 0.0)
    # (the gangway of planks 24 wide, 8 apart, so whole rows of the 32-unit grid fall between two; one gap of 28 where
    # two sections meet, and none of 100: that's a hole)
    way = [t for k in range(30) for t in _board(1992.0, 2180.0 + k * 32.0 + (20.0 if k == 12 else 0.0), 2104.0,
                                                2204.0 + k * 32.0, 0.0)]
    for x in (1984.0, 2112.0):
        way += _wall((x, 2176.0), (x, 3072.0), 70.0)
    joined = lambda way: _reaches(navgen.generate(bed + deck + rail + way, [door], **kw)[0], 3600)
    assert joined(way), 'the deck isn\'t joined to the shore'
    assert not joined([t for t in way if not 2500 < t[0][1] < 2600]), 'a hole of 100 was bridged'


def _reaches(nm, y):
    """Whether the first door's triangle is joined to one past y."""
    side, seen = {}, {nm['doors'][0][0]}
    for i, t in enumerate(nm['tris']):
        for k in range(3):
            side.setdefault(frozenset((t[k], t[(k + 1) % 3])), []).append(i)
    edge = list(seen)
    while edge:
        t = nm['tris'][edge.pop()]
        for k in range(3):
            for j in side[frozenset((t[k], t[(k + 1) % 3]))]:
                if j not in seen:
                    seen.add(j)
                    edge.append(j)
    return any(max(nm['verts'][v][1] for v in nm['tris'][i][:3]) > y for i in seen)

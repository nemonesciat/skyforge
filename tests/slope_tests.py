"""Tests for sloped paths, ramps and switchbacks (slopeserve.py: POST /api/ground/path, /api/ground/ramp; roadserve's
lay with switchbacks); run.py picks them up with its own. They read the game's files, write only into temporary
folders, and never start the game."""
import math

from road_tests import _server

SLOPE = 0.45            # (a hillside rising north, ~24 degrees: steeper than a road climbs)


def _hill(server, name='Hill Land', size=4):
    """A world of the plugin's own whose ground rises SLOPE a unit northward (0 at y = -8,192)."""
    w = server.new_world({'name': name, 'size': size, 'height': 0, 'water': -30000})['key']
    half = size // 2
    cells = []
    for c in server.world_cells(w, [(x, y) for x in range(-half, half) for y in range(-half, half)], things=False):
        h = [round(SLOPE * (c['y'] * 4096 + r * 128 + 8192), 2) for r in range(33) for _k in range(33)]
        cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
    server.land_edit({'cells': cells, 'label': 'Hill'})
    server.ED.undo.clear()
    return w


def _at(server, w, x, y):
    import roadserve
    roadserve.bind(server)
    return roadserve.Ground(w).at(x, y)


def test_switchback_design_climbs_at_the_grade():
    """A climb steeper than the grade zigzags: legs cutting across the line diagonally at the grade (never steeper),
    turns of the radius asked climbing no more than LANDING, out on alternate sides, from a to b and from a's height
    to b's; on a hillside rising evenly from a to b the road keeps within ~300 of the ground (legs with it, not across
    it); a gentle climb isn't zigzagged; one far too steep for turns of that radius is refused in words."""
    import slopeserve as SL
    a, b = (0.0, -6000.0), (0.0, 4000.0)
    rise = 0.45 * 10000
    d = SL.switchback_design(0.0, rise, a, b, 0.19)
    P, Z = d['points'], d['z']
    assert P[0] == a and P[-1] == b and abs(Z[-1] - rise) < 1e-6, (P[-1], Z[-1])
    on_turn = set()
    for j0, j1, c, r in d['turns']:
        on_turn.update(range(j0 + 1, j1 + 1))
        assert r == SL.HAIRPIN_R
        for k in range(j0 + 1, j1 + 1):
            assert abs(math.dist(P[k], c) - r) < 1, (P[k], c, r)
    for k, (p, q, z0, z1) in enumerate(zip(P, P[1:], Z, Z[1:])):
        run = math.dist(p, q)
        most = SL.LANDING if k + 1 in on_turn else 0.19
        assert run > 0 and abs(z1 - z0) / run <= most + 1e-6, (k, p, q, z0, z1)
    assert len(d['turns']) == d['legs'] - 1 >= 2
    sides = [1 if c[0] > 0 else -1 for _j0, _j1, c, _r in d['turns']]
    assert all(s != t for s, t in zip(sides, sides[1:])), sides     # (out on alternate sides)
    assert max(abs(z - 0.45 * (p[1] - a[1])) for p, z in zip(P, Z)) < 300      # (level turns: ~280 under)
    # (resampled every 64 as roads are: no steeper either)
    pts, zs, turns, L = SL.resample_design(d)
    assert max(abs(zs[i + 1] - zs[i]) / math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) <= 0.19 + 1e-3
    assert len(turns) == len(d['turns']) and L > rise / 0.19
    assert SL.switchback_design(0.0, 700.0, (0.0, 0.0), (0.0, 4000.0), 0.2) is None
    try:
        SL.switchback_design(0.0, 6000.0, (0.0, 0.0), (3000.0, 3000.0), 0.19)
        raise AssertionError('switchbacks up a cliff were made')
    except SL.SlopeError as e:
        assert 'too steep' in str(e), e


class _Mountain:
    """A hillside for the tracer alone: rising north, gently at first, then at 0.6 (31 degrees), with a spur's bulge."""
    size = 4096.0

    def at(self, x, y, new=True):
        if abs(x) > 40000 or abs(y) > 40000:
            return None
        base = 0.1 * (y + 20000) if y < 0 else 2000 + 0.6 * y
        return base + 400.0 * math.exp(-((x - 3000) ** 2) / 2e7)


def test_switchbacks_traced_along_the_ground():
    """Switchbacks traced on a hill as it is (gentle, then steep, a spur on it): the line ends at b at its height,
    climbs no steeper than the grade, keeps within a hairpin's cut of the ground (legs along it), turns at hairpins of
    the radius asked, and heads straight up while the ground is gentle; going down is the way up turned round; a cliff
    is refused in words."""
    import slopeserve as SL
    g = _Mountain()
    a, b = (0.0, -12000.0), (0.0, 9000.0)
    d = SL.trace_switchbacks(g, a, b, 0.19)
    P, Z = d['points'], d['z']
    assert math.dist(P[-1], b) < 1 and abs(Z[-1] - g.at(*b)) < 1, (P[-1], Z[-1], g.at(*b))
    assert max(abs(Z[i + 1] - Z[i]) / math.dist(P[i], P[i + 1]) for i in range(len(P) - 1)) <= 0.19 * 1.25 + 1e-6
    off = sorted(abs(z - g.at(*p)) for p, z in zip(P, Z))
    assert off[int(0.8 * len(off))] < 300 and off[-1] < 2 * 0.6 * SL.HAIRPIN_R + 200, (off[int(0.8 * len(off))], off[-1])
    assert len(d['turns']) >= 1 and all(r == SL.HAIRPIN_R for _f, _l, _c, r in d['turns'])
    gentle = [p for p in P if p[1] < -4000]
    assert max(abs(p[0]) for p in gentle) < 600, 'on the gentle ground the way heads straight on'
    down = SL.trace_switchbacks(g, b, a, 0.19)
    assert down['points'][0] == b and math.dist(down['points'][-1], a) < 1 and down['z'][0] > down['z'][-1]
    assert SL.trace_switchbacks(g, (0.0, -12000.0), (0.0, -9000.0), 0.19) is None       # (gentle: no zigzag)

    class Cliff:
        def at(self, x, y, new=True):
            return None if abs(x) > 3000 or abs(y) > 3000 else 3.0 * y
    try:
        SL.trace_switchbacks(Cliff(), (0.0, -2500.0), (0.0, 2500.0), 0.2)
        raise AssertionError('switchbacks up a cliff were traced')
    except SL.SlopeError as e:
        assert 'Switchbacks' in str(e), e


def test_bench_along_a_hillside_and_a_ramp():
    """A bench along a hillside (POST /api/ground/path): Preview changes nothing; shaped, the ground along the line
    lies at the grade asked, level across, cut into the uphill side and banked up on the downhill side; a face left
    steeper than the game leaves bare gets its cliff rocks, upright, their face to the path; a road piece standing on
    moved ground moves with it and is warned about; one Undo takes it all back. A ramp (POST /api/ground/ramp) is an
    even slope between its two ends' heights. A grade past 0.6 is refused in words."""
    import slopeserve as SL
    server, g = _server()
    SL.bind(server)
    w = _hill(server)
    chunk = __import__('roadserve').piece('RoadChunkS01')
    cell = next(c['cell'] for c in server.world_cells(w, [(0, 0)], things=False))
    k = server.ED.new_key()
    z_chunk = _at(server, w, 300, 200)
    server.ED.apply('A stone', {k: {'base': chunk, 'cell': cell, 'p': [300.0, 200.0, z_chunk, 0, 0, 0], 's': 1.0}})
    server.ED.undo.clear()
    z0 = _at(server, w, -5000, 0)
    body = {'world': w, 'points': [[-5000, 0], [5000, 0]], 'grade': 0.05, 'from_z': z0}
    pre = SL.shape(dict(body, preview=True))
    assert pre['preview'] and not server.ED.undo and pre['walls'] >= 4, pre
    assert abs(pre['to_z'] - (z0 + 0.05 * 10000)) < 2, pre
    got = SL.shape(body)
    assert len(server.ED.undo) == 1 and len(got['keys']) == pre['walls'], got
    for x in range(-4000, 4001, 1000):
        want = z0 + 0.05 * (x + 5000)
        mid = _at(server, w, x, 0)
        assert abs(mid - want) <= 10, (x, mid, want)
        for off in (-300, 300):
            assert abs(_at(server, w, x, off) - mid) <= 16, (x, off)      # (level across)
    assert got['most_cut'] > 150 and got['most_fill'] > 150, got
    # (the uphill side's rocks: upright, their +X (the face) turned south to the path, their foot under the bench,
    # more rows up the cut where it's taller than one)
    rocks = [server.ED.get(k) for k in got['keys']]
    names = {server.GD.edid(server.GD.from_key(r['base'])) for r in rocks}
    assert names <= {'RockCliff03', 'RockCliff06'}, names
    north = [r for r in rocks if r['p'][1] > 0]
    assert north, [r['p'][:3] for r in rocks]
    for r in north:
        assert abs(r['p'][3]) < 1e-9 and abs(r['p'][4]) < 1e-9
        fx, fy = math.cos(r['p'][5]), -math.sin(r['p'][5])           # (+X in the world: rz turns clockwise)
        assert fy < -0.9, (r['p'], fx, fy)
        if r['p'][1] < 1100:                                         # (the row at the path: its foot under it)
            assert r['p'][2] < _at(server, w, r['p'][0], 0) + 10, r['p']
        else:                                                         # (rows up a tall cut: sunk in the face)
            assert r['p'][2] < _at(server, w, r['p'][0], r['p'][1]), r['p']
    # (the stone on moved ground went with it, and was warned about)
    st = server.ED.get(k)
    assert abs(st['p'][2] - _at(server, w, 300, 200)) < 1, (st['p'], _at(server, w, 300, 200))
    assert got['moved'] >= 1 and got.get('roads_moved') and 'warning' in got, got
    server.ED.do_undo()
    assert abs(_at(server, w, 0, 0) - SLOPE * 8192) < 1 and not any(server.ED.get(k) for k in got['keys'])
    # (a ramp: an even slope from 300 to 900 between its ends, eased into the ground either side)
    a, b = [-3000, -6000, 300.0], [3000, -6000, 900.0]
    pre = SL.ramp({'world': w, 'from': a, 'to': b, 'preview': True})
    assert pre['preview'] and not server.ED.undo and pre['walls'] == 0, pre
    r = SL.ramp({'world': w, 'from': a, 'to': b})
    assert len(server.ED.undo) == 1 and 'Ramp' in server.ED.undo[0][0], server.ED.undo[0][0]
    for x, want in ((-2000, 400), (0, 600), (2000, 800)):
        assert abs(_at(server, w, x, -6000) - want) <= 10, (x, _at(server, w, x, -6000))
    try:
        SL.shape({'world': w, 'points': [[0, 0], [1000, 0]], 'grade': 0.8, 'preview': True})
        raise AssertionError('a bench at 0.8 was made')
    except SL.SlopeError as e:
        assert 'grade' in str(e), e


def test_road_switchbacks_up_a_hillside():
    """A road straight up a hillside steeper than it may climb: with switchbacks (the default) it zigzags, every
    piece no steeper than max_grade, nearly level landings paved round each turn, cut into the hill with the game's cliff
    rocks on faces too steep to leave bare, far less cut than going straight up; Lay is one Undo. switchbacks: false
    keeps the old way (straight up, cut and filled to the grade)."""
    import roadserve
    import slopeserve
    server, g = _server()
    slopeserve.bind(server)
    w = _hill(server, 'Switchback Land', 6)
    body = {'world': w, 'points': [[0, -6000], [0, 4000]], 'max_grade': 0.2}
    pre = roadserve.lay(dict(body, preview=True))
    assert pre['switchback_turns'] >= 2 and pre['steepest'] <= 0.2 + 1e-6, pre
    import meshmerge
    gentle = [p for p in pre['plan'] if p['kind'] == 'road' and meshmerge._app(meshmerge.euler_matrix(*p['p'][3:6]), (0, 1, 0))[2] <= 0.06]
    assert len(gentle) >= 3 * pre['switchback_turns'], len(gentle)        # (each turn a pad of nearly level straights)
    ends = [p for p in pre['plan'] if p['edid'] == 'RoadStraight01End']
    assert len(ends) == 2, len(ends)
    assert pre['walls'] >= 4 and {p['edid'] for p in pre['plan'] if p['kind'] == 'wall'} <= {'RockCliff03', 'RockCliff06'}
    xs = [p[0] for p in pre['line']]
    assert max(xs) > 1000 and min(xs) < -1000, (min(xs), max(xs))           # (zigzagging both ways)
    straight = roadserve.lay(dict(body, preview=True, switchbacks=False))
    assert straight['switchback_turns'] == 0 and straight['most_cut'] + straight['most_fill'] > 2 * (
        pre['most_cut'] + pre['most_fill']), (straight['most_cut'], straight['most_fill'], pre['most_cut'], pre['most_fill'])
    got = roadserve.lay(body)
    assert len(server.ED.undo) == 1 and len(got['keys']) == len(pre['plan']), got
    rocks = [server.ED.get(k) for k in got['keys'] if server.ED.get(k)['base'] in {p['base'] for p in pre['plan'] if p['kind'] == 'wall'}]
    assert rocks and all(0.8 <= r['s'] <= 1.2 for r in rocks), [r['s'] for r in rocks]

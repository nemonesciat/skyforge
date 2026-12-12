"""Tests for roads along a line (roadserve.py, POST /api/road); run.py picks them up with its own. They read the game's
files, write only into temporary folders, and never start the game."""
import math
import os
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

TAMRIEL = 'Skyrim.esm:00003C'
# (west of Riverwood, over the hill to the river's bank: measured dry ground, 1,950 falling to 1,100)
RIVERWOOD_LINE = [[2000, -49000], [9000, -47500]]


def _server():
    import edits
    import home
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'RoadTest.esp'
    return server, g


def _ground(server, world, x, y):
    import navgame
    cs = server.GD.CELL_SIZE
    cx, cy = int(math.floor(x / cs)), int(math.floor(y / cs))
    c = server.world_cells(world, [(cx, cy)], things=False)[0]
    return navgame.ground_at(c['land']['h'], cx * cs, cy * cs, x, y, cs)


def test_road_turns_lay_pieces_along_the_line():
    """A road piece runs along its own +Y: road_turn's rotation, put through the game's own (euler_matrix), sends +Y
    along the heading and up the pitch, keeps +X level across; a boardwalk's +X runs along it, level."""
    import meshmerge
    import roadserve
    for hx, hy, pitch in ((1, 0, 0.0), (0, 1, 0.15), (0.6, -0.8, -0.2), (-0.70710678, -0.70710678, 0.1)):
        rot = roadserve.road_turn(hx, hy, pitch)
        R = meshmerge.euler_matrix(*rot)
        f = meshmerge._app(R, (0, 1, 0))
        n = math.sqrt(1 + pitch * pitch)
        assert all(abs(a - b) < 1e-6 for a, b in zip(f, (hx / n, hy / n, pitch / n))), (hx, hy, pitch, f)
        r = meshmerge._app(R, (1, 0, 0))
        assert abs(r[2]) < 1e-6 and r[0] * hy - r[1] * hx > 0.99, r          # (level, to the right of the heading)
        assert meshmerge._app(R, (0, 0, 1))[2] > 0.9
        w = meshmerge.euler_matrix(*roadserve.walk_turn(hx, hy))
        along = meshmerge._app(w, (1, 0, 0))
        assert abs(along[0] - hx) < 1e-6 and abs(along[1] - hy) < 1e-6 and abs(along[2]) < 1e-9
    # (east is rz 90 degrees: the game turns clockwise seen from above)
    assert abs(roadserve.road_turn(1, 0, 0)[2] - math.pi / 2) < 1e-6


def test_road_outside_riverwood_bedded_as_the_game():
    """West of Riverwood over a hill: Preview changes nothing; Lay is one Undo of the game's road pieces, each the next
    straight ~741 on and turned at most ~25 degrees from it (as the game's), its origin SUNK over the land now under
    it, no piece's top more than 32 over the land (the sides don't show), plants under the stone taken up, the ground
    on the line no steeper than asked. Undo takes it all back."""
    import roadserve
    server, g = _server()
    body = {'world': TAMRIEL, 'points': RIVERWOOD_LINE}
    before = {(x, y): _ground(server, TAMRIEL, x, y) for x, y in ((4000, -49800), (6000, -49000))}
    pre = roadserve.lay(dict(body, preview=True))
    assert pre['preview'] and not server.ED.undo and len(pre['plan']) >= 8, pre
    assert {p['edid'] for p in pre['plan']} <= {'RoadStraight01', 'RoadStraightLong01', 'RoadStraightLong02', 'RoadStraight01End'}
    assert sum(p['edid'] == 'RoadStraight01End' for p in pre['plan']) == 2
    assert pre['look'] == 'stone' and pre['steepest'] <= 0.2 + 1e-6 and not pre['wet'], pre
    assert pre['sharpest_turn'] <= 25, pre['sharpest_turn']
    got = roadserve.lay(body)
    assert len(server.ED.undo) == 1 and len(got['keys']) == len(pre['plan']), got
    assert got['sides_showing'] <= max(1, got['pieces'] // 5), got
    roads = [server.ED.get(k) for k in got['keys']]
    straights = [r for r in roads if r['base'] == roadserve.piece('RoadStraight01')]
    for a, b in zip(straights, straights[1:-1]):
        d = math.hypot(b['p'][0] - a['p'][0], b['p'][1] - a['p'][1])
        assert 600 <= d <= 1100, d
        turn = abs((b['p'][5] - a['p'][5] + math.pi) % (2 * math.pi) - math.pi)
        assert math.degrees(turn) <= 25, math.degrees(turn)
    over = []
    for r in roads:
        x, y, z = r['p'][:3]
        assert r['cell'] and not r['cell'].startswith('+'), r
        under = _ground(server, TAMRIEL, x, y)
        if r['base'] == roadserve.piece('RoadStraight01'):
            over.append(z - under)
            # (never through the stone: where pieces overlap the land may rise to the higher one's plane)
            assert z + roadserve.TOP - under >= roadserve.LEEWAY - 4, (z, under)
    over.sort()
    assert 6 <= over[len(over) // 2] <= 20, over                        # (the game's median: 12.5)
    # (plants under the stone taken up: game references removed, in the same Undo)
    removed = [k for k, st in server.ED.refs.items() if st and st.get('removed')]
    assert len(removed) == got['cleared'], (len(removed), got['cleared'])
    server.ED.do_undo()
    assert not server.ED.new and not any(st.get('removed') for st in server.ED.refs.values() if st)
    for (x, y), z in before.items():
        assert abs(_ground(server, TAMRIEL, x, y) - z) < 0.5


def test_road_in_an_own_world_with_water():
    """In a worldspace of the plugin's own: flat ground takes the road without a change to it (each piece's origin
    SUNK over it); a shallow channel is crossed on level boardwalks ~64 over the water; a deep one is refused along the
    line as given and gone round when the ground is followed; a path paints the dirt path texture."""
    import roadserve
    server, g = _server()
    w = server.new_world({'name': 'Road Land', 'size': 4, 'height': 0, 'water': -200})['key']
    flat = roadserve.lay({'world': w, 'points': [[-6000, -6000], [6000, -6000]], 'follow': False, 'verge': False})
    assert flat['cells'] == 0 and flat['pieces'] >= 6 and flat['sides_showing'] == 0, flat
    for k in flat['keys']:
        st = server.ED.get(k)
        assert st['cell'].startswith(w + '|') and abs(st['p'][2] - roadserve.SUNK) < 0.01, st
    # (a channel across the north: 100 deep under the water's -200 from y -4,000 up, x -1,600..1,600)

    def dig(depth):
        cells = []
        for c in server.world_cells(w, [(x, y) for x in range(-2, 2) for y in range(-2, 2)], things=False):
            h = list(c['land']['h'])
            for r in range(33):
                for k in range(33):
                    x, y = c['x'] * 4096 + k * 128, c['y'] * 4096 + r * 128
                    if abs(x) <= 1600 and y >= -4000:
                        h[r * 33 + k] = -200.0 - depth
            if h != c['land']['h']:
                cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
        server.land_edit({'cells': cells, 'label': 'Dig'})
    dig(100)
    wet = roadserve.lay({'world': w, 'points': [[-6000, 2000], [6000, 2000]], 'follow': False})
    walks = [server.ED.get(k) for k in wet['keys'] if server.ED.get(k)['base'] == roadserve.piece('WalkwayFull03')]
    assert wet['boardwalks'] == len(walks) >= 1 and wet['wet'], wet
    for st in walks:
        assert abs(st['p'][3]) < 1e-9 and abs(st['p'][4]) < 1e-9              # (level, as the game's)
        deck = st['p'][2] + 6
        assert deck >= -200 + roadserve.DECK_WATER - 1, st['p']                # (over the water; on a bank, over it)
        if abs(st['p'][0]) < 800:
            assert abs(deck - (-200 + roadserve.DECK_WATER)) < 1, st['p']
    server.ED.do_undo()
    server.ED.do_undo()
    dig(400)
    try:
        roadserve.lay({'world': w, 'points': [[-6000, 2000], [6000, 2000]], 'follow': False, 'preview': True})
        raise AssertionError('a road through water 400 deep was laid')
    except roadserve.RoadError as e:
        assert 'deep' in str(e), e
    round_ = roadserve.lay({'world': w, 'points': [[-6000, 2000], [6000, 2000]], 'preview': True})
    assert not round_['wet'] and min(p[1] for p in round_['line']) < -4000, round_['line']     # (round the south end)
    # (a path given point by point keeps its line, a hairpin too: it has no pieces to turn)
    pin = roadserve.lay({'world': w, 'points': [[-4000, -7000], [-1000, -7000], [-700, -6800], [-1000, -6600],
                                                [-4000, -6600]], 'kind': 'path', 'follow': False, 'preview': True})
    assert max(p[0] for p in pin['line']) > -1100, pin['line']
    path = roadserve.lay({'world': w, 'points': [[-6000, -6500], [6000, -6500]], 'kind': 'path', 'follow': False})
    assert path['pieces'] == 0 and path['chunks'] >= 5 and path['cells'] >= 1, path
    tex = roadserve.PATH_TEX['']
    keys = {server.GD.edid(server.GD.from_key(l['key'])).lower() for k, st in server.ED.land.items() if st
            for q in st['q'] for l in q['layers']} | {server.GD.edid(server.GD.from_key(q['bkey'])).lower()
                                                     for st in server.ED.land.values() if st for q in st['q'] if q.get('bkey')}
    assert tex[0] in keys, keys


def test_road_with_a_plugins_own_road_set():
    """look names a road set of the plugin's own by its editor IDs' start (MyMod_Data's MyMod_RoadMud...): its
    straight, long and end pieces are laid, new records not yet saved included; kit names pieces one by one; a look
    with no such pieces is refused in words."""
    import roadserve
    server, g = _server()
    w = server.new_world({'name': 'Kit Land', 'size': 4, 'height': 0, 'water': -200})['key']
    made = {}
    for name in ('RoadStraight01', 'RoadStraightLong01', 'RoadStraight01End'):
        got = server.record_new({'from': roadserve.piece(name), 'set': {'EDID': 'TST_' + name.replace('Road', 'RoadMud')}})
        made[name] = got.get('key') or got.get('id')
    assert all(made.values()), made
    r = roadserve.lay({'world': w, 'points': [[-6000, -6000], [6000, -6000]], 'follow': False, 'look': 'TST_RoadMud'})
    bases = {server.ED.get(k)['base'] for k in r['keys']}
    assert bases <= set(made.values()) and made['RoadStraight01End'] in bases, (bases, made)
    assert r['look'] == 'TST_RoadMud'
    try:
        roadserve.lay({'world': w, 'points': [[-6000, 0], [6000, 0]], 'look': 'NoSuchRoad', 'preview': True})
        raise AssertionError('a look with no pieces was laid')
    except roadserve.RoadError as e:
        assert 'NoSuchRoadStraight01' in str(e), e
    k = roadserve.lay({'world': w, 'points': [[-6000, 2000], [6000, 2000]], 'follow': False, 'preview': True,
                       'kit': {'straight': made['RoadStraight01'], 'long': []}})
    assert {p['base'] for p in k['plan'] if p['kind'] == 'road'} == {made['RoadStraight01']}, k['plan']


def test_float_chain_follows_a_bending_line():
    """A floating kit's pieces chained along a line that bends both ways: each one's entry is the last one's exit,
    their middles stay near the line, and the bends are used where it bends."""
    import roadserve
    line = []
    for k in range(200):                            # (an S, right then left: ~9 degrees a piece at its sharpest)
        t = k / 199.0
        line.append((math.sin(t * 2 * math.pi) * 1200.0, t * 9000.0))
    line, _L = roadserve.resample(line)
    kit = roadserve.float_kit([{'key': 'S', 'length': 256}, {'key': 'S2', 'length': 128},
                               {'key': 'R10', 'length': 256, 'turn': 10}, {'key': 'L10', 'length': 256, 'turn': -10},
                               {'key': 'R5', 'length': 256, 'turn': 5}, {'key': 'L5', 'length': 256, 'turn': -5}])
    chain = roadserve.float_chain(line, kit, 0, len(line) - 1)
    assert len(chain) >= 40, len(chain)
    for (_p, _e, _m, ex), (_q, en, _n, _x) in zip(chain, chain[1:]):
        assert math.hypot(ex[0] - en[0], ex[1] - en[1]) < 1e-6 and abs(ex[2] - en[2]) < 1e-9
    far = max(min(math.hypot(m[0] - x, m[1] - y) for x, y in line) for _p, _e, m, _x in chain)
    assert far < 60, far
    used = {p['key'] for p, *_ in chain}
    assert {'R10', 'L10'} & used and ('R5' in used or 'L5' in used), used
    last = chain[-1][3]
    assert math.hypot(last[0] - line[-1][0], last[1] - line[-1][1]) < 200, (last, line[-1])


def test_road_floats_across_deep_water():
    """A road with a kit that floats crosses water too deep for boardwalks: the floating pieces ride on the water's level
    (within float_bob), rolled and pitched no more than float_roll, a ramp where each end meets the land, no boardwalks;
    the same line without it is refused as too deep."""
    import roadserve
    server, g = _server()
    w = server.new_world({'name': 'Float Land', 'size': 4, 'height': 0, 'water': -200})['key']
    cells = []
    for c in server.world_cells(w, [(x, y) for x in range(-2, 2) for y in range(-2, 2)], things=False):
        h = list(c['land']['h'])
        for r in range(33):
            for k in range(33):
                x = c['x'] * 4096 + k * 128
                if abs(x) <= 2400:
                    h[r * 33 + k] = -600.0                 # (a channel 400 deep, north to south)
        cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
    server.land_edit({'cells': cells, 'label': 'Dig'})
    made = {}
    for name in ('Straight', 'BendR10', 'BendL10', 'Ramp'):
        got = server.record_new({'from': roadserve.piece('RoadStraight01'), 'set': {'EDID': 'TST_Float' + name}})
        made[name] = got.get('key') or got.get('id')
    kit = {'float': [{'key': made['Straight'], 'length': 256}, {'key': made['BendR10'], 'length': 256, 'turn': 10},
                     {'key': made['BendL10'], 'length': 256, 'turn': -10}],
           'float_end': {'key': made['Ramp'], 'length': 256}}
    pts = [[-6000, 1000], [0, 1700], [6000, 1000]]
    try:
        roadserve.lay({'world': w, 'points': pts, 'follow': False, 'preview': True})
        raise AssertionError('a road through water 400 deep was laid without a floating kit')
    except roadserve.RoadError as e:
        assert 'kit.float' in str(e), e
    r = roadserve.lay({'world': w, 'points': pts, 'follow': False, 'kit': kit, 'float_roll': 2.0, 'float_bob': 1.0})
    assert r['floating'] >= 15 and r['boardwalks'] == 0 and r['wet'], r
    states = [server.ED.get(k) for k in r['keys']]
    floats = [st for st in states if st['base'] in (made['Straight'], made['BendR10'], made['BendL10'])]
    ramps = [st for st in states if st['base'] == made['Ramp']]
    assert len(floats) + len(ramps) == r['floating'] and len(ramps) == 2, (len(floats), len(ramps))
    assert {made['BendR10'], made['BendL10']} & {st['base'] for st in floats}
    for st in floats:
        if abs(st['p'][0]) < 2200:                             # (over the channel: on the water; on its banks, the land)
            assert abs(st['p'][2] - (-200.0)) <= 1.0 + 1e-6, st['p']
        assert abs(st['p'][3]) <= math.radians(2.0) + 0.01 and abs(st['p'][4]) <= math.radians(2.0) + 0.01, st['p']
        assert abs(st['p'][0]) < 2600, st['p']                 # (only over the channel)
    tilts = {round(st['p'][3], 4) for st in floats}
    assert len(tilts) > 3, tilts                               # (each its own roll: a line that floats)
    assert all(st['p'][0] < -2200 or st['p'][0] > 2200 for st in ramps), [st['p'] for st in ramps]
    # (a set named by its editor IDs' start: turns from the names, lengths from the bounds, the ramp found)
    import roadserve as rs
    got, ramp = rs.float_set('TST_Float')
    turns = sorted(round(math.degrees(p['turn'])) for p in got)
    assert turns == [-10, 0, 10] and ramp and ramp['key'] == made['Ramp'], (turns, ramp)
    assert all(p['length'] % 32 == 0 and p['length'] >= 512 for p in got), got     # (RoadStraight01's bounds)
    pre = roadserve.lay({'world': w, 'points': pts, 'follow': False, 'kit': {'float': 'TST_Float'}, 'preview': True})
    kinds = {p['kind'] for p in pre['plan']}
    assert {'float', 'float_end'} <= kinds and pre['floating'] >= 5, (kinds, pre['floating'])


def test_road_ends_stand_on_their_own_straights():
    """Each end piece lies on the straight it ends, turned out of the road and at that straight's height: the far one
    too (it stood on the near end's piece, turned back, its height carried the road's whole length: ~2,900 off on a
    13-cell road up a hill in a height-map world, 6 Dec 2026)."""
    import random
    import roadserve as R
    line, _L = R.resample([(0.0, 0.0), (20000.0, 0.0)])
    prof = [(0.1 * x, 0.1 * x, 0.0, None) for x, _y in line]          # (a steady climb east, 2,000 over the road)
    K = {'straight': 'S', 'long': [], 'end': 'E', 'walk': None, 'chunks': []}
    out = R.lay_dry(line, prof, 0, len(line) - 1, K, random.Random(1), (True, True))
    ends = [p for p in out if p['kind'] == 'end']
    assert len(ends) == 2
    near = min(ends, key=lambda p: p['p'][0])
    far = max(ends, key=lambda p: p['p'][0])
    assert near['h'][0] < -0.99 and far['h'][0] > 0.99, (near['h'], far['h'])     # (each turned out of the road)
    for e in (near, far):
        want = 0.1 * e['p'][0] + R.SUNK
        assert abs(e['p'][2] - want) < 40, (e['p'], want)


class _Province:
    """A made-up province's ground for the router alone (no server): land at 200 over a sea at 0, `deep` saying where
    water 1,000 deep cuts it."""
    size = 4096.0

    def __init__(self, deep, half=60 * 4096.0, rise=None):
        self.deep, self.half, self.new, self.asked, self.rise = deep, half, {}, 0, rise

    def load(self, xys, things=False):
        pass

    def at(self, x, y, new=True):
        self.asked += 1
        if abs(x) > self.half or abs(y) > self.half:
            return None
        if self.deep(x, y):
            return -1000.0
        return 200.0 + (self.rise(x, y) if self.rise else 150.0 * math.sin(x / 9000.0) * math.cos(y / 7000.0))

    def water(self, x, y):
        return 0.0

    def placeable(self, x, y):
        return abs(x) <= self.half and abs(y) <= self.half


def test_road_way_across_a_province():
    """Towns 30 to 45 cells apart (a height-map world's): the way is found (coarse first, then fine near it), round an inlet
    that reaches past the box first searched, and never over a channel narrower than the coarse grid's step."""
    import roadserve as R
    # (an inlet 1,000 deep from the west to x = 60,000 along y = 0: the way goes round its end, ~15 cells east)
    inlet = lambda x, y: abs(y) < 1500 and x < 60000
    g = _Province(inlet)
    a, b = (0.0, 60000.0), (0.0, -60000.0)
    way = R.find_way(g, a, b, R.WADE, R.GRADE)
    assert way[0] == a and way[-1] == b
    assert max(x for x, y in way) > 60000, 'the way must go round the inlet\'s end'
    line, length = R.resample(way)
    assert not any(inlet(x, y) for x, y in line), 'the way crosses the inlet'
    assert length < 2.0 * 120000 + 2 * 62000, length
    # (45 cells apart over open ground: found, and about as long as the crow flies)
    g = _Province(lambda x, y: False)
    a, b = (-90000.0, -90000.0), (100000.0, 60000.0)
    way = R.find_way(g, a, b, R.WADE, R.GRADE)
    _line, length = R.resample(way)
    assert length < 1.15 * math.dist(a, b), (length, math.dist(a, b))
    # (a channel 600 wide from edge to edge: the coarse grid's 1,024 steps don't jump it)
    g = _Province(lambda x, y: abs(y - 3000) < 300)
    try:
        R.find_way(g, (0.0, 60000.0), (0.0, -60000.0), R.WADE, R.GRADE)
        raise AssertionError('a way was found over a channel 1,000 deep')
    except R.RoadError as e:
        assert 'no way' in str(e), e
    # (too far for one go: refused in words)
    g = _Province(lambda x, y: False, half=200 * 4096.0)
    try:
        R.find_way(g, (-700000.0, -700000.0), (700000.0, 700000.0), R.WADE, R.GRADE)
        raise AssertionError('a way over 340 x 340 cells was searched')
    except R.RoadError as e:
        assert 'too far apart' in str(e), e


def test_road_goes_round_a_ridge():
    """A ridge 6,000 high, its slopes gentle (1 in 10), ending 16,000 east of two points 120,000 apart across it: the
    way goes round its end, not over it. Before, a slope under max_grade cost almost nothing and the search kept within
    8,192 of the points, so a height-map world's roads climbed 12,000 over its hills between towns at sea level."""
    import roadserve as R
    ridge = lambda x, y: 6000.0 * max(0.0, 1 - abs(y) / 60000.0) if x < 16000 else 0.0
    g = _Province(lambda x, y: False, rise=ridge)
    way = R.find_way(g, (0.0, 60000.0), (0.0, -60000.0), R.WADE, R.GRADE)
    line, _length = R.resample(way)
    assert max(g.at(x, y) for x, y in line) < 1000, max(g.at(x, y) for x, y in line)


def test_chain_lays_short_pieces_along_the_ground():
    """A chained kit (short pieces end to end, as a log or stone causeway: 256 and 512 long) along a bending line up a
    slope: pieces touch end to end, stay on the line, climb with the ground, the long one where the line runs
    straight, an end piece at each end turned out of the road (or into it with flip)."""
    import random
    import roadserve as R
    line = []
    for k in range(240):                            # (straight for a third, then a gentle S)
        t = k / 239.0
        line.append((0.0 if t < 0.33 else math.sin((t - 0.33) / 0.67 * 2 * math.pi) * 900.0, t * 12000.0))
    line, _L = R.resample(line)
    prof = [(0.05 * y, 0.05 * y, 0.0, None) for _x, y in line]         # (a steady climb north)
    K = {'chain': R.chain_kit([{'key': 'A', 'length': 256, 'half_width': 128}, {'key': 'B', 'length': 256},
                               {'key': 'LONG', 'length': 512}]),
         'chain_end': R.chain_kit([{'key': 'E', 'length': 256}])[0]}
    out = R.lay_chain(None, line, prof, 0, len(line) - 1, K, random.Random(3), (True, True))
    body = [p for p in out if p['kind'] == 'chain']
    ends = [p for p in out if p['kind'] == 'chain_end']
    assert len(body) >= 25 and len(ends) == 2, (len(body), len(ends))
    assert {'A', 'B', 'LONG'} <= {p['base'] for p in body}, {p['base'] for p in body}
    assert any(p['base'] == 'LONG' for p in body if p['p'][1] < 3500)          # (the straight third)
    for a, b in zip(body, body[1:]):
        ea = (a['p'][0] + a['h'][0] * a['len'] / 2, a['p'][1] + a['h'][1] * a['len'] / 2)
        sb = (b['p'][0] - b['h'][0] * b['len'] / 2, b['p'][1] - b['h'][1] * b['len'] / 2)
        assert math.hypot(ea[0] - sb[0], ea[1] - sb[1]) < 24 or b is body[-1], (a['p'], b['p'])
    far = max(min(math.hypot(p['p'][0] - x, p['p'][1] - y) for x, y in line) for p in body)
    assert far < 40, far
    for p in body:
        assert abs(p['bed'] - 0.05 * p['p'][1]) < 6 and abs(p['pitch'] - 0.05) < 0.01, (p['p'], p['pitch'])
    south, north = min(ends, key=lambda p: p['p'][1]), max(ends, key=lambda p: p['p'][1])
    assert south['h'][1] < -0.9 and south['p'][1] < 0 and north['p'][1] > line[-1][1], (south['h'], north['p'])
    K['chain_end'] = R.chain_kit([{'key': 'STEPS', 'length': 256, 'flip': True}])[0]
    out = R.lay_chain(None, line, prof, 0, len(line) - 1, K, random.Random(3), (True, False))
    steps = [p for p in out if p['kind'] == 'chain_end']
    assert len(steps) == 1 and steps[0]['h'][1] > 0.9, steps                  # (facing in: steps up onto it)


def test_road_of_chained_pieces_in_a_world():
    """lay_road with kit.chain alone (no road set of the game's shape): pieces end to end over dry ground, the ground
    bedded under each, a set named by its editor IDs' start (sizes from the bounds, ...End its end), and a floating
    stretch over a channel between two chained ones."""
    import roadserve
    server, g = _server()
    w = server.new_world({'name': 'Chain Land', 'size': 4, 'height': 0, 'water': -200})['key']
    cells = []
    for c in server.world_cells(w, [(x, y) for x in range(-2, 2) for y in range(-2, 2)], things=False):
        h = list(c['land']['h'])
        for r in range(33):
            for k in range(33):
                x = c['x'] * 4096 + k * 128
                y = c['y'] * 4096 + r * 128
                h[r * 33 + k] = -600.0 if abs(x) <= 1200 else 40.0 + 30.0 * math.sin(y / 700.0) + 0.02 * abs(x)
        cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
    server.land_edit({'cells': cells, 'label': 'Shape'})
    made = {}
    for name in ('256', '256b', 'Long', 'End01', 'Float'):
        got = server.record_new({'from': roadserve.piece('RoadChunkS01'), 'set': {'EDID': 'TST_Logs' + name if name != 'Float' else 'TST_RaftStraight01'}})
        made[name] = got.get('key') or got.get('id')
    pts = [[-6500, 600], [0, 900], [6500, 600]]
    r = roadserve.lay({'world': w, 'points': pts, 'follow': False, 'look': 'TST_Logs',
                       'kit': {'chain': 'TST_Logs', 'float': [{'key': made['Float'], 'length': 256}]}})
    assert r['chained'] >= 20 and r['floating'] >= 5 and r['pieces'] == 0 and r['boardwalks'] == 0, r
    states = [server.ED.get(k) for k in r['keys']]
    logs = [st for st in states if st['base'] in (made['256'], made['256b'], made['Long'])]
    ends = [st for st in states if st['base'] == made['End01']]
    assert len(ends) == 2 and logs, (len(ends), len(logs))
    assert all(abs(st['p'][0]) > 1000 for st in logs), [st['p'] for st in logs if abs(st['p'][0]) <= 1000]
    for st in logs:                                             # (each on the ground as bedded under it)
        slope = math.hypot(math.sin(st['p'][3]), math.sin(st['p'][4]))       # (a land point's step on a ramp)
        assert abs(st['p'][2] - _ground(server, w, st['p'][0], st['p'][1])) < 12 + 128 * slope, st['p']
    try:
        roadserve.lay({'world': w, 'points': pts, 'follow': False, 'look': 'TST_Nothing', 'preview': True,
                       'kit': {'float': [{'key': made['Float'], 'length': 256}]}})
        raise AssertionError('a look with no pieces was laid')
    except roadserve.RoadError as e:
        assert 'TST_Nothing' in str(e), e


def test_road_verges_painted_unevenly():
    """A road paints the ground beside it as the game's are (measured over Tamriel): its dirt full under the road,
    fading out unevenly past its sides (the edge in and out along the road, not a ruled line), gravel in patches, the
    ground further out its own; verge: false paints nothing."""
    import landgen
    import roadserve
    server, g = _server()
    w = server.new_world({'name': 'Verge Land', 'size': 4, 'height': 200, 'water': -2000})['key']
    lt = {(g.edid(f) or '').lower(): g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'LTEX'}
    dirt, gravel = lt['ldirt02'], lt['lrocks01norocks']
    pts = [[-5000, 256], [5000, 256]]          # (on a row of land points)
    pre = roadserve.lay({'world': w, 'points': pts, 'follow': False, 'verge': False, 'preview': True})
    r = roadserve.lay({'world': w, 'points': pts, 'follow': False})
    assert r['pieces'] >= 8 and r['cells'] > pre['cells'] - 1, (r['cells'], pre['cells'])

    def shown(key, x, y):
        cs = 4096
        gx, gy = int(round(x / 128)), int(round(y / 128))
        cx, cy = gx // 32, gy // 32
        c = server.world_cells(w, [(cx, cy)], things=False)[0]
        k, rr = gx - cx * 32, gy - cy * 32
        q = (1 if k >= 16 else 0) + (2 if rr >= 16 else 0)
        fr = landgen.quarter_fractions(c['land']['q'][q])
        return (fr.get(key) or [0.0] * 289)[(rr - (q >> 1) * 16) * 17 + (k - (q & 1) * 16)]
    xs = [x for x in range(-3840, 3841, 128)]
    under = [shown(dirt, x, 256) for x in xs]
    assert min(under) > 0.95, [round(v, 2) for v in under]
    for off in (128, 256):                                     # (inside the core, ~300, on both sides)
        assert min(shown(dirt, x, 256 + off * s) for x in xs[::3] for s in (-1, 1)) > 0.95
    edge = [shown(dirt, x, 256 + 512) for x in xs]             # (the verge: uneven along the road)
    assert max(edge) - min(edge) > 0.4 and 0.05 < sum(edge) / len(edge) < 0.9, (min(edge), max(edge))
    assert max(shown(dirt, x, 256 + 1024) for x in xs) < 0.05
    assert max(shown(gravel, x, 256 + s * 512) for x in xs for s in (-1, 1)) > 0.2         # (gravel patches)
    assert sum(shown(gravel, x, 256 + 512) > 0.1 for x in xs) < len(xs) * 0.8              # (not a band)


def _stage_to(out):
    """Imported files staged in out (and put back by the caller): (assets.STAGE, assets.MADE) as they were."""
    import assets
    keep = (assets.STAGE, assets.MADE)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    return keep


def test_road_of_stones_in_a_world():
    """kind stones: Preview counts the stones and makes nothing; Lay is one Undo of a Static a cell (its mesh and far
    versions staged with the plugin, Has distant LOD set) placed at the cell's middle, its stones on the ground (the
    tops within a few units of it), their texture places small (the game keeps them as half floats), the ground under
    them painted with dirt. Undo takes the records, the placements and the paint back."""
    import shutil
    import assets
    import landgen
    import nif
    import roadserve
    server, g = _server()
    out = tempfile.mkdtemp(prefix='skyforge-stones-')
    keep = _stage_to(out)
    try:
        w = server.new_world({'name': 'Stone Land', 'size': 4, 'height': 200, 'water': -2000})['key']
        body = {'world': w, 'points': [[-5000, 256], [5000, 256]], 'follow': False, 'kind': 'stones'}
        n0 = len(server.ED.undo)
        pre = roadserve.lay(dict(body, preview=True))
        assert pre['preview'] and len(server.ED.undo) == n0 and pre['stones'] > 1500 and pre['stone_meshes'] >= 3, pre
        assert pre['pieces'] == 0 and not pre['plan'], pre
        got = roadserve.lay(body)
        assert len(server.ED.undo) == n0 + 1, len(server.ED.undo)
        recs = got['stone_records']
        assert len(recs) == pre['stone_meshes'] and len(got['keys']) == len(recs), got
        for rk in recs:
            e = server.ED.records['%' + rk]
            assert e['_type'] == 'STAT' and e['MNAM.4'] and e['MNAM.16'] and int(e['_rflags']) & 0x8000, e
            model = e['MODL']['path'] if isinstance(e['MODL'], dict) else e['MODL']
            data = assets.staged('meshes\\' + model)
            assert data, model
            assert all(assets.staged('meshes\\' + e['MNAM.%d' % lv]) for lv in (4, 8, 16))
            ref = next(server.ED.get(k) for k in got['keys'] if server.ED.get(k)['base'] == rk)
            o = ref['p']
            tops, uv = [], 0.0
            for sh in nif.mesh_from_nif(data):
                P = sh['p']
                for i in range(0, len(P), 3):
                    tops.append(P[i + 2] + o[2])
                uv = max([uv] + [abs(v) for v in sh['uv']])
            hi = sorted(tops)[-len(tops) // 10]
            assert 195 <= hi <= 206, hi                  # (the stone tops a few units over the ground at 200)
            assert uv < 2.0, uv
            assert abs(o[0] % 4096 - 2048) < 1 and abs(o[1] % 4096 - 2048) < 1, o
        # (dirt painted under the middle of the road)
        lt = {(g.edid(f) or '').lower(): g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'LTEX'}
        c = server.world_cells(w, [(0, 0)], things=False)[0]
        fr = landgen.quarter_fractions(c['land']['q'][0])
        assert max((fr.get(lt['ldirt02']) or [0.0])[34:51]) > 0.9, 'no dirt under the stones'
        server.ED.do_undo()
        assert not any(('%' + rk) in server.ED.records for rk in recs)
    finally:
        assets.STAGE, assets.MADE = keep
        shutil.rmtree(out, ignore_errors=True)


def test_road_of_stones_up_a_cliff():
    """A road of stones straight up a cliff too steep to find a way over at the grade is no longer refused: it
    switchbacks (Black Marsh, 11 Dec 2026: refused before switchbacks were tried), its ground a narrow shelf (faces
    steep, rock on them) rather than the face laid back to 32 degrees."""
    import shutil
    import roadserve
    import slopeserve
    server, g = _server()
    slopeserve.bind(server)
    out = tempfile.mkdtemp(prefix='skyforge-stones-')
    keep = _stage_to(out)
    try:
        w = server.new_world({'name': 'Cliff Land', 'size': 6, 'height': 0, 'water': -30000})['key']
        cells = []
        for c in server.world_cells(w, [(x, y) for x in range(-3, 3) for y in range(-3, 3)], things=False):
            # (flat to y = -1,024, a 63-degree face 1,800 high, flat again over it)
            h = [round(min(1800.0, max(0.0, (c['y'] * 4096 + r * 128 + 1024) * 2.0)), 2) for r in range(33) for _k in range(33)]
            cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
        server.land_edit({'cells': cells, 'label': 'Cliff'})
        server.ED.undo.clear()
        body = {'world': w, 'points': [[0, -2200], [0, 1400]], 'kind': 'stones', 'max_grade': 0.4}
        pre = roadserve.lay(dict(body, preview=True))
        assert pre['switchback_turns'] >= 1 and pre['stones'] > 500, pre
        assert pre['steepest'] <= 0.4 * 1.05, pre['steepest']
        assert pre['walls'] >= 1, pre                        # (rock on the shelf's faces)
        # (its bed is wider than a path's, yet less ground moves: the faces stay steep instead of laid back)
        was = {c['cell']: c['land']['h'] for c in cells}

        def moved(kind):
            _r, changes, _p = roadserve.plan(dict(body, kind=kind, preview=True))
            return sum(abs(a - b) > 1 for k, v in changes.items() if k.startswith('#') for a, b in zip(v['h'], was[k[1:]]))
        assert moved('stones') < moved('path'), (moved('stones'), moved('path'))
    finally:
        import assets
        assets.STAGE, assets.MADE = keep
        shutil.rmtree(out, ignore_errors=True)


def test_stones_lie_flat_over_a_step_and_a_slope():
    # Black Marsh, 11 Dec 2026: stones took the ground's height at every corner and stood up as slabs 470-2,100 tall
    # where they straddled a step. Over a step none stands taller than 45; up a 30 degree slope the road keeps its stones,
    # smaller ones that follow it, not a bare patch.
    import stoneroad
    np = stoneroad._np()
    slope = math.tan(math.radians(30))

    def ground(x, y):
        if x < 1000:
            return 0.0
        if x < 2000:
            return (x - 1000) * slope
        return 1000 * slope + 200.0                    # (a step 200 high at 2,000)
    line = [(float(x), 0.0) for x in range(0, 3001, 64)]
    st = stoneroad.stones(line, ground, keep=1.0, seed=3)
    assert all(float(s['top'].max() - s['top'].min()) <= stoneroad.TALL for s in st)
    across = [s for s in st if s['ring'][:, 0].min() < 1999 and s['ring'][:, 0].max() > 2001]
    assert not across, len(across)                       # (nothing straddles the step)
    flat = sum(1 for s in st if 100 < s['c'][0] < 900)
    up = sum(1 for s in st if 1100 < s['c'][0] < 1900)
    assert up >= 0.6 * flat, (flat, up)                  # (the slope keeps its stones)
    # the mesh: every stone, top to skirt, at most 45 tall
    for one in st:
        z = np.asarray(stoneroad.shape([one], (1500.0, 0.0, 0.0))['p'], float).reshape(-1, 3)[:, 2]
        assert z.max() - z.min() <= 45.0, z.max() - z.min()

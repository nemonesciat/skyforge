"""Tests for land generation and shaping (landlearn.py, landgen.py, landserve.py); run.py picks them up with its own.
They read the game's files, write only into temporary folders, and never start the game."""
import json
import math
import os
import random
import sys
import tempfile
import time

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

_LEARNT = {}


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _learnt():
    """The survey over the first cells of the load order's first region (enough to make land like it), made once."""
    if 'got' not in _LEARNT:
        import landlearn
        _LEARNT['got'] = landlearn.run(_game(), limit=160)
    return _LEARNT['got']


class _Home:
    """A temporary Skyforge folder with the survey in its cache, the server bound to the game and fresh edits."""

    def __enter__(self):
        import edits
        import home
        import landlearn
        import server
        self.home, self.was = home, home.HOME
        self.out = tempfile.mkdtemp(prefix='skyforge-test-')
        home.HOME = self.out
        home.BACKUPS = os.path.join(self.out, 'backups')
        os.makedirs(os.path.join(self.out, 'cache'))
        g = _game()
        server.GD, server.ED = g, edits.Edits()
        server.RECOVERY = os.path.join(self.out, 'recovery.json')
        server.ACTIVE, server.NEW_NAME = None, None
        landlearn.save(_learnt(), os.path.join(self.out, 'cache', landlearn.cache_name(g, None)))
        self.server = server
        return self

    def __exit__(self, *a):
        self.home.HOME = self.was
        return False


def _grid_of(server, world, x0, y0, x1, y1, saved=True):
    """The rectangle's ground as the edits have it, each cell's heights put through VHGT and back (as saved)."""
    import land
    import landgen
    G = landgen.Grid(x0, y0, x1, y1)
    xys = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    cells = {(c['x'], c['y']): c for c in server.world_cells(world, xys, things=False)}
    for (x, y), c in cells.items():
        h = c['land']['h']
        if saved:
            h = land.heights_of(land.encode_heights(h))
        bi, bj = (x - x0) * 32, (y - y0) * 32
        for r in range(33):
            row = (bj + r) * G.nx + bi
            G.h[row:row + 33] = h[r * 33:(r + 1) * 33]
    return G, cells


def test_land_learn():
    """The game's land measured by region: heights in order, slopes adding up to the whole, roughness growing with
    distance, textures that are landscape textures, things with their model's foot, a noise fitted to the roughness.
    Kept and read back by the load order's name."""
    import landlearn
    g = _game()
    got = _learnt()
    assert got['version'] == landlearn.VERSION and got['cells'] == 160
    reg = next(r for r in got['regions'].values() if r['cells'] >= 100)
    assert reg['name'] and reg['edid'].startswith('Weather'), reg['edid']
    assert reg['heights'] == sorted(reg['heights']) and reg['heights'][0] < reg['heights'][-1]
    assert abs(sum(reg['slopes']) - 1) < 0.01 and len(reg['slopes']) == len(landlearn.SLOPES) + 1
    rms = [v for _l, v in reg['rough']]
    assert all(b > a for a, b in zip(rms, rms[1:4])), rms          # (rougher further apart, at least at first)
    ltex = {k for k in (g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'LTEX')}
    shown = {t for b in reg['tex'].values() for t in b}
    assert shown and shown <= ltex, shown - ltex
    assert reg['things'], 'nothing grows there?'
    for key, t in reg['things'].items():
        m = got['models'][t['model']]
        assert m['foot'] and m['hi'] > m['lo'] and t['family'] in ('tree', 'rock', 'plant')
    trees = [t for t in reg['things'].values() if t['family'] == 'tree']
    assert trees and sum(t['n'] for t in trees) > 50
    nz = reg['noise']
    assert len(nz['amps']) == len(landlearn.OCTAVES) and nz['err'] < 0.2, nz
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    landlearn.save(got, os.path.join(out, landlearn.cache_name(g)))
    assert landlearn.cached(g, out)['regions'].keys() == got['regions'].keys()
    assert landlearn.cache_name(g) != landlearn.cache_name(g, 'Update.esm')        # (the plugin being made left out)
    print('    %s: %d cells, %d kinds of things, roughness %s, noise off by %.0f%%' % (
        reg['name'], reg['cells'], len(reg['things']), rms[:4], 100 * nz['err']))


def test_land_noise_matches_region():
    """The fitted noise, measured afresh with other points, comes within a third of the region's roughness at each
    distance up to a cell's width."""
    import landlearn
    reg = next(iter(_learnt()['regions'].values()))
    nz = landlearn.Noise(3, reg['noise']['amps'], reg['noise']['ridge'])
    got, _skew = landlearn._measure_noise(nz, random.Random(9), 400)
    want = dict(reg['rough'])
    for lag, g in zip(landlearn.LAGS, got):
        if lag <= 32 and lag * 128 in want:
            assert abs(g / want[lag * 128] - 1) < 0.34, (lag, g, want[lag * 128])


def test_land_feet():
    """Feet on the ground: a model's lowest points over the ground float, all of it under the ground is buried."""
    import landgen
    shape = {'lo': 0.0, 'hi': 100.0, 'foot': [[-20, -20, 0], [20, -20, 0], [20, 20, 0], [-20, 20, 0]]}
    flat = lambda x, y: 500.0
    assert landgen.feet(flat, shape, [0, 0, 500, 0, 0, 0], 1) is None
    assert landgen.feet(flat, shape, [0, 0, 520, 0, 0, 0], 1) == 'float'
    assert landgen.feet(flat, shape, [0, 0, 380, 0, 0, 0], 1) == 'buried'
    assert landgen.feet(flat, shape, [0, 0, 450, 0, 0, 0], 1) is None       # (half in the ground: a rock as the game sets them)


def test_land_make_new_world():
    """New ground like a region in a world of your own, with every kind of shape: one Undo; the cells agree along
    every edge and with the ground round the rectangle; what is saved (VHGT) is what was made; the hill, plateau and
    valley come out the heights asked; the river and lake lie under the world's water; the road is level across;
    textures are the region's; every thing scattered has its feet on the ground; Preview says the same and changes
    nothing; Undo takes it all back."""
    import landgen
    import landlearn
    import landserve
    with _Home() as H:
        server = H.server
        like = next(iter(_learnt()['regions']))
        w = server.new_world({'name': 'Gen Land', 'size': 8, 'height': 0, 'water': -200})['key']
        shapes = [{'kind': 'hill', 'at': [-6000, 2000], 'r': 2500, 'height': 1000},
                  {'kind': 'plateau', 'at': [6000, 6500], 'r': 2000, 'height': 800},
                  {'kind': 'valley', 'pts': [[-9000, -2000], [-3000, -3000]], 'width': 2048, 'depth': 600},
                  {'kind': 'river', 'pts': [[-11000, -9000], [0, -8000], [9000, -10000]], 'width': 500, 'depth': 180},
                  {'kind': 'lake', 'at': [7000, -2000], 'r': 1500, 'depth': 400},
                  {'kind': 'road', 'pts': [[-11000, 9500], [10000, 8500]], 'width': 320}]
        body = {'world': w, 'x0': -3, 'y0': -3, 'x1': 2, 'y1': 2, 'mode': 'new', 'like': like, 'seed': 5,
                'shapes': shapes, 'level': 600}
        n_undo = len(server.ED.undo)
        pre = landserve.make(dict(body, preview=True))
        assert len(server.ED.undo) == n_undo and not server.ED.land and not server.ED.new
        t = time.time()
        got = landserve.make(body)
        took = time.time() - t
        rep = got['report']
        assert len(server.ED.undo) == n_undo + 1 and got['label'].startswith('Make land (36 cells')
        assert rep['scattered'] == pre['report']['scattered'] > 50 and rep['before'] == 0 and rep['after'] == rep['scattered']
        assert len(server.ED.land) == 36 and len(server.ED.new) == rep['scattered']
        # (edges: each cell's edge row is its neighbour's, and the rectangle's edge is the flat world round it)
        L = {tuple(int(v) for v in k.split('|')[1].split(',')): e['h'] for k, e in server.ED.land.items()}
        for (x, y), h in L.items():
            if (x + 1, y) in L:
                assert [h[r * 33 + 32] for r in range(33)] == [L[(x + 1, y)][r * 33] for r in range(33)]
            if (x, y + 1) in L:
                assert h[32 * 33:] == L[(x, y + 1)][:33]
            for r in range(33):
                for k in range(33):
                    gx, gy = x * 32 + k, y * 32 + r
                    if gx in (-96, 96) or gy in (-96, 96):
                        assert h[r * 33 + k] == 0.0, (x, y, r, k, h[r * 33 + k])
        import land
        for h in L.values():
            assert land.heights_of(land.encode_heights(h)) == h      # (on the VHGT steps: saved as made)
        G, cells = _grid_of(server, w, -3, -3, 2, 2)
        ring = lambda x, y, r: sum(G.at(x + math.cos(a) * r, y + math.sin(a) * r) for a in (k * math.pi / 12 for k in range(24))) / 24
        hill = G.at(-6000, 2000) - ring(-6000, 2000, 2500)
        assert abs(hill - 1000) <= 10, hill                           # (MWWS's fault was 1,000 asked, 450 made)
        made = {s['kind']: s for s in rep['shapes']}
        assert abs(made['hill']['made'] - 1000) <= 10 and abs(made['plateau']['made'] - 800) <= 10, rep['shapes']
        assert abs(made['valley']['made'] - 600) <= 16, made['valley']
        assert G.at(0, -8000) < -200 - 100 and G.at(7000, -2000) < -200 - 300, (G.at(0, -8000), G.at(7000, -2000))
        across = [G.at(0, 9000 + d) for d in (-120, -60, 0, 60, 120)]
        assert max(across) - min(across) <= 24, across
        # (textures: the region's, six layers at most, strengths between 0 and 1)
        reg = _learnt()['regions'][like]
        known = {t for b in reg['tex'].values() for t in b} | {next(iter(reg['road']), None)}
        g = server.GD
        for e in server.ED.land.values():
            for q in e['q']:
                assert len(q['layers']) <= 6 and all(0 <= a <= 1 for l in q['layers'] for a in l['a'])
                for key in [q['bkey']] + [l['key'] for l in q['layers']]:
                    assert key in known or g.edid(g.from_key(key)).lower().startswith('ldirt'), key
        # (feet on the ground, judged against the ground as it will be saved)
        models = _learnt()['models']
        fl = bu = 0
        for k, e in server.ED.new.items():
            shape = models[landlearn._norm(g.describe(g.from_key(e['base']))[3])]
            why = landgen.feet(G.at, shape, e['p'], e['s'])
            fl += why == 'float'
            bu += why == 'buried'
            assert e['cell'].startswith(w + '|')
        assert fl == 0 and bu == 0 and rep['floating'] == 0 and rep['buried'] == 0, (fl, bu)
        made_map = server.own_world_png(w)                            # (the world map shows the ground as made)
        server.undo_redo('undo')
        assert not server.ED.land and not server.ED.new
        assert made_map != server.own_world_png(w) and made_map[:8] == b'\x89PNG\r\n\x1a\n'
        print('    36 cells in %.1fs: %d things (%s), hill 1,000 -> %.0f, plateau 800 -> %.0f, valley 600 -> %.0f' % (
            took, rep['scattered'], rep['families'], hill, made['plateau']['made'], made['valley']['made']))


def test_land_fit_game_ground():
    """Fit on the game's ground round Riverwood: the cells outside keep agreeing with it; things standing on the
    ground move up or down with it by just as much and nothing else moves; New ground is refused there. Shapes in the
    city of Whiterun: its cells that show Tamriel's ground keep their own keys and their hidden quarters."""
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        like = next(iter(_learnt()['regions']))
        rect = {'x0': 4, 'y0': -13, 'x1': 6, 'y1': -11}
        before, cells = _grid_of(server, tam, 3, -14, 7, -10, saved=False)
        things = {t['key']: t for c in server.world_cells(tam, list(cells), things=True) for t in c['things']}
        try:
            landserve.make(dict(rect, world=tam, mode='new', like=like))
            assert False, 'new ground in the game\'s world'
        except ValueError:
            pass
        got = landserve.make(dict(rect, world=tam, mode='fit', like=like, seed=2, scatter=False))
        rep = got['report']
        assert rep['cells'] == 9 and rep['moved'] > 0 and rep['scattered'] == 0
        after, _c = _grid_of(server, tam, 3, -14, 7, -10, saved=False)
        # (the ring of cells round the rectangle is as it was, the rectangle's own edge too)
        for n in range(len(before.h)):
            i, j = n % before.nx, n // before.nx
            if i <= 32 or i >= before.nx - 33 or j <= 32 or j >= before.ny - 33:
                assert before.h[n] == after.h[n], (i, j)
        assert sum(1 for a, b in zip(before.h, after.h) if a != b) > 3000
        # (testers, 6 Dec 2026: "always make the landscape goes lower": Fit keeps the ground's height, only its
        # roughness changes. The region's noise wasn't centred, so the whole area sank by its average, walls round it)
        inner = [n for n in range(len(before.h)) if 40 <= n % before.nx < before.nx - 40 and 40 <= n // before.nx < before.ny - 40]
        shift = sum(after.h[n] - before.h[n] for n in inner) / len(inner)
        print('    Fit: average height change inside %.1f' % shift)
        assert abs(shift) < 48, shift
        moved = 0
        for k, t in things.items():
            if not (4 <= t['p'][0] // 4096 <= 6 and -13 <= t['p'][1] // 4096 <= -11) or t.get('state') == 'removed':
                continue
            was, now = before.at(t['p'][0], t['p'][1]), after.at(t['p'][0], t['p'][1])
            st = server.ED.get(k)
            if st is None:
                assert abs(now - was) < 0.5 or abs(t['p'][2] - was) > 200 or t.get('fx') or t.get('marker'), k
                continue
            assert abs(st['p'][2] - (t['p'][2] + now - was)) < 0.02 and st['p'][:2] == t['p'][:2], k
            moved += 1
        assert moved == rep['moved'], (moved, rep['moved'])
        # Whiterun: shapes on cells that borrow Tamriel's ground, all four quarters hidden in 5,-2
        wr = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
        cell = g.grid(wr)[(5, -2)]
        server.ED = __import__('edits').Edits()
        got = landserve.make({'world': g.key(wr), 'x0': 4, 'y0': -3, 'x1': 6, 'y1': -1, 'mode': 'shapes',
                              'keep_built': False,      # (inside the walls on purpose: hidden quarters, not keeping)
                              'shapes': [{'kind': 'hill', 'at': [5 * 4096 + 2048, -2 * 4096 + 2048], 'r': 1500, 'height': 300}]})
        e = server.ED.land['#' + g.key(cell)]
        assert e['hide'] == 0xF and got['report']['shapes'][0]['kind'] == 'hill'
        assert abs(got['report']['shapes'][0]['made'] - 300) <= 10, got['report']['shapes']
        print('    Riverwood fitted: %d things moved with the ground; Whiterun hill 300 -> %.0f, quarters still hidden'
              % (rep['moved'], got['report']['shapes'][0]['made']))


def test_land_learn_process():
    """Learning as its own process: started once, says how far it has got, ends ready with the cache written; asked
    again it doesn't start another."""
    import landlearn
    import landserve
    with _Home() as H:
        server = H.server
        for f in os.listdir(os.path.join(H.out, 'cache')):
            os.remove(os.path.join(H.out, 'cache', f))
        assert landserve.learn_status()['state'] == 'none'
        st = landserve.learn_start({'limit': 40})
        assert st['state'] == 'running'
        p = landserve._LEARN['proc']
        assert landserve.learn_start()['state'] == 'running' and landserve._LEARN['proc'] is p
        seen = set()
        t = time.time()
        while time.time() - t < 240:
            st = landserve.learn_status()
            seen.add(st['state'])
            if st['state'] in ('ready', 'error'):
                break
            time.sleep(0.5)
        assert st['state'] == 'ready', (st, open(os.path.join(H.out, 'cache', 'landlearn-log.txt')).read()[-2000:])
        assert 'running' in seen
        got = landlearn.cached(server.GD, os.path.join(H.out, 'cache'))
        assert got and got['cells'] == 40
        regs = landserve.regions()
        assert regs['state'] == 'ready' and regs['regions'] and regs['regions'][0]['name']
        p.wait()


def test_land_edge_normals():
    """VNML at a cell's edge is worked out with the cell next door (as Morrowind Workshop learnt: looking only inward,
    the game's light shows a seam along every edge of shaped ground): on a slope that bends at the edge both cells'
    edge normals agree, and on an even slope the edge's normal is the middle's."""
    import struct
    import espwrite
    import land
    S = land.SIDE
    # (west cell flat, east cell rising 400 a point eastwards: the edge column is shared)
    west = [0.0] * (S * S)
    east = [400.0 * c for r in range(S) for c in range(S)]
    w_n = land.encode_normals(west, espwrite.Writer._edge_reader(lambda dx, dy: east if (dx, dy) == (1, 0) else None))
    e_n = land.encode_normals(east, espwrite.Writer._edge_reader(lambda dx, dy: west if (dx, dy) == (-1, 0) else None))
    at = lambda b, r, c: struct.unpack_from('<3b', b, (r * S + c) * 3)
    for r in (0, 16, 32):
        assert at(w_n, r, S - 1) == at(e_n, r, 0), (r, at(w_n, r, S - 1), at(e_n, r, 0))
    alone = land.encode_normals(west)
    assert at(alone, 16, S - 1) == (0, 0, 127)          # (looking inward the edge saw flat ground: the seam)
    assert at(w_n, 16, S - 1) != (0, 0, 127)
    even = [200.0 * c for r in range(S) for c in range(S)]
    nxt = [200.0 * (c + S - 1) for r in range(S) for c in range(S)]
    n = land.encode_normals(even, espwrite.Writer._edge_reader(lambda dx, dy: nxt if (dx, dy) == (1, 0) else None))
    assert at(n, 16, S - 1) == at(n, 16, 16)


def test_land_new_ground_stays_dry():
    """New ground like an inland region (the Reach: its ground a quarter of the way up lies 8,000 over the water)
    round a level just over the world's water: its noise spans tens of thousands of units, and the basins would be
    sea. They are kept over the water, bending smoothly (no step) into lowland; ground over the bend is untouched.
    The coast and a level under the water (a sea asked for) are left as made."""
    import landgen
    reach = {'over_water': [526, 8536, 12368, 18664, 27800]}
    coast = {'over_water': [24, 104, 408, 1440, 3408]}
    floor, k = landgen._dry_floor(reach, -300.0, 300.0)
    assert floor > -300 + 150                                   # (over the shore band: dry ground)
    assert landgen._dry_floor(coast, -300.0, 300.0) is None and landgen._dry_floor(reach, -300.0, -1000.0) is None
    assert landgen._dry_floor(reach, None, 300.0) is None
    vs = [floor - 20000 + 16 * n for n in range(2000)]
    out = [landgen._soft_floor(v, floor, k) for v in vs]
    assert all(o >= floor for o in out) and all(b >= a for a, b in zip(out, out[1:]))
    assert all(abs((b - a) - 16) <= 16 for a, b in zip(out, out[1:]))     # (no step anywhere: slope 0 to 1)
    assert all(o == v for o, v in zip(out, vs) if v >= floor + k)


def _nav_points(server, key):
    """A cell's navmesh points as the edits have them (the one waiting for Save, else the game's, merged)."""
    e = server.ED.nav.get('~' + key)
    return [tuple(v) for v in (e or server._nav_take(key))['nvnm']['verts']]


def _check_followed(navgame, was_pts, now_pts, was_h, now_h, ox, oy):
    """Each point that stood within 64 of the old ground went up or down by the ground's change there; the rest stayed."""
    assert len(was_pts) == len(now_pts)
    up = stay = 0
    for (x, y, z), (x2, y2, z2) in zip(was_pts, now_pts):
        assert (x, y) == (x2, y2)
        old = navgame.ground_at(was_h, ox, oy, x, y)
        dz = navgame.ground_at(now_h, ox, oy, x, y) - old
        if abs(z - old) <= 64 and abs(dz) >= 0.5:
            assert abs(z2 - (z + dz)) < 0.01, (x, y, z, z2, dz)
            up += dz > 100
        else:
            assert z2 == z, (x, y, z, z2)
            stay += abs(z - old) > 64
    return up, stay


def test_navmesh_follows_ground():
    """Navmeshes follow ground that is changed, in the same Undo: a hill made (Shapes) in a game cell by Riverwood
    raises the points of its game navmesh that lay on the ground by the hill's height there and leaves those far over
    or under it; a Ground brush stroke raising a hill in a world of your own lifts its generated navmesh alike. Undo
    puts the navmeshes back as they were."""
    import landserve
    import navgame
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        cell = g.grid(g.from_key(tam))[(5, -12)]
        key = g.key(cell)
        assert server._nav_game(key), 'Riverwood cell has no game navmesh'
        ox, oy = 5 * 4096, -12 * 4096
        was_h = list(server.world_cells(tam, [(5, -12)], things=False)[0]['land']['h'])
        was = _nav_points(server, key)
        got = landserve.make({'world': tam, 'x0': 4, 'y0': -13, 'x1': 6, 'y1': -11, 'mode': 'shapes',
                              'keep_built': False,      # (Riverwood's middle: a test of the hill, not of keeping the village)
                              'shapes': [{'kind': 'hill', 'at': [ox + 2048, oy + 2048], 'r': 1500, 'height': 400}]})
        n_undo = len(server.ED.undo)
        assert '~' + key in server.ED.nav and server.ED.nav['~' + key]['how'] == 'edited'
        now_h = server.ED.land['#' + key]['h']
        up, stay = _check_followed(navgame, was, _nav_points(server, key), was_h, now_h, ox, oy)
        assert up > 20 and got['report']['navmesh_moved'] >= up, (up, got['report'])
        server.undo_redo('undo')
        assert len(server.ED.undo) == n_undo - 1 and '~' + key not in server.ED.nav and '#' + key not in server.ED.land
        print('    Riverwood hill: %d navmesh points raised over 100, %d off the ground left' % (up, stay))
        # a world of your own: a generated navmesh, then a Ground brush stroke raising a hill in its middle
        w = server.new_world({'name': 'Nav Hill', 'size': 4, 'height': 0})['key']
        ck = w + '|0,0'
        rock = g.key(next(f for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'RockCliff01'))
        server.place({'label': 'Place', 'cell': ck, 'items': [{'base': rock, 'p': [3200, 3200, 0, 0, 0, 0], 's': 1}]})
        server.navmesh_generate({'cell': ck})
        made = json.loads(json.dumps(server.ED.nav['~' + ck]))
        was = _nav_points(server, ck)
        L = server.world_cells(w, [(0, 0)], things=False)[0]['land']
        h = [round(500 * max(0.0, 1 - math.hypot(k * 128 - 1500, r * 128 - 1500) / 1200), 2)
             for r in range(33) for k in range(33)]
        server.land_edit({'label': 'Ground: raise', 'cells': [{'cell': ck, 'land': {'h': h, 'c': L.get('c'), 'q': L['q']}}]})
        assert server.ED.undo[-1][0] == 'Ground: raise' and '#' + ck in server.ED.undo[-1][1] and '~' + ck in server.ED.undo[-1][1]
        up, stay = _check_followed(navgame, was, _nav_points(server, ck), L['h'], h, 0, 0)
        assert up >= 1, up                      # (a navmesh made on flat ground has few points inside: see the note)
        server.undo_redo('undo')
        assert server.ED.nav['~' + ck] == made and '#' + ck not in server.ED.land
        print('    own world brush hill: %d navmesh points raised over 100, %d off the ground left' % (up, stay))


def _road_base(g):
    """A road piece of the game's (a STAT under landscape\\roads)."""
    for f, (_i, r) in g.forms.items():
        if r.tag == 'STAT' and (g.describe(f)[3] or '').lower().replace('/', '\\').startswith('landscape\\roads\\road'):
            return g.key(f)
    return None


def test_region_scatter():
    """Region scatter on ground made in a world of one's own (a lake, a road piece, a tree already standing): as many
    things as the region has on ground of each slope (within 15% of what the learnt density says, and that density
    worked out again here by hand); none floating or buried on the ground as it will be saved; none under the water,
    on the road piece or crowding the tree; a brush stroke keeps to its circles; Preview changes nothing; one Undo."""
    import landgen
    import landlearn
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        like = next(iter(_learnt()['regions']))
        reg = _learnt()['regions'][like]
        w = server.new_world({'name': 'Scatter Land', 'size': 8, 'height': 0, 'water': -200})['key']
        landserve.make({'world': w, 'x0': -3, 'y0': -3, 'x1': 2, 'y1': 2, 'mode': 'new', 'like': like, 'seed': 3,
                        'level': 400, 'scatter': False,
                        'shapes': [{'kind': 'lake', 'at': [-2000, -2000], 'r': 1800, 'depth': 400},
                                   {'kind': 'mountain', 'at': [3000, 3500], 'r': 3000, 'height': 2500}]})
        assert not server.ED.new
        road = _road_base(g)
        tree = next(k for k, t in reg['things'].items() if t['family'] == 'tree' and g.from_key(k) in g.forms)
        G0, _c = _grid_of(server, w, -2, -2, 1, 1)
        # (the road piece seated on the highest ground under it, its deck showing: made ground can slope there)
        plan0 = landserve._plan(landlearn._norm(g.describe(g.from_key(road))[3]))
        foot = landlearn.place_pts([(x, y, zh) for x, y, _zl, zh in plan0], [2000, -2000, 0, 0, 0, 0.3], 1)
        top = max(z for _x, _y, z in foot)
        road_p = [2000, -2000, round(max(G0.at(x, y) for x, y, _z in foot) - top + 12, 1), 0, 0, 0.3]
        placed = server.place({'cell': w + '|0,-1', 'items': [{'base': road, 'p': road_p, 's': 1},
                                                              {'base': tree, 'p': [-3000, 1500, G0.at(-3000, 1500), 0, 0, 0], 's': 1}]})
        assert len(placed['keys']) == 2
        rect = {'world': w, 'kind': 'cells', 'x0': -2, 'y0': -2, 'x1': 1, 'y1': 1, 'like': like, 'seed': 7}
        n_undo = len(server.ED.undo)
        pre = landserve.scatter(dict(rect, preview=True))
        assert len(server.ED.undo) == n_undo and len(server.ED.new) == 2
        t0 = time.time()
        got = landserve.scatter(rect)
        took = time.time() - t0
        rep = got['report']
        assert len(server.ED.undo) == n_undo + 1 and got['label'].startswith('Scatter ')
        assert rep['scattered'] == pre['report']['scattered'] == len(got['keys']) > 100, rep
        assert rep['floating'] == 0 and rep['buried'] == 0, rep
        assert 0.85 <= rep['scattered'] / rep['expected'] <= 1.02, rep
        # (the density worked out again from what was learnt: placements on each slope band over the region's ground
        # on it, for the points of the area that are dry)
        G, cells = _grid_of(server, w, -2, -2, 1, 1)
        sl = reg['slopes']
        models = _learnt()['models']
        T = landgen.Things(reg, models, lambda k: g.from_key(k) in g.forms)
        counts = [[0, 0] for _ in range(len(landlearn.SLOPES) + 1)]       # (dry, shore points a band)
        for n in range(len(G.h)):
            i, j = n % G.nx, n // G.nx
            if i == G.nx - 1 or j == G.ny - 1 or G.h[n] < -200:
                continue
            counts[landlearn.slope_band(G.slope(i, j)[0])][G.h[n] < -200 + 150] += 1
        hand = 0.0
        for t in T.list:
            nn = float(t['n'])
            for b, (dry, shore) in enumerate(counts):
                if sl[b] > 0:
                    cnt = (dry if t['wet'][2] / nn >= 0.05 else 0) + (shore if t['wet'][1] / nn >= 0.05 else 0)
                    hand += t['per_cell'] / 1024.0 * min(6.0, (t['slope'][b] / nn) / sl[b]) * cnt
        assert 0.85 <= rep['expected'] / hand <= 1.08, (rep['expected'], hand)
        # (each placed thing: its feet on the saved ground, dry, off the road piece, apart from the tree)
        road_plan = landserve._plan(landlearn._norm(g.describe(g.from_key(road))[3]))
        lo = landlearn.place_pts([(x, y, zl) for x, y, zl, _zh in road_plan], road_p, 1)
        hi = landlearn.place_pts([(x, y, zh) for x, y, _zl, zh in road_plan], road_p, 1)
        road_pts = [(a[0], a[1]) for a, b in zip(lo, hi) if max(a[2], b[2]) > G.at(a[0], a[1]) + 4]
        assert len(road_pts) > 20 and rep['covered'] > 10, (len(road_pts), rep['covered'])
        fl = bu = wet = on_road = near_tree = 0
        for k in got['keys']:
            e = server.ED.new[k]
            shape = models[landlearn._norm(g.describe(g.from_key(e['base']))[3])]
            why = landgen.feet(G.at, shape, e['p'], e['s'])
            fl += why == 'float'
            bu += why == 'buried'
            x, y = e['p'][0], e['p'][1]
            assert -2 * 4096 - 64 <= x < 2 * 4096 and -2 * 4096 - 64 <= y < 2 * 4096, e['p']
            wet += G.at(x, y) < -200
            on_road += any(math.hypot(x - rx, y - ry) < 64 for rx, ry in road_pts)
            near_tree += math.hypot(x + 3000, y - 1500) < 48
        assert fl == bu == wet == on_road == near_tree == 0, (fl, bu, wet, on_road, near_tree)
        fams = rep['families']
        server.undo_redo('undo')
        assert len(server.ED.new) == 2
        # a brush stroke: inside its circles only, as thick as the region
        stroke = {'world': w, 'kind': 'brush', 'pts': [[-4000, 4000], [-2500, 4500], [-1000, 5000]], 'r': 1200,
                  'like': like, 'seed': 1}
        got = landserve.scatter(stroke)
        # (a stroke holds a couple of dozen things: within 5%, or 3 things, of what the region's density says)
        sc, ex = got['report']['scattered'], got['report']['expected']
        assert sc > 5 and abs(sc - ex) <= max(0.05 * ex, 3) and sc >= 0.8 * ex, got['report']
        for k in got['keys']:
            x, y = server.ED.new[k]['p'][:2]
            assert min(math.hypot(x - px, y - py) for px, py in stroke['pts']) <= 1200 + 1, (x, y)
        print('    16 cells in %.1fs: %d things (%s) for %.0f expected (by hand %.0f); brush %d'
              % (took, rep['scattered'], fams, rep['expected'], hand, got['report']['scattered']))


def test_region_scatter_game_world():
    """On the game's own ground, 'here' finds the region the cells are in; what's scattered keeps clear of the
    trunks of what grows there and has its feet on the ground. Make in Shapes mode scatters the region's things onto
    what its shapes changed only."""
    import landlearn
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        like = next(iter(_learnt()['regions']))
        tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
        _by_cell, regs = landlearn.climate_regions(g, tam)
        cells = sorted(g.cell_grid(c) for c in regs[g.from_key(like)])
        x, y = cells[len(cells) // 2]
        here = landserve.region_at({'world': g.key(tam), 'x': x * 4096 + 100, 'y': y * 4096 + 100})
        assert here['key'] == like, here
        got = landserve.scatter({'world': g.key(tam), 'kind': 'cells', 'x0': x, 'y0': y, 'x1': x, 'y1': y,
                                 'like': 'here', 'seed': 2, 'preview': True})
        rep = got['report']
        assert got['like'] == like and rep['floating'] == 0 and rep['buried'] == 0, rep
        assert not server.ED.new
        standing = [t for c in server.world_cells(g.key(tam), [(x, y)], things=True) for t in c['things']]
        grown = [t['p'][:2] for t in standing if landlearn.grows(t.get('type'), landlearn._norm(t.get('model')))]
        for it in got['items']:
            assert all(math.hypot(it['p'][0] - a, it['p'][1] - b) >= 48 for a, b in grown), it
        # Make, Shapes mode, a hill in a world of one's own: things only where the hill changed the ground
        w = server.new_world({'name': 'Hill Land', 'size': 6, 'height': 0, 'water': -500})['key']
        got = landserve.make({'world': w, 'x0': -2, 'y0': -2, 'x1': 1, 'y1': 1, 'mode': 'shapes', 'like': like,
                              'seed': 4, 'scatter': True, 'shapes': [{'kind': 'hill', 'at': [0, 0], 'r': 3000, 'height': 1200}]})
        made = got['report']['scattered']
        assert made > 10 and got['report']['floating'] == 0 and got['report']['buried'] == 0, got['report']
        for e in server.ED.new.values():
            assert math.hypot(e['p'][0], e['p'][1]) < 3000 + 128, e['p']
        print('    %s here: %d things in cell %d, %d (%s); Shapes hill: %d things on it'
              % (here['name'], rep['scattered'], x, y, rep['families'], made))


def test_highland_water_sits_where_drawn():
    """Testers, 6 Dec 2026: a river and a lake drawn below Whiterun dug pits thousands deep with cliff walls (the bed
    went under Tamriel's sea level) and Depth changed nothing. Above the sea a lake lies at the lowest point of its
    shore and a river steps down cell by cell, each crossed cell given that water height (XCLW, has-water) in the same
    Undo; Depth is depth under it; nothing is dug far under the ground there was."""
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        rect = {'x0': 2, 'y0': -6, 'x1': 6, 'y1': -2}
        before, _c = _grid_of(server, tam, 1, -7, 7, -1, saved=False)
        lo = min(before.h)
        cx, cy = 3.5 * 4096, -4.5 * 4096
        lake = {'kind': 'lake', 'at': [cx, cy], 'r': 1500, 'depth': 300}
        river = {'kind': 'river', 'pts': [[2.6 * 4096, -2.6 * 4096], [4 * 4096, -4 * 4096], [5.5 * 4096, -5.5 * 4096]],
                 'width': 600, 'depth': 180}
        got = landserve.make(dict(rect, world=tam, mode='shapes', shapes=[lake, river]))
        rep = got['report']
        for s in rep['shapes']:
            assert s.get('own_water'), s
        after, _c = _grid_of(server, tam, 1, -7, 7, -1, saved=False)
        assert min(after.h) > lo - 700, (lo, min(after.h))          # (not dug to the sea, 1,000s below)
        water = {k: v for k, v in server.ED.cellinfo.items() if (v.get('props') or {}).get('water') is not None}
        assert water and rep.get('water_cells') == len(water), (rep.get('water_cells'), len(water))
        for k, v in water.items():
            assert v['props']['has_water'] and v['props']['water'] > lo - 200, v['props']
        # (drawn before Save: the Render Window's cells carry the new water; testers, 6 Dec 2026: "no water")
        wet = {k[1:] for k in water}
        xys = [(x, y) for x in range(2, 7) for y in range(-6, -1)]
        shown = {c['cell']: c['water'] for c in server.world_cells(tam, xys, things=False) if c['cell'] in wet}
        assert shown and all(shown[k] == round(water['@' + k]['props']['water'], 2) for k in shown), shown
        server.undo_redo('undo')
        assert not any((v.get('props') or {}).get('water') is not None for v in server.ED.cellinfo.values())
        print('    lake and river by Whiterun: lowest ground %.0f -> %.0f, %d cells given their own water'
              % (lo, min(after.h), len(water)))


def test_highland_river_carries_its_own_water():
    """A tester, 13 Dec 2026: a river along a line by Whiterun, "the water spill over all of the place". A cell holds
    one water height, and the river had given every cell it crossed its own: all lower ground in them went under. A
    river above the sea now lays the game's placeable river water in squares along its course (never uphill, each
    over the bed carved under it) and gives no cell a water height; one Undo takes ground and water back."""
    import landgen
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        rect = {'x0': 2, 'y0': -6, 'x1': 6, 'y1': -2}
        river = {'kind': 'river', 'pts': [[2.6 * 4096, -2.6 * 4096], [4 * 4096, -4 * 4096], [5.5 * 4096, -5.5 * 4096]],
                 'width': 512, 'depth': 100}
        had = len(server.ED.undo)
        before, _c = _grid_of(server, tam, 1, -7, 7, -1, saved=False)
        got = landserve.make(dict(rect, world=tam, mode='shapes', shapes=[river]))
        sh = got['report']['shapes'][0]
        assert sh.get('own_water') and sh.get('water_squares', 0) >= 8, sh
        assert not got['report'].get('water_cells') and not got['report'].get('floods'), got['report']
        assert not any((v.get('props') or {}).get('water') is not None for v in server.ED.cellinfo.values()), 'no cell given a water height'
        assert len(server.ED.undo) == had + 1, 'one Undo'
        new = [k for k in server.ED.undo[-1][1] if k.startswith('+') and not k.startswith('+C')]
        st = [server._ref_state(k) for k in new]
        st = [t for t in st if t and str(t.get('base')) == landgen.RIVER_WATER]
        # (ground with buildings and walls on it is kept as it is, by Whiterun's farms here: no squares laid under it,
        # and the report says how many)
        warn = ' '.join(got['report'].get('warnings') or [])
        assert 8 <= len(st) < sh['water_squares'] and 'dry for %d of its %d' % (sh['water_squares'] - len(st), sh['water_squares']) in warn, (len(st), sh, warn)
        zs = [t['p'][2] for t in st]
        assert all(b <= a + 0.01 for a, b in zip(zs, zs[1:])), ('never uphill', zs)
        after, _c = _grid_of(server, tam, 1, -7, 7, -1, saved=False)
        # (at each square's middle the water seen is the higher of its own and the square before's, which reaches to
        # there: on a steep stretch a square may lie under the bed the one before it fills)
        # (each square shows over the bed: at its middle or a quarter of its side up or down the course)
        import math
        def shows(t):
            x, y, z = t['p'][:3]
            q = t['s'] * 256
            return any(after.at(x + math.sin(t['p'][5]) * k, y + math.cos(t['p'][5]) * k) < z - 4 for k in (-q, 0, q))
        assert all(shows(t) for t in st), 'every square laid is over the bed somewhere'
        dug = [t for t in st if after.at(t['p'][0], t['p'][1]) < before.at(t['p'][0], t['p'][1]) - 30]
        assert len(dug) > len(st) * 0.8, (len(dug), len(st))
        assert all(abs(t['s'] - (512 + 128) / 1024) < 0.01 for t in st), st[0]
        server.undo_redo('undo')
        assert not any(server._ref_state(k) for k in new if k in getattr(server.ED, 'refs', {})), 'water taken back'
        print('    river by Whiterun: %d squares of its own water, %.0f down to %.0f, no cell flooded' % (len(st), zs[0], zs[-1]))


def test_city_world_water_goes_to_its_parent_too():
    """A tester shaped a lake and river from Whiterun's own worldspace (outside its walls it borrows Tamriel's ground)
    and saw nothing in the game. Save already copies such ground to Tamriel's cell; the water now goes to Tamriel's
    cell as well (else a dry trench), and the Land card's area says which world shows there."""
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        wr = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
        wk = g.key(wr)
        tam = g.parent_world(wr, 1)
        assert tam is not None
        borrowed = [(x, y) for (x, y), c in g.grid(wr).items() if c not in g.land and g.land_cell(wr, x, y) is not None]
        assert borrowed, 'Whiterun borrows Tamriel ground'
        x, y = sorted(borrowed)[len(borrowed) // 2]
        view = landserve.area_view({'world': wk, 'x0': x, 'y0': y, 'x1': x, 'y1': y})
        assert view['parent'], view.get('parent')
        rect = {'x0': x - 1, 'y0': y - 1, 'x1': x + 1, 'y1': y + 1}
        lake = {'kind': 'lake', 'at': [(x + 0.5) * 4096, (y + 0.5) * 4096], 'r': 1200, 'depth': 300}
        got = landserve.make(dict(rect, world=wk, mode='shapes', shapes=[lake]))
        assert got['report'].get('water_cells'), ('no water given', got['report'].get('shapes'), (x, y))
        here = server.ED.cellinfo.get('@' + g.key(g.grid(wr)[(x, y)]))
        there = server.ED.cellinfo.get('@' + g.key(g.land_cell(wr, x, y)))
        assert here and there, "both the city cell and Tamriel's"
        assert here['props']['water'] == there['props']['water'] and there['props']['has_water']
        # (and Save writes it: Tamriel's cell in the plugin has the water and the has-water flag)
        import os
        import struct
        import tempfile
        import espwrite
        import gamedata
        out = tempfile.mkdtemp(prefix='skyforge-test-')
        espwrite.Writer(g, server.ED, 'CityWater.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'CityWater.esp')])
        pc = g.land_cell(wr, x, y)
        i, rec = g2.forms[pc]
        assert g2.plugins[i].path.endswith('CityWater.esp'), 'Tamriel cell overridden'
        f = g2.fields(pc)
        assert f['DATA'][0] & 0x2 and abs(struct.unpack_from('<f', f['XCLW'])[0] - there['props']['water']) < 0.01


def test_land_keeps_built_ground():
    """A tester's Fit, river and lake round Whiterun (6 Dec 2026) sank the city's ground under its houses, walls and
    streets (they don't follow the ground). The ground under and round what's built (architecture, dungeons, roads) is
    kept, a walled city's own cells whole, and from Tamriel the ground the city borrows there too; with Keep off it
    would have moved hundreds."""
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        wr = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
        tam = g.parent_world(wr, 1)
        tundra = next(r['key'] for r in landserve.regions()['regions']
                      if 'tundra' in r['name'].lower() and 'volcanic' not in r['name'].lower())
        rect = {'x0': 3, 'y0': -5, 'x1': 9, 'y1': 1}
        shapes = [{'kind': 'river', 'pts': [[3.3 * 4096, 0.8 * 4096], [3.3 * 4096, -3.5 * 4096], [9 * 4096, -4.5 * 4096]],
                   'width': 512, 'depth': 180},
                  {'kind': 'lake', 'at': [3.6 * 4096, -4.5 * 4096], 'r': 1664, 'depth': 400}]

        def worst(world, keep):
            wk = g.key(world)
            area = landserve._area(wk, (3, -5, 9, 1), tundra)
            got = landserve.make(dict(rect, world=wk, mode='fit', like=tundra, shapes=shapes, preview=True, seed=1,
                                      keep_built=keep))
            hs = {(c['x'], c['y']): c['land']['h'] for c in got['cells']}
            bad, n = 0.0, 0
            for xy, c in area['cells'].items():
                if xy not in hs:
                    continue
                for t in (c.get('things') or []) + (c.get('kept') or []):
                    if not t.get('built'):
                        continue
                    k = int(round((t['p'][0] - xy[0] * 4096) / 128))
                    r = int(round((t['p'][1] - xy[1] * 4096) / 128))
                    if 0 <= k <= 32 and 0 <= r <= 32:
                        n += 1
                        bad = max(bad, abs(hs[xy][r * 33 + k] - c['land']['h'][r * 33 + k]))
                if c.get('city'):
                    bad = max(bad, max(abs(a - b) for a, b in zip(hs[xy], c['land']['h'])))
            return bad, n
        city, n1 = worst(wr, True)
        assert n1 > 300 and city <= 24, (city, n1)
        off, _n = worst(wr, False)
        assert off > 200, off
        outside, n2 = worst(tam, True)
        assert n2 > 300 and outside <= 24, (outside, n2)
        print('    Whiterun: ground under %d built pieces moved %.0f at most (%.0f with Keep off); from Tamriel %.0f'
              % (n1, city, off, outside))


def test_cells_meet_on_their_shared_edge():
    """Two neighbouring cells written with the same heights on their shared edge read back the same there, whatever
    fractions the heights have (a starting height with its own fraction put each cell on its own 8-unit steps: 375
    cracks you could see through in a world made from a height map, 6 Dec 2026)."""
    import random
    import land
    rnd = random.Random(7)
    for _ in range(20):
        base, sx, sy = rnd.uniform(-5000, 9000), rnd.uniform(-60, 60), rnd.uniform(-60, 60)
        a = [base + c * sx + r * sy + rnd.uniform(-3, 3) for r in range(33) for c in range(33)]
        b = [a[r * 33 + 32] if c == 0 else a[r * 33 + 32] + c * 9.1 + rnd.uniform(-3, 3)
             for r in range(33) for c in range(33)]
        ra, rb = land.heights_of(land.encode_heights(a)), land.heights_of(land.encode_heights(b))
        assert all(ra[r * 33 + 32] == rb[r * 33] for r in range(33))
        assert max(abs(x - y) for x, y in zip(ra, a)) <= 4.01
    # (a point exactly between two steps, from two cells with different starts: the same step both ways)
    a = [0.0] * (33 * 33)
    b = [24.0 + c * 8 for r in range(33) for c in range(33)]
    for r in range(33):
        a[r * 33 + 32] = b[r * 33] = 164.0          # (20.5 steps)
    ra, rb = land.heights_of(land.encode_heights(a)), land.heights_of(land.encode_heights(b))
    assert all(ra[r * 33 + 32] == rb[r * 33] for r in range(33)), [(ra[r * 33 + 32], rb[r * 33]) for r in range(3)]


def test_ground_overridden_by_a_later_plugin():
    """A tester's ground round Whiterun didn't show in the game (6 Dec 2026): another plugin loading after his changed
    the same cells' ground, and the last one wins. Two plugins reshape the same cells: with the other loading after,
    Skyforge names it and the cells (at Save with the unsaved edits too, at Play the saved ones); loading before it,
    nothing is said."""
    import edits
    import espwrite
    import gamedata
    import groundserve
    import landserve
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        rect = {'x0': 4, 'y0': -13, 'x1': 6, 'y1': -11}
        made = {}
        for name, height in (('Mine.esp', 300), ('Other.esp', 600)):
            server.ED = edits.Edits()
            landserve.make(dict(rect, world=tam, mode='shapes', keep_built=False,
                                shapes=[{'kind': 'hill', 'at': [5.5 * 4096, -11.5 * 4096], 'r': 1500, 'height': height}]))
            espwrite.Writer(g, server.ED, name, H.out).write()
            made[name] = os.path.join(H.out, name)
        base = [x.path for x in g.plugins]
        was_gd, was_active = server.GD, server.ACTIVE
        try:
            for order, expect in ((['Mine.esp', 'Other.esp'], True), (['Other.esp', 'Mine.esp'], False)):
                g2 = gamedata.GameData(g.data_dir, base + [made[n] for n in order])
                try:
                    server.GD, server.ACTIVE, server.ED = g2, 'Mine.esp', edits.Edits()
                    groundserve.S = server
                    over = groundserve.ground_overridden(unsaved=False)
                    if expect:
                        assert over and over[0]['plugin'] == 'Other.esp' and over[0]['n'] >= 1, over
                        said = groundserve.overridden_said(over, playing=True)
                        assert 'Other.esp' in said[0] and 'loads after yours' in said[0], said
                    else:
                        assert not over, over
                finally:
                    for x in g2.plugins:
                        x.close()
        finally:
            server.GD, server.ACTIVE = was_gd, was_active


def test_ground_painted_with_a_new_texture_saves():
    """Ground painted with a landscape texture made since Save ('+R…' key) stopped Save with "not enough values to
    unpack" (9 Dec 2026, Black Marsh's mountain stone: four new LTEX painted over 7,336 cells). The layer is written
    pointing at the new record's own form ID, and the plugin needs no extra master for it."""
    import edits
    import espwrite
    import struct
    import landserve
    import recordserve
    import tes4
    with _Home() as H:
        server = H.server
        g = server.GD
        server.ED = edits.Edits()
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        landserve.make({'x0': 4, 'y0': -13, 'x1': 5, 'y1': -12, 'world': tam, 'mode': 'shapes', 'keep_built': False,
                        'shapes': [{'kind': 'hill', 'at': [4.5 * 4096, -12.5 * 4096], 'r': 1200, 'height': 200}]})
        ltex = next(g.key(f) for f, (i, rec) in g.forms.items() if rec.tag == 'LTEX')
        nk = recordserve.record_new({'from': ltex})['key']
        assert nk.startswith('+R'), nk
        lk = next(k for k in server.ED.land)
        q = server.ED.land[lk]['q'][0]
        q['layers'] = list(q.get('layers') or []) + [{'tex': 'textures\\landscape\\dirt02.dds', 'key': nk, 'a': [0.5] * 289}]
        w = espwrite.Writer(g, server.ED, 'NewTex.esp', H.out)
        w.write()
        fid = w.new_records[nk]
        p = tes4.PluginFile(os.path.join(H.out, 'NewTex.esp'))
        try:
            tags = {rec.formid: rec.tag for rec, _g in p.walk()}
            assert tags.get(fid) == 'LTEX', (hex(fid), tags.get(fid))
            atxt = [struct.unpack_from('<I', d)[0] for rec, _g in p.walk() if rec.tag == 'LAND'
                    for t, d in tes4.iter_subrecords(p.data(rec)) if t == 'ATXT']
            assert fid in atxt, (hex(fid), [hex(a) for a in atxt[:8]])
        finally:
            p.close()


def test_ground_edges_that_dont_meet():
    """A tester's reshaped ground showed cracks once his plugin loaded last (6 Dec 2026): another mod had reshaped the
    cell beside his, and his edges had been joined to the game's. Mine.esp changes the middle of one cell, Other.esp
    raises the cell east of it: Skyforge names the open edge, and Join the edges moves Mine's edge onto Other's (eased
    inward, one Undo), after which nothing is open."""
    import edits
    import espwrite
    import gamedata
    import groundserve
    import land
    import outside
    with _Home() as H:
        server = H.server
        g = server.GD
        tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
        a, b = g.grid(tam)[(6, -12)], g.grid(tam)[(7, -12)]

        def entry(c, lift, middle_only):
            e = land.decode(g, g.land[c], {})
            h = list(e['h'])
            for r in range(33):
                for k in range(33):
                    if not middle_only or (8 <= r <= 24 and 8 <= k <= 24):
                        h[r * 33 + k] += lift
            return {'h': h, 'c': e.get('c'), 'q': e['q'], 'hide': outside.hidden_quarters(g, c)}
        made = {}
        for name, c, lift, mid in (('Mine.esp', a, 120, True), ('Other.esp', b, 200, False)):
            server.ED = edits.Edits()
            server.ED.apply('ground', {'#' + g.key(c): entry(c, lift, mid)})
            espwrite.Writer(g, server.ED, name, H.out).write()
            made[name] = os.path.join(H.out, name)
        base = [x.path for x in g.plugins]
        was_gd, was_active = server.GD, server.ACTIVE
        g2 = gamedata.GameData(g.data_dir, base + [made['Mine.esp'], made['Other.esp']])
        try:
            server.GD, server.ACTIVE, server.ED = g2, 'Mine.esp', edits.Edits()
            groundserve.S = server
            gaps = groundserve.ground_gaps(unsaved=False)
            assert len(gaps) == 1, gaps
            gp = gaps[0]
            assert gp['plugin'] == 'Other.esp' and gp['side'] == 'e' and 190 <= gp['most'] <= 210, gp
            assert 'Other.esp' in groundserve.gaps_said(gaps)[0]
            got = groundserve.ground_join()
            assert got['joined'] == 1 and got['cells'] == 1, got
            left = groundserve.ground_gaps(unsaved=True)
            assert left == [], left
            h = server.ED.land['#' + g2.key(a)]['h']
            mine0 = land.decode(g2, g2.land[a], {})['h']
            assert abs(h[16 * 33 + 32] - mine0[16 * 33 + 32] - 200) < 9          # (the edge onto Other's)
            assert abs(h[16 * 33 + 16] - mine0[16 * 33 + 16]) < 0.01              # (the middle left alone)
            server.ED.do_undo()
            assert len(groundserve.ground_gaps(unsaved=True)) == 1, 'Undo opens it again'
        finally:
            for x in g2.plugins:
                x.close()
            server.GD, server.ACTIVE = was_gd, was_active


def test_city_ground_moves_the_parent_worlds_things():
    """A tester shaped ground in Whiterun's world at 7,-4 (a cell on Tamriel's ground); the game draws Tamriel there
    outside the walls, and Tamriel's own road stayed where it was, floating (6 Dec 2026). Raising the middle of that
    city cell moves Tamriel's own things standing on that ground by the same amount, in the same Undo; things off the
    changed part stay."""
    import groundserve
    import land
    import outside
    with _Home() as H:
        server = H.server
        g = server.GD
        groundserve.S = server
        wr = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
        c = g.grid(wr)[(7, -4)]
        pc = g.land_cell(wr, 7, -4)
        assert c not in g.land and pc != c
        e = land.decode(g, g.land[pc], {})
        mid = lambda i: 8 <= i // 33 <= 24 and 8 <= i % 33 <= 24
        h = [x + (150 if mid(i) else 0) for i, x in enumerate(e['h'])]
        before = {}
        for rf in g.cell_refs.get(pc, {}):
            try:
                before[g.key(rf)] = server._game_state(g.key(rf))['p']
            except (KeyError, Exception):
                continue          # (navmeshes, deleted references: nothing placed)
        groundserve.land_edit({'cells': [{'cell': g.key(c), 'land': {'h': h, 'c': e.get('c'), 'q': e['q'],
                                                                     'hide': outside.hidden_quarters(g, c)}}]})
        moved = {k: server.ED.get(k)['p'][2] - p[2] for k, p in before.items() if server.ED.get(k)}
        assert moved, 'Tamriel\'s own things on that ground moved'
        core = [k for k, p in before.items() if 10 * 128 <= p[0] - 7 * 4096 <= 22 * 128
                and 10 * 128 <= p[1] + 4 * 4096 <= 22 * 128 and k in moved]
        assert core and all(abs(moved[k] - 150) < 1 for k in core), [(k, moved[k]) for k in core][:5]
        assert all(abs(d) <= 150.5 for d in moved.values())
        server.ED.do_undo()
        assert not any(server.ED.get(k) for k in before), 'one Undo takes it all back'
        print('    Tamriel 7,-4: %d of its %d things moved with the ground' % (len(moved), len(before)))


def test_city_copy_of_ground_kept_with_its_parent():
    """A tester's plugin held Whiterun's copy of six cells up to 600 units from Tamriel's (6 Dec 2026): he shaped them
    in Whiterun's world first (Save gave the city cells ground of their own), then in Tamriel; the second Save left the
    city's copies as they were, and inside Whiterun's world the game showed the old ground. Now Save keeps a city
    cell's own copy the same as its parent's: shaped in Whiterun, saved, shaped again in Tamriel, saved, both the same."""
    import edits
    import espwrite
    import gamedata
    import land
    import outside
    with _Home() as H:
        g = H.server.GD
        wr = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
        tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
        c, pc = g.grid(wr)[(7, -4)], g.grid(tam)[(7, -4)]
        assert c not in g.land
        e = land.decode(g, g.land[pc], {})
        mid = lambda i: 8 <= i // 33 <= 24 and 8 <= i % 33 <= 24
        ed = edits.Edits()
        ed.apply('g', {'#' + g.key(c): {'h': [x + (160 if mid(i) else 0) for i, x in enumerate(e['h'])], 'c': e.get('c'),
                                        'q': e['q'], 'hide': outside.hidden_quarters(g, c)}})
        espwrite.Writer(g, ed, 'City.esp', H.out).write()
        base = [p.path for p in g.plugins]
        g2 = gamedata.GameData(g.data_dir, base + [os.path.join(H.out, 'City.esp')])
        out2 = os.path.join(H.out, 'again')
        os.makedirs(out2, exist_ok=True)
        import shutil
        shutil.copy(os.path.join(H.out, 'City.esp'), out2)      # (the Writer reads the plugin it adds to from there)
        try:
            assert c in g2.land, 'the city cell got ground of its own'
            e2 = land.decode(g2, g2.land[pc], {})
            ed2 = edits.Edits()
            ed2.apply('g', {'#' + g2.key(pc): {'h': [x - (96 if mid(i) else 0) for i, x in enumerate(e2['h'])],
                                               'c': e2.get('c'), 'q': e2['q']}})
            espwrite.Writer(g2, ed2, 'City.esp', out2).write()
        finally:
            for p in g2.plugins:
                p.close()
        g3 = gamedata.GameData(g.data_dir, base + [os.path.join(out2, 'City.esp')])
        try:
            ht = land.decode(g3, g3.land[pc], {})['h']
            hc = land.decode(g3, g3.land[c], {})['h']
            assert abs(ht[16 * 33 + 16] - (e['h'][16 * 33 + 16] + 64)) < 9, 'Tamriel: +160 then -96'
            assert hc == ht, 'Whiterun\'s copy the same as Tamriel\'s'
        finally:
            for p in g3.plugins:
                p.close()

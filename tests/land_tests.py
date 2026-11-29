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
        server.undo_redo('undo')
        assert not server.ED.land and not server.ED.new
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
        road_p = [2000, -2000, round(G0.at(2000, -2000) - 10, 1), 0, 0, 0.3]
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
        assert got['report']['scattered'] > 5 and 0.8 <= got['report']['scattered'] / got['report']['expected'] <= 1.05, got['report']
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

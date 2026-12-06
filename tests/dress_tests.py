"""Dressing a whole world of one's own (worlddress.py, worlddressserve.py; a height-map world, 6 Dec 2026)."""
import math
import os
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

from land_tests import _Home, _learnt, _grid_of, _road_base      # noqa: E402


def _relief_world(server, out, name='Dress Marsh'):
    """A 4 x 3 cell world from a height picture: sea on the west, a hill on the east."""
    import pngio
    import reliefserve
    w, h = 128, 96
    vals = []
    for y in range(h):
        for x in range(w):
            d = math.hypot(x - 90, y - 48)
            vals.append(26000 if x < 14 else int(30400 + 6000 * math.exp(-(d / 26.0) ** 2) + 300 * math.sin(x / 9.0)))
    pic = os.path.join(out, 'dress.png')
    with open(pic, 'wb') as f:
        f.write(pngio.write_gray16(w, h, vals))
    return reliefserve.heightmap_world({'file': pic, 'name': name, 'px_per_cell': 32, 'sea': 30000, 'vscale': 0.5,
                                        'sea_z': 0})


def test_dress_whole_world():
    """A relief world dressed as a learnt region has its things, by two bands of height: the preview changes nothing
    and comes near what is made; the dressing is one Undo and lives in its own file (the edits hold its id); its things
    are drawn per cell with keys of their own, stand on their feet (none floating or buried on the ground as saved),
    keep out of the water, the rectangle kept clear and a road piece; one moved and one deleted by hand win over the
    file (and Undo takes them back); Save writes every one as a REFR in its cell (count, positions, bases) and reads
    back; the far-off objects see them; the recovery copy stays small."""
    import espwrite
    import landgen
    import landlearn
    import lodserve
    import tes4
    import worlddress
    import worlddressserve
    with _Home() as H:
        server = H.server
        g = server.GD
        out = H.out
        like = next(iter(_learnt()['regions']))
        reg = _learnt()['regions'][like]
        made = _relief_world(server, out)
        w = made['key']
        bx0, by0, bx1, by1 = made['bounds']
        ALL = [(x, y) for x in range(bx0, bx1 + 1) for y in range(by0, by1 + 1)]
        # (a road piece the plugin placed: dressing keeps off its footprint)
        road = _road_base(g)
        rp = [3 * 2048.0, -1000.0, 0, 0, 0, 0.0]
        G0, _c = _grid_of(server, w, bx0, by0, bx1, by1)
        rp[2] = G0.at(rp[0], rp[1])
        server.place({'cell': '%s|%d,%d' % (w, int(rp[0] // 4096), int(rp[1] // 4096)), 'items': [{'base': road, 'p': rp, 's': 1}]})
        keep = [[-2000.0, -3000.0, 1500.0, 1000.0]]
        # (a companion: one rock at the foot of each of the region's commonest tree, in the low band)
        tree_k = max((k for k, t in reg['things'].items() if t['family'] == 'tree' and g.from_key(k) in g.forms),
                     key=lambda k: reg['things'][k]['per_cell'])
        rock_k = next(k for k, t in reg['things'].items() if t['family'] == 'rock' and g.from_key(k) in g.forms
                      and k != tree_k)
        bands = [{'region': like, 'to': 400, 'fade': 200, 'palette': {rock_k: {'with': tree_k, 'scale': [0.31, 0.33]}}},
                 {'region': like, 'from': 400, 'density': 0.6, 'fade': 200}]
        steps = len(server.ED.undo)
        import agenttools                                               # (the agent tool's preview: the same)
        tool = agenttools.FUNCS['dress_world'](None, w, bands, keep_out=keep, seed=5, preview=True, sample=100)
        pre = worlddressserve.dress_world({'world': w, 'bands': bands, 'keep_out': keep, 'seed': 5, 'preview': True,
                                            'sample': 100})
        assert len(server.ED.undo) == steps and 'dress' not in server.ED.places[w], pre
        assert pre['things'] > 50 and len(pre['bands']) == 2 and tool['things'] == pre['things'], (pre, tool)
        t0 = time.time()
        worlddressserve.dress_world({'world': w, 'bands': bands, 'keep_out': keep, 'seed': 5})
        got = worlddressserve.wait(limit=600, every=0.2)
        took = time.time() - t0
        assert len(server.ED.undo) == steps + 1 and server.ED.undo[-1][0].startswith('Dress '), server.ED.undo[-1][0]
        did = server.ED.places[w]['dress']
        assert got['dress'] == did and not server.ED.dress and len(server.ED.new) == 1, got
        n = got['things']
        assert n == sum(b['things'] for b in got['bands']) and n > 50, got
        assert abs(pre['things'] - n) <= max(5, 0.02 * n), (pre['things'], n)     # (the whole world sampled: the same)
        d = worlddress.load(did)
        assert d.count == n and os.path.getsize(worlddress.path_of(did)) < 200 + n * worlddress.REC.size + 12 * 12 + 4096
        # drawn: every cell's things, keys of their own
        cells = server.own_world_cells(w, ALL)
        drawn = [t for c in cells for t in c['things'] if t['key'].startswith('+D')]
        filed = sum(len(worlddress.cell_things(server.ED, w, server.ED.places[w], x, y)) for x, y in ALL)
        assert len(drawn) == n and len({t['key'] for t in drawn}) == n, (len(drawn), n, filed, sorted(d.index))
        assert all(worlddress.parse(t['key'])[0] == did for t in drawn)
        one = server.cell('%s|1,-1' % w)
        assert any(t['key'].startswith('+D') for t in one['things']), len(one['things'])
        bare = server.own_world_cells(w, [(1, -1)], things=False)[0]['things']
        assert not any(t['key'].startswith('+D') for t in bare)
        # where they stand: on their feet on the ground as saved, out of the water, the kept rectangle and the road
        Gs, _cells = _grid_of(server, w, bx0, by0, bx1, by1)
        models = _learnt()['models']
        fl = bu = 0
        for t in drawn:
            st = worlddress.state(server.ED, t['key'])
            sh = models.get(landlearn._norm(g.describe(g.from_key(st['base']))[3]))
            why = landgen.feet(Gs.at, sh, st['p'], st['s']) if sh else None
            fl += why == 'float'
            bu += why == 'buried'
            x, y = st['p'][0], st['p'][1]
            assert Gs.at(x, y) > 0, st                                      # (never in the sea: no band wades)
            assert not (-2000 <= x <= 1500 and -3000 <= y <= 1000), st      # (kept clear)
            assert math.hypot(x - rp[0], y - rp[1]) > 96, st                # (off the road piece)
        assert fl == 0 and bu == 0, (fl, bu)
        # companions: a rock of the companion's size at the very spot of trees of the low band
        sts = [worlddress.state(server.ED, t['key']) for t in drawn]
        rocks = {(round(st['p'][0], 1), round(st['p'][1], 1)) for st in sts if st['base'] == rock_k and 0.30 <= st['s'] <= 0.34}
        trees = [st for st in sts if st['base'] == tree_k]
        paired = sum(1 for st in trees if (round(st['p'][0], 1), round(st['p'][1], 1)) in rocks)
        assert rocks and paired == len(rocks), (paired, len(rocks), len(trees), got.get('companions_missed'))
        # water: none deeper than its band wades (here none wades: none in the water at all), said by the job and again
        assert got['water']['too_deep'] == 0 and got['water']['checked'] == n and got['too_deep_left_out'] >= 0, got
        wc = worlddressserve.water_check({'world': w})
        assert wc['too_deep'] == 0 and wc['in_water'] == 0, wc
        # by hand: one moved, one deleted; the edits win over the file; Undo takes each back
        a, b = drawn[0]['key'], drawn[1]['key']
        sa = worlddress.state(server.ED, a)
        moved = [sa['p'][0] + 64, sa['p'][1] + 32] + list(sa['p'][2:])
        server.edit({'changes': [{'key': a, 'p': moved}], 'label': 'Move'})
        server.edit({'changes': [{'key': b, 'removed': True}], 'label': 'Delete'})
        assert set(server.ED.dress) == {a, b} and server.ED.dress[b]['removed']
        now = {t['key']: t for c in server.own_world_cells(w, ALL)
               for t in c['things']}
        assert b not in now and now[a]['p'][:2] == moved[:2]
        server.undo_redo('undo')
        assert b in {t['key'] for c in server.own_world_cells(w, ALL)
                     for t in c['things']}
        server.undo_redo('redo')
        assert server.ED.dress[b]['removed']
        # far-off objects of the unsaved world see them (less the deleted one)
        refs = lodserve._own_refs(server, w, None)
        assert len(refs) == n - 1 + 1, len(refs)                          # (the road piece too)
        # the recovery copy: small (the file's id, two hand changes)
        server.keep_recovery()
        rec_bytes = os.path.getsize(server.RECOVERY)
        assert rec_bytes < 40000, rec_bytes
        # Save: every thing a REFR in its cell, where it stands and of its base
        t1 = time.time()
        espwrite.Writer(g, server.ED, 'DressTest.esp', out).write()
        save_s = time.time() - t1
        path = os.path.join(out, 'DressTest.esp')
        p = tes4.PluginFile(path)
        try:
            refrs = []
            for r, _grp in p.walk():
                if r.tag == 'REFR':
                    f = p.fields(r)
                    refrs.append((struct.unpack('<I', f['NAME'])[0], struct.unpack('<6f', f['DATA']),
                                  struct.unpack('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0))
        finally:
            p.close()
        assert len(refrs) == n - 1 + 1, (len(refrs), n)                  # (less the deleted, the road piece)
        want = {}
        for t in drawn[1:]:
            if t['key'] == b:
                continue
            st = worlddress.state(server.ED, t['key'])
            want[(round(st['p'][0], 1), round(st['p'][1], 1), g.from_key(st['base']) & 0xFFFFFF)] = st
        hit = 0
        for name, pos, s in refrs:
            st = want.get((round(pos[0], 1), round(pos[1], 1), name & 0xFFFFFF))
            if st is None:
                continue
            hit += 1
            assert abs(pos[2] - st['p'][2]) < 0.01 and abs(s - st['s']) < 1e-3, (pos, st)
            assert abs(((pos[5] - st['p'][5] + math.pi) % (2 * math.pi)) - math.pi) < 1e-3, (pos, st)
            base = g.from_key(st['base'])
            assert name & 0xFFFFFF == base & 0xFFFFFF, (hex(name), st['base'])
        assert hit == len(want), (hit, len(want))
        assert any(abs(pos[0] - moved[0]) < 0.01 and abs(pos[1] - moved[1]) < 0.01 for _n, pos, _s in refrs)
        size = os.path.getsize(path)
        print('    dressed %d things (%s) in %.1f s; preview said %d; file %d bytes (%.1f a thing); recovery %d bytes; '
              'Save %.2f s, plugin %d bytes' % (n, ', '.join('%s %d' % (x['name'], x['things']) for x in got['bands']),
                                                 took, pre['things'], os.path.getsize(worlddress.path_of(did)),
                                                 os.path.getsize(worlddress.path_of(did)) / n, rec_bytes, save_s, size))
        # Undo the dressing: the world as it was, the file left where it is
        while server.ED.undo and server.ED.places.get(w, {}).get('dress'):
            server.undo_redo('undo')
        assert 'dress' not in server.ED.places[w] and os.path.exists(worlddress.path_of(did))
        assert not any(t['key'].startswith('+D') for c in server.own_world_cells(w, [(1, -1)]) for t in c['things'])


def test_dress_wading_shore():
    """A full dress of a shore that runs gently into the sea, its low band wading 120: the job's own check and the
    check route both say none stands deeper than allowed (too_deep 0), some do stand in the water, and each thing's
    depth measured again here on the heights file (the game's triangles) is within 120 + the slack. (a height-map world,
    6 Dec 2026: placing measured the ground between four points, the check on two triangles; 8 of 360,573 came out
    a few units too deep.)"""
    import pngio
    import relief
    import reliefserve
    import worlddress
    import worlddressserve
    with _Home() as H:
        server = H.server
        like = next(iter(_learnt()['regions']))
        w, h = 160, 64
        vals = [int(30000 + (x - 70) * 14 + 40 * math.sin(y / 5.0) * math.cos(x / 7.0)) for y in range(h) for x in range(w)]
        pic = os.path.join(H.out, 'shore.png')
        with open(pic, 'wb') as f:
            f.write(pngio.write_gray16(w, h, vals))
        made = reliefserve.heightmap_world({'file': pic, 'name': 'Shore', 'px_per_cell': 32, 'sea': 30000, 'vscale': 0.5,
                                            'sea_z': 0})
        wk = made['key']
        bands = [{'region': like, 'to': 150, 'fade': 100, 'wade': 120, 'density': 2},
                 {'region': like, 'from': 150, 'fade': 100}]
        worlddressserve.dress_world({'world': wk, 'bands': bands, 'seed': 3})
        got = worlddressserve.wait(limit=600, every=0.2)
        assert got['water']['too_deep'] == 0 and got['water']['in_water'] > 0, got['water']
        wc = worlddressserve.water_check({'world': wk})
        assert wc['too_deep'] == 0 and wc['in_water'] == got['water']['in_water'], wc
        pl = server.ED.places[wk]
        r = relief.load(pl['relief'])
        deepest = 0.0
        for _k, _b, p, _s in worlddress.every(server.ED, wk, pl):
            deepest = max(deepest, 0.0 - r.at(p[0], p[1]))
        assert deepest <= 120 + worlddress.WADE_SLACK, deepest
        print('    shore: %d things, %d in the water, deepest %.0f (allowed 120 + %d), %d left out while placing'
              % (got['things'], got['water']['in_water'], deepest, worlddress.WADE_SLACK, got['too_deep_left_out']))


def test_dress_jungle():
    """A palette's things placed other than on the ground (a swamp world's jungle, 6 Dec 2026): moss hung in each tree's
    crown (hang), lianas strung from a tree to the next (span: turned so the model's +x reaches the other trunk, scaled
    to the distance), lily pads on the water's face (place water, as deep as said). The water rule is for what stands:
    none of these counts as too deep, and a full dress still checks too_deep 0. Save writes them all."""
    import espwrite
    import landlearn
    import pngio
    import reliefserve
    import worlddress
    import worlddressserve
    with _Home() as H:
        server = H.server
        g = server.GD
        like = next(iter(_learnt()['regions']))
        reg = _learnt()['regions'][like]
        w, h = 160, 64
        vals = [int(30000 + (x - 70) * 14 + 40 * math.sin(y / 5.0) * math.cos(x / 7.0)) for y in range(h) for x in range(w)]
        pic = os.path.join(H.out, 'jungle.png')
        with open(pic, 'wb') as f:
            f.write(pngio.write_gray16(w, h, vals))
        made = reliefserve.heightmap_world({'file': pic, 'name': 'Jungle', 'px_per_cell': 32, 'sea': 30000, 'vscale': 0.5,
                                            'sea_z': 0})
        wk = made['key']
        have = [k for k in reg['things'] if g.from_key(k) in g.forms]
        models = _learnt()['models']
        tall = [k for k in have if reg['things'][k]['family'] == 'tree'
                and (models.get(reg['things'][k]['model']) or {}).get('hi', 0) > 600]
        tree_k = max(tall, key=lambda k: reg['things'][k]['per_cell'])            # (moss hangs in a crown, not a bush)
        others = [k for k in have if reg['things'][k]['family'] != 'tree'][:3]
        moss_k, vine_k, pad_k = others
        pal = {moss_k: {'hang': tree_k, 'count': [1, 2], 'scale': [0.4, 0.5]},
               vine_k: {'span': tree_k, 'chance': 1.0, 'scale': [0.5, 20]},
               pad_k: {'place': 'water', 'weight': 3, 'depth': [20, 300], 'scale': [0.5, 0.7]}}
        bands = [{'region': like, 'to': 150, 'fade': 100, 'wade': 120, 'density': 2, 'palette': pal},
                 {'region': like, 'from': 150, 'fade': 100}]
        worlddressserve.dress_world({'world': wk, 'bands': bands, 'seed': 3})
        got = worlddressserve.wait(limit=600, every=0.2)
        fams = got['bands'][0]['families']
        assert fams.get('hang', 0) > 0 and fams.get('span', 0) > 0 and fams.get('water', 0) > 0, fams
        assert got['water']['too_deep'] == 0, got['water']
        pl = server.ED.places[wk]
        sts = [(b, p, s) for _k, b, p, s in worlddress.every(server.ED, wk, pl)]
        assert len(sts) == got['things']
        shapes = {}
        of = worlddressserve._things_of(shapes)
        tshape = of(tree_k)['shape']
        trees = [(p, s) for b, p, s in sts if b == tree_k]
        import relief
        r = relief.load(pl['relief'])
        # hung: in a tree's crown, clear of the ground
        mshape = of(moss_k)['shape']
        # (the three are the region's own things too, placed on the ground as well: told apart by where they are)
        hung = [(p, s) for b, p, s in sts if b == moss_k
                and p[2] + min(0.0, mshape['lo']) * s > r.at(p[0], p[1]) + worlddress.ON_GROUND]
        assert len(hung) == fams['hang'], (len(hung), fams)
        for p, s in hung:
            assert any(math.hypot(p[0] - tp[0], p[1] - tp[1]) <= 0.67 * tshape['r'] * ts + 0.1
                       and tp[2] + 0.5 * tshape['hi'] * ts - 0.1 <= p[2] <= tp[2] + 0.83 * tshape['hi'] * ts + 0.1
                       for tp, ts in trees), p
            assert p[2] + min(0.0, mshape['lo']) * s > r.at(p[0], p[1]) + worlddress.ON_GROUND and 0.4 <= s <= 0.5, (p, s)
        # strung: from a trunk, its far end (the model's reach along +x, turned and scaled) at another trunk
        L = of(vine_k)['shape']['r']
        vines = [(p, s) for b, p, s in sts if b == vine_k and p[3] == p[4] == 0
                 and any(abs(p[0] - tp[0]) < 0.1 and abs(p[1] - tp[1]) < 0.1 for tp, _ts in trees)]
        assert len(vines) == fams['span'], (len(vines), fams)
        for p, s in vines:
            assert any(abs(p[0] - tp[0]) < 0.1 and abs(p[1] - tp[1]) < 0.1 for tp, _ts in trees), p
            end = landlearn.place_pts([(L, 0.0, 0.0)], p, s)[0]
            assert any(math.hypot(end[0] - tp[0], end[1] - tp[1]) < 1.0 for tp, _ts in trees), (p, s, end)
        # on the water: at its height, between 20 and 300 deep
        pads = [(p, s) for b, p, s in sts if b == pad_k and abs(p[2]) < 0.01 and p[3] == p[4] == 0
                and -r.at(p[0], p[1]) >= 19]
        assert len(pads) == fams['water'], (len(pads), fams)
        for p, s in pads:
            assert 20 - 1 <= -r.at(p[0], p[1]) <= 300 + 1 and 0.5 <= s <= 0.7, p
        assert worlddressserve.water_check({'world': wk})['too_deep'] == 0
        espwrite.Writer(g, server.ED, 'JungleTest.esp', H.out).write()
        import tes4
        pf = tes4.PluginFile(os.path.join(H.out, 'JungleTest.esp'))
        try:
            n = sum(1 for rr, _g in pf.walk() if rr.tag == 'REFR')
        finally:
            pf.close()
        assert n == got['things'], (n, got['things'])
        print('    jungle: %d things, %d tall trees; %d hung, %d strung, %d on the water' % (got['things'], len(trees), len(hung), len(vines), len(pads)))


def test_dress_families():
    """A family named by a range of editor IDs (MyMod_Cypress01-12) is one choice: its share split evenly among its
    members, each placed; given to hang, with or span, each one placed is one of them at random; a target range
    names every member. A bad range is said."""
    import re
    import worlddressserve
    with _Home() as H:
        g = H.server.GD
        like = next(iter(_learnt()['regions']))
        edids = {}
        for f, (_i, r) in g.forms.items():
            if r.tag == 'TREE':
                e = g.edid(f) or ''
                m = re.match(r'^(.*?)(\d\d)$', e)
                if m:
                    edids.setdefault(m.group(1), set()).add(int(m.group(2)))
        stem = next(s for s, ns in sorted(edids.items()) if {1, 2, 3} <= ns)
        fam = '%s01-03' % stem
        keys = worlddressserve.members(fam)
        assert len(keys) == 3 and len(set(keys)) == 3, keys
        rock = next(k for k, t in _learnt()['regions'][like]['things'].items() if t['family'] == 'rock'
                    and g.from_key(k) in g.forms)
        bands = worlddressserve._bands({'bands': [{'region': like, 'palette': {
            fam: {'share': 6, 'scale': [0.9, 1.1]},
            '%s01-02' % stem: {'hang': fam, 'count': [1, 1]},
            rock: {'with': fam}}}]})
        b = bands[0]
        mine = {k: t for k, t in b['region']['things'].items() if t.get('palette')}
        assert set(mine) == set(keys), mine.keys()
        assert len({round(t['per_cell'], 6) for t in mine.values()}) == 1, [t['per_cell'] for t in mine.values()]
        assert set(b['hangs']) == set(keys) and set(b['companions']) == set(keys)
        assert [k for k, _s in b['hangs'][keys[0]][0][0]] == keys[:2]
        for bad in ('%s03-01' % stem, '%s01-999' % stem):
            try:
                worlddressserve.members(bad)
                assert False, bad
            except ValueError:
                pass


def test_dress_water_rule():
    """What stands in water is judged by the most any band at that height wades: within it is fine, deeper is said."""
    import worlddress
    bands = [{'to': 150, 'fade': 100, 'wade': 120}, {'from': 150, 'fade': 100}]
    things = [('a', 'b', [0, 0, 50, 0, 0, 0], 1), ('b', 'b', [1, 0, -100, 0, 0, 0], 1), ('c', 'b', [2, 0, -200, 0, 0, 0], 1),
              ('d', 'b', [3, 0, 0, 0, 0, 0], 1)]                       # (each standing on its ground)
    grounds = {0: 50.0, 1: -100.0, 2: -200.0, 3: None}            # (dry, 100 deep, 200 deep, no ground)
    got = worlddress.check(things, lambda x, y: grounds[x], 0.0, bands)
    assert got['checked'] == 3 and got['in_water'] == 1 and [k for k, _d, _a in got['too_deep']] == ['c'], got
    assert worlddress.wade_at(-50, bands) == 120 and worlddress.wade_at(400, bands) == 0
    # only what stands: not what floats on the water (z at it) nor hangs (its lowest point well over the ground)
    up = [('e', 'b', [2, 0, 0.0, 0, 0, 0], 1), ('f', 'b', [2, 0, 300.0, 0, 0, 0], 1), ('g', 'b', [2, 0, -150.0, 0, 0, 0], 1)]
    got = worlddress.check(up, lambda x, y: grounds[x], 0.0, bands, lambda b: -100.0)
    assert [k for k, _d, _a in got['too_deep']] == ['g'], got           # (a rock's origin up its middle: still standing)
    # one depth measure: placing (on the piece's grid), the check (on the heights file, or a brushed cell's heights)
    import array
    import random
    import landgen
    import relief
    rnd = random.Random(4)
    hs = array.array('f', [rnd.uniform(-600, 600) for _ in range(65 * 65)])
    r = relief.Relief({'cols': 2, 'rows': 2, 'x0': -1, 'y0': -1, 'water': 0.0}, hs)
    G = landgen.Grid(-1, -1, 0, 0)
    G.h = list(hs)
    cell = r.cell(0, 0)
    worst = bilinear = 0.0
    for _ in range(2000):
        x, y = rnd.uniform(-4096, 4095), rnd.uniform(-4096, 4095)
        worst = max(worst, abs(worlddress.grid_ground(G, x, y) - r.at(x, y)))
        bilinear = max(bilinear, abs(G.at(x, y) - r.at(x, y)))
        if x >= 0 and y >= 0:
            worst = max(worst, abs(worlddress.cell_ground(cell, 0, 0, x, y) - r.at(x, y)))
    assert worst < 1e-2 and bilinear > 50, (worst, bilinear)       # (the old measure differed by this much)


def test_dress_palette():
    """A palette's things stand in for a family of the region's (replace: that family's number a cell shared by
    weight), keeping the other families; add puts them on top."""
    import worlddress
    reg = _learnt()['regions'][next(iter(_learnt()['regions']))]
    trees = [k for k, t in reg['things'].items() if t['family'] == 'tree']
    rocks = sum(t['per_cell'] for t in reg['things'].values() if t['family'] == 'rock')
    tree_tot = sum(reg['things'][k]['per_cell'] for k in trees)
    shape = {'lo': 0.0, 'hi': 500.0, 'r': 100.0, 'foot': [[0, 0, 0], [10, 0, 0], [0, 10, 0]]}
    of = lambda k: {'key': k, 'model': 'x\\%s.nif' % k, 'type': 'TREE', 'edid': k, 'family': 'tree', 'shape': shape}
    r2, m2 = worlddress.with_palette(reg, {}, {'A': 2, 'B': 1}, 'replace', of)
    got = r2['things']
    assert not any(k in got for k in trees) and set(k for k, t in got.items() if t['family'] == 'tree') == {'A', 'B'}
    assert abs(got['A']['per_cell'] - tree_tot * 2 / 3) < 0.01 and abs(got['B']['per_cell'] - tree_tot / 3) < 0.01
    assert abs(sum(t['per_cell'] for t in got.values() if t['family'] == 'rock') - rocks) < 1e-6
    assert m2['x\\A.nif'] is shape
    r3, _m3 = worlddress.with_palette(reg, {}, {'A': 4}, 'add', of)
    assert all(k in r3['things'] for k in trees) and r3['things']['A']['per_cell'] == 4
    # all: the palette in place of everything, shares of the region's whole number; a scale range; a family named
    every = sum(t['per_cell'] for t in reg['things'].values())
    r4, _m4 = worlddress.with_palette(reg, {}, {'A': 3, 'G': {'share': 1, 'scale': '2.5-3.2'},
                                                 'C': {'weight': 6, 'family': 'rock'}}, 'all', of)
    got = r4['things']
    assert set(got) == {'A', 'G', 'C'} and got['C']['family'] == 'rock', got.keys()
    assert abs(sum(t['per_cell'] for t in got.values()) - every) < 0.01 and abs(got['C']['per_cell'] - every * 0.6) < 0.01
    assert got['G']['scale'] == [2.85, 0.175] and got['A']['scale'][0] == 1.0
    # a big rock (a mountain cliff) is kept at least 0.6 of its own reach from the next: its own size, not a pebble's
    big = dict(shape, r=3000.0)
    r5, _m5 = worlddress.with_palette(reg, {}, {'M': {'weight': 1, 'family': 'rock'}}, 'replace',
                                      lambda k: dict(of(k), shape=big, family='rock'))
    assert r5['things']['M']['near'] >= 1800, r5['things']['M']['near']
    try:
        worlddress.palette_entry({'family': 'fish'})
        assert False
    except ValueError:
        pass


def measure_dress_save(count=300000, side=30):
    """Not a test (run by name): Save time and plugin size for `count` dressed things over a side x side world, against
    the same world undressed. The things are spread evenly (the Writer's cost is per thing, not per cell)."""
    import array
    import edits
    import espwrite
    import relief
    import worlddress
    with _Home() as H:
        server = H.server
        g = server.GD
        out = H.out
        n = side * 32 + 1
        relief.write('mw', {'cols': side, 'rows': side, 'x0': -(side // 2), 'y0': -(side // 2), 'water': -1000.0},
                     array.array('f', [0.0]) * (n * n))
        tree = next(k for k, t in _learnt()['regions'][next(iter(_learnt()['regions']))]['things'].items())
        per = count // (side * side)
        cells = {}
        x0 = -(side // 2)
        for i in range(side):
            for j in range(side):
                cx, cy = x0 + i, x0 + j
                cells[(cx, cy)] = [(0, [cx * 4096 + 64 + (k % 30) * 130, cy * 4096 + 64 + (k // 30) * 130, 0.0, 0.0, 0.0, k * 0.1],
                                    1.0 + (k % 7) * 0.05) for k in range(per)]
        t0 = time.time()
        worlddress.write('dm', {'bases': [tree], 'made': {}}, cells)
        write_s = time.time() - t0
        res = {}
        for dressed in (False, True):
            server.ED = edits.Edits()
            plc = {'kind': 'world', 'edid': 'MeasureW', 'name': 'M', 'size': side, 'height': 0.0, 'water': -1000.0,
                   'like': None, 'ltex': None, 'relief': 'mw'}
            if dressed:
                plc['dress'] = 'dm'
            server.ED.apply('w', {'+C000900': plc})
            name = 'Measure%d.esp' % dressed
            t0 = time.time()
            espwrite.Writer(g, server.ED, name, out).write()
            res[dressed] = (time.time() - t0, os.path.getsize(os.path.join(out, name)))
        d = worlddress.load('dm')
        line = ('%d things (%d a cell, %d cells): dressing file %.1f MB written in %.1f s; Save %.1f s and %.1f MB undressed, '
                '%.1f s and %.1f MB dressed: +%.1f s, +%.1f MB (%.1f bytes a thing)' % (
                    d.count, per, side * side, os.path.getsize(worlddress.path_of('dm')) / 1048576.0, write_s,
                    res[False][0], res[False][1] / 1048576.0, res[True][0], res[True][1] / 1048576.0,
                    res[True][0] - res[False][0], (res[True][1] - res[False][1]) / 1048576.0,
                    (res[True][1] - res[False][1]) / float(d.count)))
        print('    ' + line)
        return line


def measure_dress_speed(side=24, learnt_dir=None):
    """Not a test (run by name): dressing speed and memory on a side x side cell relief world with the full learnt
    regions (DRESS_LEARNT: a cache folder holding landlearn-*.json), Marsh on the low ground and the Reach above."""
    import array
    import glob
    import json
    import landlearn
    import relief
    import worlddress
    import worlddressserve
    with _Home() as H:
        server = H.server
        g = server.GD
        src = learnt_dir or os.environ.get('DRESS_LEARNT')
        name = landlearn.cache_name(g, None)
        cand = [p for p in glob.glob(os.path.join(src, 'landlearn-*.json'))]
        full = None
        for p in [os.path.join(src, name)] + cand:
            if os.path.exists(p):
                with open(p, encoding='utf-8') as f:
                    full = json.load(f)
                break
        landlearn.save(full, os.path.join(H.out, 'cache', name))
        import landserve
        landserve._LEARN['name'] = None
        n = side * 32 + 1
        h = array.array('f', [0.0]) * (n * n)
        for j in range(n):
            for i in range(n):
                h[j * n + i] = round((120 + 900 * max(0.0, math.sin(i / 90.0) * math.sin(j / 70.0)) + 60 * math.sin(i / 7.0 + j / 11.0)) / 8) * 8
        relief.write('sp', {'cols': side, 'rows': side, 'x0': -(side // 2), 'y0': -(side // 2), 'water': 0.0}, h)
        server.ED.apply('w', {'+C000900': {'kind': 'world', 'edid': 'SpeedW', 'name': 'Speed', 'size': side, 'height': 0.0,
                                           'water': 0.0, 'like': None, 'ltex': None, 'relief': 'sp'}})
        regs = full['regions']
        pick = lambda word: next(k for k, r in regs.items() if word in (r.get('name') or landlearn.region_name(r['edid'])))
        bands = [{'region': pick('Marsh'), 'to': 400, 'fade': 200, 'wade': 100}, {'region': pick('Reach'), 'from': 400, 'fade': 200}]
        pre = worlddressserve.dress_world({'world': '+C000900', 'bands': bands, 'seed': 1, 'preview': True})
        t0 = time.time()
        worlddressserve.dress_world({'world': '+C000900', 'bands': bands, 'seed': 1})
        got = worlddressserve.wait(limit=3000, every=0.5)
        took = time.time() - t0
        cells = side * side
        line = ('%d cells: %d things (%.1f a cell: %s) in %.1f s = %.2f s a 4 x 4 piece, %.0f things/s; preview said %d '
                '(%.1f s for its sample); file %.2f MB. a height-map world at this rate (8,558 land cells): ~%.0f min' % (
                    cells, got['things'], got['things'] / float(cells),
                    ', '.join('%s %d' % (b['name'], b['things']) for b in got['bands']), took, took / got['tiles'],
                    got['things'] / took, pre['things'], pre['sample_seconds'], got['file_bytes'] / 1048576.0,
                    took / cells * 8558 / 60))
        print('    ' + line)
        return line

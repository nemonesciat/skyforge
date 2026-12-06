"""Model Maker (modelkinds.py, modelserve.py, Tools › Model Maker, the make_model tool): every kind made at its sliders'
defaults, lows and highs passes nifmake's check; the same numbers make the same mesh; the hut's doorway is open to a
person and its collision; the painted pictures; made into a plugin: the mesh and its pictures kept, a Static record
with the model and its bounds, made again under the same name without a second record, saved. Temp folders only.
Imported by tests/run.py."""
import math
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

PAINTED = {'leaf': 'textures\\x\\leaf.dds', 'flower': 'textures\\x\\flower.dds', 'fish': 'textures\\x\\fish.dds',
           'sap': 'textures\\x\\sap.dds', 'egg': 'textures\\x\\egg.dds'}
BUDGET = {'round_hut': 6000, 'lily_pads': 4500, 'post': 600, 'platform': 4000, 'longhouse': 9000, 'stall': 2000,
          'drying_rack': 1500, 'counter': 400, 'hatchery': 16000}     # (triangles at the sliders' highest)


def test_modelmaker_every_kind_builds():
    import modelkinds
    import nif
    import nifmake
    for k in modelkinds.kinds():
        lo = {p['id']: p['min'] for p in k['params']}
        hi = {p['id']: p['max'] for p in k['params']}
        for params in ({}, lo, hi, {'seed': 4242}):
            shapes, solids, p, t = modelkinds.make(k['id'], params, painted=PAINTED)
            data = nifmake.build(k['id'], shapes, solids)
            assert nifmake.check(data, shapes, solids) == [], (k['id'], params, nifmake.check(data, shapes, solids))
            tris = sum(len(s['i']) // 3 for s in nif.mesh_from_nif(data))
            assert 0 < tris <= BUDGET[k['id']], (k['id'], params, tris)
        # (the same numbers: the same mesh; another seed: another)
        a = nifmake.build('a', *modelkinds.make(k['id'], painted=PAINTED)[:2])
        b = nifmake.build('a', *modelkinds.make(k['id'], painted=PAINTED)[:2])
        c = nifmake.build('a', *modelkinds.make(k['id'], {'seed': 99}, painted=PAINTED)[:2])
        assert a == b and a != c, k['id']
    # numbers held to their sliders; an unknown kind, slider, slot or a word for a number refused
    p = modelkinds.settle('round_hut', {'radius': 99999, 'door_width': -5})[0]
    assert p['radius'] == 320 and p['door_width'] == 60
    for bad in (('cottage', {}, {}), ('round_hut', {'chimney': 1}, {}), ('round_hut', {}, {'door': 'x.dds'}),
                ('round_hut', {'radius': 'big'}, {}), ('round_hut', {'radius': float('nan')}, {})):
        try:
            modelkinds.settle(*bad)
            raise AssertionError('took %r' % (bad,))
        except modelkinds.KindError:
            pass
    # a painted slot needs its picture; a texture typed without its folder gets it
    try:
        modelkinds.make('lily_pads')
        raise AssertionError('made pads without their pictures')
    except modelkinds.KindError:
        pass
    assert modelkinds.settle('post', textures={'wood': 'architecture/x.dds'})[1]['wood'] == 'textures\\architecture\\x.dds'


def test_modelmaker_hut_doorway_and_pictures():
    import modelkinds
    shapes, solids, p, t = modelkinds.make('round_hut', {'door_width': 90, 'door_height': 150})
    R, dh, at = p['radius'], p['door_height'], math.radians(p['door_at'])
    # (nothing drawn in the doorway below the door's top, between the frame's posts: a person walks in)
    half = 90 / 2.0 / R * 0.8
    for s in shapes:
        P, T = s['p'], s['i']
        for k in range(0, len(T), 3):
            c = [sum(P[3 * T[k + j] + a] for j in range(3)) / 3 for a in range(3)]
            r, ang = math.hypot(c[0], c[1]), math.atan2(c[1], c[0])
            d = math.atan2(math.sin(ang - at), math.cos(ang - at))
            assert not (R - 14 < r < R + 3 and abs(d) < half and 5 < c[2] < dh - 5), (s['tex'], c)
    assert dh >= 128 + 10                                       # (a person's head clears the lintel)
    # its collision: wall pieces, the wall over the door, the floor, the roof
    assert [s['material'] for s in solids][-2:] == ['wood', 'grass'] and len(solids) >= 10
    # painted pictures: a green leaf, opaque; a flower with see-through round its petal and an opaque heart
    w, h, px = modelkinds.paint('lily_pads', 'leaf', 3)
    assert (w, h, len(px)) == (256, 256, 256 * 256 * 4) and all(a == 255 for a in px[3::4])
    mean = [sum(px[c::4]) / (w * h) for c in range(3)]
    assert mean[1] > mean[0] and mean[1] > mean[2], mean
    w, h, px = modelkinds.paint('lily_pads', 'flower', 3)
    assert (w, h) == (256, 128)
    left = [px[(y * w + x) * 4 + 3] for y in range(h) for x in range(w // 2)]
    right = [px[(y * w + x) * 4 + 3] for y in range(h) for x in range(w // 2, w)]
    assert 0 in left and 255 in left and all(a == 255 for a in right)
    assert modelkinds.paint('round_hut', 'wall', 1) is None


def test_modelmaker_parts_dirt_and_sculpting():
    """Several parts in one model, placed, turned and scaled; a texture drawn bigger; dirt at the foot; each brush does
    what it says where it went, and nothing elsewhere; steps done again make the same mesh."""
    import modelkinds
    import nifmake
    hut = {'kind': 'round_hut'}
    one = modelkinds.compose({'parts': [hut]})
    two = modelkinds.compose({'parts': [hut, {'kind': 'post', 'at': [400, 0, 0], 'rz': 90, 'scale': 2}]})
    assert len(two[1]) == len(one[1]) + 1 and len(two[3]) == 2
    bx = two[3][1]
    assert 380 < (bx[0] + bx[3]) / 2 < 420 and bx[5] > 2 * 220 * 0.9, bx          # (moved, and twice as tall)
    assert two[3][0] == one[3][0]
    # a texture drawn twice as big: its picture's coordinates halved
    big = modelkinds.compose({'parts': [dict(hut, uv={'wall': 2})]})[0]
    wall = lambda sh: next(s for s in sh if s['tex'].endswith('thatch02.dds'))
    a, b = wall(one[0])['uv'], wall(big)['uv']
    assert max(abs(x) for x in b) < max(abs(x) for x in a) * 0.6
    # dirt: corners near the foot darker, the top untouched
    d = modelkinds.compose({'parts': [hut], 'dirt': {'height': 80, 'strength': 1}})[0]
    w = wall(d)
    low = [w['c'][4 * k] for k in range(len(w['p']) // 3) if w['p'][3 * k + 2] < 5]
    high = [w['c'][4 * k] for k in range(len(w['p']) // 3) if w['p'][3 * k + 2] > 150]
    assert low and max(low) < 0.8 and min(high) == 1.0, (max(low), min(high))
    # each brush where it went: a point on the hut's wall (+x side, half way up) and one far round it
    R, H = 180.0, 200.0
    at, far = [R, 0.0, H / 2], [-R, 0.0, H / 2]

    def near_x(sh, pt, r=30):
        out = []
        for s in sh:
            P = s['p']
            out += [P[k:k + 3] for k in range(0, len(P), 3) if abs(P[k] - pt[0]) < r and abs(P[k + 1] - pt[1]) < r and abs(P[k + 2] - pt[2]) < r]
        return out
    base = sorted(map(tuple, near_x(one[0], far)))
    # (the wall's corner nearest the brush, found once: the same corner after each brush)
    wi = next(i for i, s in enumerate(one[0]) if s['tex'].endswith('thatch02.dds'))
    P0 = one[0][wi]['p']
    k0 = min(range(0, len(P0), 3), key=lambda k: sum((P0[k + a] - at[a]) ** 2 for a in range(3)))
    for brush, test in (('push', lambda v: math.hypot(v[0], v[1]) > math.hypot(P0[k0], P0[k0 + 1]) + 8),
                        ('pull', lambda v: math.hypot(v[0], v[1]) < math.hypot(P0[k0], P0[k0 + 1]) - 8),
                        ('droop', lambda v: v[2] < P0[k0 + 2] - 8)):
        sh = modelkinds.compose({'parts': [hut], 'steps': [{'brush': brush, 'points': [at], 'radius': 50, 'strength': 15}]})[0]
        assert test(sh[wi]['p'][k0:k0 + 3]), (brush, P0[k0:k0 + 3], sh[wi]['p'][k0:k0 + 3])
        assert sorted(map(tuple, near_x(sh, far))) == base, brush + ' reached the far side'
        assert nifmake.check(nifmake.build('x', sh, one[1]), sh, one[1]) == [], brush
    rough = modelkinds.compose({'parts': [hut], 'steps': [{'brush': 'noise', 'points': [at], 'radius': 50, 'strength': 15}]})[0]
    smooth = modelkinds.compose({'parts': [hut], 'steps': [{'brush': 'noise', 'points': [at], 'radius': 50, 'strength': 15},
                                                           {'brush': 'smooth', 'points': [at], 'radius': 60, 'strength': 1},
                                                           {'brush': 'smooth', 'points': [at], 'radius': 60, 'strength': 1}]})[0]
    spread = lambda sh: (lambda xs: max(xs) - min(xs))([math.hypot(x, y) for x, y, z in near_x(sh, at, 25) if 60 < z < 140])
    assert spread(smooth) < spread(rough), (spread(smooth), spread(rough))
    flat = modelkinds.compose({'parts': [hut], 'steps': [{'brush': 'noise', 'points': [at], 'radius': 50, 'strength': 15},
                                                         {'brush': 'flatten', 'points': [at], 'radius': 60, 'strength': 1}]})[0]
    assert spread(flat) < spread(rough)
    # grab: the corner nearest the roof's tip lifted 40, the eaves left where they were
    tip = max((v for s in one[0] for v in [s['p'][k:k + 3] for k in range(0, len(s['p']), 3)]), key=lambda v: v[2])
    up = modelkinds.compose({'parts': [hut], 'steps': [{'brush': 'grab', 'points': [tip], 'radius': 0, 'move': [0, 0, 40]}]})[0]
    assert abs(max(z for s in up for z in s['p'][2::3]) - (tip[2] + 40)) < 1e-3
    # the same steps: the same mesh
    st = [{'brush': 'push', 'points': [at, [R, 40, H / 2]], 'radius': 40, 'strength': 5}]
    assert nifmake.build('x', modelkinds.compose({'parts': [hut], 'steps': st})[0]) == \
        nifmake.build('x', modelkinds.compose({'parts': [hut], 'steps': st})[0])
    for bad in ([{'brush': 'melt', 'points': [at]}], [{'brush': 'push', 'points': []}], [{'brush': 'push', 'points': [[1, 2]]}],
                [{'brush': 'push', 'points': [at], 'radius': 'big'}]):
        try:
            modelkinds.compose({'parts': [hut], 'steps': bad})
            raise AssertionError('took %r' % bad)
        except modelkinds.KindError:
            pass
    for bad in ({'parts': []}, {'parts': [hut] * 30}, {'parts': [dict(hut, at=[0, 0])]}):
        try:
            modelkinds.compose(bad)
            raise AssertionError('took %r' % bad)
        except modelkinds.KindError:
            pass
    # a hut on stilts: a deck 120 up, the hut on it, a ramp (a platform with a rise) from the ground to the deck's edge,
    # its deck's collision sloped with it, no posts where it lies on the ground
    stilts = {'parts': [{'kind': 'platform', 'params': {'length': 512, 'width': 512, 'height': 120}},
                        dict(hut, at=[0, 0, 120]),
                        {'kind': 'platform', 'params': {'length': 320, 'width': 112, 'height': 0, 'rise': 120},
                         'at': [0, -412, 0], 'rz': 90}]}
    sh, so, _r, boxes = modelkinds.compose(stilts)
    assert nifmake.check(nifmake.build('x', sh, so), sh, so) == []
    ramp = boxes[2]
    assert ramp[1] < -500 and -270 < ramp[4] < -240 and 110 < ramp[5] < 125, ramp        # (along -y, up to the deck)
    flat = modelkinds.make('platform', {'length': 320, 'width': 112, 'height': 0})[1]
    up = modelkinds.make('platform', {'length': 320, 'width': 112, 'height': 0, 'rise': 120})[1]
    deck = nifmake.solid_points(up[0])
    assert max(z for x, y, z in deck if x > 0) > 110 and max(z for x, y, z in deck if x < 0) < 10
    assert len(flat) == 1 and len(up) == 5 and modelkinds.settle('platform', {})[0]['rise'] == 0


def test_modelmaker_longhouse_stall_and_rack():
    """A long house's doorways open (nothing drawn or solid in them, one end or both); a stall's counter solid only in
    its boards (open behind it, where its keeper stands); a drying rack's fish and net see-through round their edges and
    walked through; the painted fish cut out round its edge."""
    import modelkinds
    import nifmake

    def blocked(shapes, solids, pt):
        x, y, z = pt
        mid = lambda s, t, a: sum(s['p'][3 * s['i'][t + c] + a] for c in range(3)) / 3.0        # (a triangle's middle)
        drawn = any(abs(mid(s, t, 0) - x) < 20 and abs(mid(s, t, 1) - y) < 20 and abs(mid(s, t, 2) - z) < 20
                    for s in shapes for t in range(0, len(s['i']), 3))
        solid = any(all(a - 1e-6 <= v <= b + 1e-6 for a, b, v in zip(so['box'][:3], so['box'][3:], pt)) if 'box' in so else
                    all(nifmake._dot(pl[:3], pt) + pl[3] <= 1e-6 for pl in nifmake.convex_planes(so['points'])[0])
                    for so in solids)
        return drawn, solid
    for doors in (1, 2):
        sh, so, p, _t = modelkinds.make('longhouse', {'doors': doors})
        L = p['length']
        assert blocked(sh, so, (L / 2.0, 0.0, 80.0)) == (False, False)               # (the +x door, always)
        assert blocked(sh, so, (-L / 2.0, 0.0, 80.0)) == ((False, False) if doors == 2 else (True, True))
        assert blocked(sh, so, (0.0, p['width'] / 2.0, 80.0))[1]                      # (a long wall: solid)
        assert nifmake.check(nifmake.build('x', sh, so), sh, so) == []
    sh, so, p, _t = modelkinds.make('stall')
    yf, Hc = -p['depth'] / 2.0, p['counter_height']
    assert blocked(sh, so, (0.0, yf + 20.0, Hc - 2.0))[1]                              # (its top: solid)
    assert not blocked(sh, so, (0.0, yf + 70.0, 40.0))[1]                              # (behind it: open)
    assert not blocked(sh, so, (0.0, 0.0, Hc + 40.0))[1]                               # (over it, under the awning)
    sh, so, p, _t = modelkinds.make('drying_rack', painted=PAINTED)
    see = [s for s in sh if s.get('alpha')]
    assert len(see) == 2 and all(s.get('double') for s in see)                         # (the fish, the net)
    assert len(so) == 5                                                                  # (four legs and the top pole)
    w, h, px = modelkinds.paint('drying_rack', 'fish', 3)
    alpha = px[3::4]
    assert (w, h) == (128, 256) and alpha[0] == 0 and alpha[(h // 2) * w + w // 2] == 255
    assert modelkinds.painted_cut('drying_rack', 'fish') == 128
    # a counter: its boards solid, open behind it, its shelf rack against the wall behind
    sh, so, p, _t = modelkinds.make('counter')
    assert blocked(sh, so, (0.0, 20.0, p['height'] - 2.0))[1] and not blocked(sh, so, (0.0, p['depth'] + 30.0, 40.0))[1]
    assert blocked(sh, so, (0.0, p['depth'] + p['gap'] + 17.0, 60.0))[1]
    assert len(modelkinds.make('counter', {'shelf': 0})[1]) == 4
    # a hatchery: the sap glows (its picture its own glow) and is walked through, as the eggs; the rims, roots and
    # stones are solid; every solid closes; the sap and egg pictures painted
    sh, so, p, _t = modelkinds.make('hatchery', painted=PAINTED)
    sap = [s for s in sh if s['tex'] == PAINTED['sap']]
    assert len(sap) == 1 and sap[0]['glow'] == PAINTED['sap'] and sap[0]['glow_mult'] == p['glow']
    assert len(so) == p['pools'] * 8 + p['roots'] * 8 + p['stones']
    assert nifmake.check(nifmake.build('x', sh, so), sh, so) == []
    assert not blocked([], so, (0.0, 0.0, 9.0))[1]                                     # (in the middle pool's sap)
    centres = [(sum(q[0] for q in nifmake.solid_points(x)) / len(nifmake.solid_points(x)),
                sum(q[1] for q in nifmake.solid_points(x)) / len(nifmake.solid_points(x))) for x in so[:p['pools'] * 8]]
    rims = [(sum(c[0] for c in centres[k:k + 8]) / 8, sum(c[1] for c in centres[k:k + 8]) / 8) for k in range(0, len(centres), 8)]
    assert sum(1 for c in rims if math.hypot(*c) > p['radius'] * 0.3) == p['pools'] - 1, rims   # (each rim round its own pool)
    for slot in ('sap', 'egg'):
        w, h, px = modelkinds.paint('hatchery', slot, 5)
        assert w == h and min(px[3::4]) == 255 and modelkinds.painted_cut('hatchery', slot) is None


def test_modelmaker_make_into_plugin():
    import agenttools
    import assets
    import edits
    import espwrite
    import gamedata
    import home
    import modelserve
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-modelmaker-')
    keep = (assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    home.BACKUPS, home.HOME = os.path.join(out, 'backups'), out
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'MakerTest.esp'
    bs = chr(92)
    try:
        kinds = modelserve.kinds()
        assert [k['id'] for k in kinds['kinds']] == ['round_hut', 'lily_pads', 'post', 'platform', 'longhouse', 'stall',
                                                'drying_rack', 'counter', 'hatchery'] and kinds['recipes'] == []
        # the preview: drawn as the Render Window reads it, its hulls, its painted pictures kept for the view only
        pv = modelserve.preview({'kind': 'lily_pads', 'params': {'count': 3}})
        assert pv['shapes'] and pv['hulls'] == [] and pv['check'] == [] and pv['missing'] == []
        assert pv['recipe']['parts'][0]['params']['count'] == 3 and len(pv['boxes']) == 1
        assert any(s['tex'].startswith(modelserve.PREVIEW) for s in pv['shapes'])
        hv = modelserve.preview({'kind': 'round_hut', 'params': {'radius': 150}})
        assert len(hv['hulls']) == hv['solids'] and hv['bounds'][3] > 150 and hv['missing'] == []
        assert server.ED.meta.get('$assets') is None                       # (a preview keeps nothing)
        # made: the mesh and its pictures kept with the plugin, a Static using it with the mesh's bounds
        for bad in ('', '1Hut', 'my hut'):
            try:
                modelserve.make({'kind': 'round_hut', 'name': bad})
                raise AssertionError('named %r' % bad)
            except ValueError:
                pass
        got = modelserve.make({'kind': 'lily_pads', 'name': 'TestPads', 'params': {'count': 4}})
        assert got['model'] == 'MakerTest' + bs + 'TestPads.nif' and got['edid'] == 'TestPads' and got['solids'] == 0
        mesh = 'meshes' + bs + got['model']
        assert assets.staged(mesh)[:20] == b'Gamebryo File Format'
        for tex in got['painted']:
            assert tex.startswith('textures' + bs + 'MakerTest' + bs + 'TestPads_') and assets.staged(tex)[:4] == b'DDS '
        have = {x.lower() for x in server.ED.meta['$assets']}
        assert mesh.lower() in have and all(t.lower() in have for t in got['painted'])
        e = server.ED.records['%' + got['key']]
        assert e['MODL']['path'] == got['model'] and len(e['MODL']['obnd']) == 6, e['MODL']
        hut = modelserve.make({'kind': 'round_hut', 'name': 'TestHut'})
        assert hut['solids'] >= 10 and hut['key'] != got['key']
        n = len(server.ED.records)
        again = modelserve.make({'kind': 'round_hut', 'name': 'TestHut', 'params': {'roof_rise': 250}})
        assert again['key'] == hut['key'] and again.get('again') and len(server.ED.records) == n
        assert assets.staged('meshes' + bs + hut['model']) != assets.staged(mesh)
        assert [r['name'] for r in modelserve.recipes()] == ['TestHut', 'TestPads']
        assert modelserve.recipes()[0]['parts'][0]['params']['roof_rise'] == 250
        # a texture neither the game nor the plugin has: refused, nothing kept
        try:
            modelserve.make({'kind': 'post', 'name': 'TestPost', 'textures': {'wood': 'textures' + bs + 'nothing' + bs + 'here.dds'}})
            raise AssertionError('made with a missing texture')
        except ValueError as ex:
            assert 'here.dds' in str(ex)
        # textures to choose from: colour textures only, with pictures; kinds of one's own kept and listed
        found = modelserve.textures({'q': 'farmhouse thatch'})['textures']
        assert 'textures' + bs + 'architecture' + bs + 'farmhouse' + bs + 'thatch02.dds' in found
        assert not any(t.endswith('_n.dds') for t in found)
        pic = modelserve.texture_picture({'path': found[0], 'size': 64})
        assert pic['png'] and max(pic['w'], pic['h']) <= 64
        assert modelserve.texture_picture({'path': 'textures' + bs + 'none.dds'})['png'] is None
        two = {'parts': [{'kind': 'round_hut'}, {'kind': 'post', 'at': [260, 0, 0]}], 'dirt': {'strength': 0.5}}
        kept = modelserve.own_kind_save({'label': 'Hut and post', 'recipe': two})['own']
        assert [o['label'] for o in kept] == ['Hut and post'] and len(kept[0]['recipe']['parts']) == 2
        assert modelserve.kinds()['own'][0]['recipe']['dirt']['strength'] == 0.5
        assert modelserve.own_kind_delete({'label': 'Hut and post'})['own'] == []
        # several parts made into one model: one mesh, each part's collision
        both = modelserve.make(dict(two, name='TestHutPost'))
        assert both['solids'] == hut['solids'] + 1
        n = len(server.ED.records)
        # the agent's tool: the kinds listed without a kind; try_only keeps nothing; made with a record
        class Agent:
            srv = server
        listed = agenttools.x_make_model(Agent())
        assert {k['kind'] for k in listed['kinds']} == {'round_hut', 'lily_pads', 'post', 'platform', 'longhouse', 'stall', 'drying_rack', 'counter',
                                                            'hatchery'}
        tried = agenttools.x_make_model(Agent(), kind='platform', params={'length': 256}, try_only=True)
        assert tried['check'] == [] and tried['solids'] >= 3 and len(server.ED.records) == n
        made = agenttools.x_make_model(Agent(), kind='post', name='TestPost', params={'top': 1})
        assert made['key'] and made['edid'] == 'TestPost' and 'place_objects' in made['use']
        # saved: the Statics carry their models and bounds
        espwrite.Writer(g, server.ED, 'MakerTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'MakerTest.esp')])
        try:
            by = {g2.edid(f): f for f in g2.forms if f >> 24 == len(g2.plugins) - 1}
            for edid in ('TestPads', 'TestHut', 'TestPost', 'TestHutPost'):
                i, rec = g2.forms[by[edid]]
                assert rec.tag == 'STAT'
                f = g2.plugins[i].fields(rec)
                assert f['MODL'].rstrip(b'\0').decode().lower() == ('makertest' + bs + edid + '.nif').lower(), f['MODL']
                ob = struct.unpack('<6h', f['OBND'])
                assert ob[3] > ob[0] and ob[4] > ob[1], (edid, ob)
        finally:
            for p in g2.plugins:
                p.close()
    finally:
        assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED = keep

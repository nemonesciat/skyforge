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

PAINTED = {'leaf': 'textures\\x\\leaf.dds', 'flower': 'textures\\x\\flower.dds'}
BUDGET = {'round_hut': 6000, 'lily_pads': 4500, 'post': 600, 'platform': 4000}     # (triangles at the sliders' highest)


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
        assert [k['id'] for k in kinds['kinds']] == ['round_hut', 'lily_pads', 'post', 'platform'] and kinds['recipes'] == []
        # the preview: drawn as the Render Window reads it, its hulls, its painted pictures kept for the view only
        pv = modelserve.preview({'kind': 'lily_pads', 'params': {'count': 3}})
        assert pv['shapes'] and pv['hulls'] == [] and pv['check'] == [] and pv['missing'] == [] and pv['params']['count'] == 3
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
        assert modelserve.recipes()[0]['params']['roof_rise'] == 250
        # a texture neither the game nor the plugin has: refused, nothing kept
        try:
            modelserve.make({'kind': 'post', 'name': 'TestPost', 'textures': {'wood': 'textures' + bs + 'nothing' + bs + 'here.dds'}})
            raise AssertionError('made with a missing texture')
        except ValueError as ex:
            assert 'here.dds' in str(ex)
        # the agent's tool: the kinds listed without a kind; try_only keeps nothing; made with a record
        class Agent:
            srv = server
        listed = agenttools.x_make_model(Agent())
        assert {k['kind'] for k in listed['kinds']} == {'round_hut', 'lily_pads', 'post', 'platform'}
        tried = agenttools.x_make_model(Agent(), kind='platform', params={'length': 256}, try_only=True)
        assert tried['check'] == [] and tried['solids'] >= 3 and len(server.ED.records) == n
        made = agenttools.x_make_model(Agent(), kind='post', name='TestPost', params={'top': 1})
        assert made['key'] and made['edid'] == 'TestPost' and 'place_objects' in made['use']
        # saved: the Statics carry their models and bounds
        espwrite.Writer(g, server.ED, 'MakerTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'MakerTest.esp')])
        try:
            by = {g2.edid(f): f for f in g2.forms if f >> 24 == len(g2.plugins) - 1}
            for edid in ('TestPads', 'TestHut', 'TestPost'):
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

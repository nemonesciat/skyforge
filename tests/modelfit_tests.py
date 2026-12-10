"""Spots, light points and glow on made models (modelfit.py; Model Maker and Import a model, 10 Dec 2026): a post made
with a sit spot becomes Furniture with the spot in its mesh and its record, one with a light point a Light with the
mesh's AttachLight and the point's colour, and glow spots paint a glow map only round themselves. Saved into a temp
plugin and read back. Temp folders only, removed after. Imported by tests/run.py."""
import math
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_model_fit_spots_light_and_glow():
    import assets
    import dds
    import edits
    import espwrite
    import gamedata
    import home
    import modelfit
    import modelserve
    import nifmake
    import nifwrite
    import server
    from run import game
    # (checked and held to its ranges)
    fit = modelfit.clean({'spots': [{'p': [0, 10, 34], 'kind': 'sit', 'facing': 450, 'sides': ['left', 'front', 'nope']}],
                          'lights': [{'p': [0, 0, 120], 'colour': '#40ff80', 'radius': 99999}],
                          'glows': [{'p': [0, 0, 150], 'size': 10, 'colour': [255, 40, 0], 'bright': 3}]})
    assert fit['spots'][0]['facing'] == 90 and fit['spots'][0]['sides'] == ['front', 'left']
    assert fit['lights'][0]['colour'] == [64, 255, 128] and fit['lights'][0]['radius'] == 4096
    for bad in ({'spots': [{'p': [0, 0], 'kind': 'sit'}]}, {'spots': [{'p': [0, 0, 0], 'kind': 'dance'}]},
                {'spots': [{'p': [0, 0, 0], 'sides': []}]}, {'lights': [{'p': [0, 0, 0]}, {'p': [1, 1, 1]}]}):
        try:
            modelfit.clean(bad)
            raise AssertionError('took %r' % bad)
        except modelfit.FitError:
            pass
    assert modelfit.record_kind(fit) == 'FURN' and modelfit.record_kind({'lights': fit['lights']}) == 'LIGH'
    m = modelfit.markers(fit)
    assert abs(m[0]['heading'] - math.pi / 2) < 1e-6 and m[0]['anim'] == 1 and m[0]['entry'] == 1 + 8
    rows, mn = modelfit.furniture(fit)
    assert rows == [{'type': 1, 'points': 9, 'disabled': 0, 'keyword': ''}] and mn == 0x40000001
    # glow: painted only round the spot (the box's top face, z 150; its sides below stay dark)
    box = nifmake.box(-20, -20, 0, 20, 20, 150, 'textures\\clutter\\common\\woodplanks01.dds')
    pics = modelfit.glow_picture([box], fit['glows'], 128)
    assert list(pics) == [0]
    px = pics[0]
    lit = sum(1 for i in range(3, len(px), 4) if px[i])
    assert 0 < lit < 128 * 128 // 3, lit
    assert max(px[0::4]) == 255 and max(px[2::4]) == 0          # (its colour: red, no blue)
    far = modelfit.glow_picture([box], [{'p': [500, 500, 500], 'size': 10, 'colour': [255, 255, 255]}], 64)
    assert far == {}

    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-modelfit-')
    keep = (assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    home.BACKUPS, home.HOME = os.path.join(out, 'backups'), out
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'FitTest.esp'
    bs = chr(92)
    g2 = None
    try:
        # the preview carries the glow map (a path of its own for these glow spots) and the spots in its mesh
        post = {'kind': 'post', 'params': {'top': 1}}
        pv = modelserve.preview(dict(post, fit={'glows': [{'p': [0, 0, 100], 'size': 12}]}))
        glows = [s['glow'] for s in pv['shapes'] if s.get('glow')]
        assert glows and all(gl.startswith(modelserve.PREVIEW) for gl in glows) and assets.staged(glows[0])[:4] == b'DDS '
        assert pv['recipe']['fit']['glows'][0]['size'] == 12
        # a seat: Furniture copied from the game's chair, its spot in the mesh and the record
        seat = modelserve.make(dict(post, name='TestSeat', fit={'spots': [{'p': [0, -20, 40], 'kind': 'sit', 'facing': 180}]}))
        assert seat['kind'] == 'FURN' and seat['edid'] == 'TestSeat', seat
        data = assets.staged('meshes' + bs + seat['model'])
        back = nifmake.markers_of(data)
        assert len(back) == 1 and back[0]['p'] == (0.0, -20.0, 40.0) and abs(back[0]['heading'] - math.pi) < 1e-4
        # a lamp: a Light copied from the game's, the light at the mesh's AttachLight, its eyes glowing
        lamp = modelserve.make(dict(post, name='TestLamp', fit={'lights': [{'p': [0, 0, 90], 'colour': [255, 60, 20], 'radius': 256}],
                                                               'glows': [{'p': [0, 0, 100], 'size': 12, 'bright': 4}]}))
        assert lamp['kind'] == 'LIGH', lamp
        ld = assets.staged('meshes' + bs + lamp['model'])
        nodes = [b for b in nifwrite.read(ld).blocks if b.type == 'NiNode']
        assert [(b.f['name'], list(b.f['t'])) for b in nodes] == [('AttachLight', [0.0, 0.0, 90.0])]
        assert any(p.endswith('TestLamp_g.dds') for p in lamp['painted']), lamp['painted']
        gpic = assets.staged('textures' + bs + 'FitTest' + bs + 'TestLamp_g.dds')
        assert gpic[:4] == b'DDS '
        # made again with the light changed: the same record, its colour brought up to date
        again = modelserve.make(dict(post, name='TestLamp', fit={'lights': [{'p': [0, 0, 90], 'colour': [10, 20, 250], 'radius': 300}]}))
        assert again['key'] == lamp['key'] and again.get('again')
        # a Static asked for with spots: kept a Static; Furniture asked for without spots: refused
        st = modelserve.make(dict(post, name='TestPlain', record_kind='STAT', fit={'spots': [{'p': [0, 0, 40]}]}))
        assert st['kind'] == 'STAT'
        try:
            modelserve.make(dict(post, name='TestNoSeat', record_kind='FURN'))
            raise AssertionError('Furniture without a spot')
        except ValueError:
            pass
        # saved and read back
        espwrite.Writer(g, server.ED, 'FitTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'FitTest.esp')])
        by = {g2.edid(f): f for f in g2.forms if f >> 24 == len(g2.plugins) - 1}
        i, rec = g2.forms[by['TestSeat']]
        f = g2.plugins[i].fields(rec)
        assert rec.tag == 'FURN' and f['MODL'].rstrip(b'\0').decode().lower() == ('fittest' + bs + 'testseat.nif')
        assert struct.unpack('<I', f['MNAM'])[0] == 0x40000001 and struct.unpack('<HH', f['FNPR'][:4]) == (1, 1)
        i, rec = g2.forms[by['TestLamp']]
        f = g2.plugins[i].fields(rec)
        assert rec.tag == 'LIGH' and struct.unpack_from('<I', f['DATA'], 4)[0] == 300 and tuple(f['DATA'][8:11]) == (10, 20, 250)
        assert not struct.unpack_from('<I', f['DATA'], 12)[0] & 2           # (not carried)
        assert g2.forms[by['TestPlain']][1].tag == 'STAT'
    finally:
        if g2:
            for p in g2.plugins:
                p.close()
        assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


def test_model_import_asked_again_while_working():
    """A second ask while a job is working is answered at once and runs after it (Import a model had locked up for
    good: _start answered with job() while holding the job's lock, a plain Lock then; seen 10 Dec 2026)."""
    import threading
    import time
    import modelimport
    gate = threading.Event()
    ran = []
    modelimport._start('preview', lambda progress: (gate.wait(5), ran.append(1)))
    answer = []
    t = threading.Thread(target=lambda: answer.append(modelimport._start('preview', lambda progress: ran.append(2))))
    t.start()
    t.join(3)
    assert answer and answer[0]['queued'], 'the second ask did not come back'
    gate.set()
    for _ in range(50):
        if ran == [1, 2] and modelimport.job()['state'] == 'ready':
            break
        time.sleep(0.1)
    assert ran == [1, 2], ran

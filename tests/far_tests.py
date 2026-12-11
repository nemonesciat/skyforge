"""Far versions made from a static's own model (farmodel.py, farserve.py): about the triangles asked at each level, the
near model's outline kept (its bounds), textures and corner colours carried; the record names them (MNAM 4/8/16) with
Has distant LOD set, one Undo; Save writes them beside the plugin and the plugin's record points at them. Temp folders
only. Imported by tests/run.py."""
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_far_versions_from_the_near_model():
    import assets
    import edits
    import espwrite
    import farmodel
    import farserve
    import gamedata
    import home
    import nif
    import server
    from run import game
    g = game()
    bs = chr(92)
    out = tempfile.mkdtemp(prefix='skyforge-far-')
    keep = (assets.STAGE, assets.MADE, home.BACKUPS, server.ACTIVE, server.NEW_NAME)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'FarTest.esp'
    try:
        # the model itself: a game boulder
        near = g.read_file('meshes' + bs + 'landscape' + bs + 'rocks' + bs + 'rockl01.nif')
        fars = farmodel.make(near, budgets=(600, 200, 60), name='rockl01')
        tris = [farmodel.triangles(f) for f in fars]
        assert 400 <= tris[0] <= 800 and 120 <= tris[1] <= 280 and tris[2] <= 100, tris
        box = lambda d: [(min(v[a::3]), max(v[a::3])) for v in [sum((s['p'] for s in nif.mesh_from_nif(d) if not s.get('alpha')), [])] for a in range(3)]
        nb, fb = box(near), box(fars[0])
        for (a0, a1), (b0, b1) in zip(nb, fb):          # (the outline kept: within 8% of the near one's size)
            span = a1 - a0
            assert abs(a0 - b0) < 0.08 * span and abs(a1 - b1) < 0.08 * span, (nb, fb)
        ns = nif.mesh_from_nif(near)
        tex = {s['tex'].lower() for s in ns if not s.get('alpha')}
        assert {s['tex'].lower() for s in nif.mesh_from_nif(fars[0]) if not s.get('alpha')} <= tex
        # the feature: on a new static with that model
        k = server.record_blank({'type': 'STAT', 'edid': 'SkyforgeFarRock'})['key']
        server.record_edit({'key': k, 'set': {'MODL': 'landscape' + bs + 'rocks' + bs + 'rockl01.nif'}})
        n_undo = len(server.ED.undo)
        got = farserve.make_far({'key': k, 'detail': 'light'})
        assert len(server.ED.undo) == n_undo + 1, 'one Undo'
        assert [m['level'] for m in got['made']] == [4, 8, 16]
        e = server.ED.records['%' + k]
        for lv in (4, 8, 16):
            p = e['MNAM.%d' % lv]
            p = p['path'] if isinstance(p, dict) else p
            assert p.lower() == ('fartest' + bs + 'far' + bs + 'rockl01_%d.nif' % lv), p
            assert assets.staged('meshes' + bs + p) is not None
        assert e['_rflags'] & 0x8000
        # saved: the files beside the plugin, the record pointing at them
        espwrite.Writer(g, server.ED, 'FarTest.esp', out).write()
        assets.write_files(server.ED.meta.get('$assets'), out, [])
        for lv in (4, 8, 16):
            assert os.path.isfile(os.path.join(out, 'meshes', 'FarTest', 'far', 'rockl01_%d.nif' % lv))
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'FarTest.esp')])
        try:
            f = next(f for f in g2.forms if f >> 24 == len(g2.plugins) - 1 and g2.edid(f) == 'SkyforgeFarRock')
            i, rec = g2.forms[f]
            m = g2.plugins[i].fields(rec)['MNAM']
            first = m[:260].split(b'\0')[0].decode().lower()
            assert first == 'fartest' + bs + 'far' + bs + 'rockl01_4.nif', first
            assert rec.flags & 0x8000
        finally:
            for p in g2.plugins:
                p.close()
        # not a static: refused in a sentence
        k2 = server.record_blank({'type': 'MISC', 'edid': 'SkyforgeFarNot'})['key']
        try:
            farserve.make_far({'key': k2})
            raise AssertionError('a MISC got far versions')
        except ValueError as e:
            assert 'statics' in str(e)
    finally:
        assets.STAGE, assets.MADE, home.BACKUPS, server.ACTIVE, server.NEW_NAME = keep
        shutil.rmtree(out, ignore_errors=True)


def test_lod_stale_object_tiles_removed():
    """A world of one's own: an object tile Skyforge made earlier that a run no longer writes (nothing big enough stands
    in it now) is removed; one it didn't make is never touched; one it wrote stays."""
    import lodserve
    out = tempfile.mkdtemp(prefix='skyforge-lodstale-')
    try:
        d = os.path.join(out, 'meshes', 'terrain', 'mine', 'objects')
        os.makedirs(d)
        paths = {n: os.path.join(d, 'mine.4.%s.bto' % n) for n in ('0.0', '4.0', '8.0')}
        for p in paths.values():
            open(p, 'wb').write(b'x')
        made = {lodserve._norm(paths['0.0']): 'a', lodserve._norm(paths['4.0']): 'b'}
        n = lodserve._drop_stale_objects(made, {'folder': out, 'edid': 'Mine'}, {lodserve._norm(paths['4.0'])})
        assert n == 1 and not os.path.exists(paths['0.0']), n
        assert os.path.exists(paths['4.0']) and os.path.exists(paths['8.0'])     # (written now; not Skyforge's)
        assert lodserve._norm(paths['0.0']) not in made
    finally:
        shutil.rmtree(out, ignore_errors=True)

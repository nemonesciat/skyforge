"""A world of one's own finished as the game's are (worldmapserve.py, lodserve's own worlds): its world map data, map
markers, and its distant land, trees and far-off objects after Save. Everything goes into a temp folder; nothing is
written to the game's Data. Imported by tests/run.py."""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


class _Kept:
    """Server and module globals a test changes, put back after."""

    def __init__(self, *pairs):
        self.pairs = [(m, n, getattr(m, n)) for m, n in pairs]

    def back(self):
        for m, n, v in self.pairs:
            setattr(m, n, v)


def _fields(p, rec):
    import tes4
    return list(tes4.iter_subrecords(p.data(rec)))


def _base(gd, ent):
    i, f = gd.ref_fields(ent)
    return gd.to_global(i, struct.unpack_from('<I', f['NAME'])[0]) if 'NAME' in f else None


def test_world_map_fit():
    """fit() gives Tamriel's own map data back from Tamriel's land (x -57..61, y -43..50), and a small world a camera no
    lower than Solstheim's."""
    import worldmapserve
    tam = [(x, y) for x in (-57, 61) for y in (-43, 50)]
    m = worldmapserve.fit(tam)
    assert (m['nw_x'], m['nw_y'], m['se_x'], m['se_y']) == (-30, 15, 40, -40), m
    assert (m['cam_min'], m['cam_max'], m['cam_pitch']) == (50000.0, 80000.0, 50.0), m
    small = worldmapserve.fit([(x, y) for x in range(-4, 4) for y in range(-4, 4)])
    assert -4 <= small['nw_x'] <= small['se_x'] <= 3 and 3 >= small['nw_y'] >= small['se_y'] >= -4, small
    assert small['cam_min'] == 31000.0 and small['cam_max'] == 48000.0 and small['small_world'] is False


def test_own_world_map_markers_and_lod():
    """An 8 x 8 world of one's own with a tree, a rock with a far-off model and a map marker: map fitted, saved into a
    temp plugin, read back (WRLD MNAM / ONAM / DATA, the marker as the game's), then World › Generate LOD for the saved
    world: lodsettings, land at levels 4 and 8 (level-4 water segmented), Tamriel's tree billboards under the world's
    name with the tree at its runtime form ID, the rock's object tiles (nifwrite reads them back byte for byte)."""
    import edits
    import espwrite
    import gamedata
    import home
    import lodgen
    import lodserve
    import nif
    import nifwrite
    import objlod
    import server
    import tes4
    import treelod
    import worldmapserve
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    data = os.path.join(out, 'Data')
    os.makedirs(data)
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'plugin_path'), (server, 'RECOVERY'), (home, 'HOME'), (home, 'BACKUPS'), (lodserve, '_slots'))
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'OwnMap.esp', None
        server.plugin_path = lambda name, lo='current': os.path.join(data, name) if os.path.isfile(os.path.join(data, name)) else None
        wk = server.new_world({'name': 'Own Map Land', 'size': 8, 'height': 0, 'water': 64})['key']     # (water over the land: level-4 water)
        edid = server.ED.places[wk]['edid']
        types = treelod.game_index(g, 'Tamriel')[0]
        tree = sorted(types)[0]
        models = objlod.lod_models(g)
        def solid(m):
            try:
                return any(not pt['alpha'] for pt in objlod.parts(g.read_file(objlod.mesh_path(m))))
            except (KeyError, OSError, ValueError):
                return False
        rock = next(f for f in sorted(models) if models[f][0] and models[f][1] and solid(models[f][0]) and solid(models[f][1]))
        cell = wk + '|0,0'
        server.place({'cell': cell, 'items': [{'base': g.key(tree), 'p': [1000, 1000, 0, 0, 0, 0]},
                                              {'base': g.key(rock), 'p': [2500, 3000, 0, 0, 0, 0.5]}]})
        # a marker: refused without a name, or past the world's edge
        for bad in ({'world': wk, 'p': [0, 0, 0]}, {'world': wk, 'p': [99999, 0, 0], 'name': 'Far'},
                    {'world': wk, 'p': [0, 0, 0], 'name': 'X', 'type': 'Spaceport'}):
            try:
                worldmapserve.map_marker(bad)
                raise AssertionError('took %r' % bad)
            except ValueError:
                pass
        got = worldmapserve.map_marker({'world': wk, 'p': [1500, 1200, 0], 'name': 'Test Camp', 'type': 'Camp', 'visible': True})
        e = server.ED.new[got['key']]
        assert e['base'] == 'Skyrim.esm:000010' and e['props']['marker'] == {'name': 'Test Camp', 'type': 5, 'flags': 1}
        # before Save: the land and the rock; the tree waits for Save; the map not set yet
        s = lodserve.run(server, {'world': wk, 'check': True})
        assert s['own'] and not s['saved'] and s['cells'] == 64 and s['levels'] == [4, 8] and s['objects'] == 1, s
        assert s['trees'] == 0 and any('once it\'s saved' in n for n in s['notes']) and s['map'] is False, s
        try:
            worldmapserve.map_fit({'id': g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))})
            raise AssertionError('fitted the game\'s Tamriel')
        except ValueError:
            pass
        fit = worldmapserve.map_fit({'id': wk})['map']
        assert worldmapserve.has_map(server, wk) and server.ED.places[wk]['wprops']['nw_x'] == fit['nw_x']
        assert lodserve.run(server, {'world': wk, 'check': True})['map'] is True
        espwrite.Writer(g, server.ED, 'OwnMap.esp', data).write()
        mine = os.path.join(data, 'OwnMap.esp')
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [mine])
        try:
            w2 = next(w for w in g2.worlds() if g2.edid(w) == edid)
            p = g2.plugins[-1]
            wrld = dict(_fields(p, g2.forms[w2][1]))
            mn = struct.unpack('<2i4h3f', wrld['MNAM'])
            assert mn[2:6] == (fit['nw_x'], fit['nw_y'], fit['se_x'], fit['se_y']) and mn[6:] == (31000.0, 48000.0, 50.0), mn
            assert struct.unpack('<4f', wrld['ONAM']) == (1.0, 0.0, 0.0, 0.0) and wrld['DATA'][0] & 1 == 0
            # the marker as the game's: persistent, in the world's persistent cell, XMRK FNAM FULL TNAM, XLRT
            pc = g2.world_persistent[w2]
            marks = [(fid, ent) for fid, ent in g2.cell_refs.get(pc, {}).items()
                     if 'XMRK' in dict(_fields(g2.plugins[ent[0]], ent[1]))]
            assert len(marks) == 1, marks
            fid, ent = marks[0]
            mf = _fields(p, ent[1])
            tags = [t for t, _b in mf]
            d = dict(mf)
            assert ent[1].flags & tes4.PERSISTENT and struct.unpack('<I', d['NAME'])[0] == 0x10
            assert tags.index('XMRK') + 1 == tags.index('FNAM') and tags.index('FNAM') + 1 == tags.index('FULL') and \
                tags.index('FULL') + 1 == tags.index('TNAM'), tags
            assert d['FNAM'] == b'\x01' and d['TNAM'] == b'\x05\x00' and d['FULL'].rstrip(b'\0') == b'Test Camp'
            assert g2.to_global(len(g2.plugins) - 1, struct.unpack('<I', d['XLRT'])[0]) == g.from_key('Skyrim.esm:10F63C')
            # after Save: the world is the active file's own; Generate LOD makes all of it
            server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), 'OwnMap.esp', None
            lodserve._slots = lambda srv: {'ownmap.esp': ('full', 7)}
            wk2 = g2.key(w2)
            assert worldmapserve.is_own(server, wk2) and worldmapserve.has_map(server, wk2)
            s = lodserve.run(server, {'world': wk2, 'check': True})
            assert s['own'] and s['saved'] and s['cells'] == 64 and s['levels'] == [4, 8], s
            assert s['trees'] == 1 and s['tree_tiles'] == 1 and s['objects'] == 1, s
            got = lodserve.run(server, {'world': wk2})
            assert got['tiles'] == 4 + 1 and got['tree_tiles'] == 1 and got['object_tiles'] == 2 and not got['backup'], got
            assert got['written'] == 5 * 3 + 1 + 3 + 2, got          # (land, lodsettings, .lst + atlas + .btt, .bto)
            st = lodgen.read_settings(open(os.path.join(data, lodgen.settings_path(edid)), 'rb').read())
            assert st == {'sw': (-4, -4), 'stride': 8, 'levels': [4, 8]}, st
            n4 = nif.Nif(open(os.path.join(data, lodgen.mesh_path(edid, 4, 0, 0)), 'rb').read())
            assert 'BSSubIndexTriShape' in n4.types and n4.strings == ['chunk', 'land', 'WATER'], (n4.types, n4.strings)
            assert os.path.isfile(os.path.join(data, lodgen.mesh_path(edid, 8, -4, -4)))
            # distant trees: Tamriel's types and atlas under this world's name, the tree at its runtime form ID
            rd = lambda rel: open(os.path.join(data, rel), 'rb').read()
            assert rd(treelod.lst_path(edid)) == bytes(g.read_file(treelod.lst_path('Tamriel')))
            assert len(rd(lodserve.tree_atlas_path(edid))) == len(g.read_file(lodserve.tree_atlas_path('Tamriel')))
            (ti, trees), = treelod.read_btt(rd(treelod.btt_path(edid, 0, 0)))
            tfid = next(f for c in g2.grid(w2).values() for f, en in g2.cell_refs.get(c, {}).items() if _base(g2, en) == tree)
            assert ti == types[tree] and len(trees) == 1 and trees[0][:2] == (1000.0, 1000.0)
            assert trees[0][5] == treelod.runtime_id(tfid, ('full', 7))
            # far-off objects: the rock at levels 4 and 8, segmented by cell at 4, and they lay back byte for byte
            for lv in (4, 8):
                b = rd(objlod.bto_path(edid, lv, 0, 0) if lv == 4 else objlod.bto_path(edid, lv, -4, -4))
                assert nifwrite.write(nifwrite.read(b)) == b
                shapes = [x for x in nifwrite.read(b).blocks if x.type == 'BSSubIndexTriShape']
                assert shapes and all(sum(sg[2] for sg in x.f['segments']) == x.f['ntris'] for x in shapes)
            # all of it is Skyforge's: Get ready to share takes it, a second run writes it again (no copies kept)
            assert len(lodserve.made_for(data, edid)) == got['written']
            again = lodserve.run(server, {'world': wk2})
            assert not again['backup'] and again['written'] == got['written']
            # "Ground too" unticked: the object and tree tiles made again, the ground's tiles and lodsettings untouched
            btr = os.path.join(data, lodgen.mesh_path(edid, 4, 0, 0))
            os.utime(btr, (1, 1))
            # (a tree tile an earlier run made where no tree is drawn now: it names the old list's kinds, so it goes
            # with the tree list made anew; an object tile likewise)
            olds = [os.path.join(data, treelod.btt_path(edid, -4, -4)), os.path.join(data, objlod.bto_path(edid, 4, -4, -4))]
            made = lodserve._made()
            for old in olds:
                open(old, 'wb').write(b'old')
                made[lodserve._norm(old)] = 'x'
            lodserve._save_made(made)
            only = lodserve.run(server, {'world': wk2, 'land': False})
            assert only['tiles'] == 0 and only['tree_tiles'] == 1 and only['object_tiles'] == 2, only
            assert only['written'] == 3 + 2 and only['removed'] == 2 and os.path.getmtime(btr) == 1, only
            assert not any(os.path.exists(old) for old in olds)
            # the ground over some cells only (where it changed): their tiles at each level, the others untouched
            other = os.path.join(data, lodgen.mesh_path(edid, 4, -4, -4))
            os.utime(other, (1, 1))
            os.utime(btr, (1, 1))
            chk = lodserve.run(server, {'world': wk2, 'cells': [[0, 0], [1, 1]], 'check': True})
            assert chk['cells'] == 2 and chk['tiles'] == 2, chk
            assert lodserve.run(server, {'world': wk2, 'land': False, 'check': True})['tiles'] == 0
            some = lodserve.run(server, {'world': wk2, 'cells': [[0, 0], [1, 1]]})
            assert some['tiles'] == 2 and some['written'] == 2 * 3 + 1 + 3 + 2, some     # (level 4 0,0 and 8 -4,-4)
            assert os.path.getmtime(other) == 1 and os.path.getmtime(btr) > 1
            assert len(lodserve.made_for(data, edid)) == got['written']       # (the ground's files still Skyforge's)
        finally:
            for x in g2.plugins:
                x.close()
    finally:
        kept.back()


def test_lod_make_streams_in_squares():
    """Job.make with emit writes each tile as it's made, the same files as without, and keeps no pictures afterwards."""
    import lodgen
    h = [100.0] * 1089
    ground = lodgen.Ground(lambda cx, cy: h if -8 <= cx < 8 and -8 <= cy < 8 else None,
                           lambda cx, cy: {'h': h, 'c': None, 'q': [{'base': None, 'bkey': None, 'layers': []}] * 4},
                           lambda cx, cy: None, lambda path, key: (90.0, 90.0, 90.0), -2048.0)
    cells = [(x, y) for x in range(-8, 8) for y in range(-8, 8)]
    job = lodgen.Job(ground, 'StreamLand', (-8, -8), 16)
    got = {}
    assert job.make(cells, emit=got.__setitem__) == {}
    assert sorted(got) == sorted(job.paths(cells)) and not job._img
    assert len([k for k in got if k.endswith('.btr')]) == 16 + 4 + 1


def test_height_map_world_lod_and_map():
    """A world made from a height map (relief.py: 3 x 2 cells from x -1, y 0, its own file): Generate LOD's square is
    the height map's (south-west -1, 0), its land tile carries the height map's heights (a hand edit wins), water only
    where ground lies under it; the map is fitted to the cells over the sea, not the sea round them."""
    import edits
    import home
    import lodgen
    import lodserve
    import nif
    import relief
    import server
    import worldmapserve
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'plugin_path'), (home, 'HOME'), (home, 'BACKUPS'), (relief, 'folder'))
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        relief.folder = lambda: os.path.join(out, 'worlds')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'Relief.esp', None
        server.plugin_path = lambda name, lo='current': None
        cols, rows = 3, 2
        w = cols * 32 + 1
        # (sea floor -400 everywhere; an island of 800 over the east cell of the north row: points x 64..96, y 32..64)
        hs = [800.0 if px >= 66 and py >= 34 else -400.0 for py in range(rows * 32 + 1) for px in range(w)]
        relief.write('lodtest', {'cols': cols, 'rows': rows, 'x0': -1, 'y0': 0, 'water': 0.0}, hs)
        wk = server.ED.new_place_key()
        tam = next(x for x in g.worlds() if g.edid(x) == 'Tamriel')
        server.ED.apply('World', {wk: {'kind': 'world', 'edid': 'ReliefLodLand', 'name': 'Relief Lod Land', 'size': 3,
                                       'height': 0.0, 'water': 0.0, 'like': g.key(tam), 'ltex': None, 'relief': 'lodtest'}})
        # a hand edit in the south-west cell wins over the height map
        server.ED.apply('Raise', {'#%s|-1,0' % wk: {'h': [200.0] * 1089, 'c': None,
                                                    'q': [{'base': None, 'bkey': None, 'layers': []} for _ in range(4)]}})
        assert sorted(worldmapserve.world_cells(server, wk)) == [(-1, 0), (1, 1)]
        p = lodserve.plan(server, wk)
        assert p['sw'] == (-1, 0) and p['stride'] == 4 and len(p['cells']) == 6, (p['sw'], p['stride'], p['cells'])
        files = lodserve.generate(g, p, 'unused')
        assert lodgen.read_settings(files[lodgen.settings_path('ReliefLodLand')]) == {'sw': (-1, 0), 'stride': 4, 'levels': [4]}
        n = nif.Nif(files[lodgen.mesh_path('ReliefLodLand', 4, -1, 0)])
        b = n.block(1)
        zs = {}
        for k in range(len(b['verts']) // 3):
            x, y, z = b['verts'][3 * k:3 * k + 3]
            if 0 <= x <= 4096 * 3 / 4 and 0 <= y < 4096 / 2:
                zs.setdefault((int(x // 1024), int(y // 1024)), set()).add(round(z * 4))
        top = {round(v) for v in b['verts'][2::3]}
        assert max(top) * 4 == 800 and zs[(0, 0)] >= {200} and -400 in zs[(1, 0)], (zs, max(top))
        assert n.strings == ['chunk', 'land', 'WATER'], n.strings
        m = worldmapserve.fit(worldmapserve.world_cells(server, wk))
        assert -1 <= m['nw_x'] <= m['se_x'] <= 1 and 1 >= m['nw_y'] >= m['se_y'] >= 0, m
    finally:
        kept.back()


def test_height_map_world_lod_painted():
    """A painted height map world (relief.paint's texture file beside its heights) gets its distant land coloured as
    painted, cell by cell, as drawn cells and Save compose it; a hand-painted cell keeps its own looks."""
    import json
    import edits
    import home
    import lodserve
    import relief
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'plugin_path'), (home, 'HOME'), (home, 'BACKUPS'), (relief, 'folder'))
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        relief.folder = lambda: os.path.join(out, 'worlds')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'Relief.esp', None
        server.plugin_path = lambda name, lo='current': None
        cols, rows = 2, 1
        w, n = cols * 32 + 1, rows * 32 + 1
        relief.write('lodpaint', {'cols': cols, 'rows': rows, 'x0': 0, 'y0': 0, 'water': -1000.0}, [100.0] * (w * n))
        ltex = lambda e: g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == e))
        rock, grass = ltex('LRocks01'), ltex('LFrozenMarshGrass01')
        # (cell 0, 0 all rock, cell 1, 0 all grass: a plane of shares 0..255 a texture, the west half rock)
        planes = bytearray(2 * w * n)
        for j in range(n):
            for i in range(w):
                planes[(0 if i < 32 else 1) * w * n + j * w + i] = 255
        head = json.dumps({'keys': [rock, grass], 'w': w, 'n': n}).encode('utf-8')
        with open(relief.path_of('lodpaint')[:-len('.relief')] + '.tex', 'wb') as f:
            f.write(relief.TEX_MAGIC + struct.pack('<I', len(head)) + head + bytes(planes))
        relief._TEX.pop('lodpaint', None)
        wk = server.ED.new_place_key()
        tam = next(x for x in g.worlds() if g.edid(x) == 'Tamriel')
        server.ED.apply('World', {wk: {'kind': 'world', 'edid': 'ReliefPaint', 'name': 'Relief Paint', 'size': 2,
                                       'height': 0.0, 'water': -1000.0, 'like': g.key(tam), 'ltex': None,
                                       'relief': 'lodpaint'}})
        p = lodserve.plan(server, wk)
        ground = lodserve._ground(g, p)
        want_rock, want_grass = ground._colour(None, rock), ground._colour(None, grass)
        assert want_rock != want_grass
        a, b = ground.cell_colours(0, 0), ground.cell_colours(1, 0)
        near = lambda c, t: max(abs(u - v) for u, v in zip(c, t)) < 1.0
        assert all(near(c, want_rock) for c in a[:16]) and all(near(c, want_grass) for c in b[-16:]), (a[0], b[-1])
        # (a cell painted by hand keeps its own looks)
        server.ED.apply('Paint', {'#%s|0,0' % wk: {'h': [100.0] * 1089, 'c': None,
                                                  'q': [{'base': None, 'bkey': grass, 'layers': []} for _ in range(4)]}})
        ground = lodserve._ground(g, lodserve.plan(server, wk))
        assert all(near(c, want_grass) for c in ground.cell_colours(0, 0))
    finally:
        relief._TEX.pop('lodpaint', None)
        kept.back()


def test_own_world_drawn_billboards_and_made_object_lod():
    """A saved world of one's own with trees the game has no billboard for (a Reach tree), one it has (an aspen), a
    bush (too small: none), a big cliff with no far-off model and a small rock: Generate LOD draws the Reach tree's
    billboard from its model into the world's own atlas under Tamriel's (kept whole, its .lst entries moved to suit),
    its .btt names the drawn type; the cliff gets far-off models made from its own mesh (a few triangles, laid back
    byte for byte), the small rock none."""
    import edits
    import espwrite
    import gamedata
    import home
    import lodserve
    import nifwrite
    import objlod
    import server
    import treebill
    import treelod
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    data = os.path.join(out, 'Data')
    os.makedirs(data)
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'plugin_path'), (server, 'RECOVERY'), (home, 'HOME'), (home, 'BACKUPS'), (lodserve, '_slots'))
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'OwnTrees.esp', None
        server.plugin_path = lambda name, lo='current': os.path.join(data, name) if os.path.isfile(os.path.join(data, name)) else None
        wk = server.new_world({'name': 'Own Trees Land', 'size': 8, 'height': 0, 'water': -500})['key']
        edid = server.ED.places[wk]['edid']
        by = lambda e: next(f for f in g.forms if g.edid(f) == e)
        types = treelod.game_index(g, 'Tamriel')[0]
        reach, aspen, bush = by('TreeReachTree01'), by('TreeAspen01'), by('TreeReachBush01')
        assert reach not in types and aspen in types
        models = objlod.lod_models(g)
        cliff, small = by('RockCliff07PineForest03'), by('RockS01Wet')
        assert cliff not in models and small not in models
        server.place({'cell': wk + '|0,0', 'items': [{'base': g.key(b), 'p': [x, 1000, 0, 0, 0, 0]} for b, x in
                                                     ((reach, 500), (aspen, 1500), (bush, 2500), (cliff, 3000), (small, 3500))]})
        espwrite.Writer(g, server.ED, 'OwnTrees.esp', data).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(data, 'OwnTrees.esp')])
        try:
            w2 = next(w for w in g2.worlds() if g2.edid(w) == edid)
            server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), 'OwnTrees.esp', None
            lodserve._slots = lambda srv: {'owntrees.esp': ('full', 3)}
            s = lodserve.run(server, {'world': g2.key(w2), 'check': True})
            assert s['trees'] == 2 and s['objects'] == 1, s
            assert any('drawn from their own model' in n for n in s['notes']) and any('bush' in n for n in s['notes'])
            got = lodserve.run(server, {'world': g2.key(w2)})
            assert got['tree_info'] == {'drawn': 1, 'failed': []}, got
            rd = lambda rel: open(os.path.join(data, rel), 'rb').read()
            tam = treelod.read_lst(bytes(g.read_file(treelod.lst_path('Tamriel'))))
            lst = treelod.read_lst(rd(treelod.lst_path(edid)))
            assert len(lst) == len(tam) + 1
            at = rd(lodserve.tree_atlas_path(edid))
            H, W = struct.unpack_from('<2I', at, 12)
            assert (W, H) == (1024, 2048), (W, H)
            # (Tamriel's own pictures where they were, their v halved; the Reach tree's below them)
            assert lst[0][3:5] == (tam[0][3], tam[0][4] / 2) and lst[-1][4] >= 0.5 and lst[-1][0] == len(tam)
            i, w, h = lst[-1][:3]
            top = struct.unpack_from('<6h', dict(_fields(g.plugins[g.forms[reach][0]], g.forms[reach][1]))['OBND'])[5]
            assert abs(h - top) < 0.15 * top and w > 100, (w, h, top)
            levels = __import__('dds')._levels_plain(at)
            pw, ph, px = levels[0]
            u0, v0, u1, v1 = lst[-1][3:7]
            shown = sum(1 for y in range(int(v0 * ph), int(v1 * ph)) for x in range(int(u0 * pw), int(u1 * pw))
                        if px[(y * pw + x) * 4 + 3] >= treebill.CUT)
            assert shown > 0.1 * (u1 - u0) * pw * (v1 - v0) * ph, shown
            groups = treelod.read_btt(rd(treelod.btt_path(edid, 0, 0)))
            assert sorted(ti for ti, _t in groups) == sorted([types[aspen], len(tam)]), groups
            # the cliff's far-off models, made: a handful of triangles, the small rock none
            for lv, tile in ((4, (0, 0)), (8, (-4, -4))):
                b = rd(objlod.bto_path(edid, lv, *tile))
                assert nifwrite.write(nifwrite.read(b)) == b
                shapes = [x for x in nifwrite.read(b).blocks if x.type == 'BSSubIndexTriShape']
                n = sum(x.f['ntris'] for x in shapes)
                assert 4 <= n <= 1500, (lv, n)
        finally:
            for x in g2.plugins:
                x.close()
    finally:
        kept.back()


def test_auto_parts_coarser_by_level():
    """A far-off model made from a cliff's own mesh: fewer triangles at each farther level, every point within the
    model's bounds, its textures the model's (and their normal map)."""
    import objlod
    g = _game()
    data = bytes(g.read_file('meshes\\landscape\\rocks\\rockcliff07.nif'))
    n = {}
    for lv in (4, 8, 16):
        ps = objlod.auto_parts(data, lv)
        assert ps and all(pt['n'] == len(pt['vdata']) // 28 and max(pt['tris']) < pt['n'] for pt in ps)
        n[lv] = sum(len(pt['tris']) // 3 for pt in ps)
        assert all(pt['textures'][0].lower().startswith('textures\\') and pt['textures'][1].endswith('_n.dds') for pt in ps)
    assert n[4] > n[8] > n[16] > 0 and n[4] < 2000, n


def test_no_far_model_for_wiry_things():
    """Vines, ropes and poles (solid surface small for their size) get no made far-off model, which from afar would be
    lines in the sky; a rock of the same size still gets one. Shapes made here: a long thin rod and a block."""
    import objlod

    def box(x0, y0, z0, x1, y1, z1):
        p = [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1]
        i = [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7, 4, 3, 4, 0]
        return {'p': [float(v) for v in p], 'i': i, 'tex': 'textures\\x.dds'}
    rod = [box(0, 0, 0, 800, 10, 10)]                              # (a liana's vine: 800 long, 10 thick)
    rock = [box(0, 0, 0, 800, 600, 500)]
    assert objlod.wiry(rod, 800.0) and not objlod.wiry(rock, 800.0)
    # (a game cliff still gets its far model)
    g = _game()
    assert objlod.auto_parts(bytes(g.read_file('meshes\\landscape\\rocks\\rockcliff07.nif')), 4)


def test_tree_slots_from_mo2_profiles():
    """Skyforge reading Data (or extra folders) while the plugin is on only in an MO2 profile: its distant trees are
    numbered as that profile loads it (official files and the profile's others first); two profiles that number it
    differently leave it unnumbered (off), as before."""
    import loadorder
    import lodserve
    import mo2

    def row(name, master=False, light=False, on=True):
        return {'name': name, 'on': on, 'master': master, 'light': light}
    profiles = {'A': [row('Skyrim.esm', True), row('cc1.esm', True), row('cc2.esl', True, True), row('Data.esm', True, True),
                      row('Mine.esp')],
                'B': [row('Skyrim.esm', True), row('Mine.esp', on=False)],
                'C': [row('Skyrim.esm', True), row('cc1.esm', True), row('Other.esp'), row('Mine.esp')]}
    kept = _Kept((mo2, 'choices'), (mo2, 'open_loadout'), (loadorder, 'read'))

    class Srv:
        LOADOUT = None
        ACTIVE = 'Mine.esp'

        class GD:
            data_dir = 'unused'
    try:
        use = ['A', 'B']
        mo2.choices = lambda: [{'folder': 'x', 'profile': p, 'title': 'MO2 › ' + p} for p in use]
        mo2.open_loadout = lambda folder, profile: profile
        loadorder.read = lambda data_dir=None, active=None, lo=None: {'plugins': profiles[lo] if lo else [row('Skyrim.esm', True)]}
        got = lodserve._slots(Srv)
        assert got['mine.esp'] == ('full', 2) and got['data.esm'] == ('light', 1) and got[''] == 'MO2 › A', got
        use = ['A', 'C']                    # (slot 2 in A, 3 in C: the game's numbering isn't known)
        assert 'mine.esp' not in lodserve._slots(Srv)
    finally:
        kept.back()


def test_lod_helpers_limited():
    """Generate LOD's object helpers: 6 at most unless Skyforge's settings say 'lod_workers' (1-16)."""
    import lodserve
    was = lodserve.S_SRV[0]
    try:
        class Srv:
            st = {}

            @classmethod
            def _settings(cls):
                return cls.st
        lodserve.S_SRV[0] = None
        assert lodserve._workers() == 6
        lodserve.S_SRV[0] = Srv
        assert lodserve._workers() == 6
        Srv.st = {'lod_workers': 3}
        assert lodserve._workers() == 3
        Srv.st = {'lod_workers': 99}
        assert lodserve._workers() == 16
    finally:
        lodserve.S_SRV[0] = was


def test_far_rules_rare_kinds_and_tall_trees():
    """A world's size rule leaves out small things placed by the many, but a kind placed only a few times (a building,
    a road run) keeps its own far versions at every level; distant tree pictures only for trees at least the world's
    least height ('lod_tree_min')."""
    import edits
    import home
    import lodserve
    import objlod
    import server
    import treelod
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'plugin_path'), (server, 'RECOVERY'), (server, '_settings'), (home, 'HOME'), (home, 'BACKUPS'),
                 (lodserve, 'RARE'))
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'Rules.esp', None
        server.plugin_path = lambda name, lo='current': None
        wk = server.new_world({'name': 'Rules Land', 'size': 4, 'height': 0, 'water': -500})['key']
        models = objlod.lod_models(g)
        a, b = sorted(models)[:2]
        server.place({'cell': wk + '|0,0', 'items': [{'base': g.key(a), 'p': [500, 500, 0, 0, 0, 0]}] +
                      [{'base': g.key(b), 'p': [600 + 100 * k, 500, 0, 0, 0, 0]} for k in range(3)]})
        st = {'lod_min': {wk: {'4': 1e6, '8': 1e6, '16': 1e6}}}
        server._settings = lambda: st
        lodserve.RARE = 2                    # (a placed once: rare; b placed three times: the size rule)
        got = lodserve.own_objects(server, wk, None)
        kept_bases = [ch[1][0] for ch in got['changes']]
        assert kept_bases == [models[a]] and got['left_out'] == 3, got
        lodserve.RARE = 1000
        assert len(lodserve.own_objects(server, wk, None)['changes']) == 4
        # trees: under the world's least height, no picture
        reach = next(f for f in g.forms if g.edid(f) == 'TreeReachTree01')
        types = treelod.game_index(g, 'Tamriel')[0]
        seen = {}
        assert lodserve._tree_min(server, wk) == 300
        assert lodserve._tree_kind(g, types, reach, 1.0, seen, lodserve._tree_min(server, wk)) == ('m', reach)
        st['lod_tree_min'] = {wk: 5000}
        assert lodserve._tree_kind(g, types, reach, 1.0, seen, lodserve._tree_min(server, wk)) == 'small'
    finally:
        kept.back()

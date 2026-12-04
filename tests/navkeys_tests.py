"""The Creation Kit's navmesh keys and NavMesh menu entries (3 Dec 2026): make a triangle (A), merge points (Q), swap
an edge (S), drop points to the ground (F), find / clear cover, remove a cell's navmesh. Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _square():
    """Two triangles making a square 0-1-2-3 (counter-clockwise), joined across the diagonal 0-2, and a lone point."""
    import navgame
    nm = {'version': 12, 'magic': 0xA5E9A03C, 'world': 0, 'cell': 1, 'grid': None,
          'verts': [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 100.0, 0.0), (0.0, 100.0, 0.0), (200.0, 0.0, 0.0)],
          'tris': [[0, 1, 2, -1, -1, 1, 0, 0], [0, 2, 3, 0, -1, -1, 0, 0]], 'links': [], 'doors': [], 'cover': []}
    return navgame.lay(nm)


def _joined(nm):
    """Every joined edge points back, across the same two points."""
    for i, t in enumerate(nm['tris']):
        for k in range(3):
            e = t[3 + k]
            if e < 0 or t[6] & (1 << k):
                continue
            o = nm['tris'][e]
            u, v = t[k], t[(k + 1) % 3]
            assert any(o[3 + m] == i and {o[m], o[(m + 1) % 3]} == {u, v} for m in range(3)), (i, k, t, o)


def test_navmesh_make_merge_swap():
    import navgame
    nm = _square()
    # (A: a triangle on 1, 4, 2: wound counter-clockwise and joined to the square across 1-2)
    n = navgame.make(nm, [1, 2, 4])
    t = nm['tris'][n]
    assert navgame._area2(nm, *t[:3]) > 0
    assert 0 in t[3:6], t
    _joined(nm)
    for bad in ([1, 2, 4], [0, 1, 1]):
        try:
            navgame.make(nm, bad)
            assert False, bad
        except ValueError:
            pass
    # (S: the diagonal 0-2 turned to 1-3)
    navgame.swap(nm, [0, 1])
    assert {frozenset(nm['tris'][i][:3]) for i in (0, 1)} == {frozenset((0, 1, 3)), frozenset((1, 2, 3))}
    assert all(navgame._area2(nm, *nm['tris'][i][:3]) > 0 for i in (0, 1))
    _joined(nm)
    # (Q: two points made one; a triangle squashed flat goes)
    nm2 = _square()
    doors, flat = navgame.merge_points(nm2, [], [1, 2])
    assert flat == 1 and len(nm2['tris']) == 1 and len(nm2['verts']) == 3
    _joined(nm2)


def test_navmesh_edits_on_a_game_interior():
    """In Breezehome: Find cover marks the foot of its walls; Clear all takes it away; Drop to ground puts a point raised a little
    point back on the floor; Remove leaves one triangle sunk out of the way; each one Undo."""
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == 'WhiterunBreezehome'))
    got = server.navmesh_edit({'cell': cell, 'op': 'clearcover'})
    assert got['navmesh']['cover'] == 0
    got = server.navmesh_edit({'cell': cell, 'op': 'findcover'})
    assert got['navmesh']['cover'] > 20, got['navmesh']['cover']
    nm = server.ED.nav['~' + cell]['nvnm']
    v = 5
    x, y, z = nm['verts'][v]
    server.navmesh_edit({'cell': cell, 'op': 'move', 'verts': {str(v): [x, y, z + 60]}})
    server.navmesh_edit({'cell': cell, 'op': 'drop', 'points': [v]})
    z2 = server.ED.nav['~' + cell]['nvnm']['verts'][v][2]
    assert abs(z2 - z) < 24, (z, z2)
    got = server.navmesh_edit({'cell': cell, 'op': 'remove'})
    assert len(got['navmesh']['tris']) == 1 and got['navmesh']['verts'][2] < -20000
    steps = len(server.ED.undo)
    assert steps == 5, steps
    for _ in range(5):
        server.undo_redo('undo')
    assert '~' + cell not in server.ED.nav


def test_navmesh_import_options():
    """Generation honours the CK's navmesh import options on the base record: a filtered static (the game's
    WRDrawbridgeSTATIC) gives nothing, a bounding-box one (NorExtRubblePiece03_HeavySN) its OBND box's 12 triangles,
    a plain static its mesh; an unsaved change to the flags counts."""
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None

    def thing(edid):
        f = next(f for f in g.forms if g.forms[f][1].tag == 'STAT' and g.edid(f) == edid)
        modl = g.fields(f).get('MODL')
        return {'key': '+000801', 'bkey': g.key(f), 'type': 'STAT', 'model': g.model_path('STAT', modl[:-1].decode('cp1252')),
                'p': [0, 0, 0, 0, 0, 0], 's': 1.0}
    assert server._nav_import(thing('WRDrawbridgeSTATIC')) == 'filter'
    assert server._mesh_tris([thing('WRDrawbridgeSTATIC')]) == []
    box = thing('NorExtRubblePiece03_HeavySN')
    assert server._nav_import(box) == 'box'
    assert len(server._mesh_tris([box])) == 12
    plain = thing('NorRmSmWallSide01')
    assert server._nav_import(plain) is None and len(server._mesh_tris([plain])) > 12
    server.ED.records['%' + plain['bkey']] = {'_rflags': 1 << 26}
    assert server._mesh_tris([plain]) == []
    server.ED.records.pop('%' + plain['bkey'])


def test_navmesh_finalize():
    """NavMesh › Finalize in Breezehome: a second Finalize changes nothing; when the door's teleport marker (the point
    its partner outside brings people to) is moved across the floor, the door gets the triangle under it now; moved
    far from any navmesh, the door is listed as missing and its door triangle let go; every change one Undo."""
    import math
    import edits
    import navgame
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == 'WhiterunBreezehome'))
    server.navmesh_finalize({'cell': cell})
    again = server.navmesh_finalize({'cell': cell})
    assert not again['changed'] and not again['missing'], again
    door = server._nav_input(cell)[1][0][3]
    x, y, z = server._door_arrival(door)
    partner = server._door_tel(door)['door']
    back = server._door_tel(partner)
    nm = server._nav_take(cell)['nvnm']

    def move_marker(p):
        st = server._ref_state(partner)
        server.ED.apply('Move the teleport marker', {partner: dict(st, tel={'door': door, 'p': list(p) + back['p'][3:]})})
    # (a spot on the navmesh 100-250 from the marker, on its floor: where the marker goes)
    spot = next(navgame.tri_centre(nm, i) for i in range(len(nm['tris']))
                if 100 < math.hypot(navgame.tri_centre(nm, i)[0] - x, navgame.tri_centre(nm, i)[1] - y) < 250
                and abs(navgame.tri_centre(nm, i)[2] - z) < 40)
    move_marker([spot[0], spot[1], z])
    got = server.navmesh_finalize({'cell': cell})
    e = server.ED.nav['~' + cell]
    tri = next(d[0] for d, k in zip(e['nvnm']['doors'], e['doors']) if k == door)
    c = navgame.tri_centre(e['nvnm'], tri)
    assert got['changed'] and math.hypot(c[0] - spot[0], c[1] - spot[1]) < 120, (c, spot)
    move_marker([x + 20000, y, z])
    got = server.navmesh_finalize({'cell': cell})
    assert [m['key'] for m in got['missing']] == [door] and got['changed'], got
    e = server.ED.nav['~' + cell]
    assert door not in e['doors'] and len(e['nvnm']['doors']) == len(e['doors'])
    assert all(e['nvnm']['tris'][d[0]][6] & 0x0400 for d in e['nvnm']['doors'])


def test_navmesh_finalize_leaves_the_game_alone():
    """Finalize on game interiors nobody touched changes nothing (their doors keep the game's door triangles), so their
    navmeshes stay the game's: the Bannered Mare, Dragonsreach, Belethor's."""
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    for edid in ('WhiterunBanneredMare', 'WhiterunDragonsreach', 'WhiterunBelethorsGeneralGoods'):
        cell = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == edid))
        got = server.navmesh_finalize({'cell': cell})
        assert not got['changed'] and '~' + cell not in server.ED.nav, (edid, got)


def test_navmesh_separate_pieces():
    """The CK's Move Selection To Separate NavMesh in Breezehome: 30 triangles become a navmesh of their own (the views
    two, every triangle still there once); an edit picked in the piece changes the piece; Save writes two NAVM in the
    cell, joined along the cut both ways and each with its own NVMI; taking all of the piece's triangles takes it away."""
    import tempfile
    import edits
    import espwrite
    import home
    import navmesh
    import server
    import tes4
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    cell = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == 'WhiterunBreezehome'))
    before = sum(len(v['tris']) for v in server.navmesh_view(cell))
    got = server.navmesh_edit({'cell': cell, 'op': 'separate', 'tris': list(range(30))})
    views = got['navmeshes']
    assert len(views) == 2 and len(views[1]['tris']) == 30 and sum(len(v['tris']) for v in views) == before
    main_n = len(views[0]['tris'])
    got = server.navmesh_edit({'cell': cell, 'op': 'flag', 'flag': 'preferred', 'on': True, 'tris': [main_n, main_n + 1]})
    piece = server.ED.nav['~' + cell]['extra'][0]['nvnm']
    assert piece['tris'][0][6] & 0x0800 and piece['tris'][1][6] & 0x0800
    try:
        server.navmesh_edit({'cell': cell, 'op': 'flag', 'flag': 'preferred', 'on': True, 'tris': [0, main_n]})
        raise AssertionError('picks in two navmeshes taken')
    except ValueError as e:
        assert 'separate navmeshes' in str(e)
    server.navmesh_finalize({'cell': cell})
    espwrite.Writer(g, server.ED, 'Pieces.esp', out).write()
    p = tes4.PluginFile(os.path.join(out, 'Pieces.esp'))
    try:
        navs = {rec.formid: navmesh.decode(dict(tes4.iter_subrecords(p.data(rec)))['NVNM'])
                for rec, _grp in p.walk() if rec.tag == 'NAVM'}
        navi = [b for rec, _grp in p.walk() if rec.tag == 'NAVI' for t, b in tes4.iter_subrecords(p.data(rec)) if t == 'NVMI']
    finally:
        p.close()
    up = [f for f in navs if navs[f]['tris'][0][0] is not None and min(v[2] for v in navs[f]['verts']) > -20000]
    assert len(up) == 2, sorted(navs)
    a, b = up
    assert any(l[1] == b for l in navs[a]['links']) and any(l[1] == a for l in navs[b]['links'])
    ids = {__import__('struct').unpack_from('<I', x)[0] for x in navi}
    assert a in ids and b in ids
    n = len(server.ED.nav['~' + cell]['extra'][0]['nvnm']['tris'])
    got = server.navmesh_edit({'cell': cell, 'op': 'delete', 'tris': list(range(main_n, main_n + n))})
    assert len(got['navmeshes']) == 1 and not server.ED.nav['~' + cell].get('extra')

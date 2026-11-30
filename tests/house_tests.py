"""New house (houselearn.py, house.py, houseserve.py), read from the game's own files; nothing is written into the game
(Save goes to a temp folder). Imported by tests/run.py."""
import math
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

_H = {}
RIFTEN = 'architecture\\riften\\interior'
WHITERUN = 'architecture\\whiterun\\wrinteriors'


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _learnt():
    """Two kits learnt from the game (Riften's and Whiterun's houses: about a minute)."""
    if 'L' not in _H:
        import houselearn
        _H['L'] = houselearn.learn(_game(), only=(RIFTEN, WHITERUN))
    return _H['L']


def _shapes():
    if 'S' not in _H:
        import dunshell
        _H['S'] = dunshell.Shapes(_game())
    return _H['S']


def test_house_learn():
    """The game's houses learnt as tiles: Riften's and Whiterun's kits, each house's floor walked from its door (rooms,
    tiles, the floor's share of its box as the game built them: Breezehome among them), every tile's neighbourhood
    and what stands on it; a game house rebuilt from its own tiles (turned a quarter) has every side as learnt."""
    import dungeon
    import dunshell
    import house
    import houselearn as HL
    import survey
    g = _game()
    L = _learnt()
    ids = {k['id']: k for k in house.kits(L)}
    assert RIFTEN in ids and WHITERUN in ids, list(ids)
    assert ids[RIFTEN]['houses'] >= 10 and ids[WHITERUN]['houses'] >= 10, ids
    wr = L['kits'][WHITERUN]
    bh = next(h for h in wr['houses'] if h['edid'] == 'WhiterunBreezehome')
    assert bh['ok'] and 6 <= bh['tiles'] <= 30 and bh['rooms'] >= 1 and bh['leaks'] == 0, bh
    good = [h for h in wr['houses'] if h.get('ok')]
    assert all(0 < s <= 1 for h in good for s in h['share']), 'floor shares'
    # (contexts: eight neighbours | four sides | above, below)
    for t in wr['tiles'][:200]:
        n8, e4, ud = t['ctx'].split('|')
        assert len(n8) == 8 and len(e4) == 4 and len(ud) == 2 and set(e4) <= set('oWwDdx'), t['ctx']
    assert HL.rot_ctx(HL.rot_ctx('10000000|Wooo|00', 1), 3) == '10000000|Wooo|00'
    assert HL.rot_ctx('10000000|Wooo|00', 1) == '00100000|oWoo|00', 'north turns to east'
    # (a house rebuilt from its own tiles, turned a quarter: every side as learnt)
    shapes = _shapes()
    ci = wr['cells'].index(bh['cell'])
    tiles = [t for t in wr['tiles'] if t['c'] == ci]
    sh = dunshell.Shell()
    for t in tiles:
        i, j, lv = t['at']
        ti, tj = HL.yaw(1, i, j)
        for it in t['items']:
            if it[-1] == 's':
                x, y = HL.yaw(1, it[1], it[2])
                sh.add(shapes.get(survey._norm(g.describe(g.from_key(it[0]))[3])),
                       (ti * 256 + x, tj * 256 + y, lv + it[3]), dungeon._turn(math.pi / 2, tuple(it[4:7])), it[7])
    bad = 0
    for t in tiles:
        i, j, lv = t['at']
        ti, tj = HL.yaw(1, i, j)
        e4 = HL.rot_ctx(t['ctx'], 1).split('|')[1]
        bad += sum(1 for s in range(4) if HL.edge_class(sh, ti * 256, tj * 256, lv, s) != e4[s].lower())
    assert bad == 0, bad


def test_house_plan():
    """New house lays out rooms on the kit's tiles: every tile dressed from a game tile of the same sides (the corners
    and who holds a wall may differ, said as looseness), an entrance door at the front, the walk from it finds no leak
    and every side crosses as planned (wall, doorway, open); the house's tiles and rooms within what the kit's game
    houses have; the same seed makes the same house."""
    import house
    import houselearn as HL
    g = _game()
    L = _learnt()
    K = L['kits'][RIFTEN]
    kit = house._kit(K)
    game_tiles = sorted(h['tiles'] for h in K['houses'] if h.get('ok'))
    for size, seed in (('small', 0), ('medium', 1)):
        got = house.plan(L, RIFTEN, size, 'home', seed, True, _shapes(), g)
        r = got['report']
        assert r['missing'] == 0 and r['leaks'] == 0 and r['wrong_sides'] == 0, (size, seed, r)
        assert r['walked_tiles'] == r['tiles'], r
        assert len(got['rooms']) == house.SIZES[size], (size, len(got['rooms']))
        assert game_tiles[0] <= r['tiles'] <= game_tiles[-1] and 0.4 <= r['share'] <= 1.0, (r, game_tiles)
        assert any(i['entrance'] for i in got['items']) and got['entrance'], 'an entrance door'
        assert got['like'] and all(k.startswith(('Skyrim.esm:', 'Update.esm:')) for k in got['like'])
        for t, (ti, q, lvl) in got['picks'].items():
            want = house._ctx({'tiles': {tuple(x): 0 for x in got['tiles']}}, got['codes'], t).split('|')[1]
            have = HL.rot_ctx(kit.tiles[ti]['ctx'], q).split('|')[1]
            assert want.lower() == have.lower(), (t, want, have)
        again = house.plan(L, RIFTEN, size, 'home', seed, True, None, None, tries=1)
        assert again['tiles'] == house.plan(L, RIFTEN, size, 'home', seed, True, None, None, tries=1)['tiles']
    # (Whiterun's: the kit's lid over a tile the game roofed from its neighbours)
    got = house.plan(L, WHITERUN, 'small', 'home', 3, True, _shapes(), g)
    assert got['report']['leaks'] <= 3 and got['report']['missing'] == 0, got['report']


def test_new_house_make():
    """Through the server: the layout in a thread, then Make: one Undo, a new interior with the look of the game house
    most of its tiles came from, every piece placed, the rooms kept on the place, a navmesh; Save writes the cell with
    everything in it; Undo takes it all away."""
    import edits
    import espwrite
    import gamedata
    import home
    import houselearn
    import houseserve
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    houseserve._LEARN.update(data=_learnt(), name=houselearn.cache_name(g, houseserve._skip()))
    houseserve._JOB.update(job=None, shapes=_shapes())
    r = houseserve.plan_start({'kit': RIFTEN, 'size': 'small', 'kind': 'home', 'seed': 0})
    for _ in range(1200):
        r = houseserve.plan_job()
        if r['state'] != 'working':
            break
        time.sleep(0.1)
    assert r['state'] == 'ready', r
    p = r['preview']
    assert p['rooms'] and p['tiles'] and p['entrance'] and p['report']['leaks'] == 0, p['report']
    made = houseserve.make({'job': r['id'], 'name': 'Test House', 'navmesh': True})
    assert len(server.ED.undo) == 1 and server.ED.undo[0][0].startswith('New house: Test House'), server.ED.undo
    place = server.ED.places[made['key']]
    assert place['rooms'] and place['house']['kit'] == RIFTEN and place['like'], place
    assert made['navmesh'] and ('~' + made['key']) in server.ED.nav, made['navmesh']
    n = made['placed']
    assert len(server.ED.new) == n and n > 20
    espwrite.Writer(g, server.ED, 'TestHouse.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'TestHouse.esp')])
    cell = next(c for c in g2.interiors if g2.edid(c) == 'TestHouse')
    assert len(g2.refs(cell)) == n, (len(g2.refs(cell)), n)
    assert 'XCLL' in g2.fields(cell) or 'LTMP' in g2.fields(cell), 'the look of a game house'
    server.ED.do_undo()
    assert not server.ED.new and not server.ED.places and not server.ED.nav

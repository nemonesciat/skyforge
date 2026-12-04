"""Distant trees (treelod.py, lodserve.tree_plan): a plugin's moved, removed and new trees in the game's own tree LOD
tiles. Nothing is written to Data. Imported by tests/run.py."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _server():
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE, server.LOADOUT = g, edits.Edits(), None, None
    return server, g


def test_tree_lod_follows_the_plugins_trees():
    import lodgen
    import lodserve
    import treelod
    server, g = _server()
    types, where, tiles = treelod.game_index(g, 'Tamriel')
    assert len(types) >= 30 and len(where) > 40000 and len(tiles) > 300, (len(types), len(where), len(tiles))
    world = next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel')
    sw = lodgen.game_settings(g, 'Tamriel')['sw']
    # (two of the game's trees in one tile: one moved 2 cells east into the next tile, one removed)
    xy = sorted(tiles)[len(tiles) // 2]
    groups = tiles[xy][0]
    a, b = groups[0][1][0], groups[0][1][-1] if len(groups[0][1]) > 1 else groups[-1][1][0]
    fa, fb = a[5] & 0xFFFFFFFF, b[5] & 0xFFFFFFFF
    sa, sb = server._game_state(g.key(fa)), server._game_state(g.key(fb))
    sa['p'] = [sa['p'][0] + 4 * 4096, sa['p'][1], sa['p'][2]] + list(sa['p'][3:])
    sb['removed'] = True
    server.ED.apply('test', {g.key(fa): sa, g.key(fb): sb})
    plan = lodserve.tree_plan(server, world, 'Tamriel', sw)
    ch = plan['changes']
    assert set(ch) == {fa, fb}, ch.keys()
    out = treelod.rebuild(tiles, sw, ch)
    new_tile = treelod.tile_of(int(sa['p'][0] // 4096), int(sa['p'][1] // 4096), sw)
    assert xy in out and new_tile in out and new_tile != xy, (xy, new_tile, list(out))
    ids = lambda t: {tr[5] & 0xFFFFFFFF for _ti, trees in out[t][0] for tr in trees}
    assert fa not in ids(xy) and fb not in ids(xy) and fa in ids(new_tile)
    moved = next(tr for _ti, trees in out[new_tile][0] for tr in trees if tr[5] & 0xFFFFFFFF == fa)
    assert abs(moved[0] - sa['p'][0]) < 0.01 and moved[3] == a[3] and moved[5] == a[5] and moved[6] == a[6]
    # (every other tree of the old tile keeps its bytes; the tile reads back)
    before = {tr[5]: tr for _ti, trees in groups for tr in trees if tr[5] & 0xFFFFFFFF not in (fa, fb)}
    after = {tr[5]: tr for _ti, trees in out[xy][0] for tr in trees}
    assert before == after
    data = treelod.write_btt(*out[xy])
    assert treelod.read_btt(data, []) == out[xy][0]
    # (a new tree placed since Save has no form ID yet: counted, not drawn)
    base = next(bs for bs in types)
    cell = g.grid(world)[(xy[0], xy[1])]
    server.ED.apply('test2', {'+000900': {'base': g.key(base), 'cell': g.key(cell),
                                          'p': [xy[0] * 4096 + 100.0, xy[1] * 4096 + 100.0, 0, 0, 0, 0], 's': 1.0}})
    plan2 = lodserve.tree_plan(server, world, 'Tamriel', sw)
    assert plan2['unsaved'] == 1, plan2['unsaved']
    # (what the page is told)
    p = {'own': False, 'world': g.key(world), 'edid': 'Tamriel', 'name': 'Skyrim', 'cells': [], 'edited': {}, 'sw': sw,
         'stride': 256, 'levels': [4, 8, 16, 32], 'folder': 'x', 'why': None, 'trees': plan2}
    s = lodserve.summary(p)
    assert s['trees'] == 2 and s['tree_tiles'] == 2 and any('since Save' in n for n in s['notes']), s
    files = lodserve.generate(g, p, 'unused')
    assert set(files) == {treelod.btt_path('Tamriel', *xy), treelod.btt_path('Tamriel', *new_tile)}, list(files)

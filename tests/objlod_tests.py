"""Far-off objects (objlod.py, lodserve.object_plan): a plugin's moved, removed and new things with a far-off model in
the game's own object LOD tiles (.bto). Nothing is written to Data. Imported by tests/run.py."""
import os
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


def _on(data, keys):
    """Triangles of a tile with all three corners on a placed object (objlod's own test); segments add up."""
    import nifwrite
    import objlod
    got = 0
    for b in nifwrite.read(data).blocks:
        if b.type != 'BSSubIndexTriShape':
            continue
        f = b.f
        on = [objlod._near(keys, q) for q in objlod._shape_world(f)]
        got += sum(1 for k in range(f['ntris']) if all(on[i] for i in f['tris'][3 * k:3 * k + 3]))
        assert sum(s[2] for s in f['segments']) == f['ntris']
    return got


def _keys(g, model, pos, rot, scale):
    import meshmerge
    import objlod
    out = set()
    for part in objlod.parts(g.read_file(objlod.mesh_path(model))):
        world, _v, _t = objlod.placed(part, pos, rot, scale, meshmerge.euler_matrix)
        out.update(objlod._key(q) for q in world)
    return out


def test_object_lod_follows_the_plugins_things():
    import lodgen
    import lodserve
    import nif
    import nifwrite
    import objlod
    server, g = _server()
    models = objlod.lod_models(g)
    assert len(models) > 700, len(models)
    world = next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel')
    st = lodgen.game_settings(g, 'Tamriel')
    sw = st['sw']
    # (a game building with a level-4 model standing in a tile the game has: moved 4 cells east (the next tile))
    grid = g.grid(world)
    pick = None
    for (cx, cy), cell in sorted(grid.items()):
        if (cx - sw[0]) % 4 or (cy - sw[1]) % 4:
            continue
        game = lodserve._game_bto(g, objlod.bto_path('Tamriel', 4, cx, cy))
        if not game:
            continue
        for r in g.refs(cell):
            ms = models.get(r['base'])
            if ms and ms[0] and r['pos'] and not r['persistent']:
                k = _keys(g, ms[0], r['pos'], r['rot'], r['scale'])
                if _on(game, k) >= 20:          # (one the game's tile shows, not one sunk in the ground)
                    pick = (r, (cx, cy), k, game)
                    break
        if pick:
            break
    assert pick
    r, tile, keys, game = pick
    key = g.key(r['ref'])
    s = server._game_state(key)
    s['p'] = [s['p'][0] + 4 * 4096 + 10, s['p'][1], s['p'][2]] + list(s['p'][3:])
    server.ED.apply('test', {key: s})
    plan = lodserve.object_plan(server, world, sw, st['levels'])
    assert len(plan['changes']) == 1, plan
    old, new = plan['changes'][0]
    assert old[1] == tuple(r['pos']) and abs(new[1][0] - r['pos'][0] - 4 * 4096 - 10) < 0.01
    p = {'own': False, 'world': g.key(world), 'edid': 'Tamriel', 'name': 'Skyrim', 'cells': [], 'edited': {}, 'sw': sw,
         'stride': st['stride'], 'levels': st['levels'], 'folder': 'x', 'why': None, 'trees': {}, 'objects': plan}
    summ = lodserve.summary(p)
    assert summ['objects'] == 1 and summ['object_tiles'] >= 2, summ
    files = lodserve.generate(g, p, 'unused')
    # (the same tiles made by the helper processes side by side: byte for byte the same)
    was = lodserve.PARALLEL_MIN
    lodserve.PARALLEL_MIN = 1
    try:
        assert lodserve.generate(g, p, 'unused') == files
    finally:
        lodserve.PARALLEL_MIN = was
    here = objlod.bto_path('Tamriel', 4, *tile)
    there = objlod.bto_path('Tamriel', 4, *objlod.tile_of(int(new[1][0] // 4096), int(new[1][1] // 4096), sw, 4))
    assert here in files and there in files and here != there, (here, there, list(files))
    # (the old tile lost the building's triangles where it stood, and kept the rest)
    tri = lambda b: sum(k.f['ntris'] for k in nifwrite.read(b).blocks if k.type == 'BSSubIndexTriShape')
    before, after = _on(game, keys), _on(files[here], keys)
    assert before >= 20 and after == 0, (before, after)
    assert tri(game) - tri(files[here]) == before, (tri(game), tri(files[here]), before)
    # (the new place has it, in its cell's segment, and the file draws)
    assert _on(files[there], _keys(g, new[0][0], new[1], new[2], new[3])) >= before
    n = nifwrite.read(files[there])
    assert nifwrite.write(n) == files[there]
    assert nif.mesh_from_nif(files[there])
    added = [k for k in n.blocks if k.type == 'BSSubIndexTriShape'][-1]
    cell = (int(new[1][0] // 4096), int(new[1][1] // 4096))
    t2 = objlod.tile_of(cell[0], cell[1], sw, 4)
    slot = (cell[0] - t2[0]) * 4 + (cell[1] - t2[1])
    assert added.f['segments'][slot][2] > 0 and len(added.f['segments']) == slot + 1
    # (one placed since Save counts too: LOD needs no form ID)
    server.ED.apply('test2', {'+000900': {'base': g.key(r['base']), 'cell': g.key(grid[tile]),
                                          'p': [tile[0] * 4096 + 500.0, tile[1] * 4096 + 500.0, 0, 0, 0, 0], 's': 1.0}})
    assert len(lodserve.object_plan(server, world, sw, st['levels'])['changes']) == 2

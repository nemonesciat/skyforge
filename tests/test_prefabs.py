"""Prefabs, static collections and merged meshes (prefabs.py, madeforms.py, meshmerge.py). Run by tests/run.py;
everything is written into temporary folders (Skyforge's home, the plugin's folder), never the game's."""
import base64
import os
import struct
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import gamedata     # noqa: E402
import nif          # noqa: E402

PNG = base64.b64encode(bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                                     '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082')).decode()


def _game():
    main = sys.modules.get('__main__')
    if main is not None and hasattr(main, 'game'):
        return main.game()
    return gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])


def _fresh(g):
    """The server with a clean edit history and every folder of Skyforge's own in a temporary one."""
    import edits
    import home
    import madeforms
    import prefabs
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    prefabs.DIR = os.path.join(out, 'prefabs')
    madeforms.STAGE = os.path.join(out, 'cache', 'made-meshes')
    madeforms.MADE = os.path.join(out, 'cache', 'made-meshes.json')
    import takeapart
    takeapart.DIR = os.path.join(out, 'made')
    prefabs.WS = None
    server.GD, server.ED = g, edits.Edits()
    server.ACTIVE, server.NEW_NAME = None, 'PrefabTest.esp'
    return server, out


def _key(g, edid, tag=None):
    return g.key(next(f for f, (i, r) in g.forms.items() if (tag is None or r.tag == tag) and g.edid(f) == edid))


def test_prefab_saved_and_placed():
    """A prefab saved (name, picture, items from the group's middle), listed, placed as the page places it (one
    Undo for all its things), opened in a workspace (the plugin's edits untouched and kept as the recovery copy,
    Save refused meanwhile), changed and saved back, closed."""
    import prefabs
    g = _game()
    server, out = _fresh(g)
    chair, table = _key(g, 'CommonChair01L', 'FURN'), _key(g, 'FarmTable01')
    items = [{'base': table, 'p': [0, 0, 0, 0, 0, 0], 's': 1}, {'base': chair, 'p': [60, 10, 0, 0, 0, 1.5708], 's': 1}]
    r = prefabs.save(server, {'name': 'Table set', 'items': items, 'picture': 'data:image/png;base64,' + PNG, 'from': 'test'})
    assert r['ok'] and r['items'] == 2
    lst = prefabs.listing(server)
    assert [p['name'] for p in lst] == ['Table set'] and lst[0]['picture'] and lst[0]['items'][1]['type'] == 'FURN'
    assert prefabs.picture('Table set').startswith(b'\x89PNG')
    assert prefabs.save(server, {'name': 'Table set', 'items': items})['error'] == 'exists'
    # placed: a new interior, then every thing of the prefab in one /api/place
    room = server.new_place({'name': 'Prefab Room'})['key']
    n = len(server.ED.undo)
    got = server.place({'label': 'Place Table set', 'cell': room,
                        'items': [{'base': i['base'], 'p': [100 + i['p'][0], 200 + i['p'][1], 0, 0, 0, i['p'][5]], 's': 1} for i in lst[0]['items']]})
    assert len(got['keys']) == 2 and len(server.ED.undo) == n + 1 and server.ED.undo[-1][0] == 'Place Table set'
    main = server.ED
    before = dict(main.new)
    # the workspace: a history of its own; recovery keeps the plugin's
    ws = prefabs.ws_open(server, {'file': 'Table set'})
    assert server.ED is not main and len(ws['keys']) == 2 and not server.ED.undo
    assert server.place_info(ws['cell'])['name'] == 'Prefab: Table set'
    server.keep_recovery()
    import json
    with open(server.RECOVERY, encoding='utf-8') as f:
        assert set(json.load(f)['edits']['new']) == set(before)
    assert '/api/save' in prefabs.BLOCKED and '/api/play' in prefabs.BLOCKED
    k = server.place({'label': 'Place', 'cell': ws['cell'], 'items': [{'base': chair, 'p': [-60, 0, 0, 0, 0, 0], 's': 1}]})['keys'][0]
    assert k not in main.new
    things = [server.ED.new[x] for x in server.ED.new]
    r = prefabs.save(server, {'name': 'Table set', 'replace': 'Table set', 'overwrite': True,
                              'items': [{'base': t['base'], 'p': t['p'], 's': t['s']} for t in things]})
    assert r['items'] == 3
    prefabs.ws_close(server)
    assert server.ED is main and main.new == before and prefabs.WS is None
    assert len(prefabs.listing(server)[0]['items']) == 3
    prefabs.rename({'file': 'Table set', 'name': 'Inn table'})
    prefabs.favourite({'file': 'Inn table'})
    lst = prefabs.listing(server)
    assert lst[0]['name'] == 'Inn table' and lst[0]['fav'] and lst[0]['picture']
    prefabs.delete({'file': 'Inn table'})
    assert prefabs.listing(server) == []


def _three_statics(server, g):
    room = server.new_place({'name': 'Collection Room'})['key']
    a, b = _key(g, 'CrateSmallLong03', 'STAT'), _key(g, 'Barrel02Static', 'STAT')
    keys = server.place({'label': 'Place', 'cell': room, 'items': [
        {'base': a, 'p': [0, 0, 0, 0, 0, 0], 's': 1}, {'base': b, 'p': [80, 0, 0, 0, 0, 0.5], 's': 1},
        {'base': b, 'p': [80, 70, 0, 0, 0, 1.0], 's': 1}]})['keys']
    return room, keys, a, b


def test_scol_saved_and_read_back():
    """Make a static collection: one Undo puts one SCOL record and one reference in place of the three statics; Save
    writes the SCOL as xEdit lays it out (EDID, OBND, MODL, then ONAM + DATA of 28-byte placements a part) and its
    model beside the plugin; read back, the parts and placements are the pieces'; Undo brings the pieces back."""
    import espwrite
    import madeforms
    g = _game()
    server, out = _fresh(g)
    room, keys, a, b = _three_statics(server, g)
    n = len(server.ED.undo)
    r = madeforms.make(server, {'keys': keys}, 'scol')
    assert len(server.ED.undo) == n + 1 and server.ED.undo[-1][0].startswith('Make a static collection')
    assert not any(k in server.ED.new for k in keys) and r['keys'][0] in server.ED.new and r['untested']
    assert server.ED.new[r['keys'][0]]['base'] == r['record']
    t = server.new_thing(r['keys'][0], server.ED.new[r['keys'][0]], room)
    assert t['model'].lower() == ('meshes\\' + r['model']).lower()
    assert server.mesh(t['model'])['shapes']               # (drawn from the made mesh before Save)
    rec = dict(server.ED.records['%' + r['record']])
    w = espwrite.Writer(g, server.ED, 'PrefabTest.esp', out)
    w.write()
    done, warn = madeforms.write_meshes(server.ED.records, out)
    assert len(done) == 1 and not warn, warn
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'PrefabTest.esp')])
    try:
        me = len(g2.plugins) - 1
        scol = [f for f, (i, x) in g2.forms.items() if x.tag == 'SCOL']
        assert len(scol) == 1 and g2.edid(scol[0]) == rec['EDID']
        i, x = g2.forms[scol[0]]
        fields = list(__import__('tes4').iter_subrecords(g2.plugins[i].data(x)))
        assert [t for t, _b in fields][:3] == ['EDID', 'OBND', 'MODL']
        assert len(fields[1][1]) == 12 and fields[2][1].rstrip(b'\0').decode() == rec['_model']
        parts = madeforms.parse_scol(fields)
        bases = {g2.key(g2.to_global(me, fid)): pl for fid, pl in parts}
        assert set(bases) == {a, b} and len(bases[a]) == 1 and len(bases[b]) == 2
        assert sorted(len(d) for t, d in fields if t == 'DATA') == [28, 56]
        assert all(abs(v[6] - 1.0) < 1e-6 for v in bases[b])
        rz = sorted(round(v[5], 3) for v in bases[b])
        assert rz == [0.5, 1.0], rz
        refs = [rr for c in g2.interiors if g2.name(c) == 'Collection Room' for rr in g2.refs(c)]
        assert len(refs) == 1 and refs[0]['base'] == scol[0]
        made = os.path.join(out, *('meshes\\' + rec['_model']).split('\\'))
        with open(made, 'rb') as f:
            shapes = nif.mesh_from_nif(f.read())
        assert shapes
    finally:
        for p in g2.plugins:
            p.close()
    server.undo_redo('undo')
    assert all(k in server.ED.new for k in keys) and '%' + r['record'] not in server.ED.records


def test_merged_mesh_written_and_read_back():
    """Merge into one mesh: the pieces' shapes in one NIF (as many vertices as the pieces have, placed where they
    stood), each piece's own collision kept, a new STAT pointing at it in place of them (one Undo); Save writes the
    STAT and the mesh into the plugin's folder, never over a file Skyforge didn't make."""
    import espwrite
    import madeforms
    import meshmerge
    g = _game()
    server, out = _fresh(g)
    room, keys, a, b = _three_statics(server, g)
    want = sum(len(s['p']) // 3 for k in keys for s in nif.mesh_from_nif(g.read_file(g.model_path('STAT', g.describe(server._base_fid(server.ED.new[k]['base']))[3]))))
    r = madeforms.make(server, {'keys': keys}, 'stat')
    assert r['info']['verts'] == want and r['info']['collisions'] >= 3, r['info']
    rec = server.ED.records['%' + r['record']]
    assert rec['_type'] == 'STAT' and rec['_model'].lower().startswith('prefabtest\\')
    data = madeforms.staged(rec['_model'])
    n = nif.Nif(data)
    assert n.bsver == 100 and n.types[0] == 'BSFadeNode' and 'bhkCollisionObject' in n.types
    assert sum(len(s['p']) // 3 for s in nif.mesh_from_nif(data)) == want
    # (each compressed collision mesh targets the root, as all 8,187 of the game's do; pointed at the merge's side
    # nodes, merged meshes made Skyrim close while loading a cell, 7 Dec 2026)
    import checkserve
    assert checkserve.collision_unlike_game(data) == [], checkserve.collision_unlike_game(data)
    # (a barrel's first corner lands where that barrel stood, turned as it was)
    bar = nif.mesh_from_nif(g.read_file(g.model_path('STAT', g.describe(g.from_key(b))[3])))[0]['p'][:3]
    p = server.ED.refs.get(keys[1]) or {'p': [80, 0, 0, 0, 0, 0.5]}
    q = meshmerge._app(meshmerge.euler_matrix(0, 0, 0.5), bar)
    lo = meshmerge.obnd(r['info'])
    origin = server.ED.new[r['keys'][0]]['p']
    expect = (80 + q[0] - origin[0], q[1] - origin[1], q[2] - origin[2])
    pts = [tuple(s['p'][k:k + 3]) for s in nif.mesh_from_nif(data) for k in range(0, len(s['p']), 3)]
    assert min(sum((x - y) ** 2 for x, y in zip(e, expect)) for e in pts) < 0.01
    assert lo[0] <= expect[0] <= lo[3]
    # a file Skyforge didn't make is never written over
    dst = os.path.join(out, 'meshes', *rec['_model'].split('\\'))
    os.makedirs(os.path.dirname(dst))
    with open(dst, 'wb') as f:
        f.write(b'not ours')
    done, warn = madeforms.write_meshes(server.ED.records, out)
    assert not done and warn
    with open(dst, 'rb') as f:
        assert f.read() == b'not ours'
    os.remove(dst)
    done, warn = madeforms.write_meshes(server.ED.records, out)
    assert len(done) == 1 and not warn
    espwrite.Writer(g, server.ED, 'PrefabTest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'PrefabTest.esp')])
    try:
        stat = next(f for f in g2.forms if g2.edid(f) == rec['EDID'])
        btype, _e, _n, model = g2.describe(stat)
        assert btype == 'STAT' and model.lower() == rec['_model'].lower()
        f = g2.fields(stat)
        assert struct.unpack('<6h', f['OBND']) == tuple(meshmerge.obnd(r['info']))
        with open(os.path.join(out, 'meshes', *model.split('\\')), 'rb') as fh:
            assert nif.mesh_from_nif(fh.read())
    finally:
        for p in g2.plugins:
            p.close()


def test_prefab_suggestions():
    """Suggested prefabs from the game's own cells: furniture groups found by co-occurrence (an anvil with its
    grindstone and workbench, a bar counter, a table with its bench) each with its things placed round the middle."""
    import prefabs
    g = _game()
    server, out = _fresh(g)
    import home
    home_was = home.HOME
    home.HOME = out
    try:
        s = prefabs.suggestions(server)
    finally:
        home.HOME = home_was
    assert len(s) >= 20
    edids = [{i['edid'] for i in x['items']} for x in s]
    assert any('CraftingBlacksmithAnvil' in e and 'CraftingBlacksmithSharpeningWheel' in e for e in edids)
    assert any(any(x.startswith('Bar') for x in e) for e in edids)
    for x in s:
        assert len(x['items']) >= 2 and min(i['p'][2] for i in x['items']) == 0

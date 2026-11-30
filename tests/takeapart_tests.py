"""Take apart (takeapart.py): a placed static collection or merged mesh back into its pieces, where they stood, one
Undo; before Save, after Save and a restart (fresh edits, the plugin loaded as the game), and a SCOL another tool
made. Run by tests/run.py; everything is written into temporary folders, never the game's."""
import math
import os
import shutil
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import gamedata     # noqa: E402

PLACES = [(0, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 1.0), (1, [80.0, 0.0, 0.0, 0.0, 0.0, 0.5], 1.0),
          (1, [80.0, 70.0, 0.0, 0.0, 0.0, 1.0], 1.2)]


def _game():
    main = sys.modules.get('__main__')
    if main is not None and hasattr(main, 'game'):
        return main.game()
    return gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])


def _fresh(g):
    import edits
    import home
    import madeforms
    import prefabs
    import server
    import takeapart
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    prefabs.DIR = os.path.join(out, 'prefabs')
    madeforms.STAGE = os.path.join(out, 'cache', 'made-meshes')
    madeforms.MADE = os.path.join(out, 'cache', 'made-meshes.json')
    takeapart.DIR = os.path.join(out, 'made')
    prefabs.WS = None
    server.GD, server.ED = g, edits.Edits()
    server.ACTIVE, server.NEW_NAME = None, 'ApartTest.esp'
    return server, out


def _key(g, edid, tag):
    return g.key(next(f for f, (i, r) in g.forms.items() if r.tag == tag and g.edid(f) == edid))


def _placed(server, g, x0=1000.0, y0=-500.0, z0=64.0):
    room = server.new_place({'name': 'Apart Room'})['key']
    bases = [_key(g, 'CrateSmallLong03', 'STAT'), _key(g, 'Barrel02Static', 'STAT')]
    items = [{'base': bases[b], 'p': [x0 + p[0], y0 + p[1], z0 + p[2]] + p[3:], 's': s} for b, p, s in PLACES]
    keys = server.place({'label': 'Place', 'cell': room, 'items': items})['keys']
    return room, keys, items


def _same(got, want, tol=1e-3):
    """Pieces (base, p, s) equal as multisets, positions within tol, turns as angles."""
    def ang(a, b):
        d = (a - b) % (2 * math.pi)
        return min(d, 2 * math.pi - d)
    left = list(want)
    for b, p, s in got:
        hit = next((w for w in left if w[0] == b and abs(w[2] - s) < 1e-4
                    and all(abs(p[k] - w[1][k]) < tol for k in range(3))
                    and all(ang(p[k], w[1][k]) < 1e-4 for k in range(3, 6))), None)
        assert hit is not None, ('no match for', b, p, s, left)
        left.remove(hit)
    assert not left, left


def _pieces_now(server, keys):
    return [(server.ED.new[k]['base'], server.ED.new[k]['p'], server.ED.new[k]['s']) for k in keys]


def _save_and_restart(server, g, out, name='ApartTest.esp'):
    """Save through the Writer into a temp folder, then load the game again with it and start with no edits (as a
    restart does); the plugin is the active file."""
    import edits
    import espwrite
    import madeforms
    folder = os.path.join(out, 'data%d' % len(os.listdir(out)))
    os.makedirs(folder)
    espwrite.Writer(server.GD, server.ED, name, folder).write()
    madeforms.write_meshes(server.ED.records, folder)
    plugins = [p.path for p in g.plugins] + [os.path.join(folder, name)]
    g2 = gamedata.GameData(g.data_dir, plugins)
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), name, None
    return g2, folder


def _ref_in(g2, room_name):
    return [r for c in g2.interiors if g2.name(c) == room_name for r in g2.refs(c)]


def test_take_apart_merged_mesh():
    """Merge into one mesh, then Take apart: the one reference replaced by the three pieces (base, place, turn,
    scale as they were), one Undo; the merged STAT, now unused, is offered for removal with where its mesh is;
    Undo puts the merged mesh back. Its pieces are kept with the record and in the plugin's file in home/made."""
    import madeforms
    import takeapart
    g = _game()
    server, out = _fresh(g)
    room, keys, items = _placed(server, g)
    r = madeforms.make(server, {'keys': keys}, 'stat')
    rec = server.ED.records['%' + r['record']]
    assert rec['_pieces'] and os.path.isfile(os.path.join(takeapart.DIR, 'ApartTest.json'))
    assert takeapart.recall(rec['_model']) == rec['_pieces']
    kn = takeapart.known(server)
    assert ('meshes\\' + rec['_model']).lower() in kn['models']
    n = len(server.ED.undo)
    got = takeapart.take_apart(server, {'keys': r['keys']})
    assert len(server.ED.undo) == n + 1 and server.ED.undo[-1][0] == 'Take apart: ' + rec['EDID']
    assert r['keys'][0] not in server.ED.new and len(got['keys']) == 3
    _same(_pieces_now(server, got['keys']), [(i['base'], i['p'], i['s']) for i in items])
    assert all(server.ED.new[k]['cell'] == room for k in got['keys'])
    assert len(got['unused']) == 1 and got['unused'][0]['record'] == r['record'] and not got['unused'][0]['saved']
    assert got['unused'][0]['mesh'].startswith(madeforms.STAGE) and os.path.isfile(got['unused'][0]['mesh'])
    server.undo_redo('undo')
    assert r['keys'][0] in server.ED.new and not any(k in server.ED.new for k in got['keys'])
    # removing the unused record (offered, its own Undo); the mesh stays in the cache
    server.undo_redo('redo')
    takeapart.remove_record(server, {'record': r['record']})
    assert '%' + r['record'] not in server.ED.records and os.path.isfile(got['unused'][0]['mesh'])


def test_take_apart_after_save_and_restart():
    """A merged mesh and a static collection made, saved (Writer into a temp folder), the game loaded again with the
    plugin and the edits empty (a restart): both are drawn in their cell (SCOL too), both still come apart with
    every piece where it stood, one Undo; their records, unused, can be removed (marked deleted at the next Save)."""
    import madeforms
    import takeapart
    import tes4
    g = _game()
    server, out = _fresh(g)
    room, keys, items = _placed(server, g)
    m = madeforms.make(server, {'keys': keys}, 'stat')
    _r2, keys2, items2 = _placed(server, g, x0=-2000.0)
    server.ED.apply('Move', {k: dict(server.ED.new[k], cell=room) for k in keys2})
    sc = madeforms.make(server, {'keys': keys2}, 'scol')
    medid = server.ED.records['%' + m['record']]['EDID']
    sedid = server.ED.records['%' + sc['record']]['EDID']
    g2, folder = _save_and_restart(server, g, out)
    try:
        refs = _ref_in(g2, 'Apart Room')
        by = {g2.edid(r['base']): r for r in refs}
        assert set(by) == {medid, sedid}, by
        cell = g2.key(g2.ref_cell[refs[0]['ref']])
        drawn = {t['base']: t for t in server.cell_things(g2.from_key(cell))}
        assert drawn[sedid]['type'] == 'SCOL' and drawn[sedid]['model'] and drawn[medid]['model']
        kn = takeapart.known(server)
        assert drawn[medid]['model'].lower() in kn['models']
        rk = {e: g2.key(r['ref']) for e, r in by.items()}
        n = len(server.ED.undo)
        got = takeapart.take_apart(server, {'keys': [rk[medid], rk[sedid]]})
        assert len(server.ED.undo) == n + 1 and len(got['keys']) == 6
        assert server.ED.refs[rk[medid]]['removed'] and server.ED.refs[rk[sedid]]['removed']
        mine = [k for d in got['done'] if d['edid'] == medid for k in d['pieces']]
        theirs = [k for d in got['done'] if d['edid'] == sedid for k in d['pieces']]
        _same(_pieces_now(server, mine), [(i['base'], i['p'], i['s']) for i in items], tol=0.01)
        _same(_pieces_now(server, theirs), [(i['base'], i['p'], i['s']) for i in items2], tol=0.01)
        assert all(server.ED.new[k]['cell'] == cell for k in got['keys'])
        un = {u['edid']: u for u in got['unused']}
        assert set(un) == {medid, sedid} and all(u['saved'] for u in un.values())
        assert un[medid]['mesh'].startswith(folder) and os.path.isfile(un[medid]['mesh'])
        # removing the two records: kept as removals, written as deleted records at the next Save
        for u in un.values():
            takeapart.remove_record(server, {'record': u['record']})
        out2 = os.path.join(out, 'again')
        os.makedirs(out2)
        shutil.copyfile(os.path.join(folder, 'ApartTest.esp'), os.path.join(out2, 'ApartTest.esp'))   # (Save writes over it)
        import espwrite
        espwrite.Writer(server.GD, server.ED, 'ApartTest.esp', out2).write()
        p = tes4.PluginFile(os.path.join(out2, 'ApartTest.esp'))
        try:
            flags = {tes4.zstr(p.fields(r).get('EDID', b'')): r.flags for r, _x in p.walk() if r.tag in ('STAT', 'SCOL')}
            assert flags[medid] & tes4.DELETED and flags[sedid] & tes4.DELETED, flags
            assert os.path.isfile(un[medid]['mesh'])        # (the mesh file is never deleted)
        finally:
            p.close()
    finally:
        for p in g2.plugins:
            p.close()


def test_take_apart_turned_scaled_foreign_scol():
    """A static collection of another plugin (not the active one), its reference turned a quarter and doubled in
    size: the pieces come out turned and spread with it; nothing is offered for removal (not this plugin's)."""
    import edits
    import madeforms
    import takeapart
    g = _game()
    server, out = _fresh(g)
    room, keys, items = _placed(server, g, x0=0.0, y0=0.0, z0=0.0)
    sc = madeforms.make(server, {'keys': keys}, 'scol')
    origin = list(server.ED.new[sc['keys'][0]]['p'])
    g2, folder = _save_and_restart(server, g, out, name='OtherMod.esp')
    try:
        server.ACTIVE, server.NEW_NAME = None, 'Mine.esp'
        ref = g2.key(_ref_in(g2, 'Apart Room')[0]['ref'])
        server.ED = edits.Edits()
        st = server._ref_state(ref)
        st['p'] = st['p'][:5] + [math.pi / 2]
        st['s'] = 2.0
        server.ED.apply('Turn', {ref: st})
        got = takeapart.take_apart(server, {'keys': [ref]})
        assert not got['unused'] and len(got['keys']) == 3
        # the game turns clockwise seen from above: (x, y) from the middle -> (y, -x) for a quarter, then x2
        want = []
        for i in items:
            dx, dy, dz = (i['p'][k] - origin[k] for k in range(3))
            want.append((i['base'], [origin[0] + 2 * dy, origin[1] - 2 * dx, origin[2] + 2 * dz,
                                     0.0, 0.0, i['p'][5] + math.pi / 2], i['s'] * 2))
        _same(_pieces_now(server, got['keys']), want, tol=0.02)
    finally:
        for p in g2.plugins:
            p.close()


def test_take_apart_refuses_plainly():
    """An ordinary static: nothing to take apart. A merged mesh made before Skyforge kept its pieces (no list in the
    record nor in home/made): said it can't be taken apart, nothing changed."""
    import madeforms
    import server as _s
    import takeapart
    g = _game()
    server, out = _fresh(g)
    room, keys, items = _placed(server, g)
    n = len(server.ED.undo)
    r = takeapart.post(server, '/api/takeapart', {'keys': keys[:1]})
    assert 'nothing to take apart' in r['error'] and len(server.ED.undo) == n
    m = madeforms.make(server, {'keys': keys}, 'stat')
    server.ED.records['%' + m['record']].pop('_pieces')
    shutil.rmtree(takeapart.DIR)
    n = len(server.ED.undo)
    r = takeapart.post(server, '/api/takeapart', {'keys': m['keys']})
    assert 'made before Skyforge kept its pieces' in r['error'] and len(server.ED.undo) == n, r
    assert ('meshes\\' + server.ED.records['%' + m['record']]['_model']).lower() in takeapart.known(server)['old']
    assert _s is server

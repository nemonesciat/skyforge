"""The shelf (shelfserve.py): what places like the open one hold, by group, learnt from the load order; Everything by
kind; the pictures kept and given back. Reads the game; writes only into a temp folder."""
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))


def _shelf_server():
    import edits
    import gamedata
    import server
    import shelfserve
    # (a GameData of its own: one left by an earlier test may have its files closed, and the index can't be read)
    if not getattr(_shelf_server, 'gd', None):
        _shelf_server.gd = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
    server.GD = _shelf_server.gd
    server.ED = edits.Edits()
    t0 = time.time()
    while shelfserve.index() is None:
        assert time.time() - t0 < 120, 'the index took too long'
        time.sleep(0.3)
    return server, shelfserve


def _bases(group):
    return [i['base'] for i in group['items']] + [v['base'] for i in group['items'] for v in i.get('variants', [])]


def test_shelf_here():
    """Breezehome's shelf holds Whiterun's own furniture, rugs and pieces, grouped; Bleak Falls Barrow's the Nordic
    ruin's; outside Riverwood, its pines and rocks. No markers, no person the game stands in one place only, no
    placeholder 'Dummy' things; records sharing a mesh folded under one."""
    server, shelfserve = _shelf_server()
    gd = server.GD
    r = shelfserve.here('Skyrim.esm:0165A8')
    g = {x['name']: x for x in r['groups']}
    assert r['similar'] >= 10 and not r['outside']
    for name in ('Furniture', 'Wall', 'Rugs', 'Containers', 'Lights', 'Books', 'Clutter', 'Pieces'):
        assert name in g, (name, list(g))
    assert any(b.startswith('CommonChair') for b in _bases(g['Furniture']))
    assert any(b.startswith('Rug') for b in _bases(g['Rugs']))
    assert any(b.startswith('WRInt') for b in _bases(g['Pieces']))      # (Whiterun's own interior kit)
    assert any(i.get('variants') for i in g['Furniture']['items']), 'variants folded under one'
    every = [b for x in r['groups'] for b in _bases(x)]
    assert not [b for b in every if 'marker' in b.lower() or b.lower().startswith('dummy')], 'no markers, no placeholders'
    for x in r['groups']:
        for it in x['items']:
            assert it['key'] and it['type'] and ('model' in it or it['type'] == 'LIGH' or it.get('actor')), it
    # (a person stood in one cell only is left out)
    if 'People' in g:
        ix = shelfserve.index()
        for it in g['People']['items']:
            assert len(ix['base_cells'][gd.from_key(it['key'])]) >= 2, it['base']
    bfb = next(c for c in gd.interiors if gd.edid(c) == 'BleakFallsBarrow01')
    g2 = {x['name']: x for x in shelfserve.here(gd.key(bfb))['groups']}
    assert any(b.startswith('Nor') for b in _bases(g2['Pieces'])) and any('Draugr' in b for b in _bases(g2['Containers']))
    rw = next(c for c in gd.ext_cells if gd.cell_grid(c) == (5, -11) and gd.edid(gd.ext_cells[c]) == 'Tamriel')
    r3 = shelfserve.here(gd.key(rw))
    g3 = {x['name']: x for x in r3['groups']}
    assert r3['outside'] and r3['groups'][0]['name'] == 'Trees'
    assert any('Pine' in b for b in _bases(g3['Trees'])) and any(b.startswith('Rock') for b in _bases(g3['Rocks']))


def test_shelf_everything_and_pictures():
    """Everything: the most placed first, markers left out, a search; pictures kept by the server for the load
    order and given back, anything but a small PNG refused."""
    import home
    server, shelfserve = _shelf_server()
    e = shelfserve.everything('FURN')
    names = [i['base'] for i in e['items']]
    assert e['total'] > 100 and not [n for n in names if 'marker' in n.lower()]
    uses = [i['uses'] for i in e['items']]
    assert uses == sorted(uses, reverse=True) or uses[0] >= uses[-1]
    assert 'FoodSweetroll' in [i['base'] for i in shelfserve.everything('ALCH', 'sweet')['items']]
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = home.HOME
    home.HOME = out
    try:
        assert shelfserve.thumb_get({'id': 'm:meshes\\x.nif|1'}) is None
        png = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
        assert shelfserve.thumb_put({'id': 'm:meshes\\x.nif|1', 'png': png})['ok']
        got = shelfserve.thumb_get({'id': 'm:meshes\\x.nif|1'})
        assert got and got.startswith(b'\x89PNG')
        assert os.path.dirname(shelfserve._thumb_path('a')).startswith(os.path.join(out, 'cache', 'thumbs'))
        for bad in ({'id': 'x', 'png': 'data:image/jpeg;base64,AAAA'}, {'id': 'x', 'png': 'data:image/png;base64,AAAA'},
                    {'id': '', 'png': png}):
            try:
                shelfserve.thumb_put(bad)
                raise AssertionError('kept a bad picture')
            except ValueError:
                pass
    finally:
        home.HOME = keep


def test_shelf_index_failure_said():
    """If the index can't be made (here: a GameData whose files were closed), the shelf says why and tries again,
    rather than "Learning…" for ever."""
    import edits
    import gamedata
    import server
    import shelfserve
    g = gamedata.GameData(plugins=['Skyrim.esm'])
    for p in g.plugins:
        p.close()
    keep = server.GD
    server.GD, server.ED = g, edits.Edits()
    try:
        t0 = time.time()
        r = shelfserve.everything('STAT')
        while shelfserve._IX.get('state') == 'building' and time.time() - t0 < 60:
            time.sleep(0.2)
        r = shelfserve.everything('STAT')
        assert r.get('building') and 'Could not learn' in r['what'], r
    finally:
        server.GD = keep
        shelfserve._IX.update(gd=None, state='none')


def test_plugin_cell_and_mine():
    """A saved plugin's own things in a cell (Changes › In the plugin, a cell opened), and the same things marked
    'mine' in the Render Window's list (Select only my plugin's things); Save's map of new keys to saved ones."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = home.BACKUPS, server.GD, server.ED, server.ACTIVE
    home.BACKUPS = os.path.join(out, 'backups')
    g = gamedata.GameData(plugins=['Skyrim.esm'])
    try:
        ed = edits.Edits()
        made = []
        for x in (0, 60):
            k = ed.new_key()
            made.append(k)
            ed.apply('Place', {k: {'base': 'Skyrim.esm:0B9E00', 'cell': 'Skyrim.esm:0165A8', 'p': [x, 0, 64, 0, 0, 0], 's': 1.0}})
        w = espwrite.Writer(g, ed, 'CellTest.esp', out)
        w.write()
        assert set(made) <= set(w.made), 'Save knows what each new thing became'
        for p in g.plugins:
            p.close()
        g2 = gamedata.GameData(plugins=['Skyrim.esm', os.path.join(out, 'CellTest.esp')])
        server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'CellTest.esp'
        r = server.plugin_cell('Skyrim.esm:0165A8')
        assert r['n'] == 2 and all(x['sub'].startswith('placed') and x['label'] == 'Chair' for x in r['rows']), r
        assert all(x['go']['kind'] == 'thing' and x['key'].startswith('CellTest.esp:') for x in r['rows'])
        things = server.cell_things(g2.from_key('Skyrim.esm:0165A8'))
        mine = [t['key'] for t in things if t.get('mine')]
        assert sorted(mine) == sorted(x['key'] for x in r['rows']), (mine, r['rows'])
        assert len(things) > 300 and len(mine) == 2, 'only the plugin\'s own are mine'
        for p in g2.plugins:
            p.close()
    finally:
        home.BACKUPS, server.GD, server.ED, server.ACTIVE = keep


def test_scatter_inside_what_lies_here():
    """Scatter inside (groundserve.scatter_inside): what lies on the floors of interiors built like the open one, from
    the shelf's index. Embershard Mine: the mine's own rock piles and dirt mounds; Bleak Falls Barrow: Nordic rubble;
    Breezehome: hay, not its floor tiles. Small loose dressing only: no markers, walls, floors, pipes or furniture; at
    most three from one mesh folder; an outside cell refused (What grows here works there)."""
    import os.path
    import survey
    server, shelfserve = _shelf_server()
    gd = server.GD
    def at(edid):
        return gd.key(next(c for c in gd.interiors if gd.edid(c) == edid))
    mine = server.scatter_inside(at('EmbershardMine01'))
    assert mine['kind'] == 'mine' and mine['similar'] >= 10 and 3 <= len(mine['items']) <= 8, mine
    models = [survey._norm(gd.describe(gd.from_key(i['key']))[3]) for i in mine['items']]
    assert any('dungeons'+chr(92)+'mines'+chr(92) in m for m in models), models
    for m in models:
        assert not any(w in m for w in ('marker', 'wall', 'floor', 'pipe', 'door')), m
    folders = [os.path.dirname(m) for m in models]
    assert max(folders.count(f) for f in folders) <= 3, folders
    assert mine['items'][0]['w'] == 10 and all(1 <= i['w'] <= 10 for i in mine['items'])
    bfb = server.scatter_inside(at('BleakFallsBarrow01'))
    assert bfb['kind'] == 'Nordic ruin' and any(i['edid'].startswith('NorRubble') for i in bfb['items']), bfb
    home = server.scatter_inside(at('WhiterunBreezehome'))
    assert any(i['edid'].startswith('Hay') for i in home['items']), home
    assert not any('Floor' in i['edid'] for i in home['items']), home
    rw = next(c for c in gd.ext_cells if gd.cell_grid(c) == (5, -11) and gd.edid(gd.ext_cells[c]) == 'Tamriel')
    try:
        server.scatter_inside(gd.key(rw))
        raise AssertionError('an outside cell must be refused')
    except ValueError:
        pass


def test_kit_fit_builds_like_the_game():
    """The building brushes' measurements (shelfserve.kit_fit), from the game's own rooms built with Whiterun's house
    floor: a storey 248-256 apart with the loft floor upstairs, the house wall, corner and doorway standing on a tile's
    open side (its middle at the piece's origin), the ladder Breezehome climbs by as the stairs, the house roof's edge,
    and nothing from the other families sharing the kit folder (Dragonsreach's cellars, shops, the temple)."""
    server, shelfserve = _shelf_server()
    gd = server.GD
    floor = next(f for f in shelfserve.kits()[r'architecture\whiterun\wrinteriors'] if gd.edid(f) == 'WRIntFloorMid01')
    f = shelfserve.kit_fit(r'architecture\whiterun\wrinteriors', 256, gd.key(floor))
    name = lambda k: gd.edid(gd.from_key(k)) if k else None
    assert 240 <= f['storey'] <= 264, f['storey']
    assert name(f['upper']) == 'WRIntLoftMid01'
    assert name(f['wall']) == 'WRIntWallStr01' and name(f['corner']) == 'WRIntWallCor01'
    assert name(f['doorway']) == 'WRIntWallStrDoor01'
    assert name(f['stair']) == 'WRIntLadder01' and f['pieces'][f['stair']]['box']
    assert name(f['roof']) == 'WRIntRoofStr01'
    w = f['pieces'][f['wall']]
    assert len(w['open']) == 1 and abs(w['v'][2]) <= 16 and max(abs(w['v'][0]), abs(w['v'][1])) <= 16, w
    assert len(f['pieces'][f['corner']]['open']) == 2
    for slot in ('wall', 'corner', 'doorway', 'roof'):
        assert not name(f[slot]).startswith(('WRDun', 'WRTemp')), (slot, name(f[slot]))
    # (the floor a builder starts on: a house's, not Dragonsreach's stone (the kit's most placed) nor the loft (upstairs))
    best = shelfserve.best_floor(r'architecture\whiterun\wrinteriors', 256)['floor']
    assert name(best) in ('WRIntFloorMid01', 'WRIntFloorMid02'), name(best)      # (both are the houses' floors)
    bf = shelfserve.kit_fit(r'architecture\whiterun\wrinteriors', 256, best)
    assert name(bf['wall']) == 'WRIntWallStr01' and name(bf['stair']) == 'WRIntLadder01' and name(bf['upper']) == 'WRIntLoftMid01'
    # (without a floor named: the walls and corners of the whole kit, as before)
    g = shelfserve.kit_fit(r'architecture\whiterun\wrinteriors', 256)
    assert g['wall'] and g['corner']


def test_similar_records_to_swap_through():
    """Swap through similar (] / [ / Alt+wheel): the records like a placed thing's base are its editor ID family in the
    same model folder (Nordic small-room middles with their icy twins; a wall front with the other wall fronts), not
    the whole kit; a piece with no family of its own gets its folder."""
    server, shelfserve = _shelf_server()
    gd = server.GD
    key = lambda edid: gd.key(next(f for f in gd.forms if gd.forms[f][1].tag == 'STAT' and gd.edid(f) == edid))
    r = shelfserve.similar(key('NorRmSmMid01'))
    names = [i['base'] for i in r['items']]
    assert names[r['at']] == 'NorRmSmMid01' and 'NorRmSmMid01ice' in names and 'NorRmSmMid02' in names, names
    assert all(n.startswith('NorRmSmMid') for n in names), names
    w = [i['base'] for i in shelfserve.similar(key('NorRmSmWallFront02'))['items']]
    assert len(w) >= 5 and all(n.startswith('NorRmSmWallFront') for n in w), w
    # (a piece alone in its family gets only the folder's things of about its size: a tester's Riften chimney had
    # cycled through banner anchors, bowls, shelves and dock ramps, 8 Dec 2026)
    c = shelfserve.similar(key('RTChimney01'))['items']
    names = [i['base'] for i in c]
    for bad in ('RTBannerAnchor01', 'RiftenTempleofMaraBowl01', 'RTWallShelf01', 'RTDockRamp01'):
        assert bad not in names, names
    # (made of the same stuff: the Riften fireplaces share its stone textures; nothing else in its folder does)
    tex = shelfserve._textures(gd.describe(gd.from_key(key('RTChimney01')))[3])
    assert tex, 'the chimney has no textures read'
    others = [i for i in c if i['base'] != 'RTChimney01']
    print('  chimney swaps through', [i['base'] for i in others])
    for i in others:
        assert shelfserve._textures(gd.describe(gd.from_key(i['key']))[3]) & tex, i['base']
    assert {'RTFireplace01', 'RTFireplaceTall01'} <= {i['base'] for i in others}, others

"""Decals and the Decal brush (6 Dec 2026, a tester's idea; decalserve.py, web/decals.js). Imported by tests/run.py."""
import math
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


def test_decal_brush():
    """The game's decals (TXST with DODT) are listed with their size and texture, a decal sheet (2 x 2) said; placing
    one works like any thing (one Undo), it is drawn (its picture, not a hidden marker) and the game's own placed
    decals are drawn too; Save writes it as a plain REFR of the Texture Set, turned as placed, as the game's are."""
    import edits
    import espwrite
    import gamedata
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    rows = server.decals()['decals']
    by = {r['edid']: r for r in rows}
    blood, mark = by['DecalBloodSprayGround'], by['ShadowMarkLootStone01']
    assert blood['sub'] and not mark['sub'] and mark['tex'].lower().startswith('textures\\')
    assert (blood['wmin'], blood['wmax'], blood['hmin'], blood['hmax']) == (42.0, 64.0, 25.0, 45.0)
    assert g.read_file(blood['tex']), blood['tex']
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    ck = g.key(cell)
    p = [10.0, 20.0, 1.5, math.pi / 2, 0.0, 0.3]
    k = server.place({'cell': ck, 'items': [{'base': blood['key'], 'p': p, 's': 1.2}],
                      'label': 'Decal brush: 1 decal'})['keys'][0]
    assert server.ED.undo[-1][0] == 'Decal brush: 1 decal'
    t = next(x for x in server.cell_things(cell) if x['key'] == k)
    assert t['decal']['tex'] == blood['tex'] and not t.get('marker'), t
    # (one of the game's own decals is drawn too)
    game_dec = None
    for c in list(g.interiors)[:2000]:
        for r in g.refs(c):
            if r['base'] in g.forms and g.forms[r['base']][1].tag == 'TXST':
                game_dec = (c, r)
                break
        if game_dec:
            break
    assert game_dec, 'a game interior with a decal'
    drawn = [x for x in server.cell_things(game_dec[0]) if x['key'] == g.key(game_dec[1]['ref'])]
    assert drawn and drawn[0].get('decal') and not drawn[0].get('marker'), drawn
    # (saved and read back)
    out = tempfile.mkdtemp(prefix='skyforge-decal-')
    espwrite.Writer(g, server.ED, 'DecalTest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'DecalTest.esp')])
    ai = g2.names.index('decaltest.esp')
    refs = [r for r in g2.refs(cell) if g2.forms.get(g2.from_key(g2.key(r['ref'])), (None,))[0] == ai]
    assert len(refs) == 1 and g2.forms[refs[0]['base']][1].tag == 'TXST' and g2.edid(refs[0]['base']) == 'DecalBloodSprayGround'
    assert all(abs(a - b) < 1e-3 for a, b in zip(list(refs[0]['pos']) + list(refs[0]['rot']), p)), refs[0]
    assert abs(refs[0]['scale'] - 1.2) < 1e-4
    for pl in g2.plugins:
        pl.close()


def test_preview_clears_the_last_model():
    """The owner, 6 Dec 2026: two bookshelves drawn over each other in the Object Window's preview. A record with
    nothing to draw (a keyword) forgot the model shown without taking it out of the preview's scene. Every way out of
    pvLoad that shows nothing, and every new model, goes through pvClear (walked in the page: bookshelf, keyword,
    table, keyword, bookshelf: one model or none each time)."""
    import re
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web', 'preview.js'),
               encoding='utf-8').read()
    body = src[src.index('async function pvLoad'):src.index('function pvFrame')]
    assert 'PVW.live = null' not in body, 'forgetting the model without taking it out of the scene'
    assert body.count('pvClear()') >= 2 and 'PVW.pivot = pivot' in body
    assert re.search(r"function pvClear\(\)\{\s*if \(PVW.pivot && PVW.scene\) PVW.scene.remove\(PVW.pivot\)", src)


def test_dress_a_build_menu_item():
    """The owner, 6 Dec 2026: Hearthfire's build-menu "Tall Bookshelf" (BYOHHouseInteriorPart117BookshelfTall05, a Misc.
    Item with the menu model BYOHinterfaceNobleShelf02) placed and Dress it pressed: "The game never puts anything on
    Tall Bookshelf" read as nonsense. Now it says it's the build-menu item and which shelf the game places (NobleShelf02),
    which Dress it does dress."""
    import dressserve
    import edits
    import gamedata
    import shelfserve
    import server
    g = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', 'HearthFires.esm'])
    keep = (server.GD, server.ED)
    server.GD, server.ED = g, edits.Edits()
    try:
        tall = next(f for f in g.forms if g.edid(f) == 'BYOHHouseInteriorPart117BookshelfTall05')
        assert dressserve._stands_for(tall)[1] == 'NobleShelf02'
        cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
        k = server.place({'cell': g.key(cell), 'items': [{'base': g.key(tall), 'p': [9000, 9000, -3000, 0, 0, 0], 's': 1.0}]})['keys'][0]
        try:
            dressserve.dress({'cell': g.key(cell), 'key': k})
            raise AssertionError('a build-menu item dressed')
        except ValueError as e:
            assert 'build-menu item' in str(e) and 'Place NobleShelf02 instead' in str(e), e
        assert dressserve.examples(next(f for f in g.forms if g.edid(f) == 'NobleShelf02'))
    finally:
        server.GD, server.ED = keep
        for p in g.plugins:
            p.close()


def test_search_finds_the_games_own_words():
    """The owner, 6 Dec 2026: "booksh" in the Object Window found only Hearthfire's build-menu items; the game's shelves
    are named Shelf. Everyday words find the game's own (recordserve.SEARCH_ALSO), as typed first, while typing too; a
    * search stays as typed."""
    import edits
    import recordserve
    import server
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    assert recordserve.search_words('booksh') == ['booksh', 'shelf']
    assert 'rug' in recordserve.search_words('carpet') and recordserve.search_words('nor*shelf') == ['nor*shelf']
    stat = [r['edid'] for r in server.records('STAT', 'booksh')['records']]
    assert 'CommonShelf01' in stat and 'UpperShelf01' in stat, stat[:10]
    every = server.find_records('bookshelf', limit=300)
    eds = [r['edid'] for r in every]
    assert 'CommonShelf01' in eds or 'NobleShelf01' in eds, eds[:20]
    exact = [r['edid'] for r in server.find_records('commonshelf', limit=300)]
    assert exact and exact[0].lower().startswith('commonshelf')


def test_plugin_cells_can_be_opened():
    """A tester, 6 Dec 2026: Changes › In the plugin listed "WhiterunOrigin 129 placed" but the cell couldn't be opened
    to its things: the ▸ stood 16px left of the panel (absolute, margin-left -16px, in a row with no position).
    Measured in the page after: at x 3, and opening the cell lists what the plugin placed there."""
    css = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web', 'skyforge.css'),
               encoding='utf-8').read()
    rule = next(ln for ln in css.splitlines() if ln.startswith('.chg-r .chg-tw{'))
    assert 'margin-left:-' not in rule and 'left:3px' in rule, rule
    assert '.chg-r:has(> .chg-tw){position:relative}' in css.replace('.chg-r.chg-r2, ', '')


def test_decals_land_on_their_face_and_paint_on_meshes():
    """A tester, 6 Dec 2026: (1) moved decals stood up on end with Lean with the ground (leanTo turns a thing's up to
    the slope; a decal faces along its own +Y); (2) outside the brush painted only on the landscape (hitThing goes by
    what may be picked: with Picking or "only my plugin's things" it went through buildings to the land). Walked in the
    page: a moved floor decal kept its turn and lay 1.4 above the floor; with only-mine picking, the brush's pick hit
    WRHouseStores01 where hitThing said land."""
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    h = open(os.path.join(web, 'handling.js'), encoding='utf-8').read()
    land = h[h.index('function landEach('):h.index('function landEach(') + 300]
    assert 'isDecal(n)) landDecal' in land and 'filter(n => !isDecal(n))' in land
    sel = h[h.index('  landSelected = () => {'):h.index('  landSelected = () => {') + 600]
    assert 'W.sel.filter(isDecal)' in sel
    d = open(os.path.join(web, 'decals.js'), encoding='utf-8').read()
    dab = d[d.index('function decDab('):d.index('function decDab(') + 200]
    assert 'decHit(e)' in dab and 'hitThing' not in dab
    assert 'visibleGroups()' in d[d.index('function decHit('):d.index('function decDab(')]


def test_landing_goes_by_the_mesh():
    """A tester, 6 Dec 2026: a tent leaned with the ground landed by the bottom of its box, not its mesh. Landing
    (Drop to what's below, landing after a move, Lean with the ground) measures the drawn points (world.js meshBox).
    Walked in the page: a bedroll tipped 25 degrees, whose turned box reached 6.1 below its mesh, landed with its lowest
    point exactly on the floor both ways."""
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    w = open(os.path.join(web, 'world.js'), encoding='utf-8').read()
    assert 'function meshBox(g)' in w
    drop = w[w.index('function dropDown('):w.index('function dropDown(') + 200]
    assert 'meshBox(g)' in drop and 'setFromObject' not in drop
    h = open(os.path.join(web, 'handling.js'), encoding='utf-8').read()
    land = h[h.index('function landEach('):h.index('function landEach(') + 400]
    assert 'meshBox(n)' in land


def test_data_list_filter_and_sort():
    """A tester with 645 mods, 6 Dec 2026: "name and other sort filters" in File › Data. The list has a filter (words of
    a name or mod, or ticked / light / master / active / on / off / cc) and sorts by tick, name and status (again: the
    other way; a third time: load order), in the list's own column. Walked in the page: 'dawn' 2 of 123, name A-Z, Z-A."""
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web', 'app.js'),
               encoding='utf-8').read()
    d = src[src.index('function drawData()'):src.index('function dataTickMasters(')]
    for want in ('id="data-filter"', "data-s=\"name\"", "data-s=\"status\"", "data-s=\"tick\"", 'data-listcol', "w === 'ticked'"):
        assert want in d, want


def test_render_window_can_be_turned_off():
    """A tester, 6 Dec 2026: "how do I close the render window" (the CK can). View › Render Window: off, world.js draws
    nothing (W.renderOff) and the docks share the width; remembered; the browser's harmless ResizeObserver notice isn't
    reported as an error. Walked in the page: off, docks 507 + 507; reloaded still off; on again, docks 300 / 320."""
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    w = open(os.path.join(web, 'world.js'), encoding='utf-8').read()
    assert '!W.paused && !W.renderOff' in w
    r = open(os.path.join(web, 'renderoff.js'), encoding='utf-8').read()
    assert "label: 'Render Window'" in r and 'skyforge-render-off' in r
    assert 'renderoff.js' in open(os.path.join(web, 'index.html'), encoding='utf-8').read()
    assert 'ResizeObserver loop' in open(os.path.join(web, 'ui.js'), encoding='utf-8').read()


def test_object_window_columns_resize():
    """A tester, 6 Dec 2026: "field column resize". Each Object Window column header has a grip at its right edge: drag
    to resize (remembered in localStorage skyforge-okcols-w), double-click for its own width again; the drag doesn't
    sort. Walked in the page: Editor ID 200 -> 280 px, still 280 after the list redrew, no sort."""
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web', 'app.js'),
               encoding='utf-8').read()
    d = src[src.index('function okDraw()'):src.index('function okDraw()') + 9000]
    assert 'col-grip' in d and 'skyforge-okcols-w' in d and 'grip.onclick = e => e.stopPropagation()' in d


def test_missing_records_are_said_not_crashed():
    """A tester, 6 Dec 2026 (1.0.2): opening saved changes in the plugin: a KeyError in record_plain from dialogue_where,
    a topic whose branch (BNAM) isn't in the loaded plugins. Any record asked for that isn't loaded is a sentence now
    (ValueError), and Where it sits marks the branch as not loaded instead of reading it."""
    import edits
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    try:
        server.record_plain('Skyrim.esm:FFFFF0')
        raise AssertionError('a missing record read')
    except ValueError as e:
        assert "isn't in the loaded plugins" in str(e), e
    topic = next(f for f, (i, r) in g.forms.items() if r.tag == 'DIAL' and 'BNAM' in g.fields(f))
    real = views._val_key
    views._val_key = lambda p, tag: 'Skyrim.esm:FFFFF0' if tag == 'BNAM' else real(p, tag)
    try:
        w = views.dialogue_where(g.key(topic))
    finally:
        views._val_key = real
    assert w['branch'] and w['branch'].get('missing') and w['branch']['key'] == 'Skyrim.esm:FFFFF0', w['branch']

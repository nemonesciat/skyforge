"""New house (house.py, houseserve.py: one of the game's own houses rebuilt as a new interior), read from the game's own
files; nothing is written into the game (Save goes to a temp folder). Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

_H = {}
RIFTEN = 'architecture\\riften\\interior'
WHITERUN = 'architecture\\whiterun\\wrinteriors'
SOLITUDE = 'architecture\\solitude\\interiors'


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _cat():
    if 'C' not in _H:
        import house
        _H['C'] = house.catalogue(_game())
    return _H['C']


def test_house_catalogue():
    """The game's houses by style and kind: Breezehome a Whiterun home of two floors with its front door, Proudspire
    a Solitude home of three or more; no jail, temple, keep, mine or dungeon-looking cell among the homes (the first
    New house took a jail's look); no Creation Club house (its plugin would become a master); sizes split smallest to
    largest; the seed picks among a size's houses and the same seed the same house."""
    import house
    cat = _cat()
    ids = {k['id']: k for k in house.kits(cat)}
    assert {WHITERUN, RIFTEN, SOLITUDE} <= set(ids), list(ids)
    homes = {h['edid']: h for k in cat for h in house.choices(cat, k, 'home')}
    bh = homes['WhiterunBreezehome']
    assert bh['floors'] >= 2 and bh['entrance'], bh['floors']
    assert homes['SolitudeProudspireManor']['floors'] >= 3
    bad = [e for e in homes if house.NOT_HOME.search(e) or e.lower().startswith('cc')]
    assert not bad, bad
    assert not any(house.DARK_LOOK.search(h['music'] or '') for h in homes.values())
    hs = house.choices(cat, WHITERUN, 'home')
    small = house.plan(cat, WHITERUN, 'small', 'home', 0)
    huge = house.plan(cat, WHITERUN, 'huge', 'home', 0)
    assert small['pieces'] <= huge['pieces'] and small['others'] >= 1, (small['pieces'], huge['pieces'])
    picks = {house.plan(cat, WHITERUN, z, 'home', s)['edid'] for z in house.SIZES for s in range(10)}
    assert 'WhiterunBreezehome' in picks and len(picks) >= len(hs) - 2, picks
    assert house.plan(cat, WHITERUN, 'huge', 'home', 3)['edid'] == house.plan(cat, WHITERUN, 'huge', 'home', 3)['edid']
    assert len(hs) >= 10
    try:
        house.plan(cat, 'architecture\\shackkit', 'small', 'inn', 0)
        raise AssertionError('an inn from a shack')
    except ValueError:
        pass


def test_house_pieces():
    """What's copied from Breezehome: its shell (stairs and the upstairs among it), doors, lights, and its furniture
    as when bought (enabled by its markers), not the crates shown before (XESP opposite), nothing scripted, no person
    or marker; without contents only the shell, doors, lights and effects."""
    import house
    g = _game()
    cell = g.key(next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome'))
    full = house.pieces(g, cell, contents=True)
    bare = house.pieces(g, cell, contents=False)
    types = {}
    for it in full:
        types[it['type']] = types.get(it['type'], 0) + 1
    assert types.get('FURN', 0) >= 5 and types.get('LIGH', 0) >= 3 and types.get('DOOR', 0) >= 1, types
    assert len(bare) < len(full) and not any(it['type'] in ('FURN', 'MISC', 'CONT') for it in bare)
    assert not any(it['type'] in ('NPC_', 'ACHR', 'KEYM') for it in full)
    names = {g.edid(g.from_key(it['base'])) for it in full}
    stairs = [n for n in names if 'stair' in n.lower() or 'ladder' in n.lower()]     # (WRIntLadder01: the kit's stairs)
    assert stairs, 'Breezehome has stairs'
    assert max(it['p'][2] for it in bare) - min(it['p'][2] for it in bare) > 200, 'an upstairs'
    # (its arrival marker, where `coc` puts the player: Breezehome's own on its floor; without one the game dropped the
    # owner under the floor, 1 Dec 2026)
    coc = [it for it in bare if it['base'] == house.COC_BASE]
    assert len(coc) == 1 and 50 < coc[0]['p'][2] < 80, coc


def test_new_house_make():
    """Through the server: listing in a thread, Choose (preview by floor), Make: one Undo, a new interior with the
    house's own look (like = the game house), everything placed, a navmesh, the camera inside; Save writes the cell
    with everything in it; Undo takes it all away."""
    import time
    import edits
    import espwrite
    import gamedata
    import home
    import houseserve
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    houseserve._CAT.update(gd=None, cat=None, state='none')
    st = houseserve.status()
    for _ in range(600):
        if st['state'] != 'learning':
            break
        time.sleep(0.1)
        st = houseserve.status()
    assert st['state'] == 'ready' and st['kits'], st
    r = houseserve.plan_start({'kit': RIFTEN, 'size': 'medium', 'kind': 'home', 'seed': 0})
    assert r['state'] == 'ready', r
    p = r['preview']
    assert p['outline'] and p['floors'] >= 1 and p['entrance'] and p['source'], p.keys()
    assert {f for _x, _y, f in p['outline']} == set(range(p['floors'])), 'every floor drawn'
    made = houseserve.make({'job': r['id'], 'name': 'Test House', 'furnish': True, 'navmesh': True})
    assert len(server.ED.undo) == 1 and server.ED.undo[0][0].startswith('New house: Test House'), server.ED.undo
    place = server.ED.places[made['key']]
    assert place['like'] == p['source'] and place['house']['kit'] == RIFTEN, place
    assert made['navmesh'] and ('~' + made['key']) in server.ED.nav, made['navmesh']
    assert len(made['entrance']) == 3 and isinstance(made['look'], float)
    n = made['placed']
    assert len(server.ED.new) == n and n > 40
    try:
        houseserve.make({'job': r['id']})
        raise AssertionError('made twice')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'TestHouse.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'TestHouse.esp')])
    cell = next(c for c in g2.interiors if g2.edid(c) == 'TestHouse')
    assert len(g2.refs(cell)) == n, (len(g2.refs(cell)), n)
    src = g.fields(g.from_key(p['source']))
    got = g2.fields(cell)
    for tag in ('XCLL', 'LTMP', 'XCIM', 'XCMO'):
        assert (tag in src) == (tag in got), tag
    server.ED.do_undo()
    assert not server.ED.new and not server.ED.places and not server.ED.nav

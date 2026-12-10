"""The game's buildings as prefabs (buildingserve.py; docs/building-builder.md part 1)."""
import math


def test_game_buildings_as_prefabs():
    """The Prefabs window's Buildings tab (the owner, 10 Dec 2026: "Skyrim's buildings available as prefabs to copy and
    build on"): the game's buildings outside listed by style, one placed as the game has it (the building, what's
    built onto it, its door, the door's foot on the ground), its inside made and linked as the same Undo step; agents
    list them and give one to build_outside."""
    import buildingserve
    from agenttools_tests import _agent_setup
    server, g, out, call, sid = _agent_setup()
    got = buildingserve.listing({'wait': 1})
    assert got['state'] == 'ready', got
    blds = got['buildings']
    doors = [b for b in blds if b['door']]
    # (measured over Skyrim + the DLC: 370 buildings, 205 with a door; Skyrim.esm and Update.esm alone hold most)
    assert len(doors) >= 120, len(doors)
    styles = {s['id']: s for s in got['styles']}
    for sid_ in ('whiterun', 'riften', 'solitude', 'windhelm', 'markarth', 'farmhouse'):
        assert styles.get(sid_, {}).get('doors', 0) >= 10, (sid_, styles.get(sid_))
    assert [s['id'] for s in got['styles'][:6]] == ['whiterun', 'riften', 'solitude', 'windhelm', 'markarth', 'farmhouse']
    assert not any(w in b['edid'].lower() for b in blds for w in ('road', 'wall', 'byoh'))
    wind = next(b for b in blds if b['edid'] == 'WRHouseWind01')
    assert wind['door'] and wind['label'] == 'Whiterun' and wind['inside'], wind

    # (its items: the building, its door, in its own frame; the door at the game's place round the building)
    one = buildingserve.items(wind['key'])
    its = one['items']
    house = next(i for i in its if i['base'] == wind['key'])
    door = its[one['door']]
    assert door.get('door') and door['type'] == 'DOOR', door
    ent = buildingserve.find(wind['key'])
    cell, world, r, dref = ent['_ex']
    import exteriorserve as XS
    _db, dp, _dr, _ds = XS._ref_at(buildingserve._cell_holding(cell, dref, world), dref)
    want = math.hypot(dp[0] - r['pos'][0], dp[1] - r['pos'][1])
    have = math.hypot(door['p'][0] - house['p'][0], door['p'][1] - house['p'][1])
    assert abs(want - have) < 1, (want, have)
    assert abs((door['p'][2] - house['p'][2]) - (dp[2] - r['pos'][2])) < 1
    assert -40 < door['p'][2] < 300, door['p']          # (the door's foot near the ground it stood on)
    assert abs(house['p'][5]) < 1e-3                    # (the building unturned in its own frame)
    alone = buildingserve.items(wind['key'], only=True)
    assert len(alone['items']) == 1 and alone['door'] is None

    # (placed outside as the page does (/api/place), then its inside: one Undo for both, the doors leading both ways)
    ED = server.ED
    tam = next(f for f, (_i, rr) in g.forms.items() if rr.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    cell2 = g.key(g.grid(tam)[(2, -12)])
    x0, y0, z0 = 9250.0, -48700.0, 0.0
    placed = server.place({'cell': cell2, 'label': 'Place WRHouseWind01',
                           'items': [{'base': i['base'], 'p': [x0 + i['p'][0], y0 + i['p'][1], z0 + i['p'][2]] + i['p'][3:],
                                      's': i['s']} for i in its]})
    keys = placed['keys'] if isinstance(placed, dict) else placed
    steps = len(ED.undo)
    dk = keys[one['door']]
    made = buildingserve.inside({'door': dk, 'building': wind['key'], 'merge': True})
    assert made['linked'] and len(ED.undo) == steps, (made, len(ED.undo), steps)
    assert ED.new[dk]['tel']['door'] == made['door'] and ED.new[made['door']]['tel']['door'] == dk
    assert ED.places[made['key']]['like'] == wind['inside'][0]['cell']
    server.undo_redo('undo')
    assert dk not in ED.new and made['key'] not in ED.places

    # (an agent lists a style's buildings and gives one to build_outside)
    err, lst = call('list_buildings', style='Riften', size='small')
    assert not err and lst['found'] >= 1 and all(b['style'] == 'Riften' and b['door'] for b in lst['buildings']), lst
    err, text = call('list_buildings', style='Atlantis')
    assert err and 'Whiterun' in text, text
    src = XS._game_cell('RiverwoodSvensHouse')
    inside_ref, _o, _c = XS._door_out(src)
    ibase = next(rr['base'] for rr in g.refs(src) if rr['ref'] == inside_ref)
    key = ED.new_place_key()
    idoor = ED.new_key()
    ED.apply('house', {key: {'kind': 'interior', 'edid': 'BldSvenCopy', 'name': 'Copy', 'like': g.key(src),
                             'house': {'from': g.key(src)}},
                       idoor: {'base': g.key(ibase), 'cell': key, 'p': [0.0] * 6, 's': 1.0}})
    pick = lst['buildings'][0]
    err, built = call('build_outside', interior=key, place=cell2, x=x0, y=y0, facing=90, building=pick['key'],
                      allow_road=True)
    assert not err and built['building'] == pick['edid'] and built['linked_to'] == idoor, built


def test_shack_style_learnt_and_built():
    """Building styles learnt from the game (buildlearn.py; docs/building-builder.md part 2): the shack kit's
    buildings found, each laid back exactly from its own role contents; new shacks of the game's sizes and bigger
    built from the pooled roles and only given when check() finds them closed (walls all round at standing height,
    roof over every frame), the door on the side asked; a gap is found when a wall is taken out; sizes the game has
    no closed example of are refused in a sentence."""
    import builder
    import buildingserve
    import buildlearn
    server, g, out, call, sid = _agent_setup_once()
    st = buildlearn.learn(g)['styles']['shackkit']          # (learnt here, not read from a cache)
    ck = st['check']
    # (measured 10 Dec 2026 over the game + DLC: 28 rectangular shacks, all laid back; Skyrim.esm alone holds most)
    assert ck['buildings'] >= 20 and ck['laid_back'] == ck['buildings'], ck
    assert ck['roles_shared'] >= ck['roles'] // 2, ck
    assert st['door_keys'] and st['snow'], (st['door_keys'], len(st['snow']))
    boxes = {k: tuple(v) for k, v in st['boxes'].items()}
    for rows, cols in ((1, 2), (3, 4), (4, 6), (3, 9)):
        for seed in range(3):
            o = builder.build(st, rows, cols, seed, door='front')
            assert not builder.check(o['pieces'], boxes), (rows, cols, seed)
            door = [p for p in o['pieces'] if p.get('door')]
            assert len(door) == 1, (rows, cols, seed)
            cs = builder._corners(boxes[door[0]['base']], door[0]['p'])
            x0, y0, x1, y1 = builder.footprint(o['pieces'], boxes)
            assert sum(q[1] for q in cs) / 4 < y0 + 60, (rows, cols, seed, cs, y0)      # (on the front, -y)
    # (different seeds, different shacks; the snow ones made of snow pieces)
    a = builder.build(st, 3, 4, 1)['pieces']
    b = builder.build(st, 3, 4, 2)['pieces']
    assert sorted((p['base'], round(p['p'][0])) for p in a) != sorted((p['base'], round(p['p'][0])) for p in b)
    snow = builder.build(st, 3, 4, 1, snow=True)['pieces']
    assert sum(1 for p in snow if 'snow' in g.edid(g.from_key(p['base'])).lower()) > len(snow) // 2
    # (the check sees a wall taken out)
    walls = [p for p in a if not any(w in p['cls'].lower() for w in ('frame', 'roof'))]
    assert any(builder.check([p for p in a if p is not w], boxes) for w in walls)
    try:
        builder.build(st, 2, 5, 0)
        assert False, 'a two-row shack five long was built though the game has none'
    except ValueError as e:
        assert 'shack' in str(e), e
    listed = buildingserve.style_list({'wait': 1})
    assert listed['state'] == 'ready' and listed['styles'][0]['id'] == 'shackkit', listed


def test_new_building_sizes_drawn():
    """Prefabs › Buildings › New (building builder part 3): the sizes a style can build are known before asking
    (builder.shapes: one build of each kind of size, first/middle/last), so the grid refuses the rest in a sentence;
    every size the grid can draw that's allowed gives a closed building through the route, centred, with a door piece
    on the side asked, and the same seed gives the same building."""
    import builder
    import buildingserve
    import buildlearn
    _server, _g, _out, _call, _sid = _agent_setup_once()
    listed = buildingserve.style_list({'wait': 1})
    sty = listed['styles'][0]
    can = sty['can']
    assert [3, 3] in can and [1, 1] in can and [2, 2] not in can and [1, 3] not in can, can
    st = buildingserve.styles(wait=True)[sty['id']]
    boxes = {k: tuple(v) for k, v in st['boxes'].items()}
    for rows in range(1, 7):                      # (the page's grid: 6 rows by 10 columns)
        for cols in range(1, 11, 3):
            ok = builder.can(st, rows, cols, can)
            try:
                got = buildingserve.new_building({'style': sty['id'], 'rows': str(rows), 'cols': str(cols), 'seed': '2',
                                                  'door': 'right'})
            except ValueError as e:
                assert not ok, (rows, cols, e)
                continue
            assert ok, (rows, cols, 'built though the grid would refuse it')
            pieces = [{'base': i['base'], 'p': i['p'], 'cls': buildlearn.class_of(i['edid'], 'frame')} for i in got['items']]
            assert not builder.check(pieces, boxes), (rows, cols, builder.check(pieces, boxes)[:2])
            x0, y0, x1, y1 = builder.footprint(pieces, boxes)
            assert abs((x0 + x1) / 2) < 2 and abs((y0 + y1) / 2) < 2, (rows, cols, x0, y0, x1, y1)
            door = [i for i in got['items'] if i.get('door')]
            assert len(door) == 1 and door[0]['p'][0] > x1 - 300, (rows, cols, door)     # (on the right, +x)
    a = buildingserve.new_building({'style': sty['id'], 'rows': '4', 'cols': '5', 'seed': '7'})['items']
    b = buildingserve.new_building({'style': sty['id'], 'rows': '4', 'cols': '5', 'seed': '7'})['items']
    assert a == b


def test_new_building_l_shaped():
    """An L (building builder part 3): the game's own corners learnt from its L-shaped shacks (a main shack and a
    wing turned 90 degrees, one step out from its side row, the strip between laid with the game's corner pieces),
    at least a one-row and a three-row wing; every L the rule allows builds closed round its L outline (both wings'
    boxes) at either end, the wing behind the main one; one the rule refuses (a corner taking both of a short main
    one's ends) is refused in a sentence; the route takes wrows/wcols/wat and the style lists its wings."""
    import builder
    import buildingserve
    _server, _g, _out, _call, _sid = _agent_setup_once()
    listed = buildingserve.style_list({'wait': 1})['styles'][0]
    st = buildingserve.styles(wait=True)[listed['id']]
    assert {w['rows'] for w in listed['wings']} >= {1, 3}, listed['wings']
    assert all(any(builder.can(st, w['rows'], c, listed['can']) for c in (1, 2, 3)) for w in listed['wings']), listed['wings']
    js = builder.joins(st)
    assert len({j['example']['cell'] for j in js if j['rows'] == 1}) >= 2, js      # (two corners of the game's to vary)
    boxes = {k: tuple(v) for k, v in st['boxes'].items()}
    for rows, cols, wr, wc in ((1, 2, 1, 2), (3, 4, 1, 1), (3, 3, 3, 2), (4, 6, 3, 4)):
        assert builder.can_l(st, rows, cols, wr, wc), (rows, cols, wr, wc)
        for at in ('start', 'end'):
            for seed in range(2):
                o = builder.build(st, rows, cols, seed, wing={'rows': wr, 'cols': wc, 'at': at})
                assert len(o['rects']) == 2 and not builder.check(o['pieces'], boxes, rects=o['rects'])
                m, w = o['rects']
                assert w[1] > m[1] + 100 and w[3] > m[3] + 100, (m, w)                # (the wing behind)
                mid = (w[0] + w[2]) / 2
                assert (mid < (m[0] + m[2]) / 2) == (at == 'start'), (at, m, w)
                assert sum(1 for p in o['pieces'] if p.get('door')) >= 1
    assert not builder.can_l(st, 3, 2, 3, 2)
    try:
        builder.build(st, 3, 2, 0, wing={'rows': 3, 'cols': 2, 'at': 'start'})
        assert False, 'a three-row wing on a two-long shack was built'
    except ValueError as e:
        assert 'L-shaped' in str(e), e
    got = buildingserve.new_building({'style': listed['id'], 'rows': '3', 'cols': '4', 'seed': '1',
                                      'wrows': '3', 'wcols': '3', 'wat': 'end'})
    assert got['wing'] and got['wing']['rows'] == 3 and got['wing']['cols'] == 3, got['wing']
    plain = buildingserve.new_building({'style': listed['id'], 'rows': '3', 'cols': '4', 'seed': '1'})
    assert len(got['items']) > len(plain['items']) and got['size'][1] > plain['size'][1] + 500


def test_new_building_wall_panels():
    """Wall panels chosen on the grid: every panel of the door's panel group listed with its grid cell and side (the
    same ids for the same shape on another seed), each set to plain / window / door as asked with the game's pieces of
    that kind, the building still closed; a doorway placed by hand replaces the Door setting's; L wings' panels too."""
    import builder
    import buildingserve
    _server, _g, _out, _call, _sid = _agent_setup_once()
    sid = buildingserve.style_list({'wait': 1})['styles'][0]['id']
    st = buildingserve.styles(wait=True)[sid]
    boxes = {k: tuple(v) for k, v in st['boxes'].items()}
    assert {'plain', 'window', 'door'} <= set(st['kinds'].values()), st['kinds']
    for wing in (None, {'rows': 3, 'cols': 2, 'at': 'start'}, {'rows': 1, 'cols': 2, 'at': 'end'}):
        o = builder.build(st, 3, 4, 1, wing=wing)
        ids = [p['id'] for p in o['panels']]
        assert len(ids) == len(set(ids)) >= 8, ids
        assert sorted(p['id'] for p in builder.build(st, 3, 4, 7, wing=wing)['panels']) == sorted(ids)   # (7: the same corner as 1)
        if wing:
            assert any(p['r'] >= 3 for p in o['panels']), ids                  # (the wing's own walls)
        want = {i: ('window', 'door', 'plain')[n % 3] for n, i in enumerate(ids)}
        o2 = builder.build(st, 3, 4, 1, wing=wing, walls=want, door='front')
        got = {p['id']: p['kind'] for p in o2['panels']}
        assert got == want, (got, want)
        assert not builder.check(o2['pieces'], boxes, rects=o2.get('rects'))
        asked = {id(p['pc']) for p in o2['panels'] if want[p['id']] == 'door'}
        assert all(id(p) in asked for p in o2['pieces'] if p.get('door'))       # (no Door-setting doorway beside them)
    got = buildingserve.new_building({'style': sid, 'rows': '3', 'cols': '4', 'seed': '2', 'walls': '{"0,0,s": "window"}'})
    assert next(p for p in got['panels'] if p['id'] == '0,0,s')['kind'] == 'window'


def test_homestead_as_hearthfire_builds_it():
    """Homestead (homestead.py): Hearthfire's own rules read from its data (BYOHHouseScript's 224 build steps, each
    room's finish list, enable parents) and replayed for the rooms asked: the small house alone is its finished shell
    and door; with the hall the small house wears its attached shell; a wing swaps the hall's wall on its side for the
    doorway version (a longhouse the ground floor only); the north porch beside the west one gets the bridge instead
    of the rails between them, as BYOHHouseScript.FinishPorchRoom; no construction pieces, interior pieces or site
    clutter; the route answers it."""
    import buildingserve
    import gamedata
    import homestead
    server, g, _out, _call, _sid = _agent_setup_once()
    hg = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', 'HearthFires.esm'])    # (the tests' load order has no DLC)
    st = homestead.learn(hg)
    assert st and len(st['steps']) == 224 and len(st['finish']) >= 20, (st and len(st['steps']))
    assert set(st['rooms']) == {'%02d' % n for n in range(1, 12)}, sorted(st['rooms'])

    def names(hall, wings):
        return sorted(i['edid'].replace('BYOHBYOH', '').replace('BYOH', '') for i in homestead.build(st, hall, wings)['items'])
    small = names(False, None)
    assert 'WRshackEXT01' in small and not any('hub' in n for n in small), small
    hall = names(True, None)
    assert 'WRshackEXT02' in hall and 'WRhubEXT01' in hall and 'WRshackEXT01' not in hall, hall
    assert {'WRhub1stFLWallL01', 'WRhub2ndFLWallL01', 'WRhub2ndFLWallMext01'} <= set(hall), hall
    assert not any(w in n for n in hall for w in ('Posts', 'Beams', 'BASE', 'Base', 'Peg', 'INT', 'Workbench')), hall
    long_ = names(True, {'west': 'longhouse'})
    assert {'WRhub1stFLWallL02', 'WRhub2ndFLWallL01', 'WRlonghsLEXT01'} <= set(long_), long_
    porches = names(True, {'west': 'porch', 'north': 'porch', 'east': 'tower'})
    assert {'WRporchLbridge01', 'WRporchKDeckRailR01', 'WRhub1stFLWallL02', 'WRhub2ndFLWallL02', 'WRtowerREXT01',
            'WRtowerRoofR01'} <= set(porches), porches
    assert 'WRporchLDeckRail01' not in porches and 'WRporchKDeckRailL01' not in porches, porches
    # (the outside extras: ExteriorEnableList's markers and what follows them, each piece with its height over the
    # game's ground; markers, the dragon perch and the rocks a garden clears left out)
    ex = {e['label']: e for e in st['extras']}
    assert {'Stables', 'Garden', 'Animal pen', 'Smelter', 'Grain mill'} <= set(ex), sorted(ex)
    assert any('TanningRack' in i['edid'] for i in ex['Animal pen']['items'])
    assert all(i['gz'] is not None and abs(i['gz']) < 60 for e in st['extras'] for i in e['items'])
    assert not any(w in i['edid'].lower() for e in st['extras'] for i in e['items'] for w in ('collision', 'xmarker', 'perch', 'sitonknees'))
    with_ex = homestead.build(st, True, None, extras=[ex['Stables']['id'], ex['Garden']['id']])['items']
    assert len(with_ex) == len(hall) + len(ex['Stables']['items']) + len(ex['Garden']['items'])
    assert 0 < st['over_ground'] < 200, st['over_ground']
    # (its inside: the interior's pieces as these rooms leave them; furniture only of rooms built; every outside door
    # leads to an inside door that's there)
    bare = homestead.build(st, True, None, inside=True, furnished=False)
    full = homestead.build(st, True, {'west': 'porch', 'north': 'longhouse', 'east': 'tower'}, inside=True)
    small = homestead.build(st, False, None, inside=True)
    down = homestead.build(st, True, None, inside=True, furnished=False, cellar=True)
    assert 'cellar' not in bare and len(down['cellar']) >= 60, len(down.get('cellar') or ())
    assert any(i.get('tel') in {c['ref'] for c in down['cellar']} for i in down['inside'])     # (the trapdoor down)
    assert 'cellar' not in homestead.build(st, False, None, inside=True, cellar=True)       # (no hall, no cellar)
    assert 10 <= len(bare['inside']) < len(small['inside']) + 400 < len(full['inside']) + 400, \
        (len(bare['inside']), len(small['inside']), len(full['inside']))
    for o in (bare, full, small):
        inner = {it['ref'] for it in o['inside']}
        tels = [it['tel'] for it in o['items'] if it.get('door')]
        assert tels and all(t in inner for t in tels), (tels, len(inner))
    mine = {k for r in ('03', '07', '11') for k in st['furniture'].get(r, ())}
    others = {k for r in ('04', '05', '06', '08', '09', '10') for k in st['furniture'].get(r, ())} - mine
    got_refs = {it['ref'] for it in full['inside']}
    assert got_refs & mine and not got_refs & others
    assert not any(w in (it['edid'] + it['ref']).lower() for it in full['inside'] for w in ('workbench', 'holdingchest'))
    server.GD = hg
    ED = server.ED
    try:
        sid = next(s['id'] for s in buildingserve.style_list({'wait': 1})['styles'] if s.get('kind') == 'sections')
        got = buildingserve.new_building({'style': sid, 'hall': '1', 'west': 'porch', 'north': 'porch', 'east': 'tower'})
        assert len(got['items']) == len(porches) and got['size'][0] > 1000, (len(got['items']), got['size'])
        # (placed as the page does, then With its inside: one Undo for both, every door linked both ways)
        tam = next(f for f, (_i, rr) in hg.forms.items() if rr.tag == 'WRLD' and hg.edid(f) == 'Tamriel')
        cell = hg.key(hg.grid(tam)[(2, -12)])
        placed = server.place({'cell': cell, 'label': 'Place a homestead', 'items': [
            {'base': i['base'], 'p': [9250 + i['p'][0], -47400 + i['p'][1], i['p'][2]] + i['p'][3:], 's': i['s']}
            for i in got['items']]})
        keys = placed['keys'] if isinstance(placed, dict) else placed
        steps = len(ED.undo)
        doors = {it['ref']: keys[n] for n, it in enumerate(got['items']) if it.get('door')}
        made = buildingserve.inside({'homestead': {'hall': True, 'west': 'porch', 'north': 'porch', 'east': 'tower',
                                                   'cellar': True},
                                     'doors': doors, 'name': 'Test homestead', 'merge': True})
        assert made['linked'] == len(doors) >= 3 and len(ED.undo) == steps, (made, len(ED.undo), steps)
        # (the cellar: its own interior like the game's, the hall's trapdoor and the cellar's leading to each other)
        assert made['cellar'] and made['cellar_pieces'] >= 60 and ED.places[made['cellar']]['like'] == st['cellar']
        downs = [k for k, v in ED.new.items() if v.get('cell') == made['key'] and v.get('tel', {}).get('door') and
                 ED.new.get(v['tel']['door'], {}).get('cell') == made['cellar']]
        assert len(downs) == 1 and ED.new[ED.new[downs[0]]['tel']['door']]['tel']['door'] == downs[0], downs
        for placed_door in doors.values():
            back = ED.new[placed_door]['tel']['door']
            assert ED.new[back]['tel']['door'] == placed_door and ED.new[back]['cell'] == made['key']
        server.undo_redo('undo')
        assert made['key'] not in ED.places and made['cellar'] not in ED.places and not any(k in ED.new for k in doors.values())
    finally:
        server.GD = g


def test_agent_builds_new_buildings():
    """Agent tools for new buildings (buildtools.py): new_building stands a checked shack (an L, walls chosen) on the
    ground facing where asked, refuses sizes the game can't close in a sentence with an example; build_homestead makes a
    Hearthfire homestead with its inside and cellar, the doors leading in; each one Undo."""
    import gamedata
    server, g, _out, call, _sid = _agent_setup_once()
    ED = server.ED
    tam = next(f for f, (_i, rr) in g.forms.items() if rr.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    cell = g.key(g.grid(tam)[(2, -12)])
    n0 = len(ED.undo)
    err, got = call('new_building', place=cell, x=9250, y=-48700, facing=90, rows=3, cols=4,
                    wing={'rows': 3, 'cols': 2, 'at': 'start'}, walls={'0,0,s': 'window'})
    assert not err and got['pieces'] > 50 and got['walls']['0,0,s'] == 'window' and got['wing'], got
    assert len(ED.undo) == n0 + 1
    import exteriorserve as XS
    placed = [ED.new[k] for k in ED.new if ED.new[k].get('p')][-got['pieces']:]
    xs = [st['p'][0] for st in placed]
    ys = [st['p'][1] for st in placed]
    mid = (max(xs) + min(xs)) / 2
    assert got['doorways'] and all(ED.new[k]['p'][0] > mid + 100 for k in got['doorways']), \
        ('facing east: the doorway on the east side', mid, [ED.new[k]['p'] for k in got['doorways']])
    # (the ground levelled under it to the height at its middle: under every piece standing on the ground, the
    # ground is that height, so nothing floats or sinks)
    base = min(st['p'][2] for st in placed)
    mid = XS._ground(g.key(tam), 9250, -48700)
    low = [st for st in placed if st['p'][2] - base < 20]
    assert len(low) >= 8
    off = [round(XS._ground(g.key(tam), st['p'][0], st['p'][1]) - mid) for st in low]
    assert max(abs(v) for v in off) < 12, ('ground not level under the shack', off)
    # (trees and rocks inside its footprint taken away with it, in the same Undo: none left standing near its middle)
    assert got['cleared'] >= 1, got
    left = [t for t in server.cell(cell)['things'] if t.get('state') != 'removed' and
            (t.get('type') in ('TREE', 'FLOR') or (t.get('type') == 'STAT' and any(w in str(t.get('base')).lower()
                                                                                for w in XS.CLEAR_WORDS)))
            and abs(t['p'][0] - 9250) < 250 and abs(t['p'][1] - (-48700)) < 250]
    assert not left, [(t['base'], t['key'], [round(v) for v in t['p'][:3]], t.get('state'), got['cleared']) for t in left]
    err, text = call('new_building', place=cell, x=9250, y=-48700, rows=2, cols=5)
    assert err and 'rows 3-6' in text, text
    server.undo_redo('undo')
    hg = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', 'HearthFires.esm'])
    server.GD = hg
    try:
        n1 = len(ED.undo)
        err, got = call('build_homestead', place=cell, x=9250, y=-47400, west='porch', east='tower',
                        extras=['garden', 'Stables'], name='Agent homestead')
        assert not err and got['interior'] and got['cellar'] and got['doors_linked'].split(' of ')[0] != '0', got
        assert len(ED.undo) == n1 + 1 and ED.places[got['interior']]['name'] == 'Agent homestead'
        err, text = call('build_homestead', place=cell, x=9250, y=-47400, west='castle')
        assert err and 'porch' in text, text
        server.undo_redo('undo')
        assert got['interior'] not in ED.places
    finally:
        server.GD = g


def test_window_places_buildings_on_level_ground():
    """The Prefabs window's Buildings tab (POST /api/building/put): put down outdoors, the ground levelled under the
    building to its foot and trees and rocks inside it taken away, one Undo with the placing; indoors an ordinary
    placing."""
    import buildingserve
    import exteriorserve as XS
    server, g, _out, _call, _sid = _agent_setup_once()
    ED = server.ED
    sid = buildingserve.style_list({'wait': 1})['styles'][0]['id']
    got = buildingserve.new_building({'style': sid, 'rows': '3', 'cols': '4', 'seed': '1'})
    tam = next(f for f, (_i, rr) in g.forms.items() if rr.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    cell = g.key(g.grid(tam)[(2, -12)])
    x, y = 9250.0, -48700.0
    z = XS._ground(g.key(tam), x, y)
    items = [{'base': i['base'], 'p': [x + i['p'][0], y + i['p'][1], z + i['p'][2]] + i['p'][3:], 's': 1.0}
             for i in got['items']]
    n0 = len(ED.undo)
    r = buildingserve.POST['/api/building/put']({'cell': cell, 'label': 'Place New shack', 'items': items,
                                                 'x': x, 'y': y, 'z': z})
    assert len(r['keys']) == len(items) and len(ED.undo) == n0 + 1 and r['cleared'] >= 1, (len(ED.undo) - n0, r['cleared'])
    low = [ED.new[k] for k in r['keys'] if ED.new[k]['p'][2] - z < 20]
    off = [round(XS._ground(g.key(tam), st['p'][0], st['p'][1]) - z) for st in low]
    assert low and max(abs(v) for v in off) < 12, off
    server.undo_redo('undo')
    assert not any(k in ED.new for k in r['keys'])
    # (indoors: placed as it is)
    inner = next(c for c in g.interiors if g.edid(c) == 'RiverwoodSleepingGiantInn')
    r2 = buildingserve.POST['/api/building/put']({'cell': g.key(inner), 'label': 'Place', 'items': items[:2],
                                                  'x': 0, 'y': 0, 'z': 0})
    assert len(r2['keys'] if isinstance(r2, dict) else r2) == 2
    server.undo_redo('undo')


def _agent_setup_once():
    from agenttools_tests import _agent_setup
    return _agent_setup()

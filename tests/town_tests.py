"""New town and Populate (townlearn.py, town.py, townserve.py, populate.py), read from the game's own files; nothing is
written into the game (Save goes to a temp folder). Imported by tests/run.py."""
import math
import re
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

_T = {}
AT = (43008.0, 34816.0)         # (open ground in Tamriel, 10, 8: a village fits here)


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _learnt():
    if 'L' not in _T:
        import townlearn
        _T['L'] = townlearn.run(_game())
    return _T['L']


def _server():
    import edits
    import home
    import server
    import townlearn
    import townserve
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    townserve._LEARN.update(data=_learnt(), name=townlearn.cache_name(g, townserve._skip()))
    return server, out


def _tamriel():
    g = _game()
    return g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))


def test_town_learn():
    """The game's towns measured: the farmhouse kit (Riverwood, Dragon Bridge…) with an inn and a smithy, each
    building's door on its front (-y) where the game has it, the door's setback from the street and the spacing of
    the buildings like the game's; households of 0 to 4 in the game's houses; villagers to copy for each job; the
    dungeons' enemies by style with their bosses."""
    import town
    L = _learnt()
    names = {t['name'] for t in L['towns']}
    for n in ('Riverwood', 'Dragon Bridge', 'Ivarstead', 'Rorikstead', 'Karthwasten', "Shor's Stone", 'Kynesgrove'):
        assert n in names, n
    kits = {k['id']: k for k in town.kits(L)}
    assert 'farmhouse' in kits and kits['farmhouse']['inn'] and kits['farmhouse']['smith'], kits
    fh = [m for m in L['models'].values() if m['kit'] == 'farmhouse' and town.usable(m)]
    assert len(fh) >= 10
    assert all(m['door'][1] < -150 for m in fh), 'doors on the front'
    F = town.figures(L, 'farmhouse')
    assert 30 <= F['setback'] <= 300 and 1200 <= F['spacing'] <= 3000, F
    house = L['places']['Dwelling+House']
    assert house['cells'] >= 20 and max(house['people']) <= 5 and sorted(house['people'])[len(house['people']) // 2] == 2
    for role in ('innkeeper', 'villager', 'farmer', 'smith', 'child'):
        assert L['pool'].get(role), role
    nordic = L['enemies']['nordic']
    assert nordic['cells'] >= 30 and nordic['bosses'] and nordic['actors'][1] >= 5, nordic['actors']


def test_town_plan():
    """A village laid out on open ground: buildings along the street with their doors to it, none on the street or
    on each other, nothing floating or buried, each door's sill as high over the ground in front of it as the game's,
    the ground of the area's edge untouched; the same seed gives the same town, another another."""
    import landserve
    import town
    import townserve
    server, _out = _server()
    W = _tamriel()
    learnt, world, opts = townserve._opts({'world': W, 'at': AT, 'kit': 'farmhouse', 'size': 'village', 'seed': 3})
    area = landserve._area(world, townserve._rect(opts['at'], 'village'), None)
    area['obstacles'] = townserve._obstacles(area)
    got = town.plan(learnt, area, opts, *townserve._helpers())
    rep = got['report']
    assert rep['buildings'] >= 4, rep
    assert rep['floating'] == 0 and rep['buried'] == 0 and rep['checked'] > 20, rep
    assert rep['sill_off'] < 1.0, rep
    roads = [town.Road([tuple(p) for p in r['pts']], r['hw']) for r in got['roads']]
    helpers = townserve._helpers()
    T = town.Town(learnt, area, opts, *helpers)
    feet = []
    for b in got['buildings']:
        f = town.Foot(T.foot_pts(b['base']), b['p'][0], b['p'][1], b['p'][5])
        feet.append(f)
        assert all(r.dist(x, y) >= r.hw for r in roads for x, y in f.pts), 'on the street'
        # (the door faces its street: the way out of it points at the road)
        dx, dy = b['front'][0] - b['door']['p'][0], b['front'][1] - b['door']['p'][1]
        r = roads[b['road']]
        assert r.dist(*b['front'][:2]) < r.dist(*b['door']['p'][:2]), 'door away from the street'
        assert abs(math.hypot(dx, dy) - town.FRONT) < 1
    for i in range(len(feet)):
        for j in range(i + 1, len(feet)):
            assert min(feet[j].dist(x, y, 400) for x, y in feet[i].pts[::4]) >= town.MIN_GAP - 1, 'buildings apart'
    # (the area's edge keeps its ground: neighbours outside agree)
    G0 = town.landgen.grid_of(area)
    for (x, y), L in got['cells'].items():
        if x in (area['x0'], area['x1']) or y in (area['y0'], area['y1']):
            old = area['cells'][(x, y)]['land']['h']
            for r in range(33):
                for k in range(33):
                    if (x == area['x0'] and k == 0) or (x == area['x1'] and k == 32) or \
                            (y == area['y0'] and r == 0) or (y == area['y1'] and r == 32):
                        assert abs(L['h'][r * 33 + k] - old[r * 33 + k]) < 0.01, 'edge moved'
    assert G0 is not None
    again = town.plan(learnt, area, opts, *helpers)
    assert [b['p'] for b in again['buildings']] == [b['p'] for b in got['buildings']]
    other = town.plan(learnt, area, dict(opts, seed=4), *helpers)
    assert [b['p'] for b in other['buildings']] != [b['p'] for b in got['buildings']]


def _drawn_plan(body):
    import landserve
    import town
    import townserve
    learnt, world, opts = townserve._opts(dict({'world': _tamriel(), 'kit': 'farmhouse', 'seed': 3}, **body))
    area = landserve._area(world, townserve._rect(opts['at'], opts.get('size', 'village'), opts.get('streets')), None)
    area['obstacles'] = townserve._obstacles(area)
    return town.plan(learnt, area, opts, *townserve._helpers()), area, opts


def test_town_along_a_drawn_street():
    """A tester's idea (6 Dec 2026): draw the street and the town follows it. An L-shaped street drawn on open ground:
    every building's door faces a drawn street and stands near it, more of them than a village's six for a long
    street, the streets as drawn; Sides 'left' puts them all on one side; in the preview a building can be taken out
    (its plot stays empty, the ones before it unmoved) or turned to the other side."""
    import town
    server, _out = _server()
    x, y = AT
    line = [[x - 4000, y - 1500], [x + 2500, y - 1500], [x + 2500, y + 3000]]
    got, area, opts = _drawn_plan({'streets': [line]})
    roads = [town.Road([tuple(p) for p in r['pts']], r['hw']) for r in got['roads']]
    assert len(roads) == 1 and not got['roads'][0]['game']
    assert abs(roads[0].length - (6500 + 4500)) < 1
    B = got['buildings']
    assert len(B) >= 6, got['report']
    for b in B:
        r = roads[b['road']]
        assert r.dist(*b['front'][:2]) < r.dist(*b['door']['p'][:2]) < r.hw + 1000, 'door to the drawn street'
    assert got['report']['floating'] == 0 and got['report']['buried'] == 0, got['report']
    left, _a, _o = _drawn_plan({'streets': [line], 'sides': 'left'})
    assert left['buildings'] and all(b['side'] == 1 for b in left['buildings'])
    # (edits from the preview)
    n1 = B[1]['n']
    less, _a, _o = _drawn_plan({'streets': [line], 'edits': {'drop': [n1]}})
    assert n1 not in [b['n'] for b in less['buildings']]
    assert less['buildings'][0]['p'] == B[0]['p'], 'the one before it unmoved'
    # (the other side of the street near where it stood, when there's room there; else it stays where it was, never gone)
    crossed = 0
    for b in B:
        moved, _a, _o = _drawn_plan({'streets': [line], 'edits': {'side': {b['n']: {'side': -b['side'], 'at': b['front'][:2]}}}})
        m = next((x for x in moved['buildings'] if x['n'] == b['n']), None)
        assert m, ('gone when moved', b['n'])
        if m['side'] == -b['side']:
            crossed += 1
            assert math.hypot(m['front'][0] - b['front'][0], m['front'][1] - b['front'][1]) < 2.5 * 1800, 'near where it stood'
    assert crossed >= 1, 'none could cross the street'


def test_town_follows_a_game_road():
    """A street drawn roughly beside one of the game's own roads is laid onto that road: its line runs down the road
    texture's middle, it's kept as it is (nothing painted over it), and the houses stand back from it."""
    import landserve
    import town
    import townserve
    server, _out = _server()
    W = _tamriel()
    learnt, world, opts = townserve._opts({'world': W, 'at': AT, 'kit': 'farmhouse', 'seed': 1})
    found = None
    for cx, cy in ((4, -11), (5, -10), (3, -12), (6, -9), (2, -10)):        # (round Riverwood and Whiterun's roads)
        area = landserve._area(world, (cx - 1, cy - 1, cx + 1, cy + 1), None)
        T = town.Town(learnt, area, dict(opts, at=[cx * 4096 + 2048, cy * 4096 + 2048]), *townserve._helpers())
        pts = [(cx * 4096 + i * 128.0, cy * 4096 + j * 128.0) for i in range(32) for j in range(32)]
        on = [p for p in pts if T.road_share(*p) > 0.5]
        if len(on) < 60:
            continue
        # (the road's direction: the longest spread of its points)
        mx, my = sum(p[0] for p in on) / len(on), sum(p[1] for p in on) / len(on)
        sxx = sum((p[0] - mx) ** 2 for p in on); syy = sum((p[1] - my) ** 2 for p in on)
        sxy = sum((p[0] - mx) * (p[1] - my) for p in on)
        a = 0.5 * math.atan2(2 * sxy, sxx - syy)
        c = min(on, key=lambda p: math.hypot(p[0] - mx, p[1] - my))
        found = (T, c, a)
        break
    assert found, 'no road found round Riverwood'
    T, c, a = found
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    line = [[c[0] - ux * 900 + nx * 220, c[1] - uy * 900 + ny * 220], [c[0] + ux * 900 + nx * 220, c[1] + uy * 900 + ny * 220]]
    roads = T.drawn_streets([line])
    assert roads[0].game, 'taken as the game road'
    assert roads[0].dist(*c) < 120, 'laid onto the road (drawn 220 beside it)'
    assert 96 <= roads[0].hw <= 320


def test_town_no_loose_pieces_or_cuts():
    """A tester's town (6 Dec 2026): steps standing alone on a slope, graves scattered over a field, a hard cut in the
    ground. No yard piece that was shaped round the game's own ground there (architecture off the building: steps,
    platforms, retaining walls; graves, rocks, cliffs) is laid, and the levelled ground is never steeper between two
    neighbouring points than the land was or 45 degrees, over several seeds and sizes."""
    import landserve
    import town
    import townserve
    server, _out = _server()
    W = _tamriel()
    helpers = townserve._helpers()
    edid_of = helpers[4]
    shape_of = helpers[1]
    worst, loose = 0.0, []
    for size, seed in (('village', 3), ('village', 7), ('town', 2), ('hamlet', 5)):
        learnt, world, opts = townserve._opts({'world': W, 'at': AT, 'kit': 'farmhouse', 'size': size, 'seed': seed})
        area = landserve._area(world, townserve._rect(opts['at'], size), None)
        area['obstacles'] = townserve._obstacles(area)
        got = town.plan(learnt, area, opts, *helpers)
        for it in got['items']:
            e = edid_of(it['base']) or ''
            if it.get('on') != 'b' and town.LOOSE.search(e):
                loose.append(e)
        for (x, y), L in got['cells'].items():
            old = area['cells'][(x, y)]['land']['h']
            h = L['h']
            for r in range(33):
                for k in range(33):
                    for r2, k2 in ((r, k + 1), (r + 1, k)):
                        if r2 > 32 or k2 > 32:
                            continue
                        a, b = r * 33 + k, r2 * 33 + k2
                        if h[a] == old[a] and h[b] == old[b]:
                            continue
                        over = abs(h[a] - h[b]) - max(abs(old[a] - old[b]), 128.0)
                        worst = max(worst, over)
    assert not loose and worst <= 1.0, (sorted(set(loose)), 'steepest cut %.0f units over the land or 45 degrees' % worst)


def test_town_make_and_populate():
    """Make through the server is one Undo: the ground, the buildings and their doors, each door linked both ways to
    an interior with the look and walls of the game's one behind that building; Populate gives each house and the inn
    people of their own (copies of the game's villagers with new names and editor IDs, the town's and the hold's
    crime factions, the game's sleep/eat/work packages, beds owned), one more Undo; Save writes it all (a temp file),
    and Undo takes each away."""
    import espwrite
    import gamedata
    import populate
    import townserve
    server, out = _server()
    g = _game()
    import survey
    if 'sv' not in _T:
        _T['sv'] = survey.run(g, limit=30)          # (the first 30 interiors: houses and an inn among them)
    sv = _T['sv']
    server.survey_data = lambda: sv
    W = _tamriel()
    made = townserve.make({'world': W, 'at': AT, 'kit': 'farmhouse', 'size': 'village', 'seed': 3, 'name': 'Oakhollow',
                           'inside': 'furnished'})
    ED = server.ED
    assert len(ED.undo) == 1 and ED.undo[0][0].startswith('New town: Oakhollow'), ED.undo
    rep = made['report']
    assert rep['interiors'] >= 3 and rep['floating'] == 0 and rep['buried'] == 0, rep
    assert rep['rooms_furnished'] >= 1, rep
    assert ED.land, 'the ground levelled'
    places = made['interiors']
    for pk in places:
        pl = ED.places[pk]
        assert pl['like'] and pl['town']['name'] == 'Oakhollow'
        inside = [k for k, e in ED.new.items() if e['cell'] == pk]
        assert len(inside) >= 6, 'the walls copied'   # (a farmhouse inside is 7 to 29 big pieces)
        door = pl['town']['door']
        inner = ED.new[door]['tel']['door']
        assert ED.new[inner]['cell'] == pk and ED.new[inner]['tel']['door'] == door, 'linked both ways'
    # Populate the town
    populate.S = server
    st = populate.status({'world': W, 'x': AT[0], 'y': AT[1]})
    assert st['kind'] == 'town' and st['towns'][0]['id'] == made['town'], st
    got = populate.make({'town': made['town'], 'seed': 5})
    assert len(ED.undo) == 2 and ED.undo[-1][0].startswith('Populate Oakhollow'), ED.undo[-1][0]
    p = got['report']
    assert p['people'] >= len(places) and p['roles'].get('innkeeper') == 1 and p['beds_owned'] >= 1, p
    names = [x['name'] for x in got['people']]
    assert len(set(names)) == len(names), 'a name each'
    game_names = {g.name(f) for f, (_i, r) in g.forms.items() if r.tag == 'NPC_'}
    assert not set(names) & game_names, 'names of their own'
    F = populate._forms()['keys']
    for x in got['people']:
        e = ED.records['%' + x['key']]
        assert e['_type'] == 'NPC_' and e['FULL'] == x['name'] and e['VMAD'] is None
        assert F['sleep'] in e['PKID'] or F['sleep_late'] in e['PKID']
        facs = [f['faction'] for f in e['SNAM']]
        assert any(f.startswith('+R') and ED.records['%' + f]['EDID'] == 'TownOakhollowFaction' for f in facs), facs
        assert any(g.edid(g.from_key(f)).startswith('CrimeFaction') for f in facs if not f.startswith('+R')), facs
    actors = [(k, e) for k, e in ED.new.items() if e['base'].startswith('+R') and ED.records['%' + e['base']]['_type'] == 'NPC_']
    assert len(actors) == p['people']
    for k, e in actors:
        assert e['cell'] in places and e['props']['persistent']
    for pk in places:
        here = [e['p'] for _k, e in actors if e['cell'] == pk]
        for i in range(len(here)):
            for j in range(i + 1, len(here)):
                assert math.hypot(here[i][0] - here[j][0], here[i][1] - here[j][1]) >= populate.MIN_GAP - 1, 'apart'
    # (Populate again: the newcomers keep clear of those already there and of every furniture and clutter box, and
    # no one is put on another's spot; the owner in Black Marsh, 11 Dec 2026: a man standing on a seated woman)
    import furnish
    populate.make({'town': made['town'], 'seed': 6})
    every = [e for e in ED.new.values() if e['base'].startswith('+R') and ED.records['%' + e['base']]['_type'] == 'NPC_']
    assert len(every) > len(actors), 'the second Populate placed people'
    for pk in places:
        here = [e['p'] for e in every if e['cell'] == pk]
        for i in range(len(here)):
            for j in range(i + 1, len(here)):
                assert math.hypot(here[i][0] - here[j][0], here[i][1] - here[j][1]) >= populate.MIN_GAP - 1, \
                    ('two people on one spot', pk, here[i], here[j])
        boxes = []
        for t in server.cell(pk)['things']:
            if t.get('actor') or t.get('marker') or t.get('door') or t.get('state') == 'removed':
                continue
            ob = server._obnd(t.get('bkey'))
            if ob and ob[5] - ob[2] > 6 and max(ob[3] - ob[0], ob[4] - ob[1]) < 420:
                b = furnish._box(ob, t['p'], t.get('s') or 1.0, 0)
                if b:
                    boxes.append((t.get('base'), b))
        for p0 in here:
            me = [(p0[0] - 10, p0[1] - 10), (p0[0] + 10, p0[1] - 10), (p0[0] + 10, p0[1] + 10), (p0[0] - 10, p0[1] + 10)]
            assert not any(furnish._overlap(me, b) for _n, b in boxes), ('inside furniture', pk, p0,
                                                                         [n for n, b in boxes if furnish._overlap(me, b)])
    ED.do_undo()
    espwrite.Writer(g, ED, 'TownTest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'TownTest.esp')])
    new_npcs = [f for f, (i, r) in g2.forms.items() if r.tag == 'NPC_' and g2.plugins[i].path.endswith('TownTest.esp')]
    assert len(new_npcs) == p['people'], (len(new_npcs), p['people'])
    assert {g2.name(f) for f in new_npcs} == set(names)
    ED.do_undo()
    assert not any(k.startswith('%') for k in ED.records)
    ED.do_undo()
    assert not ED.new and not ED.places and not ED.land


def test_populate_races_and_outfits():
    """Populate with a race of one's own (Black Marsh's towns, 10 Dec 2026): all Argonian, one Undo: copies of the
    game's villagers given the race with an Argonian's head parts, face and voice when the job has no Argonian; no
    children (Argonians have no child race, as in the game); each grown-up in the outfit given for its job ('*' for the
    rest). A mix by weight gives both races, spouses one race. Save writes the race and outfit and reads them back."""
    import espwrite
    import gamedata
    import populate
    import townserve
    server, out = _server()
    g = _game()
    import survey
    if 'sv' not in _T:
        _T['sv'] = survey.run(g, limit=30)
    server.survey_data = lambda: _T['sv']
    W = _tamriel()
    made = townserve.make({'world': W, 'at': AT, 'kit': 'farmhouse', 'size': 'village', 'seed': 3, 'name': 'Thornhold',
                           'inside': 'furnished'})
    ED = server.ED
    populate.S = server
    st = populate.status({'world': W, 'x': AT[0], 'y': AT[1], 'races': '1'})
    names = {n: k for k, n, _c in st['races']}
    assert 'Argonian' in names and 'Dark Elf' in names and 'villager' in st['jobs'], st
    arg = populate.race_key('ArgonianRace')
    assert names['Argonian'] == arg and populate.race_key('Argonian') == arg
    outs = [g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'OTFT'][:2]
    got = populate.make({'town': made['town'], 'seed': 5, 'races': {'ArgonianRace': 1.0},
                         'outfits': {'*': outs[0], 'innkeeper': g.edid(g.from_key(outs[1]))}})
    assert len(ED.undo) == 2 and ED.undo[-1][0].startswith('Populate Thornhold'), ED.undo[-1][0]
    p = got['report']
    assert p['races'] == {'Argonian': p['people']}, p
    assert 'child' not in p['roles'] and p['outfits'] == p['people'], p
    nm = [x['name'] for x in got['people']]
    assert len(set(nm)) == len(nm), 'a name each'
    assert all(re.fullmatch(r"[A-Z][a-z]+(-[A-Z][a-z]+){0,2}", n) for n in nm), nm   # (Jel or translated names)
    F = populate._faces()
    vo = F['voices'][(arg, False)]
    assert g.edid(g.from_key(vo)) == 'MaleArgonian', g.edid(g.from_key(vo))
    given = 0
    for x in got['people']:
        e = ED.records['%' + x['key']]
        src = e['_from']
        src_race = next(q['race'] for ps in townserve.learnt()['pool'].values() for q in ps if q['npc'] == src)
        if src_race != arg:
            given += 1
            assert e['RNAM'] == arg and e['PNAM'] and e['NAM9'] and e['VTCK'] in (vo, F['voices'][(arg, True)]), e
        assert e['DOFT'] == (outs[1] if x['role'] == 'innkeeper' else outs[0]), (x, e.get('DOFT'))
    assert given, 'some villagers given the race'
    espwrite.Writer(g, ED, 'TownRace.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'TownRace.esp')])
    import struct
    import tes4
    npcs = [f for f, (i, r) in g2.forms.items() if r.tag == 'NPC_' and g2.plugins[i].path.endswith('TownRace.esp')]
    assert len(npcs) == p['people']
    for f in npcs:
        i, r = g2.forms[f]
        sub = dict(tes4.iter_subrecords(g2.plugins[i].data(r)))
        assert g2.key(g2.to_global(i, struct.unpack('<I', sub['RNAM'])[0])) == arg
        assert g2.key(g2.to_global(i, struct.unpack('<I', sub['DOFT'])[0])) in outs
    ED.do_undo()
    assert not any(k.startswith('%') for k in ED.records)
    # a mix: Argonian and Imperial; a spouse is the head's race
    got = populate.make({'town': made['town'], 'seed': 9, 'races': [['Argonian', 0.5], ['ImperialRace', 0.5]], 'how': 'more'})
    p = got['report']
    assert set(p['races']) == {'Argonian', 'Imperial'} and sum(p['races'].values()) == p['people'], p
    imp = populate.race_key('ImperialRace')
    for x in got['people']:
        if x['role'] == 'child':
            e = ED.records['%' + x['key']]
            src_race = next(q['race'] for ps in townserve.learnt()['pool'].values() for q in ps if q['npc'] == e['_from'])
            assert (e.get('RNAM') or src_race) == F['races'][imp]['child'], 'an Imperial child'
    ED.do_undo()
    # interiors Skyforge can't tell the kind of (Black Marsh's own): as an inn and a house, a town faction of the name,
    # no hold's crime faction
    pl = made['interiors'][:2]
    got = populate.make({'cells': [{'cell': pl[0], 'kind': 'inn'}, {'cell': pl[1], 'kind': 'house'}], 'name': 'Reed Hold',
                         'crime': '', 'races': 'Argonian', 'seed': 2})
    p = got['report']
    assert p['inns'] == 1 and p['houses'] == 1 and p['roles'].get('innkeeper') == 1, p
    for x in got['people']:
        facs = [f['faction'] for f in ED.records['%' + x['key']]['SNAM']]
        assert any(f.startswith('+R') and ED.records['%' + f]['EDID'] == 'TownReedHoldFaction' for f in facs), facs
        assert not any(g.edid(g.from_key(f)).startswith('CrimeFaction') for f in facs if not f.startswith('+R')), facs
    # (rooms populated one by one get the day out too: the house's people a marker out in front of its outside door,
    # the inn's people none; 11 Dec 2026, Black Marsh's townsfolk had stayed indoors all day)
    out_door = ED.places[pl[1]]['town']['door']
    op = ED.new[out_door]['p']
    links = {}
    for k, e in ED.new.items():
        if e.get('cell') in pl and (e.get('props') or {}).get('linked'):
            links[e['cell']] = e['props']['linked'][0]['ref']
    assert pl[0] not in links and pl[1] in links, links
    mk = ED.new[links[pl[1]]]
    assert not populate._is_interior(mk['cell']) and mk['props'].get('persistent'), mk
    assert math.hypot(mk['p'][0] - op[0], mk['p'][1] - op[1]) < 500, ('by the house door', mk['p'], op)
    work = [k for k, e in ED.records.items() if e.get('_type') == 'PACK' and e.get('EDID', '').endswith('Work9x9')]
    assert len(work) == 1, work
    where = {e['base']: e['cell'] for e in ED.new.values() if e.get('cell') in pl}
    for x in got['people']:
        pk = [q if isinstance(q, str) else q[0] for q in ED.records['%' + x['key']].get('PKID') or []]
        assert (work[0][1:] in pk) == (where[x['key']] == pl[1]), (x, where[x['key']], pk)
    ED.do_undo()
    for bad in ({'races': {'NoSuchRace': 1}}, {'races': {'Argonian': 0}}, {'outfits': {'*': 'NoSuchOutfit'}}):
        try:
            populate.make(dict(bad, town=made['town']))
            raise AssertionError(bad)
        except ValueError:
            pass
    assert len(ED.undo) == 1


def test_populate_dungeon():
    """A New dungeon (Nordic tomb) populated: as many of the style's leveled enemies as the game's tombs hold for
    their pieces, only the game's generic leveled actors (Lvl…, Enc…), the boss in the boss chamber, everyone standing
    on a floor of the place; one Undo."""
    import json
    import time
    import dunlearn
    import dunshell
    import furnish
    import home
    import populate
    import survey
    server, out = _server()
    g = _game()
    folder = os.path.join(home.HOME, 'cache')
    data = dunlearn.cached(g, folder)
    if data is None:
        data = dunlearn.learn(g)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, dunlearn.cache_name(g)), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, separators=(',', ':'))
    shapes = dunshell.Shapes(g)
    server._DUN.update(name=dunlearn.cache_name(g, server._survey_skip()), data=data, job=None, shapes=shapes)
    server.dungeon_plan({'style': 'nordic', 'size': 'small', 'seed': 4, 'contents': 'empty', 'danger': 1})
    for _ in range(900):
        r = server.dungeon_job()
        if r['state'] != 'working':
            break
        time.sleep(0.1)
    assert r['state'] == 'ready', r
    made = server.dungeon_make({'job': r['id'], 'name': 'Pop Tomb'})
    key = made['key']
    populate.S = server
    st = populate.status({'cell': key})
    assert st['kind'] == 'dungeon' and st['known'], st
    before = set(server.ED.new)
    got = populate.make({'cell': key, 'seed': 2})
    rep = got['report']
    E = _learnt()['enemies']['nordic']
    assert 1 <= rep['placed'] <= max(E['actors'][2], 8) + 2, rep
    actors = [(k, e) for k, e in server.ED.new.items() if k not in before]
    assert len(actors) == rep['placed']
    assert all(populate.GENERIC.search(g.edid(g.from_key(e['base']))) for _k, e in actors)
    rooms = server.ED.places[key]['rooms']
    if any(m['kind'] == 'boss' for m in rooms):
        assert rep['boss'] == 1, rep
    things = server.cell(key)['things']
    geo = survey.Geometry(g)
    P = furnish.Plan([t for t in things if not t['key'] in dict(actors)], server._obnd,
                     lambda b: g.describe(server._base_fid(b))[0], {'contents': {}, 'placement': {}}, geo, 'none', 'normal', 0)
    for _k, e in actors:
        x, y, z = e['p'][:3]
        hit = P.room.below(x, y, z + 4, arch=True)
        assert hit is not None and abs(hit[0] - (z - 2)) < 6, ('not on a floor', e['p'], hit)
    assert server.ED.undo[-1][0].startswith('Populate Pop Tomb')
    server.ED.do_undo()
    assert set(server.ED.new) == before

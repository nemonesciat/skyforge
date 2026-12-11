"""Town kits of one's own (townkit.py, town.py, townserve.py) and the stepped temple (temple.py, templeserve.py), read
from the game's own files; nothing written into the game. Imported by tests/run.py."""
import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

from town_tests import _game, _learnt, _server, _tamriel, AT      # noqa: E402


def _kit_file(home_dir, name, spec):
    d = os.path.join(home_dir, 'town-kits')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + '.json'), 'w', encoding='utf-8') as fh:
        json.dump(spec, fh)


def _farm_buildings(n=3):
    """A few of the game's farmhouses with their doors as townlearn measured them (as a mod's kit file would say)."""
    import town
    L = _learnt()
    out = []
    for key, m in sorted(L['models'].items()):
        if m['kit'] == 'farmhouse' and town.usable(m) and 'snow' not in m['edid'].lower() and m['interiors']:
            out.append((key, m))
        if len(out) >= n:
            break
    return out


def _own_spec(stand='land'):
    g = _game()
    rows = []
    for i, (key, m) in enumerate(_farm_buildings()):
        door = max(m['doors'], key=m['doors'].get)
        rows.append({'base': key, 'door': door, 'door_at': [m['door'][0], m['door'][1], m['door'][2],
                                                            math.degrees(m['door'][3])],
                     'front_dz': m['front_dz'], 'role': 'shrine' if i == 0 else 'house', 'weight': 2 if i else 1,
                     'stand': stand, 'depth': 60, 'water_dz': 150})
    return {'label': 'Test hamlet', 'spacing': 1600, 'gap': 300, 'setback': 140, 'width': 300, 'buildings': rows,
            'street': [], 'road_tex': []}


def test_town_kit_of_ones_own():
    """A kit file in the home's town-kits: New town lists it without learning the game's towns, lays a village of
    only its buildings along a drawn street, doors to the street, the roles the file gives, nothing floating or
    buried; a name the load order hasn't got is listed as missing, not fatal; a kit with an inside of its own gets
    that inside behind its door on Make (one Undo, linked both ways, the "like" cell's look)."""
    import home
    import town
    import townkit
    import townserve
    server, out = _server()
    home.HOME = out
    spec = _own_spec()
    keys = [b['base'] for b in spec['buildings']]
    # (an inside of its own: two of the game's pieces and the door back out, Breezehome's look)
    g = _game()
    bz = next((f for f, (_i, r) in g.forms.items() if r.tag == 'CELL' and (g.edid(f) or '') == 'WhiterunBreezehome'), None)
    like = g.key(bz) if bz is not None else None
    assert like, 'Breezehome'
    if like:
        spec['buildings'][1]['inside'] = {'like': like, 'pieces': [[keys[0], 0, 400, -200, 0, 0, 90, 0.5]],
                                          'door': [spec['buildings'][1]['door'], 0, 0, 0, 0], 'arrive': [0, 120, 0, 0]}
    spec['buildings'].append({'base': 'NoSuchHouse01', 'door': 'NoSuchDoor01'})
    _kit_file(out, 'testhamlet', spec)
    townserve._OWN.update(gd=None)
    kits = {k['id']: k for k in townserve._own_kit_list()}
    assert 'town:testhamlet' in kits and kits['town:testhamlet']['own'], kits
    K = townserve.own_kits()['town:testhamlet']
    assert 'NoSuchHouse01' in K['missing'] and len(K['models']) == 3, K['missing']
    x, y = AT
    line = [[x - 4000, y - 1500], [x + 2500, y - 1500], [x + 2500, y + 3000]]
    learnt, world, opts = townserve._opts({'world': _tamriel(), 'kit': 'town:testhamlet', 'seed': 3, 'streets': [line]})
    import landserve
    area = landserve._area(world, townserve._rect(opts['at'], 'village', opts['streets']), None)
    area['obstacles'] = townserve._obstacles(area)
    got = town.plan(learnt, area, opts, *townserve._helpers())
    B = got['buildings']
    assert len(B) >= 4, got['report']
    assert {b['base'] for b in B} <= set(keys), 'only the kit'
    assert any(b['role'] == 'shrine' for b in B) and any(b['role'] == 'house' for b in B), [b['role'] for b in B]
    roads = [town.Road([tuple(p) for p in r['pts']], r['hw']) for r in got['roads']]
    for b in B:
        r = roads[b['road']]
        assert r.dist(*b['front'][:2]) < r.dist(*b['door']['p'][:2]), 'door to the street'
    assert got['report']['floating'] == 0 and got['report']['buried'] == 0 and got['report']['sill_off'] < 1.0, got['report']
    # (no two of one model running along the street)
    order = [b['base'] for b in sorted(B, key=lambda b: b['n'])]
    assert all(a != b for a, b in zip(order, order[1:])), order
    if like:
        made = townserve.make({'world': _tamriel(), 'kit': 'town:testhamlet', 'seed': 3, 'streets': [line],
                               'name': 'Reedhollow', 'inside': 'shells'})
        ED = server.ED
        assert len(ED.undo) == 1, ED.undo
        assert made['interiors'], made['report']
        for pk in made['interiors']:
            pl = ED.places[pk]
            assert pl['like'] == like
            door = pl['town']['door']
            inner = ED.new[door]['tel']['door']
            assert ED.new[inner]['cell'] == pk and ED.new[inner]['tel']['door'] == door, 'linked both ways'
            assert any(e['cell'] == pk and e['base'] == keys[0] for e in ED.new.values()), 'its own pieces inside'
        ED.do_undo()
        assert not ED.new and not ED.places


def test_town_kit_stilt_houses_in_water():
    """Stilt houses (stand: water) stand where the water is at least their depth under the whole plan, their origin
    water_dz over the water's level, with no ground levelled under them; you arrive at the door's foot, on the deck;
    the kit's walkway runs along the flooded street and out to every door; land houses refuse water as before."""
    import landserve
    import town
    import townkit
    import townserve
    server, _out = _server()
    spec = _own_spec('water')
    g = _game()
    plank = next(g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and (g.edid(f) or '') == 'Farmhouse01Walkway')
    spec['walkway'] = {'base': plank, 'length': 256, 'deck': 60}
    K = townkit.learnt_of('town:stilts', spec, lambda n: n, server._obnd)
    world = _tamriel()
    x, y = AT
    line = [[x - 3000, y - 1500], [x + 3000, y - 1500]]
    opts = {'kit': 'town:stilts', 'at': [x, y - 1500], 'seed': 2, 'streets': [line], 'size': 'village'}
    area = landserve._area(world, townserve._rect(opts['at'], 'village', opts['streets']), None)
    area['obstacles'] = []
    G = town.landgen.grid_of(area)
    area['water'] = max(G.h) + 200.0            # (the whole area flooded 200 over its highest point)
    got = town.plan(K, area, opts, *townserve._helpers())
    B = got['buildings']
    assert len(B) >= 3, got['report']
    for b in B:
        m = K['models'][b['base']]
        assert abs(b['p'][2] - (area['water'] + 150)) < 0.01, 'on its stilts over the water'
        assert abs(b['front'][2] - (b['p'][2] + m['door'][2])) < 0.01, 'you arrive on the deck'
    assert not got['cells'] or all(
        all(abs(L['h'][i] - area['cells'][xy]['land']['h'][i]) < 0.01 for i in range(33 * 33))
        for xy, L in got['cells'].items()), 'no ground levelled under stilt houses'
    # (the walkway: along the flooded street at its deck height, and out to each house's door)
    walks = [it for it in got['items'] if it['what'] == 'walkway']
    assert got['report']['walkways'] == len(walks) >= 10, got['report']
    assert all(abs(it['p'][2] - (area['water'] + 60)) < 0.01 for it in walks)
    for b in B:
        dx, dy = b['door']['p'][:2]
        assert min(math.hypot(it['p'][0] - dx, it['p'][1] - dy) for it in walks) < 260, 'a walkway to its door'
    land = townkit.learnt_of('town:dry', _own_spec('land'), lambda n: n, server._obnd)
    try:
        town.plan(land, area, dict(opts, kit='town:dry'), *townserve._helpers())
        raise AssertionError('land houses in the water')
    except ValueError as e:
        assert 'water' in str(e), e


def test_stepped_temple():
    """The stepped temple: each tier a ring one tile in, so a walk goes round every tier; the top tier whole; one
    stair a tier in the middle of the front, one above the other (one flight); the shrine on top; the right corners
    turned outward. Built at a spot it's one Undo, its stair facing where asked, the blocks standing on the levelled
    ground; a preview changes nothing."""
    import temple
    import templeserve
    rows, n = temple.layout(7)
    assert n == 3
    by = {}
    for role, x, y, z, rz in rows:
        by.setdefault(role, []).append((x, y, z, rz))
    stairs = sorted(by['stair'], key=lambda r: r[2])
    assert len(stairs) == 3 and all(abs(s[0]) < 1e-6 for s in stairs), 'one flight up the middle'
    for t, s in enumerate(stairs):
        assert abs(s[2] - t * 128) < 1e-6 and abs(s[1] - (-(7 - 2 * t - 1) / 2.0 * 256)) < 1e-6, s
    assert by['top'] == [(0.0, 0.0, 384.0, 0.0)]
    # (each tier's blocks: a ring, but the top one is whole)
    for t in range(3):
        k = 7 - 2 * t
        here = [r for role, *r in rows if role != 'top' and abs(r[2] - t * 128) < 1e-6]
        assert len(here) == (k * k if t == 2 else 4 * k - 4), (t, len(here))
    corners = {(round(x), round(y)): rz for role, x, y, z, rz in rows if role == 'corner' and z == 0}
    assert corners == {(-768, -768): 0.0, (768, -768): 270.0, (768, 768): 180.0, (-768, 768): 90.0}, corners
    # (a corner piece is carved on its front (-y) and left (-x): turned as above, both face out of the temple)
    for (cx, cy), rz in corners.items():
        a = math.radians(rz)
        for lx, ly in ((0, -1), (-1, 0)):
            wx, wy = lx * math.cos(a) + ly * math.sin(a), -lx * math.sin(a) + ly * math.cos(a)
            assert wx * cx + wy * cy > 0, ('corner faces in', cx, cy, rz)
    # (placed: the stair faces east)
    P = temple.placed({'mid': 'M', 'corner': 'C', 'stair': 'S', 'top': 'T'}, (1000.0, 2000.0), 90.0, 50.0, 7)
    st = [p for k, p in P if k == 'S']
    assert all(p[0] > 1000 for p in st) and all(abs(p[1] - 2000) < 1e-6 for p in st), 'the stair on the east side'
    assert all(abs(math.degrees(p[5]) - 270) < 1e-6 for p in st)      # (its front, -y turned 270: east)
    # (built through the server)
    server, _out = _server()
    g = _game()
    stat = []
    for f, (_i, r) in g.forms.items():
        if r.tag == 'STAT':
            stat.append(g.key(f))
            if len(stat) == 4:
                break
    pieces = {'mid': stat[0], 'corner': stat[1], 'stair': stat[2], 'top': stat[3]}
    body = {'world': _tamriel(), 'x': AT[0], 'y': AT[1], 'facing': 0, 'base': 5, 'pieces': pieces}
    pre = templeserve.build(dict(body, preview=True))
    assert pre['tiers'] == 2 and len(server.ED.undo) == 0 and pre['pieces'], pre
    got = templeserve.build(body)
    ED = server.ED
    assert len(ED.undo) == 1 and ED.undo[0][0].startswith('Stepped temple'), ED.undo
    placed = [ED.new[k] for k in got['placed']]
    assert len(placed) == pre['blocks'] == len(pre['pieces'])
    stairs = [e for e in placed if e['base'] == pieces['stair']]
    assert stairs and all(e['p'][1] > AT[1] for e in stairs), 'stair facing north'
    foot = min(e['p'][2] for e in placed)
    assert abs(foot - (got['ground'] - 16)) < 0.01, (foot, got['ground'])
    ED.do_undo()
    assert not ED.new


def test_town_houses_never_copies():
    """New town's houses are never copies of each other (12 Dec 2026, the owner in Lilmoth: every house "Lilmoth House
    2", the same inside "down to the same sitting Argonian clipped into the wall"): each has a name no other interior
    has and a trade of its own; a kit inside without trades has its furnishing turned round the room a different way
    from house to house, nothing put in the door's way; with trades, each house is furnished by its trade and named by
    it ("trade_names"); a second town keeps clear of the first's names."""
    import home
    import townserve
    server, out = _server()
    home.HOME = out
    g = _game()
    bz = next(f for f, (_i, r) in g.forms.items() if r.tag == 'CELL' and (g.edid(f) or '') == 'WhiterunBreezehome')
    like = g.key(bz)
    stat = {}
    for f, (_i, r) in g.forms.items():
        if r.tag == 'STAT' and (g.edid(f) or '') in ('Barrel02Static', 'CrateSmall01', 'CrateSmallLong01', 'MeadBarrel01'):
            stat[g.edid(f)] = g.key(f)
    assert len(stat) == 4, stat
    spec = _own_spec()
    keys = [b['base'] for b in spec['buildings']]
    furn = [[stat['Barrel02Static'], 0, 200, 0, 0, 0, 0], [stat['CrateSmall01'], 200, 0, 0, 0, 0, 90],
            [stat['CrateSmallLong01'], -200, 0, 0, 0, 0, 270], [stat['MeadBarrel01'], 0, 0, 0, 0, 0, 0]]
    inside = {'like': like, 'pieces': [[keys[0], 0, 0, 0, 0, 0, 0, 0.5]] + furn,
              'door': [spec['buildings'][1]['door'], 0, -300, 0, 180], 'arrive': [0, -180, 0, 0]}
    for b in spec['buildings']:
        b['role'] = 'house'
        b['inside'] = dict(inside)
    _kit_file(out, 'testvaried', spec)
    townserve._OWN.update(gd=None)
    x, y = AT
    line = [[x - 4000, y - 1500], [x + 2500, y - 1500], [x + 2500, y + 3000]]
    made = townserve.make({'world': _tamriel(), 'kit': 'town:testvaried', 'seed': 3, 'streets': [line],
                           'name': 'Reedhollow', 'inside': 'shells'})
    ED = server.ED
    pks = made['interiors']
    assert len(pks) >= 4, made['report']
    names = [ED.places[pk]['name'] for pk in pks]
    assert len(set(n.lower() for n in names)) == len(names), names
    assert not any(n.startswith('Reedhollow House') for n in names), names
    trades = [ED.places[pk]['town']['trade'] for pk in pks]
    assert len(set(trades)) == len(trades), trades

    def furnishing(pk):
        return sorted((e['base'], round(e['p'][0]), round(e['p'][1])) for e in ED.new.values()
                      if e['cell'] == pk and e['base'] in stat.values())
    sets = [furnishing(pk) for pk in pks]
    assert all(sets), sets
    assert len({tuple(s) for s in sets}) >= 2, 'not every house the same inside'
    for s in sets:
        for b, fx, fy in s:
            assert math.hypot(fx, fy) < 61 or min(math.hypot(fx, fy + 300), math.hypot(fx, fy + 180)) >= 170, \
                ('in the door\'s way', b, fx, fy)
    ED.do_undo()
    # (with trades: each house furnished and named by its own)
    for b in spec['buildings']:
        b['inside'] = dict(inside, trades={'fisher': [furn[0]], 'elder': [furn[1]], 'family': [furn[2]],
                                           'weaver': [furn[3]], 'hunter': [furn[0], furn[1]]},
                           trade_names={'fisher': "Net-Mender's House", 'elder': "Elder's Nest"})
    _kit_file(out, 'testvaried', spec)
    townserve._OWN.update(gd=None)
    made = townserve.make({'world': _tamriel(), 'kit': 'town:testvaried', 'seed': 3, 'streets': [line],
                           'name': 'Reedhollow', 'inside': 'shells'})
    by_trade = {'fisher': [furn[0]], 'elder': [furn[1]], 'family': [furn[2]], 'weaver': [furn[3]], 'hunter': [furn[0], furn[1]]}
    for pk in made['interiors']:
        t = ED.places[pk]['town']['trade']
        want = sorted((p[0], round(p[1]), round(p[2])) for p in by_trade[t])
        assert furnishing(pk) == want, (t, furnishing(pk), want)
        if t == 'fisher':
            assert ED.places[pk]['name'] == "The Net-Mender's House", ED.places[pk]['name']
    first = {ED.places[pk]['name'].lower() for pk in made['interiors']}
    # (a second town beside it: none of the first's names again)
    line2 = [[px, py + 7000] for px, py in line]
    made2 = townserve.make({'world': _tamriel(), 'kit': 'town:testvaried', 'seed': 4, 'streets': [line2],
                            'name': 'Reedhollow', 'inside': 'shells'})
    second = {ED.places[pk]['name'].lower() for pk in made2['interiors']}
    assert not first & second, first & second

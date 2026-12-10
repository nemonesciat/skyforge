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

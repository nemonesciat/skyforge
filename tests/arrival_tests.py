"""Door arrivals where a person fits (arrivalserve). Imported by run.py."""
import math
import sys


def test_door_arrivals_fit_a_person():
    """Breezehome's own arrival passes; one put inside the house's wall is found ('in the way' or 'no floor') and
    Fix moves it to a spot with floor and room, which then passes too (Black Marsh, 12 Dec 2026: rebuilt xanmeers put
    the player inside their walls). Measured first: 117 of 120 of the game's interior arrivals pass the check."""
    import edits
    import server
    import arrivalserve
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = next(c for c in g.cell_refs if c not in g.ext_cells and g.edid(c) == 'WhiterunBreezehome')
    door = None
    for rf, e in g.cell_refs[cell].items():
        i, f = g.ref_fields(e)
        if e[1].tag == 'REFR' and 'XTEL' in f:
            door = g.key(rf)
            break
    assert door
    partner = server._door_tel(door)['door']
    back = server._door_tel(partner)
    assert back['door'] == door
    near = arrivalserve._solid_near(door, back['p'][0], back['p'][1])
    assert arrivalserve.spot_ok(near, *back['p'][:3])[0]          # (the game's own arrival fits)
    # (put the arrival 100 behind the door: through its wall, outside the room)
    st = server._ref_state(door)
    p = st['p']
    h = p[5] + server.door_front(st.get('base') or g.key(server._base_of(door)))
    wrong = [p[0] - 100 * math.sin(h), p[1] - 100 * math.cos(h), p[2], 0.0, 0.0, 0.0]
    server.ED.apply('test', {door: dict(st, tel={'door': partner, 'p': list(back['p'])}),
                             partner: dict(server._ref_state(partner), tel={'door': door, 'p': wrong})})
    got = arrivalserve.check_arrivals({'doors': [door]})
    assert got['checked'] == 1 and len(got['bad']) == 1, got
    got = arrivalserve.check_arrivals({'doors': [door], 'fix': True})
    assert got['fixed'] == 1
    to = server._door_tel(partner)['p']
    near = arrivalserve._solid_near(door, to[0], to[1])
    assert arrivalserve.spot_ok(near, *to[:3])[0]
    assert arrivalserve.check_arrivals({'doors': [door]})['bad'] == []
    # (and a new link gets a fitting arrival by itself)
    import placeserve
    a = placeserve.door_arrival(door)
    near = arrivalserve._solid_near(door, a[0], a[1])
    assert arrivalserve.spot_ok(near, *a[:3])[0]

"""The Render Window's enable children (viewserve cell_things 'ep' / 'epo', for web/picking.js): what the page is told
agrees with each placed thing's own properties, and an unsaved change of enable parent wins. Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_enable_parents_reach_the_page():
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE, server.LOADOUT = g, edits.Edits(), None, None
    cell = next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == 'WhiterunBreezehome')
    things = server.cell_things(cell)
    withp = [t for t in things if t.get('ep')]
    # (Breezehome's bought furnishings turn on with their upgrade markers: hundreds of children, parents in the cell)
    assert len(withp) > 300, len(withp)
    keys = {t['key'] for t in things}
    assert all(t['ep'] in keys for t in withp[:50])
    for t in withp[:20]:
        p = server.ref_props(t['key'])['props']['parent']
        assert p and p['ref'] == t['ep'] and bool(p['opposite']) == bool(t.get('epo')), (t['key'], p, t)
    # (opposite parents across Whiterun's interiors: the flag is read too)
    opp = 0
    for c in [f for f in g.interiors if g.edid(f).startswith('Whiterun')][:40]:
        opp += sum(1 for t in server.cell_things(c) if t.get('epo'))
    assert opp > 0, opp
    # (an unsaved change wins: parent taken off one, given to another)
    a, b = withp[0], next(t for t in things if not t.get('ep'))
    sa, sb = server._game_state(a['key']), server._game_state(b['key'])
    sa['props'] = dict(sa.get('props') or {}, parent=None)
    sb['props'] = dict(sb.get('props') or {}, parent={'ref': a['ep'], 'opposite': True, 'popin': False})
    server.ED.apply('test', {a['key']: sa, b['key']: sb})
    now = {t['key']: t for t in server.cell_things(cell)}
    assert not now[a['key']].get('ep')
    assert now[b['key']].get('ep') == a['ep'] and now[b['key']].get('epo')


def test_lights_draw_their_own_radius():
    """A placed light's own radius (XRDS) is what the Render Window lights and rings, not only its base's (the Bannered
    Mare: 12 of its 18 lights have their own); an unsaved radius wins, and None puts the base's back."""
    import struct
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE, server.LOADOUT = g, edits.Edits(), None, None
    cell = g.from_key('Skyrim.esm:01605E')
    lights = [t for t in server.cell_things(cell) if t.get('light')]
    own = [t for t in lights if t['light'].get('own')]
    assert len(lights) >= 10 and len(own) >= 5, (len(lights), len(own))
    for t in own:
        x = g.fields(g.from_key(t['key']))['XRDS']
        assert abs(t['light']['radius'] - struct.unpack('<f', x[:4])[0]) < 0.01
        assert t['light']['base'] == server.light_of(g.from_key(t['bkey']))['radius']
    for t in lights:
        if not t['light'].get('own'):
            assert t['light']['radius'] == t['light']['base']
    a, b = own[0], next(t for t in lights if not t['light'].get('own'))
    server.ref_props_set({'keys': [a['key']], 'set': {'radius': None}})
    server.ref_props_set({'keys': [b['key']], 'set': {'radius': 333}})
    now = {t['key']: t['light'] for t in server.cell_things(cell) if t.get('light')}
    assert now[a['key']]['radius'] == now[a['key']]['base'] and not now[a['key']].get('own')
    assert now[b['key']]['radius'] == 333 and now[b['key']]['own']


def test_lights_draw_their_own_intensity_and_fov():
    """A placed light's XLIG offsets (fade, FOV) lie over its base's FNAM fade and DATA FOV, as the game reads them, and
    an unsaved 'light' property wins (most of the game's placed lights have XLIG; Whiterun's interiors 90 of 328)."""
    import struct
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE, server.LOADOUT = g, edits.Edits(), None, None
    lights = []
    for c in [f for f in g.interiors if g.edid(f).startswith('Whiterun')][:30]:
        lights += [t for t in server.cell_things(c) if t.get('light')]
    withx = [t for t in lights if t['light'].get('xlig')]
    assert len(withx) >= 50, (len(withx), len(lights))
    for t in withx[:40]:
        x = struct.unpack_from('<4f', g.fields(g.from_key(t['key']))['XLIG'])
        base = g.fields(g.from_key(t['bkey']))
        fade0 = struct.unpack('<f', base['FNAM'][:4])[0]
        fov0 = struct.unpack_from('<f', base['DATA'], 20)[0]
        L = t['light']
        assert abs(L['fadeBase'] - fade0) < 1e-3 and abs(L['fovBase'] - fov0) < 0.01
        assert abs(L['fade'] - (fade0 + x[1])) < 1e-2 and abs(L['fov'] - (fov0 + x[0])) < 0.02
    a = withx[0]
    server.ref_props_set({'keys': [a['key']], 'set': {'light': {'fov': -30, 'fade': 1.5, 'cap': 0, 'bias': 1}}})
    cell = g.from_key(a['cell']) if a.get('cell') else None
    now = next(t for t in server.cell_things(cell) if t['key'] == a['key'])['light']
    assert abs(now['fade'] - (now['fadeBase'] + 1.5)) < 1e-3 and abs(now['fov'] - (now['fovBase'] - 30)) < 0.01

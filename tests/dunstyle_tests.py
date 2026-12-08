"""Dungeon styles of one's own (dunstyle.py): a style file read, the game style's sections cut to those its twins make
whole, a layout's pieces swapped, and the twin check (footprint, floor, openings, collision). Made-up sections and
shapes only: no game files read. Imported by tests/run.py."""
import json
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))

import dunstyle     # noqa: E402


def _quad(a, b, c, d):
    return [(a, b, c), (a, c, d)]


def _room(w=256.0, h=320.0, open_north=(-64.0, 64.0), floor=0.0, walls=True):
    """A square tile: a floor at `floor`, walls round it to h, the north wall with a doorway from open_north[0] to
    open_north[1] (None: no doorway)."""
    r = w / 2
    t = _quad((-r, -r, floor), (r, -r, floor), (r, r, floor), (-r, r, floor))
    t += _quad((-r, -r, h), (-r, r, h), (r, r, h), (r, -r, h))
    if not walls:
        return t
    t += _quad((-r, -r, 0), (-r, -r, h), (r, -r, h), (r, -r, 0))          # (south)
    t += _quad((-r, -r, 0), (-r, r, 0), (-r, r, h), (-r, -r, h))          # (west)
    t += _quad((r, -r, 0), (r, -r, h), (r, r, h), (r, r, 0))              # (east)
    if open_north is None:
        t += _quad((-r, r, 0), (r, r, 0), (r, r, h), (-r, r, h))
    else:
        a, b = open_north
        t += _quad((-r, r, 0), (a, r, 0), (a, r, h), (-r, r, h))
        t += _quad((b, r, 0), (r, r, 0), (r, r, h), (b, r, h))
        t += _quad((a, r, 220), (b, r, 220), (b, r, h), (a, r, h))       # (the lintel over it)
    return t


def test_twin_check_passes_a_true_twin_and_names_what_differs():
    """A piece of the same shape is a twin (nothing reported); a doorway moved along its wall, a floor 40 too high,
    a footprint 64 short, a wall closing the doorway, and no collision are each named, with the side and where."""
    game = _room()
    problems, m = dunstyle.check_twin(game, _room(), True, True)
    assert problems == [], problems
    assert m['openings']['north (+y)']['game'] == m['openings']['north (+y)']['own'] != []
    moved, _ = dunstyle.check_twin(game, _room(open_north=(0.0, 128.0)), True, True)
    assert any('Opening' in p and 'north' in p and 'yours is closed there' in p for p in moved), moved
    assert any('Opening' in p and 'north' in p and 'a way out into nothing' in p for p in moved), moved
    shut, _ = dunstyle.check_twin(game, _room(open_north=None), True, True)
    assert any('north' in p for p in shut), shut
    high, m = dunstyle.check_twin(game, _room(floor=40.0), True, True)
    assert any(p.startswith('Floor') and '+40' in p for p in high), high
    short = [tuple((x * 0.75 if abs(x) > 100 else x, y, z) for x, y, z in tri) for tri in _room()]
    narrow, _ = dunstyle.check_twin(game, short, True, True)
    assert any(p.startswith('Footprint') and 'west' in p for p in narrow), narrow
    nocol, _ = dunstyle.check_twin(game, _room(), False, True)
    assert any(p.startswith('Collision') for p in nocol), nocol
    empty, _ = dunstyle.check_twin(game, [], True, True)
    assert empty and 'no faces' in empty[0]


def _sec(sid, kind, parts):
    return {'id': sid, 'cell': 'Skyrim.esm:000001', 'kind': kind, 'kinds': [kind], 'n': len(parts),
            'parts': [[b, 0, 0, 0, 0, 0, 0, 1.0, role] for b, role in parts], 'sockets': []}


BASE = {'label': 'Nordic tomb', 'cells': 3, 'pieces': {}, 'sections': [
    _sec('A#0', 'chamber', [('G:1', 's'), ('G:2', 's'), ('G:9', 'd'), ('G:50', 'l')]),
    _sec('B#0', 'passage', [('G:1', 's'), ('G:3', 's')]),
    _sec('C#0', 'boss', [('G:2', 's'), ('G:3', 's'), ('G:4', 's')]),
    _sec('D#0', 'chamber', [('G:1', 's'), ('G:2', 's')]),
]}


def test_style_file_cut_to_whole_sections_and_pieces_swapped():
    """Only sections whose structure pieces all have twins are used (kinds and skip narrow them, details 'need'
    asks the rest of the architecture too); a layout's pieces become their twins, details without one are dropped
    unless they closed a joint in the game, and contents are swapped or dropped as the file says."""
    spec = dunstyle.checked({'from': 'nordic', 'label': 'MyMod ruin', 'twins': {'G:1': 'M:1', 'G:2': 'M:2'},
                             'contents': {'swap': {'G:50': 'M:50'}, 'drop': ['G:60']}})
    R = dunstyle.resolve(spec, lambda n: n)
    st = dunstyle.derive(BASE, R)
    assert [s['id'] for s in st['sections']] == ['A#0', 'D#0'] and st['label'] == 'MyMod ruin'
    assert BASE['sections'][0] is st['sections'][0]          # (the game's own sections: joints and verdicts the same)
    assert [s['id'] for s in dunstyle.derive(BASE, dict(R, details='need'))['sections']] == ['D#0']
    named = dict(R, details='need', drop={'G:9'})                # (a detail named to drop counts as seen to)
    assert [s['id'] for s in dunstyle.derive(BASE, named)['sections']] == ['A#0', 'D#0']
    assert [s['id'] for s in dunstyle.derive(BASE, dict(R, skip=['D#0']))['sections']] == ['A#0']
    assert dunstyle.derive(BASE, dict(R, kinds=['passage']))['sections'] == []
    cov = dunstyle.coverage(BASE, R['twins'])
    assert cov['whole'] == 2 and cov['next'][0][0] == 'G:3' and cov['next'][0][1] == 1      # (G:3 makes B whole)
    got = {'items': [{'base': 'G:1', 'what': 'piece'}, {'base': 'G:9', 'what': 'piece'},
                     {'base': 'G:9', 'what': 'piece', 'seam': True}, {'base': 'G:50', 'what': 'light'},
                     {'base': 'G:60', 'what': 'container'}, {'base': 'G:70', 'what': 'actor'}]}
    out = dunstyle.swap(got, R)
    assert [i['base'] for i in out['items']] == ['M:1', 'G:9', 'M:50', 'G:70'], out['items']
    assert out['own'] == {'twinned': 1, 'dropped': 2, 'kept': 1, 'swapped': 1}, out['own']
    kept = dunstyle.swap(got, dict(R, details='keep'))
    assert [i['base'] for i in kept['items']][:3] == ['M:1', 'G:9', 'G:9']


def test_style_files_found_and_bad_ones_explained():
    """Style files are found in Data\\Skyforge\\DungeonStyles and the home folder's dungeon-styles (the home one wins);
    a file without "from" or "twins", or with an unknown "details", is refused with what to write; names not in
    the files loaded are listed, not fatal."""
    with tempfile.TemporaryDirectory() as t:
        data, homed = os.path.join(t, 'Data'), os.path.join(t, 'home')
        os.makedirs(os.path.join(data, 'Skyforge', 'DungeonStyles'))
        os.makedirs(os.path.join(homed, 'dungeon-styles'))
        good = {'from': 'nordic', 'twins': {'NorRmSmMid01': 'MyMod_RmSmMid01', 'NorGone': 'MyMod_X'}}
        for d in (os.path.join(data, 'Skyforge', 'DungeonStyles'), os.path.join(homed, 'dungeon-styles')):
            with open(os.path.join(d, 'MyMod_Ruin.json'), 'w') as fh:
                json.dump(good, fh)
        with open(os.path.join(data, 'Skyforge', 'DungeonStyles', 'Other.json'), 'w') as fh:
            json.dump({'twins': {}}, fh)
        found = dunstyle.find(data, None, homed)
        assert set(found) == {'own:mymod_ruin', 'own:other'}
        assert found['own:mymod_ruin'].startswith(homed)
        try:
            dunstyle.load(found['own:other'])
            raise AssertionError('a style without "from" was taken')
        except dunstyle.StyleError as e:
            assert '"from"' in str(e)
        for bad, word in (({'from': 'nordic'}, '"twins"'), ({'from': 'nordic', 'twins': {'a': 'b'}, 'details': 'x'},
                                                            '"details"')):
            try:
                dunstyle.checked(bad)
                raise AssertionError('taken: %r' % bad)
            except dunstyle.StyleError as e:
                assert word in str(e), e
        spec = dunstyle.load(found['own:mymod_ruin'])
        assert spec['label'] == 'MyMod_Ruin' and spec['details'] == 'drop'
        known = {'NorRmSmMid01': 'Skyrim.esm:013F81', 'MyMod_RmSmMid01': 'MyMod_Data.esm:000801', 'MyMod_X': 'M:2'}

        def key_of(n):
            if n not in known:
                raise ValueError(n)
            return known[n]
        R = dunstyle.resolve(spec, key_of)
        assert R['twins'] == {'Skyrim.esm:013F81': 'MyMod_Data.esm:000801'} and R['missing'] == ['NorGone']


def test_style_entrance_for_build_outside():
    """A style file's own entrances ("outside") are looked up like its twins and laid out as build_outside lays the
    game's: each piece relative to the door, the door facing south, its height over the ground (sill), the middle and
    reach of the whole; `entrance` picks one by name and a wrong name lists them; a dungeon of a game style (or none
    named) gets the game's outside as before; the place remembers the game style its own one twins, for Populate."""
    import math
    import types
    import exteriorserve
    spec = dunstyle.checked({'from': 'nordic', 'label': 'MyMod ruin', 'twins': {'G:1': 'M:1'}, 'outside': [
        {'name': 'ruined', 'door': {'base': 'MyMod_Door', 'x': 0, 'y': 120, 'z': 480},
         'pieces': [{'base': 'MyMod_Front', 'x': 0, 'y': 0, 'z': 480}, {'base': 'MyMod_Tier', 'x': 0, 'y': -1024, 'z': 0}]},
        {'name': 'kept', 'door': {'base': 'MyMod_Door', 'x': 0, 'y': 120, 'z': 480},
         'pieces': [{'base': 'MyMod_FrontKept', 'x': 0, 'y': 0, 'z': 480, 'rz': 90}]}]})
    R = dunstyle.resolve(spec, lambda n: n if n.startswith(('G:', 'M:')) else '+' + n)
    assert [o['name'] for o in R['outside']] == ['ruined', 'kept'] and R['outside'][0]['door']['base'] == '+MyMod_Door'
    E = dunstyle.entrance(R)
    assert E['name'] == 'ruined' and dunstyle.entrance(R, 'KEPT')['name'] == 'kept'
    try:
        dunstyle.entrance(R, 'whole')
        raise AssertionError('a wrong entrance name was taken')
    except ValueError as e:
        assert 'ruined, kept' in str(e)
    pieces, drz, sill = dunstyle.entrance_frame(E)
    assert sill == 480 and drz == 0
    assert pieces[0][:4] == ('+MyMod_Front', 0.0, -120.0, 0.0) and pieces[1][:4] == ('+MyMod_Tier', 0.0, -1144.0, -480.0)
    turned = dunstyle.entrance_frame(dunstyle.entrance(R, 'kept'))[0][0]
    assert abs(turned[4][2] - math.pi / 2) < 1e-9
    S = types.SimpleNamespace(ED=types.SimpleNamespace(places={
        '+C1': {'dungeon': {'style': 'own:mymod_ruin', 'from': 'nordic'}, 'rooms': [1]},
        '+C2': {'dungeon': {'style': 'nordic'}, 'rooms': [1]}}), _own=lambda st: R)
    old = exteriorserve.S
    exteriorserve.S = S
    try:
        o = exteriorserve.own_outside('+C1')
        assert o['door'][0] == '+MyMod_Door' and o['sill'] == 480 and o['front'] == math.pi
        assert o['building'] == 'ruined' and len(o['pieces']) == 2 and o['radius'] == 572 and o['centre'] == (0.0, -572.0)
        assert exteriorserve.own_outside('+C1', 'kept')['building'] == 'kept'
        assert exteriorserve.own_outside('+C2') is None                    # (a game style: the game's outside)
        try:
            exteriorserve.own_outside('+C2', 'kept')
            raise AssertionError('an entrance name was taken for a game-style dungeon')
        except ValueError as e:
            assert "wasn't made with a style" in str(e)
    finally:
        exteriorserve.S = old
    import inspect
    import dungeonserve
    import populate
    assert "'from': own['from'] if own else style" in inspect.getsource(dungeonserve.dungeon_make)
    assert "pl['dungeon'].get('from') or" in inspect.getsource(populate._dungeon)


def _box_room(w=800.0, d=600.0, h=400.0, hole=None):
    """A closed room's faces facing in (floor, ceiling, four walls), its floor at 0; hole: (x0, x1, z0, z1) cut out
    of the north wall."""
    def quad(a, b, c, e):
        return [(a, b, c), (a, c, e)]
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
    t = quad((x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0))          # floor, up
    t += quad((x0, y0, h), (x0, y1, h), (x1, y1, h), (x1, y0, h))         # ceiling, down
    t += quad((x0, y0, 0), (x0, y0, h), (x1, y0, h), (x1, y0, 0))         # south wall, facing north
    t += quad((x1, y0, 0), (x1, y0, h), (x1, y1, h), (x1, y1, 0))         # east wall, facing west
    t += quad((x0, y1, 0), (x0, y1, h), (x0, y0, h), (x0, y0, 0))         # west wall, facing east
    if hole:
        a, b, z0, z1 = hole
        t += quad((x1, y1, 0), (x1, y1, h), (b, y1, h), (b, y1, 0))
        t += quad((a, y1, 0), (a, y1, h), (x0, y1, h), (x0, y1, 0))
        t += quad((b, y1, 0), (b, y1, z0), (a, y1, z0), (a, y1, 0))
        t += quad((b, y1, z1), (b, y1, h), (a, y1, h), (a, y1, z1))
    else:
        t += quad((x1, y1, 0), (x1, y1, h), (x0, y1, h), (x0, y1, 0))     # north wall, facing south
    return t


def test_wall_decor_stands_against_the_wall():
    """A dress rule's "back": its things' origins that far from the wall they back onto, measured, not a step's guess
    (a glowing tablet stood up to 31 off the wall: owner, in game, 7 Dec 2026); by default 16."""
    import random
    import dunshell
    sh = dunshell.Shell()
    sh.add(_box_room(1600, 1200, 400), (0, 0, 0), (0, 0, 0))
    spots = dunstyle.spot_kinds(sh, dunshell.spots(sh, [(0, 0, 0)]))
    assert all(len(s['wall_at']) == len(s['walls']) for s in spots)
    for back in (0.0, None):
        rule = {'base': 'Panel', 'where': 'wall', 'every': 20000, 'apart': 100}
        if back is not None:
            rule['back'] = back
        got = dunstyle.dress(spots, [rule], random.Random(5))
        assert len(got) >= 4, got
        want = 16.0 if back is None else back
        for it in got:
            x, y = it['p'][0], it['p'][1]
            off = min(800 - abs(x), 600 - abs(y))
            assert abs(off - want) < 1.0, (back, it)


def test_holes_found_where_a_room_shows_the_void():
    """A closed box room has no holes; a window cut in its wall at eye height does, placed at the wall; a wall turned
    round (its back to the room) shows as a back face."""
    import dunshell
    sh = dunshell.Shell()
    sh.add(_box_room(), (0, 0, 0), (0, 0, 0))
    got, walked = dunshell.holes(sh, [(0, 0, 0)])
    assert walked > 50 and got == [], got
    sh = dunshell.Shell()
    sh.add(_box_room(hole=(-100, 100, 40, 260)), (0, 0, 0), (0, 0, 0))
    got, _w = dunshell.holes(sh, [(0, 0, 0)])
    assert got and all(h['why'] == 'open' for h in got), got
    assert any(abs(h['at'][1] - 300) < 140 and abs(h['at'][0]) < 260 for h in got), got
    low, _w = dunshell.holes(sh, [(0, 0, 0)], water=300)      # (the window under the place's water: not the void)
    assert low == [], low
    flipped = [(c, b, a) for a, b, c in _box_room()]
    sh = dunshell.Shell()
    sh.add(flipped, (0, 0, 0), (0, 0, 0))
    got, _w = dunshell.holes(sh, [(0, 0, 0)])
    assert got and all(h['why'] == 'back face' for h in got), got[:3]


def test_dress_rules_put_decor_by_walls_corners_and_overhead():
    """A style's dress rules over a box room: wall things backed onto a wall facing in, corner things in corners, hung
    things at the ceiling less their hang, a 'with' light over each; the rules read from a style file."""
    import math
    import random
    import dunshell
    sh = dunshell.Shell()
    sh.add(_box_room(1600, 1200, 400), (0, 0, 0), (0, 0, 0))
    spots = dunstyle.spot_kinds(sh, dunshell.spots(sh, [(0, 0, 0)]))
    kinds = {s['kind'] for s in spots}
    assert {'wall', 'corner', 'open'} <= kinds, kinds
    spec = dunstyle.checked({'from': 'nordic', 'twins': {'A': 'B'}, 'dress': [
        {'base': 'Totem', 'where': 'wall', 'every': 40000, 'apart': 200},
        {'base': ['Shroom1', 'Shroom2'], 'where': 'corner', 'every': 1000, 'most': 4,
         'with': [{'base': 'Glow', 'z': 48}]},
        {'base': 'Moss', 'where': 'ceiling', 'every': 60000, 'hang': 20}]})
    R = dunstyle.resolve(spec, lambda n: n)
    got = dunstyle.dress(spots, R['dress'], random.Random(3))
    by = {}
    for it in got:
        by.setdefault(it['base'], []).append(it)
    walls = by['Totem']
    assert len(walls) >= 3
    for it in walls:
        x, y, _z, _a, _b, rz = it['p']
        fx, fy = math.sin(rz), math.cos(rz)
        # (near a wall, facing away from it: into the room)
        near_x, near_y = 800 - abs(x) < 80, 600 - abs(y) < 80
        assert near_x or near_y, it
        if near_x and not near_y:
            assert fx * x < 0, it
        if near_y and not near_x:
            assert fy * y < 0, it
    shrooms = by.get('Shroom1', []) + by.get('Shroom2', [])
    assert 1 <= len(shrooms) <= 4 and all(800 - abs(i['p'][0]) < 100 and 600 - abs(i['p'][1]) < 100 for i in shrooms)
    assert len(by['Glow']) == len(shrooms)
    for s_ in shrooms:
        assert any(abs(g['p'][2] - s_['p'][2] - 48 * s_['s']) < 0.5 and abs(g['p'][0] - s_['p'][0]) < 0.5 for g in by['Glow'])
    assert by['Moss'] and all(abs(i['p'][2] - 380) < 1 for i in by['Moss']), by['Moss'][:2]
    try:
        dunstyle.checked({'from': 'nordic', 'twins': {'A': 'B'}, 'dress': [{'base': 'X', 'where': 'roof'}]})
        raise AssertionError('took a where that is not one')
    except dunstyle.StyleError as e:
        assert 'where' in str(e)


def test_swap_keeps_what_it_left_out():
    """The architecture a style leaves out (dropped by name, or a detail with no twin) is kept aside in left_out, so
    New dungeon can put it back where leaving it out shows the void; contents dropped are not architecture."""
    R = {'twins': {'G:1': 'O:1'}, 'swap': {}, 'drop': {'G:rubble', 'G:urn'}, 'details': 'drop'}
    got = {'items': [{'what': 'piece', 'base': 'G:1', 'p': [0, 0, 0, 0, 0, 0]},
                     {'what': 'piece', 'base': 'G:rubble', 'p': [10, 0, 0, 0, 0, 0]},
                     {'what': 'piece', 'base': 'G:roots', 'p': [20, 0, 0, 0, 0, 0]},
                     {'what': 'piece', 'base': 'G:rock', 'p': [30, 0, 0, 0, 0, 0], 'seam': True},
                     {'what': 'thing', 'base': 'G:urn', 'p': [40, 0, 0, 0, 0, 0]}]}
    out = dunstyle.swap(got, R)
    assert [i['base'] for i in out['items']] == ['O:1', 'G:rock']
    assert [i['base'] for i in out['left_out']] == ['G:rubble', 'G:roots']


def test_put_back_only_what_stands_in_the_hole():
    """A dungeon made again in its own cell: what was taken out (a cell listing's state 'removed') is gone to the walk;
    a left-out piece goes back only where its bounds hold the point a look went out, turned and scaled with it."""
    import math
    import dungeonserve
    import furnishserve
    assert dungeonserve._gone({'state': 'removed'}) and dungeonserve._gone({'removed': True})
    assert not dungeonserve._gone({'state': 'moved'}) and not dungeonserve._gone({'state': ''})
    was = furnishserve._obnd
    furnishserve._obnd = lambda b: (-100, -20, 0, 100, 20, 300)       # (a wall 200 long, 40 thick, 300 high)
    try:
        wall = {'base': 'W', 'p': [1000, 0, 0, 0, 0, 0], 's': 1.0}
        look = lambda f, t: {'from': f, 'at': t}
        assert dungeonserve._covers(wall, look((1050, -500, 150), (1050, -300, 150)))     # (on through the wall)
        assert not dungeonserve._covers(wall, look((1050, -500, 150), (1250, -500, 150)))  # (alongside it)
        assert not dungeonserve._covers(wall, look((1050, -500, 150), (1050, -700, 150)))  # (away from it)
        turned = dict(wall, p=[1000, 0, 0, 0, 0, math.pi / 2])             # (turned a quarter: along y now)
        assert dungeonserve._covers(turned, look((700, 50, 150), (800, 50, 150)))
        assert not dungeonserve._covers(turned, look((700, 300, 150), (800, 300, 150)))
        big = dict(wall, s=2.0)
        assert dungeonserve._covers(big, look((1000, -500, 550), (1000, -400, 550)))
        assert not dungeonserve._covers(wall, look((1000, -500, 550), (1000, -400, 550)))
    finally:
        furnishserve._obnd = was

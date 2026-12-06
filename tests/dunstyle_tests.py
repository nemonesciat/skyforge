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

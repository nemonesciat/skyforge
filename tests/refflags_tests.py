"""The Reference window's flags (3 Dec 2026, CK parity): the header bits each kind of placed thing shows (xEdit's
REFR table), set one at a time across several things (their other bits kept), Open by default on doors; saved into a
temp folder and read back. And every placement in the game's own plugins keeps its flags and fields when its shown
values are laid back. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def test_reference_flags():
    import edits
    import espwrite
    import gamedata
    import home
    import refprops
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if t['key'].startswith('Skyrim.esm')]
    stat = [t['key'] for t in things if t['type'] == 'STAT'][:2]
    door = next(t['key'] for t in things if t['type'] == 'DOOR')
    lamp = next(t['key'] for t in things if t['type'] == 'LIGH')
    d = server.ref_props(stat[0])
    assert [b for b, _n, _t in d['flag_list']] == [9, 13, 15, 16, 26, 27, 28, 29, 30, 31]
    assert [n for _b, n, _t in server.ref_props(lamp)['flag_list']][:2] == ["Doesn't light water", 'Casts shadows']
    before = [server._props_of(k)['rflags'] for k in stat]
    server.ref_props_set({'keys': stat, 'set': {'rflag': {'bit': 9, 'on': True}}})
    assert server.ED.undo[-1][0] == 'Hidden from local map on (2 things)'
    for k, b in zip(stat, before):
        assert server.ED.get(k)['props']['rflags'] == b | 0x200, 'other bits kept'
    server.ref_props_set({'key': lamp, 'set': {'rflag': {'bit': 16, 'on': True}}})
    server.ref_props_set({'key': door, 'set': {'opendefault': True}})
    server.ref_props_set({'key': door, 'set': {'rflag': {'bit': 8, 'on': True}}})
    try:
        server.ref_props_set({'key': door, 'set': {'rflag': {'bit': 10, 'on': False}}})
        raise AssertionError('persistent was set through the flag list')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'Flags.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Flags.esp')])
    ai = g2.names.index('flags.esp')
    for k in stat:
        f = g2.from_key(k)
        assert g2.forms[f][0] == ai and g2.forms[f][1].flags & 0x200
    assert g2.forms[g2.from_key(lamp)][1].flags & 0x10000
    fd = g2.from_key(door)
    assert g2.forms[fd][1].flags & 0x100 and 'ONAM' in g2.fields(fd)


def test_reference_flags_lay_back():
    """Every REFR / ACHR of the game's plugins: decode, then lay its own values back (flags and the ONAM of an open
    door): the same flags and fields."""
    import struct
    import gamedata
    import refprops
    import tes4
    import collections
    g = _game()
    n = 0
    seen = collections.Counter()
    for name in gamedata.official_plugins(g.data_dir):
        p = tes4.PluginFile(os.path.join(g.data_dir, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in ('REFR', 'ACHR') or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                v = refprops.decode(fields, lambda x: x, rec.flags)
                props = {'rflags': v['rflags'], 'opendefault': v['opendefault'], 'persistent': v['persistent'],
                         'disabled': v['disabled']}
                assert refprops.record_flags(rec.flags, props) == rec.flags, (name, hex(rec.formid))
                got = refprops.apply(fields, {'opendefault': v['opendefault']}, lambda x: x, lambda s: s.encode() + b'\0')
                assert got == fields, (name, hex(rec.formid))
                # (emittance, multibound, attach ref and patrol data laid back too: 4 Dec 2026)
                more = {k: v[k] for k in ('emittance', 'multibound', 'attach', 'patrol', 'edid', 'ragdoll') if v[k] is not None}
                if more:
                    got = refprops.apply(fields, more, lambda x: x, lambda s: s.encode() + b'\0')
                    assert got == fields, (name, hex(rec.formid), sorted(more),
                                           [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                    seen.update(more.keys())
                n += 1
        finally:
            p.close()
    assert seen['patrol'] > 4000 and seen['emittance'] > 9000, seen
    print('    %d placements; laid back with %s' % (n, dict(seen)))


def test_reference_flags_batch_mixed():
    """Batch (the - key) over things of different kinds: bit 9 is Hidden from local map on a static and Casts shadows
    on a light, so 'Hidden from local map' set with both selected goes to the static only, and the light is said to
    be left; one Undo."""
    import edits
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if t['key'].startswith('Skyrim.esm')]
    stat = next(t['key'] for t in things if t['type'] == 'STAT' and not server._props_of(t['key'])['rflags'] & 0x200)
    lamp = next(t['key'] for t in things if t['type'] == 'LIGH')
    lamp_before = server._props_of(lamp)['rflags']
    got = server.ref_props_set({'keys': [stat, lamp], 'set': {'rflag': {'bit': 9, 'on': True}}})
    assert got['skipped'] == 1
    assert server.ED.get(stat)['props']['rflags'] & 0x200
    assert server.ED.get(lamp) is None or server.ED.get(lamp).get('props', {}).get('rflags', lamp_before) == lamp_before
    assert server.ED.undo[-1][0] == 'Hidden from local map on'


def test_move_to_another_cell():
    """Move to another cell (CK parity): a game placement and one placed since Save moved from the Bannered Mare to
    Breezehome as one Undo, keeping how they stand to each other; drawn in Breezehome, not the inn; saved into a temp
    folder, the game placement keeps its form ID and its override lies in Breezehome."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    cells = {c['edid']: c['id'] for c in server.cells(None)}
    inn, house = cells['WhiterunBanneredMare'], cells['WhiterunBreezehome']
    game_ref = next(t['key'] for t in server.cell(inn)['things'] if t['type'] == 'MISC' and t['key'].startswith('Skyrim.esm'))
    st = server._ref_state(game_ref)
    new = server.place({'cell': inn, 'items': [{'base': server._ref_base(game_ref)[0], 'p': [st['p'][0] + 50] + st['p'][1:]}]})['keys'][0]
    n = len(server.ED.undo)
    server.move_to_cell({'keys': [game_ref, new], 'cell': house})
    assert len(server.ED.undo) == n + 1
    a, b = server.ED.get(game_ref), server.ED.get(new)
    assert a['cell'] == house and b['cell'] == house
    assert abs((b['p'][0] - a['p'][0]) - 50) < 0.01, 'they keep how they stand to each other'
    inn_keys = {t['key'] for t in server.cell(inn)['things']}
    house_keys = {t['key'] for t in server.cell(house)['things']}
    assert game_ref not in inn_keys and new not in inn_keys
    assert game_ref in house_keys and new in house_keys
    try:
        server.move_to_cell({'keys': [game_ref], 'cell': 'Skyrim.esm:000D74'})
        raise AssertionError('moved into a world\'s persistent cell')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'Moved.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Moved.esp')])
    f = g2.from_key(game_ref)
    assert g2.forms[f][0] == g2.names.index('moved.esp')
    assert g2.key(g2.ref_cell[f]) == house, g2.key(g2.ref_cell[f])


def test_moved_across_an_outdoor_border_is_filed_where_it_stands():
    """A game placement outside moved 3,000 units east, over its grid cell's border, and one placed since Save, are
    saved into the grid cell they now stand in, not the one they came from (Black Marsh, 12 Dec 2026: 417 things stood
    more than 64 units outside their filed cell, so the game drew them with the old cell)."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    tam = g.from_key('Skyrim.esm:00003C')
    grid = g.grid(tam)
    size = g.CELL_SIZE
    ref = cell = None
    for (x, y), c in sorted(grid.items()):
        if (x + 1, y) not in grid:
            continue
        for t in g.refs(c):
            if t['type'] == 'REFR' and not t['persistent'] and t['pos'] and int(t['pos'][0] // size) == x \
                    and g.forms[t['base']][1].tag == 'STAT':
                ref, cell = t, c
                break
        if ref:
            break
    assert ref
    key = g.key(ref['ref'])
    st = server._ref_state(key)
    x, y = int(ref['pos'][0] // size), int(ref['pos'][1] // size)
    to = [(x + 1) * size + 100.0, st['p'][1]] + list(st['p'][2:])
    server.ED.apply('move', {key: dict(st, p=to)})
    new = server.place({'cell': g.key(cell), 'items': [{'base': g.key(ref['base']), 'p': to}]})['keys'][0]
    made = espwrite.Writer(g, server.ED, 'Border.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Border.esp')])
    east = g.key(grid[(x + 1, y)])
    assert g2.key(g2.ref_cell[g2.from_key(key)]) == east
    del made, new
    bi = g2.names.index('border.esp')
    mine = [t for t in g2.refs(grid[(x + 1, y)]) if t['plugin'] == bi and t['pos']
            and abs(t['pos'][0] - to[0]) < 0.5 and abs(t['pos'][1] - to[1]) < 0.5]
    assert len(mine) == 2, mine         # (the moved one and the one placed since Save, both in the east cell)

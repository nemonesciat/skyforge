"""An edit that swaps what placed things are ('base' in /api/edit's changes), many at once as one Undo: a game reference
gets an override with the new base, one put back to its own base has none, a new thing changes its base, a person
can't become a thing; saved and read back."""
import os
import struct



def test_edit_swaps_bases():
    import tempfile
    import edits
    import espwrite
    import gamedata
    import home
    import server
    from run import game
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = {}
    for f in g.forms:
        by.setdefault(g.edid(f), f)
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if t['key'].startswith('Skyrim.esm') and t.get('type') == 'STAT']
    a, b = things[0]['key'], things[1]['key']
    rock = g.key(by['RockPileL01'])
    newk = server.place({'cell': room, 'items': [{'base': g.key(by['IronSword']), 'p': [1, 2, 3, 0, 0, 0]}]})['keys'][0]
    pa = server._ref_state(a)['p']
    server.edit({'label': 'Swap', 'changes': [{'key': a, 'base': rock, 'p': [pa[0], pa[1], pa[2] + 5] + pa[3:]},
                                             {'key': newk, 'base': g.key(by['SteelSword'])}]})
    assert server.ED.undo[-1][0] == 'Swap'
    assert server.ED.get(a)['base'] == rock and server.ED.get(newk)['base'] == g.key(by['SteelSword'])
    # (drawn as the new base before Save)
    t = next(t for t in server.cell(room)['things'] if t['key'] == a)
    assert t['bkey'] == rock
    # (put back to its own base: no override of the base)
    own = server.useinfo._ref_base(server, g.from_key(a))
    server.edit({'changes': [{'key': a, 'base': g.key(own)}]})
    assert 'base' not in server.ED.get(a)
    server.edit({'changes': [{'key': a, 'base': rock}]})
    # (a thing can't become a person, nor something that doesn't stand in the world)
    for bad in (g.key(by['HousecarlWhiterun']), g.key(by['LItemWeaponSwordTown'])):
        try:
            server.edit({'changes': [{'key': b, 'base': bad}]})
            raise AssertionError('swapped into %s' % bad)
        except ValueError:
            pass
    espwrite.Writer(g, server.ED, 'Swap.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Swap.esp')])
    me = len(g2.plugins) - 1
    i, r = g2.forms[g2.from_key(a)]
    f = g2.plugins[i].fields(r)
    assert i == me and g2.to_global(i, struct.unpack('<I', f['NAME'])[0]) == g2.from_key(rock)
    assert abs(struct.unpack_from('<6f', f['DATA'])[2] - (pa[2] + 5)) < 0.01
    # Undo the swap step: the sword is iron again
    while server.ED.undo:
        server.undo_redo('undo')
    assert server.ED.get(a) is None

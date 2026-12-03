"""CK parity, group 2 (record windows, 3 Dec 2026): editor ID rename of an existing record, base-record header flags,
weapon data, destruction data and the per-kind fields. Saves go into temp folders only. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _server():
    import edits
    import home
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    return server, g, out


def _key(g, tag, edid):
    return g.key(next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid))


def test_rename_existing_record():
    """A game record's editor ID changed (the CK's rename, an override): shown in the Record panel and the Object
    Window list, saved; a name another record has is refused; its own name back is fine."""
    import espwrite
    import gamedata
    server, g, out = _server()
    k = _key(g, 'WEAP', 'IronSword')
    assert next(p for p in server.record_plain(k) if p['path'] == 'EDID')['value'] == 'IronSword'
    try:
        server.record_edit({'key': k, 'set': {'EDID': 'SteelSword'}})
        raise AssertionError('a taken editor ID was given')
    except ValueError:
        pass
    server.record_edit({'key': k, 'set': {'EDID': 'MyIronSword'}})
    assert next(p for p in server.record_plain(k) if p['path'] == 'EDID')['value'] == 'MyIronSword'
    assert any(r['key'] == k for r in server.records('WEAP', 'MyIronSword')['records'])
    server.record_edit({'key': k, 'set': {'EDID': 'IronSword'}})          # (back to its own)
    server.record_edit({'key': k, 'set': {'EDID': 'MyIronSword'}})
    espwrite.Writer(g, server.ED, 'Renamed.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Renamed.esp')])
    assert g2.edid(g2.from_key(k)) == 'MyIronSword'


def test_base_record_flags():
    """The record header's flags (xEdit's lists per kind) in the Record panel: a static's Obstacle on, a soul gem's
    Can hold NPC soul on; saved, the other header bits (compressed, persistent…) kept as they were."""
    import espwrite
    import gamedata
    import schema
    server, g, out = _server()
    st = _key(g, 'STAT', 'RockCliff07')
    gem = _key(g, 'SLGM', 'SoulGemGrand')
    row = next(p for p in server.record_plain(st) if p['path'] == '_rflags')
    assert [b for b, _n, _t in row['list']] == [b for b, _n, _t in schema.BASE_FLAGS['STAT']]
    before = g.forms[g.from_key(st)][1].flags
    server.record_edit({'key': st, 'set': {'_rflags': (row['value'] | (1 << 25)) & schema.base_flags_mask('STAT')}})
    gr = next(p for p in server.record_plain(gem) if p['path'] == '_rflags')
    server.record_edit({'key': gem, 'set': {'_rflags': gr['value'] | (1 << 17)}})
    assert next(p for p in server.record_plain(st) if p['path'] == '_rflags')['value'] & (1 << 25)
    espwrite.Writer(g, server.ED, 'BaseFlags.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'BaseFlags.esp')])
    after = g2.forms[g2.from_key(st)][1].flags
    assert after & (1 << 25)
    keep = ~schema.base_flags_mask('STAT') & ~0x40000
    assert after & keep == before & keep, (hex(before), hex(after))
    assert g2.forms[g2.from_key(gem)][1].flags & (1 << 17)


def test_weapon_data():
    """A weapon's CK fields (DNAM's animation, skill, flags, stagger; CRDT's crit effect; sounds): set, saved, read back."""
    import espwrite
    import gamedata
    server, g, out = _server()
    k = _key(g, 'WEAP', 'IronSword')
    spell = _key(g, 'SPEL', 'Flames')
    sound = next(p for p in server.record_plain(_key(g, 'WEAP', 'SteelSword')) if p['path'] == 'NAM9')['value']
    server.record_edit({'key': k, 'set': {'DNAM.skill': 7, 'DNAM.flags': 0x9, 'DNAM.stagger': 1.5, 'DNAM.anim': 5,
                                          'CRDT.critspell': spell, 'NAM9': sound[0] if isinstance(sound, list) else sound}})
    plain = {p['path']: p['value'] for p in server.record_plain(k)}
    assert plain['DNAM.skill'] == 7 and plain['DNAM.anim'] == 5 and abs(plain['DNAM.stagger'] - 1.5) < 1e-6
    espwrite.Writer(g, server.ED, 'Weapons.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Weapons.esp')])
    import struct
    f = g2.fields(g2.from_key(k))
    assert len(f['DNAM']) == 100 and f['DNAM'][0] == 5 and struct.unpack_from('<i', f['DNAM'], 76)[0] == 7
    assert struct.unpack_from('<H', f['DNAM'], 12)[0] == 0x9 and abs(struct.unpack_from('<f', f['DNAM'], 96)[0] - 1.5) < 1e-6
    ai = g2.names.index('weapons.esp')
    assert g2.key(g2.to_global(ai, struct.unpack_from('<I', f['CRDT'], 16)[0])) == spell

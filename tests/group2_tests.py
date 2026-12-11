"""CK parity, group 2 (record windows, 3 Dec 2026): editor ID rename of an existing record, base-record header flags,
weapon data, destruction data and the per-kind fields. Saves go into temp folders only. Imported by tests/run.py."""
import os
import sys
import tempfile
import time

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


def test_destruction_lay_back_and_edit():
    """Destruction data (the CK's Destructible window): every record of the 16 kinds that carry it, in the game's own
    plugins, laid back through its shown value: the same fields. Then a stage changed and one added on a game record,
    and a fresh block given to one that had none: saved, read back."""
    import struct
    import gamedata
    import schema
    import tes4
    import espwrite
    g = _game()
    kinds = [t for t in schema.SHOW if any(sp[0] == 'DEST' for sp in schema.SHOW[t])]
    n = with_dest = 0
    for name in gamedata.official_plugins(g.data_dir):
        p = tes4.PluginFile(os.path.join(g.data_dir, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in kinds or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                v = schema._dest_decode(fields, lambda x: '%08X' % x)
                got = schema.apply(rec.tag, fields, {'DEST': v}, lambda k: int(k, 16) if k else 0, lambda t: t.encode() + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid))
                n += 1
                with_dest += v is not None
        finally:
            p.close()
    assert with_dest > 100, with_dest
    print('    %d records, %d with destruction data' % (n, with_dest))
    server, g, out = _server()
    k = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'MSTT' and i == 0 and 'DEST' in g.fields(f))
    v = next(p for p in server.record_plain(k) if p['path'] == 'DEST')['value']
    v['stages'][0]['health'] = 40
    v['stages'].append({'health': 0, 'index': len(v['stages']), 'stage': 1, 'flags': 4, 'selfdamage': 0, 'explosion': '',
                        'debris': '', 'debriscount': 0, 'model': 'clutter\\test.nif'})
    server.record_edit({'key': k, 'set': {'DEST': v}})
    plain = _key(g, 'MISC', 'Bucket01')
    server.record_edit({'key': plain, 'set': {'DEST': {'health': 50, 'vats': True, 'stages': [
        {'health': 0, 'index': 0, 'stage': 0, 'flags': 4, 'selfdamage': 0, 'explosion': '', 'debris': '', 'debriscount': 0, 'model': ''}]}}})
    espwrite.Writer(g, server.ED, 'Dest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g2_paths(g, out, 'Dest.esp')])
    f2 = list(tes4.iter_subrecords(g2.plugins[g2.forms[g2.from_key(k)][0]].data(g2.forms[g2.from_key(k)][1])))
    back = schema._dest_decode(f2, g2.key)
    assert back['stages'][0]['health'] == 40 and len(back['stages']) == len(v['stages']) and back['stages'][-1]['flags'] == 4
    fb = g2.fields(g2.from_key(plain))
    assert struct.unpack_from('<iBB', fb['DEST'], 0) == (50, 1, 1)


def g2_paths(g, out, name):
    class P:
        def __init__(self, path):
            self.path = path
    return [x for x in g.plugins] + [P(os.path.join(out, name))]


def test_per_kind_fields():
    """The per-kind gaps filled: a book's flags and inventory art, ammo's short name and flags, a container's weight
    and close sound, a door's flags and random teleport destination, a light's near clip and lens flare field, a tree's
    trunk values, furniture's active markers: set, saved, read back."""
    import struct
    import espwrite
    import gamedata
    server, g, out = _server()
    book, ammo = _key(g, 'BOOK', 'SkillBlock1'), _key(g, 'AMMO', 'IronArrow')
    cont = g.key(next(f for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'CONT' and len(g.fields(f).get('DATA', b'')) == 5))
    first = lambda tag, need: g.key(next(f for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == tag and need(g.fields(f))))
    door = first('DOOR', lambda f: 'FNAM' in f)
    lamp = first('LIGH', lambda f: len(f.get('DATA', b'')) >= 48)
    tree = first('TREE', lambda f: 'CNAM' in f)
    stat, cell = _key(g, 'STAT', 'RockCliff07'), _key(g, 'CELL', 'WhiterunBreezehome')
    snd = g.key(next(f for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'SNDR'))
    server.record_edit({'key': book, 'set': {'DATA.flags': 3, 'INAM': stat}})
    server.record_edit({'key': ammo, 'set': {'ONAM': 'Iron', 'DATA.flags': 1}})
    server.record_edit({'key': cont, 'set': {'DATA.weight': 12.5, 'QNAM': snd}})
    server.record_edit({'key': door, 'set': {'FNAM.flags': 0x22, 'TNAM': [cell]}})
    server.record_edit({'key': lamp, 'set': {'DATA.nearclip': 8.0}})
    server.record_edit({'key': tree, 'set': {'CNAM.trunkflex': 0.75}})
    espwrite.Writer(g, server.ED, 'Kinds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Kinds.esp')])
    F = lambda k: g2.fields(g2.from_key(k))
    assert F(book)['DATA'][0] == 3 and 'INAM' in F(book)
    assert F(ammo)['ONAM'].rstrip(b'\0') == b'Iron' and struct.unpack_from('<I', F(ammo)['DATA'], 4)[0] & 1
    assert abs(struct.unpack_from('<f', F(cont)['DATA'], 1)[0] - 12.5) < 1e-6 and 'QNAM' in F(cont)
    assert F(door)['FNAM'][0] == 0x22 and 'TNAM' in F(door)
    assert abs(struct.unpack_from('<f', F(lamp)['DATA'], 24)[0] - 8.0) < 1e-6
    assert abs(struct.unpack_from('<f', F(tree)['CNAM'], 0)[0] - 0.75) < 1e-6


def test_more_kinds_lay_back():
    """Magic effects, projectiles, explosions, hazards, characters and furniture (markers) with their new CK fields: every record of these
    in the game's own plugins laid back through its shown fields gives the same fields."""
    import struct
    import gamedata
    import schema
    import tes4
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fields_tests import _back
    g = _game()
    seen = {}
    for name in gamedata.official_plugins(g.data_dir):
        p = tes4.PluginFile(os.path.join(g.data_dir, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in ('MGEF', 'PROJ', 'EXPL', 'HAZD', 'NPC_', 'FURN', 'LVLN', 'MESG', 'INFO', 'QUST', 'RACE', 'SPEL', 'SCRL', 'WATR', 'TXST') or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: _back(x) for x in shown if x['kind'] not in ('rflags',)},
                                   lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid),
                                       [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    print('    ' + ', '.join('%d %s' % (n, t) for t, n in sorted(seen.items())))


def test_book_teaches_spell():
    """A spell tome shows what it teaches as a spell (the bytes a skill book keeps its skill in); a skill book shows
    the skill. The spell changed, saved, read back."""
    import struct
    import espwrite
    import gamedata
    server, g, out = _server()
    tome = next(g.key(f) for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'BOOK'
                and g.fields(f)['DATA'][0] & 4)
    skill = _key(g, 'BOOK', 'SkillBlock1')
    paths = lambda k: {p['path'] for p in server.record_plain(k)}
    assert 'DATA.spell' in paths(tome) and 'DATA.skill' not in paths(tome)
    assert 'DATA.skill' in paths(skill) and 'DATA.spell' not in paths(skill)
    spell = _key(g, 'SPEL', 'Flames')
    server.record_edit({'key': tome, 'set': {'DATA.spell': spell}})
    espwrite.Writer(g, server.ED, 'Tome.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Tome.esp')])
    ai = g2.names.index('tome.esp')
    assert g2.key(g2.to_global(ai, struct.unpack_from('<I', g2.fields(g2.from_key(tome))['DATA'], 4)[0])) == spell


def test_review_fixes():
    """What the independent review of 3 Dec 2026 found, fixed: a misc item made destructible, saved, then opened again
    from the saved plugin (its DEST fields had no form ID map, so reading it back failed); a place deleted after a
    game thing was moved into it, then saved (it crashed); a new record's name checked like a rename; a game
    setting's editor ID kept."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    misc = _key(g, 'MISC', 'Bucket01')
    server.record_edit({'key': misc, 'set': {'DEST': {'health': 10, 'vats': False, 'stages': [
        {'health': 0, 'index': 0, 'stage': 1, 'flags': 4, 'selfdamage': 0, 'explosion': '', 'debris': '', 'debriscount': 0, 'model': ''}]}}})
    lamp = next(g.key(f) for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'LIGH')
    door = next(g.key(f) for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'DOOR')
    cell = _key(g, 'CELL', 'WhiterunBreezehome')
    server.record_edit({'key': door, 'set': {'TNAM': [cell]}})
    espwrite.Writer(g, server.ED, 'Review.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Review.esp')])
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'Review.esp'
    assert next(p for p in server.record_plain(misc) if p['path'] == 'DEST')['value']['health'] == 10
    assert next(p for p in server.record_plain(door) if p['path'] == 'TNAM')['value']
    # (a place deleted with a game thing moved into it)
    server, g, out = _server()
    inn = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBanneredMare')
    chair = next(t['key'] for t in server.cell(inn)['things'] if t['key'].startswith('Skyrim.esm') and t['type'] == 'MISC')
    place = server.new_place({'name': 'Review Room', 'like': inn})
    pk = next(k for k in server.ED.places)
    server.move_to_cell({'keys': [chair], 'cell': pk})
    server.delete_place({'id': pk})
    assert (server.ED.get(chair) or {}).get('cell') is None, server.ED.get(chair)
    espwrite.Writer(g, server.ED, 'Review2.esp', out).write()
    # (names)
    for bad in ('Foo Bar', 'SteelSword'):
        try:
            server.record_new({'from': _key(g, 'WEAP', 'IronSword'), 'set': {'EDID': bad}})
            raise AssertionError('a new record called %r was made' % bad)
        except ValueError:
            pass
    gm = next(g.key(f) for f in sorted(g.forms) if g.forms[f][1].tag == 'GMST')
    assert 'EDID' not in {p['path'] for p in server.record_plain(gm)}
    try:
        server.record_edit({'key': gm, 'set': {'EDID': 'fMyThing'}})
        raise AssertionError('a game setting was renamed')
    except ValueError:
        pass


def test_scatter_feet_without_bounds():
    """A grass record with empty bounds (FieldGrass02: OBND all zeros, like 10 of the game's 33 GRAS) gets its size
    from its mesh, so Full radius spaces every stroke alike (a tester, 3 Dec 2026: one patch thick, the next thin)."""
    server, g, out = _server()
    fg2, fg1, fl = _key(g, 'GRAS', 'FieldGrass02'), _key(g, 'GRAS', 'FieldGrass01'), _key(g, 'TREE', 'TreeFloraMountainFlower01Purple')
    feet = server.scatter_feet([fg2, fg1, fl])
    assert feet[fg2] and 15 < feet[fg2] < 200, feet
    assert feet[fg1] == round(0.4 * 77, 1), feet            # (its own OBND, as before)
    assert feet[fl] == round(0.4 * 114, 1), feet


def test_forget_thrown_away_copies():
    """Thrown-away unsaved work can be taken off the start card's list (a tester, 3 Dec 2026: "is there no way to clear
    these"): one, or all; the files stay in backups, renamed '-forgotten', never deleted."""
    import edits
    import home
    import server
    import time
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-forget-')
    keep = (home.BACKUPS, server.RECOVERY, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server._recovery_waiting[0])
    try:
        home.BACKUPS = os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD, server.ACTIVE, server.NEW_NAME = g, None, 'Mine.esp'
        chair = g.key(next(f for f in g.forms if g.edid(f) == 'CommonChair01'))
        for i in range(3):
            server.ED = edits.Edits()
            server.ED.apply('x', {'%' + chair: {'FULL': 'Chair %d' % i}})
            server.keep_recovery()
            server._recovery_waiting[0] = True
            server.ED = edits.Edits()
            server.recovery_take({'id': 'recovery.json', 'keep': False})
            time.sleep(1.1)                          # (names carry the second)
        thrown = [r for r in server.recoveries() if r['thrown']]
        assert len(thrown) == 3, server.recoveries()
        got = server.recovery_take({'id': thrown[0]['id'], 'forget': True})
        assert len([r for r in got['recoveries'] if r['thrown']]) == 2
        got = server.recovery_take({'id': '*', 'forget': True})
        assert not [r for r in got['recoveries'] if r['thrown']]
        names = os.listdir(home.BACKUPS)
        assert len([n for n in names if n.endswith('-forgotten.json')]) == 3, names
    finally:
        home.BACKUPS, server.RECOVERY, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server._recovery_waiting[0] = keep


def test_find_text_and_dialogue_library():
    """Find Text and the Dialogue library (CK parity; a tester's idea, 3 Dec 2026): every text the load order shows,
    searched as typed; lines by who says them (by name, or with their voice type too), by voice type and quest; each
    line's voice file exported; unsaved text found in place of the game's, new records' text found."""
    import edits
    import server
    import textserve
    g = _game()
    keep = (server.GD, server.ED, server.ACTIVE, server.NEW_NAME)
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Find.esp'
        textserve._index['gd'] = None
        textserve.ensure()
        for _ in range(600):
            if textserve._index['state'] == 'ready':
                break
            time.sleep(0.1)
        got = textserve.find_text({'q': "I'm hungry", 'dialogue': '1'})
        assert got['total'] >= 2 and all("i'm hungry" in r['text'].lower() for r in got['rows']), got
        assert all(r['type'] == 'INFO' and r['field'] == 'NAM1' for r in got['rows'])
        assert any(r['vts'] for r in got['rows']) and all('questname' in r for r in got['rows'])
        everything = textserve.find_text({'q': 'Bleak Falls'})
        assert {'CELL', 'LCTN'} & {r['type'] for r in everything['rows']}, {r['type'] for r in everything['rows']}
        assert textserve.find_text({'q': 'bleak + falls'})['total'] >= everything['total']
        lydia = _key(g, 'NPC_', 'HousecarlWhiterun')
        own = textserve.find_text({'dialogue': '1', 'speaker': lydia})
        also = textserve.find_text({'dialogue': '1', 'speaker': lydia, 'also': '1', 'q': 'my thane'})
        assert own['total'] >= 1 and also['total'] > 0 and also['speaker_vt'].lower() == 'femaleeventoned', (own['total'], also)
        player = textserve.find_text({'dialogue': '1', 'player': '1', 'q': 'follow me'})
        assert player['total'] >= 3 and {r['type'] for r in player['rows']} <= {'DIAL', 'INFO'} and all(r['field'] in ('FULL', 'RNAM') for r in player['rows']), player
        by_vt = textserve.find_text({'dialogue': '1', 'vt': 'FemaleEvenToned', 'q': 'my thane'})

        assert by_vt['total'] >= also['total'] - 2
        table, tname = textserve.export_dialogue({'speaker': lydia, 'also': '1', 'vt': 'FemaleEvenToned', 'q': 'my thane'})
        rows = table.decode('utf-8-sig').strip().split(chr(13) + chr(10))
        assert rows[0].startswith('Voice type') and len(rows) - 1 >= also['total'] and tname.endswith('.txt'), (len(rows), tname)
        assert all(r.split(chr(9))[1].lower().endswith('.fuz') for r in rows[1:]), rows[1]
        line = got['rows'][0]
        data, name = textserve.voice_export({'info': line['key'], 'n': line['n'] or 1, 'vt': line['vts'][0]})
        assert len(data) > 1000 and name.endswith(('.fuz', '.xwm', '.wav')), name
        # many at once (a tester, 8 Dec 2026): ticked lines, then every line found, as one zip in the game's folders
        import io
        import zipfile
        picked = [r for r in got['rows'] if r['vts']][:3]
        zdata, zname, nf, _miss = textserve.voice_export_many(
            {'lines': [{'info': r['key'], 'n': r['n'] or 1, 'vt': r['vts'][0]} for r in picked]})
        z = zipfile.ZipFile(io.BytesIO(zdata))
        assert nf == len(z.namelist()) >= len(picked) and zname.endswith('.zip'), z.namelist()
        assert all(p.lower().startswith('sound/voice/') and p.lower().endswith(('.fuz', '.xwm', '.wav')) for p in z.namelist())
        assert z.read(z.namelist()[0])[:4] in (b'FUZE', b'RIFF'), z.namelist()[0]
        fdata, _n, fall, _m = textserve.voice_export_many({'find': {'q': 'my thane', 'speaker': lydia, 'also': '1'},
                                                           'vt': 'FemaleEvenToned'})
        names = zipfile.ZipFile(io.BytesIO(fdata)).namelist()
        assert fall >= also['total'] - 2 and all('/femaleeventoned/' in p.lower() for p in names), (fall, names[:3])
        try:
            textserve.voice_export_many({'lines': []})
            raise AssertionError('nothing ticked was taken')
        except ValueError:
            pass
        # unsaved: a changed name is found as it is now, not as it was; a new record's name is found
        sword = _key(g, 'WEAP', 'IronSword')
        server.record_edit({'key': sword, 'set': {'FULL': 'Blade of Skyforge Testing'}})
        assert textserve.find_text({'q': 'blade of skyforge testing'})['total'] == 1
        assert not [r for r in textserve.find_text({'q': 'iron sword', 'kinds': 'WEAP'})['rows'] if r['key'] == sword]
        k = server.record_new({'from': sword, 'set': {'EDID': 'SkyforgeFindNew', 'FULL': 'Unheard-of Hammer'}})['key']
        hit = textserve.find_text({'q': 'unheard-of hammer'})
        assert hit['total'] == 1 and hit['rows'][0]['key'] == k and hit['rows'][0]['new'], hit
    finally:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = keep


def test_furniture_markers_edit_and_save():
    """The Furniture window's markers (CK parity): a chair's marker entered from the side too, a keyword given, a
    second marker added; saved and read back from the plugin."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    chair = _key(g, 'FURN', 'CommonChair01')
    m = next(p for p in server.record_plain(chair) if p['path'] == 'FNPR')
    assert m['kind'] == 'furnmarkers' and m['value'], m
    rows = m['value']
    rows[0]['points'] |= 4
    kw = _key(g, 'KYWD', 'FurnitureSpecial') if any(g.edid(f) == 'FurnitureSpecial' for f in g.forms) else next(
        g.key(f) for f in sorted(g.forms) if g.forms[f][1].tag == 'KYWD' and (g.edid(f) or '').startswith('Furniture'))
    rows[0]['keyword'] = kw
    rows.append({'type': 4, 'points': 1, 'disabled': 2, 'keyword': ''})
    server.record_edit({'key': chair, 'set': {'FNPR': rows}})
    espwrite.Writer(g, server.ED, 'Markers.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Markers.esp')])
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'Markers.esp'
    back = next(p for p in server.record_plain(chair) if p['path'] == 'FNPR')['value']
    assert len(back) == len(rows) and back[0]['points'] & 4 and back[-1]['type'] == 4 and back[-1]['disabled'] == 2, back
    assert (back[0]['keyword'][0] if isinstance(back[0]['keyword'], list) else back[0]['keyword']) == kw, back[0]


def test_magic_effect_sounds_edit_and_save():
    """A magic effect's sounds (CK parity): one changed, one added; saved and read back."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    fx = _key(g, 'MGEF', 'FireDamageFFAimed')
    m = next(p for p in server.record_plain(fx) if p['path'] == 'SNDD')
    assert m['kind'] == 'mgefsounds' and m['value'] and {r['type'] for r in m['value']} <= {0, 1, 2, 3, 4, 5}, m
    snd = next(g.key(f) for f in sorted(g.forms) if g.forms[f][1].tag == 'SNDR')
    rows = [dict(r, sound=r['sound'][0] if isinstance(r['sound'], list) else r['sound']) for r in m['value']]
    rows.append({'type': 5, 'sound': snd})
    server.record_edit({'key': fx, 'set': {'SNDD': rows}})
    espwrite.Writer(g, server.ED, 'Sounds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Sounds.esp')])
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'Sounds.esp'
    back = next(p for p in server.record_plain(fx) if p['path'] == 'SNDD')['value']
    assert len(back) == len(rows) and back[-1]['type'] == 5, back
    assert (back[-1]['sound'][0] if isinstance(back[-1]['sound'], list) else back[-1]['sound']) == snd, back[-1]


def test_quest_event_topics():
    """The quest window's event topic tabs (CK parity): DialogueGeneric's Misc (Hello, Goodbye…), Combat (Attack…),
    Detection; named by the topic's code, not DATA's number (old topics carry numbers 6 below xEdit's)."""
    import views
    server, g, out = _server()
    got = views.quest_event_topics(_key(g, 'QUST', 'DialogueGeneric'))
    tabs = {t['tab']: {x['kind'] for x in t['topics']} for t in got['tabs']}
    assert {'Hello', 'Goodbye'} <= tabs.get('Misc', set()), tabs
    assert {'Attack', 'Power attack', 'Death'} <= tabs.get('Combat', set()), tabs
    assert 'Normal to alert' in tabs.get('Detection', set()), tabs
    assert not any(k.isupper() and len(k) == 4 for ks in tabs.values() for k in ks), tabs     # (no bare codes)


def test_default_objects_merged_and_saved():
    """The Default Objects (CK parity): every file's slots merged in load order (the DLC and Creation Club overrides
    are zeroed but for their own slots), one changed, saved, read back: the plugin's value wins, the rest stay."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    k = 'Skyrim.esm:000031'
    rows = {p['code']: p for p in server.record_plain(k) if p.get('code')}
    assert len(rows) >= 300 and rows['GOLD']['name'] == 'Gold', len(rows)
    assert {p['from'] for p in rows.values()} >= {'Skyrim.esm'}
    gold = rows['GOLD']['value']
    server.record_edit({'key': k, 'set': {'DNAM.LKPK': gold}})
    espwrite.Writer(g, server.ED, 'Defaults.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Defaults.esp')])
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'Defaults.esp'
    back = {p['code']: p for p in server.record_plain(k) if p.get('code')}
    assert back['LKPK']['value'] == gold and back['LKPK']['from'] == 'Defaults.esp', back['LKPK']
    assert len(back) == len(rows) and back['GOLD']['value'] == gold and back['SKLK']['value'] == rows['SKLK']['value']


def test_navmesh_check():
    """Check navmesh (CK parity): the game's Brinehammer01 has islands and a one-way neighbour; a navmesh made broken
    on purpose (a flat triangle, a door triangle with no door, a link index past the links) is caught too."""
    import copy
    import navmesh
    server, g, out = _server()
    cell = _key(g, 'CELL', 'Brinehammer01')
    got = server.navmesh_check(cell)
    kinds = {p['kind'] for p in got['problems']}
    assert got['navmeshes'] and {'island', 'oneway'} <= kinds and all(p['at'] for p in got['problems']), got['problems']
    _k, _p, nm = server._nav_decoded(cell)[0]
    nm = copy.deepcopy(nm)
    t = nm['tris'][0]
    t[1] = t[0]                                              # (a corner twice: no area)
    nm['doors'].append([1, 0xE48B73F3, 0])                  # (a door triangle naming no door)
    nm['tris'][2][6] |= navmesh.TRI_EDGE_LINK[0]
    nm['tris'][2][3] = len(nm['links']) + 5                 # (a link index past the links)
    server.ED.nav['~' + cell] = {'nvnm': nm, 'doors': []}
    try:
        kinds = {p['kind'] for p in server.navmesh_check(cell)['problems']}
        assert {'flat', 'door', 'link'} <= kinds, kinds
    finally:
        server.ED.nav.pop('~' + cell, None)


def test_duplicate_place():
    """Cell View › Duplicate (CK parity): Breezehome copied into a new interior: its look, its things (without the
    upgrade-only and script-enabled ones, as New house), people left out unless asked; saved and read back."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    home = _key(g, 'CELL', 'WhiterunBreezehome')
    got = server.duplicate_place({'id': home, 'name': 'Breezehome Copy'})
    key = got['key']
    assert got['placed'] > 300 and server.ED.places[key]['like'] == home, got
    things = [s for s in server.ED.new.values() if s.get('cell') == key]
    assert len(things) == got['placed']
    # (a second copy, of the copy)
    again = server.duplicate_place({'id': key})
    assert again['placed'] == got['placed'], (again['placed'], got['placed'])
    try:
        server.duplicate_place({'id': next(g.key(c) for c in g.ext_cells)})
        raise AssertionError('an outside cell was duplicated')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'Dup.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Dup.esp')])
    mine = [f for f in g2.forms if f >> 24 == len(g2.plugins) - 1 and g2.forms[f][1].tag == 'CELL']
    assert len(mine) == 2, len(mine)
    assert all(len(g2.refs(c)) >= got['placed'] for c in mine)


def test_take_out_of_plugin():
    """Take out of the plugin (the CK's Ignore): a saved override taken out of the file, the rest kept, the old file in
    backups; a cell can't be taken out on its own."""
    import clean
    import edits
    import espwrite
    import gamedata
    import tes4
    server, g, out = _server()
    sword, bucket = _key(g, 'WEAP', 'IronSword'), _key(g, 'MISC', 'Bucket01')
    server.record_edit({'key': sword, 'set': {'FULL': 'Taken Out Sword'}})
    server.record_edit({'key': bucket, 'set': {'FULL': 'Kept Bucket'}})
    room = server.new_place({'name': 'Take Out Room', 'like': _key(g, 'CELL', 'WhiterunBreezehome')})
    room_key = room.get('key') or next(k for k in server.ED.places)
    server.place({'cell': room_key, 'items': [{'base': bucket, 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}]})
    espwrite.Writer(g, server.ED, 'TakeOut.esp', out).write()
    path = os.path.join(out, 'TakeOut.esp')
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    i = len(g2.plugins) - 1
    backups = os.path.join(out, 'backups')
    got = clean.take_out(g2, i, path, backups, [g2.from_key(sword)], release=lambda: g2.plugins[i].close())
    assert got['removed'] == [g2.from_key(sword)] and os.path.isfile(got['backup'])
    p = tes4.PluginFile(path)
    try:
        tags = {(r.tag, r.formid & 0xFFFFFF) for r, _g in p.walk()}
    finally:
        p.close()
    assert ('WEAP', g.from_key(sword) & 0xFFFFFF) not in tags and ('MISC', g.from_key(bucket) & 0xFFFFFF) in tags, tags
    pf = tes4.PluginFile(path)
    try:
        cells = [r.formid for r, _g in pf.walk() if r.tag == 'CELL']
    finally:
        pf.close()
    assert cells
    # (testers, 6 Dec 2026: cells and topics had no way out of the plugin. A cell now goes with what's in it)
    pf = tes4.PluginFile(path)
    try:
        refs = [r.formid for r, _g in pf.walk() if r.tag == 'REFR']
    finally:
        pf.close()
    assert refs, 'the bucket placed in the room was saved'
    g3 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    got = clean.take_out(g3, len(g3.plugins) - 1, path, backups, [g3.to_global(len(g3.plugins) - 1, cells[0])],
                         release=lambda: g3.plugins[-1].close())
    assert len(got['removed']) == 1
    pf = tes4.PluginFile(path)
    try:
        left = [(r.tag, r.formid) for r, _g in pf.walk()]
    finally:
        pf.close()
    assert not any(t == 'CELL' and f == cells[0] for t, f in left) and not any(f in refs for _t, f in left), left
    assert ('MISC', g.from_key(bucket) & 0xFFFFFF) in {(t, f & 0xFFFFFF) for t, f in left}, 'the rest kept'
    g4 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])     # (the file still reads)
    for p in g4.plugins:
        p.close()


def test_world_properties():
    """World properties (CK parity, the World Spaces window): every WRLD in the load order lays back byte for byte;
    Tamriel given another climate, a flag, map camera, an HD LOD texture and a new name, Whiterun's world told not
    to take its parent's climate: saved (only the worlds, no cells) and read back; a world of one's own too."""
    import struct
    import edits
    import espwrite
    import gamedata
    import tes4
    import worldprops
    server, g, out = _server()
    n = 0
    for w in g.worlds():
        for i, rec in g.versions.get(w) or [g.forms[w]]:
            fields = list(tes4.iter_subrecords(g.plugins[i].data(rec)))
            d = worldprops.decode(fields, lambda v: v or None)
            back = worldprops.apply(fields, {k: v for k, v in d.items()}, lambda k: k or 0)
            assert back == fields, (g.edid(w), [t for t, _b in fields], [t for t, _b in back])
            n += 1
    assert n >= 45, n
    tam = _key(g, 'WRLD', 'Tamriel')
    wr = _key(g, 'WRLD', 'WhiterunWorld')
    v = server.world_props(tam)
    assert v['props']['climate'] and v['props']['small_world'] is False and wr in v['children'], v['props']
    other = _key(g, 'CLMT', 'SovngardeClimate')
    server.world_props_set({'id': tam, 'props': {'climate': other, 'no_grass': True, 'cam_max': 123456.0,
                                                 'lod_diffuse': 'Terrain/Tamriel/Test.dds'}, 'name': 'Tamriel Test'})
    assert server.world_props(tam)['props']['climate'] == other
    # (a value set back to the game's is no change)
    before = len(server.ED.undo)
    server.world_props_set({'id': tam, 'props': {'no_grass': True}})
    assert len(server.ED.undo) == before
    w0 = server.world_props(wr)['props']
    assert w0['parent'] == tam and w0['use_climate'], w0
    server.world_props_set({'id': wr, 'props': {'use_climate': False}})
    rows = [r for gr in server.changes_list()['groups'] for r in gr['rows'] if r['go'].get('kind') == 'world']
    assert {r['key'] for r in rows} == {'@' + tam, '@' + wr}, rows
    try:
        server.world_props_set({'id': wr, 'props': {'parent': wr}})
        assert False, 'its own parent'
    except ValueError:
        pass
    # a world of one's own
    own = server.new_world({'name': 'Prop Land', 'size': 2, 'height': 0})['key']
    server.world_props_set({'id': own, 'props': {'climate': other, 'map_w': 512, 'no_fast_travel': True}})
    assert server.world_props(own)['props']['map_w'] == 512
    espwrite.Writer(g, server.ED, 'WorldProps.esp', out).write()
    path = os.path.join(out, 'WorldProps.esp')
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    ed2 = edits.Edits()
    t2 = worldprops.current(g2, ed2, tam)
    assert t2['climate'] == other and t2['no_grass'] and t2['cam_max'] == 123456.0, t2
    assert t2['lod_diffuse'] == 'Terrain/Tamriel/Test.dds' and g2.name(g2.from_key(tam)) == 'Tamriel Test'
    assert t2['nw_x'] == worldprops.current(g, edits.Edits(), tam)['nw_x']      # (the rest as it was)
    assert worldprops.current(g2, ed2, wr)['use_climate'] is False
    mine = [w for w in g2.worlds() if g2.edid(w) == 'PropLand']
    assert mine, 'own world saved'
    p3 = worldprops.current(g2, ed2, g2.key(mine[0]))
    assert p3['climate'] == other and p3['map_w'] == 512 and p3['no_fast_travel'] and p3['small_world'], p3
    # (Tamriel's override carries no cell of its own: only the edited worlds and the own world's cells)
    pf = g2.plugins[-1]
    tam_cells = [c for c, w in g2.ext_cells.items() if g2.forms[c][0] == len(g2.plugins) - 1 and w == g2.from_key(tam)]
    assert not tam_cells, len(tam_cells)


def test_message_buttons():
    """A message's buttons (ITXT, each with its conditions): one renamed, two swapped (their conditions go with
    them), one added; saved, read back in that order."""
    import espwrite
    import gamedata
    server, g, out = _server()
    msg = None
    for f in sorted(g.forms):
        if g.forms[f][0] == 0 and g.forms[f][1].tag == 'MESG':
            b = next((p for p in server.record_plain(g.key(f)) if p['kind'] == 'buttons'), None)
            if b and len(b['value']) >= 2 and any(x['conds'] for x in b['value']):
                msg, rows = g.key(f), b['value']
                break
    assert msg, 'no message with buttons and conditions'
    want = [dict(x) for x in rows]
    want[0]['text'] = 'Skyforge button'
    want[0], want[1] = want[1], want[0]
    want.append({'text': 'One more', 'conds': []})
    server.record_edit({'key': msg, 'set': {'ITXT': want}})
    espwrite.Writer(g, server.ED, 'Buttons.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Buttons.esp')])
    try:
        server.GD = g2
        import edits
        server.ED = edits.Edits()
        got = next(p for p in server.record_plain(msg) if p['kind'] == 'buttons')['value']
        assert [x['text'] for x in got] == [x['text'] for x in want], [x['text'] for x in got]
        assert [len(x['conds']) for x in got] == [len(x['conds']) for x in want]
        assert [c['fn'] for c in got[1]['conds']] == [c['fn'] for c in rows[0]['conds']]
    finally:
        for p in g2.plugins:
            p.close()


def test_magic_effect_counter_effects():
    """Counter effects (ESCE after DATA, their count in DATA's u16 at 20): two added to a game effect, saved, read
    back in order with the count; taken away again leaves none and a count of 0."""
    import struct
    import espwrite
    import gamedata
    import schema
    server, g, out = _server()
    fx = _key(g, 'MGEF', 'FireDamageFFAimed')
    a, b = _key(g, 'MGEF', 'FrostDamageFFAimed'), _key(g, 'MGEF', 'ShockDamageFFAimed')
    server.record_edit({'key': fx, 'set': {'ESCE': [a, b]}})
    espwrite.Writer(g, server.ED, 'Counter.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Counter.esp')])
    try:
        f = g2.from_key(fx)
        i, rec = g2.forms[f]
        fs = list(__import__('tes4').iter_subrecords(g2.plugins[i].data(rec)))
        tags = [t for t, _b in fs]
        assert tags[tags.index('DATA') + 1] == 'ESCE', tags
        got = [g2.key(g2.to_global(i, struct.unpack('<I', x)[0])) for t, x in fs if t == 'ESCE']
        assert got == [a, b], got
        assert struct.unpack_from('<H', dict(fs)['DATA'], 20)[0] == 2
        back = schema.apply('MGEF', fs, {'ESCE': []}, lambda k: 0, lambda t: b'')
        assert 'ESCE' not in [t for t, _b in back] and struct.unpack_from('<H', dict(back)['DATA'], 20)[0] == 0
    finally:
        for p in g2.plugins:
            p.close()


def test_response_idles_and_reset_hours():
    """A response's speaker / listener idles (SNAM, LNAM after a line) and its reset time (ENAM u16 at 2, hours x
    2730): set, saved, read back; a line's idle taken away again."""
    import struct
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    info = 'Skyrim.esm:013123'
    wave = _key(g, 'IDLE', 'IdleWave')
    lines = next(p for p in server.record_plain(info) if p['kind'] == 'responses')['value']
    lines[0]['speaker'] = [wave, '']
    lines[0]['listener'] = [wave, '']
    server.record_edit({'key': info, 'set': {'TRDT': lines, 'ENAM.hours': 2}})
    espwrite.Writer(g, server.ED, 'Idles.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Idles.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        plain = {p['path']: p for p in server.record_plain(info)}
        ln = plain['TRDT']['value'][0]
        assert ln['speaker'][0] == wave and ln['listener'][0] == wave, ln
        assert abs(plain['ENAM.hours']['value'] - 2) < 1e-3
        assert struct.unpack_from('<H', g2.fields(g2.from_key(info))['ENAM'], 2)[0] == 5460
        ln['speaker'] = ''
        server.record_edit({'key': info, 'set': {'TRDT': [ln] + plain['TRDT']['value'][1:]}})
        assert next(p for p in server.record_plain(info) if p['kind'] == 'responses')['value'][0]['speaker'] == ''
    finally:
        for p in g2.plugins:
            p.close()


def test_reference_emittance_multibound_attach():
    """A placed thing's Emittance (a region or light), Multibound and Attach ref (placed things): set, saved, read
    back from the plugin; a light as multibound is refused."""
    import struct
    import espwrite
    import gamedata
    server, g, out = _server()
    cell = g.from_key(_key(g, 'CELL', 'WhiterunBreezehome'))
    refs = [r for r in g.refs(cell) if g.forms.get(r['base'], (0, None))[1] is not None and g.forms[r['base']][1].tag == 'STAT']
    a, b, c = (g.key(r['ref']) for r in refs[:3])
    lamp = next(g.key(f) for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'LIGH')
    server.ref_props_set({'keys': [a], 'set': {'emittance': lamp}})
    server.ref_props_set({'keys': [a], 'set': {'multibound': b}})
    server.ref_props_set({'keys': [a], 'set': {'attach': c}})
    try:
        server.ref_props_set({'keys': [a], 'set': {'emittance': b}})
        raise AssertionError('a placed thing was taken as emittance')
    except ValueError:
        pass
    p = server.ref_props(a)['props']
    assert (p['emittance'], p['multibound'], p['attach']) == (lamp, b, c), p
    espwrite.Writer(g, server.ED, 'RefLinks.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'RefLinks.esp')])
    try:
        f = g2.from_key(a)
        i = g2.names.index('reflinks.esp')
        fs = dict(g2.fields(f))
        glob = lambda t: g2.key(g2.to_global(i, struct.unpack('<I', fs[t])[0]))
        assert (glob('XEMI'), glob('XMBR'), glob('XATR')) == (lamp, b, c)
    finally:
        for x in g2.plugins:
            x.close()


def test_alternate_textures_lay_back():
    """Alternate textures (MODS, MO2S…: shape name, texture set, index) on every kind that shows a model: every record
    of the game's own plugins laid back through them gives the same fields; one added, changed and taken away."""
    import struct
    import gamedata
    import schema
    import tes4
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fields_tests import _back
    g = _game()
    kinds = {t: [sp[0] for sp in specs if len(sp) > 2 and sp[2] == 'alttex'] for t, specs in schema.SHOW.items()}
    kinds = {t: v for t, v in kinds.items() if v}
    seen, rows = {}, 0
    for name in gamedata.official_plugins(g.data_dir):
        p = tes4.PluginFile(os.path.join(g.data_dir, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in kinds or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                if not any(t in kinds[rec.tag] for t, _b in fields):
                    continue
                shown = [x for x in schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, lambda t, b: tes4.zstr(b))
                         if x['kind'] == 'alttex']
                got = schema.apply(rec.tag, fields, {x['path']: _back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid))
                rows += sum(len(x['value']) for x in shown)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert rows > 1000 and seen.get('STAT') and seen.get('ARMA'), (rows, seen)
    print('    %d alternate textures on ' % rows + ', '.join('%d %s' % (n, t) for t, n in sorted(seen.items())))
    f = [('EDID', b'A\0'), ('OBND', bytes(12)), ('MODL', b'a.nif\0'), ('MODT', b'\0' * 12), ('DNAM', bytes(8))]
    f2 = schema.apply('STAT', f, {'MODS': [{'shape': 'Body', 'set': '00012345', 'index': 2}]}, lambda k: int(k, 16), str.encode)
    assert [t for t, _b in f2] == ['EDID', 'OBND', 'MODL', 'MODT', 'MODS', 'DNAM'], f2
    assert dict(f2)['MODS'] == struct.pack('<II', 1, 4) + b'Body' + struct.pack('<Ii', 0x12345, 2)
    f3 = schema.apply('STAT', f2, {'MODS': []}, lambda k: int(k, 16), str.encode)
    assert f3 == f, f3


def test_reference_patrol_data():
    """A placed thing's Patrol data (XPRD idle time, XPPA, INAM idle, PDTO topics): set on a static, saved, read back;
    taken off again; a room marker refused."""
    import edits
    import espwrite
    import gamedata
    server, g, out = _server()
    cell = g.from_key(_key(g, 'CELL', 'WhiterunBreezehome'))
    stat = next(g.key(r['ref']) for r in g.refs(cell) if g.forms.get(r['base'], (0, None))[1] is not None and g.forms[r['base']][1].tag == 'STAT')
    wave = _key(g, 'IDLE', 'IdleWave')
    topic = next(g.key(f) for f in sorted(g.forms) if g.forms[f][0] == 0 and g.forms[f][1].tag == 'DIAL')
    server.ref_props_set({'keys': [stat], 'set': {'patrol': {'time': 12.5, 'idle': wave, 'topics': [{'type': 0, 'topic': topic}]}}})
    pt = server.ref_props(stat)['props']['patrol']
    assert pt['time'] == 12.5 and pt['idle'] == wave and pt['topics'][0]['topic'] == topic, pt
    espwrite.Writer(g, server.ED, 'Patrol.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Patrol.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        pt = server.ref_props(stat)['props']['patrol']
        assert abs(pt['time'] - 12.5) < 1e-6 and pt['idle'] == wave and [x['topic'] for x in pt['topics']] == [topic], pt
        server.ref_props_set({'keys': [stat], 'set': {'patrol': None}})
        assert server.ref_props(stat)['props']['patrol'] is None
    finally:
        for x in g2.plugins:
            x.close()


def test_race_body_data():
    """A race's body data fields (body part data, material, impact data set, sounds, unarmed slot, default movements,
    morph and armour race): every race of the game's plugins lays back through them, and each one present taken out
    and put back again lands exactly where it was (the race order after NAM1, RACE_TAIL)."""
    import struct
    import gamedata
    import schema
    import tes4
    g = _game()
    tags = [sp[0] for sp in schema.SHOW['RACE'] if sp[0] in schema.RACE_TAIL and sp[0] != 'NAM0' and sp[2] == 'fid']
    n = moved = 0
    for name in gamedata.official_plugins(g.data_dir):
        p = tes4.PluginFile(os.path.join(g.data_dir, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag != 'RACE' or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                shown = {x['path']: x['value'] for x in schema.decode('RACE', fields, lambda v: '', lambda v: '%08X' % v if v else '', lambda t, b: tes4.zstr(b))
                         if x['path'] in tags}
                fid_of = lambda k: int(k, 16) if k else 0
                got = schema.apply('RACE', fields, shown, fid_of, lambda t: t.encode('cp1252') + b'\0')
                assert got == fields, (name, hex(rec.formid))
                for t in tags:
                    v = shown.get(t)
                    if not v:
                        continue
                    without = schema.apply('RACE', fields, {t: ''}, fid_of, str.encode)
                    assert t not in [x for x, _b in without]
                    back = schema.apply('RACE', without, {t: v}, fid_of, str.encode)
                    assert back == fields, (name, hex(rec.formid), t)
                    moved += 1
                n += 1
        finally:
            p.close()
    assert n > 150 and moved > 1000, (n, moved)
    print('    %d races, %d fields taken out and put back' % (n, moved))


def test_check_models_and_update_bounds():
    """World › Check models: a new static's bounds set wrong are found, Update bounds puts the mesh's back (one Undo),
    saved and read back; a model that isn't there is said."""
    import struct
    import espwrite
    import gamedata
    server, g, out = _server()
    r = server.record_blank({'type': 'STAT', 'edid': 'SkyforgeBoundsTest'})
    key = r['key']
    assert server.models_check()['rows'] == []
    server.record_edit({'key': key, 'set': {'_obnd': [0, 0, 0, 10, 10, 10]}})
    rows = server.models_check()['rows']
    assert len(rows) == 1 and rows[0]['bounds'], rows
    want = rows[0]['bounds']
    server.models_bounds({'keys': [key]})
    assert server.models_check()['rows'] == []
    espwrite.Writer(g, server.ED, 'Bounds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Bounds.esp')])
    try:
        f = next(f for f in g2.forms if g2.edid(f) == 'SkyforgeBoundsTest')
        assert list(struct.unpack('<6h', g2.fields(f)['OBND'])) == want
    finally:
        for x in g2.plugins:
            x.close()
    server.record_edit({'key': key, 'set': {'MODL': {'path': 'nothere\nope.nif'}}})
    assert 'isn\'t there' in server.models_check()['rows'][0]['problems'][0]


def test_update_body_tint_colors():
    """Character › Update NPC Body Tint Colors: a character's body tint (QNAM) set wrong is given back the one its
    skin-tone layer makes (the game's own, within rounding), one Undo; saved and read back."""
    import struct
    import espwrite
    import faceserve
    import gamedata
    server, g, out = _server()
    lydia = _key(g, 'NPC_', 'HousecarlWhiterun')
    real = struct.unpack('<3f', g.fields(g.from_key(lydia))['QNAM'][:12])
    server.record_edit({'key': lydia, 'set': {'_qnam': [0.0, 0.0, 0.0]}})
    r = faceserve.body_tints({})
    assert r['changed'] == 1 and r['checked'] >= 1, r
    got = server.ED.records['%' + lydia]['_qnam']
    assert max(abs(a - b) for a, b in zip(got, real)) < 0.006, (got, real)
    assert faceserve.body_tints({})['changed'] == 0
    espwrite.Writer(g, server.ED, 'Tint.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Tint.esp')])
    try:
        q = struct.unpack('<3f', g2.fields(g2.from_key(lydia))['QNAM'][:12])
        assert max(abs(a - b) for a, b in zip(q, got)) < 1e-5, q
    finally:
        for x in g2.plugins:
            x.close()


def test_quest_dialogue_and_event_conditions():
    """A quest's two runs of conditions round NEXT edit apart: the dialogue ones moved to the event run (and the
    dialogue run emptied) land after NEXT, the stages untouched; the event, text display globals and an INFO's audio
    output override read as the game has them."""
    import struct
    import schema
    import tes4
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fields_tests import _back
    g = _game()
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    try:
        got = None
        for rec, _grp in p.walk():
            if rec.tag != 'QUST':
                continue
            fields = list(tes4.iter_subrecords(p.data(rec)))
            tags = [t for t, _b in fields]
            nx = tags.index('NEXT')
            if 'CTDA' in tags[:nx] and 'CTDA' not in tags[nx + 1:nx + 2] and 'ENAM' in tags:
                got = fields
                break
    finally:
        p.close()
    assert got, 'no quest with dialogue conditions only'
    text = lambda t, b: tes4.zstr(b)
    shown = {x['path']: x for x in schema.decode('QUST', got, lambda v: '', lambda v: '%08X' % v, text)}
    dia, ev = _back(shown['CTDA']), _back(shown['NEXT'])
    assert dia and ev == [], (len(dia), ev)
    assert any(k.startswith('ENAM') for k in shown), sorted(shown)
    out = schema.apply('QUST', got, {'CTDA': [], 'NEXT': dia}, lambda k: int(k, 16) if k else 0,
                       lambda t: t.encode('cp1252') + b'\0')
    tags = [t for t, _b in out]
    nx = tags.index('NEXT')
    assert 'CTDA' not in tags[:nx]
    run = [b for t, b in out[nx + 1:] if t == 'CTDA']
    assert run[:len(dia)] == [b for t, b in got if t == 'CTDA'][:len(dia)]
    assert [f for f in out if f[0] not in schema.COND_TAGS] == [f for f in got if f[0] not in schema.COND_TAGS]
    assert {'QTGL', 'FLTR', 'ENAM'} <= {s[0] for s in schema.SHOW['QUST']}
    assert any(s[0] == 'ONAM' and s[2] == 'fid' for s in schema.SHOW['INFO'])


def test_race_skeleton_slots_and_attacks():
    """A race's skeleton changed drops its MODT hashes and nothing else; an attack added lands after the others (an
    ATKD + ATKE pair before NAM1); the first attack removed; equipment slots one QNAM each; a character's attacks read."""
    import struct
    import schema
    import tes4
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fields_tests import _back
    g = _game()
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    race = None
    try:
        for rec, _grp in p.walk():
            if rec.tag == 'RACE':
                f = list(tes4.iter_subrecords(p.data(rec)))
                if any(t == 'ATKD' for t, _b in f):
                    race = f
                    break
    finally:
        p.close()
    text = lambda t, b: tes4.zstr(b)
    fid = lambda k: int(k, 16) if k else 0
    tb = lambda t: t.encode('cp1252') + b'\0'
    shown = {x['path']: x for x in schema.decode('RACE', race, lambda v: '', lambda v: '%08X' % v, text)}
    assert 'ANAM.male' in shown and 'NAM3.female' in shown and shown['QNAM']['value'], sorted(shown)
    rows = _back(shown['ATKD'])
    n1 = [t for t, _b in race].index('NAM1')
    out = schema.apply('RACE', race, {'ANAM.male': 'Actors/Test/skeleton.nif',
                                      'ATKD': rows[1:] + [{'event': 'attackTest', 'damage': 2.0, 'chance': 1.0, 'flags': 4}],
                                      'QNAM': _back(shown['QNAM'])[:1]}, fid, tb)
    tags = [t for t, _b in out]
    assert tags.count('MODT') == [t for t, _b in race].count('MODT') - 1
    assert tags.count('ATKD') == len(rows) and tags.count('QNAM') == 1
    k = tags.index('NAM1')
    last = max(n for n, t in enumerate(tags[:k]) if t == 'ATKE')
    assert out[last][1] == b'attackTest\0' and struct.unpack_from('<fI', out[last - 1][1], 0)[0] == 2.0
    assert out[last - 1][1][12] == 4
    first = tags.index('ATKD')
    assert out[first] == race[[t for t, _b in race].index('ATKD') + 2]      # (the old second attack now first)
    assert [b for t, b in out if t == 'ANAM'][0] == b'Actors/Test/skeleton.nif' + bytes(1)
    assert n1 > 0


def test_race_attacks_and_quest_event_saved():
    """Through the server: a race's attack given a spell and a new attack, a quest's Event set and its dialogue
    conditions emptied, saved into a plugin and read back from it."""
    import struct
    import espwrite
    import gamedata
    server, g, out = _server()
    race = _key(g, 'RACE', 'NordRace')
    plain = {p['path']: p for p in server.record_plain(race)}
    rows = plain['ATKD']['value']
    flames = _key(g, 'SPEL', 'Flames')
    rows[0]['spell'] = flames
    rows.append({'event': 'attackSaved', 'damage': 1.5, 'chance': 1, 'flags': 2})
    server.record_edit({'key': race, 'set': {'ATKD': rows}})
    q = _key(g, 'QUST', 'DialogueWhiterun')
    server.record_edit({'key': q, 'set': {'ENAM.event': struct.unpack('<I', b'SCPT')[0]}})
    espwrite.Writer(g, server.ED, 'Attacks.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Attacks.esp')])
    ai = g2.names.index('attacks.esp')
    import tes4
    p = tes4.PluginFile(os.path.join(out, 'Attacks.esp'))
    try:
        recs = {rec.tag: list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag in ('RACE', 'QUST')}
    finally:
        p.close()
    atk = [b for t, b in recs['RACE'] if t == 'ATKD']
    ate = [b for t, b in recs['RACE'] if t == 'ATKE']
    assert len(atk) == len(rows) and ate[-1] == b'attackSaved' + bytes(1)
    assert g2.key(g2.to_global(ai, struct.unpack_from('<I', atk[0], 8)[0])) == flames
    assert struct.unpack_from('<f', atk[-1], 0)[0] == 1.5 and atk[-1][12] == 2
    assert [b for t, b in recs['QUST'] if t == 'ENAM'] == [b'SCPT']


def test_alias_override_packages():
    """A reference alias given a combat override package list: ECOR lands in the game's order (after the inventory,
    before ALDN / VTCK); taken away again, the alias is as it was; its voice types read."""
    import schema
    g = _game()
    import tes4
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    try:
        q = next(list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk()
                 if rec.tag == 'QUST' and any(t == 'ALST' for t, _b in tes4.iter_subrecords(p.data(rec))))
    finally:
        p.close()
    text = lambda t, b: tes4.zstr(b)
    fid = lambda k: int(k, 16) if k else 0
    tb = lambda t: t.encode('cp1252') + bytes(1)
    shown = {x['path']: x for x in schema.decode('QUST', q, lambda v: '', lambda v: '%08X' % v, text)}
    rows = shown['ALST']['value']
    j = next(n for n, a in enumerate(rows) if not a['location'])
    assert 'ecor' in rows[j] and 'voice' in rows[j]
    rows2 = [dict(a) for a in rows]
    rows2[j]['ecor'] = ['0001ABCD', 'x']
    out = schema.apply('QUST', q, {'ALST': rows2}, fid, tb)
    tags = [t for t, _b in out]
    k = tags.index('ECOR')
    nxt = [t for t in tags[k + 1:] if t in ('ALDN', 'ALSP', 'ALFC', 'ALPC', 'VTCK', 'ALED')]
    assert nxt and nxt[-1] == 'ALED' and 'CNTO' not in tags[k + 1:tags.index('ALED', k)]
    assert [b for t, b in out if t == 'ECOR'] == [bytes.fromhex('CDAB0100')]
    rows2[j]['ecor'] = ''
    back = schema.apply('QUST', q, {'ALST': rows2}, fid, tb)
    assert back == schema.apply('QUST', q, {'ALST': rows}, fid, tb) == q


def test_spell_menu_display_goes_in_place():
    """A spell without a menu display object given one: MDOB lands after FULL, before ETYP (as 598 of Skyrim.esm's
    spells have it)."""
    import schema
    import tes4
    g = _game()
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    try:
        sp = next(f for f in (list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag == 'SPEL')
                  if not any(t == 'MDOB' for t, _b in f) and any(t == 'FULL' for t, _b in f))
    finally:
        p.close()
    out = schema.apply('SPEL', sp, {'MDOB': '0001ABCD'}, lambda k: int(k, 16) if k else 0, lambda t: t.encode('cp1252') + bytes(1))
    tags = [t for t, _b in out]
    assert tags.index('MDOB') == tags.index('FULL') + 1 and tags.index('ETYP') == tags.index('MDOB') + 1, tags[:8]


def test_race_biped_object_names():
    """A race's 32 biped object names read as slots 30..61; one renamed changes only that NAME."""
    import schema
    import tes4
    g = _game()
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    try:
        race = next(list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag == 'RACE')
    finally:
        p.close()
    shown = [x for x in schema.decode('RACE', race, lambda v: '', lambda v: '%08X' % v, lambda t, b: tes4.zstr(b))
             if x['path'].startswith('NAME.')]
    assert len(shown) == 32 and shown[0]['label'].startswith('Slot 30') and shown[2]['value'] == 'BODY'
    out = schema.apply('RACE', race, {'NAME.13': 'EARS'}, lambda k: int(k, 16) if k else 0, lambda t: t.encode('cp1252') + bytes(1))
    diff = [(a, b) for a, b in zip(out, race) if a != b]
    assert len(out) == len(race) and diff == [(('NAME', b'EARS' + bytes(1)), race[[n for n, (t, _b) in enumerate(race) if t == 'NAME'][13]])]


def test_placed_thing_editor_id():
    """A placed thing's editor ID (the CK's Reference window): set on a game reference, saved, read back from the
    plugin; refused when another form has it, when it isn't letters / digits / _, or for several things at once;
    empty takes it away again."""
    import espwrite
    import tes4
    server, g, out = _server()
    refs = [g.key(f) for f in sorted(g.forms) if g.forms[f][1].tag == 'REFR' and g.forms[f][0] == 0][:2000]
    k = next(x for x in refs if not server._props_of(x).get('edid'))
    other = next(x for x in refs if x != k and not server._props_of(x).get('edid'))
    for bad, why in (('IronSword', 'already'), ('Not ok', 'letters')):
        try:
            server.ref_props_set({'key': k, 'set': {'edid': bad}})
            raise AssertionError('took ' + bad)
        except ValueError as e:
            assert why in str(e), e
    try:
        server.ref_props_set({'keys': [k, other], 'set': {'edid': 'SkyforgeTestRefA'}})
        raise AssertionError('took it for two')
    except ValueError as e:
        assert 'one' in str(e), e
    server.ref_props_set({'key': k, 'set': {'edid': 'SkyforgeTestRefA'}})
    assert server.ref_props(k)['props']['edid'] == 'SkyforgeTestRefA'
    try:
        server.ref_props_set({'key': other, 'set': {'edid': 'skyforgetestrefa'}})
        raise AssertionError('two things with one editor ID')
    except ValueError as e:
        assert 'placed thing' in str(e), e
    espwrite.Writer(g, server.ED, 'RefEdid.esp', out).write()
    p = tes4.PluginFile(os.path.join(out, 'RefEdid.esp'))
    try:
        got = [list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag == 'REFR']
    finally:
        p.close()
    assert len(got) == 1 and got[0][0] == ('EDID', b'SkyforgeTestRefA' + bytes(1)), got[0][:2]
    server.ref_props_set({'key': k, 'set': {'edid': ''}})
    assert not server.ref_props(k)['props']['edid']


def test_batch_replace_editor_ids():
    """The Batch Action's Replace Editor IDs: the selected things' editor IDs with the text replaced, one Undo; things
    without it left (counted); a result another form has, or two alike, refused with nothing changed."""
    server, g, out = _server()
    refs = [g.key(f) for f in sorted(g.forms) if g.forms[f][1].tag == 'REFR' and g.forms[f][0] == 0][:3000]
    free = [x for x in refs if not server._props_of(x).get('edid')][:3]
    a, b, c = free
    server.ref_props_set({'key': a, 'set': {'edid': 'SFTestA_Old'}})
    server.ref_props_set({'key': b, 'set': {'edid': 'SFTestB_Old'}})
    r = server.ref_props_set({'keys': [a, b, c], 'set': {'edid_replace': {'find': '_Old', 'with': '_New'}}})
    assert r['skipped'] == 1
    assert server.ref_props(a)['props']['edid'] == 'SFTestA_New' and server.ref_props(b)['props']['edid'] == 'SFTestB_New'
    assert server.ED.summary()['undo'].startswith('Editor IDs')
    for rep in ({'find': 'SFTestA_New', 'with': 'IronSword'}, {'find': 'A_', 'with': 'B_'}):
        try:
            server.ref_props_set({'keys': [a, b], 'set': {'edid_replace': rep}})
            raise AssertionError('took %r' % rep)
        except ValueError:
            pass
    assert server.ref_props(a)['props']['edid'] == 'SFTestA_New'


def test_effects_and_light_motion():
    """Update lighting and effects: an effect mesh's texture scroll read from its shader's controllers (Whiterun's
    stream foam: V -0.375 a second); a flickering light's record gives its flicker (kind, period, amplitudes); a
    steady one none; the Ctrl+L lookup gives a placed thing's cell."""
    import edits
    import nif
    server, g, out = _server()
    foam = next(p for a in g.archives() for p in a.files if p.endswith('wrstairsstreamrapids01foam.nif'))
    shapes = nif.mesh_from_nif(g.read_file(foam))
    assert any(s.get('uvs') == [0.0018, -0.375] for s in shapes), [s.get('uvs') for s in shapes]
    lights = [f for f in g.forms if g.forms[f][1].tag == 'LIGH' and len(g.fields(f).get('DATA', b'')) >= 40]
    fl = next(f for f in lights if g.fields(f)['DATA'][12] & 8)
    steady = next(f for f in lights if not g.fields(f)['DATA'][12] & (8 | 64 | 128 | 256))
    got = server.light_of(fl)['flicker']
    assert got['kind'] == 'flicker' and got['period'] > 0, got
    assert 'flicker' not in server.light_of(steady)
    cell = next(f for f in g.forms if g.forms[f][1].tag == 'CELL' and g.edid(f) == 'WhiterunBreezehome')
    door = next(f for f, c in g.ref_cell.items() if c == cell)
    assert server.ref_cell(g.key(door))['cell'] == g.key(cell)


def test_model_scene_graph():
    """Scene graph (the CK's Show Scene Graph): a coffin's model from its root: the fade node, two shapes with their
    points and triangles, each shape's shader and texture set, its collision and BSX flags."""
    server, g, out = _server()
    got = server.model_graph('meshes' + chr(92) + 'clutter' + chr(92) + 'coffins' + chr(92) + 'nordiccoffinstatic03.nif')
    root = got['root']
    assert root['type'] == 'BSFadeNode' and got['blocks'] == 20
    flat = []

    def walk(n):
        flat.append(n)
        for k in n.get('kids', []):
            walk(k)
    walk(root)
    shapes = [n for n in flat if n['type'] == 'BSTriShape']
    assert len(shapes) == 2 and all('triangles' in s['note'] for s in shapes)
    assert any(n['type'] == 'BSShaderTextureSet' and 'textures' in n['note'].lower() for n in flat)
    assert {'bhkCollisionObject', 'BSXFlags'} <= {n['type'] for n in flat}


def test_water_flow_maps():
    """Water flow (the CK's Water Flow Mode): a Tamriel cell's game flow map reads (64 x 64, the game's untouched
    water 120, 0, 255, 255 somewhere); a cell painted is one Undo, put back exactly as the game's is dropped; Save writes
    Textures/Water/skyrim.esm/Flow.x.y.dds, 64 across with its smaller copies, the same pixels read back; a file
    Skyforge didn't make is never written over."""
    import base64
    import dds
    import waterflow
    server, g, out = _server()
    waterflow.MADE = os.path.join(out, 'flow-made.json')
    waterflow.OWNER = os.path.join(out, 'flow-owner.json')
    tam = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel'))
    got = server.waterflow_get(tam, ['-3,-14', '0,0'])
    assert got['folder'] == 'skyrim.esm'
    w = got['cells']['-3,-14'].get('water')
    assert w and w['key'] and isinstance(w['flowmap'], bool), got['cells']['-3,-14'].get('water')
    c = got['cells']['-3,-14']
    px = bytearray(base64.b64decode(c['px']))
    assert c['game'] and len(px) == 64 * 64 * 4 and bytes(px[:4]) == bytes((120, 0, 255, 255))
    px[0:4] = bytes((255, 128, 255, 200))          # (the north-west corner flowing east)
    server.waterflow_set({'world': tam, 'cells': {'-3,-14': base64.b64encode(bytes(px)).decode()}})
    assert server.ED.summary()['undo'].startswith('Water flow')
    assert server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']['edited']
    server.waterflow_set({'world': tam, 'cells': {'-3,-14': c['px']}})
    assert '$flow' not in server.ED.meta or not server.ED.meta['$flow']
    server.undo_redo('undo')
    assert server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']['edited']
    warn = []
    done = waterflow.write_files(server.ED.meta['$flow'], out, 'Test.esp', warn)
    want = os.path.join(out, 'textures', 'water', 'skyrim.esm', 'flow.-3.-14.dds')
    assert done == [want] and not warn
    data = open(want, 'rb').read()
    info = dds.info(data)
    assert info['w'] == 64 and info['mips'] == 7, info
    w, h, back = dds.decode(data, 64)
    assert bytes(back) == bytes(px)
    assert waterflow.plugin_files(out, 'test.esp') == [(os.path.normcase(want), 'textures/water/skyrim.esm/flow.-3.-14.dds')]
    assert waterflow.plugin_files(out, 'Other.esp') == []
    other = os.path.join(out, 'textures', 'water', 'skyrim.esm', 'flow.0.0.dds')
    open(other, 'wb').write(b'not ours')
    waterflow.write_files({'skyrim.esm|0,0': c['px']}, out, 'Test.esp', warn)
    assert open(other, 'rb').read() == b'not ours' and warn


def test_sound_markers_and_unsaved_water_type():
    """A waterfall's sound markers (SOUN, no model) place like anything else, draw with the editor's sound mesh and
    are saved as references; a cell given a flowing water type in Cell properties reads as flowing in Water flow
    before Save (it had read the world's still water until saved: Black Marsh, 11 Dec 2026), and back after Undo."""
    import espwrite
    import gamedata
    import markers
    server, g, out = _server()
    tam = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel'))
    wf = g.from_key(tam)
    cell = g.key(g.grid(wf)[(-3, -14)])
    souns = [f for f in g.forms if g.forms[f][1].tag == 'SOUN']
    sound = next((f for f in souns if 'waterfall' in (g.edid(f) or '').lower()), souns[0])
    x, y = -3 * 4096 + 1000, -14 * 4096 + 1000
    k = server.place({'cell': cell, 'items': [{'base': g.key(sound), 'p': [x, y, 100, 0, 0, 0]}]})['keys'][0]
    t = server.new_thing(k, server.ED.get(k), cell)
    assert t['marker'] and t.get('model') == markers.SOUND_MESH, t
    try:
        server.place({'cell': cell, 'items': [{'base': g.key(next(f for f in g.forms if g.forms[f][1].tag == 'GLOB')),
                                               'p': [x, y, 100, 0, 0, 0]}]})
        raise AssertionError('placed a global')
    except ValueError as e:
        assert 'nothing to draw' in str(e)
    was = server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']['water']
    flowing = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'WATR' and g.fields(f).get('FNAM')
                         and g.fields(f)['FNAM'][0] & 8 and g.key(f) != was['key']))
    server.cell_props_set({'id': cell, 'props': {'water_type': flowing}})
    now = server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']['water']
    assert now['key'] == flowing and now['flowmap'], now
    server.undo_redo('undo')
    assert server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']['water'] == was
    espwrite.Writer(g, server.ED, 'SoundMark.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'SoundMark.esp')])
    try:
        me = len(g2.plugins) - 1
        mine = [r for r in g2.refs(g2.grid(g2.from_key(tam))[(-3, -14)]) if r['ref'] >> 24 == me]
        assert [r['base'] for r in mine] == [sound], mine
    finally:
        for p in g2.plugins:
            p.close()


def test_water_flow_in_the_changes_panel():
    """A painted cell is a row of its own under Water flow in the Changes panel; its × takes it back (one Undo)."""
    import base64
    server, g, out = _server()
    tam = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel'))
    c = server.waterflow_get(tam, ['-3,-14'])['cells']['-3,-14']
    px = bytearray(base64.b64decode(c['px']))
    px[100:104] = bytes((255, 128, 255, 90))
    server.waterflow_set({'world': tam, 'cells': {'-3,-14': base64.b64encode(bytes(px)).decode()}})
    groups = {x['group']: x['rows'] for x in server.changes_list()['groups']}
    row = groups['Water flow'][0]
    assert row['go'] == {'kind': 'flow', 'cell': '-3,-14'}, row
    server.changes_drop({'keys': [row['key']]})
    assert not (server.ED.meta.get('$flow') or {})
    assert 'Water flow' not in {x['group'] for x in server.changes_list()['groups']}


def test_water_type_flowmap_fields():
    """A water type's Enable flowmap / Blend normals (FNAM 0x08 / 0x10, as Update.esm's river waters have them) and
    Flowmap scale (SE's last DNAM float): an older 228-byte DNAM shows the default 1, grows to 232 only when it's
    changed; the flow normals texture (NAM5) set."""
    import struct
    import schema
    import tes4
    g = _game()
    p = tes4.PluginFile(os.path.join(g.data_dir, 'Skyrim.esm'))
    try:
        old = next(f for f in (list(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag == 'WATR')
                   if len(dict(f)['DNAM']) == 228)
    finally:
        p.close()
    shown = {x['path']: x['value'] for x in schema.decode('WATR', old, lambda v: '', lambda v: '%08X' % v, lambda t, b: tes4.zstr(b))}
    assert shown['DNAM.flowscale'] == 1.0
    fid, tb = (lambda k: int(k, 16) if k else 0), (lambda t: t.encode('cp1252') + bytes(1))
    same = schema.apply('WATR', old, {'DNAM.flowscale': 1.0}, fid, tb)
    assert same == old
    out = dict(schema.apply('WATR', old, {'DNAM.flowscale': 2.5, 'FNAM.flags': 0x18, 'NAM5': 'Textures/Water/RiverFlow.dds'}, fid, tb))
    assert len(out['DNAM']) == 232 and struct.unpack_from('<f', out['DNAM'], 228)[0] == 2.5
    assert out['DNAM'][:228] == dict(old)['DNAM'] and out['FNAM'] == bytes([0x18])
    assert out['NAM5'] == b'Textures/Water/RiverFlow.dds' + bytes(1)


def test_ragdoll_poses():
    """Saved ragdoll poses (XRGD): the human skeleton's 18 ragdoll bodies in XRGD's order; a body mesh skinned to the
    skeleton at rest is where it was drawn rigid; every human corpse's XRGD read into a pose and written back gives
    the same turns and offsets; a corpse placed in Rannveig's Fast is drawn lying (its meshes bent: lower than a
    standing person) and marked for the page."""
    import math
    import struct
    import nif
    import ragdoll
    server, g, out = _server()
    sk = ragdoll.skeleton(g, chr(92).join(['actors', 'character', 'character assets', 'skeleton.nif']))
    assert sk and len(sk.bodies) == 18 and sk.bodies[0] == 'NPC COM [COM ]'
    body = g.read_file(chr(92).join(['meshes', 'actors', 'character', 'character assets', 'malebody_1.nif']))
    rigid, bent = nif.mesh_from_nif(body), nif.mesh_from_nif(body, pose=sk.world())
    assert max(math.dist(a['p'][k:k + 3], b['p'][k:k + 3]) for a, b in zip(rigid, bent) for k in range(0, len(a['p']), 3)) < 0.01
    n = 0
    for f, (i, rec) in g.forms.items():
        if rec.tag != 'ACHR' or i != 0:
            continue
        x = g.plugins[i].fields(rec).get('XRGD')
        if not x or len(x) != 504:
            continue
        pose = sk.pose(x)
        back = sk.encode({nm: pose[nm][:2] for nm in sk.bodies}, keep=x)
        for k in range(0, 504, 28):
            a, b = struct.unpack_from('<6f', x, k + 4), struct.unpack_from('<6f', back, k + 4)
            Ra, Rb = ragdoll.euler(a[3:]), ragdoll.euler(b[3:])
            assert max(abs(Ra[r][c] - Rb[r][c]) for r in range(3) for c in range(3)) < 1e-3 and max(abs(a[r] - b[r]) / max(1.0, abs(a[r])) for r in range(3)) < 1e-4
        n += 1
    assert n > 400, n
    corpse = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'ACHR' and g.key(f) == 'Skyrim.esm:051A3E'))
    pose = server.pose_of(corpse)
    assert pose and 'NPC Head [Head]' in pose
    assert pose['NPC Head [Head]'][1][2] < 60          # (the head low: sitting slumped, not standing at ~120)


def test_ragdoll_fall_saved():
    """Run Havok Sim's ragdolls on the server side: a Starts Dead corpse is marked for it and its ragdoll has the
    skeleton's 18 bodies and 17 joints (hinges with the game's limits); a pose kept (here: another corpse's) becomes
    its XRGD as one Undo, the character moved to where its middle lies, drawn with it; Save writes that XRGD."""
    import base64
    import espwrite
    import tes4
    server, g, out = _server()
    k, other = 'Skyrim.esm:051A3E', 'Skyrim.esm:0515FB'
    assert server.starts_dead(k)
    d = server.ragdoll_def(k)
    assert len(d['bodies']) == 18 and len(d['joints']) == 17
    knee = next(j for j in d['joints'] if d['bodies'][j['child']]['node'] == 'NPC L Calf [LClf]')
    assert knee['kind'] == 'hinge' and knee['min'] < 0 <= knee['max'] + 1e-6
    pose = server.pose_of(other)
    sk = server.skeleton_of(k)
    nodes = {nm: [[list(r) for r in pose[nm][0]], list(pose[nm][1])] for nm in sk.bodies}
    server.ragdoll_set({'key': k, 'p': [10.0, 20.0, 30.0, 0, 0, 1.0], 'nodes': nodes})
    assert server.ED.summary()['undo'].startswith('Havok sim')
    want = base64.b64decode(server.ED.get(k)['props']['ragdoll'])
    assert len(want) == 504 and server.ragdoll_of(k) == want
    espwrite.Writer(g, server.ED, 'Ragdoll.esp', out).write()
    p = tes4.PluginFile(os.path.join(out, 'Ragdoll.esp'))
    try:
        got = [dict(tes4.iter_subrecords(p.data(rec))) for rec, _grp in p.walk() if rec.tag == 'ACHR']
    finally:
        p.close()
    assert len(got) == 1 and got[0]['XRGD'] == want
    import struct
    assert [round(v, 2) for v in struct.unpack('<3f', got[0]['DATA'][:12])] == [10.0, 20.0, 30.0]

"""New (the Object Window's + New, recordserve.record_blank): a record of every kind it's offered for, started from
the game's most typical one, saved into a plugin in a temp folder and read back. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_new_record_of_every_kind():
    import edits
    import espwrite
    import gamedata
    import home
    import schema
    import server
    from run import game
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-new-')
    home.BACKUPS = os.path.join(out, 'backups')
    made, skipped = {}, []
    for t in sorted(schema.SHOW):
        if t in server.BLANK_NOT:
            try:
                server.record_blank({'type': t})
                raise AssertionError('New made a %s, which belongs to something else' % t)
            except ValueError:
                continue
        if server.blank_template(t) is None:
            skipped.append(t)                   # (none in Skyrim.esm + Update.esm: a DLC's kind)
            continue
        edid = 'SkyforgeNew' + t.replace('_', '')
        r = server.record_blank({'type': t, 'edid': edid, 'name': 'New thing'})
        made[edid] = (t, r['key'])
        e = server.ED.records['%' + r['key']]
        assert e['_type'] == t and e['EDID'] == edid
    assert len(made) > 60, (len(made), skipped)
    for bad in ('has space', next(iter(made))):
        try:
            server.record_blank({'type': 'MISC', 'edid': bad})
            raise AssertionError('editor ID %r was let through' % bad)
        except ValueError:
            pass
    k = server.record_blank({'type': 'MISC'})['key']
    assert server.ED.records['%' + k]['EDID'] == 'NewMisc'
    espwrite.Writer(g, server.ED, 'NewKinds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NewKinds.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        me = len(g2.plugins) - 1
        mine = {g2.edid(f): f for f in g2.forms if f >> 24 == me}
        for edid, (t, _k) in made.items():
            assert edid in mine, edid + ' was not saved'
            f = mine[edid]
            assert g2.forms[f][1].tag == t
            server.record_plain(f)              # (its fields read)
        weap = next(f for e, f in mine.items() if made.get(e, ('',))[0] == 'WEAP')
        assert {i['path']: i for i in server.record_plain(weap)}['FULL']['value'] == 'New thing'
    finally:
        for p in g2.plugins:
            p.close()


def test_new_character_is_a_plain_person():
    """A new character (New on NPC_) is a plain person, as the CK's New gives: an ordinary person of the game's with a
    face of their own and no template, their factions, inventory, spells and packages emptied, no template ticks (a
    tester, 5 Dec 2026: a new actor came out a necromancer, template and all). Saved and read back the same."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import tes4
    from run import game
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-new-')
    home.BACKUPS = os.path.join(out, 'backups')
    r = server.record_blank({'type': 'NPC_', 'edid': 'SFPlainPerson', 'name': 'Plain Person'})
    src = g.from_key(r['from'])
    assert 'TPLT' not in g.fields(src), r['from_edid']
    plain = {p['path']: p.get('value') for p in server.record_plain(r['key'])}
    assert not plain.get('TPLT'), plain.get('TPLT')
    for path in ('SNAM', 'CNTO', 'SPLO', 'PKID'):
        assert not plain.get(path), (path, plain.get(path))
    assert not plain.get('ACBS.uses'), plain.get('ACBS.uses')
    assert plain.get('RNAM') and plain.get('PNAM'), 'a race and head parts of its own'
    espwrite.Writer(g, server.ED, 'PlainPerson.esp', out).write()
    p = tes4.PluginFile(os.path.join(out, 'PlainPerson.esp'))
    try:
        recs = [rec for rec, _path in p.walk() if rec.tag == 'NPC_']
        assert len(recs) == 1
        tags = {t for t, _b in tes4.iter_subrecords(p.data(recs[0]))}
        assert 'TPLT' not in tags and 'SNAM' not in tags and 'SPLO' not in tags, tags
        assert {'RNAM', 'PNAM', 'NAM9', 'ACBS'} <= tags, tags
    finally:
        p.close()
    server.ED = edits.Edits()

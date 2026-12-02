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

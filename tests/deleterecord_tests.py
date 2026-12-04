"""Delete a master's record (CK parity, 4 Dec 2026; recordserve.record_delete): marked deleted in the plugin, its fields
kept as the game's own deleted records have them; asks first when placed or used; Undelete; refused for places.
Saved into a plugin in a temp folder and read back. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_delete_a_masters_record():
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import tes4
    from run import game
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-del-')
    home.BACKUPS = os.path.join(out, 'backups')
    key = 'Skyrim.esm:01397E'                          # (IronDagger: placed hundreds of times)
    fid = g.from_key(key)
    r = server.record_delete({'key': key})
    assert 'ask' in r and r.get('edid') == 'IronDagger', r
    assert '%' + key not in server.ED.records          # (asked, nothing done yet)
    server.record_delete({'key': key, 'sure': True})
    assert server.ED.records['%' + key]['_deleted'] is True
    assert server.record(key)['deleted'] is True
    try:
        server.record_delete({'key': key, 'sure': True})
        raise AssertionError('deleted twice')
    except ValueError:
        pass
    server.record_delete({'key': key, 'back': True})
    assert '%' + key not in server.ED.records
    server.ED.do_undo()
    assert server.ED.records['%' + key]['_deleted'] is True
    # (a cell is the Cell View's to delete)
    cell = next(c for c in g.interiors)
    try:
        server.record_delete({'key': g.key(cell), 'sure': True})
        raise AssertionError('a cell was deleted as a record')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'DelTest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'DelTest.esp')])
    try:
        i2, rec2 = g2.forms[fid]
        assert g2.names[i2] == 'deltest.esp', g2.names[i2]
        assert rec2.flags & tes4.DELETED, hex(rec2.flags)
        i, rec = g.forms[fid]
        # (every field as the game's, but the localized texts (FULL, DESC: string IDs in Skyrim.esm), which a
        # plugin that isn't localized carries as text)
        a, b = dict(g2.fields(fid)), dict(g.fields(fid))
        assert sorted(a) == sorted(b), (sorted(a), sorted(b))
        assert [k for k in a if a[k] != b[k] and k not in ('FULL', 'DESC')] == [], 'its fields changed'
        assert a['FULL'] == b'Iron Dagger\x00', a['FULL']
        assert rec2.tag == rec.tag == 'WEAP'
    finally:
        for p in g2.plugins:
            p.close()

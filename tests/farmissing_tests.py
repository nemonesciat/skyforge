"""World › Far versions for my models (farserve.far_missing; 11 Dec 2026, Black Marsh). Temp folders only. Imported
by tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_far_versions_for_my_models():
    """A copy of a game static with far versions, given another model, is 'borrowed' (it would show far off as the
    first); a big static of the plugin's with none is 'none'; a copy keeping its own model isn't listed."""
    import edits
    import home
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-farmiss-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'FarMiss.esp'
        with_lod = without = None
        for fid, (i, rec) in g.forms.items():
            if rec.tag != 'STAT':
                continue
            f = g.plugins[i].fields(rec)
            m = f.get('MODL', b'').rstrip(b'\0').decode('latin-1').lower()
            if not m.startswith('landscape\\'):
                continue
            stem = m.split('\\')[-1][:-4]
            if 'MNAM' in f and stem in f['MNAM'].decode('latin-1', 'replace').lower() and not with_lod:
                with_lod = g.key(fid)
            elif 'MNAM' not in f and not without and 'architecture' not in m:
                without = g.key(fid)
            if with_lod and without:
                break
        assert with_lod and without, (with_lod, without)
        dup = lambda k, e: server.record_new({'from': k})['key']
        same = dup(with_lod, 'FarMissSame')
        moved = dup(with_lod, 'FarMissMoved')
        other = g.plugins[g.forms[g.from_key(without)][0]].fields(g.forms[g.from_key(without)][1])['MODL'].rstrip(b'\0').decode('latin-1')
        server.record_edit({'key': moved, 'set': {'MODL': other}})
        bare = dup(without, 'FarMissBare')
        rows = {r['key']: r for r in server.farserve.far_missing()['rows']}
        assert rows.get(moved, {}).get('why') == 'borrowed', rows.get(moved)
        assert same not in rows, rows.get(same)
        if bare in rows:                                      # (big enough to be seen far off)
            assert rows[bare]['why'] == 'none', rows[bare]
    finally:
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY) = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_far_versions_for_my_models()
    print('ok')

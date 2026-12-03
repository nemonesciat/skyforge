"""A record's Model (schema kind 'model', assets.py, viewserve.model_import): choosing a mesh gives the record its bounds and
drops the old mesh's texture list; importing a .nif with its texture keeps both in the cache, the record saves with
them, and Save copies them into the plugin's folder, never over a file Skyforge didn't put there. Temp folders only.
Imported by tests/run.py."""
import base64
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_record_model_choose_and_import():
    import assets
    import edits
    import espwrite
    import gamedata
    import home
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-model-')
    keep = (assets.STAGE, assets.MADE, home.BACKUPS, server.ACTIVE, server.NEW_NAME)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'ModelTest.esp'
    try:
        k = server.record_blank({'type': 'STAT', 'edid': 'SkyforgeModelChosen'})['key']
        # choose a game mesh: its bounds come with it, and the old model's texture list goes
        server.record_edit({'key': k, 'set': {'MODL': 'clutter' + chr(92) + 'barrel01.nif'}})
        e = server.ED.records['%' + k]
        assert e['MODL']['path'].endswith('barrel01.nif') and len(e['MODL']['obnd']) == 6
        ob = e['MODL']['obnd']
        assert ob[3] - ob[0] > 20 and ob[5] - ob[2] > 30, ob        # (a barrel: some tens of units each way)
        # import a .nif (a game mesh's bytes under a name of its own) with a texture it names
        data = g.read_file('meshes' + chr(92) + 'clutter' + chr(92) + 'barrel01.nif')
        named = assets.textures_named(data)
        assert named, 'the barrel names its textures'
        tex = b'DDS fake texture bytes'
        got = server.model_import({'name': 'My Barrel.nif', 'data': base64.b64encode(data).decode(),
                                   'textures': [{'name': os.path.basename(named[0]), 'data': base64.b64encode(tex).decode()}]})
        assert got['model'].lower() == 'modeltest' + chr(92) + 'mybarrel.nif', got['model']
        assert assets.staged('meshes' + chr(92) + got['model']) == data
        assert assets.staged(named[0]) == tex
        assert server.ED.meta['$assets'] and server.model_bytes('meshes' + chr(92) + got['model']) == data
        k2 = server.record_blank({'type': 'MISC', 'edid': 'SkyforgeModelImported'})['key']
        server.record_edit({'key': k2, 'set': {'MODL': got['model']}})
        # its path typed by hand (a tester, 3 Dec 2026): the imported mesh moves there, one Undo; a path with nothing
        # there and no import to move is refused; a game mesh's path is taken as it is
        bs = chr(92)
        server.record_edit({'key': k2, 'set': {'MODL': 'Data' + bs + 'meshes' + bs + 'ModelTest' + bs + 'books' + bs + 'Barrel'}, 'typed': True, 'was': got['model']})
        moved = 'modeltest' + bs + 'books' + bs + 'barrel.nif'
        assert server.ED.records['%' + k2]['MODL']['path'].lower() == moved, server.ED.records['%' + k2]['MODL']
        assert assets.staged('meshes' + bs + moved) == data
        low = lambda: {x.lower() for x in server.ED.meta['$assets']}
        assert 'meshes' + bs + moved in low() and 'meshes' + bs + got['model'].lower() not in low(), low()
        server.ED.do_undo()
        assert server.ED.records['%' + k2]['MODL']['path'] == got['model'] and 'meshes' + bs + got['model'].lower() in low()
        for bad in ('nothing' + bs + 'here.nif', '..' + bs + 'up.nif'):
            try:
                server.record_edit({'key': k, 'set': {'MODL': bad}, 'typed': True, 'was': 'clutter' + bs + 'barrel01.nif'})
                raise AssertionError('typed %r was taken' % bad)
            except ValueError:
                pass
        server.record_edit({'key': k, 'set': {'MODL': 'clutter' + bs + 'barrel01'}, 'typed': True, 'was': 'clutter' + bs + 'barrel01.nif'})
        assert server.ED.records['%' + k]['MODL']['path'] == 'clutter' + bs + 'barrel01.nif'
        server.ED.do_undo()
        # saved: the records carry the model and the bounds
        espwrite.Writer(g, server.ED, 'ModelTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'ModelTest.esp')])
        try:
            by = {g2.edid(f): f for f in g2.forms if f >> 24 == len(g2.plugins) - 1}
            for edid, model in (('SkyforgeModelChosen', 'barrel01.nif'), ('SkyforgeModelImported', 'mybarrel.nif')):
                i, rec = g2.forms[by[edid]]
                f = g2.plugins[i].fields(rec)
                assert f['MODL'].rstrip(b'\0').decode().lower().endswith(model), f['MODL']
                assert 'MODT' not in f
                assert list(struct.unpack('<6h', f['OBND'])) == ob, (edid, struct.unpack('<6h', f['OBND']))
        finally:
            for p in g2.plugins:
                p.close()
        # the files copied into the plugin's folder; one already there and not Skyforge's is left alone
        folder = os.path.join(out, 'Data')
        warn = []
        other = os.path.join(folder, *named[0].split(chr(92)))
        os.makedirs(os.path.dirname(other), exist_ok=True)
        with open(other, 'wb') as fh:
            fh.write(b'someone else')
        done = assets.write_files(server.ED.meta['$assets'], folder, warn)
        assert any(p.lower().endswith('mybarrel.nif') for p in done)
        assert open(other, 'rb').read() == b'someone else' and warn, warn
        # undo takes the import back with the edit that used it
        server.ED.do_undo(); server.ED.do_undo(); server.ED.do_undo()     # (the edit, the new record, the import)
        assert not (server.ED.meta.get('$assets') or {})
    finally:
        assets.STAGE, assets.MADE, home.BACKUPS, server.ACTIVE, server.NEW_NAME = keep

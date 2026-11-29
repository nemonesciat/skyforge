"""Extra data folders (datafolders.py; File › Data's "Data and extra folders"), on made-up folders in a temp directory
only: the real Data folder is read, never written. Imported by tests/run.py."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))

import gamedata     # noqa: E402


def _plugin(path, masters=('Skyrim.esm',)):
    subs = struct.pack('<4sHfiI', b'HEDR', 12, 1.71, 0, 0x800)
    for m in masters:
        b = m.encode() + b'\0'
        subs += struct.pack('<4sH', b'MAST', len(b)) + b + struct.pack('<4sHQ', b'DATA', 8, 0)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sIIIIHH', b'TES4', len(subs), 0, 0, 0, 44, 0) + subs)


def _put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def _made_up():
    """(temp root, folder A, folder B, an empty folder W for new plugins, a download-like folder not laid out as Data)"""
    import tempfile
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    a, b, w, junk = (os.path.join(out, n) for n in ('Folder A', 'Folder B', 'New Work', 'Download'))
    for d in (a, b, w, junk):
        os.makedirs(d)
    _plugin(os.path.join(a, 'SkyforgeFolderA.esp'))
    _plugin(os.path.join(b, 'SkyforgeFolderB.esp'), ('Skyrim.esm', 'SkyforgeFolderA.esp'))
    _put(os.path.join(a, 'textures', 'skyforgetest', 'probe.dds'), b'from A')
    _put(os.path.join(b, 'textures', 'skyforgetest', 'probe.dds'), b'from B')
    _put(os.path.join(a, 'meshes', 'skyforgetest', 'only_a.nif'), b'only in A')
    _put(os.path.join(junk, 'readme.txt'), b'a download, laid out with its Data a level down')
    _put(os.path.join(junk, 'Inner Mod', 'meshes', 'skyforgetest', 'x.nif'), b'x')
    return out, a, b, w, junk


def test_data_folders_check():
    """Which folders may be added: laid out as Data (or empty, for new plugins); a download's own folder refused, the
    folder inside it that is laid out as Data offered; Data itself, folders inside it and repeats refused."""
    import datafolders
    data = gamedata.find_data_dir()
    _out, a, b, w, junk = _made_up()
    assert datafolders.check(a, data)['ok']
    assert datafolders.check('"%s"' % a, data)['path'] == a              # (pasted with Explorer's quotes)
    got = datafolders.check(w, data)
    assert got['ok'] and got['empty'], got
    got = datafolders.check(junk, data)
    assert not got['ok'] and got['inside'] == os.path.join(junk, 'Inner Mod') and 'Inner Mod' in got['why'], got
    assert not datafolders.check(data, data)['ok']
    assert not datafolders.check(os.path.join(data, 'meshes'), data)['ok']
    assert not datafolders.check(os.path.dirname(data), data)['ok']      # (the game's folder holds Data)
    assert not datafolders.check(a, data, [a])['ok']
    assert not datafolders.check(os.path.join(a, 'textures'), data, [a])['ok']
    assert not datafolders.check(os.path.join(_out, 'nowhere'), data)['ok']
    assert not datafolders.check('relative\\folder', data)['ok']


def test_data_folders():
    """Data with two made-up folders over it and an empty one for new plugins: a later folder's file wins, plugins come
    from their own folders, the game's plugins.txt says which are on, the game reads loose files through it; settings
    keep the list (also while another source is chosen); Save of a new plugin goes into the marked folder and nothing
    into Data; no folder marked = refused with how; Play here refused before anything; a job reopens it from spec()."""
    import datafolders
    import edits
    import espwrite
    import home
    import playtest
    import server
    data = gamedata.find_data_dir()
    out, a, b, w, junk = _made_up()
    lo = datafolders.Folders(data, [a, b, w], w, [('SkyforgeFolderB.esp', True)])
    assert [n for n, _f in lo.layers()] == ['Data folder', 'Folder A', 'Folder B', 'New Work']
    assert lo.plugin_path('SkyforgeFolderA.esp') == os.path.join(a, 'SkyforgeFolderA.esp')
    assert lo.who('textures\\skyforgetest\\probe.dds') == 'Folder B'           # (the later folder wins)
    assert lo.who('meshes/skyforgetest/only_a.nif') == 'Folder A'
    assert lo.who('Skyrim.esm') == 'Data folder'
    listed = dict(lo.listed())
    assert listed['Skyrim.esm'] and listed['SkyforgeFolderB.esp'] and not listed['SkyforgeFolderA.esp']
    files = server.data_files(data, lo)
    row = next(f for f in files if f['name'] == 'SkyforgeFolderB.esp')
    assert row['on'] and row['mod'] == 'Folder B' and row['path'] == os.path.join(b, 'SkyforgeFolderB.esp')
    s = lo.summary()
    assert s['write_label'] == 'New Work' and [r['plugins'] for r in s['folders']] == [1, 1, 0], s
    again = datafolders.reopen(lo.spec())
    assert again.layers() == lo.layers() and again.write == lo.write
    gone = datafolders.Folders(data, [a, os.path.join(out, 'unplugged')], None)
    assert len(gone.layers()) == 2 and gone.summary()['folders'][1]['missing']
    # the game through it: plugins from their folders, loose files through the layers
    gd = gamedata.GameData(data, [os.path.join(data, 'Skyrim.esm'), lo.plugin_path('SkyforgeFolderA.esp'),
                                  lo.plugin_path('SkyforgeFolderB.esp')])
    gd.view = lo
    assert gd.names[-2:] == ['skyforgefoldera.esp', 'skyforgefolderb.esp']
    assert gd.read_file('textures\\skyforgetest\\probe.dds') == b'from B'
    # File › Data's choice, kept in the settings (a made-up settings file)
    keep = (home.SETTINGS, home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME,
            server.load, playtest.start)
    home.SETTINGS = os.path.join(out, 'skyforge_settings.json')
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        server.set_source(None, {'list': [a, b, w], 'write': w})
        c = server.source_choice()
        assert c == {'folders': [a, b, w], 'write': w}, c
        cur = server.current_loadout()
        assert cur.kind == 'folders' and cur.write == w
        try:
            server.set_source(None, {'list': [a, b, w, junk], 'write': w})
            raise AssertionError('a folder not laid out as Data was taken')
        except ValueError as e:
            assert 'Inner Mod' in str(e)
        server.set_source(None)                         # (back to Data alone: the list is kept for next time)
        assert server.source_choice() is None and server._saved_folders()['list'] == [a, b, w]
        assert server.source_summary()['saved_folders'] == {'list': [a, b, w], 'write': w}
        server.set_source(None, {'list': [a, b, w], 'write': w})
        # Save: a new plugin into the marked folder, nothing into Data
        before = set(os.listdir(data))
        server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME = gd, edits.Edits(), lo, None, None
        server.load = lambda *a, **k: None
        assert server._save_dir('SkyforgeFolderA.esp') == (a, None)        # (an existing plugin: where it is)
        place = server.script_place()
        assert place['root'] == w and place['label'] == 'New Work' and not place['make']
        assert server.state()['folders'] == {'n': 3, 'write': 'New Work'} and server.state()['mo2'] is None
        got = server.save({'name': 'SkyforgeFolderNew.esp'})
        assert os.path.isfile(os.path.join(w, 'SkyforgeFolderNew.esp')) and 'mo2' not in got, got
        # an existing plugin: saved where it is (its folder), its old copy in backups
        server.ACTIVE = 'SkyforgeFolderA.esp'
        got = server.save({})
        assert got['active'] == 'SkyforgeFolderA.esp' and os.path.dirname(got['path']) == a, got
        assert not os.path.exists(os.path.join(w, 'SkyforgeFolderA.esp'))
        assert set(os.listdir(data)) == before, 'something was written into the real Data folder'
        server.ACTIVE = None
        # no folder marked for new plugins: Save and scripts refused, saying how
        server.LOADOUT = datafolders.Folders(data, [a, b, w], None)
        try:
            server._save_dir('SkyforgeOther.esp')
            raise AssertionError('saved with no folder marked')
        except espwrite.CantSave as e:
            assert 'Folders' in str(e)
        server.NEW_NAME = 'SkyforgeOther.esp'
        place = server.script_place()
        try:
            place['make']()
            raise AssertionError('a script would have gone somewhere unmarked')
        except ValueError:
            pass
        # Play here: refused before anything happens (playtest.start must never be reached here)

        def never(*a, **k):
            raise AssertionError('Play here went ahead')
        playtest.start = never
        try:
            server.play({'mode': 'here'})
            raise AssertionError('Play here went ahead')
        except playtest.CantPlay as e:
            assert 'mod manager' in str(e)
    finally:
        (home.SETTINGS, home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME,
         server.load, playtest.start) = keep
        server.STATE['loading'] = False
        for p in gd.plugins[1:]:
            p.close()

"""Extra data folders (datafolders.py; File › Data's "Data and extra folders"), on made-up folders in a temp directory
only: the real Data folder is read, never written. Imported by tests/run.py."""
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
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
    into Data; no folder marked = Data; Load order lists the folders' plugins; Play here hands the folders, read
    afresh, to playtest.start; a job reopens it from spec()."""
    import datafolders
    import edits
    import espwrite
    import home
    import loadorder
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
        # (the Data folders tab: adding turns them on by itself, emptying the list is Data alone, nothing kept)
        server.set_source(None, {'list': [a], 'write': None})
        assert server.source_choice() == {'folders': [a], 'write': None}
        server.set_source(None, {'list': [], 'write': a})
        assert server.source_choice() is None and server._saved_folders() == {'list': [], 'write': None, 'on': False}
        assert server.current_loadout() is None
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
        # no folder marked for new plugins: Data, as without extra folders (nothing saved here: it's the real Data)
        server.LOADOUT = datafolders.Folders(data, [a, b, w], None)
        assert server._save_dir('SkyforgeOther.esp') == (data, None)
        assert server.LOADOUT.summary()['write_label'] == 'Data folder'
        assert server.state()['folders'] == {'n': 3, 'write': 'Data folder'}
        server.NEW_NAME = 'SkyforgeOther.esp'
        place = server.script_place()
        assert place['root'] == data and not place['make']
        # a marked folder that's gone: refused, saying which
        server.LOADOUT = datafolders.Folders(data, [a, b, os.path.join(out, 'unplugged')], os.path.join(out, 'unplugged'))
        server.LOADOUT.write = os.path.join(out, 'unplugged')
        try:
            server._save_dir('SkyforgeOther.esp')
            raise AssertionError('saved into a folder that is gone')
        except espwrite.CantSave as e:
            assert 'unplugged' in str(e)
        server.NEW_NAME = None
        # Load order: the game's plugins.txt (only read here), the folders' plugins listed with their folder
        rows = {r['name']: r for r in loadorder.read(data, None, lo)['plugins']}
        assert rows['SkyforgeFolderB.esp']['folder'] == 'Folder B' and not rows['SkyforgeFolderB.esp']['missing']
        assert rows['Skyrim.esm']['folder'] is None
        # Play here: the folders, read afresh, go to playtest.start to be laid into Data (the game isn't started)
        server.LOADOUT = lo
        seen = {}

        def fake_start(*a, **k):
            seen.update(k)
            return {'via': 'test'}
        playtest.start = fake_start
        server.play({'mode': 'open'})
        assert seen['lay'].kind == 'folders' and seen['lay'] is not lo and seen['lay'].layers() == lo.layers()
    finally:
        (home.SETTINGS, home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME,
         server.load, playtest.start) = keep
        server.STATE['loading'] = False
        for p in gd.plugins[1:]:
            p.close()


def test_data_folders_play():
    """Play here's laying of the folders into Data, on a made-up Data folder: hard links in, a file of Data's own a
    folder covers set aside (never overwritten), all taken away after, Data exactly as it was; a take-back after a
    start cut short leaves Data's own alone. Then playtest.start and restore end to end, with the game, Skyrim.ini and
    plugins.txt all made-up (nothing is launched)."""
    import datafolders
    import home
    import mo2
    import playtest
    out, a, b, w, _junk = _made_up()
    _put(os.path.join(a, 'scripts', 'SkyforgeTest.pex'), b'a compiled script')
    data = os.path.join(out, 'Game', 'Data')
    os.makedirs(os.path.join(data, 'textures', 'skyforgetest'))
    with open(os.path.join(data, 'Skyrim.esm'), 'wb') as f:
        f.write(b'not really')
    with open(os.path.join(data, 'textures', 'skyforgetest', 'probe.dds'), 'wb') as f:
        f.write(b'Data\'s own')

    def snapshot():
        got = {}
        for d, _dirs, files in os.walk(data):
            got[os.path.relpath(d, data)] = None
            for fn in files:
                with open(os.path.join(d, fn), 'rb') as f:
                    got[os.path.relpath(os.path.join(d, fn), data)] = f.read()
        return got
    before = snapshot()
    lo = datafolders.Folders(data, [a, b, w], None)
    noted = []
    rec = datafolders.lay(lo, noted.append)
    assert noted and noted[0] is rec and rec['copied'] == 0, rec
    probe = os.path.join(data, 'textures', 'skyforgetest', 'probe.dds')
    with open(probe, 'rb') as f:
        assert f.read() == b'from B'                                 # (the later folder wins, as in Skyforge)
    assert os.path.exists(probe + mo2.HIDDEN)                        # (Data's own, set aside)
    assert os.path.samefile(os.path.join(data, 'SkyforgeFolderA.esp'), os.path.join(a, 'SkyforgeFolderA.esp'))
    assert os.path.isfile(os.path.join(data, 'meshes', 'skyforgetest', 'only_a.nif'))
    # a folder Data hasn't got, from one extra folder: one junction; where Skyforge writes (Scripts): file by file
    assert rec['junctions'] == [os.path.join('meshes', 'skyforgetest')], rec['junctions']
    assert os.path.join('scripts', 'SkyforgeTest.pex') in rec['laid']
    assert not datafolders._is_link_dir(os.path.join(data, 'scripts'))
    datafolders.take_back(rec)
    assert snapshot() == before
    assert os.path.isfile(os.path.join(a, 'meshes', 'skyforgetest', 'only_a.nif'))   # (only the junction went)
    assert os.path.isfile(os.path.join(a, 'SkyforgeFolderA.esp'))   # (the folders keep their files)
    datafolders.take_back(rec)                                       # (twice: nothing more happens)
    assert snapshot() == before
    # cut short after noting, before anything was set aside: Data's own file stays
    rec2 = {'data': data, 'laid': rec['laid'], 'hidden': rec['hidden'], 'dirs': rec['dirs'], 'copied': 0}
    datafolders.take_back(rec2)
    assert snapshot() == before
    # playtest.start and restore, every outside file made-up
    keep = (playtest.RESTORE, playtest.ini_path, playtest.plugins_txt, playtest.launch, playtest.game_running,
            playtest._watch, home.BACKUPS, dict(playtest.STATE))
    ini, ptxt = os.path.join(out, 'Skyrim.ini'), os.path.join(out, 'plugins.txt')
    with open(ini, 'w') as f:
        f.write('[General]\n')
    with open(ptxt, 'w') as f:
        f.write('*SkyforgeFolderB.esp\n')
    try:
        playtest.RESTORE = os.path.join(out, 'play-restore.json')
        playtest.ini_path, playtest.plugins_txt = (lambda: ini), (lambda: ptxt)
        playtest.launch = lambda gdir, data_dir=None: 'test'
        playtest.game_running = lambda: False
        playtest._watch = lambda: None
        home.BACKUPS = os.path.join(out, 'backups')
        got = playtest.start(None, data, 'SkyforgeFolderA.esp', 'open', lay=datafolders.Folders(data, [a, b, w]))
        assert got['laid']['files'] == len(rec['laid']) and os.path.exists(playtest.RESTORE), got
        with open(ptxt) as f:
            assert '*SkyforgeFolderA.esp' in f.read()                # (on: it's in Data now, for the game)
        with open(probe, 'rb') as f:
            assert f.read() == b'from B'
        assert playtest.restore()
        assert snapshot() == before and not os.path.exists(playtest.RESTORE)
        with open(ptxt) as f:
            assert f.read() == '*SkyforgeFolderB.esp\n'
        # (working on B, whose master A is a mod's file from an extra folder: A is switched on too, before B; a mod's
        # data master left off had left a mod's plugin without it, 6 Dec 2026)
        import tes4

        class _GD:
            plugins = [tes4.PluginFile(os.path.join(b, 'SkyforgeFolderB.esp'), held=True)]
        with open(ptxt, 'w') as f:
            f.write('SkyforgeFolderA.esp\n')
        playtest.start(_GD(), data, 'SkyforgeFolderB.esp', 'open', lay=datafolders.Folders(data, [a, b, w]))
        with open(ptxt) as f:
            lines = f.read().split()
        assert '*SkyforgeFolderA.esp' in lines and '*SkyforgeFolderB.esp' in lines, lines
        assert lines.index('*SkyforgeFolderA.esp') < lines.index('*SkyforgeFolderB.esp'), lines
        assert playtest.restore()
        with open(ptxt) as f:
            assert f.read() == 'SkyforgeFolderA.esp\n'
        assert snapshot() == before
    finally:
        (playtest.RESTORE, playtest.ini_path, playtest.plugins_txt, playtest.launch, playtest.game_running,
         playtest._watch, home.BACKUPS, state) = keep
        playtest.STATE.clear()
        playtest.STATE.update(state)


def test_every_learner_job_takes_extra_folders():
    """A background learner (dungeons, the joints' provers, the survey, land, towns) is given the load order as
    lo.spec(), which an MO2 profile and extra data folders both have: New dungeon's learner took lo.instance (MO2
    only), so with extra data folders it refused with "'Folders' object has no attribute 'instance'" (6 Dec 2026)."""
    import inspect
    import dungeonserve
    import landserve
    import learnserve
    import townserve
    for mod in (dungeonserve, landserve, learnserve, townserve):
        src = inspect.getsource(mod)
        assert 'lo.instance' not in src, mod.__name__
        for line in src.splitlines():
            if "'mo2':" in line and 'lo' in line:
                assert 'lo.spec()' in line, (mod.__name__, line.strip())

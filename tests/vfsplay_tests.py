"""Play through a Mod Organizer 2 profile without MO2 (vfsplay.py, playtest.start_vfs): the profile's mods laid over
the game by MO2's own usvfs. Never starts Skyrim: the "program" is a command window that writes down what it sees.
Everything is a made-up instance, game folder, Documents and AppData in a temp folder; the real ones are checked
untouched. Needs MO2's usvfs_x64.dll on this PC (skipped, saying so, when there's none)."""
import json
import os

from quietpc import quiet_pc
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))


def _put(root, rel, text):
    p = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)
    return p


def _made_up(out, cmd_args):
    """A game folder, an MO2 instance (two mods, one off, overwrite, profile P) whose one executable is cmd.exe."""
    game = os.path.join(out, 'Game')
    data = os.path.join(game, 'Data')
    _put(out, 'Game/Data/Skyrim.esm', 'x')
    _put(out, 'Game/SkyrimSE.exe', 'MZ')
    _put(out, 'Game/Data/meshes/base.nif', 'base')
    inst = os.path.join(out, 'MO2')
    cmd = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'cmd.exe')
    _put(out, 'MO2/ModOrganizer.ini', '[General]\ngameName=Skyrim Special Edition\ngamePath=%s\nselected_profile=P\n\n'
         '[customExecutables]\nsize=1\n1\\title=Look\n1\\binary=%s\n1\\arguments=%s\n1\\workingDirectory=%s\n'
         % (game.replace('\\', '/'), cmd.replace('\\', '/'), cmd_args.replace('"', '\\"'), out.replace('\\', '/')))
    _put(out, 'MO2/mods/ModA/meshes/a.nif', 'from A')
    _put(out, 'MO2/mods/ModA/ModA.esp', 'esp')
    _put(out, 'MO2/mods/ModB/meshes/a.nif', 'from B')
    _put(out, 'MO2/mods/Off/meshes/off.nif', 'off')
    os.makedirs(os.path.join(inst, 'overwrite'), exist_ok=True)
    _put(out, 'MO2/profiles/P/modlist.txt', '+ModB\n-Off\n+ModA\n')
    _put(out, 'MO2/profiles/P/plugins.txt', '*ModA.esp\n')
    _put(out, 'MO2/profiles/P/loadorder.txt', 'ModA.esp\n')
    _put(out, 'MO2/profiles/P/settings.ini', '[General]\nLocalSaves=false\nLocalSettings=false\n')
    _put(out, 'AppData/Skyrim Special Edition/plugins.txt', '*RealOne.esp\n')
    _put(out, 'Docs/My Games/Skyrim Special Edition/SkyrimCustom.ini', '[Display]\nfGamma=1.0\n')
    _put(out, 'Docs/My Games/Skyrim Special Edition/Skyrim.ini', '[Display]\nfShadow=2.0\n')
    return game, data, inst


def _usvfs():
    import vfsplay
    return vfsplay.find_usvfs()


def test_vfs_links_and_executables():
    """What's laid over what, in usvfs's order (later wins): the mods that are on, lowest priority first, overwrite
    last (taking new files); the profile's plugins.txt and loadorder.txt over the game's own; Play here's copies
    instead when given; the profile's INIs and saves only when it keeps its own. No usvfs needed."""
    import mo2
    import vfsplay
    out = tempfile.mkdtemp(prefix='skyforge-vfs-')
    game, data, inst = _made_up(out, '/c echo')
    lo = mo2.Loadout(mo2.Instance(inst), 'P')
    la, mg = os.path.join(out, 'AppData'), os.path.join(out, 'Docs', 'My Games', 'Skyrim Special Edition')
    old = os.environ.get('SKYFORGE_EDITION')
    os.environ['SKYFORGE_EDITION'] = 'steam'
    try:
        L = vfsplay.links(lo, data, la, mg)
        dirs = [(os.path.basename(s), f) for s, d, f, isdir in L if isdir]
        assert dirs == [('ModA', vfsplay.LINKFLAG_RECURSIVE), ('ModB', vfsplay.LINKFLAG_RECURSIVE),
                        ('overwrite', vfsplay.LINKFLAG_RECURSIVE | vfsplay.LINKFLAG_CREATETARGET)], dirs
        files = {os.path.basename(d): s for s, d, f, isdir in L if not isdir}
        assert files['plugins.txt'].endswith(os.path.join('P', 'plugins.txt')) and 'loadorder.txt' in files
        assert not [d for s, d, f, isdir in L if 'My Games' in d], 'no INIs: the profile keeps none of its own'
        mine = _put(out, 'mine/plugins.txt', '*x\n')
        ini = _put(out, 'mine/Skyrim.ini', '[General]\n')
        L2 = vfsplay.links(lo, data, la, mg, [(ini, os.path.join(data, 'z.esp'))], mine, ini)
        f2 = {d: s for s, d, f, isdir in L2 if not isdir}
        assert f2[os.path.join(la, 'Skyrim Special Edition', 'plugins.txt')] == mine
        assert f2[os.path.join(mg, 'Skyrim.ini')] == ini and f2[os.path.join(data, 'z.esp')] == ini
        _put(out, 'MO2/profiles/P/settings.ini', '[General]\nLocalSaves=true\nLocalSettings=true\n')
        _put(out, 'MO2/profiles/P/skyrim.ini', '[General]\n')
        L3 = vfsplay.links(lo, data, la, mg)
        assert any(d == os.path.join(mg, 'Skyrim.ini') for s, d, f, i in L3)
        assert any(d == os.path.join(mg, 'Saves') and i for s, d, f, i in L3)
    finally:
        if old is None:
            os.environ.pop('SKYFORGE_EDITION', None)
        else:
            os.environ['SKYFORGE_EDITION'] = old
    ex = vfsplay.executables(mo2.Instance(inst))
    assert ex and ex[0]['title'] == 'Look' and ex[0]['binary'].lower().endswith('cmd.exe')


@quiet_pc
def test_play_here_through_mo2_layers():
    """Play here through the profile, MO2 not running and not needed: the program (a command window standing in for
    SKSE) sees the profile's mods in Data (the higher one winning), Skyforge Play.esp there too, the profile's
    plugins.txt with it switched on at the end, and the starting cell in SkyrimCustom.ini; what it writes into
    Data lands in overwrite. The real Data, plugins.txt and SkyrimCustom.ini are as they were."""
    if not _usvfs():
        print('    (no Mod Organizer 2 usvfs_x64.dll on this PC: skipped)')
        return
    import edits
    import gamedata
    import mo2
    import playtest
    import home
    import vfsplay
    out = tempfile.mkdtemp(prefix='skyforge-vfs-')
    seen = os.path.join(out, 'seen.txt')
    game, data, inst = _made_up(out, '')
    la = os.path.join(out, 'AppData')
    docs = os.path.join(out, 'Docs')
    mg = os.path.join(docs, 'My Games', 'Skyrim Special Edition')
    args = ('/c dir /b /s "%s" > "%s" & type "%s\\meshes\\a.nif" >> "%s" & echo. >> "%s" & '
            'type "%s\\Skyrim Special Edition\\plugins.txt" >> "%s" & type "%s\\Skyrim.ini" >> "%s" & '
            'echo made> "%s\\made.txt"') % (data, seen, data, seen, seen, la, seen, mg, seen, data)
    lo = mo2.Loadout(mo2.Instance(inst), 'P')
    lo.data_dir = data
    exe = vfsplay.executables(lo.instance)[0]
    exe['arguments'] = args
    env = {'SKYFORGE_DOCUMENTS': docs, 'SKYFORGE_LOCALAPPDATA': la, 'SKYFORGE_EDITION': 'steam'}
    keep_env = {k: os.environ.get(k) for k in env}
    keep_home = home.HOME
    os.environ.update(env)
    home.HOME = os.path.join(out, 'home')
    gd = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
    try:
        cell = next(c for c in gd.interiors if gd.edid(c) == 'WhiterunBreezehome')
        got = playtest.start_vfs(gd, data, lo, exe, None, None, 'here', cell, [0.0, 0.0, 64.0, 0.0], None,
                                 {}, edits.Edits())
        assert 'Look' in got['via'] and 'P' in got['via'], got
        t0 = time.time()
        while playtest.STATE['running'] and time.time() - t0 < 60:
            time.sleep(0.5)
        assert not playtest.STATE['running'], 'the helper ends with the program'
        text = open(seen, encoding='utf-8', errors='replace').read()
        assert 'ModA.esp' in text and 'off.nif' not in text, text
        assert 'Skyforge Play.esp' in text, 'the play plugin is in Data for the program'
        assert 'from B' in text, 'the higher mod wins'
        lines = [ln.strip() for ln in text.splitlines()]
        assert '*ModA.esp' in lines and '*Skyforge Play.esp' in lines
        assert lines.index('*Skyforge Play.esp') > lines.index('*ModA.esp')
        assert 'sStartingCell=WhiterunBreezehome' in text and 'fShadow=2.0' in text, text
        assert os.path.isfile(os.path.join(inst, 'overwrite', 'made.txt'))
        assert sorted(os.listdir(data)) == ['Skyrim.esm', 'meshes']
        assert open(os.path.join(la, 'Skyrim Special Edition', 'plugins.txt')).read() == '*RealOne.esp\n'
        assert open(os.path.join(mg, 'SkyrimCustom.ini')).read() == '[Display]\nfGamma=1.0\n'
        assert open(os.path.join(mg, 'Skyrim.ini')).read() == '[Display]\nfShadow=2.0\n', 'the real Skyrim.ini untouched'
    finally:
        for p in gd.plugins:
            p.close()
        home.HOME = keep_home
        for k, v in keep_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_play_needs_steam_running():
    """Steam's copy started by SKSE or in an MO2 profile's layers needs Steam running first: with it closed the game
    restarts through Steam's own launcher, without SKSE, the mods or the play plugin (the owner, 1 Dec 2026). Play
    says so before changing anything; both starts ask it; Steam caught in the layers doesn't keep Play locked."""
    import inspect
    import hostos
    import playtest
    import vfsplay
    real, ed = hostos.running, os.environ.get('SKYFORGE_EDITION')
    try:
        os.environ['SKYFORGE_EDITION'] = 'steam'
        hostos.running = lambda exe: False
        try:
            playtest.need_steam(None)
            raise AssertionError('started without Steam')
        except playtest.CantPlay as e:
            assert 'Steam' in str(e)
        hostos.running = lambda exe: exe == 'steam.exe'
        playtest.need_steam(None)
        os.environ['SKYFORGE_EDITION'] = 'gog'
        hostos.running = lambda exe: False
        playtest.need_steam(None)                   # (GOG's and Epic's copies don't need Steam)
    finally:
        hostos.running = real
        if ed is None:
            os.environ.pop('SKYFORGE_EDITION', None)
        else:
            os.environ['SKYFORGE_EDITION'] = ed
    assert 'need_steam(' in inspect.getsource(playtest.start_vfs) and 'need_steam(' in inspect.getsource(playtest.start)
    assert 'steam.exe' in vfsplay.NOT_GAME and vfsplay._is_game(os.getpid())


@quiet_pc
def test_play_here_through_mo2_itself():
    """Play here with an MO2 profile goes through MO2's own start (`ModOrganizer.exe -i <instance> -p <profile> run -e
    <executable>`, MO2 2.5's command line): the play plugin is laid in the instance's overwrite, the profile's
    plugins.txt and loadorder.txt get the active file and the play plugin switched on, sStartingCell goes into the INI
    the profile hands the game; everything is written down first and put back byte for byte afterwards (overwrite
    itself kept). Refused, saying why, while MO2 is open or when the plugin's mod is switched off. A made-up instance;
    nothing is started (the start is caught)."""
    import edits
    import gamedata
    import home
    import mo2
    import playtest
    import vfsplay
    out = tempfile.mkdtemp(prefix='skyforge-mo2run-')
    game, data, inst = _made_up(out, '')
    la, docs = os.path.join(out, 'AppData'), os.path.join(out, 'Docs')
    mg = os.path.join(docs, 'My Games', 'Skyrim Special Edition')
    lo = mo2.Loadout(mo2.Instance(inst), 'P')
    exe = vfsplay.executables(lo.instance)[0]
    prog = _put(out, 'MO2prog/ModOrganizer.exe', 'MZ')
    started = []
    keep = (playtest.mo2_program, playtest.subprocess.Popen, playtest._watch_mo2, home.HOME,
            {k: os.environ.get(k) for k in ('SKYFORGE_DOCUMENTS', 'SKYFORGE_LOCALAPPDATA', 'SKYFORGE_EDITION')})
    playtest.mo2_program = lambda instance: prog
    playtest.subprocess.Popen = lambda cmd, **kw: started.append(cmd)
    playtest._watch_mo2 = lambda: None
    home.HOME = os.path.join(out, 'home')
    os.environ.update(SKYFORGE_DOCUMENTS=docs, SKYFORGE_LOCALAPPDATA=la, SKYFORGE_EDITION='steam')
    playtest.RESTORE, keep_restore = os.path.join(out, 'home', 'play-restore.json'), playtest.RESTORE
    os.makedirs(os.path.join(out, 'home'), exist_ok=True)
    _put(out, 'Docs/My Games/Skyrim Special Edition/Skyrim.ini', '[Display]\nfGamma=1.0\n')
    before = {p: open(p, 'rb').read() for p in (os.path.join(inst, 'profiles', 'P', 'plugins.txt'),
                                                os.path.join(inst, 'profiles', 'P', 'loadorder.txt'),
                                                os.path.join(mg, 'Skyrim.ini'), os.path.join(mg, 'SkyrimCustom.ini'))}
    gd = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
    try:
        cell = next(c for c in gd.interiors if gd.edid(c) == 'WhiterunBreezehome')
        active = os.path.join(inst, 'mods', 'ModA', 'ModA.esp')
        got = playtest.start_mo2(gd, data, lo, exe, 'ModA.esp', active, 'here', cell, [0.0, 0.0, 64.0, 0.0], None,
                                 {}, edits.Edits())
        assert started == [[prog, '-i', 'MO2', '-p', 'P', 'run', '-e', 'Look']], started
        assert 'Mod Organizer 2' in got['via']
        over = os.path.join(inst, 'overwrite')
        assert os.path.isfile(os.path.join(over, 'Skyforge Play.esp'))
        pl = open(os.path.join(inst, 'profiles', 'P', 'plugins.txt'), encoding='utf-8').read().splitlines()
        assert pl == ['*ModA.esp', '*Skyforge Play.esp'], pl
        lo2 = open(os.path.join(inst, 'profiles', 'P', 'loadorder.txt'), encoding='utf-8').read().splitlines()
        assert lo2 == ['ModA.esp', 'Skyforge Play.esp'], lo2
        ini = open(os.path.join(mg, 'Skyrim.ini'), encoding='latin-1').read()
        assert 'sStartingCell=WhiterunBreezehome' in ini and 'fGamma=1.0' in ini, ini
        assert os.path.isfile(playtest.RESTORE)
        playtest.restore()
        for p, b in before.items():
            assert open(p, 'rb').read() == b, p
        assert os.path.isdir(over) and not os.listdir(over), os.listdir(over)
        # (refused while MO2 is open, and when the plugin's mod is switched off)
        mo2.mo2_running = lambda: True
        try:
            playtest.start_mo2(gd, data, lo, exe, None, None, 'here', cell, [0.0, 0.0, 64.0, 0.0], None, {}, None)
            raise AssertionError('started with MO2 open')
        except playtest.CantPlay as e:
            assert 'Mod Organizer 2 is open' in str(e)
        mo2.mo2_running = lambda: False
        off = _put(out, 'MO2/mods/Off/Off.esp', 'esp')
        try:
            playtest.start_mo2(gd, data, lo, exe, 'Off.esp', off, 'here', cell, [0.0, 0.0, 64.0, 0.0], None, {}, None)
            raise AssertionError('started without the plugin')
        except playtest.CantPlay as e:
            assert "isn't switched on" in str(e)
        assert not started[1:] and not os.path.exists(playtest.RESTORE)
    finally:
        for p in gd.plugins:
            p.close()
        playtest.mo2_program, playtest.subprocess.Popen, playtest._watch_mo2, home.HOME, env = keep
        playtest.RESTORE = keep_restore
        playtest.STATE.update(running=False, phase='')
        for k, v in env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_play_through_a_profile_needs_no_mo2():
    """The owner's wish from the start: a profile's mods with MO2 neither opened nor needed. Play uses Skyforge's own
    layers (start_vfs) whenever MO2's usvfs library is found, MO2's own start (start_mo2) only when it isn't; and the
    Play button's tooltip says which (tried in the game, 1 Dec 2026: Play here arrived in the test house)."""
    import inspect
    import server
    src = inspect.getsource(server.play)
    assert 'playtest.start_vfs if vfsplay.find_usvfs(lo.instance) else playtest.start_mo2' in src, src
    how = inspect.getsource(server.play_how)
    assert 'MO2 itself not' in how and 'find_usvfs' in how


@quiet_pc
def test_play_through_mo2_with_root_builder():
    """Root Builder (a tester, 6 Dec 2026: "will it actually read ... even SKSE plugins?"): each switched-on mod's Root
    folder reaches the game's folder for the run. Programs and libraries are linked there (usvfs can't start a program
    that's only in a layer: error 2), the higher mod winning, never over the game folder's own files, and taken away
    when the game closes; the rest (ENB's ini, its shader folder) is laid over by usvfs. A switched-off mod's Root
    doesn't come. A file changed since it was linked is left alone."""
    import mo2
    import playtest
    import home
    import vfsplay
    out = tempfile.mkdtemp(prefix='skyforge-vfs-')
    game, data, inst = _made_up(out, '')
    _put(out, 'MO2/mods/ModA/Root/d3d11.dll', 'A dll')
    _put(out, 'MO2/mods/ModA/Root/enbseries.ini', 'enb from A')
    _put(out, 'MO2/mods/ModA/Root/enbseries/effect.fx', 'fx')
    _put(out, 'MO2/mods/ModA/Root/SkyrimSE.exe', 'not the game')
    _put(out, 'MO2/mods/ModB/root/d3d11.dll', 'B dll')
    _put(out, 'MO2/mods/ModB/root/tools/helper.dll', 'helper')
    _put(out, 'MO2/mods/Off/Root/off.dll', 'off')
    lo = mo2.Loadout(mo2.Instance(inst), 'P')
    lo.data_dir = data
    lay, linked, names = vfsplay.root_plan(lo, game)
    assert names == ['ModA', 'ModB'], names
    assert [os.path.basename(os.path.dirname(s)) for s, d, f, i in lay] == ['ModA', 'ModB'] and all(d == game for s, d, f, i in lay)
    want = {os.path.join(game, 'd3d11.dll'): os.path.join(inst, 'mods', 'ModB', 'root', 'd3d11.dll'),
            os.path.join(game, 'tools', 'helper.dll'): os.path.join(inst, 'mods', 'ModB', 'root', 'tools', 'helper.dll')}
    assert linked == want, linked                   # (the game's own SkyrimSE.exe kept; the ini laid, not linked)
    la, mg = os.path.join(out, 'AppData'), os.path.join(out, 'Docs', 'My Games', 'Skyrim Special Edition')
    assert any(d == game and s.endswith(os.path.join('ModA', 'Root')) for s, d, f, i in vfsplay.links(lo, data, la, mg))
    keep_home = home.HOME
    home.HOME = os.path.join(out, 'home')
    try:
        # (placed and taken away; a file someone changed since is left)
        made = playtest.root_links_place(linked)
        assert len(made) == 2 and open(os.path.join(game, 'd3d11.dll')).read() == 'B dll'
        os.remove(os.path.join(game, 'tools', 'helper.dll'))
        _put(out, 'Game/tools/helper.dll', 'someone else changed it')
        playtest.root_links_remove()
        assert not os.path.exists(os.path.join(game, 'd3d11.dll'))
        assert open(os.path.join(game, 'tools', 'helper.dll')).read() == 'someone else changed it'
        assert not os.path.exists(playtest.root_record())
        assert open(os.path.join(inst, 'mods', 'ModB', 'root', 'd3d11.dll')).read() == 'B dll', 'the mod untouched'
        os.remove(os.path.join(game, 'tools', 'helper.dll'))
        os.rmdir(os.path.join(game, 'tools'))
        # (what the game sees through a real run, when MO2's usvfs is on this PC)
        if not _usvfs():
            print('    (no Mod Organizer 2 usvfs_x64.dll on this PC: the run part skipped)')
            return
        seen = os.path.join(out, 'seen.txt')
        exe = vfsplay.executables(lo.instance)[0]
        exe['arguments'] = ('/c dir /b /s "%s" > "%s" & type "%s\\d3d11.dll" >> "%s" & echo. >> "%s" & '
                            'type "%s\\enbseries.ini" >> "%s"') % (game, seen, game, seen, seen, game, seen)
        env = {'SKYFORGE_DOCUMENTS': os.path.join(out, 'Docs'), 'SKYFORGE_LOCALAPPDATA': la, 'SKYFORGE_EDITION': 'gog'}
        keep_env = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            before = sorted(os.listdir(game))
            got = playtest.start_vfs(None, data, lo, exe, None, None, 'open')
            assert 'Root Builder' in got['via'], got
            t0 = time.time()
            while playtest.STATE['running'] and time.time() - t0 < 60:
                time.sleep(0.5)
            assert not playtest.STATE['running']
            text = open(seen, encoding='utf-8', errors='replace').read()
            assert 'B dll' in text and 'enb from A' in text, text
            assert 'effect.fx' in text and 'off.dll' not in text, text
            assert sorted(os.listdir(game)) == before, ('taken away after the run', os.listdir(game))
            assert not os.path.exists(playtest.root_record())
        finally:
            for k, v in keep_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    finally:
        home.HOME = keep_home


@quiet_pc
def test_play_through_mo2_keeps_the_load_order():
    """A tester, 6 Dec 2026: distant trees showed only when MO2 started the game. Play through a profile's layers had
    taken the active plugin out of its place and put it last: another load-order slot than MO2 gives it (tree LOD
    names forms by slot; plugins after it shifted; which plugin wins changed). Now it's switched on where it stands,
    only the play plugin is added at the end."""
    if not _usvfs():
        print('    (no Mod Organizer 2 usvfs_x64.dll on this PC: skipped)')
        return
    import mo2
    import playtest
    import home
    import vfsplay
    out = tempfile.mkdtemp(prefix='skyforge-vfs-')
    seen = os.path.join(out, 'seen.txt')
    game, data, inst = _made_up(out, '')
    la = os.path.join(out, 'AppData')
    _put(out, 'MO2/mods/ModA/Early.esp', 'e')
    _put(out, 'MO2/mods/ModA/Mine.esp', 'm')
    _put(out, 'MO2/mods/ModA/Late.esp', 'l')
    _put(out, 'MO2/profiles/P/plugins.txt', '*Early.esp\n*Mine.esp\n*Late.esp\n')
    lo = mo2.Loadout(mo2.Instance(inst), 'P')
    lo.data_dir = data
    exe = vfsplay.executables(lo.instance)[0]
    exe['arguments'] = '/c type "%s\\Skyrim Special Edition\\plugins.txt" > "%s"' % (la, seen)
    env = {'SKYFORGE_DOCUMENTS': os.path.join(out, 'Docs'), 'SKYFORGE_LOCALAPPDATA': la, 'SKYFORGE_EDITION': 'steam'}
    keep_env = {k: os.environ.get(k) for k in env}
    keep_home = home.HOME
    os.environ.update(env)
    home.HOME = os.path.join(out, 'home')
    try:
        playtest.start_vfs(None, data, lo, exe, 'Mine.esp', os.path.join(inst, 'mods', 'ModA', 'Mine.esp'), 'open')
        t0 = time.time()
        while playtest.STATE['running'] and time.time() - t0 < 60:
            time.sleep(0.5)
        lines = [ln.strip() for ln in open(seen, encoding='utf-8', errors='replace').read().splitlines() if ln.strip()]
        assert lines[:3] == ['*Early.esp', '*Mine.esp', '*Late.esp'], lines
    finally:
        home.HOME = keep_home
        for k, v in keep_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

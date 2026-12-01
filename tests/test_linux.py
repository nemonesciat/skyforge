"""Linux (Skyrim SE under Steam's Proton) path logic, on made-up folder trees: no real Linux, no game, nothing run.
hostos.SYSTEM is switched to 'linux' for each test and put back after. Run alone: py -3 tests/test_linux.py; tests/run.py
picks these up too."""
import contextlib
import os
import shutil
import struct
import sys
import tempfile
import types

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import hostos       # noqa: E402

APPID = '489830'


def _touch(path, data=b''):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def _fwd(p):
    return p.replace('\\', '/')


@contextlib.contextmanager
def linux(which=None):
    """A made-up Linux home (Steam in ~/.local/share/Steam, the game in a second library with its Proton prefix
    there, as Steam lays them out). which: {command: path} that shutil.which finds (nothing else is)."""
    root = tempfile.mkdtemp(prefix='skyforge-linux-')
    home = os.path.join(root, 'home')
    steam = os.path.join(home, '.local', 'share', 'Steam')
    lib2 = os.path.join(root, 'games', 'SteamLibrary')
    _touch(os.path.join(steam, 'steamapps', 'libraryfolders.vdf'), (
        '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"apps"\n\t\t{\n'
        '\t\t\t"489830"\t\t"1"\n\t\t}\n\t}\n}\n' % (_fwd(steam), _fwd(lib2))).encode())
    game = os.path.join(lib2, 'steamapps', 'common', 'Skyrim Special Edition')
    data = os.path.join(game, 'Data')
    _touch(os.path.join(data, 'Skyrim.esm'))
    _touch(os.path.join(game, 'SkyrimSE.exe'))
    cdata = os.path.join(lib2, 'steamapps', 'compatdata', APPID)
    user = os.path.join(cdata, 'pfx', 'drive_c', 'users', 'steamuser')
    _touch(os.path.join(user, 'Documents', 'My Games', 'Skyrim Special Edition', 'Skyrim.ini'), b'[General]\r\n')
    _touch(os.path.join(user, 'AppData', 'Local', 'Skyrim Special Edition', 'plugins.txt'), b'*Mine.esp\r\n')
    proc = os.path.join(root, 'proc')
    os.makedirs(proc)
    import gamedata
    saved = (hostos.SYSTEM, hostos.USER_HOME, hostos.PROC, hostos.shutil.which, os.environ.get('SKYFORGE_DATA'))
    keep_registry = gamedata._registry
    gamedata._registry = lambda *k: None     # (Linux has no Windows registry: this PC's real one once named its game here)
    hostos.SYSTEM, hostos.USER_HOME, hostos.PROC = 'linux', home, proc
    hostos.shutil.which = lambda name: (which or {}).get(name)
    os.environ['SKYFORGE_DATA'] = data
    hostos._LISTS.clear()
    try:
        yield types.SimpleNamespace(root=root, home=home, steam=steam, lib2=lib2, game=game, data=data, cdata=cdata,
                                    user=user, proc=proc)
    finally:
        hostos.SYSTEM, hostos.USER_HOME, hostos.PROC, hostos.shutil.which, env = saved
        gamedata._registry = keep_registry
        if env is None:
            os.environ.pop('SKYFORGE_DATA', None)
        else:
            os.environ['SKYFORGE_DATA'] = env
        hostos._LISTS.clear()
        shutil.rmtree(root, ignore_errors=True)


def _same(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def test_linux_steam_libraries_find_the_game():
    """~/.local/share/Steam and the library its libraryfolders.vdf names; the game found in the second."""
    import gamedata
    with linux() as t:
        libs = hostos.steam_libraries()
        assert any(_same(l, t.steam) for l in libs) and any(_same(l, t.lib2) for l in libs), libs
        assert any(_same(l, t.lib2) for l in gamedata._steam_libraries())
        places = gamedata.looked_in()
        assert any(_same(p, t.game) for p in places), places
        assert _same(gamedata.data_dir_from(places[-1]) or '', t.data)
        os.makedirs(os.path.join(t.home, '.steam'))         # (~/.steam/steam is a link to the same Steam: once)
        assert len(hostos.steam_roots()) == 1


def test_linux_proton_prefix_my_games_and_plugins_txt():
    """My Games, Saves and plugins.txt are inside the game's Proton prefix, found beside the game's library."""
    import playtest
    import loadorder
    with linux() as t:
        assert _same(hostos.compat_data(t.data), t.cdata)
        assert _same(hostos.prefix(t.data), os.path.join(t.cdata, 'pfx'))
        mg = os.path.join(t.user, 'Documents', 'My Games', 'Skyrim Special Edition')
        assert _same(hostos.my_games(t.data), mg)
        assert _same(playtest.ini_path(), os.path.join(mg, 'Skyrim.ini'))          # (SKYFORGE_DATA: the made-up game)
        assert _same(playtest.saves_dir(), os.path.join(mg, 'Saves'))
        pt = os.path.join(t.user, 'AppData', 'Local', 'Skyrim Special Edition', 'plugins.txt')
        assert _same(playtest.plugins_txt(), pt) and _same(loadorder.path(), pt)
        assert open(playtest.plugins_txt()).read().strip() == '*Mine.esp'


def test_linux_older_prefix_layout():
    """Older Wine prefixes: 'My Documents' and 'Local Settings/Application Data'; a lower-cased 'my games'."""
    with linux() as t:
        shutil.rmtree(os.path.join(t.user, 'Documents'))
        shutil.rmtree(os.path.join(t.user, 'AppData'))
        _touch(os.path.join(t.user, 'My Documents', 'my games', 'Skyrim Special Edition', 'Skyrim.ini'))
        _touch(os.path.join(t.user, 'Local Settings', 'Application Data', 'Skyrim Special Edition', 'plugins.txt'))
        hostos._LISTS.clear()
        assert _same(hostos.my_games(t.data), os.path.join(t.user, 'My Documents', 'my games', 'Skyrim Special Edition'))
        assert _same(hostos.local_appdata(t.data), os.path.join(t.user, 'Local Settings', 'Application Data'))


def test_linux_prefix_found_in_another_library():
    """A game folder that isn't under steamapps (copied, or pointed at by hand): the prefix is looked for in every
    library; none at all: My Games falls back to ~/Documents (only something to say, nothing's read there)."""
    with linux() as t:
        other = os.path.join(t.root, 'copy', 'Data')
        _touch(os.path.join(other, 'Skyrim.esm'))
        assert _same(hostos.compat_data(other), t.cdata)
        shutil.rmtree(t.cdata)
        assert hostos.prefix(other) is None
        assert _same(hostos.documents(other), os.path.join(t.home, 'Documents'))


def test_linux_case_insensitive_lookup():
    """Data paths ignore case in the game: records say 'meshes\\clutter\\x.nif', the disk has 'Meshes/Clutter/X.NIF'."""
    import gamedata
    import release
    with linux() as t:
        p = _touch(os.path.join(t.data, 'Meshes', 'Clutter', 'Bucket01.NIF'), b'nif')
        _touch(os.path.join(t.data, 'Scripts', 'MyScript.pex'), b'pex')
        hostos._LISTS.clear()
        assert _same(hostos.ci_path(t.data, 'meshes\\clutter\\bucket01.nif'), p)
        assert _same(hostos.ci_path(t.data, 'MESHES/CLUTTER/BUCKET01.nif'), p)
        assert hostos.ci_path(t.data, 'meshes\\clutter\\nothing.nif') is None
        assert hostos.ci_path(t.data, 'textures\\x.dds') is None
        # (folders that are there keep their spelling; the rest as asked, for writing)
        assert _same(hostos.ci_join(t.data, 'meshes/new/x.nif'), os.path.join(t.data, 'Meshes', 'new', 'x.nif'))
        gd = types.SimpleNamespace(view=None, data_dir=t.data)
        assert _same(gamedata.GameData.loose_path(gd, 'meshes\\clutter\\bucket01.nif'), p)
        assert gamedata.GameData.loose_path(gd, 'meshes\\clutter\\none.nif') is None
        got = release.files(t.data, 'Skyrim.esm', ['myscript'], ['meshes\\clutter\\bucket01.nif'])
        arcs = [a for _p, a in got]
        assert 'meshes/clutter/bucket01.nif' in arcs and 'Scripts/myscript.pex' in arcs, arcs


def test_linux_game_running_from_proc():
    """The game's process is found by its name in /proc (comm, or the command line's first word as Proton gives it)."""
    with linux() as t:
        _touch(os.path.join(t.proc, '17', 'comm'), b'bash\n')
        _touch(os.path.join(t.proc, '17', 'cmdline'), b'/bin/bash\0')
        _touch(os.path.join(t.proc, 'self', 'comm'), b'SkyrimSE.exe\n')        # (not a process number: skipped)
        assert not hostos.running('SkyrimSE.exe')
        _touch(os.path.join(t.proc, '4242', 'comm'), b'wine64-preload\n')
        _touch(os.path.join(t.proc, '4242', 'cmdline'),
               b'Z:\\games\\SteamLibrary\\steamapps\\common\\Skyrim Special Edition\\SkyrimSE.exe\0')
        assert hostos.running('SkyrimSE.exe')
        shutil.rmtree(os.path.join(t.proc, '4242'))
        _touch(os.path.join(t.proc, '99', 'comm'), b'SkyrimSE.exe\n')
        assert hostos.running('skyrimse.exe')
        import playtest
        assert playtest.game_running()
        assert not hostos.running('ModOrganizer.exe')


def _fake_exe(path, ver):
    """A file with a VS_FIXEDFILEINFO for version ver, as Windows programs carry it."""
    ms, ls = ver[0] << 16 | ver[1], ver[2] << 16 | ver[3]
    return _touch(path, b'MZ' + b'\0' * 200 + struct.pack('<IIII', 0xFEEF04BD, 0x10000, ms, ls) + b'\0' * 40)


def test_linux_play_here_launch_plan():
    """Play here off Windows: steam -applaunch 489830; SKSE through the game's Proton when both are there. Nothing is
    started here: launch_plan only says how."""
    import playtest
    with linux({'steam': '/usr/bin/steam', 'xdg-open': '/usr/bin/xdg-open'}) as t:
        how, cmd, why = playtest.launch_plan(t.game, t.data)
        assert how == 'steam' and cmd == ['/usr/bin/steam', '-applaunch', APPID] and why == 'SKSE isn\'t installed', (how, cmd, why)
        _fake_exe(os.path.join(t.game, 'SkyrimSE.exe'), (1, 6, 1170, 0))
        assert playtest.exe_version(os.path.join(t.game, 'SkyrimSE.exe')) == (1, 6, 1170, 0)
        _touch(os.path.join(t.game, 'skse64_loader.exe'))
        how, cmd, why = playtest.launch_plan(t.game, t.data)
        assert how == 'steam' and 'skse64_1_6_1170.dll' in why, why                   # (wrong SKSE for the game)
        _touch(os.path.join(t.game, 'skse64_1_6_1170.dll'))
        how, cmd, why = playtest.launch_plan(t.game, t.data)
        assert how == 'steam' and 'Proton' in why, (how, why)                          # (no Proton to run it)
        proton = _touch(os.path.join(t.steam, 'steamapps', 'common', 'Proton 9.0 (Beta)', 'proton'))
        how, cmd, env = playtest.launch_plan(t.game, t.data)
        assert how == 'skse' and _same(cmd[0], proton) and cmd[1] == 'run' and cmd[2].endswith('skse64_loader.exe'), cmd
        assert _same(env['STEAM_COMPAT_DATA_PATH'], t.cdata) and env['SteamAppId'] == APPID
    with linux({'xdg-open': '/usr/bin/xdg-open'}) as t:
        assert playtest.launch_plan(t.game, t.data)[1] == ['/usr/bin/xdg-open', 'steam://rungameid/' + APPID]
    with linux() as t:
        assert playtest.launch_plan(t.game, t.data)[1] is None


def test_linux_windows_programs_through_proton_or_wine():
    """Proton: the one compatdata's config_info names, else the newest; else Wine in the game's prefix; else none.
    A Windows program sees files as Z:\\ paths."""
    with linux() as t:
        assert hostos.windows_runner(t.data) is None and not hostos.can_run_windows(t.data)
        try:
            hostos.run_windows('x.exe', [], data_dir=t.data)
            raise AssertionError('ran without Proton or Wine')
        except hostos.NoRunner:
            pass
    with linux({'wine': '/usr/bin/wine'}) as t:
        pre, env, name = hostos.windows_runner(t.data)
        assert pre == ['/usr/bin/wine'] and name == 'Wine' and _same(env['WINEPREFIX'], os.path.join(t.cdata, 'pfx'))
    with linux() as t:
        common = os.path.join(t.steam, 'steamapps', 'common')
        _touch(os.path.join(common, 'Proton 8.0', 'proton'))
        newest = _touch(os.path.join(common, 'Proton 9.0', 'proton'))
        assert _same(hostos.find_proton(t.data), newest)
        exp = _touch(os.path.join(common, 'Proton - Experimental', 'proton'))
        assert _same(hostos.find_proton(t.data), exp)
        chosen = os.path.join(common, 'Proton 8.0')
        _touch(os.path.join(t.cdata, 'config_info'), ('8.0-5\n%s/files/share/fonts/\n' % _fwd(chosen)).encode())
        assert _same(hostos.find_proton(t.data), os.path.join(chosen, 'proton'))
        pre, env, name = hostos.windows_runner(t.data)
        assert name == 'Proton' and pre[1] == 'run' and _same(env['STEAM_COMPAT_CLIENT_INSTALL_PATH'], t.steam)
    with linux():
        assert hostos.win_path('/home/me/.cache/x.wav') == 'Z:\\home\\me\\.cache\\x.wav'


def test_linux_papyrus_compiler_and_lips():
    """The CK's compiler and LipGenerator need Proton or Wine off Windows: refused plainly without, run with Z:\\
    paths with. eSpeak NG stands in for Windows' voice, and without it speech is refused (recordings still work)."""
    import scripts
    import voice
    with linux() as t:
        _touch(os.path.join(t.game, 'Papyrus Compiler', 'PapyrusCompiler.exe'))
        _touch(os.path.join(t.data, 'source', 'scripts', 'TESV_Papyrus_Flags.flg'))   # (lower-cased by an unzipper)
        hostos._LISTS.clear()
        w = scripts.where(t.data)
        assert _same(w['source'], os.path.join(t.data, 'source', 'scripts')), w['source']
        assert not scripts.status(t.data)['compiler']
        try:
            scripts.ready(t.data)
            raise AssertionError('ready without a way to run the compiler')
        except scripts.ScriptError as e:
            assert 'Proton or Wine' in str(e)
        args = scripts.compiler_args('MyQuest', ['/g/Data/Scripts/Source', '/g/Data/Source/Scripts'], '/tmp/out')
        assert args == ['MyQuest.psc', '-f=TESV_Papyrus_Flags.flg',
                        '-i=Z:\\g\\Data\\Scripts\\Source;Z:\\g\\Data\\Source\\Scripts', '-o=Z:\\tmp\\out'], args
        lip = os.path.join(t.game, 'Tools', 'LipGen', 'LipGenerator')
        _touch(os.path.join(lip, 'LipGenerator.exe'))
        _touch(os.path.join(lip, 'FonixData.cdf'))
        assert voice.lip_tool(t.game) is None
        assert hostos.speech() is None and hostos.speech_label() == ''
        try:
            voice.speak('Hello', os.path.join(t.root, 'x.wav'))
            raise AssertionError('spoke without eSpeak')
        except voice.VoiceError as e:
            assert 'espeak-ng' in str(e)
    with linux({'wine': '/usr/bin/wine', 'espeak-ng': '/usr/bin/espeak-ng'}) as t:
        _touch(os.path.join(t.game, 'Papyrus Compiler', 'PapyrusCompiler.exe'))
        lip = os.path.join(t.game, 'Tools', 'LipGen', 'LipGenerator')
        _touch(os.path.join(lip, 'LipGenerator.exe'))
        _touch(os.path.join(lip, 'FonixData.cdf'))
        assert scripts.status(t.data)['compiler']
        assert _same(voice.lip_tool(t.game), lip)
        assert hostos.speech_label() == 'eSpeak NG'
        cmd = voice.espeak_command('Hello there', '/tmp/a.wav', female=True)
        assert cmd[0] == '/usr/bin/espeak-ng' and cmd[cmd.index('-w') + 1] == '/tmp/a.wav' and cmd[-1] == 'Hello there'
        assert 'en-us+f3' in cmd


def test_linux_mo2_and_window():
    """MO2 isn't looked for on Linux (a plain note instead); the editor's window: a Chromium-family --app window,
    else xdg-open is left to the caller."""
    import mo2
    with linux({'chromium': '/usr/bin/chromium'}):
        assert mo2.choices() == [] and 'Linux' in mo2.unavailable()
        assert hostos.app_window_command('http://127.0.0.1:8781/') == ['/usr/bin/chromium', '--app=http://127.0.0.1:8781/',
                                                                      '--window-size=1440,900']
    with linux():
        assert hostos.app_window_command('http://127.0.0.1:8781/') is None


def test_windows_paths_unchanged():
    """On Windows the old places stay exactly as they were."""
    if os.name != 'nt':
        return
    import playtest
    import mo2
    assert hostos.windows()
    assert playtest.ini_path() == os.path.join(os.path.expanduser('~'), 'Documents', 'My Games', 'Skyrim Special Edition', 'Skyrim.ini')
    assert playtest.plugins_txt() == os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Skyrim Special Edition', 'plugins.txt')
    assert hostos.my_games() == os.path.dirname(playtest.ini_path())
    assert hostos.win_path('C:\\x') == 'C:\\x' and mo2.unavailable() == '' and hostos.speech() == 'windows'
    assert hostos.ci_join('C:\\a', 'b/c') == os.path.join('C:\\a', 'b', 'c')


if __name__ == '__main__':
    import traceback
    failed = 0
    for k, v in sorted(dict(globals()).items()):
        if k.startswith('test_') and callable(v):
            try:
                v()
                print('ok    ' + k)
            except Exception:
                failed += 1
                print('FAIL  ' + k)
                traceback.print_exc()
    sys.exit(1 if failed else 0)

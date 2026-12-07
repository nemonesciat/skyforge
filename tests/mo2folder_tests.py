"""An MO2 folder given to File › Data › Data folders (a Linux tester, 7 Dec 2026: his mods folder made Skyforge offer only
the first mod in it). Made-up folders only. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _instance(root, game='Skyrim Special Edition', profiles=('Default', 'Survival'), selected='Survival', ini_extra=''):
    inst = os.path.join(root, 'MO2')
    for p in profiles:
        os.makedirs(os.path.join(inst, 'profiles', p), exist_ok=True)
        with open(os.path.join(inst, 'profiles', p, 'modlist.txt'), 'w', encoding='utf-8') as f:
            f.write('+Bodyslide Preset\n+SkyUI\n')
    for mod in ('3BA bodyslide preset chubby 2', 'SkyUI'):
        os.makedirs(os.path.join(inst, 'mods', mod, 'meshes'), exist_ok=True)
    os.makedirs(os.path.join(inst, 'overwrite'), exist_ok=True)
    with open(os.path.join(inst, 'ModOrganizer.ini'), 'w', encoding='utf-8') as f:
        f.write('[General]\ngameName=%s\nselected_profile=@ByteArray(%s)\n%s' % (game, selected, ini_extra))
    return inst


def test_mo2_folder_given_as_a_data_folder():
    """The mods folder and the instance folder are both recognised as MO2's (not 'the first mod inside it'), with the
    instance, its profiles and the one MO2 has selected; another game's MO2 is refused; an ordinary folder of mods
    still gets the old answer. Once loaded, the instance is remembered and its profiles offered under Load from."""
    import datafolders
    import mo2
    root = tempfile.mkdtemp(prefix='skyforge-test-')
    inst = _instance(root)
    for given in (os.path.join(inst, 'mods'), inst):
        got = datafolders.check(given, None, [])
        assert not got['ok'] and got.get('mo2'), got
        assert os.path.normcase(got['mo2']['folder']) == os.path.normcase(inst), got
        assert got['mo2']['profile'] == 'Survival' and got['mo2']['profiles'] == ['Default', 'Survival'], got
        assert not got.get('inside'), got                          # (no longer "Use that one" for the first mod)
        assert 'Mod Organizer 2' in got['why'], got
    # a mod inside it is still an ordinary data folder
    assert datafolders.check(os.path.join(inst, 'mods', 'SkyUI'), None, [])['ok']
    # another game's MO2
    other = _instance(tempfile.mkdtemp(prefix='skyforge-test-'), game='Fallout 4')
    got = datafolders.check(os.path.join(other, 'mods'), None, [])
    assert not got['ok'] and 'Fallout 4' in got['why'] and not got.get('mo2'), got
    # a plain folder holding mods (no ModOrganizer.ini): as before, the folder inside offered
    plain = tempfile.mkdtemp(prefix='skyforge-test-')
    os.makedirs(os.path.join(plain, 'SomeMod', 'meshes'))
    got = datafolders.check(plain, None, [])
    assert not got['ok'] and got.get('inside') and not got.get('mo2'), got
    # remembered: offered under Load from
    import home
    keep = home.SETTINGS
    home.SETTINGS = os.path.join(root, 'settings.json')
    try:
        assert mo2.remembered() == []
        with open(home.SETTINGS, 'w', encoding='utf-8') as f:
            import json
            json.dump({'mo2_folders': [inst]}, f)
        titles = [c['title'] for c in mo2.choices()]
        assert 'MO2 › Default' in titles and 'MO2 › Survival' in titles, titles
    finally:
        home.SETTINGS = keep


def test_mo2_wine_paths_on_linux():
    """MO2 under Wine or Proton writes Windows paths into ModOrganizer.ini: on Linux Z:\\ is the root, C:\\ the prefix's
    drive_c (or dosdevices), found above the instance folder; Windows keeps them as they are."""
    import hostos
    import mo2
    root = tempfile.mkdtemp(prefix='skyforge-test-')
    prefix = os.path.join(root, 'pfx')
    inst_parent = os.path.join(prefix, 'drive_c', 'Modding')
    os.makedirs(inst_parent)
    keep = hostos.windows
    try:
        hostos.windows = lambda: False
        assert mo2.native(r'Z:\home\me\Games\Skyrim', '') == '/home/me/Games/Skyrim'
        assert mo2.native(r'C:\Modding\MO2\mods', os.path.join(inst_parent, 'MO2')) == \
            os.path.join(prefix, 'drive_c', 'Modding/MO2/mods')
        assert mo2.native('/already/native', '') == '/already/native'
        assert mo2.native(r'Q:\nowhere', os.path.join(inst_parent, 'MO2')) == r'Q:\nowhere'
        inst = _instance(inst_parent, ini_extra='gamePath=@ByteArray(Z:\\\\home\\\\me\\\\Skyrim)\n'
                                                '[Settings]\nmod_directory=C:\\\\Modding\\\\MO2\\\\mods\n')
        i = mo2.Instance(inst)
        assert i.game_path.replace('\\', '/') == '/home/me/Skyrim', i.game_path
        assert os.path.normcase(i.mods_dir) == os.path.normcase(os.path.join(inst, 'mods')), i.mods_dir
    finally:
        hostos.windows = keep
    assert mo2.native(r'Z:\home', '') == r'Z:\home'


def test_one_skyforge_per_home():
    """A second Skyforge started on a home another live one uses refuses at once (exit 3, saying which and how to
    start one elsewhere), before it loads anything or touches recovery.json; a running file left by a run that's gone
    doesn't stop it. (Two servers on one home had written one recovery copy over the other's, 7 Dec 2026.)"""
    import http.server
    import json
    import subprocess
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{}')

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    home = tempfile.mkdtemp(prefix='skyforge-test-')
    app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'server.py')
    env = dict(os.environ, SKYFORGE_HOME=home, SKYFORGE_NO_GAME='1')
    try:
        with open(os.path.join(home, 'recovery.json'), 'w', encoding='utf-8') as f:
            json.dump({'pid': 1, 'edits': 'theirs'}, f)
        with open(os.path.join(home, 'skyforge_running.json'), 'w', encoding='utf-8') as f:
            json.dump({'url': 'http://127.0.0.1:%d/' % srv.server_port, 'pid': 999999, 'port': srv.server_port}, f)
        r = subprocess.run([sys.executable, app, '--no-browser', '--port', '0'], env=env, capture_output=True,
                           text=True, timeout=120, errors='replace')
        assert r.returncode == 3 and 'running already' in r.stdout and 'SKYFORGE_HOME' in r.stdout, (r.returncode, r.stdout, r.stderr[-500:])
        assert json.load(open(os.path.join(home, 'recovery.json'), encoding='utf-8'))['edits'] == 'theirs'
    finally:
        srv.shutdown()
    import server
    keep = server.RUNNING
    try:
        server.RUNNING = os.path.join(home, 'skyforge_running.json')     # (names the stopped one now)
        assert server.home_in_use() is None
    finally:
        server.RUNNING = keep

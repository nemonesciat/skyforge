"""Other people's PCs, faked (docs/compat-audit.md): Documents moved into OneDrive, a user name with letters outside
English, the GOG / Epic / Game Pass copies, a game in German or Russian, a file an antivirus holds for a moment,
Skyforge in a folder it can't write, an exe that can't be read. Nothing here reads or writes the owner's own
Documents, AppData or game folders: everything is a made-up tree in a temp folder."""
import contextlib
import errno
import json
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))

import condfuncs    # noqa: E402
import home         # noqa: E402
import hostos       # noqa: E402
import playtest     # noqa: E402
import strings      # noqa: E402
import tes4         # noqa: E402

# A user folder unlike the owner's: letters outside English, spaces, Documents inside OneDrive (Windows 11's default)
STRANGE_USER = 'Jörg Müller-Øster'


@contextlib.contextmanager
def _env(**kw):
    old = {k: os.environ.get(k) for k in kw}
    try:
        for k, v in kw.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _tree(root, files):
    for rel, data in files.items():
        p = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb' if isinstance(data, bytes) else 'w', **({} if isinstance(data, bytes) else {'encoding': 'utf-8'})) as f:
            f.write(data)
    return root


def _game(root, marker=None):
    """A made-up game folder (SkyrimSE.exe, Data\\Skyrim.esm) with an edition's marker file beside the exe."""
    files = {'SkyrimSE.exe': b'MZ', 'Data/Skyrim.esm': b'TES4'}
    if marker:
        files[marker] = b''
    _tree(root, files)
    return os.path.join(root, 'Data')


def test_compat_documents_moved():
    """Documents where Windows says it is, not ~\\Documents: Skyrim.ini, SkyrimCustom.ini, saves and the game's
    language all follow it (before: four places joined ~\\Documents, so a OneDrive user had no ini, no language)."""
    if hostos.windows():
        real = hostos._known_folder(hostos.FOLDERID_DOCUMENTS)
        assert real and os.path.isdir(real), real       # (Windows answers on a real PC)
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    docs = os.path.join(out, 'Users', STRANGE_USER, 'OneDrive', 'Dokumente')
    game = _game(os.path.join(out, 'Games', 'Skyrim Special Edition'))
    mg = os.path.join(docs, 'My Games', 'Skyrim Special Edition')
    _tree(mg, {'Skyrim.ini': '[General]\nsLanguage=GERMAN\n'})
    with _env(SKYFORGE_DOCUMENTS=docs, SKYFORGE_DATA=game, SKYFORGE_INI_FOLDER=None, SKYFORGE_EDITION=None):
        assert hostos.documents() == docs
        assert hostos.my_games(game) == mg, hostos.my_games(game)
        assert playtest.ini_path() == os.path.join(mg, 'Skyrim.ini')
        assert playtest.custom_ini_path() == os.path.join(mg, 'SkyrimCustom.ini')
        assert playtest.saves_dir() == os.path.join(mg, 'Saves')
        import gamedata
        assert gamedata._ini_folder(game) == mg
        assert strings.language() == 'german'
        # (SkyrimCustom.ini is read after Skyrim.ini and wins, as in the game)
        _tree(mg, {'SkyrimCustom.ini': '[General]\nsLanguage=FRENCH\n'})
        assert strings.language() == 'french'


def test_compat_editions():
    """GOG, Epic and Game Pass copies: their own My Games / AppData folders (MO2's names), found where their
    launchers put them, started by their own exe (GOG, Epic) or refused in words (Game Pass), never the steam:// link."""
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    docs, local = os.path.join(out, 'Documents'), os.path.join(out, 'AppData', 'Local')
    cases = [(None, 'steam', 'Skyrim Special Edition'), ('Galaxy64.dll', 'gog', 'Skyrim Special Edition GOG'),
             ('EOSSDK-Win64-Shipping.dll', 'epic', 'Skyrim Special Edition EPIC'),
             ('MicrosoftGame.config', 'ms', 'Skyrim Special Edition MS')]
    with _env(SKYFORGE_DOCUMENTS=docs, SKYFORGE_LOCALAPPDATA=local, SKYFORGE_EDITION=None):
        for marker, ed, folder in cases:
            data = _game(os.path.join(out, ed, 'Skyrim'), marker)
            assert hostos.edition(data) == ed, (marker, hostos.edition(data))
            assert hostos.my_games(data) == os.path.join(docs, 'My Games', folder)
            assert hostos.plugins_txt(data) == os.path.join(local, folder, 'plugins.txt')
            gdir = os.path.dirname(data)
            if ed == 'ms':
                try:
                    playtest.launch_plan(gdir, data)
                    raise AssertionError('Game Pass started')
                except playtest.CantPlay as e:
                    assert 'Game Pass' in str(e)
            elif hostos.windows():
                how, cmd, _why = playtest.launch_plan(gdir, data)
                assert (how, cmd) == (('steam', None) if ed == 'steam' else ('exe', [os.path.join(gdir, 'SkyrimSE.exe')])), \
                    (ed, how, cmd)
        # (Epic: found from its launcher's manifests)
        import gamedata
        epic = os.path.join(out, 'epic', 'Skyrim')
        pd = os.path.join(out, 'ProgramData')
        _tree(pd, {'Epic/EpicGamesLauncher/Data/Manifests/ABC.item': json.dumps({'InstallLocation': epic}),
                   'Epic/EpicGamesLauncher/Data/Manifests/other.item': json.dumps({'InstallLocation': out})})
        with _env(ProgramData=pd):
            assert gamedata._epic_installs() == [os.path.normpath(epic)]
    # (both GOG IDs, both registry views)
    keys = [k[1] for k in gamedata._GAME_KEYS]
    for gid in ('1711230643', '1162721350'):
        assert any(gid in k and 'WOW6432Node' in k for k in keys) and any(gid in k and 'WOW6432Node' not in k for k in keys)


def test_compat_language_and_code_page():
    """A Russian or Polish game: its plugins' own text is read and written in its code page (it was always Western,
    so names came out as '?'); names in file-name fields that the game can't spell are refused in a sentence (they
    crashed Save); Steam's own language is asked when no ini says."""
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    lib = os.path.join(out, 'steamapps')
    data = _game(os.path.join(lib, 'common', 'Skyrim Special Edition'))
    _tree(lib, {'appmanifest_489830.acf': '"AppState"\n{\n\t"UserConfig"\n\t{\n\t\t"language"\t\t"russian"\n\t}\n}\n'})
    assert strings.steam_language(data) == 'russian'
    assert strings.steam_language(os.path.join(out, 'nowhere', 'a', 'Data')) is None
    keep = tes4.ENC
    try:
        tes4.set_language('russian')
        assert tes4.text_bytes('Меч Вайтрана') == 'Меч Вайтрана'.encode('cp1251') + b'\0'
        assert tes4.zstr('Меч'.encode('cp1251') + b'\0junk') == 'Меч'
        tes4.set_language('polish')
        assert tes4.zstr('Miecz Żelazny'.encode('cp1250') + b'\0') == 'Miecz Żelazny'
        tes4.set_language('japanese')
        assert tes4.text_bytes('剣') == '剣'.encode('utf-8') + b'\0'
        tes4.set_language('english')
        assert tes4.text_bytes('Café') == 'Café'.encode('cp1252') + b'\0'
        assert tes4.text_bytes('Меч') == b'???\0'          # (a Western game can't hold it: '?', not a crash)
    finally:
        tes4.ENC = keep
    assert tes4.name_bytes('Café Mod.esp') == b'Caf\xe9 Mod.esp\0'
    try:
        tes4.name_bytes('Мой мод.esp', 'plugin name')
        raise AssertionError('a Cyrillic plugin name was written')
    except tes4.CantName as e:
        assert 'Мой мод.esp' in str(e) and 'Western letters' in str(e)
    import server
    import espwrite
    try:
        server._check_new_name('Мой мод', out)
        raise AssertionError('a Cyrillic plugin name was taken')
    except espwrite.CantSave as e:
        assert 'Western letters' in str(e)
    import bsawrite
    try:
        bsawrite.write(os.path.join(out, 'x.bsa'), {'meshes\\мод\\a.nif': b'x'})
        raise AssertionError('an archive name it can\'t hold')
    except ValueError as e:
        assert 'Western letters' in str(e) and not os.path.exists(os.path.join(out, 'x.bsa'))


def test_compat_running_check():
    """"Is Skyrim / MO2 open" from Windows' own process list: no tasklist, no text to decode (tasklist's output in a
    non-English code page could crash the check, and a failing tasklist answered 'not running'); one check for all."""
    me = os.path.basename(sys.executable)
    assert hostos.running(me) and hostos.running(me.upper())
    assert not hostos.running('skyforge-no-such-program.exe')
    if hostos.windows():
        names = hostos._windows_processes()
        assert names and me.lower() in names
        # (and through tasklist, when Windows' list can't be had)
        keep = hostos._windows_processes
        hostos._windows_processes = lambda: None
        try:
            assert hostos.running(me) and not hostos.running('skyforge-no-such-program.exe')
        finally:
            hostos._windows_processes = keep
    import mo2
    src = open(mo2.__file__, encoding='utf-8').read() + open(playtest.__file__, encoding='utf-8').read()
    assert 'tasklist' not in src, 'one running check (hostos.running), not copies'


def test_compat_replace_held_file():
    """A file held for a moment (an antivirus scanning it, OneDrive syncing it) is replaced once it's let go, not
    refused; across drives it's still replaced in one step; every replace in app/ goes through home.replace."""
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    dst, src = os.path.join(out, 'plugins.txt'), os.path.join(out, 'new.tmp')
    with open(dst, 'w') as f:
        f.write('old')
    with open(src, 'w') as f:
        f.write('new')
    if hostos.windows():
        code = 'import sys,time; f=open(sys.argv[1],"rb"); time.sleep(1.5)'
        holder = subprocess.Popen([sys.executable, '-c', code, dst])
        time.sleep(0.6)
        try:
            try:
                os.replace(src, dst)
                held = False
            except PermissionError:
                held = True
            assert held, 'the holder keeps it (as an antivirus does)'
            t = time.time()
            home.replace(src, dst)
            assert 0.3 < time.time() - t < 10
        finally:
            holder.kill()
            holder.wait(10)
        assert open(dst).read() == 'new' and not os.path.exists(src)
    # (another drive: os.replace can't; copied beside it, then swapped)
    with open(src, 'w') as f:
        f.write('newer')
    real = os.replace
    calls = []

    def other_drive(a, b):
        calls.append(a)
        if len(calls) == 1:
            e = OSError(errno.EXDEV, 'cross-device link')
            raise e
        return real(a, b)
    os.replace = other_drive
    try:
        home.replace(src, dst)
    finally:
        os.replace = real
    assert open(dst).read() == 'newer' and not os.path.exists(src) and len(calls) == 2
    assert not [n for n in os.listdir(out) if n.endswith('.move')]
    # (every replace in app/ goes through it: home.py's own, and the plugin's own ten-second loop, aside)
    import glob
    import re
    for p in glob.glob(os.path.join(os.path.dirname(HERE), 'app', '*.py')):
        if os.path.basename(p) == 'home.py':
            continue
        for n, line in enumerate(open(p, encoding='utf-8'), 1):
            if re.search(r'\b(os\.replace|shutil\.move|os\.rename)\(', line) and not line.lstrip().startswith('#'):
                assert 'os.replace(tmp, self.path)' in line, '%s:%d: %s' % (os.path.basename(p), n, line.strip())


def test_compat_home_not_writable():
    """A portable copy unzipped where it can't write (Program Files): its settings, backups and unsaved work go to
    %LOCALAPPDATA%\\Skyforge, and the page says so (state 'home_moved')."""
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    keep = home._writable
    home._writable = lambda folder: False
    try:
        with _env(SKYFORGE_HOME=None, LOCALAPPDATA=os.path.join(out, 'Local')):
            got, moved = home._home()
        assert got == os.path.join(out, 'Local', 'Skyforge') and moved and os.path.isabs(moved)
        # (and the folder is there: settings, the running file and recovery are written straight into it; in the
        # first test15 build it wasn't made, and they failed without a word)
        assert os.path.isdir(got)
        home.write_json(os.path.join(got, 'skyforge_settings.json'), {'x': 1})
    finally:
        home._writable = keep
    with _env(SKYFORGE_HOME=None):
        got, moved = home._home()
    assert not moved                    # (this copy's own folder can be written)
    assert home._writable(out) and not home._writable(os.path.join(out, 'nul\0bad'))


def test_compat_condition_names_shipped():
    """Condition functions have names on a PC whose SkyrimSE.exe can't be read (Game Pass): the table shipped in
    app/data is the one this exe gives, function for function."""
    s = condfuncs.shipped()
    assert len(s) >= 390, len(s)
    assert s[0]['name'] == 'GetWantBlocking' and all('help' in v for v in s.values())
    keep = condfuncs._funcs, condfuncs._exe
    try:
        condfuncs._funcs = None
        condfuncs._exe = lambda: None
        assert condfuncs.functions() == s
    finally:
        condfuncs._funcs, condfuncs._exe = keep
    live = condfuncs.functions()
    if live:
        assert all(s[k]['name'] == v['name'] and s[k]['params'] == v['params'] for k, v in live.items())


def test_compat_error_sentences():
    """What a refused write or Skyforge's own refusal looks like on the page: a sentence that says what to do,
    not 'PermissionError: [Errno 13]' or 'ValueError: …'."""
    import server
    code, msg = server._error_answer(PermissionError(13, 'Access is denied', r'C:\Users\x\OneDrive\Documents\a.ini'))
    assert 'Controlled folder access' in msg and 'a.ini' in msg and 'Errno' not in msg, msg
    code, msg = server._error_answer(ValueError('Close MO2 first.'))
    assert msg == 'Close MO2 first.'
    code, msg = server._error_answer(UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid start byte'))
    assert msg.startswith('UnicodeDecodeError')


def test_compat_no_creation_kit():
    """A PC without the Creation Kit (most players): Compile, lip sync and .fuz each say what's missing in a
    sentence, status says the compiler isn't there, and nothing is run."""
    import scripts
    import voice
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    data = _game(os.path.join(out, 'Skyrim Special Edition'))
    gdir = os.path.dirname(data)
    assert scripts.status(data)['compiler'] is False
    try:
        scripts.ready(data)
        raise AssertionError('ready without a compiler')
    except scripts.ScriptError as e:
        assert 'install the Creation Kit' in str(e), e
    assert voice.lip_tool(gdir) is None and voice.xwma_tool(gdir) is None
    wav = os.path.join(out, 'a.wav')
    with open(wav, 'wb') as f:
        f.write(b'RIFF')
    try:
        voice.make_lip(gdir, wav, 'Hello.')
        raise AssertionError('lip sync without LipGenerator')
    except voice.VoiceError as e:
        assert 'LipGenerator' in str(e) and 'installed' in str(e), e


def test_compat_play_how():
    """The Play button says how it would start Skyrim before it's pressed (never starting it): through SKSE when its
    loader is there, else through Steam with why not; a GOG copy directly; and that MO2's mods need MO2 to start it."""
    import mo2
    import server
    out = tempfile.mkdtemp(prefix='skyforge-compat-')
    keep = mo2.choices, server.LOADOUT, mo2.find_instances
    try:
        server.LOADOUT = None
        mo2.choices = lambda: []
        mo2.find_instances = lambda *a, **k: []        # (this PC's own MO2 left out: the game-as-installed answers)
        data = _game(os.path.join(out, 'steam', 'Skyrim Special Edition'))
        with _env(SKYFORGE_DATA=data, SKYFORGE_EDITION=None):
            r = server.play_how()
            assert r['how'] == 'steam' and 'without SKSE' in r['say'] and "isn't installed" in r['say'], r
            _tree(os.path.dirname(data), {'skse64_loader.exe': b'MZ'})
            r = server.play_how()
            assert r['how'] == 'skse' and 'through SKSE' in r['say'], r
            mo2.choices = lambda: [{'title': 'x'}]
            assert 'Mod Organizer 2' in server.play_how()['say']
        mo2.choices = lambda: []
        gog = _game(os.path.join(out, 'gog', 'Skyrim'), 'Galaxy64.dll')
        with _env(SKYFORGE_DATA=gog, SKYFORGE_EDITION=None):
            r = server.play_how()
            if hostos.windows():
                assert r['how'] == 'exe' and 'GOG' in r['say'], r
    finally:
        mo2.choices, server.LOADOUT, mo2.find_instances = keep


def test_tests_never_start_the_game():
    """While tested (SKYFORGE_NO_GAME, set at the top of the test files), Skyforge refuses to start the game, SKSE,
    the launcher or Steam by any route; a harmless program (the layered-play tests' command window) still runs. Checked
    without trying a real start: the check itself, and that both ways of starting call it before anything else."""
    import inspect
    assert os.environ.get('SKYFORGE_NO_GAME') == '1'
    gdir = os.path.join(tempfile.gettempdir(), 'SomeGame')
    for exe in (None, os.path.join(gdir, 'skse64_loader.exe'), r'C:\x\SkyrimSE.exe', r'C:\Steam\steam.exe',
                os.path.join(gdir, 'Tools', 'anything.exe')):
        try:
            playtest.no_game_check(exe, gdir)
            raise AssertionError('allowed %s' % exe)
        except playtest.CantPlay:
            pass
    playtest.no_game_check(os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'cmd.exe'), gdir)
    for fn in (playtest.launch, playtest.start_vfs):
        body = inspect.getsource(fn)
        first_start = min(i for i in (body.find('Popen'), body.find('startfile'), body.find('detached(')) if i >= 0)
        assert 0 <= body.find('no_game_check') < first_start, fn.__name__


def test_learners_check_memory_first():
    """A PC with too little free memory: a background learner isn't started (it would push the PC into swapping,
    freezing everything) and the page is told why in a sentence; with enough, nothing is refused. Every learner
    asks before it starts its process (checked from the code: no learner is started here)."""
    import inspect
    import dungeonserve
    import houseserve
    import landserve
    import learnserve
    import townserve
    total, free = hostos.memory()
    assert total > 0 and 0 < free <= total
    with _env(SKYFORGE_MEMORY_MB='1500'):
        for what in hostos.NEEDS_MB:
            try:
                hostos.need_memory(what, 'Learning ' + what)
                raise AssertionError('started with too little memory: ' + what)
            except ValueError as e:
                assert 'needs about' in str(e) and '1.5 GB is free now' in str(e), e
    with _env(SKYFORGE_MEMORY_MB='64000'):
        for what in hostos.NEEDS_MB:
            hostos.need_memory(what, what)
    for fn in (learnserve.survey_start, dungeonserve.dungeon_learn, landserve.learn_start,
               townserve.learn_start):
        body = inspect.getsource(fn)
        assert 0 <= body.find('need_memory') < body.find('Popen') if 'Popen' in body else 'need_memory' in body, fn.__qualname__


def test_compat_not_under_mo2_in_wine():
    """Under Wine (the Windows build on Linux) Skyforge is never 'started from Mod Organizer 2': a Linux tester's
    Data dialog said so, locked every Data folders control and the Path box, and loaded only the base game
    (4 Dec 2026). Here, outside MO2, it isn't either."""
    import mo2
    assert mo2.under_mo2() is False
    real = mo2.in_wine
    try:
        mo2.in_wine = lambda: True
        assert mo2.under_mo2() is False
    finally:
        mo2.in_wine = real



def test_page_helpers_not_shadowed():
    """No page script declares a local named esc, icon or toast: ui.js's helpers every template uses. A local
    'const esc' inside pickRecord (5 Dec 2026) made its earlier esc(title) throw before the picker opened, so every
    record picker in the page was dead; nothing but the page showed it."""
    import glob
    import re
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    bad = []
    pat = re.compile(r'\b(const|let|var)\s+(esc|icon|toast)\s*=')
    for path in glob.glob(os.path.join(web, '*.js')):
        if os.path.basename(path) == 'ui.js':
            continue
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            if pat.search(line):
                bad.append('%s:%d %s' % (os.path.basename(path), n, line.strip()[:80]))
    assert not bad, bad


def test_plugin_reopens_after_a_failed_save():
    """Save closes the active file to replace it; when the replace fails the file is opened again (tes4.PluginFile.
    reopen), so the rest of Skyforge goes on reading it. Left closed, everything after said "mmap closed or invalid" /
    "Still loading the game" until a restart (a tester, 5 Dec 2026)."""
    import gamedata
    import tes4
    g = gamedata.GameData(plugins=['Skyrim.esm'])
    try:
        p = g.plugins[0]
        fid = next(iter(g.forms))
        before = p.data(g.forms[fid][1])
        p.close()
        p.reopen()
        assert p.data(g.forms[fid][1]) == before
        p.reopen()                      # (open already: nothing happens)
        assert isinstance(p, tes4.PluginFile)
    finally:
        g.plugins[0].close()


def test_page_settings_saved_at_once_from_many_threads():
    """The page's settings (/api/pagestate) arrive outside the main lock, sometimes two at once: each write had the same
    temp file name, so the second found it gone (FileNotFoundError in test42's smoke check, 5 Dec 2026), and a write
    could undo another's. 8 threads x 15 saves: none fails and every key is kept."""
    import tempfile
    import threading
    import home
    import server
    d = tempfile.mkdtemp(prefix='skyforge-test-')
    was = home.SETTINGS
    home.SETTINGS = os.path.join(d, 'skyforge_settings.json')
    errors = []

    def work(t):
        for i in range(15):
            try:
                server.page_state_set({'items': {'skyforge-t%d-%d' % (t, i): 'v'}})
            except Exception as e:
                errors.append(repr(e))
    try:
        ts = [threading.Thread(target=work, args=(t,)) for t in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        assert not errors, errors[:3]
        kept = server.page_state()
        assert len([k for k in kept if k.startswith('skyforge-t')]) == 120, len(kept)
        assert not [f for f in os.listdir(d) if f.endswith('.tmp')], 'temp files left behind'
    finally:
        home.SETTINGS = was


def test_reading_during_a_save_waits_quietly():
    """Save lets go of the active file before it replaces it, then loads again (a tester's and the owner's logs, 5 Dec
    2026, were full of "mmap closed or invalid"): a request that reads it meanwhile is answered "still loading" (503,
    the page asks again) with one log line, not a stack; the lists made after a load stop quietly at a closed file
    instead of crashing their thread; a Save that fails leaves Skyforge not busy."""
    import io
    import json
    import threading
    import urllib.error
    import urllib.request
    import contextlib
    import gamedata
    import server
    g = gamedata.GameData(plugins=['Skyrim.esm'])
    was = server.GD, dict(server.STATE)
    server.GD = g
    httpd = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        g.plugins[0].close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                urllib.request.urlopen('http://127.0.0.1:%d/api/record?key=Skyrim.esm:01A26F' % httpd.server_address[1], timeout=30)
                raise AssertionError('a closed file was read')
            except urllib.error.HTTPError as e:
                assert e.code == 503 and 'Still loading' in json.loads(e.read().decode())['error']
        assert 'Traceback' not in out.getvalue(), out.getvalue()[-800:]
        # (the lists after a load: a step at a closed file stops the rest, quietly)
        ran = []
        steps_were = server._edid_taken, server.object_tree
        server._edid_taken = lambda q: (_ for _ in ()).throw(ValueError('mmap closed or invalid'))
        server.object_tree = lambda: ran.append('tree')
        try:
            server._after_load_steps(g)
        finally:
            server._edid_taken, server.object_tree = steps_were
        assert ran == [] and server.STATE.get('after') == ''
        g.plugins[0].reopen()
        server.STATE.update(saving=True, loading=True)
        server._save_failed()
        assert not server.STATE['saving'] and not server.STATE['loading']
    finally:
        httpd.shutdown()
        if not g.plugins[0].mm.closed:
            g.plugins[0].close()
        server.GD = was[0]
        server.STATE.clear()
        server.STATE.update(was[1])


def test_page_scripts_declare_each_name_once():
    """Every page script shares one global scope, so a top-level name declared in two of them breaks one: a second
    'const' throws and that whole script never runs (ckmouse.js's CKM met ckmenus.js's, 8 Dec 2026), and a second
    'function' silently replaces the first (worldpic.js's wpSave had replaced World properties' own, so moving that
    window threw). Each top-level const, let, class and function is declared by one script only."""
    import collections
    import glob
    import re
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    by = collections.defaultdict(set)
    for f in glob.glob(os.path.join(web, '*.js')):
        text = open(f, encoding='utf-8').read()
        for m in re.finditer(r'^(?:const|let|var|class|function|async function)\s+([A-Za-z_$][\w$]*)', text, re.M):
            by[m.group(1)].add(os.path.basename(f))
    twice = {k: sorted(v) for k, v in by.items() if len(v) > 1}
    assert not twice, twice

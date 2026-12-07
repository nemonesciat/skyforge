"""Play reports its own crashes (crashlog.py, crashserve.py, playtest.watch_run): made-up crash logs in Crash Logger's
format and a made-up game process; the real game is never started. Imported by tests/run.py."""
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

LOG_127 = """Skyrim SSE v1.7.104
CrashLoggerSSE v1-27-0-0 Oct 25 2026 00:20:37

Unhandled exception "EXCEPTION_ACCESS_VIOLATION" at 0x7FF6FC1226B6 SkyrimSE.exe+0AA26B6\tmov rax, [rcx+0x10]
Exception Flags: 0x00000000
Number of Parameters: 2
Access Violation: Tried to read memory at 0x000000000010

PROBABLE CALL STACK:
\t[0] 0x7FF6FC1226B6 SkyrimSE.exe+0AA26B6 -> 75460+0x56\tmov rax, [rcx+0x10]

REGISTERS:
\tRAX 0x0              (size_t) [0]

GAME STATE:
\tIn a cell: yes

POSSIBLE RELEVANT OBJECTS:
\tRBX: (TESObjectREFR*) FormID: 0xFE001A2B EditorID: "" File: "MyMarsh.esp"
\t\tFile: "MyMarsh.esp"
\t\tModified by: MyMarsh.esp
\t\t\tFile: "Skyrim.esm"
\t\t\tModified by: Skyrim.esm -> Update.esm -> SomeBigLandscapeMod.esp -> AnotherOne.esp -> MyMarsh.esp
\tRSP+40: (BSFadeNode*) Name: "MossRock01"

CRASHED WHILE LOADING A MODEL (this thread, newest first):
\t    0.412 ms ago  meshes\\MyMarsh\\Rocks\\MossRock01.nif  (in progress)
\t   12.800 ms ago  meshes\\MyMarsh\\Jungle\\Fern02.nif
\t   15.100 ms ago  meshes\\landscape\\rocks\\rockl01.nif

SYSTEM SPECS:
\tOS: Windows

PLUGINS:
\t[00] Skyrim.esm
\t[FE:001] MyMarsh.esp
"""

LOG_OLD = """Skyrim SSE v1.6.1170
CrashLoggerSSE v1-15-0-0 Oct 12 2024 11:33:37

Unhandled exception "EXCEPTION_ACCESS_VIOLATION" at 0x7FF67E4677A9 SkyrimSE.exe+02F77A9\tmovss xmm0, dword ptr [rbp+0x08]
Access Violation: Tried to read memory at 0x00000000000A

PROBABLE CALL STACK:
\t[0] 0x7FF67E4677A9 SkyrimSE.exe+02F77A9

REGISTERS:
\tRAX 0x1D52B65CAF0      (void*)

STACK:
\t[RSP+60 ] 0x1D528C1BE80      (BSFadeNode*)
\t\tName: "PackHorseSkeleton"
\t\tRTTIName: "BSFadeNode"
\t\tFile: "Pack Horses - Patch.esp"
\t\tModified by: Pack Horses.esp -> Pack Horses - Patch.esp
\t\t\tFile: "Big City.esp"
\t\t\tModified by: Skyrim.esm -> Update.esm -> A.esp -> B.esp -> C.esp -> D.esp -> E.esp -> F.esp -> Big City.esp

MODULES:
\tSkyrimSE.exe 0x7FF67E170000
"""

LOG_DLL = """Skyrim SSE v1.7.104
CrashLoggerSSE v1-27-0-0 Oct 25 2026 00:20:37

Unhandled exception "EXCEPTION_ACCESS_VIOLATION" at 0x7FFE11223344 SomePlugin.dll+0001234\tmov eax, [rdx]

POSSIBLE RELEVANT OBJECTS:
\tNone found
"""


def _write(d, name, text):
    p = os.path.join(d, name)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)
    return p


def test_crash_log_read_into_words():
    """A 1.27 log that crashed loading a model names that mesh, the records using it (their plugin, how often placed)
    and says when it's the user's own plugin's; a 1.15 log (no model section) names the plugins that own the crashed
    objects first, not the 9 plugins of a parent cell's 'Modified by' chain; a crash inside a DLL says it's not in a
    plugin's records; the game's own files are never named first."""
    import crashlog
    d = tempfile.mkdtemp(prefix='skyforge-test-')
    log = crashlog.read(_write(d, 'crash-2026-12-07-01-00-00.log', LOG_127))
    assert log['exception'] == 'EXCEPTION_ACCESS_VIOLATION' and log['module'] == 'SkyrimSE.exe' and log['offset'] == '0AA26B6'
    assert log['loading'] and log['models'][0]['path'] == r'meshes\MyMarsh\Rocks\MossRock01.nif' and log['models'][0]['active']
    seen = []

    def find_model(p):
        seen.append(p)
        return [('MM_MossRock01', 'MyMarsh_Data.esm', 30)] if 'mossrock01' in p.lower() else []
    s = crashlog.summary(log, find_model, active='MyMarsh_Data.esm')
    assert s['headline'] == r'Skyrim crashed while loading meshes\MyMarsh\Rocks\MossRock01.nif', s
    text = ' '.join(s['said'])
    assert 'MM_MossRock01 (MyMarsh_Data.esm, placed 30 times)' in text, text
    assert 'your own plugin, MyMarsh_Data.esm' in text, text
    assert r'meshes\MyMarsh\Jungle\Fern02.nif' in text, text
    assert s['suspect'] == {'kind': 'model', 'path': r'meshes\MyMarsh\Rocks\MossRock01.nif'}
    assert crashlog._model_key(seen[0]) == r'myMarsh\rocks\mossrock01.nif'.lower()

    old = crashlog.read(_write(d, 'crash-2025-01-01-00-00-00.log', LOG_OLD))
    s = crashlog.summary(old)
    named = [x for x in s['said'] if x.startswith('Plugins named')][0]
    assert named.startswith('Plugins named near the crash: Pack Horses - Patch.esp, Pack Horses.esp, Big City.esp'), named
    assert 'Skyrim.esm' not in named and 'C.esp' not in named, named

    dll = crashlog.summary(crashlog.read(_write(d, 'crash-2026-01-01-00-00-00.log', LOG_DLL)))
    assert dll['said'][0].startswith('The crash was inside SomePlugin.dll'), dll
    assert dll['suspect'] == {'kind': 'module', 'module': 'SomePlugin.dll'}

    assert crashlog.run_verdict(14, ['x.log'], 'CrashLogger.dll') == 'crash'
    assert crashlog.run_verdict(14, [], '') == 'likely'
    assert crashlog.run_verdict(14, [], 'CrashLogger.dll') == 'closed'
    assert crashlog.run_verdict(900, [], '') == 'closed'
    plugins = os.path.join(d, 'SKSE', 'Plugins')
    os.makedirs(plugins)
    assert crashlog.logger_present([plugins]) == ''
    open(os.path.join(plugins, 'CrashLogger.dll'), 'wb').close()
    assert crashlog.logger_present([os.path.join(d, 'nowhere'), plugins]) == 'CrashLogger.dll'


def test_play_watches_each_run():
    """watch_run (a made-up game process): a run that writes a crash log is a crash, its log found by time and kept in
    the history; the report reads it; a run without a logger that ends at once is a likely crash, with where to get
    one; a run closed after a while by hand is just closed and the page isn't told anything."""
    import crashlog
    import crashserve
    import home
    import playtest
    d = tempfile.mkdtemp(prefix='skyforge-test-')
    logs = os.path.join(d, 'SKSE')
    os.makedirs(logs)
    plugins = os.path.join(d, 'Data', 'SKSE', 'Plugins')
    os.makedirs(plugins)
    keep = (playtest.game_running, playtest.HISTORY, crashlog.log_dirs, dict(playtest.STATE), time.sleep)
    running = {'on': False}
    playtest.game_running = lambda: running['on']
    playtest.HISTORY = os.path.join(d, 'cache', 'play-history.json')
    crashlog.log_dirs = lambda data_dir=None: [logs]
    real_sleep = time.sleep
    try:
        def one(crash_text=None, logger=False, live=0.3):
            if logger:
                open(os.path.join(plugins, 'CrashLogger.dll'), 'wb').close()
            elif os.path.exists(os.path.join(plugins, 'CrashLogger.dll')):
                os.remove(os.path.join(plugins, 'CrashLogger.dll'))
            before = (playtest.STATE.get('last') or {}).get('id')
            playtest.watch_run(os.path.join(d, 'Data'), [plugins], 'MyMarsh.esp', 'SKSE', wait_start=5, poll=0.05)
            real_sleep(0.2)
            running['on'] = True
            real_sleep(live)
            if crash_text:
                _write(logs, 'crash-%d.log' % time.time_ns(), crash_text)
            running['on'] = False
            t = time.time()
            while time.time() - t < 10 and (playtest.STATE.get('last') or {}).get('id') in (None, before):
                real_sleep(0.1)
            return playtest.STATE['last']

        run = one(LOG_127, logger=True)
        assert run['verdict'] == 'crash' and run['log'] and run['log'].startswith(logs), run
        assert run['seconds'] < 5 and run['active'] == 'MyMarsh.esp' and run['logger'] == 'CrashLogger.dll'
        crashserve.bind(type('S', (), {'_lock': threading.RLock(), 'GD': None, 'ACTIVE': 'MyMarsh.esp'}))
        rep = crashserve.report({'id': run['id']})
        assert rep['headline'].startswith('Skyrim crashed while loading'), rep
        assert 'MossRock01' in crashserve.log_text({'id': run['id']})['text']
        run2 = one(None, logger=False)
        assert run2['verdict'] == 'likely' and run2['log'] is None, run2
        rep2 = crashserve.report({'id': run2['id']})
        assert rep2['get_logger'] == crashlog.GET_LOGGER and 'most likely crashed' in ' '.join(rep2['said'])
        run3 = one(None, logger=True)
        assert run3['verdict'] == 'closed', run3
        assert crashserve.last()['run']['id'] == run3['id'] and 'headline' not in crashserve.last()
        hist = crashserve.history()['runs']
        assert [h['verdict'] for h in hist[:3]] == ['closed', 'likely', 'crash'], hist
    finally:
        playtest.game_running, playtest.HISTORY, crashlog.log_dirs = keep[0], keep[1], keep[2]
        playtest.STATE.clear()
        playtest.STATE.update(keep[3])


def test_collision_pointing_off_the_root():
    """Check models flags a compressed collision mesh whose target isn't the model's root: none of the game's 8,187 do
    (measured 7 Dec 2026). A game mesh with collision on a side node (Dragonsreach's balcony) passes as it is; with its
    second compressed mesh pointed at that side node instead, it's flagged, naming the node."""
    import struct
    import bsa
    import checkserve
    import gamedata
    import nifwrite
    A = bsa.Archive(os.path.join(gamedata.find_data_dir(), 'Skyrim - Meshes0.bsa'))
    path = r'meshes\architecture\whiterun\wrinteriors\wrcastle\wrintdragonroombalcony.nif'
    if path not in A.files:
        print('    (skipped: the game\'s balcony mesh isn\'t in this archive)')
        return
    data = A.read(path)
    assert checkserve.collision_unlike_game(data) == []
    nf = nifwrite.read(data)
    side = next(i for i, b in enumerate(nf.blocks) if i > 0 and b.type == 'NiNode' and b.f.get('collision', -1) >= 0)
    cms = [b for b in nf.blocks if b.type == 'bhkCompressedMeshShape']
    raw = bytearray(cms[-1].f['raw'])
    assert struct.unpack_from('<i', raw)[0] == 0
    struct.pack_into('<i', raw, 0, side)
    cms[-1].f['raw'] = bytes(raw)
    got = checkserve.collision_unlike_game(nifwrite.write(nf))
    name = nf.blocks[side].f.get('name')
    assert len(got) == 1 and 'not the model\'s root' in got[0] and (name is None or name in got[0]), got

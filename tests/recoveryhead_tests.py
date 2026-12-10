"""Unsaved-work copies are listed without reading them whole (the Black Marsh showcase, 9 Dec 2026: three copies of
hundreds of MB were read in full at every start, minutes and gigabytes before Skyforge answered)."""
import json
import os
import shutil
import sys
import tempfile


def test_recovery_copies_listed_by_their_head():
    """A big copy is listed from its first bytes (its edits are never parsed: here they aren't even JSON) with its
    size; a small one is read whole, and counts kept beside a copy (<copy>.info) are used instead; the start-up offer and
    'another Skyforge's copy' read only the head too."""
    import edits
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = (home.BACKUPS, server.RECOVERY, server._recovery_waiting[0], server.ED)
    try:
        server.ED = edits.Edits()          # (nothing in hand: a test before may leave edits, and then nothing is offered)
        home.BACKUPS = os.path.join(out, 'backups')
        os.makedirs(home.BACKUPS)
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server._REC_SEEN.clear()
        head = {'active': 'Big.esp', 'when': 1765000000.0, 'pid': 1, 'load': {'plugins': ['Big.esp']}}
        with open(server.RECOVERY, 'w', encoding='utf-8') as f:
            f.write(json.dumps(head)[:-1] + ', "edits": ')
            f.write('x' * (server.RECOVERY_BIG + 1024))           # (not JSON: a whole read would fail)
        small = os.path.join(home.BACKUPS, 'recovery-20261208-101010.json')
        with open(small, 'w', encoding='utf-8') as f:
            json.dump(dict(head, active='Small.esp', edits={'refs': {'a': 1, 'b': 2}, 'new': {'+000800': {}}}), f)
        server._recovery_waiting[0] = True
        got = {r['id']: r for r in server.recoveries()}
        big = got['recovery.json']
        assert big['plugin'] == 'Big.esp' and big['changed'] == -1 and big['size'] > server.RECOVERY_BIG, big
        s = got['recovery-20261208-101010.json']
        assert (s['plugin'], s['changed'], s['new']) == ('Small.esp', 2, 1), s
        assert not os.path.exists(small + '.info'), 'listing writes nothing'
        server._rec_counts_keep(small, {'changed': 5, 'new': 0})       # (as keep_recovery keeps them)
        server._REC_SEEN.clear()
        s2 = {r['id']: r for r in server.recoveries()}['recovery-20261208-101010.json']
        assert s2['changed'] == 5, 'the kept counts are used, not the file read again'
        found = server.recovery_found()
        assert found and found['plugin'] == 'Big.esp' and found['changed'] == -1, found
        assert server._rec_head(server.RECOVERY)['pid'] == 1
    finally:
        home.BACKUPS, server.RECOVERY, server._recovery_waiting[0], server.ED = keep
        server._REC_SEEN.clear()
        shutil.rmtree(out, ignore_errors=True)


def test_recovery_copy_follows_swapped_home():
    """A test that swaps home.HOME to a temp folder has keep_recovery write its copy there, never at the real home (10
    Dec 2026: a Model Maker test's copy was written beside the checkout and offered to the owner as unsaved work). A
    RECOVERY set from outside stays where it was set; home put back = RECOVERY back."""
    import shutil
    import edits
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    left = server.RECOVERY                                  # (what an earlier test may have left set)
    real = server.RECOVERY = os.path.join(home.HOME, 'recovery.json')      # (Skyforge's own: follows home)
    keep = (home.HOME, home.BACKUPS, server.ED, server._recovery_waiting[0])
    real_had = os.path.exists(real) and os.path.getmtime(real)
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        server.ED = edits.Edits()
        server._recovery_waiting[0] = False
        server.ED.apply('Test', {'@made-up': {'x': 1}})
        server.keep_recovery(force=True)
        assert server.RECOVERY == os.path.join(out, 'recovery.json') and os.path.exists(server.RECOVERY), server.RECOVERY
        assert (os.path.exists(real) and os.path.getmtime(real)) == real_had, 'the real home is never written'
        own = os.path.join(out, 'own.json')
        server.RECOVERY = own
        server.keep_recovery(force=True)
        assert server.RECOVERY == own and os.path.exists(own), 'a RECOVERY set from outside stays'
    finally:
        home.HOME, home.BACKUPS, server.ED, server._recovery_waiting[0] = keep
        server.RECOVERY = real
        server._rec_follow()
        shutil.rmtree(out, ignore_errors=True)
    assert server.RECOVERY == real
    server.RECOVERY = left


def test_tests_and_look_runs_never_use_the_real_home():
    """Neither a test run nor a look-run started the documented way (.claude/launch.json 'skyforge' = tests/look.py)
    keeps its edits at the real home (10 Dec 2026: three BorderTest copies from test runs in the main checkout were
    offered to the owner as unsaved work). Tests: recovery.json and backups/ are in the run's temp folder. Look-run: its
    home is a throwaway in Temp with the real settings copied in, gone when the run ends; one a killed run left (its
    process gone) is removed at the next start; the real home is never written."""
    import shutil
    import subprocess
    import home
    import server
    import look
    real = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tmp = os.path.normcase(tempfile.gettempdir())
    assert os.path.normcase(os.environ['SKYFORGE_RECOVERY']).startswith(tmp), os.environ['SKYFORGE_RECOVERY']
    assert os.path.normcase(home.BACKUPS).startswith(tmp), home.BACKUPS
    server._rec_follow()
    assert server.RECOVERY == os.environ['SKYFORGE_RECOVERY'] or not server.RECOVERY.startswith(real), server.RECOVERY
    launch = json.load(open(os.path.join(real, '.claude', 'launch.json'), encoding='utf-8'))
    sf = next(c for c in launch['configurations'] if c['name'] == 'skyforge')
    assert 'tests/look.py' in sf['runtimeArgs'] and sf['port'] != 8781, sf     # (8781: the owner's own Skyforge)

    def files(folder):
        return {n: os.path.getmtime(os.path.join(folder, n)) for n in os.listdir(folder)
                if n.startswith(('recovery', 'skyforge_running', 'skyforge_settings'))}
    before = (files(real), os.path.isdir(os.path.join(real, 'backups')) and sorted(os.listdir(os.path.join(real, 'backups'))))
    dead = subprocess.Popen([sys.executable, '-c', 'pass'])
    dead.wait()
    stale = os.path.join(tempfile.gettempdir(), '%s%d-x' % (look.PREFIX, dead.pid))
    os.makedirs(stale)
    seen = {}

    def fake_server(path, run_name):        # (stands in for server.py: what a look-run's edits would do)
        seen['home'] = os.environ['SKYFORGE_HOME']
        seen['path'] = path
        with open(os.path.join(seen['home'], 'recovery.json'), 'w') as f:
            f.write('{"active": "LookTest.esp", "pid": %d}' % os.getpid())
    keep_env, keep_argv, keep_run = os.environ.get('SKYFORGE_HOME'), sys.argv, look.runpy.run_path
    try:
        look.runpy.run_path = fake_server
        sys.argv = ['look.py', '--no-browser', '--port', '8779']
        look.main()
        assert os.path.normcase(seen['home']).startswith(tmp) and seen['path'].endswith('server.py'), seen
        assert sys.argv[1:] == ['--no-browser', '--port', '8779']
        assert not os.path.exists(seen['home']), 'the throwaway home is removed at the end'
        assert not os.path.exists(stale), "a killed run's home is removed at the next start"
    finally:
        look.runpy.run_path, sys.argv = keep_run, keep_argv
        if keep_env is None:
            os.environ.pop('SKYFORGE_HOME', None)
        else:
            os.environ['SKYFORGE_HOME'] = keep_env
        shutil.rmtree(stale, True)
    after = (files(real), os.path.isdir(os.path.join(real, 'backups')) and sorted(os.listdir(os.path.join(real, 'backups'))))
    assert after == before, 'the real home is never written'

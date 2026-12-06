"""What building the Black Marsh showcase turned up (6 Dec 2026): learnt land keyed to every loaded plugin, plugins
held open, the start-up dialog offering the live edits, no distant land for a world of one's own. Made-up plugins in
a temp folder only: the real Data folder is read, never written. Imported by tests/run.py."""
import hashlib
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))

import gamedata     # noqa: E402
import tes4         # noqa: E402


def _made(path, masters, records):
    """A plugin of [(tag, form ID, [(field, bytes)])], each in its own top group, written only into path."""
    import fidmap
    import plugintree
    head = [('HEDR', struct.pack('<fiI', 1.7, len(records), 0x900)), ('CNAM', b'Skyforge tests\0')]
    for m in masters:
        head += [('MAST', m.encode() + b'\0'), ('DATA', b'\0' * 8)]
    tree = plugintree.Plugin.empty(fidmap.encode(head), tes4.MASTER if path.endswith('.esm') else 0)
    for tag, fid, fields in records:
        tree.top(tag).kids.append(plugintree.Rec.new(tag, 0, fid, fidmap.encode(fields)))
    with open(path, 'wb') as fh:
        for chunk in tree.chunks():
            fh.write(chunk)
    return path


def _stat(fid, edid):
    return ('STAT', fid, [('EDID', edid.encode() + b'\0'), ('OBND', b'\0' * 12), ('MODL', b'clutter\\x.nif\0')])


def test_learnt_land_keyed_to_what_it_reads():
    """Learnt land, interiors, dungeons and towns are kept under a name made from the plugins they can learn from:
    a mod's data master that only adds base records (BlackMarsh_Data.esm) doesn't count, so rebuilding it finds what
    was learnt from the game's own files; a plugin that places things or changes the game's forms does count, and its
    masters with it. With every plugin counting, the name is the one used before (no relearning after the update)."""
    import dunlearn
    import landlearn
    import survey
    import townlearn
    data = gamedata.find_data_dir()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    dm = _made(os.path.join(out, 'BM_Data.esm'), ['Skyrim.esm'], [_stat(0x01000800, 'BMDRock01')])
    act = _made(os.path.join(out, 'BM_Active.esp'), ['Skyrim.esm', 'BM_Data.esm'],
                [('CELL', 0x02000800, [('EDID', b'BMCell\0')])])
    placer = _made(os.path.join(out, 'BM_Placer.esp'), ['Skyrim.esm', 'BM_Data.esm'],
                   [('CELL', 0x02000801, [('EDID', b'BMOther\0')])])
    over = _made(os.path.join(out, 'BM_Over.esp'), ['Skyrim.esm'], [_stat(0x0001A26F, 'Changed')])
    learners = (landlearn, survey, dunlearn, townlearn)

    def old(gd, skip):          # (how every learner named its cache before: all the plugins but the active one)
        h = hashlib.sha1()
        for name, p in zip(gd.names, gd.plugins):
            if name != skip.lower():
                st = os.stat(p.path)
                h.update(('%s|%d|%d;' % (name, st.st_size, int(st.st_mtime))).encode('utf-8'))
        return h

    def names(gd):
        return [m.cache_name(gd, 'BM_Active.esp') for m in learners]

    g = gamedata.GameData(data, ['Skyrim.esm', dm, act])
    try:
        assert [g.names[i] for i in gamedata.learnt_from(g, 'BM_Active.esp')] == ['skyrim.esm']
        game_only = names(g)
        h = hashlib.sha1()
        st = os.stat(g.plugins[0].path)
        h.update(('skyrim.esm|%d|%d;' % (st.st_size, int(st.st_mtime))).encode('utf-8'))
        h.update(b'v%d' % landlearn.VERSION)
        assert game_only[0] == 'landlearn-%s.json' % h.hexdigest()[:16]     # (as learnt with only the game loaded)
    finally:
        for p in g.plugins:
            p.close()
    # (the data master rebuilt: bigger, newer; the same names)
    _made(dm, ['Skyrim.esm'], [_stat(0x01000800, 'BMDRock01'), _stat(0x01000801, 'BMDRock02')])
    os.utime(dm, (os.path.getmtime(dm) + 120,) * 2)
    g = gamedata.GameData(data, ['Skyrim.esm', dm, act])
    try:
        assert names(g) == game_only, 'rebuilding a data master asked for the game to be learnt again'
    finally:
        for p in g.plugins:
            p.close()
    # (a plugin that places things counts, and the data master it places from with it)
    g = gamedata.GameData(data, ['Skyrim.esm', dm, placer, act])
    try:
        assert [g.names[i] for i in gamedata.learnt_from(g, 'BM_Active.esp')] == ['skyrim.esm', 'bm_data.esm', 'bm_placer.esp']
        assert names(g)[0] != game_only[0]
        h = old(g, 'BM_Active.esp')
        h.update(b'v%d' % landlearn.VERSION)
        assert names(g)[0] == 'landlearn-%s.json' % h.hexdigest()[:16]     # (every plugin counts: the old name)
    finally:
        for p in g.plugins:
            p.close()
    # (a plugin changing one of the game's forms counts, even with nothing placed)
    g = gamedata.GameData(data, ['Skyrim.esm', over, act])
    try:
        assert [g.names[i] for i in gamedata.learnt_from(g, 'BM_Active.esp')] == ['skyrim.esm', 'bm_over.esp']
    finally:
        for p in g.plugins:
            p.close()


def test_recovery_offer_only_an_earlier_runs_copy():
    """The start-up "Unsaved edits from last time" is offered only for a copy an earlier run left: not for the live
    edits of another Skyforge running on the same home (its copy names its process, the one skyforge_running.json
    names, still running), and File > Data's "throw away" (or New plugin's, or Quit's) never throws away last time's
    copy still waiting for its answer, so the dialog's answer later isn't refused. A copy another run wrote is set
    aside before this run writes its own. An answer for a copy answered already says so ('answered')."""
    import json
    import subprocess
    import edits
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = (home.HOME, home.BACKUPS, server.RECOVERY, server.GD, server.ED, server.ACTIVE, server.NEW_NAME,
            server._recovery_waiting[0])
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = None, edits.Edits(), None, None
    gone = subprocess.Popen([sys.executable, '-c', 'pass'])
    gone.wait()
    live = os.getppid() if os.name != 'nt' or os.getppid() else os.getpid()

    def copy(pid, n=2):
        with open(server.RECOVERY, 'w', encoding='utf-8') as f:
            json.dump({'active': 'BM.esp', 'when': 1765000000.0, 'pid': pid, 'load': None,
                       'edits': {'refs': {'Skyrim.esm:%06X' % (0x800 + i): {} for i in range(n)}}}, f)

    def running(pid):
        with open(os.path.join(out, 'skyforge_running.json'), 'w', encoding='utf-8') as f:
            json.dump({'url': 'http://127.0.0.1:8799/', 'pid': pid, 'port': 8799}, f)
    try:
        # (another Skyforge on this home, running now, wrote it: its edits in hand, not offered)
        copy(live)
        running(live)
        assert server.hostos.pid_alive(live) and not server.hostos.pid_alive(gone.pid)
        assert server._other_runs_copy()
        # (that run crashed: its process gone, the copy is last time's and offered)
        copy(gone.pid)
        running(gone.pid)
        assert not server._other_runs_copy()
        running(live)                   # (another server runs now, but the copy isn't its)
        assert not server._other_runs_copy()
        # (last time's copy waiting; File > Data with "throw away" on this fresh start: it stays, still offered)
        server._recovery_waiting[0] = True
        server.drop_recovery()
        assert os.path.exists(server.RECOVERY) and server.recovery_found()['changed'] == 2
        assert [r['id'] for r in server.recoveries()] == ['recovery.json']
        # (the dialog's Throw away: done, into backups)
        got = server.recovery_take({'id': 'recovery.json', 'keep': False})
        assert 'error' not in got and not os.path.exists(server.RECOVERY), got
        assert any(n.endswith('-thrown.json') for n in os.listdir(home.BACKUPS))
        # (answered again from a page still showing it: said as answered, the page says so quietly)
        got = server.recovery_take({'id': 'recovery.json', 'keep': False})
        assert got.get('answered') and got['error'], got
        assert server.recovery_found() is None
        # (this run's own edits: a "throw away" does take its own copy away)
        server.ED.meta['$header'] = {'author': 'me'}
        server.keep_recovery()
        with open(server.RECOVERY, encoding='utf-8') as f:
            assert json.load(f)['pid'] == os.getpid()
        assert not server._not_ours()
        server.drop_recovery()
        assert not os.path.exists(server.RECOVERY)
        # (a copy another run wrote since, not offered at start (it was running then): set aside, never written over)
        copy(live, 3)
        server._recovery_waiting[0] = False
        before = set(os.listdir(home.BACKUPS))
        server.keep_recovery()
        new = set(os.listdir(home.BACKUPS)) - before
        assert len(new) == 1, new
        with open(os.path.join(home.BACKUPS, new.pop()), encoding='utf-8') as f:
            assert len(json.load(f)['edits']['refs']) == 3
    finally:
        (home.HOME, home.BACKUPS, server.RECOVERY, server.GD, server.ED, server.ACTIVE, server.NEW_NAME,
         server._recovery_waiting[0]) = keep


def test_mod_files_not_held_open():
    """A running Skyforge doesn't keep a mod's plugins open (6 Dec 2026: a data master couldn't be rebuilt while a
    test copy had it loaded): any plugin but the game's own is read into memory and let go, so another tool can write
    over it or replace it; its records still read as before; the state names it as changed on disk (the active file
    apart: Save writes that), and the page offers to load it again. The game's own files stay mapped."""
    import home
    import server
    data = gamedata.find_data_dir()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    dm = _made(os.path.join(out, 'BM_Data.esm'), ['Skyrim.esm'], [_stat(0x01000800, 'BMDRock01')])
    act = _made(os.path.join(out, 'BM_Active.esp'), ['Skyrim.esm', 'BM_Data.esm'], [_stat(0x02000800, 'BMMine')])
    g = gamedata.GameData(data, ['Skyrim.esm', dm, act])
    keep = (server.GD, server.ACTIVE)
    try:
        assert [p.held for p in g.plugins] == [False, True, True]
        rock = g.from_key('BM_Data.esm:000800')
        assert g.edid(rock) == 'BMDRock01' and g.changed_on_disk() == []
        # (rebuilt as a tool does: a new file put in its place; then written over where it is)
        _made(dm + '.new', ['Skyrim.esm'], [_stat(0x01000800, 'BMDRock01'), _stat(0x01000801, 'BMDRock02')])
        home.replace(dm + '.new', dm)
        with open(act, 'r+b') as f:
            f.seek(0, 2)
            f.write(b'')
        os.utime(act, (os.path.getmtime(act) + 60,) * 2)
        assert g.edid(rock) == 'BMDRock01'          # (what was read stays as it was until loaded again)
        assert g.changed_on_disk() == ['BM_Data.esm', 'BM_Active.esp']
        assert g.changed_on_disk('BM_Active.esp') == ['BM_Data.esm']
        server.GD, server.ACTIVE = g, 'BM_Active.esp'
        assert server.state()['changed_files'] == ['BM_Data.esm']
        # (Save lets go of the active file and opens it again when it couldn't write: a held one too)
        p = g.plugins[2]
        p.close()
        assert p.mm.closed and g.changed_on_disk() == ['BM_Data.esm']
        try:
            len(p.mm)
            assert False, 'a closed plugin still read'
        except ValueError:
            pass
        p.reopen()
        assert not p.mm.closed and g.edid(g.from_key('BM_Active.esp:000800')) == 'BMMine' and not p.changed_on_disk()
    finally:
        server.GD, server.ACTIVE = keep
        for p in g.plugins:
            p.close()
    assert os.path.getsize(dm) > 0

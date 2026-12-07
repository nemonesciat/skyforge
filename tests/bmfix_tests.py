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


def test_mod_archives_not_held_open():
    """A mod's archives (BSA) aren't kept open either (7 Dec 2026): only their lists of files are kept, each read opens
    the file for that read alone, so a tool can rebuild an archive while Skyforge runs; a read after it was replaced
    reads the new list and the new contents, a file it no longer holds reads as missing. The game's own archives stay
    mapped (a name in the ini's list, Update.bsa, or a game plugin's)."""
    import bsa
    import bsawrite
    import home
    data = gamedata.find_data_dir()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    dm = _made(os.path.join(out, 'BM_Data.esm'), ['Skyrim.esm'], [_stat(0x01000800, 'BMDRock01')])
    arch = os.path.join(out, 'BM_Data.bsa')
    bsawrite.write(arch, {'meshes\\bm\\rock.nif': b'rock one', 'textures\\bm\\rock.dds': b'R' * 5000})
    bsawrite.write(os.path.join(out, 'Update.bsa'), {'meshes\\bm\\game.nif': b'the game'})
    g = gamedata.GameData(data, ['Skyrim.esm', dm])
    g.data_dir, g._archives = out, None     # (archives looked for in the test folder: game's own and a mod's side by side)
    try:
        got = {os.path.basename(a.path).lower(): a for a in g.archives()}
        assert sorted(got) == ['bm_data.bsa', 'update.bsa'], sorted(got)
        mod, game = got['bm_data.bsa'], got['update.bsa']
        assert mod.let_go and not game.let_go
        assert g.find_file('meshes\\bm\\rock.nif').lower() == 'bm_data.bsa'
        assert g.read_file('meshes\\bm\\rock.nif') == b'rock one' and mod.read('textures\\bm\\rock.dds') == b'R' * 5000
        # (rebuilt as a tool does: a new archive put in its place, with a file changed, one gone, one added)
        bsawrite.write(arch + '.new', {'meshes\\bm\\rock.nif': b'rock two, rebuilt', 'meshes\\bm\\new.nif': b'new'})
        home.replace(arch + '.new', arch)
        assert mod.changed_on_disk() and not game.changed_on_disk()
        assert mod.read('meshes\\bm\\rock.nif') == b'rock two, rebuilt' and not mod.changed_on_disk()
        assert 'meshes\\bm\\new.nif' in mod and 'textures\\bm\\rock.dds' not in mod
        try:
            mod.read('textures\\bm\\rock.dds')
            assert False, 'a file the archive no longer holds still read'
        except KeyError:
            pass
        os.remove(arch)                         # (and it can be taken away too)
        assert not os.path.exists(arch)
        assert bsa.Archive(os.path.join(out, 'Update.bsa')).read('meshes\\bm\\game.nif') == b'the game'
    finally:
        for a in g._archives or ():
            a.close()
        for p in g.plugins:
            p.close()


def test_far_land_for_own_worlds():
    """The Render Window's far land (farland.py, GET /api/farland): a height map world's whole ground, 4 heights a cell
    side, its painted textures' colours, water flat where the ground lies under it, a hand edit laid over; made in the
    background ('making', then 'ready'), made again only when the ground changed. A world of the game's (its LAND)
    the same way, its heights those of its cells."""
    import base64
    import json
    import time
    import array
    import edits
    import home
    import land
    import relief
    import server
    import farland
    from worldmap_tests import _game, _Kept
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (home, 'HOME'),
                 (home, 'BACKUPS'), (relief, 'folder'))

    def decode(got):
        h = array.array('h')
        h.frombytes(base64.b64decode(got['h']))
        return h, base64.b64decode(got['rgb'])

    def ready(q):
        for _ in range(600):
            got = farland.ask(q)
            if got['state'] != 'making':
                return got
            time.sleep(0.05)
        raise AssertionError('far land never made')
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        relief.folder = lambda: os.path.join(out, 'worlds')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Far.esp'
        cols, rows = 3, 2
        w, n = cols * 32 + 1, rows * 32 + 1
        # (a slope rising east, 100 a point, the west third under the water at 1,000; painted: rock west, grass east)
        relief.write('fartest', {'cols': cols, 'rows': rows, 'x0': -1, 'y0': 4, 'water': 1000.0},
                     [100.0 * px for py in range(n) for px in range(w)])
        ltex = lambda e: g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == e))
        rock, grass = ltex('LRocks01'), ltex('LFrozenMarshGrass01')
        planes = bytearray(2 * w * n)
        for j in range(n):
            for i in range(w):
                planes[(0 if i < 48 else 1) * w * n + j * w + i] = 255
        head = json.dumps({'keys': [rock, grass], 'w': w, 'n': n}).encode('utf-8')
        with open(relief.path_of('fartest')[:-len('.relief')] + '.tex', 'wb') as f:
            f.write(relief.TEX_MAGIC + struct.pack('<I', len(head)) + head + bytes(planes))
        relief._TEX.pop('fartest', None)
        wk = server.ED.new_place_key()
        tam = next(x for x in g.worlds() if g.edid(x) == 'Tamriel')
        server.ED.apply('World', {wk: {'kind': 'world', 'edid': 'FarLand', 'name': 'Far Land', 'size': 3, 'height': 0.0,
                                       'water': 1000.0, 'like': g.key(tam), 'ltex': None, 'relief': 'fartest'}})
        first = farland.ask({'world': wk})
        assert first['state'] in ('making', 'ready'), first
        got = ready({'world': wk})
        assert got['state'] == 'ready' and got['bounds'] == [-1, 4, 1, 5] and got['n'] == 4, {k: got[k] for k in ('state', 'bounds', 'n') if k in got}
        assert (got['cols'], got['rows']) == (13, 9)
        h, rgb = decode(got)
        colour = __import__('lodgen').texture_colours(g)
        for j in range(9):
            for i in range(13):
                z = 100.0 * i * 8
                k = j * 13 + i
                if z < 1000.0:
                    assert h[k] * 4 == 1000 and tuple(rgb[k * 3:k * 3 + 3]) == farland.WATER_RGB, (i, j, h[k])
                else:
                    assert abs(h[k] * 4 - z) <= 2, (i, j, h[k] * 4, z)
                    want = colour(None, rock if i * 8 < 48 else grass)
                    assert all(abs(a - int(b)) <= 1 for a, b in zip(rgb[k * 3:k * 3 + 3], want)), (i, j)
        assert farland.ask({'world': wk}) is got            # (asked again, nothing changed: the one made)
        # (a hand edit: that cell's ground as edited, made again)
        server.ED.apply('Raise', {'#%s|1,5' % wk: {'h': [5000.0] * 1089, 'c': None,
                                                   'q': [{'base': None, 'bkey': grass, 'layers': []} for _ in range(4)]}})
        got2 = ready({'world': wk})
        assert got2 is not got
        h2, _rgb = decode(got2)
        assert all(h2[j * 13 + i] * 4 == 5000 for j in range(4, 9) for i in range(8, 13))
        assert h2[0] == h[0] and h2[4 * 13 + 7] == h[4 * 13 + 7]
        # (a world of the game's: a small one, from its cells' LAND)
        small = None
        for wf in g.worlds():
            grid = g.grid(wf)
            if 4 <= len(grid) <= 60 and all(g.land_at(wf, x, y) for x, y in grid) and g.parent_world(wf, 1) is None:
                small = wf
                break
        assert small is not None
        gk = g.key(small)
        got = ready({'world': gk})
        assert got['state'] == 'ready', got
        h, _rgb = decode(got)
        x0, y0, x1, y1 = got['bounds']
        cx, cy = next(iter(sorted(g.grid(small))))
        e = g.land_at(small, cx, cy)
        full = land.heights_of(g.plugins[e[0]].fields(e[1])['VHGT'])
        import outside
        water = outside.water_of(g, small, g.grid(small)[(cx, cy)])
        for r in range(5):
            for c in range(5):
                k = ((cy - y0) * 4 + r) * got['cols'] + (cx - x0) * 4 + c
                z = full[r * 8 * 33 + c * 8]
                z = max(z, water) if water is not None else z
                assert abs(h[k] * 4 - z) <= 2, (r, c, h[k] * 4, z)
    finally:
        kept.back()

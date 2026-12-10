"""Live link (liveserve.py, link/; docs/live-link.md): Play lays SkyforgeLink.dll and a new key into the game's Data for
one run and never over a file that isn't Skyforge's; the game (played here by urllib, as the DLL talks: GET
/api/live/next long poll, POST /api/live/report) is refused without the key, says hello, gets commands queued by the
page, and its answers come back to the page. Through Skyforge's own HTTP server; no game, nothing outside temp."""
import json
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))


def _http(port, path, body=None, headers=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=data, headers=headers or {},
                                 method='POST' if data is not None else 'GET')
    try:
        with opener.open(req, timeout=40) as r:
            return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}')


def test_live_link_round_trip():
    import server
    import liveserve
    import playtest
    tmp = tempfile.mkdtemp(prefix='skyforge-live-')
    was = liveserve.SHIPPED, liveserve.is_on, liveserve.PORT
    srv = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        assert playtest.LIVE_LAY is liveserve.lay, 'the server binds the live link into Play'
        shipped = os.path.join(tmp, 'shipped', 'SkyforgeLink.dll')
        os.makedirs(os.path.dirname(shipped))
        with open(shipped, 'wb') as f:
            f.write(b'MZ...SkyforgeLink by Skyforge...')
        liveserve.SHIPPED, liveserve.PORT = shipped, port

        # off: Play lays nothing
        liveserve.is_on = lambda: False
        data = os.path.join(tmp, 'Data')
        made = []
        playtest._live(data, made)
        assert made == [] and not os.path.exists(os.path.join(data, 'SKSE'))

        # on: the DLL and a key file, both listed for Play to take away
        liveserve.is_on = lambda: True
        playtest._live(data, made)
        where = os.path.join(data, 'SKSE', 'Plugins')
        assert sorted(os.path.basename(p) for p in made) == ['SkyforgeLink.dll', 'SkyforgeLink.json']
        conf = json.load(open(os.path.join(where, 'SkyforgeLink.json'), encoding='utf-8'))
        assert conf['port'] == port and len(conf['key']) == 32 and conf['skyforge'] == 1
        key = conf['key']

        # a stranger's file of that name: the link stays off for this run, the file untouched, the game still starts
        other = os.path.join(tmp, 'Other')
        os.makedirs(os.path.join(other, 'SKSE', 'Plugins'))
        with open(os.path.join(other, 'SKSE', 'Plugins', 'SkyforgeLink.dll'), 'wb') as f:
            f.write(b'someone else')
        m2 = []
        playtest._live(other, m2)
        assert m2 == [] and 'isn\'t Skyforge\'s' in (playtest.STATE.get('live') or '')
        assert open(os.path.join(other, 'SKSE', 'Plugins', 'SkyforgeLink.dll'), 'rb').read() == b'someone else'
        # (that refusal made no new key: the laid one still holds)
        assert liveserve.LIVE['key'] == key

        # the game without the key, or with a wrong one, is refused
        assert _http(port, '/api/live/next?wait=0')[0] == 403
        assert _http(port, '/api/live/report', {'key': 'nope', 'kind': 'hello'})[0] == 403
        # the page can't send before the game says hello
        code, got = _http(port, '/api/live/send', {'kind': 'notify', 'text': 'hi'})
        assert code == 400 and 'isn\'t linked' in got['error']

        # hello: linked, and "Skyforge linked" is the first thing waiting for the game
        code, _ = _http(port, '/api/live/report', {'key': key, 'kind': 'hello', 'game': '1.7.104.0', 'pid': 1})
        assert code == 200
        st = _http(port, '/api/live')[1]
        assert st['linked'] and st['game']['version'] == '1.7.104.0' and st['on'] and st['shipped']
        code, got = _http(port, '/api/live/next?wait=1&key=' + key)
        assert code == 200 and [c['kind'] for c in got['run']] == ['notify'] and got['run'][0]['text'] == 'Skyforge linked'

        # a long poll waits for the page's command and gets it at once (not after the wait)
        box = {}

        def game():
            t0 = time.time()
            box['next'] = _http(port, '/api/live/next?wait=20&key=' + key)[1]
            box['took'] = time.time() - t0
            cmd = box['next']['run'][0]
            _http(port, '/api/live/report', {'key': key, 'kind': 'done', 'id': cmd['id'], 'ok': True})
        g = threading.Thread(target=game)
        g.start()
        time.sleep(0.5)
        code, got = _http(port, '/api/live/send', {'kind': 'console', 'line': 'tgm', 'wait': 5})
        g.join(30)
        assert code == 200 and got['done'] == {'ok': True, 'error': None, 'result': None}, got
        assert box['next']['run'][0]['line'] == 'tgm' and box['took'] < 5

        # a failure the game reports reaches the page and the log
        g = threading.Thread(target=lambda: _http(port, '/api/live/report', {
            'key': key, 'kind': 'done', 'id': _http(port, '/api/live/next?wait=5&key=' + key)[1]['run'][0]['id'],
            'ok': False, 'error': 'the game faulted'}))
        g.start()
        code, got = _http(port, '/api/live/send', {'kind': 'console', 'line': 'bad', 'wait': 5})
        g.join(30)
        assert got['done']['ok'] is False and 'faulted' in got['done']['error']
        assert any('faulted' in e['text'] for e in _http(port, '/api/live')[1]['log'])

        # unknown commands, empty text, and other web pages are refused
        assert _http(port, '/api/live/send', {'kind': 'format_c'})[0] == 400
        assert _http(port, '/api/live/send', {'kind': 'notify', 'text': ' '})[0] == 400
        assert _http(port, '/api/live/send', {'kind': 'notify', 'text': 'x'}, {'Origin': 'https://evil.example'})[0] == 403

        # a new Play makes a new key: the old game's poll is told to stop, its key no longer works
        liveserve.lay(os.path.join(tmp, 'Data2'))
        assert liveserve.LIVE['key'] != key
        assert _http(port, '/api/live/next?wait=0&key=' + key)[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()
        liveserve.SHIPPED, liveserve.is_on, liveserve.PORT = was
        with liveserve._cv:
            liveserve.LIVE.update(key=None, queue=[], seen=0.0, game=None, done={})
        shutil.rmtree(tmp, ignore_errors=True)


def test_live_link_follows_placed_things():
    """Step 1: with the game linked, a moved, turned, rescaled or removed game reference goes to the game as one 'refs'
    command (file + form ID, position, turn in radians, scale), only what changed; Undo sends it back; Undo past an
    edit made before Play sends the load order's own place (the play plugin had the edit); a removal undone carries
    'show'. Every change reaches it through keep_recovery (wrapped). Nothing written outside temp: changed() is called
    as keep_recovery's wrapper calls it, so no recovery copy is written."""
    import edits
    import gamedata
    import server
    import liveserve
    tmp = tempfile.mkdtemp(prefix='skyforge-live1-')
    was = liveserve.SHIPPED, liveserve.is_on, server.GD, server.ED
    try:
        assert getattr(server.keep_recovery, '_live', False), 'every change is followed'
        gd = server.GD if server.GD is not None else gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
        server.GD, server.ED = gd, edits.Edits()
        keys = [gd.key(f) for f in list(gd.ref_cell)[:3]]
        a, b, c = keys
        game = {k: server._game_state(k) for k in keys}
        # (an edit made before Play: the play plugin carries it, so the game already shows it)
        server.edit({'changes': [{'key': a, 'p': [game[a]['p'][0] + 50] + game[a]['p'][1:]}]})
        shipped = os.path.join(tmp, 'SkyforgeLink.dll')
        with open(shipped, 'wb') as f:
            f.write(b'SkyforgeLink by Skyforge')
        liveserve.SHIPPED, liveserve.is_on = shipped, (lambda: True)
        liveserve.lay(os.path.join(tmp, 'Data'))
        assert a in liveserve.SENT
        key = liveserve.LIVE['key']
        liveserve.report({'key': key, 'kind': 'hello', 'game': '1.7.104.0'})
        liveserve.next_commands({'key': key, 'wait': 0})          # ("Skyforge linked")

        def sent():
            got = liveserve.next_commands({'key': key, 'wait': 0})['run']
            return [r for cmd in got if cmd['kind'] == 'refs' for r in cmd['refs']]

        # nothing changed since Play: nothing sent
        assert liveserve.changed() == 0 and sent() == []
        # a move, a turn and a scale of b
        p = list(game[b]['p'])
        p[0] += 128
        p[5] += 1.5
        server.edit({'changes': [{'key': b, 'p': p, 's': 1.5}]})
        liveserve.changed()
        r = sent()
        plugin, _, fid = b.rpartition(':')
        assert len(r) == 1 and r[0]['plugin'] == plugin and r[0]['id'] == int(fid, 16)
        assert abs(r[0]['p'][0] - p[0]) < 0.01 and abs(r[0]['p'][5] - p[5]) < 0.001 and r[0]['s'] == 1.5
        assert not r[0]['removed'] and not r[0]['show']
        # c removed, then the removal undone: hidden, then shown again where the game has it
        server.edit({'changes': [{'key': c, 'removed': True}]})
        liveserve.changed()
        r = sent()
        assert [x['key'] for x in r] == [c] and r[0]['removed']
        server.ED.do_undo()
        liveserve.changed()
        r = sent()
        assert [x['key'] for x in r] == [c] and r[0]['show'] and not r[0]['removed']
        assert abs(r[0]['p'][2] - game[c]['p'][2]) < 0.01
        # Undo b's move: back to the game's own place
        server.ED.do_undo()
        liveserve.changed()
        r = sent()
        assert [x['key'] for x in r] == [b] and abs(r[0]['p'][0] - game[b]['p'][0]) < 0.01 and r[0]['s'] == 1.0
        # Undo past Play's edit of a: the game had it moved, so it goes back to the load order's place
        server.ED.do_undo()
        liveserve.changed()
        r = sent()
        assert [x['key'] for x in r] == [a] and abs(r[0]['p'][0] - game[a]['p'][0]) < 0.01
        assert liveserve.changed() == 0 and sent() == []
        # a missing reference reported by the game is said in the log
        liveserve.report({'key': key, 'kind': 'done', 'id': 999, 'ok': True, 'result': {'done': 0, 'missing': [b]}})
        assert any(b in e['text'] for e in liveserve.status()['log'])
        # not linked: changes aren't queued
        with liveserve._cv:
            liveserve.LIVE['seen'] = 0.0
        server.edit({'changes': [{'key': b, 'removed': True}]})
        assert liveserve.changed() == 0
    finally:
        liveserve.SHIPPED, liveserve.is_on = was[0], was[1]
        server.GD, server.ED = was[2], was[3]
        with liveserve._cv:
            liveserve.LIVE.update(key=None, queue=[], seen=0.0, game=None, done={})
            liveserve.SENT.clear()
        shutil.rmtree(tmp, ignore_errors=True)


def test_live_link_places_new_things():
    """Step 2: a thing placed after Play goes as 'place' (base and cell by file + form ID); moved, by its '+' key alone;
    its placing undone, 'gone'. A thing placed before Play is the play plugin's (playtest.PLAY_MADE): moved or taken
    away by that file + form ID, and an Undo that brings it back shows it again rather than making another. One whose
    base is a record made since Save waits for the next Play, said once."""
    import edits
    import gamedata
    import liveserve
    import playtest
    import server
    tmp = tempfile.mkdtemp(prefix='skyforge-live2-')
    was = liveserve.SHIPPED, liveserve.is_on, server.GD, server.ED, dict(playtest.PLAY_MADE)
    try:
        gd = server.GD if server.GD is not None else gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
        server.GD, server.ED = gd, edits.Edits()
        cell = 'Skyrim.esm:0165A8'                                # (Breezehome)
        base = gd.key(gd.refs(gd.from_key(cell))[0]['base'])
        spot = [100.0, 200.0, 64.0, 0.0, 0.0, 0.5]

        def place(p):
            r = server.place({'cell': cell, 'items': [{'base': base, 'p': p, 's': 1.0}]})
            return [k for k in server.ED.new if k not in seen][0]
        seen = set()
        ka = place(spot)
        seen.add(ka)
        playtest.PLAY_MADE.clear()
        playtest.PLAY_MADE[ka] = 0x000801                          # (as play_plugin records it)
        shipped = os.path.join(tmp, 'SkyforgeLink.dll')
        with open(shipped, 'wb') as f:
            f.write(b'SkyforgeLink by Skyforge')
        liveserve.SHIPPED, liveserve.is_on = shipped, (lambda: True)
        liveserve.lay(os.path.join(tmp, 'Data'))
        assert ka in liveserve.NEW and liveserve.NEW[ka]['play'] == 0x801
        key = liveserve.LIVE['key']
        liveserve.report({'key': key, 'kind': 'hello', 'game': '1.7.104.0'})
        liveserve.next_commands({'key': key, 'wait': 0})

        def sent():
            liveserve.changed()
            got = liveserve.next_commands({'key': key, 'wait': 0})['run']
            return [r for c in got if c['kind'] == 'refs' for r in c['refs']]
        assert sent() == []
        # placed after Play: made in the game
        kb = place([300.0, 200.0, 64.0, 0.0, 0.0, 1.0])
        seen.add(kb)
        r = sent()
        bp, _, bid = base.rpartition(':')
        assert len(r) == 1 and r[0]['key'] == kb and r[0]['place'] and r[0]['base'] == {'plugin': bp, 'id': int(bid, 16)}
        assert r[0]['cell'] == {'plugin': 'Skyrim.esm', 'id': 0x0165A8} and abs(r[0]['p'][5] - 1.0) < 1e-6
        # moved: by its key alone (the DLL remembers what it made)
        server.edit({'changes': [{'key': kb, 'p': [350.0, 200.0, 64.0, 0.0, 0.0, 1.0]}]})
        r = sent()
        assert len(r) == 1 and r[0]['key'] == kb and 'plugin' not in r[0] and not r[0].get('place') and r[0]['p'][0] == 350.0
        # its move and its placing undone: back, then gone
        server.ED.do_undo()
        assert sent()[0]['p'][0] == 300.0
        server.ED.do_undo()
        r = sent()
        assert r == [{'key': kb, 'gone': True}], r
        # the play plugin's own: moved and taken away by file + form ID; brought back by Undo = shown, not made again
        server.edit({'changes': [{'key': ka, 'p': [120.0, 200.0, 64.0, 0.0, 0.0, 0.5]}]})
        r = sent()
        assert r[0]['plugin'] == playtest.PLAY_PLUGIN and r[0]['id'] == 0x801 and r[0]['p'][0] == 120.0
        server.edit({'changes': [{'key': ka, 'removed': True}]})
        r = sent()
        assert r == [{'key': ka, 'gone': True, 'plugin': playtest.PLAY_PLUGIN, 'id': 0x801}], r
        server.ED.do_undo()
        r = sent()
        assert len(r) == 1 and r[0]['show'] and r[0]['id'] == 0x801 and not r[0].get('place')
        # a base made since Save: not sent, said once
        server.ED.apply('test', {'+000FFF': {'base': '+R000801', 'cell': cell, 'p': spot, 's': 1.0}})
        assert sent() == []
        assert sent() == []
        notes = [e['text'] for e in liveserve.status()['log'] if 'next Play' in e['text']]
        assert len(notes) == 1, notes
    finally:
        liveserve.SHIPPED, liveserve.is_on = was[0], was[1]
        server.GD, server.ED = was[2], was[3]
        playtest.PLAY_MADE.clear()
        playtest.PLAY_MADE.update(was[4])
        with liveserve._cv:
            liveserve.LIVE.update(key=None, queue=[], seen=0.0, game=None, done={})
            liveserve.SENT.clear()
            liveserve.NEW.clear()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    test_live_link_round_trip()
    test_live_link_follows_placed_things()
    test_live_link_places_new_things()
    print('ok')

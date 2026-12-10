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


if __name__ == '__main__':
    test_live_link_round_trip()
    print('ok')

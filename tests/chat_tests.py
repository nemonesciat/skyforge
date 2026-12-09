"""Agent chat (chatserve.py, web/agentchat.js) against a stand-in Ollama: the loop sends the brief and a few tools,
runs the model's tool calls as a coding agent's (one Undo each, marked with the model's name), adds a group when asked,
answers come back small, Stop ends a reply mid-stream. Imported by tests/run.py; reads the game's files, writes only in
a temp folder, never talks to a real Ollama."""
import http.server
import json
import os
import sys
import tempfile
import threading
import time

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


class _Stub(http.server.BaseHTTPRequestHandler):
    """Ollama's /api/tags, /api/ps and /api/chat, the model's replies played from a script."""
    script, seen = [], []

    def log_message(self, *a):
        pass

    def _json(self, d):
        b = json.dumps(d).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    tags = None

    def do_GET(self):
        if self.path == '/api/version':
            return self._json({'version': '0.0-stub'})
        if self.path == '/api/tags':
            return self._json({'models': _Stub.tags if _Stub.tags is not None else [
                {'name': 'stub:1b', 'size': 1e9, 'capabilities': ['completion', 'tools']},
                {'name': 'plain:1b', 'size': 1e9, 'capabilities': ['completion']}]})
        return self._json({'models': [{'name': 'stub:1b', 'context_length': 32768}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/api/pull':                # (a download: progress lines, or the error Ollama gives)
            self.send_response(200)
            self.end_headers()
            lines = [{'error': 'pull model manifest: file does not exist'}] if body['model'] == 'nosuch:1b' else [
                {'status': 'pulling manifest'}, {'status': 'downloading', 'total': 100, 'completed': 50},
                {'status': 'downloading', 'total': 100, 'completed': 100}, {'status': 'success'}]
            for d in lines:
                self.wfile.write((json.dumps(d) + '\n').encode())
            return
        _Stub.seen.append(body)
        reply = _Stub.script.pop(0)(body)
        self.send_response(200)
        self.send_header('Content-Type', 'application/x-ndjson')
        self.end_headers()
        for chunk, pause in reply:
            try:
                self.wfile.write((json.dumps(chunk) + '\n').encode())
                self.wfile.flush()
            except OSError:
                return
            time.sleep(pause)


def _says(text, pause=0.0, n=1):
    parts = [({'message': {'role': 'assistant', 'content': w + ' '}, 'done': False}, pause) for w in text.split()] * n
    return parts + [({'message': {'role': 'assistant', 'content': ''}, 'done': True, 'prompt_eval_count': 1500,
                      'eval_count': 40}, 0)]


def _calls(name, args):
    return [({'message': {'role': 'assistant', 'content': '', 'thinking': 'Let me see.',
                          'tool_calls': [{'function': {'name': name, 'arguments': args}}]}, 'done': False}, 0),
            ({'message': {'role': 'assistant', 'content': ''}, 'done': True, 'prompt_eval_count': 1200,
              'eval_count': 30}, 0)]


def _wait(chatserve, most=60):
    t = time.time()
    while chatserve.ST['busy'] and time.time() - t < most:
        time.sleep(0.05)
    assert not chatserve.ST['busy'], 'the chat loop is still running'


def test_agent_chat_loop_with_a_stub_ollama():
    import chatserve
    import edits
    import home
    import mcpserver
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    old = home.SETTINGS, home.BACKUPS, server.RECOVERY
    home.SETTINGS = os.path.join(out, 'skyforge_settings.json')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        chatserve.new()
        port = srv.server_address[1]
        # (nothing set, nothing listening: a sentence saying what to do, never a traceback)
        old_env = os.environ.get('OLLAMA_HOST')
        os.environ['OLLAMA_HOST'] = '127.0.0.1:9'
        keep_default = chatserve.DEFAULT_ADDRESS
        chatserve.DEFAULT_ADDRESS = 'http://127.0.0.1:9'
        chatserve.FOUND.clear()
        try:
            got = chatserve.models()
            assert not got['found'] and 'install it from ollama.com' in got['say'], got
            # (found by itself through OLLAMA_HOST as Ollama reads it: host:port, 0.0.0.0 = this PC)
            os.environ['OLLAMA_HOST'] = '0.0.0.0:%d' % port
            chatserve.FOUND.clear()
            _Stub.tags = []
            got = chatserve.models()
            assert got['found'] and got['address'] == 'http://127.0.0.1:%d' % port and 'download one' in got['say'], got
            try:
                chatserve.send({'text': 'hello'})
                raise AssertionError('sent without a model')
            except ValueError:
                pass
            # (a download through Ollama itself: progress, then chosen and remembered; a wrong name in a sentence)
            chatserve.pull({'model': 'nosuch:1b'})
            t = time.time()
            while chatserve.PULL['state'] == 'running' and time.time() - t < 10:
                time.sleep(0.05)
            assert chatserve.PULL['state'] == 'failed' and 'no model called nosuch:1b' in chatserve.PULL['error']
            chatserve.pull({'model': 'stub:1b'})
            while chatserve.PULL['state'] == 'running' and time.time() - t < 10:
                time.sleep(0.05)
            assert chatserve.PULL['state'] == 'done' and chatserve.settings()['model'] == 'stub:1b', chatserve.PULL
            # (one model that can use tools: chosen by itself)
            chatserve.settings_set({'model': ''})
            _Stub.tags = None
            got = chatserve.models()
            assert [m['tools'] for m in got['models']] == [True, False] and got['models'][0]['loaded_ctx'] == 32768
            assert got['settings']['model'] == 'stub:1b' and not got.get('say'), got
        finally:
            chatserve.DEFAULT_ADDRESS = keep_default
            if old_env is None:
                os.environ.pop('OLLAMA_HOST', None)
            else:
                os.environ['OLLAMA_HOST'] = old_env
        chatserve.settings_set({'address': 'http://127.0.0.1:%d' % port, 'think': 'off'})
        room = {}

        def first(body):
            sysm, user = body['messages'][0], body['messages'][-1]
            assert sysm['role'] == 'system' and len(sysm['content']) < 2000
            assert '[Skyforge:' in user['content'] and body['think'] is False
            names = [t['function']['name'] for t in body['tools']]
            # (the core set, the group the words asked for, more_tools; not all 62)
            assert 'place_objects' in names and 'build_house' in names and 'more_tools' in names
            assert 'set_quest_flow' not in names and len(names) < 35, names
            assert len(json.dumps(body['tools'])) < 30000
            return _calls('new_interior', {'name': 'Chat Room'})

        def second(body):
            m = body['messages'][-1]
            assert m['role'] == 'tool' and m['tool_name'] == 'new_interior', m
            assert '\n' not in m['content']             # (answers without indentation)
            room['key'] = json.loads(m['content'])['key']
            assert not any(x.get('thinking') for x in body['messages'])     # (thinking never sent back)
            return _calls('place_objects', {'place': room['key'], 'items': [
                {'base': 'Skyrim.esm:0132FD', 'x': 0, 'y': 0, 'z': 0, 'rz': 90}]})

        def third(body):
            assert json.loads(body['messages'][-1]['content'])['placed']
            return _calls('more_tools', {'group': 'quests'})

        def fourth(body):
            assert 'set_quest_flow' in [t['function']['name'] for t in body['tools']]
            return _says('Made Chat Room with a chair in it.')
        _Stub.script[:] = [first, second, third, fourth]
        chatserve.send({'text': 'Make a new interior room called Chat Room and put a chair in it', 'place': None})
        _wait(chatserve)
        ev = chatserve.state({'since': 0})['events']
        kinds = [e['kind'] for e in ev]
        assert kinds[0] == 'user' and kinds.count('tool') == 3 and not any(k == 'error' for k in kinds), ev
        assert [e['state'] for e in ev if e['kind'] == 'tool'] == ['done'] * 3
        assert ev[-1]['kind'] == 'model' and 'Chat Room' in ev[-1]['text'] and ev[-1]['ctx']['used'] == 1540
        labels = [u[0] for u in server.ED.undo]
        assert labels and all(l.startswith(mcpserver.MARK + 'stub 1b: ') for l in labels), labels
        assert any(n.get('cell') == room['key'] for n in server.ED.new.values())

        # (a second request goes on the same conversation; a failing tool comes back as an error line)
        _Stub.script[:] = [lambda b: _calls('place_objects', {'place': room['key'], 'items': [
            {'base': 'Skyrim.esm:FFFFFF', 'x': 0, 'y': 0, 'z': 0}]}), lambda b: _says('That one does not exist.')]
        chatserve.send({'text': 'place a thing that is not there'})
        _wait(chatserve)
        ev = chatserve.state({'since': 0})['events']
        assert [e['state'] for e in ev if e['kind'] == 'tool'][-1] == 'failed'
        assert _Stub.seen[-1]['messages'][1]['content'].startswith('Make a new interior')

        # (Stop: a long reply cut off mid-stream, the loop free again)
        _Stub.script[:] = [lambda b: _says('word', pause=0.05, n=200)]
        chatserve.send({'text': 'talk a lot'})
        time.sleep(0.4)
        chatserve.stop()
        _wait(chatserve, 10)
        ev = chatserve.state({'since': 0})['events']
        assert ev[-1]['kind'] == 'note' and ev[-1]['text'] == 'Stopped.'

        # (Ollama gone while chatting: the reply says so in a sentence, not a traceback)
        chatserve.settings_set({'address': 'http://127.0.0.1:9'})
        keep_default, chatserve.DEFAULT_ADDRESS = chatserve.DEFAULT_ADDRESS, 'http://127.0.0.1:9'
        try:
            chatserve.send({'text': 'anyone there?'})
            _wait(chatserve, 15)
        finally:
            chatserve.DEFAULT_ADDRESS = keep_default
        ev = chatserve.state({'since': 0})['events']
        assert ev[-1]['kind'] == 'error' and ev[-1]['text'] == chatserve.NOT_RUNNING, ev[-1]
        # (a big answer made small)
        big = json.dumps({'things': [{'ref': '+%06X' % i, 'x': i, 'name': 'A chair'} for i in range(2000)]}, indent=1)
        small = chatserve.compact(big, 'look_around')
        assert len(small) <= chatserve.CHAT_MOST * 1.5 and 'note' in json.loads(small)
        chatserve.new()
        assert chatserve.state({'since': 0})['events'] == []
        assert json.load(open(home.SETTINGS, encoding='utf-8'))['chat']['model'] == 'stub:1b'
    finally:
        srv.shutdown()
        srv.server_close()
        home.SETTINGS, home.BACKUPS, server.RECOVERY = old


def test_set_up_opencode():
    """Edit > Coding agents > Set up OpenCode, in a made-up config folder (never the user's): a .jsonc with comments,
    other settings and the user's own skyforge.md keeps all three (comments aside), gains the stdio bridge and the
    brief once, the old file goes to backups; again changes nothing; an unreadable file is refused untouched."""
    import home
    import mcpserver
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    old = os.environ.get('XDG_CONFIG_HOME'), home.BACKUPS
    os.environ['XDG_CONFIG_HOME'] = out
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        d = os.path.join(out, 'opencode')
        assert mcpserver.opencode()['connected'] == 'no'
        try:
            mcpserver.connect_opencode('')
            raise AssertionError('set up with agents switched off')
        except ValueError:
            pass
        # (nothing there yet: made, with the brief)
        mcpserver.connect_opencode('http://127.0.0.1:1/mcp?key=x')
        cfg = json.load(open(os.path.join(d, 'opencode.json'), encoding='utf-8'))
        assert cfg['mcp']['skyforge'] == mcpserver.opencode_entry() and mcpserver.opencode()['connected'] == 'yes'
        assert open(os.path.join(d, 'skyforge.md'), encoding='utf-8').read().startswith(mcpserver.OPENCODE_MARK)
        os.remove(os.path.join(d, 'opencode.json'))
        # (the user's own file, set up by hand the old way)
        mine = os.path.join(d, 'skyforge.md')
        with open(mine, 'w', encoding='utf-8') as f:
            f.write('my own brief')
        text = ('{\n  "$schema": "https://opencode.ai/config.json",\n  // a comment, with "quotes" and a // inside\n'
                '  "model": "ollama/qwen", /* block */\n  "provider": {"ollama": {"options": {"baseURL": "http://x/v1"}}},\n'
                '  "mcp": {"skyforge": {"type": "remote", "url": "http://127.0.0.1:8781/mcp?key=old", "enabled": true},\n'
                '          "other": {"type": "local", "command": ["x"]},},\n'
                '  "instructions": ["%s"],\n}\n' % mine.replace(chr(92), '/'))
        p = os.path.join(d, 'opencode.jsonc')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        assert mcpserver.opencode()['connected'] == 'old'
        mcpserver.connect_opencode('http://127.0.0.1:1/mcp?key=x')
        cfg = mcpserver.jsonc_load(open(p, encoding='utf-8').read())
        assert cfg['model'] == 'ollama/qwen' and cfg['provider']['ollama']['options']['baseURL'] == 'http://x/v1'
        assert cfg['mcp']['other'] == {'type': 'local', 'command': ['x']}
        assert cfg['mcp']['skyforge']['type'] == 'local' and len(cfg['instructions']) == 1, cfg
        assert open(mine, encoding='utf-8').read() == 'my own brief'        # (not Skyforge's: left alone)
        assert not os.path.exists(os.path.join(d, 'opencode.json'))
        backups = [f for f in os.listdir(home.BACKUPS) if f.startswith('opencode-')]
        assert len(backups) == 1 and open(os.path.join(home.BACKUPS, backups[0]), encoding='utf-8').read() == text
        again = open(p, encoding='utf-8').read()
        mcpserver.connect_opencode('http://127.0.0.1:1/mcp?key=x')
        assert open(p, encoding='utf-8').read() == again
        with open(p, 'w', encoding='utf-8') as f:
            f.write('{ not json')
        try:
            mcpserver.connect_opencode('http://127.0.0.1:1/mcp?key=x')
            raise AssertionError('wrote over a file it couldn\'t read')
        except ValueError as e:
            assert 'nothing was changed' in str(e)
        assert open(p, encoding='utf-8').read() == '{ not json'
    finally:
        if old[0] is None:
            os.environ.pop('XDG_CONFIG_HOME', None)
        else:
            os.environ['XDG_CONFIG_HOME'] = old[0]
        home.BACKUPS = old[1]


if __name__ == '__main__':
    test_set_up_opencode()
    test_agent_chat_loop_with_a_stub_ollama()
    print('ok')

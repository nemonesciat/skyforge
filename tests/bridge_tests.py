"""The stdio bridge Claude Code is connected to (app/mcp_stdio.py) and Connect Claude Code (mcpserver.stdio_entry,
claude_code, connect_claude_code). No game, no Skyforge started, Claude Code's real settings never touched (a
made-up CLAUDE_CONFIG_DIR, its command line stubbed out). Imported by tests/run.py."""
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
sys.path.insert(0, APP)
BRIDGE = os.path.join(APP, 'mcp_stdio.py')


def _bridge(lines, *args, env=None):
    """Run the bridge on these messages; its answers, one dict a line."""
    e = dict(os.environ, **(env or {}))
    r = subprocess.run([sys.executable, BRIDGE] + list(args), input='\n'.join(json.dumps(m) for m in lines) + '\n',
                       capture_output=True, text=True, encoding='utf-8', timeout=60, env=e)
    return [json.loads(x) for x in r.stdout.splitlines() if x.strip()]


def test_bridge_gives_every_tool_without_skyforge():
    import mcpserver
    with tempfile.TemporaryDirectory() as home:
        out = _bridge([{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                        'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 't'}}},
                       {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                       {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                       {'jsonrpc': '2.0', 'id': 3, 'method': 'ping'}], '--home', home)
    by = {m['id']: m for m in out}
    assert by[1]['result']['capabilities']['tools']['listChanged'] is True
    assert by[1]['result']['serverInfo']['name'] == 'skyforge'
    names = [t['name'] for t in by[2]['result']['tools']]
    assert names == [t['name'] for t in mcpserver.TOOLS] and len(names) >= 40, len(names)
    assert by[3]['result'] == {}


class _Fake(BaseHTTPRequestHandler):
    """A Skyforge's /mcp: sessions, a tool list (TOOLS on the class), one tool 'echo'."""
    def log_message(self, *a):
        pass

    def do_GET(self):                       # (the bridge's "is it alive" check)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"unsaved": false}')

    def do_POST(self):
        srv = self.server
        msg = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        srv.seen.append((msg.get('method'), self.headers.get('Mcp-Session-Id'), msg.get('params')))
        sid = None
        if msg.get('method') == 'initialize':
            sid = 'S%d' % len(srv.seen)
            out = {'jsonrpc': '2.0', 'id': msg['id'], 'result': {'protocolVersion': '2025-06-18', 'capabilities': {}}}
        elif msg.get('id') is None:
            self.send_response(202)
            self.end_headers()
            return
        elif msg['method'] == 'tools/list':
            out = {'jsonrpc': '2.0', 'id': msg['id'], 'result': {'tools': [{'name': n} for n in srv.tools]}}
        else:
            out = {'jsonrpc': '2.0', 'id': msg['id'],
                   'result': {'content': [{'type': 'text', 'text': 'echo %s' % self.headers.get('Mcp-Session-Id')}]}}
        body = json.dumps(out).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        if sid:
            self.send_header('Mcp-Session-Id', sid)
        self.end_headers()
        self.wfile.write(body)


def test_bridge_passes_calls_on_with_the_agents_name_and_tells_when_tools_differ():
    import mcpserver
    srv = HTTPServer(('127.0.0.1', 0), _Fake)
    srv.seen = []
    srv.tools = ['skyforge_status']             # (an older Skyforge: fewer tools than the bridge gave)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as home:
            out = _bridge([{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                            'params': {'protocolVersion': '2025-06-18', 'capabilities': {},
                                       'clientInfo': {'name': 'claude-code'}}},
                           {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                           {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                            'params': {'name': 'skyforge_status', 'arguments': {}}}],
                          '--home', home, '--port', str(srv.server_port), '--key', 'k')
    finally:
        srv.shutdown()
    assert len(out[1]['result']['tools']) == len(mcpserver.TOOLS)
    methods = [m for m, _s, _p in srv.seen]
    assert methods[:3] == ['initialize', 'notifications/initialized', 'tools/list'], methods
    assert srv.seen[0][2]['clientInfo']['name'] == 'claude-code'           # (the agent's own name, for its Undo steps)
    assert srv.seen[-1][0] == 'tools/call' and srv.seen[-1][1] == 'S1'      # (in the session opened for it)
    assert any(m.get('method') == 'notifications/tools/list_changed' for m in out)
    call = [m for m in out if m.get('id') == 3][0]
    assert call['result']['content'][0]['text'] == 'echo S1'


def test_bridge_says_when_skyforge_refuses_the_agent():
    class Refuse(_Fake):
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            self.send_response(403)
            self.end_headers()
            self.wfile.write(b'Coding agents are switched off.')
    srv = HTTPServer(('127.0.0.1', 0), Refuse)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as home:
            out = _bridge([{'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                            'params': {'name': 'skyforge_status', 'arguments': {}}}],
                          '--home', home, '--port', str(srv.server_port), '--key', 'k')
    finally:
        srv.shutdown()
    r = out[0]['result']
    assert r['isError'] and 'Coding agents' in r['content'][0]['text'], r


def test_connect_claude_code_writes_the_bridge():
    import mcpserver
    was_cli, was_dir = mcpserver.claude_cli, os.environ.get('CLAUDE_CONFIG_DIR')
    with tempfile.TemporaryDirectory() as d:
        os.environ['CLAUDE_CONFIG_DIR'] = d
        mcpserver.claude_cli = lambda: None       # (never the real `claude mcp add`: it changes the user's settings)
        try:
            p = os.path.join(d, '.claude.json')
            with open(p, 'w', encoding='utf-8') as f:
                json.dump({'mcpServers': {'skyforge': {'type': 'http', 'url': 'http://127.0.0.1:8781/mcp?key=x'},
                                          'other': {'type': 'stdio', 'command': 'x'}}, 'keep': 1}, f)
            assert mcpserver.claude_code('a')['connected'] == 'old'        # (the address: not what we want now)
            st = mcpserver.connect_claude_code('http://127.0.0.1:8781/mcp?key=x')
            assert st['connected'] == 'yes'
            with open(p, encoding='utf-8') as f:
                d2 = json.load(f)
            e = d2['mcpServers']['skyforge']
            assert e['type'] == 'stdio' and e['args'] == [BRIDGE] and os.path.isfile(e['command']), e
            assert d2['mcpServers']['other'] == {'type': 'stdio', 'command': 'x'} and d2['keep'] == 1
            try:
                mcpserver.connect_claude_code('')
                assert False, 'connected with agents switched off'
            except ValueError:
                pass
        finally:
            mcpserver.claude_cli = was_cli
            if was_dir is None:
                os.environ.pop('CLAUDE_CONFIG_DIR', None)
            else:
                os.environ['CLAUDE_CONFIG_DIR'] = was_dir


def test_bridge_never_starts_skyforge():
    """A tool call while Skyforge is closed is refused with 'open Skyforge first'; nothing is started (the owner,
    8 Dec 2026: an agent's call had opened Skyforge in the background unasked)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('mcp_stdio_t', BRIDGE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    started = []
    m._where = lambda: (None, None)
    m._start = lambda: started.append(1)
    port, _key, why = m._ensure()
    assert port is None and not started and 'open Skyforge' in why, why

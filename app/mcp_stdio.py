"""Skyforge's MCP server over stdio: what Claude Code (and any agent that starts a command) is connected to. It
passes each JSON-RPC message on to the running Skyforge (mcpserver.py, at /mcp) and writes back its answer, one line
each. Things an agent must never have to do by hand (the owner, 4 Dec 2026: "i do NOT want to have to click and type
a bunch of shit to get you to link to a program you built"):

- The tool list comes from this copy of Skyforge (mcpserver.TOOLS), so an agent session started while Skyforge is
  closed still gets every tool; nothing to reconnect.
- A tool call while Skyforge isn't running is refused with 'open Skyforge first' (it was started here until 8 Dec 2026)
  and waits for it to load.
- When Skyforge is restarted (an update), the next call opens a new session with it by itself; when its tool list
  differs from the one given, the agent is told (notifications/tools/list_changed).

Skyforge's folder, port and the agents' key are found by themselves (SKYFORGE_HOME, this copy's folder, then the
installed places); --home, --port and --key set them. After Morrowind Workshop's.

    "<Skyforge>/python/python.exe" "<Skyforge>/app/mcp_stdio.py"        (Edit > Coding agents connects it)
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

APP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP)
try:
    import mcpserver                    # (standard library only: the tool list and words, nothing started)
except Exception:                       # noqa: BLE001  (an older copy: the running Skyforge's list is used)
    mcpserver = None

START_WAIT = 240                        # seconds a start may take (the game's files load first)


def _arg(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv[:-1] else None


def _homes():
    """Folders that may be Skyforge's home, most likely first."""
    out = []
    for h in (_arg('--home'), os.environ.get('SKYFORGE_HOME'), os.path.dirname(APP)):
        if h:
            out.append(h)
    local = os.environ.get('LOCALAPPDATA')
    if local:
        out += [os.path.join(local, 'Skyforge'), os.path.join(local, 'Programs', 'Skyforge')]
    seen, uniq = set(), []
    for h in out:
        k = os.path.normcase(os.path.abspath(h))
        if k not in seen:
            seen.add(k)
            uniq.append(h)
    return uniq


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _home():
    """The home with Skyforge's settings (where the key is), else the first."""
    homes = _homes()
    for h in homes:
        if os.path.isfile(os.path.join(h, 'skyforge_settings.json')):
            return h
    return homes[0]


def _alive(port):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%s/api/changes?since=0' % port, timeout=4) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _where():
    """(port, key) of a Skyforge answering now, else (None, key)."""
    home = _home()
    key = _arg('--key') or _read(os.path.join(home, 'skyforge_settings.json')).get('mcp_key')
    port = _arg('--port') or _read(os.path.join(home, 'skyforge_running.json')).get('port')
    if port and _alive(port):
        return port, key
    return None, key


def _start():
    """Start Skyforge (its launcher when there is one: the window and tray as the user knows them)."""
    home = _home()
    prog = os.path.dirname(APP)
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    exe = os.path.join(prog, 'Skyforge.exe')
    if os.name == 'nt' and not os.path.isfile(exe):
        exe = os.path.join(home, 'Skyforge.exe')
    if os.name == 'nt' and os.path.isfile(exe):
        subprocess.Popen([exe], cwd=os.path.dirname(exe), creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0), **kw)
        return
    py = sys.executable
    if os.name == 'nt' and py.lower().endswith('python.exe') and os.path.isfile(py[:-10] + 'pythonw.exe'):
        py = py[:-10] + 'pythonw.exe'
    subprocess.Popen([py, os.path.join(APP, 'server.py')], cwd=APP, creationflags=flags, **kw)


def _ensure():
    """(port, key, why-not): Skyforge answering. It is never started from here (the owner, 8 Dec 2026: an agent's
    call had opened Skyforge in the background unasked): the agent is told to ask the user to open it."""
    port, key = _where()
    if port:
        return port, key, None
    return None, key, "Skyforge isn't open. Ask the user to open Skyforge, then try again."
    try:
        _start()
    except OSError as e:
        return None, key, 'Skyforge isn\'t running and couldn\'t be started (%s): start it, then try again.' % e
    end = time.time() + START_WAIT
    while time.time() < end:
        time.sleep(2)
        port, key = _where()
        if port:
            return port, key, None
    return None, key, 'Skyforge was started but hasn\'t answered in %d s: is its window showing a question?' % START_WAIT


def _send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + '\n')
    sys.stdout.flush()


class Link:
    """The session with the running Skyforge, opened again whenever Skyforge is restarted."""

    def __init__(self):
        self.init = None            # the agent's initialize message, replayed to each Skyforge
        self.session = None
        self.port = None
        self.tools = None           # names given to the agent

    def post(self, port, key, msg):
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.session and self.port == port:
            headers['Mcp-Session-Id'] = self.session
        url = 'http://127.0.0.1:%s/mcp?key=%s' % (port, key or '')
        req = urllib.request.Request(url, data=json.dumps(msg).encode('utf-8'), headers=headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=1800) as r:
                sid = r.headers.get('Mcp-Session-Id')
                body = r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            sid, body = None, e.read().decode('utf-8', 'replace')
            if e.code in (401, 403, 404):
                raise PermissionError(body.strip()[:300] or 'Skyforge refused the agent (%d).' % e.code)
        if sid:
            self.session = sid
        if not body.strip():
            return None
        try:
            return json.loads(body)
        except ValueError:
            return None

    def connect(self, port, key):
        """A session with this Skyforge (initialize replayed); tells the agent when its tools differ."""
        if self.port == port and self.session:
            return
        self.session, self.port = None, port
        init = self.init or {'jsonrpc': '2.0', 'id': 0, 'method': 'initialize',
                             'params': {'protocolVersion': '2025-06-18', 'capabilities': {},
                                        'clientInfo': {'name': 'agent'}}}
        self.post(port, key, dict(init, id='bridge-init'))
        self.post(port, key, {'jsonrpc': '2.0', 'method': 'notifications/initialized'})
        out = self.post(port, key, {'jsonrpc': '2.0', 'id': 'bridge-tools', 'method': 'tools/list'}) or {}
        names = sorted(t.get('name') for t in ((out.get('result') or {}).get('tools') or []))
        if self.tools is not None and names and names != self.tools:
            self.tools = names
            _send({'jsonrpc': '2.0', 'method': 'notifications/tools/list_changed'})


def _local_tools(link):
    """The tool list given to the agent: this copy's own, else the running Skyforge's."""
    if mcpserver is not None:
        tools = mcpserver.TOOLS
    else:
        port, key, why = _ensure()
        if why:
            raise RuntimeError(why)
        link.connect(port, key)
        out = link.post(port, key, {'jsonrpc': '2.0', 'id': 'bridge-tools', 'method': 'tools/list'}) or {}
        tools = (out.get('result') or {}).get('tools') or []
    link.tools = sorted(t.get('name') for t in tools)
    return tools


def handle(link, msg):
    mid = msg.get('id') if isinstance(msg, dict) else None
    method = msg.get('method') if isinstance(msg, dict) else None
    if method == 'initialize':
        link.init = msg
        if mcpserver is not None:
            p = msg.get('params') or {}
            want = p.get('protocolVersion')
            return {'jsonrpc': '2.0', 'id': mid, 'result': {
                'protocolVersion': want if want in mcpserver.PROTOCOLS else mcpserver.PROTOCOLS[0],
                'capabilities': {'tools': {'listChanged': True}},
                'serverInfo': {'name': mcpserver.SERVER_NAME, 'title': 'Skyforge', 'version': _version()},
                'instructions': mcpserver.INSTRUCTIONS}}
    if method == 'ping':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {}}
    if method == 'tools/list':
        try:
            return {'jsonrpc': '2.0', 'id': mid, 'result': {'tools': _local_tools(link)}}
        except RuntimeError as e:
            return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32000, 'message': str(e)}}
    if method in ('prompts/list',):
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'prompts': []}}
    if method in ('resources/list', 'resources/templates/list'):
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'resources': [], 'resourceTemplates': []}}
    if mid is None:                                  # (notifications: only to a Skyforge already running)
        port, key = _where()
        if port and link.session and link.port == port:
            try:
                link.post(port, key, msg)
            except (urllib.error.URLError, OSError):
                pass
        return None
    port, key, why = _ensure()
    if why:
        return _answer_error(mid, msg, why)
    for attempt in (1, 2):
        try:
            link.connect(port, key)
            out = link.post(port, key, msg)
        except PermissionError as e:
            return _answer_error(mid, msg, 'Skyforge refused the agent: %s. In Skyforge: Edit › Coding agents, '
                                           '"Let coding agents connect".' % e)
        except (urllib.error.URLError, OSError):
            link.session = None                      # (Skyforge closed or restarted meanwhile: once more)
            port, key, why = _ensure()
            if why:
                return _answer_error(mid, msg, why)
            continue
        if out is None:
            return None
        if isinstance(out, dict) and out.get('id') is None and 'error' in out:
            out['id'] = mid                          # (a refusal before the message was read: given its id)
        return out
    return _answer_error(mid, msg, 'Skyforge isn\'t answering: is it running?')


def _answer_error(mid, msg, text):
    if msg.get('method') == 'tools/call':            # (as a tool's answer, so the agent reads it)
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'content': [{'type': 'text', 'text': text}], 'isError': True}}
    return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32000, 'message': text}}


def _version():
    try:
        import version
        return version.VERSION
    except Exception:                                # noqa: BLE001
        return ''


def main():
    # (MCP over stdio is UTF-8 both ways; on Windows a pipe otherwise gets the console's code page, so a "›" in an
    # answer reached the agent as a byte that isn't UTF-8 and the line couldn't be read)
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding='utf-8', newline='\n' if s is sys.stdout else None)
        except (AttributeError, ValueError):
            pass
    link = Link()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            _send({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error.'}})
            continue
        if not isinstance(msg, dict):
            _send({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Not a JSON-RPC message.'}})
            continue
        out = handle(link, msg)
        if out is not None:
            _send(out)


if __name__ == '__main__':
    main()

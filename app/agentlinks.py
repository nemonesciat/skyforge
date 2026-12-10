"""Coding agents on this PC, connected to Skyforge with one click each (Edit > Coding agents).

The owner, 10 Dec 2026: "im worried that agent connect window is going to become a bit crowded, maybe there should be
a universal solution to connecting agents with a click?" One table of connectors instead of a button per program:
for each agent program, where it keeps its MCP servers, in what format, and how Skyforge's stdio bridge
(mcpserver.stdio_entry: this copy's Python + mcp_stdio.py) goes in and comes out. The window shows only the programs
found on this PC (their settings folder or their program), each with one Connect / Disconnect.

Rules, as for Claude Code and OpenCode before: nothing is written until the user clicks; the old file is copied to
backups/ first; only Skyforge's own entry ('skyforge') is added, changed or taken out, everything else kept as it was
(a file with comments in it is refused rather than rewritten without them, except OpenCode's, as before); the file is
read back after writing. Tests use made-up folders (HOME, APPDATA, XDG_CONFIG_HOME, CODEX_HOME, HERMES_HOME pointed
elsewhere) and never a real program's settings."""
import json
import os
import re
import shutil
import time

import home

NAME = 'skyforge'


def _home():
    return os.environ.get('USERPROFILE') or os.path.expanduser('~')


def _appdata():
    return os.environ.get('APPDATA') or os.path.join(_home(), 'AppData', 'Roaming')


def _which(*names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def _hermes_home():
    h = os.environ.get('HERMES_HOME')
    if not h and os.name == 'nt':
        try:                                    # (set for the user after Skyforge started: Windows keeps it here)
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                h = winreg.QueryValueEx(k, 'HERMES_HOME')[0]
        except OSError:
            h = None
    return h or os.path.join(_home(), '.hermes')


def _codex_home():
    return os.environ.get('CODEX_HOME') or os.path.join(_home(), '.codex')


def entry():
    import mcpserver
    e = mcpserver.stdio_entry()
    return e['command'], list(e['args'])


def _norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def _same(command, args):
    want_c, want_a = entry()
    try:
        return _norm(command) == _norm(want_c) and [_norm(a) for a in (args or [])] == [_norm(a) for a in want_a]
    except (TypeError, ValueError):
        return False


def _backup(path, tag):
    if os.path.isfile(path):
        os.makedirs(home.BACKUPS, exist_ok=True)
        stem = os.path.join(home.BACKUPS, '%s-%s' % (tag, time.strftime('%Y%m%d-%H%M%S')))
        ext, n = os.path.splitext(path)[1] or '.txt', 1
        dest = stem + ext
        while os.path.exists(dest):            # (two writes in one second: neither copy lost)
            n += 1
            dest = '%s-%d%s' % (stem, n, ext)
        shutil.copy2(path, dest)


def _read(path):
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        return f.read()


# ---------------------------------------------------------------- JSON settings: {"mcpServers": {name: {...}}}
class JsonAgent:
    """A program whose MCP servers are a JSON object under `key` (mcpServers for most; VS Code's mcp.json 'servers')."""
    def __init__(self, id, name, path, folder, key='mcpServers', exe=(), vscode=False, note=''):
        self.id, self.name, self._path, self._folder, self.key, self.exe = id, name, path, folder, key, exe
        self.vscode, self.note = vscode, note

    def path(self):
        return self._path()

    def here(self):
        return os.path.isfile(self.path()) or os.path.isdir(self._folder()) or bool(self.exe and _which(*self.exe))

    def _load(self):
        p = self.path()
        if not os.path.isfile(p):
            return {}, False
        text = _read(p)
        if not text.strip():
            return {}, True
        try:
            d = json.loads(text)
        except ValueError:
            import mcpserver
            try:
                mcpserver.jsonc_load(text)
            except ValueError as e:
                raise ValueError('%s\'s settings file couldn\'t be read (%s): nothing was changed.' % (self.name, e))
            raise ValueError('%s\'s settings file has comments in it, which rewriting would lose: add Skyforge by hand '
                             '(Other agent below has the lines). Nothing was changed.' % self.name)
        if not isinstance(d, dict):
            raise ValueError('%s\'s settings file isn\'t as expected: nothing was changed.' % self.name)
        return d, True

    def state(self):
        try:
            d, _ = self._load()
        except ValueError:
            return 'unreadable'
        e = (d.get(self.key) or {}).get(NAME) if isinstance(d.get(self.key), dict) else None
        if not e:
            return 'no'
        return 'yes' if isinstance(e, dict) and _same(e.get('command'), e.get('args')) and not e.get('disabled') else 'old'

    def _write(self, d):
        p = self.path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        _backup(p, self.id)
        home.write_text(p, json.dumps(d, indent=2, ensure_ascii=False) + '\n')

    def connect(self):
        d, _ = self._load()
        servers = d.get(self.key) if isinstance(d.get(self.key), dict) else {}
        c, a = entry()
        servers[NAME] = {'type': 'stdio', 'command': c, 'args': a} if self.vscode else {'command': c, 'args': a}
        d[self.key] = servers
        self._write(d)

    def disconnect(self):
        d, found = self._load()
        servers = d.get(self.key)
        if not found or not isinstance(servers, dict) or NAME not in servers:
            return
        del servers[NAME]
        self._write(d)


# ---------------------------------------------------------------- Hermes Agent: config.yaml, mcp_servers: name: {...}
# (Hermes's own `hermes mcp add` asks a question and needs its own Python; its file is YAML. Skyforge reads and writes
# only the `mcp_servers:` block, as the file has it: two-space entries, command / args / enabled, single-quoted paths)
class HermesAgent:
    id, name, note = 'hermes', 'Hermes Agent', ''

    def path(self):
        return os.path.join(_hermes_home(), 'config.yaml')

    def here(self):
        return os.path.isfile(self.path()) or bool(_which('hermes'))

    @staticmethod
    def _block(lines):
        """(start, end) of the top-level mcp_servers: block's lines, or None."""
        for i, ln in enumerate(lines):
            if re.match(r'^mcp_servers\s*:', ln):
                rest = ln.split(':', 1)[1].strip()
                if rest and not rest.startswith('#') and rest not in ('{}', ''):
                    raise ValueError('Hermes\'s mcp_servers is written on one line: add Skyforge by hand (Other agent '
                                     'below has the lines). Nothing was changed.')
                j = i + 1
                while j < len(lines) and (not lines[j].strip() or lines[j].startswith((' ', '\t'))):
                    j += 1
                while j > i + 1 and not lines[j - 1].strip():
                    j -= 1
                return i, j, rest == '{}'
        return None

    @staticmethod
    def _entry_span(lines, b):
        """(start, end) of '  skyforge:' and its deeper-indented lines inside the block."""
        i, j, _ = b
        for k in range(i + 1, j):
            if re.match(r'^  %s\s*:\s*$' % NAME, lines[k]):
                m = k + 1
                while m < j and (not lines[m].strip() or len(lines[m]) - len(lines[m].lstrip()) > 2):
                    m += 1
                return k, m
        return None

    def _lines(self):
        p = self.path()
        return _read(p).split('\n') if os.path.isfile(p) else []

    def state(self):
        try:
            lines = self._lines()
            b = self._block(lines)
        except (OSError, ValueError):
            return 'unreadable'
        if not b:
            return 'no'
        span = self._entry_span(lines, b)
        if not span:
            return 'no'
        body = lines[span[0] + 1:span[1]]
        cmd, args, on = None, [], True
        in_args = False
        for ln in body:
            s = ln.strip()
            if s.startswith('command:'):
                cmd, in_args = _yaml_scalar(s[8:]), False
            elif s.startswith('args:'):
                in_args = True
                rest = s[5:].strip()
                if rest.startswith('['):
                    args = [_yaml_scalar(x) for x in rest.strip('[]').split(',') if x.strip()]
                    in_args = False
            elif in_args and s.startswith('- '):
                args.append(_yaml_scalar(s[2:]))
            elif s.startswith('enabled:'):
                on = s[8:].strip().lower() not in ('false', 'no', 'off')
                in_args = False
        return 'yes' if cmd and _same(cmd, args) and on else 'old'

    def _write(self, lines):
        p = self.path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        _backup(p, 'hermes-config')
        home.write_text(p, '\n'.join(lines))

    def connect(self):
        lines = self._lines()
        c, a = entry()
        mine = ['  %s:' % NAME, '    command: %s' % _yaml_q(c), '    args:'] + ['      - %s' % _yaml_q(x) for x in a] + \
               ['    enabled: true']
        b = self._block(lines)
        if not b:
            if lines and lines[-1].strip():
                lines.append('')
            lines += ['mcp_servers:'] + mine + ['']
        else:
            i, j, inline = b
            if inline:
                lines[i] = 'mcp_servers:'
            span = self._entry_span(lines, b)
            if span:
                lines[span[0]:span[1]] = mine
            else:
                lines[j:j] = mine
        self._write(lines)

    def disconnect(self):
        lines = self._lines()
        b = self._block(lines)
        span = b and self._entry_span(lines, b)
        if not span:
            return
        del lines[span[0]:span[1]]
        b = self._block(lines)
        if b and b[1] == b[0] + 1:
            lines[b[0]] = 'mcp_servers: {}'
        self._write(lines)


def _yaml_q(s):
    return "'" + str(s).replace("'", "''") + "'"


def _yaml_scalar(s):
    s = s.split(' #', 1)[0].strip()
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return json.loads(s)
    return s


# ---------------------------------------------------------------- Codex CLI: config.toml, [mcp_servers.name]
class CodexAgent:
    id, name, note = 'codex', 'Codex CLI', ''

    def path(self):
        return os.path.join(_codex_home(), 'config.toml')

    def here(self):
        return os.path.isfile(self.path()) or os.path.isdir(_codex_home()) or bool(_which('codex'))

    @staticmethod
    def _span(lines):
        for i, ln in enumerate(lines):
            if re.match(r'^\s*\[\s*mcp_servers\.["\']?%s["\']?\s*\]\s*(#.*)?$' % NAME, ln):
                j = i + 1
                while j < len(lines) and not re.match(r'^\s*\[', lines[j]):
                    j += 1
                while j > i + 1 and not lines[j - 1].strip():
                    j -= 1
                return i, j
        return None

    def _lines(self):
        p = self.path()
        return _read(p).split('\n') if os.path.isfile(p) else []

    def state(self):
        try:
            lines = self._lines()
        except OSError:
            return 'unreadable'
        span = self._span(lines)
        if not span:
            return 'no'
        cmd, args = None, []
        for ln in lines[span[0] + 1:span[1]]:
            m = re.match(r'^\s*command\s*=\s*(.+?)\s*(#.*)?$', ln)
            if m:
                cmd = _toml_str(m.group(1))
            m = re.match(r'^\s*args\s*=\s*\[(.*)\]\s*(#.*)?$', ln)
            if m:
                args = [_toml_str(x) for x in re.findall(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", m.group(1))]
        return 'yes' if cmd and _same(cmd, args) else 'old'

    def _write(self, lines):
        p = self.path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        _backup(p, 'codex-config')
        home.write_text(p, '\n'.join(lines))

    def connect(self):
        c, a = entry()
        if any("'" in x for x in [c] + a):
            raise ValueError('Skyforge\'s folder has a \' in its name, which Codex\'s settings can\'t hold as written '
                             'here: add it by hand (Other agent below). Nothing was changed.')
        mine = ['[mcp_servers.%s]' % NAME, "command = '%s'" % c, 'args = [%s]' % ', '.join("'%s'" % x for x in a)]
        lines = self._lines()
        span = self._span(lines)
        if span:
            lines[span[0]:span[1]] = mine
        else:
            while lines and not lines[-1].strip():
                lines.pop()
            lines += ([''] if lines else []) + mine + ['']
        self._write(lines)

    def disconnect(self):
        lines = self._lines()
        span = self._span(lines)
        if not span:
            return
        del lines[span[0]:span[1]]
        self._write(lines)


def _toml_str(s):
    s = s.strip()
    if s.startswith("'") and s.endswith("'"):
        return s[1:-1]
    if s.startswith('"') and s.endswith('"'):
        return json.loads(s)
    return s


# ---------------------------------------------------------------- Claude Code and OpenCode: mcpserver's own, as before
class ClaudeCodeAgent:
    id, name, note = 'claude', 'Claude Code', 'Start a new Claude Code session after connecting.'

    def path(self):
        import mcpserver
        return mcpserver._claude_json()

    def here(self):
        import mcpserver
        return mcpserver.claude_code('')['here']

    def state(self):
        import mcpserver
        c = mcpserver.claude_code('')['connected']
        return c

    def connect(self, addr):
        import mcpserver
        mcpserver.connect_claude_code(addr)

    def disconnect(self):
        import mcpserver
        import subprocess
        cli = mcpserver.claude_cli()
        if cli:
            subprocess.run([cli, 'mcp', 'remove', '--scope', 'user', NAME], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=120, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        p = self.path()
        if self.state() != 'no' and os.path.isfile(p):
            d = json.loads(_read(p))
            if NAME in (d.get('mcpServers') or {}):
                _backup(p, 'claude.json')
                del d['mcpServers'][NAME]
                home.write_text(p, json.dumps(d, indent=2, ensure_ascii=False))


class OpenCodeAgent:
    id, name, note = 'opencode', 'OpenCode', 'Start OpenCode again after connecting.'

    def path(self):
        import mcpserver
        return mcpserver._opencode_file()

    def here(self):
        import mcpserver
        return mcpserver.opencode()['here']

    def state(self):
        import mcpserver
        return mcpserver.opencode()['connected']

    def connect(self, addr):
        import mcpserver
        mcpserver.connect_opencode(addr)

    def disconnect(self):
        import mcpserver
        p = self.path()
        if not os.path.isfile(p):
            return
        d = mcpserver.jsonc_load(_read(p))
        if NAME not in (d.get('mcp') or {}):
            return
        _backup(p, 'opencode')
        del d['mcp'][NAME]
        brief = os.path.join(mcpserver._opencode_dir(), 'skyforge.md').replace(os.sep, '/').lower()
        if isinstance(d.get('instructions'), list):
            d['instructions'] = [x for x in d['instructions'] if str(x).replace(chr(92), '/').lower() != brief]
        home.write_text(p, json.dumps(d, indent=2, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------- the table
def _vscode_user():
    return os.path.join(_appdata(), 'Code', 'User')


AGENTS = [
    ClaudeCodeAgent(),
    OpenCodeAgent(),
    HermesAgent(),
    CodexAgent(),
    JsonAgent('claude-desktop', 'Claude Desktop', lambda: os.path.join(_appdata(), 'Claude', 'claude_desktop_config.json'),
              lambda: os.path.join(_appdata(), 'Claude'), note='Quit and start Claude Desktop again after connecting.'),
    JsonAgent('cursor', 'Cursor', lambda: os.path.join(_home(), '.cursor', 'mcp.json'),
              lambda: os.path.join(_home(), '.cursor'), exe=('cursor',)),
    JsonAgent('gemini', 'Gemini CLI', lambda: os.path.join(_home(), '.gemini', 'settings.json'),
              lambda: os.path.join(_home(), '.gemini'), exe=('gemini',)),
    JsonAgent('vscode', 'VS Code (Copilot agent mode)', lambda: os.path.join(_vscode_user(), 'mcp.json'),
              _vscode_user, key='servers', vscode=True, exe=('code',)),
    JsonAgent('cline', 'Cline (in VS Code)', lambda: os.path.join(_vscode_user(), 'globalStorage', 'saoudrizwan.claude-dev',
                                                                  'settings', 'cline_mcp_settings.json'),
              lambda: os.path.join(_vscode_user(), 'globalStorage', 'saoudrizwan.claude-dev')),
    JsonAgent('windsurf', 'Windsurf', lambda: os.path.join(_home(), '.codeium', 'windsurf', 'mcp_config.json'),
              lambda: os.path.join(_home(), '.codeium', 'windsurf')),
    JsonAgent('lmstudio', 'LM Studio', lambda: os.path.join(_home(), '.lmstudio', 'mcp.json'),
              lambda: os.path.join(_home(), '.lmstudio')),
]
BY_ID = {a.id: a for a in AGENTS}


def found():
    """The agents on this PC: [{id, name, state ('yes' | 'old' | 'no' | 'unreadable'), file, note}]."""
    out = []
    for a in AGENTS:
        try:
            if not a.here():
                continue
            st = a.state()
        except Exception as e:                  # (one program's odd file never hides the rest)
            st = 'unreadable'
        out.append({'id': a.id, 'name': a.name, 'state': st, 'file': a.path(), 'note': a.note})
    return out


def act(agent_id, do, addr):
    """Connect or disconnect one agent: the user's click. Returns its row afterwards."""
    a = BY_ID.get(agent_id)
    if not a:
        raise ValueError('No agent called %r.' % agent_id)
    if do == 'connect':
        if not addr:
            raise ValueError('Tick "Let coding agents connect" first.')
        a.connect(addr) if isinstance(a, (ClaudeCodeAgent, OpenCodeAgent)) else a.connect()
        if a.state() != 'yes':
            raise ValueError('%s\'s settings were written, but don\'t show Skyforge when read back.' % a.name)
    elif do == 'disconnect':
        a.disconnect()
        if a.state() not in ('no',):
            raise ValueError('%s still lists Skyforge after taking it out: look at %s.' % (a.name, a.path()))
    else:
        raise ValueError('do is connect or disconnect.')
    return {'id': a.id, 'name': a.name, 'state': a.state(), 'file': a.path(), 'note': a.note}


def snippets(addr):
    """Copy-ready lines for an agent not in the list: the command, JSON (mcpServers), YAML and TOML forms, the address."""
    c, a = entry()
    js = json.dumps({'mcpServers': {NAME: {'command': c, 'args': a}}}, indent=2)
    yaml = '\n'.join(['mcp_servers:', '  %s:' % NAME, '    command: %s' % _yaml_q(c), '    args:'] +
                     ['      - %s' % _yaml_q(x) for x in a])
    toml = '\n'.join(['[mcp_servers.%s]' % NAME, "command = '%s'" % c, 'args = [%s]' % ', '.join("'%s'" % x for x in a)])
    return {'command': ' '.join('"%s"' % p for p in [c] + a), 'json': js, 'yaml': yaml, 'toml': toml, 'address': addr}

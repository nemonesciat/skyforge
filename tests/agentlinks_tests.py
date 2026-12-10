"""Edit > Coding agents: any agent on this PC connected with one click (agentlinks.py). Made-up settings folders only:
HOME, APPDATA, XDG_CONFIG_HOME, CODEX_HOME, HERMES_HOME, CLAUDE_CONFIG_DIR and PATH all point into a temp folder, so
no real program's settings are read or written and no program is run."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _fake_pc():
    root = tempfile.mkdtemp(prefix='sf-agentlinks-')
    env = {'USERPROFILE': os.path.join(root, 'home'), 'HOME': os.path.join(root, 'home'),
           'APPDATA': os.path.join(root, 'appdata'), 'XDG_CONFIG_HOME': os.path.join(root, 'xdg'),
           'CODEX_HOME': os.path.join(root, 'codex'), 'HERMES_HOME': os.path.join(root, 'hermes'),
           'CLAUDE_CONFIG_DIR': os.path.join(root, 'claude'), 'PATH': os.path.join(root, 'nobin')}
    for k in ('home', 'appdata', 'nobin', 'backups'):
        os.makedirs(os.path.join(root, k), exist_ok=True)
    return root, env


def test_any_agent_connects_with_one_click():
    import home
    import agentlinks
    root, env = _fake_pc()
    was = {k: os.environ.get(k) for k in env}
    was_backups = home.BACKUPS
    os.environ.update(env)
    home.BACKUPS = os.path.join(root, 'backups')
    try:
        assert agentlinks.found() == [], agentlinks.found()            # (nothing on this made-up PC)
        cmd, args = agentlinks.entry()

        # Hermes: YAML, another server and the rest of the file kept
        os.makedirs(env['HERMES_HOME'])
        hy = os.path.join(env['HERMES_HOME'], 'config.yaml')
        before = ('model:\n  default: some-model\n\nmcp_servers:\n  other:\n    command: other.exe\n    args:\n'
                  '      - --flag\n\n# ====\n# Web Dashboard\n# ====\ndashboard:\n  port: 9000\n')
        with open(hy, 'w', encoding='utf-8') as f:
            f.write(before)
        # Codex: TOML with other tables
        os.makedirs(env['CODEX_HOME'])
        ct = os.path.join(env['CODEX_HOME'], 'config.toml')
        with open(ct, 'w', encoding='utf-8') as f:
            f.write('model = "x"\n\n[mcp_servers.other]\ncommand = "o"\nargs = []\n\n[profiles.fast]\nmodel = "y"\n')
        # Claude Desktop: JSON with another server and other settings
        os.makedirs(os.path.join(env['APPDATA'], 'Claude'))
        cd = os.path.join(env['APPDATA'], 'Claude', 'claude_desktop_config.json')
        with open(cd, 'w', encoding='utf-8') as f:
            json.dump({'mcpServers': {'other': {'command': 'o'}}, 'theme': 'dark'}, f)
        # VS Code: its own key and type; Cursor: only its folder
        vs = os.path.join(env['APPDATA'], 'Code', 'User')
        os.makedirs(vs)
        os.makedirs(os.path.join(env['HOME'], '.cursor'))
        # Gemini: a settings file with comments is refused, untouched
        os.makedirs(os.path.join(env['HOME'], '.gemini'))
        gm = os.path.join(env['HOME'], '.gemini', 'settings.json')
        with open(gm, 'w', encoding='utf-8') as f:
            f.write('{\n  // mine\n  "theme": "x"\n}\n')

        rows = {r['id']: r for r in agentlinks.found()}
        assert set(rows) == {'hermes', 'codex', 'claude-desktop', 'vscode', 'cursor', 'gemini'}, rows
        assert all(r['state'] == 'no' for k, r in rows.items() if k != 'gemini'), rows
        try:
            agentlinks.act('hermes', 'connect', '')
            assert False
        except ValueError as e:
            assert 'Let agents connect' in str(e)
        addr = 'http://127.0.0.1:9/mcp?key=k'
        for a in ('hermes', 'codex', 'claude-desktop', 'vscode', 'cursor'):
            assert agentlinks.act(a, 'connect', addr)['state'] == 'yes', a
        try:
            agentlinks.act('gemini', 'connect', addr)
            assert False
        except ValueError as e:
            assert 'comments' in str(e)
        with open(gm, encoding='utf-8') as f:
            assert '// mine' in f.read()

        text = open(hy, encoding='utf-8').read()
        assert 'model:\n  default: some-model' in text and '  other:\n    command: other.exe' in text
        assert 'dashboard:\n  port: 9000' in text and '  skyforge:\n' in text
        assert text.index('  skyforge:') < text.index('# Web Dashboard')        # (inside mcp_servers, not after)
        t = open(ct, encoding='utf-8').read()
        assert '[mcp_servers.other]' in t and '[profiles.fast]' in t and '[mcp_servers.skyforge]' in t
        d = json.load(open(cd, encoding='utf-8'))
        assert d['theme'] == 'dark' and d['mcpServers']['other'] == {'command': 'o'}
        assert d['mcpServers']['skyforge'] == {'command': cmd, 'args': args}
        v = json.load(open(os.path.join(vs, 'mcp.json'), encoding='utf-8'))
        assert v['servers']['skyforge']['type'] == 'stdio'
        # connecting again changes nothing but Skyforge's own entry (no second copy)
        agentlinks.act('hermes', 'connect', addr)
        assert open(hy, encoding='utf-8').read().count('  skyforge:') == 1
        agentlinks.act('codex', 'connect', addr)
        assert open(ct, encoding='utf-8').read().count('[mcp_servers.skyforge]') == 1
        # another copy's entry shows as 'old'
        d['mcpServers']['skyforge']['command'] = r'C:\elsewhere\python.exe'
        json.dump(d, open(cd, 'w', encoding='utf-8'))
        assert {r['id']: r for r in agentlinks.found()}['claude-desktop']['state'] == 'old'

        for a in ('hermes', 'codex', 'claude-desktop', 'vscode', 'cursor'):
            assert agentlinks.act(a, 'disconnect', addr)['state'] == 'no', a
        assert open(hy, encoding='utf-8').read().replace('\n\n', '\n') == before.replace('\n\n', '\n')
        t = open(ct, encoding='utf-8').read()
        assert '[mcp_servers.other]' in t and '[profiles.fast]' in t and 'skyforge' not in t
        d = json.load(open(cd, encoding='utf-8'))
        assert 'skyforge' not in d['mcpServers'] and d['mcpServers']['other'] == {'command': 'o'}
        assert len(os.listdir(home.BACKUPS)) >= 8                      # (every write kept the file before it)

        # Hermes with no mcp_servers yet, and with the one-line empty form
        with open(hy, 'w', encoding='utf-8') as f:
            f.write('model:\n  default: m\n')
        agentlinks.act('hermes', 'connect', addr)
        assert open(hy, encoding='utf-8').read().startswith('model:\n  default: m\n')
        agentlinks.act('hermes', 'disconnect', addr)
        with open(hy, 'w', encoding='utf-8') as f:
            f.write('mcp_servers: {}\nother: 1\n')
        agentlinks.act('hermes', 'connect', addr)
        assert agentlinks.HermesAgent().state() == 'yes'
        agentlinks.act('hermes', 'disconnect', addr)
        assert open(hy, encoding='utf-8').read().startswith('mcp_servers: {}\nother: 1')

        sn = agentlinks.snippets(addr)
        assert json.loads(sn['json'])['mcpServers']['skyforge']['args'] == args and sn['address'] == addr
        assert '[mcp_servers.skyforge]' in sn['toml'] and 'mcp_servers:' in sn['yaml']
    finally:
        for k, v in was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        home.BACKUPS = was_backups
        import shutil
        shutil.rmtree(root, True)


def test_rules_for_agents():
    """Edit > Coding agents > Rules…: what agents may do (look only / build / everything) is enforced on every tool call
    and the tool list, and the notes go to every agent with the instructions and skyforge_status (settings in a temp
    home only)."""
    import home
    import mcpserver
    root = tempfile.mkdtemp(prefix='sf-rules-')
    was = home.SETTINGS
    home.SETTINGS = os.path.join(root, 'skyforge_settings.json')
    try:
        assert mcpserver.settings()['mode'] == 'all' and mcpserver.rules_text() == ''
        assert mcpserver.refused('place_objects', {}) is None
        mcpserver.set_rules('look', 'Prefix editor IDs with BM_.')
        assert 'only look' in mcpserver.refused('place_objects', {})
        assert mcpserver.refused('search_records', {}) is None and mcpserver.refused('tell_user', {}) is None
        t = mcpserver.rules_text()
        assert 'Look only' in t and 'Prefix editor IDs with BM_.' in t
        got = mcpserver.handle(None, {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'}, None)
        names = {x['name'] for x in got['result']['tools']}
        assert 'search_records' in names and 'place_objects' not in names and 'delete_objects' not in names
        mcpserver.set_rules('build')
        assert mcpserver.refused('place_objects', {}) is None
        assert 'not delete' in mcpserver.refused('delete_objects', {'refs': ['Skyrim.esm:01A26F', '+000801']})
        assert mcpserver.refused('delete_objects', {'refs': ['+000801']}) is None
        assert mcpserver.refused('skyforge_api', {'method': 'POST', 'route': '/api/changes/drop'})
        assert mcpserver.refused('skyforge_api', {'method': 'POST', 'route': '/api/companion'}) is None
        got = mcpserver.handle(None, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, None)
        assert 'place_objects' in {x['name'] for x in got['result']['tools']}
        try:
            mcpserver.set_rules('anything')
            assert False
        except ValueError:
            pass
        mcpserver.set_rules(notes='x' * 5000)
        assert len(mcpserver.settings()['notes']) == mcpserver.NOTES_MOST
        mcpserver.set_rules('all', '')
        assert mcpserver.rules_text() == '' and mcpserver.refused('delete_objects', {'refs': ['Skyrim.esm:01A26F']}) is None
    finally:
        home.SETTINGS = was
        import shutil
        shutil.rmtree(root, True)


if __name__ == '__main__':
    test_any_agent_connects_with_one_click()
    test_rules_for_agents()
    print('ok')

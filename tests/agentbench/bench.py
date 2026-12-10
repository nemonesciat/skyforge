"""Agent bench: a local model in OpenCode builds one task in a Skyforge test copy, headless, and what it did is
measured from Skyforge's own side (the owner, 9 Dec 2026: "instruct Qwen4 to create things in the practice mod; check
its work and audit goal vs behavior; improve the tools and context").

    py -3 tests/agentbench/bench.py <task id> [--skyforge http://127.0.0.1:8782] [--out E:/SkyforgeAgentBench]
    py -3 tests/agentbench/bench.py --list

Never the owner's own Skyforge: give the test copy's address (a Skyforge started with SKYFORGE_HOME of its own and
SKYFORGE_NO_GAME). OpenCode runs with a config of the run's own (OPENCODE_CONFIG): Skyforge's MCP entry points at the
test copy, every built-in tool (shell, files, web, sub-agents) is denied, so the model can only use Skyforge; the
user's own OpenCode settings are read but never changed. --standalone: no background service, no window.

Writes <out>/<time> <task>/: opencode.json, brief.md, events.jsonl (OpenCode's JSON events), log.json (Skyforge's
Agent activity log for the run), summary.json: minutes, calls, failures, lookups before the first change, changes
by kind, tokens when OpenCode gives them, and the model's last words. Each task's goal checks are in tasks.json
(audited by hand and by audit(): records, places or things that should exist afterwards)."""
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'app'))
import mcpserver  # noqa: E402  (the brief Set up OpenCode writes: the same words in a run)

MODEL = 'ollama/qwen4:35b-a3b'
CONTEXT = 65536
DENY = ['bash', 'edit', 'write', 'read', 'glob', 'grep', 'list', 'patch', 'webfetch', 'websearch', 'task',
        'todowrite', 'todoread', 'skill', 'question']
READ_ONLY = {t['name'] for t in mcpserver.TOOLS if (t.get('annotations') or {}).get('readOnlyHint')}


def api(base, path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data, {'Content-Type': 'application/json'} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def tasks():
    with open(os.path.join(HERE, 'tasks.json'), encoding='utf-8') as f:
        return json.load(f)


def run(task, base, out, minutes=25, model=MODEL):
    folder = prepare(task, base, out, model)
    log0 = json.load(open(os.path.join(folder, 'meta.json'), encoding='utf-8'))['log0']
    env = dict(os.environ, OPENCODE_CONFIG=os.path.join(folder, 'opencode.json'))
    t0 = time.time()
    cmd = ['opencode', 'run', '--standalone', '--format', 'json', '--auto', '--archived', '--thinking', '-m', model,
           '--title', 'bench ' + task['id'], task['prompt']]
    exe = cmd[0]
    if os.name == 'nt':
        exe = (subprocess.run(['where', 'opencode.cmd'], capture_output=True, text=True).stdout.split('\n')[0].strip()
               or 'opencode.cmd')
    with open(os.path.join(folder, 'events.jsonl'), 'w', encoding='utf-8') as ev:
        try:
            p = subprocess.Popen([exe] + cmd[1:], cwd=folder, env=env, stdout=ev, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            code = p.wait(timeout=minutes * 60)
        except subprocess.TimeoutExpired:
            # (the whole tree: killing only opencode.cmd left opencode.exe running for an hour, sending the model
            # its requests ahead of every later run: 9 Dec 2026)
            subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)
            code = 'timeout'
    secs = time.time() - t0
    log = api(base, '/api/agents?since=1000000000&log=%d' % log0).get('log') or []
    with open(os.path.join(folder, 'log.json'), 'w', encoding='utf-8') as f:
        json.dump(log, f, indent=1, ensure_ascii=False)
    summary = summarise(task, log, folder, secs, code)
    summary['checks'] = audit(task, base, log)
    with open(os.path.join(folder, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=1, ensure_ascii=False)
    return folder, summary


def prepare(task, base, out, model=MODEL):
    """The run's folder and OpenCode config (Skyforge's entry -> the test copy, built-in tools denied, the model)."""
    st = api(base, '/api/mcp')
    if not st.get('on'):
        st = api(base, '/api/mcp', {'on': True})
    addr = st['address']
    if ':8781/' in addr and '--anywhere' not in sys.argv:
        raise SystemExit('That looks like the owner\'s own Skyforge (port 8781): give a test copy\'s address.')
    folder = os.path.join(out, time.strftime('%m%d-%H%M ') + task['id'])
    os.makedirs(folder, exist_ok=True)
    brief = os.path.join(folder, 'brief.md')
    with open(brief, 'w', encoding='utf-8') as f:
        f.write(mcpserver.OPENCODE_BRIEF)
    # (the main model only: with no model the window fell back to OpenCode's own cloud model (big-pickle), and two
    # runs were not the local model at all; pinning the hidden agents' models too had hidden the thinking picker,
    # 9 Dec 2026)
    cfg = {'$schema': 'https://opencode.ai/config.json', 'model': model, 'small_model': model,
           'mcp': {'skyforge': {'type': 'remote', 'url': addr, 'enabled': True}},
           'tools': {t: False for t in DENY}, 'instructions': [brief.replace(os.sep, '/')]}
    with open(os.path.join(folder, 'opencode.json'), 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=1)
    meta = {'task': task['id'], 'base': base, 'log0': api(base, '/api/agents?since=1000000000&log=0').get('log_v', 0),
            't0': time.time()}
    with open(os.path.join(folder, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f)
    return folder


def window(task, base, out, model=MODEL):
    """OpenCode's own interface in a window of its own, the task already sent, thinking shown as OpenCode shows it
    (the owner, 9 Dec 2026: "let me see it with thinking enabled in the opencode window"). collect() reads it after."""
    folder = prepare(task, base, out, model)
    cmd = os.path.join(folder, 'run.cmd')
    with open(cmd, 'w', encoding='utf-8') as f:
        f.write('@echo off\r\ntitle Skyforge practice: %s\r\nset "OPENCODE_CONFIG=%s"\r\n'
                'opencode --standalone --auto --prompt "%s"\r\n' % (
                    task['id'], os.path.join(folder, 'opencode.json'), task['prompt'].replace('"', "'")))
    subprocess.Popen(['cmd', '/c', 'start', '', 'cmd', '/k', cmd], cwd=folder)
    return folder


def collect(folder):
    """After a window run: Skyforge's log since it started, summarised and checked against the task."""
    with open(os.path.join(folder, 'meta.json'), encoding='utf-8') as f:
        meta = json.load(f)
    task = next(t for t in tasks() if t['id'] == meta['task'])
    log = api(meta['base'], '/api/agents?since=1000000000&log=%d' % meta['log0']).get('log') or []
    with open(os.path.join(folder, 'log.json'), 'w', encoding='utf-8') as f:
        json.dump(log, f, indent=1, ensure_ascii=False)
    s = summarise(task, log, folder, time.time() - meta['t0'], 'window')
    s['checks'] = audit(task, meta['base'], log)
    with open(os.path.join(folder, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(s, f, indent=1, ensure_ascii=False)
    return s


def summarise(task, log, folder, secs, code):
    calls = [e for e in log if e.get('state') != 'say']
    first = next((i for i, e in enumerate(calls) if e['tool'] not in READ_ONLY and e.get('state') == 'done'), None)
    fails = [{'tool': e['tool'], 'what': e.get('what'), 'why': e.get('text')} for e in calls if e.get('state') == 'failed']
    tokens, last = {}, ''
    try:
        with open(os.path.join(folder, 'events.jsonl'), encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                part = d.get('part') or {}
                if part.get('type') == 'text' and part.get('text'):
                    last = part['text']
                t = part.get('tokens') or (d.get('info') or {}).get('tokens')
                if isinstance(t, dict):
                    tokens = t
    except OSError:
        pass
    by = {}
    for e in calls:
        by[e['tool']] = by.get(e['tool'], 0) + 1
    return {'task': task['id'], 'minutes': round(secs / 60, 1), 'exit': code, 'calls': len(calls),
            'lookups_before_first_change': first if first is not None else len(calls),
            'made_a_change': first is not None, 'failures': fails, 'by_tool': by, 'tokens': tokens,
            'last_words': last[-1200:]}


def audit(task, base, log=()):
    """The task's goal checks against the test copy: [{check, ok, got}]."""
    out = []
    for c in task.get('checks') or []:
        try:
            if c['kind'] == 'tool':                # (a tool that does the job succeeded in this run)
                done = [e['tool'] for e in log if e.get('state') == 'done' and e['tool'] in c['tools']]
                out.append({'check': c['say'], 'ok': bool(done), 'got': done})
            elif c['kind'] == 'changes':
                ch = api(base, '/api/changes')
                rows = [r for g in ch.get('groups', ch if isinstance(ch, list) else []) for r in (g.get('rows') or [])] \
                    if isinstance(ch, dict) else []
                text = json.dumps(ch, ensure_ascii=False).lower()
                ok = all(w.lower() in text for w in c['words'])
                out.append({'check': c['say'], 'ok': ok, 'got': len(rows)})
            elif c['kind'] == 'find':
                got = api(base, '/api/find?' + urllib.parse.urlencode({'q': c['q'], 'types': c.get('type', '')}))
                mine = [r for r in got if str(r.get('key', '')).startswith('+') or 'Practice' in str(r.get('plugin'))]
                out.append({'check': c['say'], 'ok': len(mine) >= c.get('n', 1), 'got': [r.get('edid') for r in mine][:8]})
        except Exception as e:                  # (a check that can't run says why; the run still counts)
            out.append({'check': c.get('say'), 'ok': None, 'got': str(e)[:200]})
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--list' in args:
        for t in tasks():
            print(t['id'], '-', t['prompt'][:100])
        raise SystemExit(0)
    base = args[args.index('--skyforge') + 1] if '--skyforge' in args else 'http://127.0.0.1:8782'
    out = args[args.index('--out') + 1] if '--out' in args else 'E:/SkyforgeAgentBench'
    want = [a for a in args if not a.startswith('--') and a not in (base, out) and not a.startswith('ollama/')]
    if '--collect' in args:
        print(json.dumps(collect(args[args.index('--collect') + 1]), indent=1, ensure_ascii=False))
        raise SystemExit(0)
    for t in tasks():
        model = args[args.index('--model') + 1] if '--model' in args else MODEL
        if t['id'] in want and '--window' in args:
            print(window(t, base, out, model))
        elif t['id'] in want:
            folder, s = run(t, base, out, model=model)
            print(json.dumps(s, indent=1, ensure_ascii=False))
            print('->', folder)

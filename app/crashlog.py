"""Skyrim's crash logs read into plain words, and whether a run started by Play crashed (the owner, 7 Dec 2026, after a
night of Black Marsh crashes nobody could name: "I want to know why my mod crashes").

Crash Logger SSE (alandtse/CrashLoggerSSE, an SKSE plugin) writes My Games\\Skyrim Special Edition\\SKSE\\
crash-<date>-<time>.log when the game crashes. Its sections, read from its source (v1.27.0, src/Crash/CrashHandler.cpp):
the first lines (game and logger versions), 'Unhandled exception "<kind>" at 0x… <module>+<offset>', PROBABLE CALL
STACK, REGISTERS, STACK, GAME STATE, POSSIBLE RELEVANT OBJECTS ('\\t<where>: <what>'), CRASHED WHILE LOADING A MODEL /
RECENT MODEL REQUESTS ('\\t<ms> ms ago  <path>[  (in progress)]', newest first, 1.26+), MODEL PATHS FOR RESOURCE IDS
ON THIS THREAD'S STACK, MISSING MASTERS…, SYSTEM SPECS, MODULES, SKSE PLUGINS, PLUGINS. Older loggers have fewer.

Without a crash logger the game closes with no word (Skyrim's own handler; Windows records nothing): a run that ends
within a minute or so of starting is then said to be a likely crash, with how to get the logger.
"""
import glob
import os
import re

LOGGERS = ('CrashLogger.dll', 'Trainwreck.dll', 'NetScriptFramework.Runtime.dll', 'EngineFixes.dll')   # (the last
# writes no crash log of its own: only the first three name a cause; EngineFixes is left out of logger_present)
GET_LOGGER = 'https://github.com/alandtse/CrashLoggerSSE/releases'
SHORT_RUN = 75          # seconds: a game that closes this soon after starting was most likely not closed by hand

_SECTION = re.compile(r'^([A-Z][A-Z ]{3,}[A-Za-z0-9 ()\'/:.,-]*)$')     # ("… (this thread, newest first):")
_EXC = re.compile(r'Unhandled exception "([^"]+)" at 0x[0-9A-Fa-f]+ (\S+?)\+([0-9A-Fa-f]+)')
_PLUGIN = re.compile(r'([\w\'\-. &!+,()\[\]]+?\.(?:esp|esm|esl))\b', re.I)
_NIF = re.compile(r'([\w\\/ .\'\-()&!+,\[\]]+?\.nif)\b', re.I)
_FORM = re.compile(r'FormID:\s*0x([0-9A-Fa-f]{8})')
_EDID = re.compile(r'EditorID:\s*"([^"]*)"')
_NAME = re.compile(r'\bName:\s*"([^"]*)"')


def log_dirs(data_dir=None):
    """Where crash logs are written: My Games' SKSE folder (as hostos finds it for this edition)."""
    import hostos
    out = []
    try:
        mg = hostos.my_games(data_dir)
        if mg:
            out.append(os.path.join(mg, 'SKSE'))
    except Exception:
        pass
    return [d for d in out if os.path.isdir(d)]


def logs_since(t, data_dir=None, dirs=None):
    """Crash logs written at or after time t (newest first)."""
    found = []
    for d in dirs if dirs is not None else log_dirs(data_dir):
        for p in glob.glob(os.path.join(d, 'crash-*.log')):
            try:
                m = os.path.getmtime(p)
            except OSError:
                continue
            if m >= t - 2:
                found.append((m, p))
    return [p for _m, p in sorted(found, reverse=True)]


def logger_present(plugin_dirs):
    """The crash logger's file name when one is in any of these SKSE\\Plugins folders (lowest first), else ''."""
    for d in plugin_dirs:
        for name in LOGGERS[:3]:
            if os.path.isfile(os.path.join(d, name)):
                return name
    return ''


def read(path):
    """The log in parts: {version, logger, exception, module, offset, address_violation, sections {TITLE: [lines]},
    loading (bool: the crash came while a model was loading), models [paths, newest first], stack_models [paths],
    objects [lines], plugins {name: times named among the objects}, nifs [paths named among the objects], forms
    [(form ID, editor ID)], missing_masters [lines]}."""
    with open(path, 'rb') as f:
        text = f.read().decode('utf-8', 'replace')
    lines = text.splitlines()
    out = {'path': path, 'version': lines[0].strip() if lines else '', 'logger': lines[1].strip() if len(lines) > 1 else '',
           'exception': '', 'module': '', 'offset': '', 'violation': '', 'sections': {}}
    cur = None
    for line in lines:
        s = line.rstrip()
        m = _EXC.search(s)
        if m and not out['exception']:
            out['exception'], out['module'], out['offset'] = m.group(1), m.group(2), m.group(3).upper()
            continue
        if s.startswith('Access Violation:') and not out['violation']:
            out['violation'] = s.split(':', 1)[1].strip()
        t = s.strip()
        if s and not s[0].isspace() and t.endswith(':') and _SECTION.match(t):
            cur = t[:-1]
            out['sections'].setdefault(cur, [])
            continue
        if s.startswith('MISSING MASTERS'):
            cur = 'MISSING MASTERS'
            out['sections'].setdefault(cur, []).append(t)
            continue
        if cur is not None and s:
            out['sections'][cur].append(t)
    sec = out['sections']
    out['loading'] = 'CRASHED WHILE LOADING A MODEL (this thread, newest first)' in sec
    reqs = sec.get('CRASHED WHILE LOADING A MODEL (this thread, newest first)') or \
        sec.get('RECENT MODEL REQUESTS (this thread, newest first)') or []
    out['models'] = []
    for r in reqs:
        m = re.match(r'([\d.]+) ms ago\s+(.+?)(\s+\(in progress\))?$', r)
        if m:
            out['models'].append({'ago_ms': float(m.group(1)), 'path': m.group(2).strip(), 'active': bool(m.group(3))})
    stack_models = sec.get("MODEL PATHS FOR RESOURCE IDS ON THIS THREAD'S STACK (innermost first)") or []
    out['stack_models'] = [re.sub(r'^\[RSP\+0x[0-9A-Fa-f]+\]\s*', '', x) for x in stack_models]
    objs = sec.get('POSSIBLE RELEVANT OBJECTS') or sec.get('STACK') or []
    out['objects'] = [o for o in objs if o and o != 'None found'][:128]
    plugins, nifs, forms = {}, [], []
    # (who an object is: its File: plugin (the record that won) counts most, a Modified by chain's first and last;
    # objects deeper down (its cell, its parent) count less: on 23 Nov 2025's mule crash the cell's 40 'Modified by'
    # plugins had outnumbered the mule's own two)
    raw_sec, cur2 = {}, None
    for line in lines:
        t = line.strip()
        if line and not line[0].isspace() and t.endswith(':') and _SECTION.match(t):
            cur2 = t[:-1]
            continue
        if cur2 in ('POSSIBLE RELEVANT OBJECTS', 'STACK', 'REGISTERS'):
            raw_sec.setdefault(cur2, []).append(line)
    for line in raw_sec.get('POSSIBLE RELEVANT OBJECTS') or (raw_sec.get('REGISTERS', []) + raw_sec.get('STACK', [])):
        depth = max(1, len(line) - len(line.lstrip('\t')) - 1)
        t = line.strip()
        w = 1.0 / (depth * depth)                   # (an object's cell or parent, a level down, counts a quarter)
        if t.startswith('File:'):                   # (the plugin whose version of the record won)
            got = [(p, 3 * w) for p in _PLUGIN.findall(t)[:1]]
        elif t.startswith('Modified by:'):          # (first = the plugin that made the record, last = the winner)
            chain = [p.strip() for p in t.split(':', 1)[1].split('->') if p.strip()]
            got = [(chain[0], 1.5 * w)] + ([(chain[-1], w)] if len(chain) > 1 else []) if chain else []
        else:
            got = [(p, w) for p in _PLUGIN.findall(t)]
        for p, wt in got:
            p = p.strip(' "\'')
            if p.lower().endswith(('.esp', '.esm', '.esl')):
                plugins[p] = plugins.get(p, 0) + wt
    for o in out['objects'] + out['sections'].get('REGISTERS', []):
        for n in _NIF.findall(o):
            n = n.strip(' "\'')
            if n not in nifs:
                nifs.append(n)
        fm, em = _FORM.search(o), _EDID.search(o)
        if fm:
            f = (fm.group(1).upper(), em.group(1) if em else '')
            if f not in forms:
                forms.append(f)
    out['plugins'], out['nifs'], out['forms'] = plugins, nifs, forms
    out['missing_masters'] = sec.get('MISSING MASTERS', [])
    return out


def _model_key(p):
    p = p.replace('/', '\\').strip().lower()
    i = p.find('meshes\\')
    return p[i + len('meshes\\'):] if i >= 0 else p


def summary(log, find_model=None, active=None):
    """Plain sentences for a read() log: {headline, said [sentences], suspect {kind, path|plugin|module}}.
    find_model(path) -> [(editor ID, plugin, placed count or None)] names the records using a mesh."""
    said, suspect = [], None
    head = 'Skyrim crashed'
    module = log.get('module') or ''
    if log.get('missing_masters'):
        head = 'Skyrim stopped loading: a plugin\'s master is missing'
        said += log['missing_masters'][:6]
        suspect = {'kind': 'masters'}
    first = (log.get('models') or [{}])[0] if log.get('models') else None
    culprit = None
    if log.get('loading') and first:
        culprit = first['path']
        head = 'Skyrim crashed while loading %s' % culprit
    elif first and first['ago_ms'] < 1500:
        culprit = first['path']
        head = 'Skyrim crashed just after loading %s' % culprit
    elif log.get('stack_models'):
        culprit = log['stack_models'][0]
        head = 'Skyrim crashed with %s in hand' % culprit
    if culprit:
        suspect = suspect or {'kind': 'model', 'path': culprit}
        uses = find_model(culprit) if find_model else []
        if uses:
            parts = []
            for edid, plugin, n in uses[:4]:
                parts.append('%s (%s%s)' % (edid or 'a record', plugin, ', placed %d time%s' % (n, '' if n == 1 else 's')
                                             if n else ''))
            said.append('That mesh is the model of %s.' % ', '.join(parts) + (' and more.' if len(uses) > 4 else ''))
            if active and any(p.lower() == active.lower() for _e, p, _n in uses):
                said.append('It\'s used by your own plugin, %s: look at that mesh first.' % active)
        others = [m['path'] for m in (log.get('models') or [])[1:4]]
        if others:
            said.append('Loaded just before it: %s.' % ', '.join(others))
    if module and module.lower() != 'skyrimse.exe':
        say = 'The crash was inside %s' % module
        if module.lower().endswith('.dll'):
            say += ', an SKSE plugin or a library, not in a plugin\'s records'
        said.insert(0, say + '.')
        suspect = suspect or {'kind': 'module', 'module': module}
    if log.get('exception'):
        said.append('Error: %s at %s+%s%s.' % (log['exception'], module or '?', log.get('offset') or '?',
                                                ' (it read memory at %s)' % log['violation'].replace('Tried to read memory at ', '')
                                                if log.get('violation') else ''))
    game = {'skyrim.esm', 'update.esm', 'dawnguard.esm', 'hearthfires.esm', 'dragonborn.esm', '_resourcepack.esl'}
    ranked = sorted(log.get('plugins', {}).items(),
                    key=lambda kv: (kv[0].lower() in game or kv[0].lower().startswith('cc'), -kv[1]))
    top = [kv for kv in ranked if not (kv[0].lower() in game or kv[0].lower().startswith('cc'))][:4] or ranked[:2]
    if top:
        mine = [p for p, _n in top if active and p.lower() == active.lower()]
        said.append('Plugins named near the crash: %s%s.' % (', '.join(p for p, _n in top),
                                                             ' (yours among them)' if mine else ''))
        if not suspect:
            suspect = {'kind': 'plugin', 'plugin': top[0][0]}
    if log.get('nifs') and not culprit:
        said.append('Meshes named near the crash: %s.' % ', '.join(log['nifs'][:3]))
        suspect = suspect or {'kind': 'model', 'path': log['nifs'][0]}
    if not said:
        said.append('The log names no plugin or mesh: open it (Open the log) and look at PROBABLE CALL STACK.')
    return {'headline': head, 'said': said, 'suspect': suspect}


def run_verdict(seconds, logs, logger):
    """What a finished run was: 'crash' (a log written), 'likely' (no log, no logger, closed within SHORT_RUN), or
    'closed'."""
    if logs:
        return 'crash'
    if not logger and seconds is not None and seconds < SHORT_RUN:
        return 'likely'
    return 'closed'

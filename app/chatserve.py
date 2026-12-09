"""Agent chat: a model on the user's own PC (Ollama) works in Skyforge from a panel of its own (Tools > Agent chat),
with no outside program (the owner, 8 Dec 2026: OpenCode spent 47k of a 128k context searching the disk before it
did anything).

The loop runs here, in a thread: the user's words go to Ollama's /api/chat with a short brief and a few tools; each
tool call runs through mcpserver.handle, as a coding agent's would (the same checks and refusals, one Undo a change
marked with the model's name, never Save or Play). Context kept lean: the brief names the plugin and the place open
in the window; a core set of tools, other groups added by the user's words or by the model asking (more_tools);
answers cut to CHAT_MOST characters; the model's thinking never sent back.

GET  /api/chat?since=v       events since version v {v, busy, events, ctx, settings}
GET  /api/chat/models        the models Ollama has, and the loaded one's context length
POST /api/chat/send {text, place}   one request (refused while one runs)
POST /api/chat/stop | /api/chat/new | /api/chat/settings {address, model, ctx, think, groups}
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import mcpserver

S = None
CHAT_MOST = 8000            # (characters a tool answer may take: about 2,000 tokens)
MAX_ROUNDS = 40             # (tool rounds a request may take before it stops and says so)
DEFAULTS = {'address': '', 'model': '', 'ctx': 0, 'think': 'off', 'groups': []}
THINK = ('off', 'on', 'low', 'medium', 'high')

CORE = ['skyforge_status', 'find_places', 'open_place', 'look_around', 'search_records', 'get_record',
        'place_objects', 'move_objects', 'delete_objects', 'show_user', 'list_changes', 'undo_last_change',
        'ask_user_to_save']
GROUPS = {
    'records': (['new_record', 'edit_record'],
                r'\b(records?|new (weapon|armou?r|item|npc|spell)|edit|change (its|the) (name|value|damage)|editor id|weapon|armou?r|potion|spell|enchant|npc|character|person|people)\b'),
    'building': (['new_interior', 'build_house', 'build_dungeon', 'furnish_room', 'dress_thing', 'link_doors',
                  'build_outside', 'door_outside', 'generate_navmesh', 'find_holes', 'plan_picture', 'check_placed'],
                 r'\b(interior|room|house|home|dungeon|cave|tomb|ruin|fort|furnish|dress|door|navmesh|building|inn|shop)\b'),
    'outside': (['ground_at', 'flatten_ground', 'ramp_ground', 'shape_path', 'lay_road', 'place_map_marker',
                 'copy_layout', 'plan_picture', 'check_placed', 'generate_navmesh', 'navmesh_world',
                 'world_checklist', 'dress_world', 'new_world_from_heightmap'],
                r'\b(outside|outdoors?|exterior|ground|land|terrain|hill|road|path|ramp|flatten|map marker|world|town|village|camp)\b'),
    'quests': (['quest_flow', 'set_quest_flow', 'person_dialogue', 'add_dialogue', 'edit_dialogue_line', 'voice_line'],
               r'\b(quests?|dialogue|says?|line|talk|journal|objective|voice|greeting|companion|follower)\b'),
    'scripts': (['list_scripts', 'read_script', 'write_script', 'get_attached_scripts', 'set_attached_scripts',
                 'thing_properties', 'set_thing_properties'],
                r'\b(scripts?|papyrus|propert(y|ies)|owner|lock(ed)?|enable parent|activate)\b'),
    'assets': (['import_model', 'make_model', 'vary_model', 'import_texture', 'game_texture', 'import_sound'],
               r'\b(models?|mesh|nif|textures?|sound|import|\.png|\.dds|\.wav)\b'),
    'advanced': (['skyforge_api_routes', 'skyforge_api', 'check_plugin'],
                 r'\b(check (the|my) (plugin|mod)|route|api|water flow|perk|package|scene|merchant|cell propert)'),
}
DESC_MOST = 600             # (a tool's own description, cut at a sentence end past this)

BRIEF = """You work inside Skyforge, a Skyrim Special Edition plugin editor that works like the Creation Kit, on the \
plugin the user has open. You act only through the tools given; there is nothing to find on disk. Coordinates are game \
units: X east, Y north, Z up, a person about 128 tall, an exterior cell 4096 square; interiors have their own \
coordinates. Rotations in degrees (rz turns clockwise from above). Record keys look like 'Skyrim.esm:01A26F'; a new \
one starts with '+R' until the user saves. Chairs, beds and benches people use are FURN (STAT ones are scenery), \
chests that hold things CONT. place_objects always names its place; look_around shows floor heights for z. \
Each change is one step the user can undo; you never save or start the game: at the end, ask_user_to_save. \
If a tool fails twice, try another way or tell the user. Be brief: a line on what you'll do, do it, then a short \
summary. more_tools(group) adds a group of tools: %s."""

MORE_TOOL = {'type': 'function', 'function': {
    'name': 'more_tools', 'description': 'Add a group of tools for the next step.',
    'parameters': {'type': 'object', 'properties': {'group': {'type': 'string', 'enum': list(GROUPS)}},
                   'required': ['group']}}}

ST = {'lock': threading.Lock(), 'v': 0, 'events': [], 'n': 0, 'busy': False, 'stop': False, 'msgs': [],
      'groups': set(), 'session': None, 'ctx': {}, 'resp': None}


def bind(server):
    global S
    S = server


# ------------------------------------------------------------------ settings ('chat' in skyforge_settings.json)
def settings():
    got = (S._settings().get('chat') or {}) if S else {}
    return {k: got.get(k, v) for k, v in DEFAULTS.items()}


def settings_set(body):
    s = S._settings()
    c = settings()
    if 'address' in body:
        a = _norm(body['address']) if str(body['address'] or '').strip() else ''
        if a and not re.match(r'^https?://[\w.\-\[\]:]+$', a):
            raise ValueError('The address should look like http://127.0.0.1:11434.')
        c['address'] = a                        # ('' = found by itself)
        FOUND.clear()
    if 'model' in body:
        c['model'] = str(body['model'] or '')[:120]
    if 'ctx' in body:
        n = int(body['ctx'] or 0)
        c['ctx'] = 0 if n <= 0 else max(4096, min(1048576, n))
    if 'think' in body:
        if body['think'] not in THINK:
            raise ValueError('Thinking is one of: %s.' % ', '.join(THINK))
        c['think'] = body['think']
    if 'groups' in body:
        c['groups'] = [g for g in body['groups'] or [] if g in GROUPS]
    s['chat'] = c
    S.home.write_json(S.home.SETTINGS, s)
    return {'settings': c}


# ------------------------------------------------------------------ Ollama, found by itself
# (the owner, 8 Dec 2026: "make it easy to connect": no typing. Where Ollama listens: the address the user gave, else
# OLLAMA_HOST as Ollama itself reads it (host, host:port or a URL; 0.0.0.0 = this PC), else its own default.)
DEFAULT_ADDRESS = 'http://127.0.0.1:11434'
FOUND = {}
SUGGEST = 'qwen3:8b'            # (offered for download when Ollama has no model that can use tools)
PULL = {}


def _norm(a):
    a = str(a or '').strip().rstrip('/')
    if not a:
        return ''
    if not re.match(r'^https?://', a):
        a = 'http://' + a
    a = a.replace('://0.0.0.0', '://127.0.0.1')
    if not re.search(r':\d+$', a.split('://', 1)[1]):
        a += ':11434'
    return a


def candidates():
    st = settings()
    out = [st['address']] if st['address'] else []
    out += [_norm(os.environ.get('OLLAMA_HOST')), DEFAULT_ADDRESS]
    return [a for i, a in enumerate(out) if a and a not in out[:i]]


def address():
    """Where Ollama answers (asked once, then remembered until it stops answering), or None."""
    if FOUND.get('at'):
        return FOUND['at']
    for a in candidates():
        try:
            with urllib.request.urlopen(a + '/api/version', timeout=2) as r:
                FOUND['version'] = json.load(r).get('version')
            FOUND['at'] = a
            return a
        except (OSError, ValueError):
            continue
    return None


def _ollama(path, body=None, timeout=10):
    at = address()
    if not at:
        raise ValueError(NOT_RUNNING)
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(at + path, data, {'Content-Type': 'application/json'} if data else {})
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except OSError:
        FOUND.clear()                          # (it stopped: look again next time)
        raise ValueError(NOT_RUNNING)


NOT_RUNNING = "Ollama isn't running on this PC: install it from ollama.com (free) or start it, then try again."


def models(q=None):
    """What the chat needs to connect: Ollama found or not, its models, a sentence saying what to do next."""
    at = address()
    out = {'found': bool(at), 'address': at, 'version': FOUND.get('version'), 'models': [], 'settings': settings(),
           'pull': dict(PULL), 'suggest': SUGGEST, 'tried': candidates()}
    if not at:
        out['say'] = NOT_RUNNING
        return out
    try:
        with _ollama('/api/tags', timeout=5) as r:
            tags = json.load(r).get('models') or []
    except (OSError, ValueError) as e:
        out.update(found=False, say=NOT_RUNNING if isinstance(e, OSError) else str(e))
        return out
    loaded = {}
    try:
        with _ollama('/api/ps', timeout=5) as r:
            for m in json.load(r).get('models') or []:
                loaded[m['name']] = m.get('context_length')
    except (OSError, ValueError):
        pass
    for m in tags:
        caps = m.get('capabilities')
        out['models'].append({'name': m['name'], 'size': round((m.get('size') or 0) / 1e9, 1),
                              'tools': caps is None or 'tools' in caps, 'thinking': bool(caps and 'thinking' in caps),
                              'loaded_ctx': loaded.get(m['name'])})
    usable = [m['name'] for m in out['models'] if m['tools']]
    st = out['settings']
    if not usable:
        out['say'] = ('Ollama has no model that can use tools yet: download one here (%s is a good start).' % SUGGEST
                      if not out['models'] else 'None of Ollama\'s models can use tools: download one here (%s is a '
                      'good start).' % SUGGEST)
    elif st['model'] not in usable:
        # (one model, or one already loaded: chosen by itself and remembered; several: the user picks)
        pick = usable[0] if len(usable) == 1 else next((n for n in usable if n in loaded), None)
        if pick:
            out['settings'] = settings_set({'model': pick})['settings']
        else:
            out['say'] = 'Choose the model to use.'
    return out


def pull(body):
    """Download a model through Ollama itself (no terminal): a thread follows Ollama's progress into PULL."""
    name = str(body.get('model') or '').strip()
    if not re.match(r'^[\w.\-/]+(:[\w.\-]+)?$', name):
        raise ValueError('A model\'s name looks like qwen3:8b (see ollama.com/library).')
    if PULL.get('state') == 'running':
        raise ValueError('A model is downloading already: %s.' % PULL['model'])
    if not address():
        raise ValueError(NOT_RUNNING)
    PULL.clear()
    PULL.update(model=name, state='running', done=0, total=0, status='Starting')

    def run():
        try:
            with _ollama('/api/pull', {'model': name, 'stream': True}, timeout=3600) as r:
                for line in r:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if d.get('error'):
                        raise ValueError(d['error'])
                    PULL.update(status=d.get('status') or '', total=d.get('total') or PULL['total'],
                                done=d.get('completed') or PULL['done'])
            PULL.update(state='done', status='Downloaded')
            settings_set({'model': name})
        except urllib.error.HTTPError as e:
            PULL.update(state='failed', error=_pull_why(_http_why(e), name))
        except (OSError, ValueError) as e:
            PULL.update(state='failed', error=_pull_why(str(e), name))
    threading.Thread(target=run, daemon=True, name='ollama pull').start()
    return {'pull': dict(PULL)}


def _http_why(e):
    try:
        return json.load(e).get('error') or str(e)
    except Exception:
        return str(e)


def _pull_why(why, name):
    if 'not exist' in why or 'not found' in why or 'manifest' in why:
        return 'Ollama has no model called %s: check the name on ollama.com/library.' % name
    if 'space' in why:
        return 'Not enough free disk space for %s.' % name
    return 'The download stopped: %s' % why


# ------------------------------------------------------------------ tools offered
def _cut(text, most=DESC_MOST):
    if len(text) <= most:
        return text
    end = text.rfind('. ', 0, most)
    return text[:end + 1] if end > most // 3 else text[:most] + '…'


def _tool_def(t):
    return {'type': 'function', 'function': {'name': t['name'], 'description': _cut(t['description']),
                                             'parameters': t.get('inputSchema') or {'type': 'object', 'properties': {}}}}


def pick_groups(text):
    low = (text or '').lower()
    return {g for g, (_, rx) in GROUPS.items() if re.search(rx, low)}


def tools_for(groups):
    names = list(CORE)
    for g in GROUPS:
        if g in groups:
            names += [n for n in GROUPS[g][0] if n not in names]
    by = {t['name']: t for t in mcpserver.TOOLS}
    return [_tool_def(by[n]) for n in names if n in by] + [MORE_TOOL]


# ------------------------------------------------------------------ events the page reads
def _event(kind, **kw):
    with ST['lock']:
        ST['v'] += 1
        ST['n'] += 1
        e = dict(kw, kind=kind, n=ST['n'], v=ST['v'], t=time.time())
        ST['events'] = (ST['events'] + [e])[-400:]
        return e


def _update(e, **kw):
    with ST['lock']:
        ST['v'] += 1
        e.update(kw, v=ST['v'])


def state(q=None):
    since = int((q or {}).get('since') or 0)
    with ST['lock']:
        return {'v': ST['v'], 'busy': ST['busy'], 'events': [dict(e) for e in ST['events'] if e['v'] > since],
                'ctx': dict(ST['ctx']), 'groups': sorted(ST['groups']), 'settings': settings(),
                'all_groups': list(GROUPS)}


# ------------------------------------------------------------------ one request
def send(body):
    text = str(body.get('text') or '').strip()
    if not text:
        raise ValueError('Type what the model should do.')
    st = settings()
    if not st['model']:
        raise ValueError('Choose a model first (the chat\'s settings).')
    with ST['lock']:
        if ST['busy']:
            raise ValueError('The model is still working: wait, or Stop it.')
        ST['busy'], ST['stop'] = True, False
    try:
        if ST['session'] is None:
            name = re.sub(r'[^\w .()-]', ' ', st['model']).strip()[:40] or 'local model'
            _, ST['session'] = mcpserver.handle(S, {'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {
                'clientInfo': {'name': name}}}, None)
        agent = mcpserver.STATE['sessions'][ST['session']]['agent']
        place = body.get('place')
        if place:
            agent.cell = place
        ST['groups'] |= set(st['groups']) | pick_groups(text)
        if not ST['msgs']:
            ST['msgs'].append({'role': 'system', 'content': BRIEF % ', '.join(GROUPS)})
        ST['msgs'].append({'role': 'user', 'content': text + _where(body)})
        _event('user', text=text)
    except Exception:
        ST['busy'] = False
        raise
    threading.Thread(target=_run, args=(st,), daemon=True, name='agent chat').start()
    return {'started': True}


def _where(body):
    """What the model would otherwise spend calls finding out: the plugin, and the place open in the window."""
    bits = []
    try:
        s = S.state()
        plug = s.get('active') or s.get('new_name')
        bits.append('plugin %s%s' % (plug, ' (new, not saved yet)' if s.get('new_name') else '') if plug else
                    'no plugin open yet')
    except Exception:
        pass
    if body.get('place'):
        bits.append('open in the window: %s%s' % (body.get('placeName') or '', ' (%s)' % body['place']))
    return ('\n[Skyforge: %s]' % '; '.join(bits)) if bits else ''


def stop(body=None):
    ST['stop'] = True
    r = ST.get('resp')
    if r is not None:
        try:
            r.close()
        except Exception:
            pass
    return {'stopping': ST['busy']}


def new(body=None):
    if ST['busy']:
        raise ValueError('Stop the model first.')
    with ST['lock']:
        ST.update(msgs=[], events=[], groups=set(), ctx={}, session=None)
        ST['v'] += 1
    return {'v': ST['v']}


def _run(st):
    try:
        for _ in range(MAX_ROUNDS):
            if ST['stop']:
                _event('note', text='Stopped.')
                return
            msg = _ask(st)
            if msg is None:
                return
            calls = msg.get('tool_calls') or []
            ST['msgs'].append({k: v for k, v in msg.items() if k in ('role', 'content', 'tool_calls')})
            if not calls:
                return
            for c in calls:
                if ST['stop']:
                    break
                f = c.get('function') or {}
                name, args = f.get('name') or '', f.get('arguments') or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                ST['msgs'].append({'role': 'tool', 'tool_name': name, 'content': _call(name, args)})
        _event('note', text='Stopped after %d steps: say "go on" to let it carry on.' % MAX_ROUNDS)
    except Exception as e:                      # (the loop never dies silently: the page says what happened)
        _event('error', text=str(e) or e.__class__.__name__)
    finally:
        ST['resp'] = None
        with ST['lock']:
            ST['busy'] = False
            ST['v'] += 1


def _ask(st):
    """One /api/chat request, streamed into a 'model' event; the assistant message, or None when stopped."""
    body = {'model': st['model'], 'messages': ST['msgs'], 'tools': tools_for(ST['groups']), 'stream': True}
    body['think'] = False if st['think'] == 'off' else True if st['think'] == 'on' else st['think']
    if st['ctx']:
        body['options'] = {'num_ctx': st['ctx']}
    ev = _event('model', text='', thinking='', state='running')
    t0 = time.time()
    try:
        r = _ollama('/api/chat', body, timeout=600)
    except urllib.error.HTTPError as e:
        why = _http_why(e)
        if 'think' in why and 'think' in body:         # (a model that can't think: asked again without)
            body.pop('think')
            r = _ollama('/api/chat', body, timeout=600)
        elif 'not found' in why:
            raise ValueError('Ollama has no model called %s now: choose another in the chat\'s settings.' % st['model'])
        else:
            raise ValueError('Ollama refused: %s' % why)
    except OSError:
        raise ValueError(NOT_RUNNING)
    ST['resp'] = r
    text, think, calls, done = [], [], [], {}
    try:
        for line in r:
            if ST['stop']:
                break
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get('error'):
                raise ValueError('Ollama: %s' % d['error'])
            m = d.get('message') or {}
            if m.get('content'):
                text.append(m['content'])
            if m.get('thinking'):
                think.append(m['thinking'])
            if m.get('tool_calls'):
                calls += m['tool_calls']
            if m.get('content') or m.get('thinking'):
                _update(ev, text=''.join(text), thinking=_tail(''.join(think)))
            if d.get('done'):
                done = d
                break
    except OSError:
        if not ST['stop']:
            raise ValueError('Ollama stopped answering in the middle of a reply: is it still running?')
    finally:
        try:
            r.close()
        except Exception:
            pass
    if ST['stop']:
        _update(ev, state='stopped', text=''.join(text), secs=round(time.time() - t0, 1))
        _event('note', text='Stopped.')
        return None
    used = (done.get('prompt_eval_count') or 0) + (done.get('eval_count') or 0)
    ctx = {'used': used, 'prompt': done.get('prompt_eval_count'), 'out': done.get('eval_count'),
           'cached': done.get('prompt_eval_cached_count'),
           'tools': len(body['tools']), 'limit': st['ctx'] or None}
    ST['ctx'] = ctx
    _update(ev, state='done', text=''.join(text).strip(), thinking=_tail(''.join(think)),
            secs=round(time.time() - t0, 1), ctx=ctx, calls=len(calls))
    return {'role': 'assistant', 'content': ''.join(text), 'tool_calls': calls}


def _tail(s, n=600):
    return s if len(s) <= n else '…' + s[-n:]


def _call(name, args):
    """A tool call through mcpserver.handle (as a coding agent's), its answer made small for the model."""
    ev = _event('tool', tool=name, title=mcpserver._title(name), what=mcpserver._what(name, args), state='running')
    t0 = time.time()
    if name == 'more_tools':
        g = args.get('group')
        if g not in GROUPS:
            text, ok = 'No such group. Groups: %s.' % ', '.join(GROUPS), False
        else:
            ST['groups'].add(g)
            text, ok = 'Added: %s.' % ', '.join(GROUPS[g][0]), True
    elif name not in mcpserver.TOOL_NAMES:
        text, ok = 'There is no tool called %s.' % name, False
    else:
        ans = mcpserver.handle(S, {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                                   'params': {'name': name, 'arguments': args}}, ST['session'])
        res = ans.get('result') or {}
        ok = not res.get('isError') and 'error' not in ans
        parts = res.get('content') or []
        text = (ans.get('error') or {}).get('message') or ''.join(p.get('text', '') for p in parts if p.get('type') == 'text')
        if any(p.get('type') == 'image' for p in parts):
            text += '\n(A picture was made; it is not shown to you.)'
        text = compact(text, name)
    _update(ev, state='done' if ok else 'failed', secs=round(time.time() - t0, 1), text=_tail(text, 300),
            size=len(text))
    return text


def compact(text, tool):
    """A tool's answer without the indentation, cut to CHAT_MOST characters as mcpserver.bounded cuts."""
    try:
        out = json.loads(text)
    except ValueError:
        return text if len(text) <= CHAT_MOST else text[:CHAT_MOST] + '… (cut)'
    out = mcpserver.bounded(out, tool, CHAT_MOST)
    s = json.dumps(out, ensure_ascii=False, separators=(',', ':'), default=str)
    return s if len(s) <= CHAT_MOST * 1.5 else s[:int(CHAT_MOST * 1.5)] + '… (cut)'


GET = {'/api/chat': state, '/api/chat/models': models}
POST = {'/api/chat/pull': pull, '/api/chat/send': send, '/api/chat/stop': stop, '/api/chat/new': new, '/api/chat/settings': settings_set}

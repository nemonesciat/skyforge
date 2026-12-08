"""Blocks on things (blocks.py): reading a thing's blocks back, and making them the plainest way the game would
(docs/visual-scripts.md, the owner's three layers, 7 Dec 2026):
1. a link, no script (Activate Parent: "when this is used, use that");
2. the game's own ready-made script with its properties set (a vetted few, read in full in the game's sources);
3. Skyforge's blocks: the shipped SkyforgeBlocks<Kind>1 (no Creation Kit), or Papyrus compiled when chosen.
Each change is one Undo. Part of the server (server.py binds it at start)."""
import copy
import json

import blocks
import scripts

S = None


def bind(server):
    global S
    S = server


# ---------- where blocks can go ----------
ACTOR_BASES = ('NPC_',)


def _host(key):
    """(host, how, why): host is blocks' kind ('ref', 'actor', 'alias', 'effect') or None with why; how is 'placed',
    'record' or 'alias'."""
    if '#' in key:
        qk, _a = key.split('#', 1)
        if S._rec_type(qk) != 'QUST':
            return None, None, 'That isn\'t a quest\'s alias.'
        return 'alias', 'alias', ''
    rt = S._ref_type(key)
    if rt:
        return ('actor' if rt == 'ACHR' else 'ref'), 'placed', ''
    t = S._rec_type(key)
    if t is None:
        return None, None, 'Nothing by that key.'
    if t == 'INFO':
        return None, None, ('A dialogue response\'s script runs as its line starts or ends: write it in the Record '
                            'panel\'s Papyrus card (When the line starts / When the line ends). Blocks go on placed '
                            'things, on records such as doors, activators, containers and people, and on quest aliases.')
    if t not in S.SCRIPTABLE:
        return None, None, ('%s records don\'t take scripts. Blocks go on placed things, on records such as doors, '
                            'activators, containers and people, and on quest aliases.' % t)
    return ('actor' if t in ACTOR_BASES else 'effect' if t == 'MGEF' else 'ref'), 'record', ''


def _alias_entry(shape, qk, aid):
    q = shape.setdefault('quest', {'extra': 2, 'file': '', 'fragments': [], 'aliases': []})
    for a in q['aliases']:
        o = a.get('alias')
        if isinstance(o, list) and len(o) > 2 and int(o[2]) == aid:
            return a
    a = {'alias': [qk, '', aid], 'version': 5, 'objfmt': 2, 'scripts': []}
    q['aliases'].append(a)
    return a


def _scripts_of(key):
    """The thing's scripts (a list to change in place) and a function that saves them as one Undo with any other
    placed things' changes: put(label, extra_states)."""
    host, how, why = _host(key)
    if host is None:
        raise ValueError(why)
    if how == 'alias':
        qk, a = key.split('#', 1)
        shape, _edid, _low = S._quest_shape(qk)
        shape = copy.deepcopy(shape)
        entry = _alias_entry(shape, qk, int(a))

        def put(label, extra=None):
            if extra:
                S.ED.apply(label + ' (links)', extra)
            return S.record_edit({'key': qk, 'set': {'VMAD': shape}, 'label': label})
        return entry['scripts'], put
    got = S.vmad_get(key)
    if not got['editable']:
        raise ValueError(got.get('why') or 'Its scripts can\'t be changed here.')
    v = copy.deepcopy(got['vmad'])

    def put(label, extra=None):
        for k in _placed_keys(v):
            raise ValueError('A thing placed since the last Save has no form ID yet: Save, then point blocks at it.')
        if how == 'record':
            out = S.record_edit({'key': key, 'set': {'VMAD': v}, 'label': label})
            if extra:
                S.ED.apply(label + ' (links)', extra)
            return out
        st = S.new_entry(key) if key.startswith('+') else S._ref_state(key)
        changes = dict(extra or {})
        changes[key] = dict(changes.get(key) or st, vmad=v)
        S.ED.apply(label, changes)
        return {'edits': S.ED.summary()}
    return v['scripts'], put


def _placed_keys(v):
    import vmad
    return [k for k in vmad.keys_in(v) if k.startswith('+') and not k.startswith('+R')]


# ---------- layer 2: the game's own ready-made scripts (read in full in Scripts.zip, 7 Dec 2026) ----------
def _obj(v):
    return (v[0] if isinstance(v, (list, tuple)) else v) or ''


def _p(name, t, value):
    return {'name': name, 'type': t, 'status': 1, 'value': [value, '', -1] if t == 1 else value}


def _stage_tail(do):
    """[stage Q s] or [If stage done Q p: [stage Q s]] with one quest -> (Q, s, p or -1); else None."""
    if len(do) != 1:
        return None
    b = do[0]
    if b.get('op') == 'stage' and b.get('quest'):
        return b['quest'], int(b.get('stage') or 0), -1
    if b.get('op') == 'if' and not b.get('else') and not b.get('any') and len(b.get('checks') or []) == 1:
        c = b['checks'][0]
        inner = b.get('do') or []
        if c.get('k') == 'stagedone' and not c.get('not') and len(inner) == 1 and inner[0].get('op') == 'stage' \
                and inner[0].get('quest') == c.get('quest') and c.get('quest'):
            return c['quest'], int(inner[0].get('stage') or 0), int(c.get('stage') or 0)
    return None


def _stage_blocks(q, s, p):
    st = {'op': 'stage', 'quest': q, 'stage': s}
    return [st] if p < 0 else [{'op': 'if', 'checks': [{'k': 'stagedone', 'quest': q, 'stage': p}], 'do': [st]}]


def _one(stack):
    evs = (stack or {}).get('events') or []
    return evs[0] if len(evs) == 1 else None


def _t_trig_match(stack, host):
    ev = _one(stack)
    if host != 'ref' or not ev or ev.get('when') != 'walkin' or (ev.get('who') or {}).get('k') != 'player':
        return None
    often = ev.get('often') or {}
    if often.get('k', 'every') not in ('once', 'every') or often.get('after', '') not in ('', 'off') or often.get('single'):
        return None
    t = _stage_tail(ev.get('do') or [])
    if not t:
        return None
    q, s, p = t
    return [_p('myQuest', 1, q), _p('stage', 3, s), _p('doOnce', 5, often.get('k') == 'once'),
            _p('prereqStageOPT', 3, p), _p('disableWhenDone', 5, often.get('after') == 'off')]


def _t_trig_read(props):
    q = _obj(props.get('myQuest'))
    if not q:
        return None
    once = props.get('doOnce', True)
    off = props.get('disableWhenDone', True)
    return {'v': 1, 'events': [{'when': 'walkin', 'who': {'k': 'player'},
                                'often': {'k': 'once' if once else 'every', 'after': 'off' if off else ''},
                                'do': _stage_blocks(q, int(props.get('stage') or 0), int(props.get('prereqStageOPT', -1)))}]}


def _t_toggle_match(stack, host):
    ev = _one(stack)
    if host != 'ref' or not ev or ev.get('when') != 'used' or (ev.get('who') or {}).get('k') != 'anyone':
        return None
    often = ev.get('often') or {}
    do = ev.get('do') or []
    if often.get('k', 'every') != 'every' or often.get('after') or often.get('single') or len(do) != 1:
        return None
    b = do[0]
    if b.get('op') != 'toggle' or (b.get('thing') or {}).get('t') != 'linked' or (b.get('thing') or {}).get('kw'):
        return None
    return [_p('fade', 5, bool(b.get('fade')))]


def _t_toggle_read(props):
    return {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'anyone'}, 'often': {'k': 'every'},
                                'do': [{'op': 'toggle', 'thing': {'t': 'linked'}, 'fade': bool(props.get('fade'))}]}]}


def _t_marker_match(stack, host):
    ev = _one(stack)
    if host != 'ref' or not ev or ev.get('when') != 'read' or (ev.get('who') or {}).get('k', 'anyone') not in ('anyone', 'player'):
        return None
    often = ev.get('often') or {}
    do = ev.get('do') or []
    if often.get('k', 'every') != 'every' or often.get('after') or not 1 <= len(do) <= 5:
        return None
    if any(b.get('op') != 'mapmarker' or (b.get('marker') or {}).get('t') != 'ref' for b in do):
        return None
    travel = {bool(b.get('travel')) for b in do}
    if len(travel) != 1:
        return None
    out = [_p('MapMarker%d' % (i + 1), 1, b['marker']['k']) for i, b in enumerate(do)]
    return out + [_p('AllowFastTravel', 5, travel.pop())]


def _t_marker_read(props):
    do = [{'op': 'mapmarker', 'marker': {'t': 'ref', 'k': _obj(props.get('MapMarker%d' % i))},
           'travel': bool(props.get('AllowFastTravel'))} for i in range(1, 6) if _obj(props.get('MapMarker%d' % i))]
    return {'v': 1, 'events': [{'when': 'read', 'who': {'k': 'anyone'}, 'often': {'k': 'every'}, 'do': do}]} if do else None


def _t_actself_match(stack, host):
    ev = _one(stack)
    if host != 'ref' or not ev or ev.get('when') != 'walkin' or (ev.get('who') or {}).get('k') != 'player':
        return None
    often = ev.get('often') or {}
    do = ev.get('do') or []
    if often.get('k', 'every') not in ('once', 'every') or often.get('after', '') not in ('', 'off') or often.get('single'):
        return None
    if len(do) != 1 or do[0].get('op') != 'use' or (do[0].get('thing') or {}).get('t') != 'self':
        return None
    return [_p('doOnce', 5, often.get('k') == 'once'), _p('disableWhenDone', 5, often.get('after') == 'off'),
            _p('playerOnly', 5, True), _p('playerAndAlliesOnly', 5, False)]


def _t_actself_read(props):
    if props.get('playerAndAlliesOnly') or props.get('playerOnly') is False or props.get('minLevel'):
        return None                     # (allies / anyone / a level: not something these blocks say the same way)
    return {'v': 1, 'events': [{'when': 'walkin', 'who': {'k': 'player'},
                                'often': {'k': 'once' if props.get('doOnce', True) else 'every',
                                          'after': 'off' if props.get('disableWhenDone') else ''},
                                'do': [{'op': 'use', 'thing': {'t': 'self'}}]}]}


def _t_death_match(stack, host):
    ev = _one(stack)
    if host != 'alias' or not ev or ev.get('when') != 'death' or (ev.get('who') or {}).get('k', 'anyone') != 'anyone':
        return None
    often = ev.get('often') or {}
    if often.get('after') or often.get('single') or often.get('k', 'every') not in ('every', 'once'):
        return None
    t = _stage_tail(ev.get('do') or [])
    if not t:
        return None
    q, s, p = t
    return [_p('myQST', 1, q), _p('preReqStage', 3, p), _p('StageToSet', 3, s)]


def _t_death_read(props):
    q = _obj(props.get('myQST'))
    if not q:
        return None
    return {'v': 1, 'events': [{'when': 'death', 'who': {'k': 'anyone'}, 'often': {'k': 'once'},
                                'do': _stage_blocks(q, int(props.get('StageToSet') or 0), int(props.get('preReqStage', -1)))}]}


# (script name, what it is in plain words, match(stack, host) -> props or None, read(props) -> stack or None)
TEMPLATES = [
    ('defaultSetStageTrigSCRIPT', 'set a stage when the player walks in', _t_trig_match, _t_trig_read),
    ('defaultActivateToggleLinkedRef', 'toggle the linked thing when used', _t_toggle_match, _t_toggle_read),
    ('defaultAddMapMarkerOnCloseBookNotAlias', 'map markers when read', _t_marker_match, _t_marker_read),
    ('defaultActivateSelf', 'pass activation on when the player walks in', _t_actself_match, _t_actself_read),
    ('defaultSetStageOnDeathRefAlias', 'set a stage when this alias dies', _t_death_match, _t_death_read),
]
TEMPLATE_NAMES = {t[0].lower() for t in TEMPLATES}


def template_for(stack, host):
    """(script name, props) of the game's ready-made script that does exactly this stack, or None."""
    if not stack or [p for p in blocks.problems(stack, host) if not p.get('advice')]:
        return None
    for name, _what, match, _read in TEMPLATES:
        props = match(stack, host)
        if props is not None:
            return name, props
    return None


# ---------- layer 1: links ----------
def _link_targets(stack, host, how):
    """[(target key, delay, only)] when the stack is just "when used by anyone, use these placed things", else None."""
    ev = _one(stack)
    if how != 'placed' or host not in ('ref', 'actor') or not ev or ev.get('when') != 'used':
        return None
    often = ev.get('often') or {}
    if (ev.get('who') or {}).get('k') != 'anyone' or often.get('k', 'every') != 'every' or often.get('after') or often.get('single'):
        return None
    do = ev.get('do') or []
    if not do or any(b.get('op') != 'use' or (b.get('thing') or {}).get('t') != 'ref' or not b['thing'].get('k') for b in do):
        return None
    out = []
    for b in do:
        k = b['thing']['k']
        if not S._ref_type(k):
            return None
        out.append((k, float(b.get('delay') or 0), bool(b.get('only'))))
    return out


def _activate_of(k):
    st = S.ED.get(k)
    if st is not None and 'activate' in (st.get('props') or {}):
        return st['props']['activate']
    return None if k.startswith('+') else S._props_of(k).get('activate')


def _linked_from(key):
    """Placed things this one is the Activate Parent of (its cell's, edits laid over)."""
    out = []
    seen = set()
    for k, st in list(S.ED.refs.items()) + list(S.ED.new.items()):
        seen.add(k)
        a = _activate_of(k)
        if a and any(x.get('ref') == key for x in a.get('refs') or []) and not (st or {}).get('removed'):
            out.append(k)
    try:
        cell = S.GD.ref_cell.get(S.GD.from_key(key)) if not key.startswith('+') else None
    except (KeyError, ValueError):
        cell = None
    if cell:
        for r in S.GD.refs(cell):
            k = S.GD.key(r['ref'])
            if k in seen:
                continue
            a = _activate_of(k)
            if a and any(x.get('ref') == key for x in a.get('refs') or []):
                out.append(k)
    return out


def _links_stack(key):
    kids = _linked_from(key)
    if not kids:
        return None
    do = []
    for k in kids:
        a = _activate_of(k) or {}
        x = next((x for x in a.get('refs') or [] if x.get('ref') == key), {})
        do.append({'op': 'use', 'thing': {'t': 'ref', 'k': k}, 'delay': x.get('delay') or 0,
                   'only': bool(a.get('parent_only'))})
    return {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'anyone'}, 'often': {'k': 'every'}, 'do': do}]}


def _link_changes(key, want):
    """{placed key: state} making `want` [(target, delay, only)] the things this one is the Activate Parent of (links to
    others taken away)."""
    changes = {}
    wanted = {t: (d, o) for t, d, o in want}
    for k in set(_linked_from(key)) | set(wanted):
        a = copy.deepcopy(_activate_of(k) or {'parent_only': False, 'refs': []})
        refs = [x for x in a.get('refs') or [] if x.get('ref') != key]
        if k in wanted:
            d, o = wanted[k]
            refs.append({'ref': key, 'delay': d})
            a['parent_only'] = o
        st = S.new_entry(k) if k.startswith('+') else S._ref_state(k)
        props = dict(st.get('props') or {})
        props['activate'] = {'parent_only': bool(a.get('parent_only')), 'refs': refs} if refs else None
        changes[k] = dict(st, props=props)
    return changes


# ---------- reading ----------
def _ours(s):
    """This script entry is Blocks' own (either engine) or a game template Blocks manages."""
    n = s.get('name', '')
    if n in blocks.SHIPPED or n.lower() in TEMPLATE_NAMES:
        return True
    return any(p.get('name') == 'SkyforgeBlocks' for p in s.get('props') or [])


def _read(key):
    """(stack, layer, engine, game script) as the thing stands."""
    host, how, why = _host(key)
    sc, _put = _scripts_of(key)
    h, st = blocks.stack_of_vmad({'scripts': sc})
    if st is not None:
        eng = 'skyforge' if any(s['name'] in blocks.SHIPPED for s in sc) else 'papyrus'
        return st, 'blocks', eng, ''
    for s in sc:
        for name, _what, _m, read in TEMPLATES:
            if s.get('name', '').lower() == name.lower():
                props = {p['name']: p['value'] for p in s.get('props') or []}
                got = read(props)
                if got is not None:
                    return got, 'game', 'skyforge', name
    if how == 'placed':
        got = _links_stack(key)
        if got:
            return got, 'link', 'skyforge', ''
    return None, None, 'skyforge', ''


def _labels(stack):
    keys = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ('k', 'kw', 'x', 'quest', 'item', 'glob', 'loc', 'faction', 'kw', 'spell', 'effect', 'sound',
                         'msg', 'scene', 'form') and isinstance(v, str) and v:
                    keys.add(v)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(stack)
    out = {}
    for k in keys:
        try:
            out[k] = S._label(k)
        except Exception:
            out[k] = k
    # (a message box's buttons, '<message>#<n>': what each Choice card says)
    msgs = set()

    def menus(x):
        if isinstance(x, dict):
            if x.get('op') == 'menu' and isinstance(x.get('msg'), str) and x['msg']:
                msgs.add(x['msg'])
            for v in x.values():
                menus(v)
        elif isinstance(x, list):
            for v in x:
                menus(v)
    menus(stack)
    for m in msgs:
        for n, b in enumerate(_buttons(m)):
            out['%s#%d' % (m, n)] = b
    return out


def _menu_problems(stack):
    """A message box whose choices don't match its message's buttons (the game shows the record's buttons)."""
    out = []
    for i, ev in enumerate((stack or {}).get('events') or []):
        for b in blocks._walk(ev.get('do') or []):
            if b.get('op') == 'menu' and b.get('msg'):
                n, have = len(_buttons(b['msg'])), len(b.get('choices') or [])
                if n == 0:
                    out.append({'where': 'e%d' % i, 'text': 'That message has no buttons: tick Message box on it and '
                                'give it buttons, or use a Message block.'})
                elif n != have:
                    out.append({'where': 'e%d' % i, 'text': 'The message has %d buttons but the box has %d choices.' % (n, have)})
    return out


def _buttons(msg):
    """A message record's button texts, in order ([] when it has none or can't be read)."""
    try:
        plain = S.record_plain(msg)
    except Exception:
        return []
    for p in plain:
        if p.get('path') == 'ITXT' and isinstance(p.get('value'), list):
            return [str((b or {}).get('text') or '') if isinstance(b, dict) else str(b) for b in p['value']]
    return []


def _edid(k):
    try:
        return S._edid_of(k) if not S._ref_type(k) else (S._props_of(k).get('edid') if not k.startswith('+') else '') or ''
    except Exception:
        return ''


def _code(stack, host, key):
    name = blocks.script_name(S.ACTIVE or 'Plugin', _edid(key) or key.split(':')[-1].replace('#', 'A'))
    try:
        return blocks.papyrus(stack, host, name, lambda k: _edid(k) or '')[0]
    except Exception as e:
        return '; (can\'t be shown yet: %s)' % e


def _compiler():
    try:
        return bool(scripts.status().get('compiler'))
    except Exception:
        return False


def blocks_get(q):
    key = q['key'] if isinstance(q, dict) else q
    key = key[0] if isinstance(key, list) else key
    host, how, why = _host(key)
    out = {'key': key, 'host': host, 'why': why, 'label': '', 'stack': None, 'engine': 'skyforge', 'layer': None,
           'game_script': '', 'problems': [], 'code': '', 'compiler': _compiler(), 'labels': {}}
    try:
        out['label'] = S._label(key.split('#')[0])
        if '#' in key:
            qk, aid = key.split('#', 1)
            als = next((p['value'] for p in S.record_plain(qk) if p.get('kind') == 'aliases'), [])
            name = next((a.get('name') for a in als if str(a.get('id')) == aid), '')
            out['label'] += ' · alias %s' % (name or '#' + aid)
    except Exception:
        out['label'] = key
    if host is None:
        return out
    stack, layer, eng, gs = _read(key)
    out.update(stack=stack, layer=layer, engine=eng, game_script=gs)
    if stack:
        out['problems'] = blocks.problems(stack, host) + _menu_problems(stack)
        if layer == 'link':         # (it is a link already: no advice to make it one)
            out['problems'] = [p for p in out['problems'] if not (p.get('advice') and 'Activate Parent' in p['text'])]
        out['code'] = _code(stack, host, key)
        out['labels'] = _labels(stack)
    return out


def catalogue(_q=None):
    from scriptserve import PAPYRUS_TYPES
    types = {}
    for d in (blocks.CHECKS, blocks.OPS):
        for _c, _l, fields, _e in d.values():
            for _n, kind in fields:
                if kind.startswith('form:'):
                    t = kind[5:]
                    types[t] = list(PAPYRUS_TYPES.get(t.lower()) or ()) or None
    return {'events': [{'name': n, 'label': e[1], 'hosts': list(e[4]), 'who': bool(e[3]), 'trigger': e[5]}
                       for n, e in blocks.EVENTS.items()],
            'checks': [{'name': n, 'label': c[1], 'fields': c[2]} for n, c in blocks.CHECKS.items()],
            'ops': [dict({'name': n, 'label': o[1], 'fields': o[2]},
                         **({'link_fields': [['delay', 'float'], ['only', 'bool']]} if n == 'use' else {}))
                    for n, o in blocks.OPS.items()] +
                   [{'name': 'gold', 'label': 'gold', 'fields': [['n', 'int'], ['who', 'thing']]}],
            'who': [[k, blocks.WHO_LABEL[k]] for k in blocks.WHO], 'often': list(blocks.OFTEN), 'cmp': blocks.CMP,
            'types': types, 'templates': [[t[0], t[1]] for t in TEMPLATES]}


# ---------- writing ----------
def _new_scripts(key, host, how, stack, engine, sc):
    """(scripts after, link changes or None, layer) for this stack on this thing; sc is its scripts now."""
    keep = [s for s in sc if not _ours(s)]
    probs = [p for p in blocks.problems(stack, host) if not p.get('advice')]
    reusable = bool(stack.get('reusable'))
    links = None if probs or reusable else _link_targets(stack, host, how)
    if links:
        return keep, links, 'link'
    tpl = None if probs or reusable else template_for(stack, host)
    if tpl:
        return keep + [{'name': tpl[0], 'status': 0, 'props': tpl[1]}], None, 'game'
    if engine == 'papyrus' and not probs:
        return keep + [_papyrus_entry(key, host, stack)], None, 'blocks'
    if stack.get('events'):
        return keep + [blocks.vmad_script(stack, host)], None, 'blocks'
    return keep, None, None


def blocks_set(body):
    """{key, stack, engine}: the thing's blocks made the plainest way (a link, the game's script, or Skyforge's
    blocks), one Undo. A stack still being filled in is kept as Skyforge blocks until it's whole. A reusable stack's
    shared blocks go to every thing that has it (each keeps its own fills), in the same Undo where they're all placed
    things."""
    key, stack = body['key'], body.get('stack') or {'v': 1, 'events': []}
    engine = body.get('engine') or 'skyforge'
    host, how, why = _host(key)
    if host is None:
        raise ValueError(why)
    stack = dict(stack, v=blocks.VERSION)
    sc, put = _scripts_of(key)
    after, links, _layer = _new_scripts(key, host, how, stack, engine, sc)
    sc[:] = after
    extra = {}
    if how == 'placed' and (links or _linked_from(key)):
        extra = _link_changes(key, links or [])
    later = []
    name = (stack.get('reusable') or {}).get('name')
    if name and not body.get('alone'):
        for other in _with_reusable(name):
            if other == key:
                continue
            ost, _l, oeng, _g = _read(other)
            if blocks.shared(ost) == blocks.shared(stack):
                continue
            nst = blocks.with_shared(ost, blocks.shared(stack))
            ohost, ohow, _w = _host(other)
            if ohow == 'placed' and how == 'placed':
                osc = copy.deepcopy(S.vmad_get(other)['vmad'])
                osc['scripts'] = _new_scripts(other, ohost, ohow, nst, oeng, osc['scripts'])[0]
                st = S.new_entry(other) if other.startswith('+') else S._ref_state(other)
                extra[other] = dict(st, vmad=osc)
            else:
                later.append((other, nst, oeng))
    out = put(body.get('label') or 'Blocks', extra)
    for other, nst, oeng in later:
        blocks_set({'key': other, 'stack': nst, 'engine': oeng, 'alone': True, 'label': 'Blocks (shared)'})
    got = blocks_get({'key': key})
    got['edits'] = (out or {}).get('edits') or S.ED.summary()
    return got


def _with_reusable(name):
    return [t['key'] for t in blocks_list()['things'] if t.get('reusable') == name]


def reusable_make(body):
    """{key, name}: this thing's blocks made reusable: its placed things become blanks it fills (one Undo)."""
    key, name = body['key'], str(body.get('name') or '').strip()
    if not name:
        raise ValueError('A reusable stack needs a name.')
    if any(r['name'].lower() == name.lower() for r in reusables()['reusables']):
        raise ValueError('There is a reusable stack called %s already.' % name)
    st, _layer, eng, _g = _read(key)
    if not st:
        raise ValueError('There are no blocks here yet.')
    st = blocks.make_reusable(blocks.expand(st), name, lambda k: _edid(k) or '')
    return blocks_set({'key': key, 'stack': st, 'engine': eng, 'alone': True, 'label': 'Make reusable %s' % name})


def reusables(_q=None):
    """{reusables: [{name, blanks, things, stack}]}: the plugin's reusable stacks (shared blocks, no fills)."""
    out = {}
    for t in blocks_list()['things']:
        n = t.get('reusable')
        if not n:
            continue
        r = out.setdefault(n, {'name': n, 'things': [], 'blanks': [], 'stack': None})
        r['things'].append(t['key'])
        if r['stack'] is None:
            st = _read(t['key'])[0]
            r['stack'] = blocks.shared(st)
            r['blanks'] = st['reusable']['blanks']
            r['fills'] = st.get('fills') or {}
    return {'reusables': sorted(out.values(), key=lambda r: r['name'].lower())}


def reusable_attach(body):
    """{key, name}: a reusable stack put on this thing; its blanks start as the first thing's fills, to change."""
    key, name = body['key'], body.get('name')
    r = next((r for r in reusables()['reusables'] if r['name'] == name), None)
    if r is None:
        raise ValueError('No reusable stack called %s.' % name)
    st = dict(copy.deepcopy(r['stack']), fills=copy.deepcopy(r.get('fills') or {}))
    return blocks_set({'key': key, 'stack': st, 'alone': True, 'label': 'Reusable %s' % name})


ELSEWHERE = None     # (tests: {'folder', 'extra_imports', 'out_dir'}: the Papyrus engine's files go there, not into Data)


def _papyrus_entry(key, host, stack):
    """The stack as an ordinary script, saved into Source\\Scripts and compiled into Scripts as the CK does (old copies
    to backups/scripts first); refused with the compiler's errors, the plugin unchanged."""
    where = ELSEWHERE or {}
    imp = list(where.get('extra_imports') or ())
    folder = where.get('folder')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + imp)     # (before writing anything)
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    st = blocks.expand(stack) if not stack.get('reusable') else stack
    rname = (stack.get('reusable') or {}).get('name')
    name = blocks.script_name(S.ACTIVE or 'Plugin', rname or _edid(key) or key.split(':')[-1].replace('#', 'A'))
    text, props = blocks.papyrus(st, host, name, lambda k: _edid(k) or '')
    try:
        scripts.save(name, text, folder=folder)
        r = scripts.compile(name, extra_imports=([folder] if folder else []) + imp, out_dir=where.get('out_dir'))
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    if not r.get('ok'):
        raise ValueError('The Papyrus engine couldn\'t compile it: %s' % ('; '.join(
            '%s (line %s)' % (e.get('text'), e.get('line')) for e in (r.get('errors') or [])[:3]) or r.get('log', '')[-300:]))
    return blocks.papyrus_vmad(stack, host, name, props)


def blocks_remove(body):
    key = body['key']
    host, how, why = _host(key)
    if host is None:
        raise ValueError(why)
    sc, put = _scripts_of(key)
    sc[:] = [s for s in sc if not _ours(s)]
    extra = _link_changes(key, []) if how == 'placed' and _linked_from(key) else {}
    out = put('Blocks taken off', extra)
    got = blocks_get({'key': key})
    got['edits'] = (out or {}).get('edits') or S.ED.summary()
    return got


def blocks_list(_q=None):
    """Everything in the plugin with blocks (edits, and the active plugin's own things)."""
    out = []
    seen = set()

    def add(k):
        if k in seen:
            return
        seen.add(k)
        try:
            st, layer, _e, gs = _read(k)
        except Exception:
            return
        if st:
            out.append({'key': k, 'label': S._label(k.split('#')[0]), 'host': _host(k)[0], 'layer': layer,
                        'events': len(st.get('events') or []), 'where': gs,
                        'reusable': (st.get('reusable') or {}).get('name') or ''})
    for k, st in list(S.ED.refs.items()) + list(S.ED.new.items()):
        if isinstance(st, dict) and st.get('vmad') and not st.get('removed'):
            add(k)
    def aliases(qk, v):
        for a in ((v or {}).get('quest') or {}).get('aliases') or []:
            o = a.get('alias')
            if isinstance(o, list) and len(o) > 2 and any(_ours(s) for s in a.get('scripts') or []):
                add('%s#%d' % (qk, int(o[2])))
    for k, e in S.ED.records.items():
        if isinstance(e, dict) and e.get('VMAD') and k.startswith('%'):
            if e.get('_type') == 'QUST' or S._rec_type(k[1:]) == 'QUST':
                aliases(k[1:], e['VMAD'])
            else:
                add(k[1:])
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        ai = S.GD.names.index(S.ACTIVE.lower())
        p = S.GD.plugins[ai]
        for f, (i, rec) in list(S.GD.forms.items()):
            if i != ai or rec.tag not in ('REFR', 'ACHR', 'QUST') and rec.tag not in S.SCRIPTABLE:
                continue
            try:
                if b'VMAD' not in p.data(rec):
                    continue
            except Exception:
                continue
            k = S.GD.key(f)
            if rec.tag == 'QUST':
                if '%' + k not in S.ED.records:
                    try:
                        aliases(k, S._quest_shape(k)[0])
                    except Exception:
                        pass
                continue
            add(k)
    return {'things': out}


GET = {'/api/blocks': blocks_get, '/api/blocks/catalogue': catalogue, '/api/blocks/list': blocks_list,
       '/api/blocks/reusables': reusables}
POST = {'/api/blocks': blocks_set, '/api/blocks/remove': blocks_remove, '/api/blocks/reusable': reusable_make,
        '/api/blocks/attach': reusable_attach}

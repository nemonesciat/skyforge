"""The quest flow (docs/questflow.md; the owner, 1 Dec 2026: "ship them"): a quest said as steps, each a When (what
moves it on) and its Thens (what happens then), and the records Skyforge makes of it, the CK's own kinds:

- the quest (QUST): a stage a step (its journal entry; 'ends' = the log entry completes or fails the quest; the first
  step's When 'start' = a start-up stage), an objective for each Then 'objective' (shown when its step is reached,
  done when the next one is: as most of the game's quests do), a role (forced alias) for each placed thing a step
  points at; scripts: Skyforge's SkyforgeFlowQuest1 with every Then as data, the stage fragments Fragment_<k>, and
  on each role the game's own defaultsetStageAliasScript (TriggerType: use 0, kill 1, pick up 7, read 10; it fires
  only once the step before is done: prereqStageOPT). The flow itself rides along as the script's Flow text, so the
  plugin carries it (it opens again after Save, on any PC).
- Talk / Give: a top-level branch, its topic (what the player says) and the answer, in the quest, said only by that
  person while this step is next (GetIsID, GetStageDone the step before = 1, this one = 0; Give: the player has the
  item); SkyforgeFlowLine1 on the answer takes the item and sets this step's stage.

Every change of the flow rebuilds all of it as one Undo (records it no longer needs taken away, kept ones changed
in place). Records it made are found again by editor ID ('<quest>S<step id>…'), so step ids never change. Bound
like the other *serve modules: every server name is read as S.name."""
import copy
import json
import re

import flowscripts
import tes4

S = None

QUEST, LINE = flowscripts.QUEST, flowscripts.LINE
ALIAS_SCRIPT = 'defaultsetStageAliasScript'      # (the game's own, attached 319 times by Bethesda)
TRIGGER = {'use': 0, 'kill': 1, 'pickup': 7, 'read': 10}
WHEN = {'start': 'With the game', 'talk': 'Talk to', 'give': 'Give', 'pickup': 'Pick up', 'kill': 'Kill',
        'read': 'Read', 'use': 'Use'}
THEN = {'journal': 'Journal', 'objective': 'Objective', 'give': 'Give the player', 'take': 'Take from the player',
        'gold': 'Gold', 'enable': 'Make appear', 'disable': 'Make disappear', 'friendship': 'Friendship'}
GOLD = 'Skyrim.esm:00000F'
TYPES = {6: 'Miscellaneous', 8: 'Side quest', 7: 'Daedric'}
# condition functions (condfuncs.py: SkyrimSE.exe's table) and operators (0 ==, 1 !=, 2 >, 3 >=, 4 <, 5 <=)
GET_IS_ID, GET_STAGE_DONE, GET_ITEM_COUNT = 72, 59, 47
STAGE_STARTUP, LOG_DONE, LOG_FAILED = 0x02, 0x01, 0x02        # (measured: 904 start-up stages, 555 / 96 log entries)


def bind(server):
    global S
    S = server


# ---------- the flow ----------

def blank(title):
    """A new flow: one step, talk to someone."""
    return {'title': title, 'type': 8, 'next_id': 2,
            'steps': [{'id': 1, 'stage': 10, 'name': '', 'when': {'kind': 'talk'}, 'then': [], 'ends': ''}]}


def _key(v):
    return (v[0] if isinstance(v, (list, tuple)) else v) or ''


def hidden(flow):
    """Off the journal (a tester, 3 Dec 2026: in the CK an NPC's own lines must belong to a quest, even one the player
    never sees): no journal text, no objectives, quest type None, as the game's own dialogue quests are (measured
    over Skyrim.esm: 1,249 type-None quests have neither; DialogueGeneric, CreatureDialogueFox…)."""
    return flow.get('journal') is False


def _steps(flow):
    """The steps as they're built: off the journal, their journal and objective rows are left out (kept in the flow, so
    ticking it back brings them back)."""
    steps = flow.get('steps') or []
    if not hidden(flow):
        return steps
    return [dict(st, then=[t for t in st.get('then') or [] if t.get('kind') not in ('journal', 'objective')]) for st in steps]


def problems(flow):
    """What stops the flow from working: [{step, text}] (step: its id, or None for the quest)."""
    out = []
    steps = _steps(flow)
    if not (flow.get('title') or '').strip():
        out.append({'step': None, 'text': 'The quest has no name.'})
    if not steps:
        out.append({'step': None, 'text': 'The quest has no steps.'})
    if len(steps) > flowscripts.STEPS:
        out.append({'step': None, 'text': 'A quest holds at most %d steps.' % flowscripts.STEPS})
    if sum(len(_actions(s, i, steps)) for i, s in enumerate(steps)) > flowscripts.MAX_ACTIONS:
        out.append({'step': None, 'text': 'A quest holds at most %d things that happen.' % flowscripts.MAX_ACTIONS})
    seen = set()
    for i, s in enumerate(steps):
        w = s.get('when') or {}
        k = w.get('kind')
        need = NEEDS.get(k)
        if need is None:
            out.append({'step': s['id'], 'text': 'What moves the quest on here?'})
            continue
        if k == 'start' and i:
            out.append({'step': s['id'], 'text': '"With the game" can only start the quest (the first step).'})
        for f in need:
            if not (_key(w.get(f)) if f in ('who', 'item', 'thing') else (w.get(f) or '').strip()):
                out.append({'step': s['id'], 'text': {'who': 'Who?', 'item': 'Which item?', 'thing': 'Which thing?',
                                                      'player': 'What does the player say?', 'says': 'What do they answer?'}[f]})
        if k in ('talk', 'give') and w.get('choices'):
            ends = []
            for c in _walk(w['choices']):
                if not (c.get('player') or '').strip():
                    out.append({'step': s['id'], 'text': 'A choice has no words for the player.'})
                if not (c.get('says') or '').strip():
                    out.append({'step': s['id'], 'text': 'A choice has no answer.'})
                if not c.get('choices'):
                    ends.append(c.get('end') or 'next')
            if 'next' not in ends:
                out.append({'step': s['id'], 'text': 'No choice moves the quest on.'})
        if k in ('talk', 'give') and _is_placed(_key(w.get('who'))):
            out.append({'step': s['id'], 'text': 'Who: the character\'s record (NPC_), not a placed person: the line '
                                                  'is kept for whoever has that record.'})
        for f in ('thing',) + (('who',) if k == 'kill' else ()):
            if _placed_since_save(_key(w.get(f))):
                out.append({'step': s['id'], 'text': 'A thing placed since the last Save has no form ID yet: Save first.'})
        for t in s.get('then') or []:
            tk = t.get('kind')
            if tk not in THEN:
                out.append({'step': s['id'], 'text': 'Unknown: %s' % tk})
            elif tk in ('give', 'take') and not _key(t.get('item')):
                out.append({'step': s['id'], 'text': 'Which item?'})
            elif tk in ('enable', 'disable', 'friendship') and not _key(t.get('thing')):
                out.append({'step': s['id'], 'text': 'Which thing?' if tk != 'friendship' else 'Who?'})
            elif tk == 'objective' and not (t.get('text') or '').strip():
                out.append({'step': s['id'], 'text': 'The objective has no words.'})
            if _placed_since_save(_key(t.get('thing')) or _key(t.get('target'))):
                out.append({'step': s['id'], 'text': 'A thing placed since the last Save has no form ID yet: Save first.'})
        if s.get('stage') in seen:
            out.append({'step': s['id'], 'text': 'Two steps have stage %s.' % s.get('stage')})
        seen.add(s.get('stage'))
    if steps and not any(s.get('ends') for s in steps) and not hidden(flow):     # (a dialogue quest never ends)
        out.append({'step': steps[-1]['id'], 'text': 'Nothing ends the quest: say which step does.'})
    return out


NEEDS = {'talk': ('who', 'player', 'says'), 'give': ('item', 'who', 'player', 'says'), 'pickup': ('thing',),
         'kill': ('who',), 'read': ('thing',), 'use': ('thing',), 'start': ()}


END = {'next': 'Moves the quest on', 'back': 'Back to the choices', 'stop': 'Ends the talk'}
GOODBYE = 0x1                   # (INFO ENAM: the response ends the conversation)


def _walk(choices):
    """Every choice of a tree, depth first."""
    for c in choices or []:
        yield c
        yield from _walk(c.get('choices'))


def _number_choices(flow):
    """Each choice an id of its own, never reused (its records are found by it: '<quest>S<step>C<id>Topic')."""
    nxt = int(flow.get('next_cid') or 1)
    for s in flow.get('steps') or []:
        for c in _walk((s.get('when') or {}).get('choices')):
            if isinstance(c.get('id'), int):
                nxt = max(nxt, c['id'] + 1)
    for s in flow.get('steps') or []:
        for c in _walk((s.get('when') or {}).get('choices')):
            if not isinstance(c.get('id'), int):
                c['id'] = nxt
                nxt += 1
    flow['next_cid'] = nxt


def _ready(w):
    """Is a When filled in enough to be written (an unfinished one is left out until it is; Problems says so)?"""
    need = NEEDS.get((w or {}).get('kind'))
    if need is None:
        return False
    for f in need:
        v = _key(w.get(f)) if f in ('who', 'item', 'thing') else (w.get(f) or '').strip()
        if not v or (f in ('who', 'thing') and _placed_since_save(v)):
            return False
    return True


def _is_placed(k):
    """A placed thing's key (a reference of the load order or one placed since Save), not a record."""
    if not k or not isinstance(k, str):
        return False
    if k.startswith('+'):
        return not k.startswith(('+R', '+C'))
    try:
        f = S.GD.from_key(k)
    except (KeyError, ValueError):
        return False
    return f in S.GD.forms and S.GD.forms[f][1].tag in ('REFR', 'ACHR')


def _placed_since_save(k):
    return bool(k) and k.startswith('+') and not k.startswith('+R')


def _objectives(steps):
    """[(step position, objective index, then row)] in order: the indexes 10, 20, …"""
    out = []
    for i, s in enumerate(steps):
        for t in s.get('then') or []:
            if t.get('kind') == 'objective':
                out.append((i, 10 * (len(out) + 1), t))
    return out


def _actions(s, i, steps):
    """Step i's rows for the quest script: (kind, number, thing key)."""
    K = flowscripts.KINDS
    out = []
    objs = _objectives(steps)
    for (j, n, _t) in objs:
        if j == i - 1 or (j < i and s.get('ends')):
            out.append((K['objective_failed'] if s.get('ends') == 'failed' else K['objective_done'], n, ''))
    for (j, n, _t) in objs:
        if j == i:
            out.append((K['objective'], n, ''))
    for t in s.get('then') or []:
        tk = t.get('kind')
        n = int(t.get('count') or 1)
        thing = _key(t.get('thing'))
        if tk in ('enable', 'disable', 'friendship') and (not thing or _placed_since_save(thing)):
            continue
        if tk in ('give', 'take') and not _key(t.get('item')):
            continue
        if tk == 'give':
            out.append((K['give'], n, _key(t.get('item'))))
        elif tk == 'take':
            out.append((K['take'], n, _key(t.get('item'))))
        elif tk == 'gold':
            out.append((K['give'], n, GOLD))
        elif tk in ('enable', 'disable'):
            out.append((K[tk], 0, _key(t.get('thing'))))
        elif tk == 'friendship':
            out.append((K['friendship'], int(t.get('rank', 1)), _key(t.get('thing'))))
    return out


# ---------- the records it makes ----------

def _edid_base(flow):
    e = flow.get('edid') or re.sub(r'\W', '', flow.get('title') or '') or 'Quest'
    return e[:40] if e[0].isalpha() else 'Q' + e[:39]


def _find(edid, rtype):
    """A record of these edits or of the load order with this editor ID and type: its key, else None."""
    low = edid.lower()
    for k, e in S.ED.records.items():
        if '_from' in e and e.get('_type') == rtype and (e.get('EDID') or '').lower() == low:
            return k[1:]
    for f in S._edid_all().get(low, []):
        if f in S.GD.forms and S.GD.forms[f][1].tag == rtype:
            return S.GD.key(f)
    return None


def _info_of(topic):
    """The one response of a topic Skyforge made (these edits' or the plugin's)."""
    for k, e in S.ED.records.items():
        if e.get('_type') == 'INFO' and e.get('_topic') == topic:
            return k[1:]
    if not topic.startswith('+R'):
        got = list(S.GD.topic_infos.get(S.GD.from_key(topic), {}))
        if got:
            return S.GD.key(got[0])
    return None


def _entry(key, rtype, template, new_fields, fields):
    """What a made record becomes: a new one from its template, or (saved) its fields changed in place."""
    if key.startswith('+R'):
        e = {'_from': template, '_type': rtype}
        e.update(new_fields)
        e.update(fields)
        return e
    now = dict(S.ED.records.get('%' + key) or {})
    now.update(fields)
    return now


def _cond(fn, op, value, p1=None, p2=0, run=0):
    return {'fn': fn, 'op': op, 'value': float(value), 'run': run, 'p1': [p1, ''] if p1 else 0, 'p2': p2, 'ref': 0,
            'p3': -1, 'or': False, 'flags': 0}


def choice_conditions(choice):
    """Optional dialogue gates. Existing quests without a gate generate the same records."""
    result = []
    if choice.get('requiresItem'):
        result.append(_cond(GET_ITEM_COUNT, 3, 1, _key(choice['requiresItem']), run=1))
    flag = choice.get('requiresFlag')
    if flag:
        if not _key(flag.get('quest')) or not re.fullmatch(r'(?:::)?[A-Za-z_]\w*', flag.get('vm') or ''):
            raise ValueError('Choose a quest and a conditional Boolean variable.')
        result.append(dict(_cond(629, 0, int(bool(flag['value'])), _key(flag['quest'])), cis2=flag['vm']))
    return result


def build(qkey, flow):
    """{record key: entry or None}: everything the flow is, laid over what the edits hold now (one ED.apply)."""
    steps = _steps(flow)
    base = _edid_base(flow)
    qtpl = S._template('QUST', lambda f, i, rec: set(S.GD.plugins[i].fields(rec)) <= {'EDID', 'FULL', 'DNAM', 'NEXT', 'ANAM', 'ENAM'})
    dial_tpl = S._template('DIAL', lambda f, i, rec: S.GD.plugins[i].fields(rec).get('SNAM') == b'CUST'
                           and 'BNAM' in S.GD.plugins[i].fields(rec) and S.GD.plugins[i].fields(rec).get('DATA', b'xx')[1:2] == b'\0')
    br_tpl = S._template('DLBR', lambda f, i, rec: S.GD.plugins[i].fields(rec).get('DNAM') == b'\1\0\0\0')
    info_tpl = S._template('INFO', lambda f, i, rec: [t for t, _b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))][:6] ==
                           ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3'])
    changes = {}
    # (roles: a forced alias for each placed thing a step points at, in order)
    roles = []

    def role(k, name, quest_object=False):
        for r in roles:
            if r['what'] == k:
                return r['id']
        roles.append({'id': len(roles), 'what': k, 'name': name, 'flags': 0x4 if quest_object else 0, 'scripts': []})
        return roles[-1]['id']

    def rname(k):
        try:
            return re.sub(r'\W', '', S._rec_name(S._rfid(k)) if k.startswith('+R') else S.GD.name(S.GD.from_key(k)) or
                          S.GD.edid(S.GD.from_key(k)) or 'Thing')[:30] or 'Thing'
        except (KeyError, ValueError):
            return 'Thing'

    stages, frag_steps = [], []
    rows = []                                # (step position, kind, number, thing key)
    for i, s in enumerate(steps):
        w = s.get('when') or {}
        k = w.get('kind')
        prev = steps[i - 1]['stage'] if i else None
        flags = STAGE_STARTUP if k == 'start' else 0
        log = {'flags': LOG_DONE if s.get('ends') == 'done' else LOG_FAILED if s.get('ends') == 'failed' else 0,
               'text': next((t.get('text') or '' for t in s.get('then') or [] if t.get('kind') == 'journal'), ''),
               'conds': []}
        stages.append({'index': int(s['stage']), 'flags': flags, 'unk': 0, 'logs': [log]})
        acts = _actions(s, i, steps)
        for a in acts:
            rows.append((i,) + a)
        if acts:
            frag_steps.append(i)
        if k in TRIGGER and _ready(w):
            target = _key(w.get('thing') or w.get('who'))
            rid = role(target, rname(target), quest_object=k in ('pickup', 'read'))
            r = roles[rid]
            r['scripts'].append({'name': ALIAS_SCRIPT, 'status': 0, 'props': [
                {'name': 'stage', 'type': 3, 'status': 1, 'value': int(s['stage'])},
                {'name': 'prereqStageOPT', 'type': 3, 'status': 1, 'value': int(prev) if prev is not None else -1},
                {'name': 'TriggerType', 'type': 3, 'status': 1, 'value': TRIGGER[k]}]})
    objectives = []
    for (j, n, t) in _objectives(steps):
        tgt = _key(t.get('target'))
        if _placed_since_save(tgt):
            tgt = ''
        targets = [{'alias': role(tgt, rname(tgt)), 'flags': 0, 'conds': []}] if tgt else []
        objectives.append({'index': n, 'flags': 0, 'text': (t.get('text') or '').strip() or '…', 'targets': targets})
    # (a role's thing must be persistent for the game to fill it in a cell that isn't loaded: the CK makes it so too)
    for r in roles:
        k = r['what']
        if not k or k.startswith('+'):
            continue
        st = S._ref_state(k)
        props = dict(st.get('props') or {})
        was = props['persistent'] if 'persistent' in props else bool(S.GD.forms[S.GD.from_key(k)][1].flags & tes4.PERSISTENT)
        if not was:
            props['persistent'] = True
            changes[k] = dict(st, props=props)
    aliases = [{'id': r['id'], 'name': r['name'] or 'Thing', 'flags': r['flags'], 'fill': 'forced',
                'f': {'what': r['what']}, 'conds': [], 'keywords': [], 'items': [], 'spells': [], 'factions': [],
                'packages': [], 'display': ''} for r in roles]
    flow_text = json.dumps(_stored(flow), ensure_ascii=True, separators=(',', ':'))
    vm = {'version': 5, 'objfmt': 2, 'scripts': [{'name': QUEST, 'status': 0, 'props': [
        {'name': 'Steps', 'type': 13, 'status': 1, 'value': [r[0] for r in rows]},
        {'name': 'Kinds', 'type': 13, 'status': 1, 'value': [r[1] for r in rows]},
        {'name': 'Numbers', 'type': 13, 'status': 1, 'value': [r[2] for r in rows]},
        {'name': 'Things', 'type': 11, 'status': 1, 'value': [[r[3], '', -1] for r in rows]},
        {'name': 'Flow', 'type': 2, 'status': 1, 'value': flow_text}]}],
        'quest': {'extra': 2, 'file': QUEST,
                  'fragments': [{'stage': int(steps[i]['stage']), 'unknown': 0, 'log': 0, 'flag': 1, 'script': QUEST,
                                 'function': 'Fragment_%d' % i} for i in frag_steps],
                  'aliases': [{'alias': [qkey, '', r['id']], 'version': 5, 'objfmt': 2, 'scripts': r['scripts']}
                              for r in roles if r['scripts']]}}
    qfields = {'EDID': base, 'FULL': flow['title'].strip(), 'DNAM.flags': 0x1, 'DNAM.priority': 50,
               'DNAM.type': 0 if hidden(flow) else int(flow.get('type', 8)), 'INDX': stages, 'QOBJ': objectives, 'ALST': aliases, 'VMAD': vm}
    changes['%' + qkey] = _entry(qkey, 'QUST', qtpl, {'_only': ['DNAM', 'NEXT', 'ANAM']}, qfields)
    # (dialogue: a line for each Talk / Give step)
    want = set()
    for i, s in enumerate(steps):
        w = s.get('when') or {}
        if w.get('kind') not in ('talk', 'give') or not _ready(w):
            continue
        tedid, bedid = '%sS%dTopic' % (base, s['id']), '%sS%dBranch' % (base, s['id'])
        topic = _find(tedid, 'DIAL') or S.ED.new_record_key()
        branch = _find(bedid, 'DLBR') or S.ED.new_record_key()
        info = _info_of(topic) or S.ED.new_record_key()
        want.update((topic, branch, info))
        changes['%' + topic] = _entry(topic, 'DIAL', dial_tpl, {'_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']},
                                      {'EDID': tedid, 'FULL': w['player'].strip(), 'QNAM': qkey, 'BNAM': branch,
                                       'PNAM.priority': 50.0})
        changes['%' + branch] = _entry(branch, 'DLBR', br_tpl, {'_only': ['TNAM', 'DNAM']},
                                       {'EDID': bedid, 'QNAM': qkey, 'SNAM': topic, 'DNAM.flags': 1, 'TNAM.kind': 0})
        who = _key(w.get('who'))
        conds = [_cond(GET_IS_ID, 0, 1, who)]
        if i:
            conds.append(_cond(GET_STAGE_DONE, 0, 1, qkey, int(steps[i - 1]['stage'])))
        conds.append(_cond(GET_STAGE_DONE, 0, 0, qkey, int(s['stage'])))
        props = [{'name': 'StageToSet', 'type': 3, 'status': 1, 'value': int(s['stage'])}]
        if w['kind'] == 'give':
            n = int(w.get('count') or 1)
            conds.append(_cond(GET_ITEM_COUNT, 3, n, _key(w['item']), run=1))      # (run on the target: the player)
            props += [{'name': 'TakeItem', 'type': 1, 'status': 1, 'value': [_key(w['item']), '', -1]},
                      {'name': 'TakeCount', 'type': 3, 'status': 1, 'value': n}]
        choices = [c for c in w.get('choices') or [] if (c.get('player') or '').strip()]
        # (a tree: the first answer leads to its choices; a choice's answer to its own, or ends one of three ways.
        # Each choice is a topic in the step's branch with its one response; an answer's choices are its TCLT;
        # "Back to the choices" = the parent's TCLT again; "Ends the talk" = the Goodbye flag; "Moves the quest on"
        # = SkyforgeFlowLine1 setting this step's stage, taking the item on a Give step)
        tops = {}

        def topic_of(c):
            if c['id'] not in tops:
                ted = '%sS%dC%dTopic' % (base, s['id'], c['id'])
                tops[c['id']] = _find(ted, 'DIAL') or _fresh_key(changes)
            return tops[c['id']]
        for c in _walk(choices):
            topic_of(c)

        def line_vmad(stage_props):
            return {'version': 5, 'objfmt': 2, 'scripts': [{'name': LINE, 'status': 0, 'props': stage_props}],
                    'info': {'extra': 2, 'flags': 2, 'file': LINE, 'end': {'unknown': 1, 'script': LINE, 'function': 'Fragment_0'}}}

        def response(ikey, tkey, says, cnds, vm, tclt, flags):
            ln = {'emotion': 0, 'value': 50, 'number': 1, 'flags': 0, 'text': says.strip(), 'notes': '', 'edits': ''}
            old = S.ED.records.get('%' + ikey) or {}
            if old.get('TRDT') and old['TRDT'][0].get('text') == ln['text']:
                ln = old['TRDT'][0]                  # (a voice given to the line stays with it)
            fields = {'TRDT': [ln], 'CTDA': cnds, 'TCLT': tclt, 'ENAM.flags': flags}
            fields['VMAD'] = vm if vm else {'version': 5, 'objfmt': 2, 'scripts': []}
            changes['%' + ikey] = _entry(ikey, 'INFO', info_tpl,
                                         {'EDID': '', '_topic': tkey, '_only': ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3']},
                                         fields)
        if choices:
            response(info, topic, w['says'], conds, None, [topic_of(c) for c in choices], 0)
        else:
            response(info, topic, w['says'], conds, line_vmad(props), [], 0)

        def grow(level, parent_list):
            for c in level:
                tkey = topic_of(c)
                ikey = _info_of(tkey) or _fresh_key(changes)
                want.update((tkey, ikey))
                changes['%' + tkey] = _entry(tkey, 'DIAL', dial_tpl, {'_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']},
                                             {'EDID': '%sS%dC%dTopic' % (base, s['id'], c['id']), 'FULL': c['player'].strip(),
                                              'QNAM': qkey, 'BNAM': branch, 'PNAM.priority': 50.0})
                kids = [x for x in c.get('choices') or [] if (x.get('player') or '').strip()]
                end = c.get('end') or 'next'
                cnds = [_cond(GET_IS_ID, 0, 1, who)] + choice_conditions(c)
                if kids:
                    response(ikey, tkey, c.get('says') or '', cnds, None, [topic_of(x) for x in kids], 0)
                    grow(kids, [topic_of(x) for x in kids])
                elif end == 'back':
                    response(ikey, tkey, c.get('says') or '', cnds, None, parent_list, 0)
                elif end == 'stop':
                    response(ikey, tkey, c.get('says') or '', cnds, None, [], GOODBYE)
                else:
                    response(ikey, tkey, c.get('says') or '', cnds, line_vmad(props), [], 0)
        grow(choices, [topic_of(c) for c in choices])
    # (what an earlier build made and this one doesn't: new ones taken away; saved ones can't be, so never said)
    for k in _made_by(flow, base):
        if k not in want and '%' + k not in changes:
            if k.startswith('+R'):
                changes['%' + k] = None
            else:
                changes['%' + k] = _silenced(k)
    return changes


def _fresh_key(_changes):
    """A new record key (each call a new one)."""
    return S.ED.new_record_key()


def _silenced(k):
    """A saved line the flow no longer has: never said (its conditions can't both hold)."""
    now = dict(S.ED.records.get('%' + k) or {})
    try:
        if S.GD.forms[S.GD.from_key(k)][1].tag == 'INFO':
            now['CTDA'] = [_cond(GET_IS_ID, 0, 1, 'Skyrim.esm:000007'), _cond(GET_IS_ID, 1, 1, 'Skyrim.esm:000007')]
    except (KeyError, ValueError):
        pass
    return now


def _made_by(flow, base):
    """The keys of every Talk/Give record made for this quest (by editor ID: '<base>S<n>Topic' / 'Branch', and the
    topics' responses)."""
    rx = re.compile(r'^%sS\d+(C\d+)?(Topic|Branch)$' % re.escape(base), re.I)
    out = []
    for k, e in S.ED.records.items():
        if '_from' in e and rx.match(e.get('EDID') or ''):
            out.append(k[1:])
            if e.get('_type') == 'DIAL':
                i = _info_of(k[1:])
                if i:
                    out.append(i)
    for low, fids in S._edid_all().items():
        if rx.match(low):
            for f in fids:
                out.append(S.GD.key(f))
                if f in S.GD.forms and S.GD.forms[f][1].tag == 'DIAL':
                    i = _info_of(S.GD.key(f))
                    if i:
                        out.append(i)
    return list(dict.fromkeys(out))


def _stored(flow):
    """The flow as the plugin keeps it (Skyforge's working keys left out)."""
    return {k: v for k, v in flow.items() if not k.startswith('_')}


# ---------- reading it back ----------

def _quest_vmad(qkey):
    plain = S.vmad_get(qkey) if hasattr(S, 'vmad_get') else None
    e = S.ED.records.get('%' + qkey) or {}
    if 'VMAD' in e:
        return e['VMAD']
    return (plain or {}).get('vmad')


def flow_of(qkey):
    """The flow a quest carries (its SkyforgeFlowQuest1's Flow text), or None when it wasn't made in the flow."""
    v = _quest_vmad(qkey)
    for s in (v or {}).get('scripts', []):
        if s['name'].lower() == QUEST.lower():
            p = next((p for p in s['props'] if p['name'] == 'Flow'), None)
            if p and p['value']:
                try:
                    return json.loads(p['value'])
                except ValueError:
                    return None
    return None


# ---------- routes ----------

def flow_get(q):
    """GET /api/flow?key=: {key, flow, problems, made (its records), kinds}."""
    key = q.get('key') or ''
    flow = flow_of(key)
    if flow is None:
        raise ValueError('This quest wasn\'t made in the flow: its stages, objectives and aliases are on the other tabs.')
    return {'key': key, 'flow': flow, 'problems': problems(flow), 'when': WHEN, 'then': THEN, 'types': TYPES,
            'scripts': sorted(flowscripts.shipped())}


def flow_list(q=None):
    """GET /api/flow/list: the quests made in the flow (these edits' and the plugin's), [{key, title}]."""
    out = []
    for k, e in S.ED.records.items():
        if e.get('_type') == 'QUST' or (k[1:2] != '+' and 'VMAD' in e):
            f = flow_of(k[1:])
            if f is not None:
                out.append({'key': k[1:], 'title': f.get('title') or k[1:]})
    seen = {x['key'] for x in out}
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        ai = S.GD.names.index(S.ACTIVE.lower())
        for f, (i, rec) in S.GD.forms.items():
            if rec.tag == 'QUST' and i == ai and (f >> 24) == ai and S.GD.key(f) not in seen:
                fl = flow_of(S.GD.key(f))
                if fl is not None:
                    out.append({'key': S.GD.key(f), 'title': fl.get('title') or S.GD.key(f)})
    return {'quests': out}


def flow_new(body):
    """POST /api/flow/new {title, edid?}: a new quest made in the flow (one Undo). {key, flow, problems}."""
    title = (body.get('title') or '').strip()
    if not title:
        raise ValueError('Name the quest.')
    if not flowscripts.shipped().get(QUEST) or not flowscripts.shipped().get(LINE):
        raise ValueError('Skyforge\'s quest scripts are missing from this copy (app\\data\\scripts): reinstall Skyforge.')
    flow = blank(title)
    want = (body.get('edid') or '').strip()
    if want:                                    # (an editor ID asked for: the quest's, and its records' start)
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,60}', want):
            raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
        if S._edid_taken(want):
            raise ValueError('%s is taken: editor IDs are one a record.' % want)
        flow['edid'] = want
    base = _edid_base(flow)
    edid, n = base, 1
    while S._edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    flow['edid'] = edid
    key = S.ED.new_record_key()
    S.ED.apply('New quest: ' + title, build(key, flow))
    S.keep_recovery()
    return {'key': key, 'flow': flow, 'problems': problems(flow), 'edits': S.ED.summary()}


def flow_set(body):
    """POST /api/flow {key, flow, label}: the quest made again from the flow, as one Undo."""
    key, flow = body['key'], copy.deepcopy(body['flow'])
    old = flow_of(key)
    if old is None:
        raise ValueError('This quest wasn\'t made in the flow.')
    flow['edid'] = old.get('edid') or flow.get('edid')              # (its records are found by it: it never changes)
    ids = [s.get('id') for s in flow.get('steps') or []]
    nxt = max([int(flow.get('next_id') or 1)] + [i + 1 for i in ids if isinstance(i, int)])
    for s in flow.get('steps') or []:
        if not isinstance(s.get('id'), int):
            s['id'] = nxt
            nxt += 1
    flow['next_id'] = nxt
    _number_choices(flow)
    S.ED.apply(body.get('label') or 'Quest: ' + (flow.get('title') or ''), build(key, flow))
    S.keep_recovery()
    return {'key': key, 'flow': flow, 'problems': problems(flow), 'edits': S.ED.summary()}


GET = {'/api/flow': flow_get, '/api/flow/list': flow_list}
POST = {'/api/flow/new': flow_new, '/api/flow': flow_set}

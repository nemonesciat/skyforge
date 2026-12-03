"""Changes over time (a tester and the owner, 3 Dec 2026: "scripted changes to the map over time ... simulate the
progress of building something"): a place that changes in stages, made the game's own way.

Measured first: Skyrim.esm hangs 23,239 placed things off 888 enable parents (2,754 of them the "opposite" way, gone
when the parent is there); Hearthfire builds its houses with 1,475 parents, 1,361 of them initially disabled. Mods
that rebuild a ruined place over time do the same: sets of things under markers, a control quest that turns them on
and off as days pass or a game quest moves on.

A change: a name and its stages. Stage 0 is the place as the plugin leaves it; stage i (1, 2, …) has a cue: 'quest'
(a quest has done a stage) or 'days' (game days after the stage before), and 'away' (wait until the player isn't
round the place, so nothing changes before their eyes). Each thing in it is there from stage A until stage B (B -1:
for good). What Skyforge makes: one XMarker a span (from, until), persistent, initially disabled unless stage 0 is
in its span, each thing's enable parent; a start-game quest with Skyforge's shipped SkyforgeStages1 (flowscripts.py)
holding the markers, spans and cues as data and the change itself as JSON (Change), so the plugin carries it. One
Undo for each edit. Things are found again from the markers (their enable children), not from stored keys, so a
Save that gives things their form IDs changes nothing."""
import copy
import json
import re

import flowscripts

S = None

SCRIPT = flowscripts.STAGES
XMARKER = 'Skyrim.esm:00003B'
CUES = {'quest': 1, 'days': 2, 'near': 3, 'use': 4}
USE = flowscripts.STAGES_USE
MAX_STAGES = 60
MAX_SPANS = 120                 # (Papyrus arrays hold 128)


def bind(server):
    global S
    S = server


# ---------- reading ----------

def _vmad(qkey):
    e = S.ED.records.get('%' + qkey) or {}
    if 'VMAD' in e:
        return e['VMAD']
    try:
        return S.vmad_get(qkey).get('vmad')
    except (KeyError, ValueError):
        return None


def _script(qkey):
    for sc in (_vmad(qkey) or {}).get('scripts', []):
        if sc['name'].lower() == SCRIPT.lower():
            return {p['name']: p['value'] for p in sc['props']}
    return None


def _obj(v):
    """A VMAD object value [key, alias name, alias id] (or a key) as a key."""
    return (v[0] if isinstance(v, (list, tuple)) else v) or ''


def _spans(props):
    """{marker key: (from, until)} of a change's quest."""
    out = {}
    for m, a, b in zip(props.get('Markers') or [], props.get('From') or [], props.get('Until') or []):
        k = _obj(m)
        st = S.ED.get(k) if k else None
        if not k or (k.startswith('+') and st is None) or (st or {}).get('removed'):
            continue                        # (undone, or taken away)
        out[k] = (int(a), int(b))
    return out


def _parent(k):
    """A placed thing's enable parent as it stands with the edits ({ref, opposite, popin}), or None."""
    st = S.ED.get(k)
    if st is not None and 'parent' in (st.get('props') or {}):
        return st['props']['parent']
    return None if k.startswith('+') else S._props_of(k).get('parent')


def _children(markers):
    """{thing key: marker key} of the things whose enable parent is one of markers (unsaved edits laid over the
    active plugin's own references: a change's things are always its own or overridden by it)."""
    markers = set(markers)
    out = {}
    if not markers:
        return out
    seen = set()
    for k, st in list(S.ED.refs.items()) + list(S.ED.new.items()):
        seen.add(k)
        par = _parent(k)
        if par and par.get('ref') in markers and not (st or {}).get('removed'):
            out[k] = par['ref']
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        ai = S.GD.names.index(S.ACTIVE.lower())
        for f, (i, rec) in S.GD.forms.items():
            if i != ai or rec.tag not in ('REFR', 'ACHR'):
                continue
            k = S.GD.key(f)
            if k in seen:
                continue
            par = S._props_of(k).get('parent')
            if par and par.get('ref') in markers:
                out[k] = par['ref']
    return out


def _label(k):
    try:
        bkey, _bt = S._ref_base(k)
        return S._edid_of(bkey) or k
    except (KeyError, ValueError, TypeError):
        return k


def change_of(qkey):
    """{key, name, stages, things: [{key, name, from, until}]} of a change's quest, or None."""
    props = _script(qkey)
    if props is None:
        return None
    try:
        ch = json.loads(props.get('Change') or '{}')
    except ValueError:
        ch = {}
    spans = _spans(props)
    # (a stage's thing or quest as the script holds it: Save gives things placed since the last Save their form IDs
    # there, while the JSON still has their old '+' keys)
    stages = ch.get('stages') or []
    for i, st in enumerate(stages):
        for f, prop in (('thing', 'Things'), ('quest', 'Quests')):
            held = (props.get(prop) or [])
            if st.get(f) and i < len(held) and _obj(held[i]) and _obj(st[f]) != _obj(held[i]) and _obj(st[f]).startswith('+'):
                name = st[f][1] if isinstance(st[f], list) and len(st[f]) > 1 else ''
                st[f] = [_obj(held[i]), name or _obj(held[i])]
    ch['stages'] = stages
    things = [{'key': k, 'name': _label(k), 'from': spans[m][0], 'until': spans[m][1]}
              for k, m in sorted(_children(spans).items(), key=lambda kv: _label(kv[0]).lower())]
    return {'key': qkey, 'name': ch.get('name') or S._edid_of(qkey), 'stages': ch.get('stages') or [], 'things': things}


def change_list(_q=None):
    """GET /api/changes/time: the plugin's changes over time (unsaved ones too)."""
    out, seen = [], set()
    for k, e in S.ED.records.items():
        if isinstance(e, dict) and (e.get('_type') == 'QUST' or 'VMAD' in e) and e.get('VMAD'):
            if _script(k[1:]) is not None:
                out.append({'key': k[1:], 'name': (change_of(k[1:]) or {}).get('name') or k[1:]})
                seen.add(k[1:])
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        ai = S.GD.names.index(S.ACTIVE.lower())
        for f, (i, rec) in S.GD.forms.items():
            if rec.tag == 'QUST' and i == ai and (f >> 24) == ai and S.GD.key(f) not in seen:
                if _script(S.GD.key(f)) is not None:
                    out.append({'key': S.GD.key(f), 'name': change_of(S.GD.key(f))['name']})
    return {'changes': out, 'cues': {'near': 'When the player comes near', 'use': 'When the player uses', 'quest': 'When a quest reaches a stage',
                                      'days': 'Days after the stage before'}}


def change_get(q):
    got = change_of(q.get('key', ''))
    if got is None:
        raise ValueError('That isn\'t a change over time.')
    return dict(got, problems=problems(got))


# ---------- checking ----------

def problems(ch):
    out = []
    stages = ch.get('stages') or []
    n = len(stages)
    if not (ch.get('name') or '').strip():
        out.append('The change has no name.')
    if not stages:
        out.append('Add a stage: stage 0 is the place as it is now.')
    for i, st in enumerate(stages, 1):
        cue = st.get('cue')
        if cue == 'quest':
            if not _obj(st.get('quest')):
                out.append('Stage %d: which quest?' % i)
            elif _obj(st.get('quest')) == ch.get('key'):
                out.append('Stage %d waits for the change’s own quest, which never moves on: pick a story quest, '
                           'or use Days after the stage before.' % i)
        elif cue == 'days':
            if not float(st.get('days') or 0) > 0:
                out.append('Stage %d: after how many days?' % i)
        elif cue in ('near', 'use'):
            if not _obj(st.get('thing')):
                out.append('Stage %d: which thing? Select it in the Render Window, then press Selected.' % i)
            elif cue == 'near' and not float(st.get('radius') or 0) > 0:
                out.append('Stage %d: how near?' % i)
        else:
            out.append('Stage %d: what brings it?' % i)
    if not ch.get('things'):
        out.append('No things in it yet: select them in the Render Window, then Add the selected.')
    for t in ch.get('things') or []:
        a, b = int(t['from']), int(t['until'])
        if a > n or b > n:
            out.append('%s is set to a stage the change hasn\'t got.' % t.get('name', t['key']))
        elif b >= 0 and b <= a:
            out.append('%s goes before it comes.' % t.get('name', t['key']))
        elif a == 0 and b < 0:
            out.append('%s is there all along: give it a stage it comes or goes.' % t.get('name', t['key']))
    return out


# ---------- making it ----------

def _quest_template():
    return S._template('QUST', lambda f, i, rec: set(S.GD.plugins[i].fields(rec)) <= {'EDID', 'FULL', 'DNAM', 'NEXT', 'ANAM', 'ENAM'})


def build(qkey, ch, fresh=False):
    """{key: entry}: the change made again (markers, things' enable parents, the quest), laid over the edits now."""
    old = change_of(qkey) if not fresh else None
    old_props = (_script(qkey) or {}) if not fresh else {}
    old_spans = _spans(old_props) if not fresh else {}
    by_span = {v: k for k, v in old_spans.items()}
    changes = {}
    stages = ch.get('stages') or []
    want = {}                                           # (thing key: (from, until))
    for t in ch.get('things') or []:
        want[t['key']] = (int(t['from']), int(t['until']))
    spans = sorted(set(want.values()))
    if len(spans) > MAX_SPANS:
        raise ValueError('A change holds at most %d different spans of stages.' % MAX_SPANS)
    # (things that were in it and aren't now: their enable parent goes)
    for t in (old or {}).get('things') or []:
        if t['key'] not in want:
            st = S._ref_state(t['key'])
            props = dict(st.get('props') or {})
            props['parent'] = None
            changes[t['key']] = dict(st, props=props)
    # (a marker a span, where its first thing stands)
    markers = {}
    for span in spans:
        mk = by_span.pop(span, None)
        first = next(k for k, v in want.items() if v == span)
        on = span[0] == 0 and (span[1] < 0 or span[1] > 0)
        if mk is None:
            st0 = S._ref_state(first)
            mk = _next_new(changes)
            changes[mk] = {'base': XMARKER, 'cell': _cell_of(first, st0), 'p': [float(v) for v in st0['p'][:3]] + [0.0, 0.0, 0.0],
                           's': 1.0, 'props': {'persistent': True, 'disabled': not on}}
        else:
            st = S._ref_state(mk)
            props = dict(st.get('props') or {}, persistent=True, disabled=not on)
            changes[mk] = dict(st, props=props)
        markers[span] = mk
    for mk in by_span.values():                         # (spans no thing has now)
        changes[mk] = None if mk.startswith('+') else dict(S._ref_state(mk), removed=True)
    for k, span in want.items():
        st = changes.get(k) or S._ref_state(k)
        props = dict(st.get('props') or {})
        props['parent'] = {'ref': markers[span], 'opposite': False, 'popin': False}
        changes[k] = dict(st, props=props)
    # (cues 3 / 4: the thing the player comes near or uses; persistent, as a script holds it; a used thing gets
    # SkyforgeStagesUse1, and loses it again when no stage uses it any more)
    cue_things = {}
    for st in stages:
        k = _obj(st.get('thing')) if st.get('cue') in ('near', 'use') else ''
        if k:
            cue_things.setdefault(k, set()).add(st['cue'])
    was_used = set()
    for t, kind in zip(old_props.get('Things') or [], old_props.get('Kinds') or []):
        if kind == 4 and _obj(t):
            was_used.add(_obj(t))
    for k in set(cue_things) | was_used:
        if not S._ref_type(k):
            continue
        st0 = changes.get(k) or S._ref_state(k)
        props = dict(st0.get('props') or {})
        st1 = dict(st0)
        if k in cue_things:
            props['persistent'] = True
        cur = st0.get('vmad') if 'vmad' in st0 else (S.vmad_get(k).get('vmad') if not k.startswith('+') else None)
        cur = copy.deepcopy(cur or {'version': 5, 'objfmt': 2, 'scripts': []})
        cur['scripts'] = [x for x in cur.get('scripts', []) if x.get('name', '').lower() != USE.lower()]
        if 'use' in cue_things.get(k, ()):
            cur['scripts'].append({'name': USE, 'status': 0, 'props': [
                {'name': 'Change', 'type': 1, 'status': 1, 'value': [qkey, '', -1]}]})
        st1['vmad'] = cur
        st1['props'] = props
        changes[k] = st1
    order = sorted(markers.items())
    stored = {'name': (ch.get('name') or '').strip(), 'stages': stages}
    vm = {'version': 5, 'objfmt': 2, 'scripts': [{'name': SCRIPT, 'status': 0, 'props': [
        {'name': 'Markers', 'type': 11, 'status': 1, 'value': [[m, '', -1] for _s, m in order]},
        {'name': 'From', 'type': 13, 'status': 1, 'value': [s[0] for s, _m in order]},
        {'name': 'Until', 'type': 13, 'status': 1, 'value': [s[1] for s, _m in order]},
        {'name': 'Kinds', 'type': 13, 'status': 1, 'value': [CUES.get(st.get('cue'), 0) for st in stages]},
        {'name': 'Quests', 'type': 11, 'status': 1, 'value': [[_obj(st.get('quest')) if st.get('cue') == 'quest' and _obj(st.get('quest')) else qkey, '', -1] for st in stages]},
        {'name': 'QuestStages', 'type': 13, 'status': 1, 'value': [int(st.get('stage') or 0) for st in stages]},
        {'name': 'Days', 'type': 14, 'status': 1, 'value': [float(st.get('days') or 0) for st in stages]},
        {'name': 'Away', 'type': 15, 'status': 1, 'value': [st.get('away', True) is not False and st.get('cue') not in ('near', 'use') for st in stages]},
        {'name': 'Things', 'type': 11, 'status': 1, 'value': [[_obj(st.get('thing')) if st.get('cue') in ('near', 'use') and _obj(st.get('thing')) else (order[0][1] if order else ''), '', -1] for st in stages]},
        {'name': 'Radius', 'type': 14, 'status': 1, 'value': [float(st.get('radius') or 300) for st in stages]},
        {'name': 'Change', 'type': 2, 'status': 1, 'value': json.dumps(stored, ensure_ascii=True, separators=(',', ':'))}]}]}
    fields = {'FULL': '', 'DNAM.flags': 0x1, 'DNAM.priority': 50, 'DNAM.type': 0, 'VMAD': vm}
    if qkey.startswith('+R'):
        e = dict(S.ED.records.get('%' + qkey) or {'_from': _quest_template(), '_type': 'QUST', '_only': ['DNAM', 'NEXT', 'ANAM']})
    else:
        e = dict(S.ED.records.get('%' + qkey) or {})
    e.update(fields)
    if ch.get('edid'):
        e['EDID'] = ch['edid']
    changes['%' + qkey] = e
    return changes


def _cell_of(k, st):
    """The cell a new marker goes in, beside thing k: its own cell, or outside the grid cell it stands in (a thing
    in a world's persistent cell has no grid cell of its own)."""
    if k.startswith('+'):
        return st['cell']
    cell = S.GD.ref_cell[S.GD.from_key(k)]
    world = next((w for w, c in S.GD.world_persistent.items() if c == cell), None)
    if world is not None:
        got = S.GD.grid(world).get((int(st['p'][0] // S.GD.CELL_SIZE), int(st['p'][1] // S.GD.CELL_SIZE)))
        if got is None:
            raise ValueError('%s stands where its world has no cell.' % _label(k))
        cell = got
    return S.GD.key(cell)


def _next_new(changes):
    """A new placed key past the ones taken in changes (ED.new_key counts only what's applied)."""
    k = S.ED.new_key()
    n = int(k[1:], 16)
    while ('+%06X' % n) in changes:
        n += 1
    return '+%06X' % n


def _check_things(ch, mine):
    """Things given here: placed, not a marker of this change, not switched by the game's own enable parent."""
    for t in ch.get('things') or []:
        k = t['key']
        if not S._ref_type(k):
            raise ValueError('%s isn\'t a placed thing.' % k)
        if k in mine:
            raise ValueError('That\'s one of the change\'s own markers.')
        par = _parent(k)
        if par and par.get('ref') not in mine:
            raise ValueError('%s is switched on and off by the game already (its enable parent %s): add that parent '
                             'to the change instead.' % (_label(k), par.get('ref')))


def change_new(body):
    """POST /api/changes/time/new {name}: a new change over time (its quest), one Undo."""
    name = (body.get('name') or '').strip()
    if not name:
        raise ValueError('Name the change.')
    if not flowscripts.shipped().get(SCRIPT):
        raise ValueError('Skyforge\'s %s script is missing from this copy (app\\data\\scripts): reinstall Skyforge.' % SCRIPT)
    base = re.sub(r'[^A-Za-z0-9]', '', name.title())[:40] or 'Change'
    base = base + 'Stages'
    edid, n = base, 1
    while S._edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    key = S.ED.new_record_key()
    ch = {'name': name, 'stages': [{'name': '', 'cue': 'near', 'radius': 300, 'away': True}], 'things': [], 'edid': edid}
    S.ED.apply('New change over time: ' + name, build(key, ch, fresh=True))
    S.keep_recovery()
    got = change_of(key)
    return dict(got, problems=problems(got), edits=S.ED.summary())


def change_set(body):
    """POST /api/changes/time {key, name, stages, things: [{key, from, until}]}: made again, one Undo."""
    key = body['key']
    old = change_of(key)
    if old is None:
        raise ValueError('That isn\'t a change over time.')
    ch = copy.deepcopy(body)
    if len(ch.get('stages') or []) > MAX_STAGES:
        raise ValueError('A change holds at most %d stages.' % MAX_STAGES)
    mine = set(_spans(_script(key)))
    seen = set()
    things = []
    for t in ch.get('things') or []:
        if t['key'] in seen:
            continue
        seen.add(t['key'])
        things.append({'key': t['key'], 'from': int(t.get('from', 1)), 'until': int(t.get('until', -1))})
    ch['things'] = things
    _check_things(ch, mine)
    S.ED.apply(body.get('label') or 'Change over time: ' + (ch.get('name') or old['name']), build(key, ch))
    S.keep_recovery()
    got = change_of(key)
    return dict(got, problems=problems(got), edits=S.ED.summary())


def change_drop(body):
    """POST /api/changes/time/drop {key}: the change taken away (its quest, its markers; its things keep no enable
    parent of it), one Undo."""
    key = body['key']
    old = change_of(key)
    if old is None:
        raise ValueError('That isn\'t a change over time.')
    changes = build(key, dict(old, things=[], stages=[]))
    if key.startswith('+R'):
        changes['%' + key] = None
    else:
        # (a saved quest can't be deleted here yet: emptied instead, no script, not started with the game, so it does
        # nothing and isn't listed; its things keep no enable parent of it and its markers are taken away)
        e = dict(changes.get('%' + key) or S.ED.records.get('%' + key) or {})
        e['VMAD'] = {'version': 5, 'objfmt': 2, 'scripts': []}
        e['DNAM.flags'] = 0
        changes['%' + key] = e
    S.ED.apply('Take away the change ' + old['name'], changes)
    S.keep_recovery()
    return {'edits': S.ED.summary()}


GET = {'/api/changes/time': change_list, '/api/changes/time/one': change_get}
POST = {'/api/changes/time/new': change_new, '/api/changes/time': change_set, '/api/changes/time/drop': change_drop}

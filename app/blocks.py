"""Blocks: scripts made of blocks, for modders who can't program (a tester, Sineyas; designed with the owner 7 Dec 2026,
docs/visual-scripts.md and the study beside it).

A thing's blocks are stacks: When <event> by <who>, How often, then blocks (actions, If / Else, a message box with
choices). One table below (EVENTS, CHECKS, OPS) says what each is in Papyrus, and drives both ways a stack reaches the
game:
- Skyforge's engine (no Creation Kit): the shipped scripts SkyforgeBlocks<Kind>1 read the stack, laid out as rows in
  their properties, and run it (interp_source; compiled once here, shipped in app/data/scripts like flowscripts.py's).
- Papyrus: the same stack written as an ordinary script (papyrus()), compiled with the CK's compiler when it's there.
Either way the stack itself rides along as JSON (property Blocks / SkyforgeBlocks) so it always opens again as built.

Values: a thing is {'t': 'self'|'player'|'who'|'linked'|'ref', 'k': key, 'kw': keyword key}; a record is a key; numbers
are numbers. Nothing here reads the game: keys go in, names come from a label function the server gives."""
import json
import re

VERSION = 1
MAX_ROWS = 128              # (Papyrus arrays hold at most 128)
MAX_STACKS = 16
GOLD = 'Skyrim.esm:00000F'          # (Gold001)
GAME_HOUR = 'Skyrim.esm:000038'     # (GameHour)

# ---------- hosts: what the blocks hang on ----------
HOSTS = {
    'ref': {'script': 'SkyforgeBlocksRef1', 'extends': 'ObjectReference', 'me': 'Self'},
    'actor': {'script': 'SkyforgeBlocksActor1', 'extends': 'Actor', 'me': 'Self'},
    'alias': {'script': 'SkyforgeBlocksAlias1', 'extends': 'ReferenceAlias', 'me': 'GetReference()'},
    'effect': {'script': 'SkyforgeBlocksEffect1', 'extends': 'ActiveMagicEffect', 'me': 'GetTargetActor()'},
}
SHIPPED = tuple(h['script'] for h in HOSTS.values())

# ---------- events: name -> (code, label, Papyrus event, who expression, hosts, trigger?) ----------
# who: the event's own parameter that says who did it ('' = nobody: who-checks don't apply)
_REF = ('ref', 'actor', 'alias', 'effect')
_ACT = ('actor', 'alias', 'effect')
EVENTS = {
    'used': (1, 'used', 'OnActivate(ObjectReference akActionRef)', 'akActionRef', _REF, False),
    'walkin': (2, 'walked into', 'OnTriggerEnter(ObjectReference akActionRef)', 'akActionRef', ('ref', 'alias'), True),
    'walkout': (3, 'walked out of', 'OnTriggerLeave(ObjectReference akActionRef)', 'akActionRef', ('ref', 'alias'), True),
    'loaded': (4, 'loaded', 'OnLoad()', '', _REF, False),
    'unloaded': (5, 'unloaded', 'OnUnload()', '', _REF, False),
    'attached': (6, 'cell attached', 'OnCellAttach()', '', _REF, False),
    'hit': (7, 'hit', 'OnHit(ObjectReference akAggressor, Form akSource, Projectile akProjectile, Bool abPowerAttack, '
            'Bool abSneakAttack, Bool abBashAttack, Bool abHitBlocked)', 'akAggressor', _REF, False),
    'opened': (8, 'opened', 'OnOpen(ObjectReference akActionRef)', 'akActionRef', ('ref', 'alias'), False),
    'closed': (9, 'closed', 'OnClose(ObjectReference akActionRef)', 'akActionRef', ('ref', 'alias'), False),
    'read': (10, 'read', 'OnRead()', 'Game.GetPlayer()', ('ref', 'alias'), False),
    'pickedup': (11, 'picked up', 'OnContainerChanged(ObjectReference akNewContainer, ObjectReference akOldContainer)',
                 'akNewContainer', ('ref', 'alias'), False),
    'itemin': (12, 'item put in', 'OnItemAdded(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, '
               'ObjectReference akSourceContainer)', 'akSourceContainer', _REF, False),
    'itemout': (13, 'item taken out', 'OnItemRemoved(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, '
                'ObjectReference akDestContainer)', 'akDestContainer', _REF, False),
    'equipped': (14, 'equipped', 'OnEquipped(Actor akActor)', 'akActor', ('ref', 'alias'), False),
    'reset': (15, 'reset', 'OnReset()', '', _REF, False),
    'timer': (16, 'timer (seconds)', 'OnUpdate()', '', _REF, False),
    'hours': (17, 'timer (game hours)', 'OnUpdateGameTime()', '', _REF, False),
    'death': (20, 'death', 'OnDeath(Actor akKiller)', 'akKiller', _ACT, False),
    'dying': (21, 'dying', 'OnDying(Actor akKiller)', 'akKiller', _ACT, False),
    'combat': (22, 'combat start', 'OnCombatStateChanged(Actor akTarget, Int aeCombatState)', 'akTarget', _ACT, False),
    'peace': (23, 'combat end', 'OnCombatStateChanged(Actor akTarget, Int aeCombatState)', 'akTarget', _ACT, False),
    'bleedout': (24, 'bleedout', 'OnEnterBleedout()', '', _ACT, False),
    'location': (25, 'location change', 'OnLocationChange(Location akOldLoc, Location akNewLoc)', '', _ACT, False),
    'effectstart': (30, 'effect start', 'OnEffectStart(Actor akTarget, Actor akCaster)', 'akCaster', ('effect',), False),
    'effectend': (31, 'effect end', 'OnEffectFinish(Actor akTarget, Actor akCaster)', 'akCaster', ('effect',), False),
}
# (the extra test some Papyrus events need before they count as this one)
EVENT_GUARD = {'pickedup': 'akNewContainer', 'combat': 'aeCombatState == 1', 'peace': 'aeCombatState == 0'}
WHO = {'anyone': 0, 'player': 1, 'allies': 2, 'notplayer': 3, 'person': 4, 'faction': 5}
WHO_LABEL = {'anyone': 'anyone', 'player': 'the player', 'allies': 'the player and followers',
             'notplayer': 'anyone but the player', 'person': 'a person', 'faction': 'a faction'}
OFTEN = {'every': 0, 'once': 1, 'times': 2}
AFTER = {'': 0, 'off': 1, 'delete': 2}

# ---------- slots: a field's kind -> how it's held ----------
# thing: a thing value (self/player/who/linked/ref); actor: the same, used as a person; form:<Type>: a record;
# int / float / text / bool / cmp (==, !=, >, >=, <, <=)
CMP = ['==', '!=', '>', '>=', '<', '<=']

# ---------- checks: name -> (code, label, fields, Papyrus expression) ----------
CHECKS = {
    'stagedone': (1, 'stage done', [('quest', 'form:Quest'), ('stage', 'int')], '{quest}.GetStageDone({stage})'),
    'stage': (2, 'current stage', [('quest', 'form:Quest'), ('cmp', 'cmp'), ('n', 'float')], '{quest}.GetStage() {cmp} {n}'),
    'running': (3, 'quest running', [('quest', 'form:Quest')], '{quest}.IsRunning()'),
    'completed': (4, 'quest completed', [('quest', 'form:Quest')], '{quest}.IsCompleted()'),
    'dead': (5, 'dead', [('who', 'actor')], '{who}.IsDead()'),
    'items': (6, 'item count', [('who', 'thing'), ('item', 'form:Form'), ('cmp', 'cmp'), ('n', 'float')],
              '{who}.GetItemCount({item}) {cmp} {n}'),
    'global': (7, 'global', [('glob', 'form:GlobalVariable'), ('cmp', 'cmp'), ('n', 'float')], '{glob}.GetValue() {cmp} {n}'),
    'enabled': (8, 'enabled', [('thing', 'thing')], '{thing}.IsEnabled()'),
    'inlocation': (9, 'in location', [('who', 'thing'), ('loc', 'form:Location')], '{who}.IsInLocation({loc})'),
    'cleared': (10, 'location cleared', [('loc', 'form:Location')], '{loc}.IsCleared()'),
    'distance': (11, 'distance', [('a', 'thing'), ('b', 'thing'), ('cmp', 'cmp'), ('n', 'float')], '{a}.GetDistance({b}) {cmp} {n}'),
    'faction': (12, 'in faction', [('who', 'actor'), ('faction', 'form:Faction')], '{who}.IsInFaction({faction})'),
    'combat': (13, 'in combat', [('who', 'actor')], '{who}.IsInCombat()'),
    'keyword': (14, 'keyword', [('thing', 'thing'), ('kw', 'form:Keyword')], '{thing}.HasKeyword({kw})'),
    'objshown': (15, 'objective shown', [('quest', 'form:Quest'), ('n', 'int')], '{quest}.IsObjectiveDisplayed({n})'),
    'objdone': (16, 'objective done', [('quest', 'form:Quest'), ('n', 'int')], '{quest}.IsObjectiveCompleted({n})'),
    'hasspell': (17, 'has spell', [('who', 'actor'), ('spell', 'form:Spell')], '{who}.HasSpell({spell})'),
    'haseffect': (18, 'has effect', [('who', 'actor'), ('effect', 'form:MagicEffect')], '{who}.HasMagicEffect({effect})'),
    'locked': (19, 'locked', [('thing', 'thing')], '{thing}.IsLocked()'),
    'isopen': (20, 'open', [('thing', 'thing')], '{thing}.GetOpenState() < 3'),     # (1 open, 2 opening, 3 closed, 4 closing)
    'level': (21, 'level', [('who', 'actor'), ('cmp', 'cmp'), ('n', 'float')], '{who}.GetLevel() {cmp} {n}'),
    'equipped': (22, 'equipped', [('who', 'actor'), ('item', 'form:Form')], '{who}.IsEquipped({item})'),
    'hour': (23, 'time of day', [('cmp', 'cmp'), ('n', 'float')], '{hour}.GetValue() {cmp} {n}'),
    'follower': (24, 'follower', [('who', 'actor')], '{who}.IsPlayerTeammate()'),
    'friend': (25, 'friendship', [('who', 'actor'), ('cmp', 'cmp'), ('n', 'float')],
               '{who}.GetRelationshipRank(Game.GetPlayer()) {cmp} {n}'),
    'chance': (26, 'chance (%)', [('n', 'float')], 'Utility.RandomFloat(0.0, 100.0) < {n}'),
    'sneaking': (27, 'sneaking', [('who', 'actor')], '{who}.IsSneaking()'),
    'drawn': (28, 'weapon drawn', [('who', 'actor')], '{who}.IsWeaponDrawn()'),
    'isplayer': (30, 'is the player', [('who', 'thing')], '{who} == Game.GetPlayer()'),
}

# ---------- actions: name -> (code, label, fields, Papyrus statement) ----------
OPS = {
    'stage': (10, 'stage', [('quest', 'form:Quest'), ('stage', 'int')], '{quest}.SetStage({stage})'),
    'objshow': (11, 'objective shown', [('quest', 'form:Quest'), ('n', 'int')], '{quest}.SetObjectiveDisplayed({n})'),
    'objdone': (12, 'objective done', [('quest', 'form:Quest'), ('n', 'int')], '{quest}.SetObjectiveCompleted({n})'),
    'objfail': (13, 'objective failed', [('quest', 'form:Quest'), ('n', 'int')], '{quest}.SetObjectiveFailed({n})'),
    'enable': (14, 'enable', [('thing', 'thing'), ('fade', 'bool')], '{thing}.Enable({fade})'),
    'disable': (15, 'disable', [('thing', 'thing'), ('fade', 'bool')], '{thing}.Disable({fade})'),
    'toggle': (16, 'toggle', [('thing', 'thing'), ('fade', 'bool')],
               'If {thing}.IsEnabled()\n    {thing}.Disable({fade})\nElse\n    {thing}.Enable({fade})\nEndIf'),
    'delete': (17, 'delete', [('thing', 'thing')], '{thing}.Disable()\n{thing}.Delete()'),
    'use': (18, 'use', [('thing', 'thing')], '{thing}.Activate(Game.GetPlayer())'),
    'open': (19, 'open', [('thing', 'thing')], '{thing}.SetOpen(True)'),
    'close': (20, 'close', [('thing', 'thing')], '{thing}.SetOpen(False)'),
    'lock': (21, 'lock', [('thing', 'thing')], '{thing}.Lock(True)'),
    'unlock': (22, 'unlock', [('thing', 'thing')], '{thing}.Lock(False)'),
    'give': (23, 'give', [('who', 'thing'), ('item', 'form:Form'), ('n', 'int')], '{who}.AddItem({item}, {n})'),
    'take': (24, 'take', [('who', 'thing'), ('item', 'form:Form'), ('n', 'int')], '{who}.RemoveItem({item}, {n})'),
    'moveto': (25, 'move to', [('thing', 'thing'), ('to', 'thing')], '{thing}.MoveTo({to})'),
    'sound': (26, 'sound', [('sound', 'form:Sound'), ('at', 'thing')], '{sound}.Play({at})'),
    'note': (27, 'message', [('text', 'text')], 'Debug.Notification({text})'),
    'show': (28, 'message box', [('msg', 'form:Message')], '{msg}.Show()'),
    'wait': (29, 'wait', [('secs', 'float')], 'Utility.Wait({secs})'),
    'qstart': (30, 'quest start', [('quest', 'form:Quest')], '{quest}.Start()'),
    'qstop': (31, 'quest stop', [('quest', 'form:Quest')], '{quest}.Stop()'),
    'scene': (32, 'scene', [('scene', 'form:Scene')], '{scene}.Start()'),
    'facadd': (33, 'faction join', [('who', 'actor'), ('faction', 'form:Faction'), ('rank', 'int')],
               '{who}.SetFactionRank({faction}, {rank})'),
    'facleave': (34, 'faction leave', [('who', 'actor'), ('faction', 'form:Faction')], '{who}.RemoveFromFaction({faction})'),
    'friend': (35, 'friendship', [('who', 'actor'), ('rank', 'int')], '{who}.SetRelationshipRank(Game.GetPlayer(), {rank})'),
    'rethink': (36, 're-think', [('who', 'actor')], '{who}.EvaluatePackage()'),
    'cast': (37, 'spell cast', [('spell', 'form:Spell'), ('from', 'thing'), ('to', 'thing')], '{spell}.Cast({from}, {to})'),
    'addspell': (38, 'spell add', [('who', 'actor'), ('spell', 'form:Spell')], '{who}.AddSpell({spell})'),
    'remspell': (39, 'spell remove', [('who', 'actor'), ('spell', 'form:Spell')], '{who}.RemoveSpell({spell})'),
    'place': (40, 'copy here', [('form', 'form:Form'), ('at', 'thing')], '{at}.PlaceAtMe({form})'),
    'kill': (41, 'kill', [('who', 'actor')], '{who}.Kill()'),
    'attack': (42, 'attack', [('who', 'actor'), ('target', 'actor')], '{who}.StartCombat({target})'),
    'mapmarker': (43, 'map marker', [('marker', 'thing'), ('travel', 'bool')], '{marker}.AddToMap({travel})'),
    'block': (44, 'block use', [('thing', 'thing'), ('on', 'bool')], '{thing}.BlockActivation({on})'),
    'globset': (45, 'global set', [('glob', 'form:GlobalVariable'), ('n', 'float')], '{glob}.SetValue({n})'),
    'globadd': (46, 'global add', [('glob', 'form:GlobalVariable'), ('n', 'float')], '{glob}.Mod({n})'),
}
# (flow: if / menu are blocks with children; 'gold' is give / take of Gold001)
FLOW = ('if', 'menu')
OP_JUMP, OP_IF, OP_MENU, OP_IFTRUE = 1, 2, 3, 4


class BlocksError(ValueError):
    pass


# ---------- checking a stack ----------
def problems(stack, host='ref'):
    """[{where, text}] of what's wrong with a stack, in plain words; [] when it can be made."""
    out = []
    for b in ((stack or {}).get('reusable') or {}).get('blanks') or []:
        if ((stack or {}).get('fills') or {}).get(b['id']) in (None, '', {}):
            out.append({'where': '', 'text': 'Fill the blank “%s”.' % b.get('label', b['id'])})
    stack = expand(stack)
    if host not in HOSTS:
        return [{'where': '', 'text': 'Blocks can\'t go on this kind of thing.'}]
    evs = (stack or {}).get('events') or []
    if not evs:
        out.append({'where': '', 'text': 'No event yet: add a When.'})
    if len(evs) > MAX_STACKS:
        out.append({'where': '', 'text': 'At most %d stacks on one thing.' % MAX_STACKS})
    timers = {}
    for i, ev in enumerate(evs):
        w = ev.get('when')
        if w not in EVENTS:
            out.append({'where': 'e%d' % i, 'text': 'Pick what happens (When).'})
            continue
        if host not in EVENTS[w][4]:
            out.append({'where': 'e%d' % i, 'text': '“%s” doesn\'t happen to this kind of thing.' % EVENTS[w][1]})
        who = (ev.get('who') or {}).get('k', 'player')
        if who not in WHO:
            out.append({'where': 'e%d' % i, 'text': 'Pick who.'})
        elif who in ('person', 'faction') and not (ev.get('who') or {}).get('x'):
            out.append({'where': 'e%d' % i, 'text': 'Pick the %s.' % ('person' if who == 'person' else 'faction')})
        if w in ('timer', 'hours'):
            timers[w] = timers.get(w, 0) + 1
            if not float(ev.get('secs') or 0) > 0:
                out.append({'where': 'e%d' % i, 'text': 'A timer needs a time.'})
        _check_blocks(ev.get('do') or [], 'e%d' % i, out)
    for w, n in timers.items():
        if n > 1:
            out.append({'where': '', 'text': 'One %s on a thing at most.' % EVENTS[w][1]})
    try:
        rows = len(rows_of(stack, host)[0])
        if rows > MAX_ROWS:
            out.append({'where': '', 'text': 'Too many blocks: %d rows, at most %d.' % (rows, MAX_ROWS)})
    except BlocksError as e:
        out.append({'where': '', 'text': str(e)})
    out += advice(stack, host)
    return out


def _check_blocks(blocks, where, out):
    for j, b in enumerate(blocks):
        here = '%s.%d' % (where, j)
        op = b.get('op')
        if op == 'if':
            if not b.get('checks'):
                out.append({'where': here, 'text': 'An If needs a check.'})
            for c in b.get('checks') or []:
                if c.get('k') not in CHECKS:
                    out.append({'where': here, 'text': 'Pick a check.'})
                else:
                    _check_fields(CHECKS[c['k']][2], c, here, out)
            _check_blocks(b.get('do') or [], here + 'd', out)
            _check_blocks(b.get('else') or [], here + 'e', out)
        elif op == 'menu':
            if not b.get('msg'):
                out.append({'where': here, 'text': 'A message box needs its message.'})
            for k, ch in enumerate(b.get('choices') or []):
                _check_blocks(ch or [], '%sc%d' % (here, k), out)
        elif op == 'gold':
            if not int(b.get('n') or 0):
                out.append({'where': here, 'text': 'How much gold?'})
        elif op not in OPS:
            out.append({'where': here, 'text': 'Pick a block.'})
        else:
            _check_fields(OPS[op][2], b, here, out)


def _check_fields(fields, b, here, out):
    for name, kind in fields:
        v = b.get(name)
        if kind in ('thing', 'actor'):
            t = (v or {}).get('t') if isinstance(v, dict) else None
            if t not in ('self', 'player', 'who', 'linked', 'ref') or (t == 'ref' and not v.get('k')):
                out.append({'where': here, 'text': 'Pick the %s.' % _field_word(name)})
        elif kind.startswith('form:'):
            if not v:
                out.append({'where': here, 'text': 'Pick the %s.' % _field_word(name)})
        elif kind == 'text':
            if not str(v or '').strip():
                out.append({'where': here, 'text': 'Type the message.'})
        elif kind == 'cmp':
            if v not in CMP:
                out.append({'where': here, 'text': 'Pick how to compare.'})


def _field_word(name):
    return {'who': 'person', 'thing': 'thing', 'to': 'place', 'at': 'thing', 'glob': 'global', 'kw': 'keyword',
            'loc': 'location', 'msg': 'message', 'form': 'thing to copy', 'from': 'caster', 'target': 'target'}.get(name, name)


def advice(stack, host='ref'):
    """What the game does without a script, said where a stack does it by hand (the owner, 7 Dec 2026: a lock that
    names a key opens with no script)."""
    out = []
    for i, ev in enumerate((stack or {}).get('events') or []):
        flat = list(_walk(ev.get('do') or []))
        ops = [b.get('op') for b in flat]
        checks = [c.get('k') for b in flat if b.get('op') == 'if' for c in b.get('checks') or []]
        if 'unlock' in ops and 'items' in checks:
            out.append({'where': 'e%d' % i, 'advice': True, 'text': 'A lock that names a key opens for anyone carrying '
                        'the key: set the key on its Lock instead (no script).'})
        if ev.get('when') == 'used' and ops and all(o == 'use' for o in ops) and not checks:
            out.append({'where': 'e%d' % i, 'advice': True, 'text': 'Using another thing when this one is used is what '
                        'an Activate Parent does, with no script: Skyforge makes it a link.'})
        if ev.get('when') == 'opened' and ops and all(o in ('give', 'gold') for o in ops) and \
                (ev.get('often') or {}).get('k') == 'once':
            out.append({'where': 'e%d' % i, 'advice': True, 'text': 'A reward found the first time a chest is opened '
                        'can simply be put in the chest (not respawning): no script.'})
    return out


def _walk(blocks):
    for b in blocks:
        yield b
        if b.get('op') == 'if':
            yield from _walk(b.get('do') or [])
            yield from _walk(b.get('else') or [])
        elif b.get('op') == 'menu':
            for ch in b.get('choices') or []:
                yield from _walk(ch or [])


# ---------- Skyforge's engine: a stack as rows ----------
ROW_ARRAYS = [('Ops', 'Int'), ('Jumps', 'Int'), ('Nots', 'Bool'), ('Cmps', 'Int'), ('IntA', 'Int'), ('IntB', 'Int'),
              ('Kind1', 'Int'), ('Kind2', 'Int'), ('Num', 'Float'), ('Form1', 'Form'), ('Form2', 'Form'), ('Form3', 'Form'),
              ('Text', 'String')]
# (row slots in Python by short name -> the property's name; Papyrus ignores case, so short names clash with locals)
SLOT = {'Op': 'Ops', 'J': 'Jumps', 'Neg': 'Nots', 'Cmp': 'Cmps', 'A': 'IntA', 'B': 'IntB', 'K1': 'Kind1', 'K2': 'Kind2',
        'F': 'Num', 'T1': 'Form1', 'T2': 'Form2', 'T3': 'Form3', 'S': 'Text'}
EV_ARRAYS = [('EvCode', 'Int'), ('EvWho', 'Int'), ('EvWhoThing', 'Form'), ('EvOften', 'Int'), ('EvTimes', 'Int'),
             ('EvAfter', 'Int'), ('EvSingle', 'Bool'), ('EvStart', 'Int'), ('EvSecs', 'Float')]
THING_KIND = {'ref': 1, 'self': 2, 'player': 3, 'who': 4, 'linked': 5}


def _row():
    return {'Op': 0, 'J': -1, 'Neg': False, 'Cmp': 0, 'A': 0, 'B': 0, 'K1': 0, 'K2': 0, 'F': 0.0, 'T1': '', 'T2': '',
            'T3': '', 'S': ''}


def _fill(row, fields, b):
    """Lay a block's fields into a row's slots: things -> K1/T1 then K2/T2 (a linked thing's keyword in its T), the one
    record -> T3, ints -> A then B, a float -> F, a comparison -> Cmp, text -> S, a tick -> B."""
    things, ints = 0, 0
    for name, kind in fields:
        v = b.get(name)
        if kind in ('thing', 'actor'):
            things += 1
            if things > 2:
                raise BlocksError('A block holds two things at most.')
            v = v or {}
            row['K%d' % things] = THING_KIND.get(v.get('t'), 0)
            row['T%d' % things] = v.get('k', '') if v.get('t') == 'ref' else v.get('kw', '') if v.get('t') == 'linked' else ''
        elif kind.startswith('form:'):
            row['T3'] = v or ''
        elif kind == 'int':
            ints += 1
            row['A' if ints == 1 else 'B'] = int(v or 0)
        elif kind == 'float':
            row['F'] = float(v or 0)
        elif kind == 'cmp':
            row['Cmp'] = CMP.index(v) if v in CMP else 0
        elif kind == 'text':
            row['S'] = str(v or '')
        elif kind == 'bool':
            row['B'] = 1 if v else 0


def rows_of(stack, host='ref'):
    """(rows, events): the stack laid out for SkyforgeBlocks<Kind>1. Jumps only ever go forward, so a run always ends."""
    rows, evs = [], []

    def emit(r):
        rows.append(r)
        return len(rows) - 1

    def blocks(bs):
        for b in bs:
            op = b.get('op')
            if op == 'if':
                checks = b.get('checks') or []
                jumps_true, jumps_false = [], []
                for n, c in enumerate(checks):
                    r = _row()
                    last = n == len(checks) - 1
                    r['Op'] = OP_IFTRUE if (b.get('any') and not last) else OP_IF
                    r['A'] = CHECKS[c['k']][0] if c.get('k') in CHECKS else 0
                    _fill_check(r, c)
                    r['Neg'] = bool(c.get('not'))
                    (jumps_true if r['Op'] == OP_IFTRUE else jumps_false).append(emit(r))
                for j in jumps_true:
                    rows[j]['J'] = len(rows)
                blocks(b.get('do') or [])
                if b.get('else'):
                    jend = emit(dict(_row(), Op=OP_JUMP))
                    for j in jumps_false:
                        rows[j]['J'] = len(rows)
                    blocks(b['else'])
                    rows[jend]['J'] = len(rows)
                else:
                    for j in jumps_false:
                        rows[j]['J'] = len(rows)
            elif op == 'menu':
                r = _row()
                r['Op'], r['T3'] = OP_MENU, b.get('msg') or ''
                emit(r)
                for k, ch in enumerate(b.get('choices') or []):
                    r = _row()
                    r['Op'], r['A'], r['B'] = OP_IF, 29, k        # (check 29: the message box answer is k)
                    j = emit(r)
                    blocks(ch or [])
                    rows[j]['J'] = len(rows)
            elif op == 'gold':
                n = int(b.get('n') or 0)
                r = _row()
                r['Op'] = OPS['give' if n > 0 else 'take'][0]
                _fill(r, OPS['give'][2], {'who': b.get('who') or {'t': 'player'}, 'item': GOLD, 'n': abs(n)})
                emit(r)
            elif op in OPS:
                r = _row()
                r['Op'] = OPS[op][0]
                _fill(r, OPS[op][2], b)
                if op == 'hour':
                    r['T3'] = GAME_HOUR
                emit(r)
            else:
                raise BlocksError('Unknown block: %s' % op)

    for ev in (stack or {}).get('events') or []:
        w = ev.get('when')
        who = ev.get('who') or {}
        often = ev.get('often') or {}
        evs.append({'EvCode': EVENTS[w][0] if w in EVENTS else 0, 'EvWho': WHO.get(who.get('k', 'player'), 1),
                    'EvWhoThing': who.get('x') or '', 'EvOften': OFTEN.get(often.get('k', 'every'), 0),
                    'EvTimes': int(often.get('n') or 0), 'EvAfter': AFTER.get(often.get('after', ''), 0),
                    'EvSingle': bool(often.get('single')), 'EvStart': len(rows),
                    'EvSecs': float(ev.get('secs') or 0)})
        blocks(ev.get('do') or [])
        emit(_row())                                        # (Op 0: the end of this stack)
    return rows, evs


def _fill_check(r, c):
    k = c.get('k')
    if k not in CHECKS:
        return
    _fill(r, CHECKS[k][2], c)
    if k == 'hour':
        r['T3'] = GAME_HOUR


def vmad_script(stack, host='ref'):
    """The shipped script's entry for a VMAD (vmad.py's shape): the rows and events as array properties, the stack as
    JSON. Object values are [key, '', -1]."""
    rows, evs = rows_of(expand(stack), host)
    if len(rows) > MAX_ROWS:
        raise BlocksError('Too many blocks: %d rows, at most %d.' % (len(rows), MAX_ROWS))
    props = []
    t_arr = {'Int': 13, 'Float': 14, 'Bool': 15, 'Form': 11, 'String': 12}

    def val(t, x):
        return [x, '', -1] if t == 'Form' else x

    short = {v: k for k, v in SLOT.items()}
    for name, t in ROW_ARRAYS:
        props.append({'name': name, 'type': t_arr[t], 'status': 1, 'value': [val(t, r[short[name]]) for r in rows]})
    for name, t in EV_ARRAYS:
        props.append({'name': name, 'type': t_arr[t], 'status': 1, 'value': [val(t, e[name]) for e in evs]})
    props.append({'name': 'Blocks', 'type': 2, 'status': 1, 'value': dump(stack)})
    return {'name': HOSTS[host]['script'], 'status': 0, 'props': props}


def dump(stack):
    return json.dumps(stack, separators=(',', ':'), sort_keys=True)


def load(text):
    try:
        st = json.loads(text)
    except (TypeError, ValueError):
        return None
    return st if isinstance(st, dict) and isinstance(st.get('events'), list) else None


def stack_of_vmad(v):
    """(host, stack) of a VMAD's Skyforge blocks (either engine), or (None, None)."""
    for s in (v or {}).get('scripts') or []:
        for p in s.get('props') or []:
            if p.get('name') in ('Blocks', 'SkyforgeBlocks') and p.get('type') == 2:
                st = load(p.get('value'))
                if st is not None:
                    host = next((h for h, d in HOSTS.items() if d['script'].lower() == s['name'].lower()), st.get('host'))
                    return host, st
    return None, None


# ---------- the shipped scripts (compiled once here; never edited once shipped: a change is a new …2) ----------
_THING_FN = '''
ObjectReference Function Thing(Int k, Form t, ObjectReference akWho)
	If k == 1
		Return t as ObjectReference
	ElseIf k == 2
		Return Me()
	ElseIf k == 3
		Return Game.GetPlayer()
	ElseIf k == 4
		Return akWho
	ElseIf k == 5
		ObjectReference m = Me()
		If m
			Return m.GetLinkedRef(t as Keyword)
		EndIf
	EndIf
	Return None
EndFunction

Bool Function Compare(Float afX, Int aiCmp, Float afY)
	If aiCmp == 0
		Return afX == afY
	ElseIf aiCmp == 1
		Return afX != afY
	ElseIf aiCmp == 2
		Return afX > afY
	ElseIf aiCmp == 3
		Return afX >= afY
	ElseIf aiCmp == 4
		Return afX < afY
	EndIf
	Return afX <= afY
EndFunction
'''


def _interp_expr(fields, template, i='i'):
    """A Papyrus template with its fields as the row's slots (things via Thing(), records cast from T3)."""
    things, ints = 0, 0
    sub = {}
    for name, kind in fields:
        if kind in ('thing', 'actor'):
            things += 1
            e = 'Thing(Kind%d[%s], Form%d[%s], akWho)' % (things, i, things, i)
            sub[name] = '(%s as Actor)' % e if kind == 'actor' else e
        elif kind.startswith('form:'):
            sub[name] = '(Form3[%s] as %s)' % (i, kind[5:])
        elif kind == 'int':
            ints += 1
            sub[name] = ('IntA[%s]' if ints == 1 else 'IntB[%s]') % i
        elif kind == 'float':
            sub[name] = 'Num[%s]' % i
        elif kind == 'text':
            sub[name] = 'Text[%s]' % i
        elif kind == 'bool':
            sub[name] = '(IntB[%s] != 0)' % i
        elif kind == 'cmp':
            sub[name] = 'CMP'
    sub['hour'] = '(Form3[%s] as GlobalVariable)' % i
    return sub


def _compare_call(expr):
    """'x {cmp} y' -> Compare(x, Cmp[i], y)."""
    m = re.match(r'^(.*) \{cmp\} (.*)$', expr)
    return 'Compare(%s, Cmps[i], %s)' % (m.group(1), m.group(2)) if m else expr


def interp_source(host):
    """SkyforgeBlocks<Kind>1: the script that runs a stack laid out as rows (rows_of)."""
    h = HOSTS[host]
    lines = ['Scriptname %s extends %s Hidden' % (h['script'], h['extends']),
             '{Made by Skyforge for Blocks: runs the blocks laid out in the properties below. Never edit this script:',
             'every mod made with Skyforge ships the same file. A change of behaviour is a new script with a new name.}', '']
    for name, t in ROW_ARRAYS + EV_ARRAYS:
        lines.append('%s[] Property %s Auto' % (t, name))
    lines += ['String Property Blocks Auto', '{the blocks as Skyforge shows them (JSON): not used in the game}', '',
              'Int[] Fired', 'Bool[] Busy', '',
              'ObjectReference Function Me()', '\tReturn %s' % h['me'], 'EndFunction', '']
    # (events: each calls Handle with its code and who did it)
    seen = {}
    for name, (code, _l, sig, who, hosts, _trig) in EVENTS.items():
        if host not in hosts:
            continue
        seen.setdefault(sig, []).append((name, code, who))
    for sig, items in seen.items():
        lines.append('Event %s' % sig)
        for name, code, who in items:
            g = EVENT_GUARD.get(name)
            call = 'Handle(%d, %s)' % (code, who or 'None')
            if g:
                lines += ['\tIf %s' % g, '\t\t' + call, '\tEndIf']
            else:
                lines.append('\t' + call)
            if name in ('timer', 'hours'):
                lines.append('\tSchedule(%d)' % code)
        lines += ['EndEvent', '']
    if host != 'effect':
        lines += ['Event OnInit()', '\tSchedule(16)', '\tSchedule(17)', 'EndEvent', '']
    lines += ['''Function Schedule(Int code)
	Int e = 0
	While EvCode && e < EvCode.Length
		If EvCode[e] == code && EvSecs[e] > 0.0
			If code == 16
				RegisterForSingleUpdate(EvSecs[e])
			Else
				RegisterForSingleUpdateGameTime(EvSecs[e])
			EndIf
			Return
		EndIf
		e += 1
	EndWhile
EndFunction

Function Handle(Int code, ObjectReference akWho)
	Int e = 0
	While EvCode && e < EvCode.Length
		If EvCode[e] == code
			Run(e, akWho, code)
		EndIf
		e += 1
	EndWhile
EndFunction

Bool Function WhoFits(Int e, ObjectReference akWho, Int code)
	Int w = EvWho[e]
	Actor player = Game.GetPlayer()
	Actor who = akWho as Actor
	Bool inside = code == 2 || code == 3
	If NOWHO
		Return True
	EndIf
	If w == 1
		Return akWho == player
	ElseIf w == 2
		Return akWho == player || (who && who.IsPlayerTeammate())
	ElseIf w == 3
		Return akWho != player && (!inside || (who && !who.IsDead()))
	ElseIf w == 4
		Return akWho == (EvWhoThing[e] as ObjectReference)
	ElseIf w == 5
		Return who && who.IsInFaction(EvWhoThing[e] as Faction)
	EndIf
	Return !inside || (who && !who.IsDead())
EndFunction

Function Run(Int e, ObjectReference akWho, Int code)
	If !WhoFits(e, akWho, code)
		Return
	EndIf
	If !Fired
		Fired = new Int[16]
		Busy = new Bool[16]
	EndIf
	If (EvOften[e] == 1 && Fired[e] >= 1) || (EvOften[e] == 2 && Fired[e] >= EvTimes[e])
		Return
	EndIf
	If EvSingle[e] && Busy[e]
		Return
	EndIf
	Busy[e] = True
	Fired[e] = Fired[e] + 1
	Int i = EvStart[e]
	Int choice = -1
	While i >= 0 && i < Ops.Length && Ops[i] != 0
		Int o = Ops[i]
		If o == 1
			i = Jumps[i]
		ElseIf o == 2
			If Check(i, akWho, choice) == Nots[i]
				i = Jumps[i]
			Else
				i += 1
			EndIf
		ElseIf o == 4
			If Check(i, akWho, choice) != Nots[i]
				i = Jumps[i]
			Else
				i += 1
			EndIf
		ElseIf o == 3
			choice = (Form3[i] as Message).Show()
			i += 1
		Else
			Act(i, akWho)
			i += 1
		EndIf
	EndWhile
	Busy[e] = False
	ObjectReference m = Me()
	If m && EvAfter[e] >= 1
		m.Disable()
		If EvAfter[e] == 2
			m.Delete()
		EndIf
	EndIf
EndFunction
''']
    nowho = ' || '.join('code == %d' % c for c, _l, _s, w, hs, _t in EVENTS.values() if not w and host in hs) or 'False'
    lines[-1] = lines[-1].replace('NOWHO', nowho)
    # (Check: one ElseIf a check)
    lines.append('Bool Function Check(Int i, ObjectReference akWho, Int choice)')
    lines.append('\tInt c = IntA[i]')
    first = True
    for name, (code, _l, fields, expr) in CHECKS.items():
        sub = _interp_expr(fields, expr)
        e = _compare_call(expr) if '{cmp}' in expr else expr
        body = e.format(**sub)
        lines.append('\t%s c == %d' % ('If' if first else 'ElseIf', code))
        lines.append('\t\tReturn %s' % body)
        first = False
    lines += ['\tElseIf c == 29', '\t\tReturn choice == IntB[i]', '\tEndIf', '\tReturn False', 'EndFunction', '']
    # (Act: one ElseIf an action)
    lines.append('Function Act(Int i, ObjectReference akWho)')
    lines.append('\tInt o = Ops[i]')
    first = True
    for name, (code, _l, fields, stmt) in OPS.items():
        sub = _interp_expr(fields, stmt)
        body = stmt.format(**sub)
        lines.append('\t%s o == %d' % ('If' if first else 'ElseIf', code))
        for ln in body.split('\n'):
            lines.append('\t\t' + ln.replace('    ', '\t'))
        first = False
    lines += ['\tEndIf', 'EndFunction']
    lines.append(_THING_FN)
    return '\n'.join(lines) + '\n'


def shipped():
    """{name: (pex, psc)} of the shipped block scripts that were built."""
    import flowscripts
    import os
    out = {}
    for n in SHIPPED:
        pex, psc = os.path.join(flowscripts.HERE, n + '.pex'), os.path.join(flowscripts.HERE, n + '.psc')
        if os.path.isfile(pex):
            out[n] = (pex, psc)
    return out


def build(data_dir, out_dir=None, only=None):
    """Compile the shipped block scripts with the CK's compiler (development only: the game's sources read out of
    Scripts.zip into a temp folder; nothing written into the game). out_dir None: into app/data/scripts. Returns
    {name: size} or raises with the compiler's errors."""
    import os
    import shutil
    import tempfile
    import zipfile
    import flowscripts
    import hostos
    import scripts
    dest = out_dir or flowscripts.HERE
    tmp = tempfile.mkdtemp(prefix='skyforge-blocks-')
    try:
        src = os.path.join(tmp, 'src')
        os.makedirs(src)
        with zipfile.ZipFile(hostos.ci_join(data_dir, 'Scripts.zip')) as z:
            for n in z.namelist():
                if n.lower().endswith(('.psc', '.flg')):
                    z.extract(n, tmp)
        game_src = next(os.path.join(r, '') for r, _d, fs in os.walk(tmp) if 'TESV_Papyrus_Flags.flg' in fs)
        os.makedirs(dest, exist_ok=True)
        got = {}
        for host, h in HOSTS.items():
            name = h['script']
            if only and name not in only:
                continue
            with open(os.path.join(src, name + '.psc'), 'w', encoding='latin-1', newline='\r\n') as f:
                f.write(interp_source(host))
            r = scripts.compile(name, data_dir, extra_imports=[src, game_src], out_dir=os.path.join(tmp, 'out'))
            if not r['ok']:
                raise BlocksError('%s: %s' % (name, r['errors'] or r['log'][-800:]))
            with open(r['pex'], 'rb') as f:
                pex = scripts.anonymous(f.read(), when=0)      # (no maker's names, no time: the same bytes every build)
            with open(os.path.join(dest, name + '.pex'), 'wb') as f:
                f.write(pex)
            shutil.copyfile(os.path.join(src, name + '.psc'), os.path.join(dest, name + '.psc'))
            got[name] = os.path.getsize(os.path.join(dest, name + '.pex'))
        return got
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------- the Papyrus engine (and the Code view): a stack as an ordinary script ----------
_RESERVED = {'as', 'auto', 'autoreadonly', 'bool', 'else', 'elseif', 'endevent', 'endfunction', 'endif', 'endproperty',
             'endstate', 'endwhile', 'event', 'extends', 'false', 'float', 'function', 'global', 'if', 'import', 'int',
             'length', 'native', 'new', 'none', 'parent', 'property', 'return', 'scriptname', 'self', 'state', 'string',
             'true', 'while', 'akwho', 'player', 'game', 'debug', 'utility', 'actor', 'objectreference', 'quest', 'form',
             'sound', 'message', 'spell', 'faction', 'scene', 'globalvariable', 'keyword', 'location', 'magiceffect',
             'referencealias', 'activemagiceffect', 'math', 'trigger'}


def _num(v, as_float=False):
    if as_float:
        f = float(v or 0)
        return ('%.4f' % f).rstrip('0').rstrip('.') + ('' if '.' in ('%.4f' % f).rstrip('0').rstrip('.') else '.0')
    return str(int(v or 0))


def _text(v):
    return '"%s"' % str(v or '').replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


class _Writer:
    def __init__(self, host, label_of):
        self.host, self.label_of = host, label_of or (lambda k: '')
        self.props = {}            # name -> (Papyrus type, key)
        self.by_key = {}
        self.vars = []
        self.me = HOSTS[host]['me']
        self.n = 0
        self.blanks, self.blank_names, self.blank_types = [], {}, {}

    def prop(self, key, ptype):
        if (key, ptype) in self.by_key:
            return self.by_key[(key, ptype)]
        base = re.sub(r'[^A-Za-z0-9_]', '', self.label_of(key) or '') or ptype + key.split(':')[-1]
        if not re.match(r'[A-Za-z_]', base):
            base = 'X' + base
        name, i = base, 2
        while name.lower() in _RESERVED or name.lower() in {p.lower() for p in self.props}:
            name = '%s%d' % (base, i)
            i += 1
        self.props[name] = (ptype, key)
        self.by_key[(key, ptype)] = name
        return name

    def thing(self, v, actor=False):
        v = v or {}
        t = v.get('t')
        if t == 'self':
            e = self.me
        elif t == 'player':
            e = 'Game.GetPlayer()'
        elif t == 'who':
            e = 'akWho'
        elif t == 'linked':
            e = '%s.GetLinkedRef(%s)' % (self.me, self.prop(v['kw'], 'Keyword') if v.get('kw') else '')
        else:
            e = self.prop(v.get('k') or '', 'ObjectReference')
        return '(%s as Actor)' % e if actor and t != 'player' else e

    def blank(self, v, kind):
        bid = v['blank']
        d = next((x for x in self.blanks if x['id'] == bid), {'label': bid})
        ptype = 'ObjectReference' if kind in ('thing', 'actor') else kind[5:] if kind.startswith('form:') else \
            {'int': 'Int', 'float': 'Float', 'text': 'String', 'bool': 'Bool'}.get(kind, 'Form')
        if bid not in self.blank_names:
            base = re.sub(r'[^A-Za-z0-9_]', '', d.get('label') or '') or 'Blank'
            name, i = base, 2
            while name.lower() in _RESERVED or name.lower() in {p.lower() for p in self.props} | \
                    {n.lower() for n in self.blank_names.values()}:
                name = '%s%d' % (base, i)
                i += 1
            self.blank_names[bid] = name
            self.blank_types[bid] = ptype
        n = self.blank_names[bid]
        return '(%s as Actor)' % n if kind == 'actor' else n

    def fields(self, fields, b):
        sub = {}
        for name, kind in fields:
            v = b.get(name)
            if isinstance(v, dict) and set(v) == {'blank'}:
                sub[name] = self.blank(v, kind)
                continue
            if kind in ('thing', 'actor'):
                sub[name] = self.thing(v, kind == 'actor')
            elif kind.startswith('form:'):
                sub[name] = self.prop(v or '', kind[5:])
            elif kind == 'int':
                sub[name] = _num(v)
            elif kind == 'float':
                sub[name] = _num(v, True)
            elif kind == 'text':
                sub[name] = _text(v)
            elif kind == 'bool':
                sub[name] = 'True' if v else 'False'
            elif kind == 'cmp':
                sub[name] = v if v in CMP else '=='
        return sub

    def check(self, c):
        code, _l, fields, expr = CHECKS[c['k']]
        sub = self.fields(fields, c)
        if '{hour}' in expr:
            sub['hour'] = self.prop(GAME_HOUR, 'GlobalVariable')
        e = expr.format(**sub)
        return '!(%s)' % e if c.get('not') else e

    def blocks(self, bs, ind):
        out = []
        p = '    ' * ind
        for b in bs:
            op = b.get('op')
            if op == 'if':
                checks = [self.check(c) for c in b.get('checks') or [] if c.get('k') in CHECKS] or ['False']
                joint = ' || ' if b.get('any') else ' && '
                out.append(p + 'If ' + joint.join(('(%s)' % x if len(checks) > 1 else x) for x in checks))
                out += self.blocks(b.get('do') or [], ind + 1)
                if b.get('else'):
                    out.append(p + 'Else')
                    out += self.blocks(b['else'], ind + 1)
                out.append(p + 'EndIf')
            elif op == 'menu':
                self.n += 1
                var = 'choice%d' % self.n
                out.append(p + 'Int %s = %s.Show()' % (var, self.prop(b.get('msg') or '', 'Message')))
                chs = b.get('choices') or []
                for k, ch in enumerate(chs):
                    out.append(p + ('If' if k == 0 else 'ElseIf') + ' %s == %d' % (var, k))
                    out += self.blocks(ch or [], ind + 1)
                if chs:
                    out.append(p + 'EndIf')
            elif op == 'gold':
                n = int(b.get('n') or 0)
                who = self.thing(b.get('who') or {'t': 'player'})
                out.append(p + '%s.%s(%s, %d)' % (who, 'AddItem' if n > 0 else 'RemoveItem', self.prop(GOLD, 'MiscObject'), abs(n)))
            elif op in OPS:
                code, _l, fields, stmt = OPS[op]
                for ln in stmt.format(**self.fields(fields, b)).split('\n'):
                    out.append(p + ln)
        return out


def script_name(plugin, edid):
    """SF_<plugin>_<editor ID or form ID>: the Papyrus engine's script for one thing."""
    clean = lambda s: re.sub(r'[^A-Za-z0-9_]', '', s or '')
    return ('SF_%s_%s' % (clean(plugin.rsplit('.', 1)[0])[:24], clean(edid)[:60]))[:120]


def papyrus(stack, host, name, label_of=None):
    """(source, props): the stack as an ordinary Papyrus script named name, and its properties {name: (type, key)} to
    fill in the VMAD. The stack rides along in SkyforgeBlocks so it opens again as blocks."""
    w = _Writer(host, label_of)
    w.blanks = ((stack or {}).get('reusable') or {}).get('blanks') or []
    h = HOSTS[host]
    funcs, events = [], {}
    for i, ev in enumerate((stack or {}).get('events') or []):
        when = ev.get('when')
        if when not in EVENTS:
            continue
        code, _l, sig, who_expr, _hosts, trigger = EVENTS[when]
        who = (ev.get('who') or {}).get('k', 'player')
        often = ev.get('often') or {}
        body = ['Function Stack%d(ObjectReference akWho)' % i]
        cond = None
        if who_expr and who_expr != 'Game.GetPlayer()':
            living = '(akWho as Actor) && !(akWho as Actor).IsDead()'
            cond = {'player': 'akWho == Game.GetPlayer()',
                    'allies': 'akWho == Game.GetPlayer() || ((akWho as Actor) && (akWho as Actor).IsPlayerTeammate())',
                    'notplayer': 'akWho != Game.GetPlayer()' + (' && ' + living if trigger else ''),
                    'person': 'akWho == %s' % (w.prop((ev.get('who') or {}).get('x') or '', 'ObjectReference')
                                              if who == 'person' else ''),
                    'faction': '(akWho as Actor) && (akWho as Actor).IsInFaction(%s)' % (
                        w.prop((ev.get('who') or {}).get('x') or '', 'Faction') if who == 'faction' else ''),
                    'anyone': living if trigger else None}.get(who)
        if cond:
            body += ['    If !(%s)' % cond, '        Return', '    EndIf']
        k = often.get('k', 'every')
        if k == 'once':
            w.vars.append('Bool done%d' % i)
            body += ['    If done%d' % i, '        Return', '    EndIf', '    done%d = True' % i]
        elif k == 'times':
            w.vars.append('Int count%d' % i)
            body += ['    If count%d >= %d' % (i, int(often.get('n') or 0)), '        Return', '    EndIf',
                     '    count%d += 1' % i]
        if often.get('single'):
            w.vars.append('Bool busy%d' % i)
            body += ['    If busy%d' % i, '        Return', '    EndIf', '    busy%d = True' % i]
        body += w.blocks(ev.get('do') or [], 1)
        if often.get('single'):
            body.append('    busy%d = False' % i)
        if often.get('after') in ('off', 'delete'):
            body.append('    %s.Disable()' % w.me)
            if often['after'] == 'delete':
                body.append('    %s.Delete()' % w.me)
        body.append('EndFunction')
        funcs.append('\n'.join(body))
        call = 'Stack%d(%s)' % (i, who_expr or 'None')
        g = EVENT_GUARD.get(when)
        lines = ['    If %s' % g, '        ' + call, '    EndIf'] if g else ['    ' + call]
        if when in ('timer', 'hours'):
            reg = 'RegisterForSingleUpdate' if when == 'timer' else 'RegisterForSingleUpdateGameTime'
            lines.append('    %s(%s)' % (reg, _num(ev.get('secs'), True)))
            start = 'OnEffectStart(Actor akTarget, Actor akCaster)' if host == 'effect' else 'OnInit()'
            events.setdefault(start, []).append('    %s(%s)' % (reg, _num(ev.get('secs'), True)))
        events.setdefault(sig, []).extend(lines)
    out = ['Scriptname %s extends %s' % (name, h['extends']),
           '{Made by Skyforge from blocks. Edit the blocks, not this text: the blocks are kept in SkyforgeBlocks.}', '']
    for pname, (ptype, _key) in sorted(w.props.items(), key=lambda x: x[0].lower()):
        out.append('%s Property %s Auto' % (ptype, pname))
    for bid, pname in w.blank_names.items():
        out.append('%s Property %s Auto  ; (a blank: each thing fills its own)' % (w.blank_types[bid], pname))
    out.append('String Property SkyforgeBlocks Auto Hidden')
    out += [''] + w.vars + ([''] if w.vars else [])
    for sig, lines in events.items():
        out += ['Event %s' % sig] + lines + ['EndEvent', '']
    out += [f + '\n' for f in funcs]
    props = dict(w.props)
    fills = (stack or {}).get('fills') or {}
    for bid, pname in w.blank_names.items():
        props[pname] = ('blank:' + w.blank_types[bid], fills.get(bid))
    return '\n'.join(out).rstrip() + '\n', props


def papyrus_vmad(stack, host, name, props):
    """The VMAD entry of a Papyrus-engine script: its record properties filled, the stack in SkyforgeBlocks."""
    out = []
    for p, (t, key) in sorted(props.items()):
        if key in (None, '', {}):
            continue
        if t.startswith('blank:'):
            pt = t[6:]
            if isinstance(key, dict):                               # (a thing)
                if key.get('t') == 'ref' and key.get('k'):
                    out.append({'name': p, 'type': 1, 'status': 1, 'value': [key['k'], '', -1]})
            elif pt in ('Int', 'Float', 'String', 'Bool'):
                out.append({'name': p, 'type': {'Int': 3, 'Float': 4, 'String': 2, 'Bool': 5}[pt], 'status': 1, 'value': key})
            else:
                out.append({'name': p, 'type': 1, 'status': 1, 'value': [key, '', -1]})
        else:
            out.append({'name': p, 'type': 1, 'status': 1, 'value': [key, '', -1]})
    out.append({'name': 'SkyforgeBlocks', 'type': 2, 'status': 1, 'value': dump(stack)})
    return {'name': name, 'status': 0, 'props': out}


def compile_check(text, name, data_dir):
    """Compile a script in a temp folder only (nothing written into Data): [] when it compiles, else the errors."""
    import os
    import shutil
    import tempfile
    import zipfile
    import hostos
    import scripts
    tmp = tempfile.mkdtemp(prefix='skyforge-blockscheck-')
    try:
        src = os.path.join(tmp, 'src')
        os.makedirs(src)
        with zipfile.ZipFile(hostos.ci_join(data_dir, 'Scripts.zip')) as z:
            for n in z.namelist():
                if n.lower().endswith(('.psc', '.flg')):
                    z.extract(n, tmp)
        game_src = next(os.path.join(r, '') for r, _d, fs in os.walk(tmp) if 'TESV_Papyrus_Flags.flg' in fs)
        with open(os.path.join(src, name + '.psc'), 'w', encoding='latin-1', newline='\r\n') as f:
            f.write(text)
        r = scripts.compile(name, data_dir, extra_imports=[src, game_src], out_dir=os.path.join(tmp, 'out'))
        return [] if r['ok'] else (r['errors'] or [{'text': r['log'][-800:]}])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------- Make reusable: blanks filled per thing ----------
# A reusable stack: stack['reusable'] = {'name': N, 'blanks': [{'id', 'label', 'kind'}]}; a field holding {'blank': id}
# takes that thing's own fill, stack['fills'] = {id: value}. Everything else is shared by every thing that has it.
def make_reusable(stack, name, label_of=None):
    """The stack with each placed thing in it turned into a blank (the things it had become this thing's fills).
    Records, numbers and text stay shared; any field can be made a blank by hand ({'blank': id} + a blanks entry)."""
    import copy
    st = copy.deepcopy(stack)
    label_of = label_of or (lambda k: k)
    blanks, fills, by_value = [], {}, {}

    def blank(value, kind, hint):
        key = json.dumps(value, sort_keys=True)
        if key not in by_value:
            bid = 'b%d' % (len(blanks) + 1)
            lab = re.sub(r'[^A-Za-z0-9_]', '', label_of(value['k'] if isinstance(value, dict) else value) or '') or hint
            blanks.append({'id': bid, 'label': lab, 'kind': kind})
            fills[bid] = value
            by_value[key] = bid
        return {'blank': by_value[key]}

    def fields_of(b):
        if b.get('op') in OPS:
            return OPS[b['op']][2]
        if b.get('k') in CHECKS:
            return CHECKS[b['k']][2]
        return []

    def walk(bs):
        for b in bs:
            for c in b.get('checks') or []:
                visit(c)
            visit(b)
            walk(b.get('do') or [])
            walk(b.get('else') or [])
            for ch in b.get('choices') or []:
                walk(ch or [])

    def visit(b):
        for fname, kind in fields_of(b):
            v = b.get(fname)
            if kind in ('thing', 'actor') and isinstance(v, dict) and v.get('t') == 'ref' and v.get('k'):
                b[fname] = blank(v, 'thing', fname.capitalize())
    for ev in st.get('events') or []:
        walk(ev.get('do') or [])
    st['reusable'] = {'name': name, 'blanks': blanks}
    st['fills'] = fills
    return st


def expand(stack):
    """The stack with its blanks filled from its fills (what a thing's blocks actually do)."""
    if not (stack or {}).get('reusable'):
        return stack
    fills = stack.get('fills') or {}

    def sub(x):
        if isinstance(x, dict):
            if set(x) == {'blank'}:
                return fills.get(x['blank'])
            return {k: sub(v) for k, v in x.items() if k not in ('reusable', 'fills')}
        if isinstance(x, list):
            return [sub(v) for v in x]
        return x
    return sub(stack)


def shared(stack):
    """What every thing with this reusable stack has in common (fills left out): equal for two things = same blocks."""
    return {k: v for k, v in (stack or {}).items() if k != 'fills'}


def with_shared(mine, new_shared):
    """This thing's stack after the shared blocks changed: the new blocks, its own fills kept (new blanks unfilled)."""
    import copy
    st = copy.deepcopy(new_shared)
    have = (mine or {}).get('fills') or {}
    st['fills'] = {b['id']: have[b['id']] for b in st['reusable']['blanks'] if b['id'] in have}
    return st

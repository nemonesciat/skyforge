"""Quests on the world map, the Story Manager tree, scenes as they play.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import struct

import schema
import storymanager
import tes4

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- quests on the world map: where a quest's aliases point ----------
_placed = {}        # {id(GD): {base: [placed references]}} for people (ACHR), built when first asked


def _placed_people():
    if id(S.GD) not in S._placed:
        S._placed.clear()
        idx = S._placed[id(S.GD)] = {}
        for ref in S.GD.ref_cell:
            i, rec = S.GD.forms[ref]
            if rec.tag == 'ACHR':
                b = S.GD.plugins[i].fields(rec).get('NAME')
                if b and len(b) == 4:
                    idx.setdefault(S.GD.to_global(i, struct.unpack('<I', b)[0]), []).append(ref)
    return S._placed[id(S.GD)]


def _where_ref(ref):
    """{world, p: [x, y]} for a reference outside, or {inside: the cell's name} for one in an interior."""
    cell = S.GD.ref_cell.get(ref)
    if cell is None:
        return None
    world = S.GD.ext_cells.get(cell)
    if world is None:
        world = next((w for w, c in S.GD.world_persistent.items() if c == cell), None)
    st = S._game_state(S.GD.key(ref))
    if world is None:
        return {'inside': S.GD.name(cell) or S.GD.edid(cell), 'cell': S.GD.key(cell)}
    return {'world': S.GD.key(world), 'p': st['p'][:2]}


def story_tree():
    """The Story Manager (storymanager.py) as the load order has it with the unsaved changes laid over, new nodes
    too; and the plugin's own quests (made in it, or new), which a quest node can be given."""
    key_of = lambda v: S._rkey(v) if v >> 24 == S.NEW_TOP or v in S.GD.forms else ''
    nodes = []
    for f, (_i, rec) in S.GD.forms.items():
        if rec.tag in storymanager.TYPES:
            k = S.GD.key(f)
            ch = S.ED.records.get('%' + k)
            fields = S._global_fields(f)
            if ch:
                fields = schema.apply(rec.tag, fields, ch, lambda x: S._rfid(x) if x else 0, lambda t: t.encode('utf-8') + b'\0')
            nodes.append(storymanager.node(k, rec.tag, S.GD.edid(f), fields, key_of, S._rec_name))
    for k, e in S.ED.records.items():
        if '_from' in e and e.get('_type') in storymanager.TYPES:
            fields = schema.apply(e['_type'], S._global_fields(S.GD.from_key(e['_from'])), e, lambda x: S._rfid(x) if x else 0,
                                  lambda t: t.encode('utf-8') + b'\0')
            nodes.append(storymanager.node(k[1:], e['_type'], e.get('EDID', ''), fields, key_of, S._rec_name))
    return dict(storymanager.tree(nodes), quests=S.story_quests())


def story_quests():
    """The plugin's own quests (made in it, then new ones): what a quest node can be given from the tree."""
    quests = [[k[1:], e.get('EDID', '')] for k, e in S.ED.records.items() if '_from' in e and e.get('_type') == 'QUST']
    if S.ACTIVE:
        own = S.ACTIVE.lower() + ':'
        quests = sorted([S.GD.key(f), S.GD.edid(f) or S._rec_name(f)] for f, (_i, rec) in S.GD.forms.items()
                        if rec.tag == 'QUST' and S.GD.key(f).lower().startswith(own)) + quests
    return quests


def quest_map(key):
    """Pins for a quest's aliases: a forced reference where it stands, a unique actor where they're placed, a
    location at its map marker; each objective's map markers name the objective. {'pins': [{label, alias, world, p}
    or {label, alias, inside}], 'none': aliases that can't be placed (filled by conditions, events…)}."""
    plain = {p['path']: p for p in S.record_plain(key)}
    aliases = plain['ALST']['value'] if 'ALST' in plain else []
    objectives = plain['QOBJ']['value'] if 'QOBJ' in plain else []
    marks = {}
    for ob in objectives:
        for tg in ob['targets']:
            marks.setdefault(tg['alias'], []).append(ob['text'] or 'Objective %d' % ob['index'])
    pins, none = [], []
    for a in aliases:
        what = (a.get('f') or {}).get('what')
        refs = []
        if a['fill'] == 'forced' and what:
            refs = [S.GD.from_key(what[0])]
        elif a['fill'] == 'unique' and what and not what[0].startswith('+'):
            refs = S._placed_people().get(S.GD.from_key(what[0]), [])[:3]
        elif a['fill'] == 'location' and what and not what[0].startswith('+'):
            mn = S.GD.fields(S.GD.from_key(what[0])).get('MNAM')
            if mn and len(mn) == 4:
                i = S.GD.forms[S.GD.from_key(what[0])][0]
                refs = [S.GD.to_global(i, struct.unpack('<I', mn)[0])]
        got = [w for w in (S._where_ref(r) for r in refs if r in S.GD.forms) if w]
        if not got:
            none.append({'alias': a['name'] or str(a['id']), 'fill': a['fill']})
        for w in got:
            pins.append(dict(w, alias=a['name'] or str(a['id']), label=(what[1] if what and what[1] else a['name']),
                             objectives=marks.get(a['id'], [])))
    return {'pins': pins, 'none': none}


def scene_outline(key):
    """A scene read as it plays: its quest, the actors (by their alias names), and each phase with what happens in
    it (who says which line, a package, a timer). Read only for now."""
    fid = S.GD.from_key(key)
    i, rec = S.GD.forms[fid]
    fields = list(tes4.iter_subrecords(S.GD.plugins[i].data(rec)))
    g = lambda b: S.GD.to_global(i, struct.unpack('<I', b)[0]) if len(b) == 4 and struct.unpack('<I', b)[0] else 0
    quest = next((g(b) for t, b in fields if t == 'PNAM'), 0)
    # (the record's own PNAM, the last one, is its quest; actions' PNAMs, before it, are packages)
    pnams = [g(b) for t, b in fields if t == 'PNAM']
    quest = pnams[-1] if pnams else 0
    alias_names = {}
    if quest and S.GD.forms.get(quest, (0, None))[1] is not None and S.GD.forms[quest][1].tag == 'QUST':
        for a in next((p['value'] for p in S.record_plain(S.GD.key(quest)) if p['kind'] == 'aliases'), []):
            alias_names[a['id']] = a['name']
    actors, actions, phases = [], [], 0
    cur = None
    in_action = False
    for t, b in fields:
        if t == 'HNAM' and not in_action:
            phases += 0.5                   # (a phase starts and ends with an HNAM)
        elif t == 'ALID' and not in_action:
            actors.append(alias_names.get(struct.unpack('<i', b)[0], 'alias %d' % struct.unpack('<i', b)[0]))
        elif t == 'ANAM':
            if not in_action and len(b) == 2:
                in_action = True
                cur = {'kind': ['says', 'package', 'timer'][struct.unpack('<H', b)[0]] if struct.unpack('<H', b)[0] < 3 else 'action'}
            else:
                in_action = False
                if cur:
                    actions.append(cur)
                cur = None
        elif in_action and cur is not None:
            if t == 'ALID':
                a = struct.unpack('<i', b)[0]
                cur['actor'] = alias_names.get(a, 'alias %d' % a)
            elif t == 'SNAM' and len(b) == 4:
                # (the first SNAM is the phase it starts in; a timer's second SNAM is its seconds (a float), which
                # once overwrote the start: "phase 1,077,936,128" for 3 s, and Export scene scripts then wrote every
                # phase up to it until the PC ran out of memory, 3 Dec 2026)
                if 'start' not in cur:
                    cur['start'] = struct.unpack('<I', b)[0]
                elif cur.get('kind') == 'timer':
                    cur['seconds'] = round(struct.unpack('<f', b)[0], 2)
            elif t == 'ENAM' and len(b) == 4:
                cur['end'] = struct.unpack('<I', b)[0]
            elif t == 'DATA' and len(b) == 4 and g(b):
                topic = g(b)
                lines = []
                for info in list(S.GD.topic_infos.get(topic, {}))[:2]:
                    rows = next((p['value'] for p in S.record_plain(S.GD.key(info)) if p['kind'] == 'responses'), [])
                    lines += [r['text'] for r in rows[:1]]
                cur['topic'] = S.GD.key(topic)
                cur['what'] = ' / '.join(x for x in lines if x) or S.GD.edid(topic)
            elif t == 'PNAM' and g(b):
                cur['what'] = S.GD.edid(g(b))
                cur['package'] = S.GD.key(g(b))
    return {'quest': S.GD.key(quest) if quest else '', 'quest_name': S._rec_name(quest) if quest else '',
            'actors': actors, 'phases': int(phases), 'actions': actions}

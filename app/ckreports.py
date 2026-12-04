"""The Creation Kit's Character and Gameplay menu reports (3 Dec 2026, CK parity): List Neutral Emotion Dialogue, Quest
Voice Asset Totals, Export Relationship Data, Export Scene Scripts, the Idle Animations tree. Read only.

Scope: 'active' = records the active file holds (its own and its overrides, as the CK's lists default to the file being
made), 'all' = the whole load order. Part of the server (server.py binds it: `S` is server.py as it runs)."""
import struct

import tes4

S = None            # (server.py)

MAX_PHASES = 200        # (the game's scenes have at most a few dozen phases)
EMOTIONS = {0: 'Neutral', 1: 'Anger', 2: 'Disgust', 3: 'Fear', 4: 'Sad', 5: 'Happy', 6: 'Surprise', 7: 'Puzzled'}


def bind(server):
    global S
    S = server


def _active_index():
    name = (S.ACTIVE or '').lower()
    return next((i for i, p in enumerate(S.GD.names) if p.lower() == name), None) if name else None


def _scope(scope):
    """(which file index the records must come from, or None for all)."""
    if scope == 'all':
        return None
    i = _active_index()
    if i is None:
        raise ValueError('There is no active file saved yet: choose All loaded files (or save your plugin first).')
    return i


def _of(tag, scope):
    """[(global form ID, file index, record)] of a type, in the scope, winning versions."""
    want = _scope(scope)
    return [(f, i, r) for f, (i, r) in S.GD.forms.items() if r.tag == tag and (want is None or i == want)]


def _subs(i, rec):
    return list(tes4.iter_subrecords(S.GD.plugins[i].data(rec)))


def _quest_of_topic(topic):
    """A topic's quest (DIAL QNAM), as a global form ID, or 0."""
    try:
        i, rec = S.GD.forms[topic]
    except KeyError:
        return 0
    q = S.GD.plugins[i].fields(rec).get('QNAM')
    return S.GD.to_global(i, struct.unpack('<I', q)[0]) if q and len(q) >= 4 and struct.unpack('<I', q)[0] else 0


def _responses(fid, i, rec):
    """[(emotion, value, number, text)] of a response (INFO): its lines in order."""
    out, cur = [], None
    for t, b in _subs(i, rec):
        if t == 'TRDT' and len(b) >= 13:
            emo, val = struct.unpack_from('<II', b)
            cur = [emo, val, b[12], '']
            out.append(cur)
        elif t == 'NAM1' and cur is not None:
            cur[3] = S.GD.text(i, 'INFO', 'NAM1', b, fid)
    return out


def neutral_dialogue(scope='active', limit=5000):
    """Character › List Neutral Emotion Dialogue: lines whose emotion is Neutral (the CK's list of lines nobody gave a
    feeling to, for the face animation and the voice actor). [{key, quest, topic, n, text, value}], the count."""
    rows, total = [], 0
    for fid, i, rec in _of('INFO', scope):
        lines = _responses(fid, i, rec)
        if not lines:
            continue
        topic = S.GD.info_topic.get(fid, 0)
        quest = _quest_of_topic(topic) if topic else 0
        for emo, val, n, text in lines:
            if emo != 0:
                continue
            total += 1
            if len(rows) < limit:
                rows.append({'key': S.GD.key(fid), 'quest': S.GD.edid(quest) if quest else '',
                             'qkey': S.GD.key(quest) if quest else '', 'topic': S.GD.edid(topic) if topic else '',
                             'n': n, 'text': text, 'value': val})
    rows.sort(key=lambda r: (r['quest'].lower(), r['topic'].lower(), r['key'], r['n']))
    return {'rows': rows, 'total': total, 'scope': scope}


def voice_totals(scope='active'):
    """Character › Quest Voice Asset Totals: per quest, its topics, responses and lines (each line is a voice file
    for every voice type that can say it), most lines first."""
    by = {}
    for fid, i, rec in _of('INFO', scope):
        topic = S.GD.info_topic.get(fid, 0)
        quest = _quest_of_topic(topic) if topic else 0
        q = by.setdefault(quest, {'topics': set(), 'infos': 0, 'lines': 0, 'silent': 0})
        q['topics'].add(topic)
        q['infos'] += 1
        for emo, val, n, text in _responses(fid, i, rec):
            q['lines'] += 1
            if not text.strip():
                q['silent'] += 1
    rows = [{'quest': S.GD.edid(q) if q else '(no quest)', 'key': S.GD.key(q) if q else '', 'name': S._rec_name(q) if q else '',
             'topics': len(v['topics']), 'infos': v['infos'], 'lines': v['lines'], 'silent': v['silent']} for q, v in by.items()]
    rows.sort(key=lambda r: -r['lines'])
    return {'rows': rows, 'lines': sum(r['lines'] for r in rows), 'scope': scope}


def _csv(rows):
    def cell(v):
        v = '' if v is None else str(v)
        return '"' + v.replace('"', '""') + '"' if any(c in v for c in ',"\n') else v
    return ('\r\n'.join(','.join(cell(v) for v in r) for r in rows) + '\r\n').encode('utf-8-sig')


def relationships_csv(scope='active'):
    """Character › Export Relationship Data: every relationship (RELA) as a table (opens in a spreadsheet): parent,
    child, rank, association, secret. (bytes, file name)."""
    import schema
    ranks = dict(schema.RELA_RANKS) if not isinstance(schema.RELA_RANKS, dict) else schema.RELA_RANKS
    out = [['Form ID', 'Editor ID', 'Plugin', 'Parent', 'Parent name', 'Child', 'Child name', 'Rank', 'Association', 'Secret']]
    for fid, i, rec in sorted(_of('RELA', scope), key=lambda x: S.GD.edid(x[0]).lower()):
        d = S.GD.plugins[i].fields(rec).get('DATA') or b''
        if len(d) < 16:
            continue
        p, c, rank, _u, flags, a = struct.unpack_from('<IIHBBI', d)
        g = lambda v: S.GD.to_global(i, v) if v else 0
        p, c, a = g(p), g(c), g(a)
        out.append([S.GD.key(fid), S.GD.edid(fid), S.GD.names[i], S.GD.edid(p) if p else '', S._rec_name(p) if p else '',
                    S.GD.edid(c) if c else '', S._rec_name(c) if c else '', ranks.get(rank, rank),
                    S.GD.edid(a) if a else '', 'yes' if flags & 0x80 else ''])
    return _csv(out), 'Relationships (%s).csv' % ('all' if scope == 'all' else S.ACTIVE)


def scene_scripts(scope='active', quest=None):
    """Character › Export Scene Scripts: each scene as a script to read (its quest, actors and, phase by phase, who
    says what), plain text. (bytes, file name)."""
    scenes = _of('SCEN', 'all' if quest else scope)
    if quest:
        q = S.GD.from_key(quest)
        scenes = [s for s in scenes if _scene_quest(*s) == q]
    if not scenes:
        raise ValueError('No scenes there.')
    parts = []
    for fid, i, rec in sorted(scenes, key=lambda x: S.GD.edid(x[0]).lower()):
        o = S.scene_outline(S.GD.key(fid))
        head = '%s  (%s)' % (S.GD.edid(fid), S.GD.key(fid))
        lines = [head, '=' * len(head)]
        if o.get('quest'):
            lines.append('Quest: %s%s' % (S.GD.edid(S.GD.from_key(o['quest'])), ' "%s"' % o['quest_name'] if o.get('quest_name') else ''))
        lines.append('Actors: ' + (', '.join(o['actors']) or 'none'))
        # (only the scene's own phases, never a number read from the record: a bad one once asked for a billion
        # phases and ran the PC out of memory (3 Dec 2026); an action outside them is listed after, as it is)
        nph = max(0, min(int(o['phases']), MAX_PHASES))
        by_phase, stray = {}, []
        for a in o['actions']:
            st = a.get('start', 0)
            if isinstance(st, int) and 0 <= st < nph:
                by_phase.setdefault(st, []).append(a)
            else:
                stray.append(a)
        if stray:
            by_phase.setdefault(nph, []).extend(stray)
        for ph in range(nph + (1 if stray else 0)):
            acts = by_phase.get(ph, [])
            lines.append('')
            lines.append('Phase %d' % (ph + 1) if ph < nph else 'Outside its phases')
            if not acts:
                lines.append('  (nothing starts here)')
            for a in acts:
                who = a.get('actor', '?')
                if a['kind'] == 'says':
                    lines.append('  %s: %s' % (who.upper(), a.get('what', '')))
                elif a['kind'] == 'package':
                    lines.append('  [%s runs %s]' % (who, a.get('what', 'a package')))
                elif a['kind'] == 'timer':
                    lines.append('  [a pause]')
                else:
                    lines.append('  [%s]' % a['kind'])
        parts.append('\r\n'.join(lines))
    name = 'Scene scripts (%s).txt' % (S.GD.edid(S.GD.from_key(quest)) if quest else 'all' if scope == 'all' else S.ACTIVE)
    return ('\r\n\r\n\r\n'.join(parts) + '\r\n').encode('utf-8-sig'), name


def _scene_quest(fid, i, rec):
    pn = [b for t, b in _subs(i, rec) if t == 'PNAM' and len(b) == 4]
    v = struct.unpack('<I', pn[-1])[0] if pn else 0
    return S.GD.to_global(i, v) if v else 0


def camera_tree():
    """Gameplay › Camera Paths, as the CK's window: every camera path (CPTH) with its parent and previous sibling
    (ANAM), its shots (SNAM) and conditions; unsaved changes to ANAM laid over. (193 in the game, 8 at the top.)"""
    out = []
    for fid, (i, rec) in S.GD.forms.items():
        if rec.tag != 'CPTH':
            continue
        subs = list(_subs(i, rec))
        f = dict(subs)
        an = f.get('ANAM') or b''
        par, prev = struct.unpack_from('<II', an) if len(an) >= 8 else (0, 0)
        g = lambda v: S.GD.key(S.GD.to_global(i, v)) if v else ''
        key = S.GD.key(fid)
        row = {'key': key, 'edid': S.GD.edid(fid), 'parent': g(par), 'prev': g(prev), 'event': '',
               'shots': sum(len(b) // 4 for t, b in subs if t == 'SNAM'), 'conds': sum(1 for t, _b in subs if t == 'CTDA'),
               'plugin': S.GD.names[i]}
        ch = (S.ED.records.get('%' + key) or {}) if S.ED else {}
        for path, col in (('ANAM.parent', 'parent'), ('ANAM.previous', 'prev')):
            if path in ch:
                v = ch[path]
                row[col] = (v or [''])[0] if isinstance(v, list) else v or ''
        out.append(row)
    return {'idles': out, 'actions': {}}


def idle_tree():
    """Gameplay › Animations: every idle (IDLE) with its parent and previous sibling (ANAM), event and flags, for the
    tree the CK's Idle Animations window shows: the actions (AACT) at the top (a root idle's parent is its action: 65
    of them hold 1,115 of the game's idles), the rest under their parent idle; unsaved changes to ANAM laid over."""
    out = []
    for fid, (i, rec) in S.GD.forms.items():
        if rec.tag != 'IDLE':
            continue
        f = S.GD.plugins[i].fields(rec)
        an = f.get('ANAM') or b''
        par, prev = struct.unpack_from('<II', an) if len(an) >= 8 else (0, 0)
        g = lambda v: S.GD.key(S.GD.to_global(i, v)) if v else ''
        d = f.get('DATA') or b''
        key = S.GD.key(fid)
        row = {'key': key, 'edid': S.GD.edid(fid), 'parent': g(par), 'prev': g(prev),
               'event': tes4.zstr(f['ENAM']) if f.get('ENAM') else '', 'file': tes4.zstr(f['DNAM']) if f.get('DNAM') else '',
               'flags': d[2] if len(d) > 2 else 0, 'conds': sum(1 for t, _b in _subs(i, rec) if t == 'CTDA'),
               'plugin': S.GD.names[i]}
        ch = (S.ED.records.get('%' + key) or {}) if S.ED else {}
        if 'ANAM.parent' in ch:
            row['parent'] = (ch['ANAM.parent'] or [''])[0] if isinstance(ch['ANAM.parent'], list) else ch['ANAM.parent'] or ''
        if 'ANAM.previous' in ch:
            row['prev'] = (ch['ANAM.previous'] or [''])[0] if isinstance(ch['ANAM.previous'], list) else ch['ANAM.previous'] or ''
        out.append(row)
    # (the tree's top level, as the CK's Idle Animations window: the actions (AACT) the root idles hang under)
    have = set(r['key'] for r in out)
    actions = {}
    for r in out:
        p = r['parent']
        if p and p not in have and p not in actions:
            try:
                actions[p] = S.GD.edid(S.GD.from_key(p))
            except (KeyError, ValueError):
                actions[p] = p
    return {'idles': out, 'actions': actions}

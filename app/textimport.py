"""Export and Import of a plugin's text as tables: the Creation Kit's localization round trip (its File menu's Export,
and the Import commands it keeps hidden, which CKPE shows: Dialogue, Quest Stages, Quest Objectives, Names,
Descriptions). A table is tab-separated text with a header row; on import its columns are found by name, Skyforge's
own or the CK's usual ones, so a table written by either reads back. Import shows what would change first, then
changes it all as one Undo, through record_edit as the Record panel does. (8 Dec 2026, the owner: "build those".)"""
import re

import schema

S = None            # (server.py)


def bind(server):
    global S
    S = server


TAB, NL = chr(9), chr(13) + chr(10)
KINDS = {
    'dialogue': ('Dialogue', ['Form ID', 'Topic', 'Quest', 'Response', 'Line']),
    'names': ('Names', ['Form ID', 'Editor ID', 'Type', 'Name']),
    'descriptions': ('Descriptions', ['Form ID', 'Editor ID', 'Type', 'Description']),
    'stages': ('Quest stages', ['Form ID', 'Quest', 'Stage', 'Entry', 'Log entry']),
    'objectives': ('Quest objectives', ['Form ID', 'Quest', 'Objective', 'Text']),
}
# (a column, under the names it goes by: Skyforge's, then the Creation Kit's)
COLS = {
    'fid': ('form id', 'formid', 'info formid', 'form', 'id'),
    'edid': ('editor id', 'editorid', 'edid'),
    'response': ('response', 'response index', 'response number', 'responsenumber'),
    'line': ('line', 'response text', 'text', 'responsetext'),
    'name': ('name', 'full', 'full name'),
    'desc': ('description', 'desc'),
    'stage': ('stage', 'stage index'),
    'entry': ('entry', 'log index', 'log entry index'),
    'log': ('log entry', 'log', 'text', 'journal'),
    'objective': ('objective', 'objective index'),
    'otext': ('text', 'objective text', 'display text'),
}
NAMED = {'FULL', 'DESC'}


def _clean(v):
    return ' '.join(str(v).split())


def _own_records(every=False):
    """(fid or +R key, type) of the records the active plugin holds (made or changed there), with the unsaved new ones;
    every=True: the whole load order's winners."""
    out = []
    if every:
        for fid, (_i, rec) in S.GD.forms.items():
            out.append((fid, rec.tag))
    elif S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        ai = S.GD.names.index(S.ACTIVE.lower())
        for rec, _path in S.GD.plugins[ai].walk():
            fid = S.GD.to_global(ai, rec.formid)
            if fid in S.GD.forms and S.GD.forms[fid][0] == ai:
                out.append((fid, rec.tag))
    for k, e in S.ED.records.items():
        if k.startswith('%+R'):
            out.append((k[1:], e.get('_type')))
    return out


def _key(f):
    return f if isinstance(f, str) else S.GD.key(f)


def _plain(key):
    return {p.get('path'): p for p in S.record_plain(key)}


def _id(key):
    return key.split(':')[-1] if ':' in key else key


def export(kind, every=False):
    """(bytes, file name): the table of one kind of text."""
    if kind not in KINDS:
        raise ValueError('Export what? Dialogue, names, descriptions, quest stages or quest objectives.')
    title, cols = KINDS[kind]
    rows = [TAB.join(cols)]
    want = {'dialogue': ('INFO',), 'stages': ('QUST',), 'objectives': ('QUST',)}.get(kind)
    for f, tag in _own_records(every):
        if want and tag not in want:
            continue
        key = _key(f)
        try:
            if kind in ('names', 'descriptions'):
                tagname = 'FULL' if kind == 'names' else 'DESC'
                if not schema.editable(tag):
                    continue
                p = _plain(key).get(tagname)
                if not p or not p.get('value'):
                    continue
                edid = S.GD.edid(f) if not isinstance(f, str) else (S.ED.records.get('%' + f) or {}).get('EDID', '')
                rows.append(TAB.join(_clean(x) for x in (_id(key), edid, tag, p['value'])))
            elif kind == 'dialogue':
                P = _plain(key)
                t = P.get('TRDT')
                topic = S.GD.edid(S.GD.info_topic[f]) if not isinstance(f, str) and f in S.GD.info_topic else ''
                for r in (t['value'] if t else []):
                    rows.append(TAB.join(_clean(x) for x in (_id(key), topic, '', r.get('number', 1), r.get('text', ''))))
            elif kind == 'stages':
                P = _plain(key)
                st = P.get('INDX')
                for s in (st['value'] if st else []):
                    for n, lg in enumerate(s.get('logs') or []):
                        if lg.get('text'):
                            rows.append(TAB.join(_clean(x) for x in (_id(key), S.GD.edid(f) if not isinstance(f, str) else '', s['index'], n, lg['text'])))
            elif kind == 'objectives':
                P = _plain(key)
                ob = P.get('QOBJ')
                for o in (ob['value'] if ob else []):
                    if o.get('text'):
                        rows.append(TAB.join(_clean(x) for x in (_id(key), S.GD.edid(f) if not isinstance(f, str) else '', o['index'], o['text'])))
        except (KeyError, ValueError):
            continue
    name = '%s - %s.txt' % (re.sub(r'\.es[mpl]$', '', S.ACTIVE or S.NEW_NAME or 'Skyrim', flags=re.I), title)
    return (NL.join(rows) + NL).encode('utf-8-sig'), name


def _table(text):
    lines = [ln for ln in text.replace(chr(13), '').split(chr(10)) if ln.strip()]
    if not lines:
        raise ValueError('The table is empty.')
    head = [h.strip().strip('"').lower() for h in lines[0].split(TAB)]
    if len(head) < 2:
        raise ValueError('That isn\'t a tab-separated table with a header row (save it from the spreadsheet as Text, tab-separated).')
    rows = [[c.strip().strip('"') for c in ln.split(TAB)] for ln in lines[1:]]
    return head, rows


def _col(head, what, taken=()):
    for name in COLS[what]:
        for i, h in enumerate(head):
            if h == name and i not in taken:
                return i
    return None


def _kind_of(head):
    has = lambda w: _col(head, w) is not None
    if has('response') and has('line'):
        return 'dialogue'
    if has('stage') and any(h in head for h in ('log entry', 'log', 'journal')):
        return 'stages'
    if has('objective'):
        return 'objectives'
    if has('desc'):
        return 'descriptions'
    if has('name'):
        return 'names'
    raise ValueError("Skyforge can't tell what this table holds: it reads dialogue (Form ID, Response and Line "
                     "columns), names, descriptions, quest stages and quest objectives, as their exports have them.")


def _find(head, row, ci_fid, ci_edid):
    """The record a row means: by its form ID (00012345, or Plugin.esp:012345), else its editor ID."""
    v = row[ci_fid] if ci_fid is not None and ci_fid < len(row) else ''
    if v:
        v = v.strip()
        try:
            if ':' in v:
                return S.GD.key(S.GD.from_key(v))
            n = int(v, 16)
            if n in S.GD.forms:
                return S.GD.key(n)
            if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:   # (an ID as the plugin's own, in its own numbering)
                ai = S.GD.names.index(S.ACTIVE.lower())
                g = S.GD.to_global(ai, n)
                if g in S.GD.forms:
                    return S.GD.key(g)
        except (ValueError, KeyError):
            pass
    e = row[ci_edid] if ci_edid is not None and ci_edid < len(row) else ''
    if e:
        f = S._edid_all().get(e.lower()) if hasattr(S, '_edid_all') else None
        if f is not None:
            return f if isinstance(f, str) else S.GD.key(f)
    return None


def plan(text):
    """What importing this table would change: {kind, label, changes: [{key, what, old, new}], same, missing, refused}."""
    head, rows = _table(text)
    kind = _kind_of(head)
    ci_fid, ci_edid = _col(head, 'fid'), _col(head, 'edid')
    if ci_fid is None and ci_edid is None:
        raise ValueError('The table needs a Form ID or an Editor ID column to know which record each row is.')
    sets, out, same, missing, refused = {}, [], 0, [], []
    plains = {}
    for row in rows:
        key = _find(head, row, ci_fid, ci_edid)
        if key is None:
            missing.append(TAB.join(row[:3]))
            continue
        try:
            P = plains.get(key) or plains.setdefault(key, _plain(key))
        except (KeyError, ValueError) as e:
            refused.append('%s: %s' % (key, e))
            continue
        get = lambda w, d='': (row[_col(head, w)] if _col(head, w) is not None and _col(head, w) < len(row) else d)
        if kind in ('names', 'descriptions'):
            tag = 'FULL' if kind == 'names' else 'DESC'
            if tag not in P:
                refused.append('%s has no %s here' % (key, 'name' if tag == 'FULL' else 'description'))
                continue
            new = get('name' if kind == 'names' else 'desc')
            old = P[tag].get('value') or ''
            if new == old:
                same += 1
                continue
            sets.setdefault(key, {})[tag] = new
            out.append({'key': key, 'what': 'name' if tag == 'FULL' else 'description', 'old': old, 'new': new})
        elif kind == 'dialogue':
            t = P.get('TRDT')
            if not t:
                refused.append('%s isn\'t a dialogue response' % key)
                continue
            rows_now = sets.setdefault(key, {}).setdefault('TRDT', [dict(r) for r in t['value']])
            try:
                n = int(get('response', '1') or 1)
            except ValueError:
                n = 1
            r = next((x for x in rows_now if int(x.get('number', 1)) == n), None)
            new = get('line')
            if r is None:
                refused.append('%s has no line %d' % (key, n))
                continue
            if r.get('text', '') == new:
                same += 1
                continue
            out.append({'key': key, 'what': 'line %d' % n, 'old': r.get('text', ''), 'new': new})
            r['text'] = new
        elif kind == 'stages':
            st = P.get('INDX')
            if not st:
                refused.append('%s isn\'t a quest with stages' % key)
                continue
            now = sets.setdefault(key, {}).setdefault('INDX', [dict(s, logs=[dict(lg) for lg in (s.get('logs') or [])]) for s in st['value']])
            try:
                si, ei = int(get('stage')), int(get('entry', '0') or 0)
            except ValueError:
                refused.append('%s: a stage number isn\'t a number' % key)
                continue
            s = next((x for x in now if int(x['index']) == si), None)
            if s is None or ei >= len(s['logs']):
                refused.append('%s has no stage %d entry %d' % (key, si, ei))
                continue
            new = get('log')
            if s['logs'][ei].get('text', '') == new:
                same += 1
                continue
            out.append({'key': key, 'what': 'stage %d' % si, 'old': s['logs'][ei].get('text', ''), 'new': new})
            s['logs'][ei]['text'] = new
        else:
            ob = P.get('QOBJ')
            if not ob:
                refused.append('%s isn\'t a quest with objectives' % key)
                continue
            now = sets.setdefault(key, {}).setdefault('QOBJ', [dict(o) for o in ob['value']])
            try:
                oi = int(get('objective'))
            except ValueError:
                refused.append('%s: an objective number isn\'t a number' % key)
                continue
            o = next((x for x in now if int(x['index']) == oi), None)
            if o is None:
                refused.append('%s has no objective %d' % (key, oi))
                continue
            new = get('otext')
            if o.get('text', '') == new:
                same += 1
                continue
            out.append({'key': key, 'what': 'objective %d' % oi, 'old': o.get('text', ''), 'new': new})
            o['text'] = new
    # (records whose rows changed nothing don't get set at all)
    changed = {c['key'] for c in out}
    sets = {k: v for k, v in sets.items() if k in changed}
    return {'kind': kind, 'label': KINDS[kind][0], 'changes': out, 'same': same, 'missing': missing, 'refused': refused,
            '_sets': sets}


def apply(text):
    """The changes plan() finds, made as one Undo ('Import <kind>')."""
    p = plan(text)
    if not p['changes']:
        return dict({k: v for k, v in p.items() if k != '_sets'}, done=0)
    label = 'Import %s: %d change%s' % (p['label'].lower(), len(p['changes']), '' if len(p['changes']) == 1 else 's')
    mine = not S.ED.grp
    if mine:
        S.ED.group_open(label)
    done, errors = 0, []
    try:
        for key, st in p['_sets'].items():
            try:
                S.record_edit({'key': key, 'set': st, 'label': label})
                done += 1
            except (KeyError, ValueError) as e:
                errors.append('%s: %s' % (key, e))
    finally:
        if mine:
            S.ED.group_close()
    out = {k: v for k, v in p.items() if k != '_sets'}
    out.update(done=done, errors=errors, edits=S.ED.summary())
    return out


GET = {'/api/text/export': lambda q: export(q.get('kind', ''), q.get('scope') == 'all')}
POST = {'/api/text/import/plan': lambda b: {k: v for k, v in plan(b['text']).items() if k != '_sets'},
        '/api/text/import': lambda b: apply(b['text'])}

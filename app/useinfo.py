"""Use info and Search and replace, as the Creation Kit has them, over the load order with the unsaved edits laid
over (the server's GD and ED; `sv` is the server module, so this file adds no state of its own beyond usage.py's
index).

    usage_info(sv, key)            who points at a record or a placed reference: [{key, type, edid, name, how, …}]
    replace_preview(sv, body)      what replacing one record with another would change (references: their base;
                                   records: the plain fields that hold it), each row with an id
    replace_apply(sv, body)        the chosen rows as one Undo
    text_preview / text_apply      a text search and replace over the text fields the player sees (TEXT_FIELDS)

References of the load order get their base swapped as overrides (their edit state's 'base'; espwrite writes it as
NAME); references placed since Save have their base changed; records get overrides of their plain fields (schema.py),
as the Record panel's own edits."""
import copy
import re
import struct

import gamedata
import schema
import tes4
import usage
import vmad

ITEMS = {'WEAP', 'ARMO', 'AMMO', 'BOOK', 'KEYM', 'MISC', 'SLGM', 'ALCH', 'INGR', 'SCRL', 'LIGH', 'LVLI', 'APPA'}
# Types that stand in for one another in a list or a field (an item for an item, a person for a leveled person)
KINDRED = [ITEMS, {'NPC_', 'LVLN'}, {'SPEL', 'LVSP', 'SHOU', 'SCRL'}]
REF_ACTOR_BASES = {'NPC_', 'LVLN'}
MAX_ROWS = 5000


# ---------- helpers over the server's state ----------

def _type_of(sv, key):
    if key.startswith('+R'):
        return sv._new_rec(key)['_type']
    return sv.GD.forms[sv.GD.from_key(key)][1].tag


def _label(sv, key):
    """(type, editor ID, name) of a record key (a new record's too)."""
    if key.startswith('+R'):
        e = sv._new_rec(key)
        return e['_type'], e.get('EDID', ''), sv._rec_name(sv._rfid(key))
    f = sv.GD.from_key(key)
    tag = sv.GD.forms[f][1].tag
    if tag in gamedata.REF_TYPES:
        return tag, sv.GD.edid(f), sv._rec_name(f)
    return tag, sv.GD.edid(f), (sv.ED.records.get('%' + key) or {}).get('FULL') or sv.GD.name(f)


def _where(sv, fid):
    """The cell a placed reference of the load order is shown in: its own, or (one a world keeps always loaded) the
    grid cell it stands in."""
    gd = sv.GD
    c = gd.ref_cell.get(fid)
    if c is None:
        return None
    world = next((w for w, pc in gd.world_persistent.items() if pc == c), None)
    if world is not None:
        try:
            i, rec = gd.forms[fid]
            d = gd.plugins[i].fields(rec).get('DATA')
            if d and len(d) >= 8:
                x, y = struct.unpack_from('<2f', d)
                g = gd.grid(world).get((int(x // gd.CELL_SIZE), int(y // gd.CELL_SIZE)))
                if g is not None:
                    return g
        except (KeyError, struct.error):
            pass
    return c


def _ref_base(sv, fid):
    """A placed reference's base as the load order has it (global form ID), or None."""
    i, rec = sv.GD.forms[fid]
    b = sv.GD.plugins[i].fields(rec).get('NAME')
    return sv.GD.to_global(i, struct.unpack('<I', b)[0]) if b and len(b) == 4 else None


def _applied_fields(sv, key):
    """A changed or new record's fields with its unsaved changes laid in, form IDs global (new records' stand-ins
    for '+R' keys), and the record's type. None when that can't be worked out."""
    gd = sv.GD
    changes = sv.ED.records.get('%' + key) or {}
    try:
        src = gd.from_key(changes['_from']) if key.startswith('+R') else gd.from_key(key)
        rtype = gd.forms[src][1].tag
        fields = schema.apply(rtype, sv._global_fields(src), changes, lambda k: sv._rfid(k) if k else 0,
                              lambda t: t.encode('utf-8') + b'\0')
        return rtype, src, fields
    except Exception:
        return None


def _words(tags, rtype=''):
    return ', '.join(dict.fromkeys(usage.word(rtype, t) for t in tags))


# ---------- Use info ----------

def usage_info(sv, key):
    """Everything that points at a record or a placed reference (key), the unsaved edits laid over. While the index is
    still being made: {status: building…} only."""
    gd, ed = sv.GD, sv.ED
    st = usage.status(gd)
    if st['state'] == 'none':
        usage.start(gd)
        st = usage.status(gd)
    if st['state'] != 'ready':
        return {'key': key, 'status': st, 'users': []}
    idx = usage.current(gd)
    target = sv._rfid(key) if not key.startswith('+') or key.startswith('+R') else None
    rows, seen = [], set()
    changed = {k[1:] for k in ed.records}

    def add(row):
        if row['key'] not in seen:
            seen.add(row['key'])
            rows.append(row)
    if target is not None and not key.startswith('+R'):
        for u in idx.of(target):
            uk = gd.key(u)
            if uk in changed:           # (looked at again below, with its changes)
                continue
            tag = gd.forms[u][1].tag
            if tag in gamedata.REF_TYPES:
                st_ref = ed.refs.get(uk)
                how = usage.fields_naming(gd, u, target)
                if st_ref:
                    # (what its edit state sets instead: base, door link, scripts)
                    if 'base' in st_ref:
                        how = [t for t in how if t != 'NAME']
                    if 'tel' in st_ref:
                        how = [t for t in how if t != 'XTEL']
                    if 'vmad' in st_ref:
                        how = [t for t in how if t != 'VMAD']
                    if not how:
                        continue
                add(_ref_row(sv, uk, u, how, st_ref))
            else:
                how = usage.fields_naming(gd, u, target)
                t, e, n = _label(sv, uk)
                add({'key': uk, 'type': t, 'edid': e, 'name': n, 'how': _words(how, t), 'tags': how})
    # the unsaved edits: changed and new records, references changed and placed
    for rk in changed:
        if rk == key:
            continue
        got = _applied_fields(sv, rk) if target is not None else None
        if not got:
            continue
        rtype, src, fields = got
        hits = _naming_in(gd, rtype, fields, target)
        if hits:
            t, e, n = _label(sv, rk)
            add({'key': rk, 'type': t, 'edid': e, 'name': n, 'how': _words(hits, t), 'tags': hits,
                 'edit': 'new' if rk.startswith('+R') else 'changed'})
    for rk, st_ref in list(ed.refs.items()) + list(ed.new.items()):
        how = []
        if st_ref.get('base') == key:
            how.append('NAME')
        if (st_ref.get('tel') or {}).get('door') == key:
            how.append('XTEL')
        if key in vmad.keys_in(st_ref.get('vmad')):
            how.append('VMAD')
        if how:
            if rk in seen:
                next(r for r in rows if r['key'] == rk)['how'] = _words(how)
                continue
            add(_ref_row(sv, rk, None if rk.startswith('+') else gd.from_key(rk), how, st_ref))
    more = 0
    for wk, pl in list(ed.places.items()):      # (dressed worlds' things of this base: their file, hand changes over it)
        if pl.get('kind') != 'world' or not pl.get('dress'):
            continue
        import worlddress
        for dk, b, p_, s in worlddress.every(ed, wk, pl):
            if b != key:
                continue
            if len(rows) >= MAX_ROWS:
                more += 1
                continue
            got = worlddress.parse(dk)
            add(_ref_row(sv, dk, None, ['NAME'], {'base': b, 'cell': '%s|%d,%d' % (wk, got[1], got[2]), 'p': p_, 's': s}))
    order = {'REFR': 1, 'ACHR': 1}
    rows.sort(key=lambda r: (order.get(r['type'], 0) if not r.get('placed') else 1, r['type'], (r.get('edid') or r.get('name') or '').lower()))
    return {'key': key, 'status': st, 'users': rows[:MAX_ROWS], 'count': len(rows) + more}


def _naming_in(gd, rtype, fields, target):
    """The tags of fields (form IDs global) holding target."""
    return usage.naming(rtype, fields, lambda v: v == target)


def _ref_row(sv, rk, fid, how, st_ref):
    """A placed reference as a Use info row: what it is (its base's name), where (the cell to open), how it uses."""
    gd = sv.GD
    if rk.startswith('+'):
        b = st_ref['base']
        cell = st_ref['cell']
        name = sv._rec_name(sv._rfid(b)) if b.startswith('+R') else (gd.name(gd.from_key(b)) or gd.edid(gd.from_key(b)))
        tag = 'ACHR' if _type_of(sv, b) in REF_ACTOR_BASES else 'REFR'
        edid = ''
    else:
        tag = gd.forms[fid][1].tag
        c = _where(sv, fid)
        cell = gd.key(c) if c is not None else ''
        b = (st_ref or {}).get('base')
        if b:
            name = sv._rec_name(sv._rfid(b))
        else:
            base = _ref_base(sv, fid)
            name = sv._rec_name(base) if base in gd.forms else '?'
        edid = gd.edid(fid)
    row = {'key': rk, 'type': tag, 'edid': edid, 'name': name, 'how': _words(how), 'tags': how, 'placed': True,
           'cell': cell, 'where': sv._cell_label(cell) if cell else ''}
    if st_ref:
        row['edit'] = 'new' if rk.startswith('+') else 'removed' if st_ref.get('removed') else 'changed'
    return row


# ---------- Search and replace: one record for another ----------

def _compatible(a, b):
    return a == b or any(a in s and b in s for s in KINDRED)


def _swap(v, old, new):
    """A plain value (schema.decode's shape) with old's key put to new, and [key, name] pairs made plain keys (the
    shape the edits keep). (value, how many swapped)."""
    n = [0]

    def walk(x):
        if isinstance(x, str):
            if x == old:
                n[0] += 1
                return new
            return x
        if isinstance(x, list):
            if len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], str) and (x[0] == '' or sv_key(x[0])):
                return walk(x[0])
            return [walk(y) for y in x]
        if isinstance(x, dict):
            return {k: (y if k.startswith('_') else walk(y)) for k, y in x.items()}
        return x
    return walk(v), n[0]


_KEY = re.compile(r'^(\+R[0-9A-F]{6}|[^:/\\]+\.es[mpl]:[0-9A-F]{6})$', re.I)


def sv_key(s):
    return bool(_KEY.match(s))


def _record_swap(sv, rk, old, new):
    """{path: value} for a record whose plain fields hold old, swapped to new; {} when none of its shown fields do."""
    out = {}
    try:
        plain = sv.record_plain(rk)
    except Exception:
        return None
    for p in plain:
        if p['path'] == 'EDID':
            continue
        if p['kind'] == 'fid':
            if p['value'] == old:
                out[p['path']] = new
            continue
        v, n = _swap(p['value'], old, new)
        if n:
            out[p['path']] = v
    return out


def replace_preview(sv, body):
    """{old, new, refs: 'cell' | 'all' | '' , cell: key, records: bool} -> rows [{id, kind, key, label, sub, ok, why}]."""
    gd, ed = sv.GD, sv.ED
    old, new = body['old'], body['new']
    if old == new:
        raise ValueError('Pick a different record to put in its place.')
    ot, nt = _type_of(sv, old), _type_of(sv, new)
    rows = []
    placeable = gamedata.MODEL_TYPES | sv.ACTORS
    scope = body.get('refs') or ''
    if scope:
        if nt not in placeable:
            raise ValueError('%s can\'t be placed in the world.' % _label(sv, new)[1])
        found = {}
        if scope == 'cell':
            ck = body.get('cell') or ''
            if not ck:
                raise ValueError('Open a place first.')
            if not ck.startswith('+C'):
                for c in sv.cell_block(gd.from_key(ck))[:1]:
                    for r in gd.refs(c):
                        found[gd.key(r['ref'])] = r['ref']
            for k, e in ed.new.items():
                if e['cell'] == ck:
                    found[k] = None
        else:
            idx = usage.current(gd)
            if not old.startswith('+R'):
                if idx is None or not idx.done:
                    raise ValueError('Still gathering who uses what: try again in a moment.')
                for u in idx.of(gd.from_key(old)):
                    if gd.forms[u][1].tag in gamedata.REF_TYPES:
                        found[gd.key(u)] = u
            for k in ed.refs:
                found.setdefault(k, gd.from_key(k))
            for k in ed.new:
                found[k] = None
        for k, fid in found.items():
            st = ed.get(k)
            if fid is None:
                if not st or st.get('base') != old:
                    continue
                tag = 'ACHR' if ot in REF_ACTOR_BASES else 'REFR'
            else:
                if st and st.get('removed'):
                    continue
                base = (st or {}).get('base') or (gd.key(_ref_base(sv, fid)) if _ref_base(sv, fid) is not None else '')
                if base != old:
                    continue
                tag = gd.forms[fid][1].tag
            ok, why = True, ''
            if fid is not None and (tag == 'ACHR') != (nt in REF_ACTOR_BASES):
                ok, why = False, 'a person stays a person: %s is a %s' % (_label(sv, new)[1], nt)
            row = _ref_row(sv, k, fid, ['NAME'], st)
            rows.append({'id': 'ref:' + k, 'kind': 'ref', 'key': k, 'label': row['name'], 'sub': row['where'],
                         'cell': row['cell'], 'ok': ok, 'why': why})
    if body.get('records'):
        info = usage_info(sv, old)
        if info['status']['state'] != 'ready':
            raise ValueError('Still gathering who uses what: try again in a moment.')
        for u in info['users']:
            if u.get('placed'):
                continue
            rk = u['key']
            ok, why, sets = True, '', None
            if not schema.editable(u['type']):
                ok, why = False, '%s records aren\'t changed here yet' % u['type']
            elif not _compatible(ot, nt):
                ok, why = False, 'a %s can\'t stand in for a %s here' % (nt, ot)
            else:
                sets = _record_swap(sv, rk, old, new)
                if not sets:
                    ok, why = False, 'it\'s in a field Skyforge doesn\'t change yet (%s)' % u['how']
            rows.append({'id': 'rec:' + rk, 'kind': 'record', 'key': rk, 'label': u['edid'] or u['name'] or rk,
                         'sub': '%s · %s' % (u['type'], u['how']), 'ok': ok, 'why': why,
                         'fields': sorted(sets) if sets else []})
    return {'old': old, 'new': new, 'rows': rows, 'oldname': _label(sv, old)[1] or _label(sv, old)[2],
            'newname': _label(sv, new)[1] or _label(sv, new)[2]}


def replace_apply(sv, body):
    """The rows chosen ({…preview's body, only: [ids]}) changed as one Undo."""
    gd, ed = sv.GD, sv.ED
    prev = replace_preview(sv, body)
    only = set(body.get('only') or [r['id'] for r in prev['rows']])
    old, new = body['old'], body['new']
    changes = {}
    for r in prev['rows']:
        if r['id'] not in only or not r['ok']:
            continue
        k = r['key']
        if r['kind'] == 'ref':
            st = dict(sv._ref_state(k))
            if k.startswith('+'):
                st['base'] = new
            else:
                orig = _ref_base(sv, gd.from_key(k))
                if orig is not None and gd.key(orig) == new:
                    st.pop('base', None)        # (back to its own base: no override of it)
                else:
                    st['base'] = new
            changes[k] = st
        else:
            sets = _record_swap(sv, k, old, new)
            if not sets:
                continue
            now = dict(ed.records.get('%' + k, {}))
            now.update(sets)
            src = gd.from_key(now['_from']) if k.startswith('+R') else gd.from_key(k)
            schema.apply(gd.forms[src][1].tag, sv._global_fields(src), now, lambda x: sv._rfid(x) if x else 0,
                         lambda t: t.encode('utf-8') + b'\0')
            changes['%' + k] = now
    if not changes:
        raise ValueError('Nothing to change.')
    ed.apply('Replace %s with %s (%d)' % (prev['oldname'], prev['newname'], len(changes)), changes)
    return {'edits': ed.summary(), 'changed': len(changes)}


# ---------- Search and replace: the text the player sees ----------

# (every plain text field the Record panel edits on its own: names, descriptions (a book's DESC is its text, its CNAM
# the short description), a magic effect's description, activate prompts and what the player says (RNAM), short
# names, a word of power, a map name; dialogue lines and journal text sit inside lists and aren't replaced here)
TEXT_FIELDS = ('FULL', 'DESC', 'CNAM', 'DNAM', 'RNAM', 'SHRT', 'TNAM', 'RDMP', 'NAM1')
# (NAM1: a response's spoken lines, one a response (TRDT + NAM1 each), changed through the record's 'TRDT' rows as
# the Dialogue card does: a tester, 5 Dec 2026, found 186 lines with Find Text and only 10 to replace (prompts))
FIELD_WORDS = {'FULL': 'name', 'DESC': 'description', 'CNAM': 'description', 'DNAM': 'description', 'RNAM': 'prompt',
               'SHRT': 'short name', 'TNAM': 'word', 'RDMP': 'map name', ('BOOK', 'DESC'): 'book text',
               ('INFO', 'RNAM'): 'player says', 'NAM1': 'line', ('INFO', 'NAM1'): 'line'}


def _text_types(fields):
    out = {}
    for t, specs in schema.SHOW.items():
        tags = [s[0] for s in specs if s[0] in fields and not isinstance(s[1], list) and s[2] == 'lstring']
        if tags:
            out[t] = tags
    if 'NAM1' in fields:
        out.setdefault('INFO', []).append('NAM1')
    return out


def _pattern(body):
    find = body.get('find') or ''
    if not find:
        raise ValueError('Type the text to look for.')
    flags = 0 if body.get('case') else re.I
    p = re.escape(find)
    if body.get('word'):
        p = r'\b' + p + r'\b'
    return re.compile(p, flags)


def text_preview(sv, body):
    """{find, replace, case, word, fields: ['FULL', 'DESC', …], types: [...]} -> rows [{id, key, type, edid, field,
    before, after}] over the records Skyforge edits (the unsaved changes laid over)."""
    gd, ed = sv.GD, sv.ED
    pat = _pattern(body)
    rep = body.get('replace') or ''
    fields = [f for f in (body.get('fields') or TEXT_FIELDS) if f in TEXT_FIELDS]
    types = _text_types(fields)
    if body.get('types'):
        types = {t: v for t, v in types.items() if t in body['types']}
    rows = []
    total = 0
    by_type = sv._types()[0]
    fids = [f for t in types for f in by_type.get(t, ())]
    keys = [gd.key(f) for f in fids] + [k[1:] for k, e in ed.records.items() if '_from' in e and e.get('_type') in types]
    for k in keys:
        if k.startswith('+R'):
            e = ed.records['%' + k]
            rtype, src = e['_type'], gd.from_key(e['_from'])
        else:
            src = gd.from_key(k)
            i, rec = gd.forms[src]
            rtype = rec.tag
            if rec.flags & tes4.DELETED:
                continue
        changes = ed.records.get('%' + k) or {}
        raw = None
        for tag in types.get(rtype, ()):
            if tag == 'NAM1':
                if 'TRDT' in changes:
                    lines = [(r or {}).get('text') or '' for r in changes['TRDT']]
                else:
                    i, rec = gd.forms[src]
                    lines = [gd.text(i, rtype, 'NAM1', b, src) for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)) if t == 'NAM1']
                for n, text in enumerate(lines):
                    if not text or not pat.search(text):
                        continue
                    total += 1
                    after = pat.sub(lambda m: rep, text)
                    if after != text and len(rows) < MAX_ROWS:
                        rows.append({'id': '%s|NAM1|%d' % (k, n), 'key': k, 'type': rtype, 'n': n,
                                     'edid': changes.get('EDID') if k.startswith('+R') else gd.edid(src),
                                     'field': 'NAM1', 'what': 'line %d' % (n + 1) if len(lines) > 1 else 'line',
                                     'before': text, 'after': after})
                continue
            if tag in changes:
                text = changes[tag]
            else:
                if raw is None:
                    i, rec = gd.forms[src]
                    raw = {}
                    for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
                        if t in TEXT_FIELDS:
                            raw.setdefault(t, b)
                    ri = i
                text = gd.text(ri, rtype, tag, raw[tag], src) if tag in raw else ''
            if not text or not pat.search(text):
                continue
            total += 1
            after = pat.sub(lambda m: rep, text)
            if after == text:
                continue
            if len(rows) < MAX_ROWS:
                rows.append({'id': '%s|%s' % (k, tag), 'key': k, 'type': rtype,
                             'edid': changes.get('EDID') if k.startswith('+R') else gd.edid(src),
                             'field': tag, 'what': FIELD_WORDS.get((rtype, tag)) or FIELD_WORDS.get(tag, tag), 'before': text, 'after': after})
    return {'rows': rows, 'count': total, 'cut': total > len(rows)}


def text_apply(sv, body):
    """The chosen rows ({…preview's body, only: ['key|FULL', …]}) changed as one Undo."""
    ed = sv.ED
    prev = text_preview(sv, body)
    only = set(body['only']) if body.get('only') is not None else None
    changes = {}
    lines = {}                                  # (a response's lines: its TRDT rows, laid over as the Dialogue card does)
    for r in prev['rows']:
        if only is not None and r['id'] not in only:
            continue
        k = '%' + r['key']
        now = changes.get(k) or dict(ed.records.get(k, {}))
        if r['field'] == 'NAM1':
            if k not in lines:
                lines[k] = [dict(x) for x in next(p['value'] for p in sv.record_plain(r['key']) if p['kind'] == 'responses')]
            lines[k][r['n']]['text'] = r['after']
            now['TRDT'] = lines[k]
        else:
            now[r['field']] = r['after']
        changes[k] = now
    import recordserve
    for k, rows_ in lines.items():
        key = k[1:]
        fid = sv.GD.from_key(sv._new_rec(key)['_from']) if key.startswith('+R') else sv.GD.from_key(key)
        changes[k] = recordserve._laid('INFO', fid, changes[k], {'TRDT': rows_})
    if not changes:
        raise ValueError('Nothing to change.')
    ed.apply('Replace "%s" in %d record%s' % (body['find'], len(changes), '' if len(changes) == 1 else 's'), changes)
    return {'edits': ed.summary(), 'changed': len(changes)}

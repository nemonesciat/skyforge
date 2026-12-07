"""A placed thing's properties (owner, lock, enable parent, linked refs…) and its card.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import re
import refinfo
import refprops
import tes4

S = None            # (server.py)


def bind(server):
    global S
    S = server


def _card_props(c, key):
    """A card's owner, lock, enable parent, linked refs… as the unsaved property edits have them."""
    p = S.ref_props(key)
    v, names = p['props'], p['names']
    form = lambda k: {'key': k, 'edid': '', 'name': names.get(k, k), 'type': ''} if k else None
    c['owner'] = form((v.get('owner') or {}).get('owner'))
    lk = v.get('lock')
    c['lock'] = {'level': refinfo.LOCK_LEVELS.get(lk['level'], str(lk['level'])), 'key': form(lk.get('key'))} if lk else None
    par = v.get('parent')
    c['enable_parent'] = dict(form(par['ref']), opposite=par['opposite']) if par else None
    c['linked'] = [dict(form(x['ref']), keyword=names.get(x['keyword'], '') if x.get('keyword') else '') for x in v.get('linked') or []]
    c['encounter_zone'] = form(v.get('zone'))
    c['count'] = v.get('count')
    c['disabled'], c['persistent'] = v.get('disabled'), v.get('persistent')


def card(key):
    """A thing's card, with the unsaved edits laid over: where an edited or new door now leads."""
    if key.startswith('+'):
        e = S.new_entry(key)
        if e is None:
            raise KeyError(key)
        c = {'type': 'REFR', 'key': key, 'edid': '', 'base': refinfo.base_card(S.GD, S._base_fid(e['base'])),
             'cell': e['cell'], 'linked': [], 'scripts': []}
        if e['base'].startswith('+R'):
            c['base'].update(key=e['base'], edid=S._new_rec(e['base'])['EDID'], name=S._rec_name(S._rfid(e['base'])))
        if e.get('props'):
            S._card_props(c, key)
        tel = e.get('tel')
    else:
        c = refinfo.card(S.GD, key)
        e = S.ED.refs.get(key)
        if e and e.get('props'):
            S._card_props(c, key)
        if not e or 'tel' not in e:
            return c
        tel = e['tel']
    c.pop('teleport', None)
    if tel:
        d = tel['door']
        cell = S.ED.new[d]['cell'] if d.startswith('+') and d in S.ED.new else None
        if cell is None and not d.startswith('+'):
            fid = S.GD.from_key(d)
            cell = S.GD.key(refinfo.where_to_open(S.GD, S.GD.ref_cell[fid], tel['p'])) if fid in S.GD.ref_cell else None
        info = S.place_info(cell) if cell else {}
        c['teleport'] = {'door': d, 'p': tel['p'], 'cell': cell, 'cell_name': info.get('name') or info.get('edid', ''),
                         'interior': info.get('interior', True)}
    return c


# ---------- a placed thing's properties (refprops.py): owner, lock, enable parent, linked refs… ----------
def _ref_type(key):
    """'REFR' / 'ACHR' for a placed reference's key (one the load order has or one placed since Save), else None."""
    if key.startswith('+R') or key.startswith('+C'):
        return None
    if key.startswith('+'):
        e = S.new_entry(key)
        if e is None:
            return None
        bt = S._new_rec(e['base'])['_type'] if e['base'].startswith('+R') else S.GD.forms[S.GD.from_key(e['base'])][1].tag
        return 'ACHR' if bt == 'NPC_' else 'REFR'
    try:
        fid = S.GD.from_key(key)
    except (KeyError, ValueError):
        return None
    return S.GD.forms[fid][1].tag if fid in S.GD.ref_cell and fid in S.GD.forms else None


def _rec_type(key):
    """A record key's type (a new record's too), else None."""
    if key.startswith('+R'):
        e = S.ED.records.get('%' + key)
        return e.get('_type') if e else None
    try:
        fid = S.GD.from_key(key)
    except (KeyError, ValueError):
        return None
    return S.GD.forms[fid][1].tag if fid in S.GD.forms else None


def _ref_base(key):
    """(base key, base type) of a placed reference."""
    if key.startswith('+'):
        b = S.new_entry(key)['base']
        return b, S._rec_type(b)
    b = S._base_of(key)
    return S.GD.key(b), S.GD.forms[b][1].tag if b in S.GD.forms else None


def _props_of(key):
    """Every property of a placed reference as the load order has it (none for one placed since Save)."""
    if key.startswith('+'):
        return refprops.decode([], None, 0)
    fid = S.GD.from_key(key)
    i, rec = S.GD.forms[fid]

    def key_of(v):
        g = S.GD.to_global(i, v)
        return S.GD.key(g) if g in S.GD.forms or (g & 0xFFFFFF) < 0x800 else None
    return refprops.decode(list(tes4.iter_subrecords(S.GD.plugins[i].data(rec))), key_of, rec.flags,
                           lambda b: S.GD.text(i, rec.tag, 'FULL', b, fid))


def ref_props(key):
    """A placed reference's properties with the unsaved edits laid over, and what the page needs to show them: its
    base's type, names for every key, which were changed."""
    if not S._ref_type(key):
        raise ValueError('%s isn\'t a placed reference.' % key)
    st = S.ED.get(key) or {}
    changed = st.get('props') or {}
    props = dict(S._props_of(key), **changed)
    if st.get('removed'):
        props['disabled'] = True
    bkey, btype = S._ref_base(key)
    names = {}
    for k in refprops.keys_in(props):
        try:
            if S._ref_type(k):
                names[k] = S._rec_name(S.GD.from_key(k)) if not k.startswith('+') else \
                    '%s (placed, new)' % S._rec_name(S._base_fid(S.ED.new[k]['base']))
            else:
                names[k] = S._rec_name(S._rfid(k))
        except Exception:
            names[k] = k
    flags = refprops.flag_list('NPC_' if S._ref_type(key) == 'ACHR' else btype)
    return {'key': key, 'type': S._ref_type(key), 'base': bkey, 'base_type': btype, 'map_marker': bkey == refprops.MAP_MARKER,
            'flag_list': [[b, n, t] for b, n, t in flags],
            'props': props, 'changed': sorted(changed), 'names': names,
            'lists': {'lock': refprops.LOCK_LEVELS, 'levelmod': refprops.LEVEL_MODS, 'marker': refprops.MARKER_TYPES},
            'faction': bool(props.get('owner') and props['owner'].get('owner') and S._rec_type(props['owner']['owner']) == 'FACT')}


def _check_prop(name, v, keys):
    """A property's value as the page sent it, checked and tidied (empty = none)."""
    def rec(k, types, what):
        if not k:
            return None
        t = S._rec_type(k)
        if t not in types:
            raise ValueError('%s must be %s.' % (what, ' or '.join(types)))
        return k

    def ref(k, what):
        if not k:
            return None
        if not S._ref_type(k):
            raise ValueError('%s must be a placed thing.' % what)
        if k in keys:
            raise ValueError('A thing can\'t be its own %s.' % what.lower())
        return k

    def num(x, kind=float):
        if x is None or x == '':
            return None
        return kind(x)
    if name not in refprops.TAGS:
        raise ValueError('No property %s.' % name)
    if name in ('persistent', 'disabled', 'sandbox', 'opendefault'):
        return bool(v)
    if name == 'rflags':
        return int(v) & ~refprops.NOT_MINE
    if name == 'edid':
        return _check_ref_edid(v, keys)
    if v is None or v == '' or v == []:
        return None if name not in ('linked', 'loctypes') else []
    if name == 'owner':
        o = rec(v.get('owner'), ('FACT', 'NPC_'), 'An owner')
        if not o:
            return None
        rank = num(v.get('rank'), int) if S._rec_type(o) == 'FACT' else None
        return {'owner': o, 'rank': rank}
    if name == 'lock':
        level = int(v.get('level', 1))
        if level not in (0,) + tuple(n for n, _x in refprops.LOCK_LEVELS):
            raise ValueError('A lock level is one of %s.' % ', '.join(x for _n, x in refprops.LOCK_LEVELS))
        return {'level': level, 'key': rec(v.get('key'), ('KEYM',), 'A key'), 'leveled': bool(v.get('leveled'))}
    if name == 'parent':
        r = ref(v.get('ref'), 'Enable parent')
        return {'ref': r, 'opposite': bool(v.get('opposite')), 'popin': bool(v.get('popin'))} if r else None
    if name == 'linked':
        return [{'keyword': rec(x.get('keyword'), ('KYWD',), 'A linked reference\'s keyword'),
                 'ref': ref(x.get('ref'), 'Linked reference')} for x in v if x.get('ref')]
    if name == 'activate':
        refs = [{'ref': ref(x.get('ref'), 'Activate parent'), 'delay': num(x.get('delay')) or 0.0}
                for x in v.get('refs', []) if x.get('ref')]
        return {'parent_only': bool(v.get('parent_only')), 'refs': refs} if refs else None
    if name == 'loctypes':
        return [rec(x, ('LCRT',), 'A location ref type') for x in v if x]
    if name == 'zone':
        return rec(v, ('ECZN',), 'An encounter zone')
    if name == 'emittance':
        return rec(v, ('LIGH', 'REGN'), 'Emittance')
    if name == 'multibound':
        return ref(v, 'Multibound')
    if name == 'attach':
        return ref(v, 'Attach reference')
    if name == 'patrol':
        if any(_props_raw_has(k, 'XRMR') for k in keys):
            raise ValueError('A room marker can\'t be a patrol point.')
        t = num(v.get('time')) or 0.0
        if t < 0:
            raise ValueError('The idle time is 0 seconds or more.')
        topics = []
        for x in v.get('topics') or []:
            if int(x.get('type') or 0) == 1:
                topics.append({'type': 1, 'topic': None, 'subtype': str(x.get('subtype') or '')[:4]})
            else:
                topics.append({'type': 0, 'topic': rec(x.get('topic'), ('DIAL',), 'A patrol topic'), 'subtype': ''})
        return {'time': t, 'idle': rec(v.get('idle'), ('IDLE',), 'The idle'), 'topics': topics}
    if name == 'count':
        n = num(v, int)
        if n is not None and not 1 <= n <= 0x7FFFFFFF:
            raise ValueError('A count is 1 or more.')
        return n
    if name == 'levelmod':
        n = num(v, int)
        if n is not None and not 0 <= n < len(refprops.LEVEL_MODS):
            raise ValueError('A level modifier is one of %s.' % ', '.join(refprops.LEVEL_MODS))
        return n
    if name in ('health', 'charge', 'radius'):
        return num(v)
    if name == 'light':
        return {x: num(v.get(x)) or 0.0 for x in ('fov', 'fade', 'cap', 'bias')}
    if name == 'marker':
        out = {}                                # (what isn't given stays as it is: flags alone keep the name)
        if 'type' in v:
            out['type'] = int(v['type'] or 0)
            if not 0 <= out['type'] < 256:
                raise ValueError('No such map marker type.')
        if 'flags' in v:
            out['flags'] = int(v['flags'] or 0) & 7
        if 'name' in v:
            out['name'] = str(v['name'] or '')
        return out
    raise ValueError(name)


def ref_props_set(body):
    """Properties of one or several placed references ({keys: [...] or key, set: {name: value}}): one Undo."""
    keys = body.get('keys') or [body['key']]
    for k in keys:
        if not S._ref_type(k):
            raise ValueError('%s isn\'t a placed reference.' % k)
    body = dict(body, set=dict(body['set']))
    rep = body['set'].pop('edid_replace', None)
    if rep is not None:
        return _edids_replace(keys, rep)
    one = body['set'].pop('rflag', None)        # ({bit, on}: one header flag, each thing's other bits kept)
    if one is not None:
        bit = int(one['bit'])
        if not 0 <= bit < 32 or (1 << bit) & refprops.NOT_MINE:
            raise ValueError('That flag isn’t one to set here.')
    sets = {n: S._check_prop(n, v, keys) for n, v in body['set'].items()}
    skipped = 0
    if one is not None:
        # (a bit means different things on different kinds: bit 9 is Hidden from local map on a static, Casts shadows
        # on a light. Several things selected: only those whose kind has this flag under the same name)
        def flag_name(k):
            bt = S._ref_base(k)[1]
            return {b: n for b, n, _t in refprops.flag_list('NPC_' if S._ref_type(k) == 'ACHR' else bt)}.get(bit)
        want = flag_name(keys[0])
        if want is None:
            raise ValueError('That flag isn’t one this kind of thing has.')
        mine = [k for k in keys if flag_name(k) == want]
        skipped = len(keys) - len(mine)
        keys = mine
    changes = {}
    for k in keys:
        st = S._ref_state(k)
        props = dict(st.get('props') or {})
        was = props.get('marker') if 'marker' in props else None
        props.update(sets)
        if isinstance(sets.get('marker'), dict):        # (map marker parts not given: this one's own, kept)
            if was is None:
                was = S._props_of(k).get('marker')
            m = {'name': '', 'flags': 0, 'type': 0}
            m.update(was or {})
            m.update(sets['marker'])
            props['marker'] = m
        if one is not None:
            cur = props['rflags'] if props.get('rflags') is not None else S._props_of(k).get('rflags', 0)
            props['rflags'] = (cur | (1 << bit)) if one.get('on') else (cur & ~(1 << bit))
        st = dict(st, props=props)
        if 'disabled' in sets and st.get('removed') and not sets['disabled']:
            pass                                # (a removed thing stays removed: Revert or Undo brings it back)
        changes[k] = st
    first = next(iter(sets), '') or ('rflags' if one is not None else '')
    label = body.get('label') or {'owner': 'Owner', 'lock': 'Lock', 'parent': 'Enable parent', 'linked': 'Linked references',
                                  'activate': 'Activate parents', 'loctypes': 'Location ref type', 'zone': 'Encounter zone',
                                  'persistent': 'Persistent', 'disabled': 'Initially disabled', 'count': 'Count',
                                  'health': 'Health', 'charge': 'Charge', 'levelmod': 'Level modifier', 'radius': 'Light radius',
                                  'light': 'Light fade', 'marker': 'Map marker', 'sandbox': 'Ignored by sandbox',
                                  'opendefault': 'Open by default', 'emittance': 'Emittance', 'multibound': 'Multibound',
                                  'attach': 'Attach reference', 'patrol': 'Patrol data', 'edid': 'Editor ID'}.get(first, 'Properties')
    if first == 'rflags' and one is not None:
        bt = S._ref_base(keys[0])[1]
        names = {b: n for b, n, _t in refprops.flag_list('NPC_' if S._ref_type(keys[0]) == 'ACHR' else bt)}
        label = '%s %s' % (names.get(int(one['bit']), 'Flag'), 'on' if one.get('on') else 'off')
    if len(keys) > 1:
        label += ' (%d things)' % len(keys)
    S.ED.apply(label, changes)
    return {'edits': S.ED.summary(), 'props': S.ref_props(keys[0]), 'skipped': skipped}


def _check_ref_edid(v, keys):
    """A placed thing's editor ID as typed: none (empty) takes it away; else letters, digits and _ only, one thing's
    own, and no other form's (the load order's, a renamed or new record's, another placed thing's unsaved one)."""
    v = str(v or '').strip()
    if not v:
        return None
    if len(keys) != 1:
        raise ValueError('An editor ID belongs to one thing: select just one.')
    if not re.fullmatch(r'[A-Za-z0-9_]+', v):
        raise ValueError('An editor ID is letters, digits and _ only.')
    own = (S._props_of(keys[0]) or {}).get('edid') or ''
    if v.lower() == own.lower():
        return v
    if S._edid_taken(v):
        raise ValueError('%s is already another form\'s editor ID.' % v)
    for store in (S.ED.refs, S.ED.new):
        for k, st in store.items():
            if k != keys[0] and isinstance(st, dict) and ((st.get('props') or {}).get('edid') or '').lower() == v.lower():
                raise ValueError('%s is already another placed thing\'s editor ID.' % v)
    return v


def _edids_replace(keys, rep):
    """The Reference Batch Action's Replace Editor IDs: in each selected thing's editor ID, find -> with (as typed,
    case kept); things without the text are left. Every new name checked as one typed by hand, and against each
    other; one Undo."""
    find, to = str(rep.get('find') or ''), str(rep.get('with') or '')
    if not find:
        raise ValueError('Type the part of the editor IDs to replace.')
    cur = {}
    for k in keys:
        props = S._ref_state(k).get('props') or {}
        cur[k] = props['edid'] if 'edid' in props else (S._props_of(k) or {}).get('edid')
    new = {k: e.replace(find, to) for k, e in cur.items() if e and find in e}
    if not new:
        raise ValueError('None of the selected things has %s in its editor ID.' % find)
    seen = {}
    for k, v in new.items():
        if v and v.lower() in seen:
            raise ValueError('Two of them would both be %s.' % v)
        if v:
            seen[v.lower()] = k
    # (names the changing things give up may be taken by each other; the unchanged selected keep theirs)
    old_names = {cur[k].lower() for k in new}
    for k, e in cur.items():
        if k not in new and e and e.lower() in seen:
            raise ValueError("%s is already another placed thing's editor ID." % e)
    changes = {}
    for k, v in new.items():
        if v:
            if not re.fullmatch(r'[A-Za-z0-9_]+', v):
                raise ValueError('%s: an editor ID is letters, digits and _ only.' % v)
            if v.lower() not in old_names:
                if S._edid_taken(v):
                    raise ValueError('%s is already another form\'s editor ID.' % v)
                for store in (S.ED.refs, S.ED.new):
                    for k2, st in store.items():
                        if k2 not in new and isinstance(st, dict) and ((st.get('props') or {}).get('edid') or '').lower() == v.lower():
                            raise ValueError('%s is already another placed thing\'s editor ID.' % v)
        st = S._ref_state(k)
        changes[k] = dict(st, props=dict(st.get('props') or {}, edid=v or None))
    S.ED.apply('Editor IDs: %s to %s (%d thing%s)' % (find, to or 'nothing', len(changes), '' if len(changes) == 1 else 's'), changes)
    return {'edits': S.ED.summary(), 'props': S.ref_props(keys[0]), 'skipped': len(keys) - len(changes)}


def ref_cell(key):
    """GET /api/ref/cell?key=: the cell a placed thing is in, for Ctrl+L (the CK's Load Cell For Selected Object): an
    unsaved one's (placed or moved there), else the load order's (a world's always-loaded thing: the grid cell it
    stands in)."""
    import useinfo
    if not S._ref_type(key):
        raise ValueError('%s isn\'t a placed thing.' % key)
    st = S.ED.get(key) or {}
    if st.get('cell'):
        return {'cell': st['cell']}
    if key.startswith('+'):
        raise ValueError('Skyforge doesn\'t know where %s is.' % key)
    c = useinfo._where(S, S.GD.from_key(key))
    if c is None:
        raise ValueError('%s isn\'t in a place Skyforge can open.' % key)
    return {'cell': S.GD.key(c)}


def _props_raw_has(key, tag):
    """Whether a placed reference of the load order carries field tag (a room marker's XRMR…); new ones don't."""
    if str(key).startswith('+'):
        return False
    fid = S.GD.from_key(key)
    if fid not in S.GD.forms:
        return False
    i, rec = S.GD.forms[fid]
    return any(t == tag for t, _b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)))

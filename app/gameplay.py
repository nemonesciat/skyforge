"""Gameplay windows (the Gameplay menu): the game's skills with their perk trees, its magic and its arms and armour,
as lists with the numbers that matter, read from the records with the unsaved edits laid over (server.record_plain).
The Object Window lists records by name only; these say what each one is and does.

GET /api/gameplay/skills  the actor values that have a perk tree (AVIF with PNAM nodes holding perks), learned from
                          the data: the game's 18 skills, the DLC's and mods' own trees too. [{key, name, edid, abbr,
                          perks, plugin, changed}] in the game's skill order, others after by name.
GET /api/gameplay/magic   spells, powers, abilities… (SPEL by SPIT type), shouts (SHOU with their words),
                          enchantments (ENCH) and scrolls (SCRL): [{key, type, kind, name, edid, school, level, cost,
                          …}]. School and level are the first effect's with a school (the magic effect's DATA).
GET /api/gameplay/arms    weapons (WEAP, kind by DNAM's animation type), armour (ARMO by BOD2 type and slots) and
                          ammunition (AMMO): [{key, type, kind, sub, name, damage | rating, weight, value, ench, …}].
Each takes keys=a,b to answer only those rows, and edited=1 for those plus every record with unsaved changes
(the page's refresh after an edit or Undo: rows asked for but not answered are gone). bind(server) is called once by server.py."""
import struct

import schema

S = None            # server.py, as it runs


def bind(server):
    global S
    S = server


# ---------- reading ----------
def _keys_of(rtype):
    """Every record of a type as keys: the load order's winners, then the edits' new ones."""
    out = [S.GD.key(f) for f in S._types()[0].get(rtype, ()) if S.GD.forms[f][1].tag == rtype]
    out += [k[1:] for k, e in S.ED.records.items() if '_from' in e and e.get('_type') == rtype]
    return out


def _source(key):
    """(plugin index, Record) the key's fields come from: a new record's source."""
    fid = S.GD.from_key(S._new_rec(key)['_from']) if key.startswith('+R') else S.GD.from_key(key)
    return S.GD.forms[fid]


def _raw(key, tag):
    """A field's bytes as the load order has it (or a new record's source)."""
    i, rec = _source(key)
    import tes4
    return next((b for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)) if t == tag), b'')


def _plain(key):
    return {p['path']: p['value'] for p in S.record_plain(key if key.startswith('+R') else S.GD.from_key(key))}


def _base(key, rtype):
    """What every row says: key, type, name, editor ID, the file it's from, changed / new."""
    new = key.startswith('+R')
    e = S.ED.records.get('%' + key) or {}
    if new:
        edid, plugin = e.get('EDID', ''), 'new'
    else:
        fid = S.GD.from_key(key)
        edid, plugin = S.GD.edid(fid), S.fname(S.GD.forms[fid][0])
    return {'key': key, 'type': rtype, 'edid': edid, 'plugin': plugin, 'new': new, 'changed': bool(e) and not new}


def _pair(v):
    """A form field's value as [key, name], or None."""
    if isinstance(v, list) and v and v[0]:
        return [v[0], v[1] if len(v) > 1 else v[0]]
    if isinstance(v, str) and v:
        try:
            return [v, S._rec_name(S._rfid(v))]
        except (KeyError, ValueError):
            return [v, v]
    return None


def _wanted(q):
    """The rows asked for: keys=a,b (those), with edited=1 every record with unsaved changes too; None = all."""
    keys = {k for k in (q.get('keys') or '').split(',') if k}
    if q.get('edited'):
        keys |= {k[1:] for k in S.ED.records if k.startswith('%')}
        return keys
    return keys or None


def _rows(types, row, q):
    want = _wanted(q)
    out = []
    for t in types:
        for k in _keys_of(t):
            if want is not None and k not in want:
                continue
            try:
                out.append(row(k, t))
            except (KeyError, ValueError, struct.error):
                continue                    # (a record whose fields don't read: left out, not the whole list)
    return out


# ---------- skills and their perk trees ----------
def _skill_rank(name):
    low = [s.lower() for s in schema.SKILL_ORDER]
    n = (name or '').lower()
    return (low.index(n), '') if n in low else (len(low), n)


def skills(q):
    out = []
    want = _wanted(q)
    for k in _keys_of('AVIF'):
        if want is not None and k not in want:
            continue
        p = _plain(k)
        nodes = [n for n in (p.get('PNAM') or []) if (n.get('perk') or [''])[0]]
        if not nodes:
            continue
        r = _base(k, 'AVIF')
        r.update(name=p.get('FULL') or r['edid'], abbr=p.get('ANAM') or '', perks=len(nodes),
                 desc=p.get('DESC') or '')
        out.append(r)
    out.sort(key=lambda r: _skill_rank(r['name']))
    return {'skills': out}


# ---------- magic ----------
SPELL_KINDS = {0: 'spell', 1: 'disease', 2: 'power', 3: 'lesser', 4: 'ability', 5: 'poison', 10: 'addiction',
               11: 'voice'}


def _schools():
    """{magic effect key: (school name or '', lowest skill level)} made as asked, once a call."""
    memo = {}

    def of(key):
        if key not in memo:
            try:
                d = _plain(key)
                sk = d.get('DATA.skill', -1)
                memo[key] = (schema.SKILLS.get(sk, '') if sk not in (-1, None) else '', d.get('DATA.level') or 0)
            except (KeyError, ValueError):
                memo[key] = ('', 0)
        return memo[key]
    return of


def _school(effects, of):
    """The first effect with a school: (school, level); none: ('', 0)."""
    for x in effects or []:
        e = _pair(x.get('effect'))
        if e:
            sc, lv = of(e[0])
            if sc:
                return sc, lv
    return '', 0


def magic(q):
    of = _schools()

    def row(k, t):
        p = _plain(k)
        r = _base(k, t)
        r['name'] = p.get('FULL') or ''
        fx = p.get('EFID') or []
        r['effects'] = [(_pair(x.get('effect')) or ['', ''])[1] for x in fx]
        if t in ('SPEL', 'SCRL', 'ENCH'):
            r['school'], r['level'] = _school(fx, of)
        if t == 'SPEL':
            r['kind'] = SPELL_KINDS.get(p.get('SPIT.type'), 'other')
            r['cost'] = p.get('SPIT.cost') or 0
            r['flags'] = p.get('SPIT.flags') or 0
            r['cast'] = schema.CAST.get(p.get('SPIT.cast'), '')
            r['delivery'] = schema.DELIVERY.get(p.get('SPIT.delivery'), '')
        elif t == 'SCRL':
            r['kind'] = 'scroll'
            r.update(cost=p.get('SPIT.cost') or 0, flags=p.get('SPIT.flags') or 0, value=p.get('DATA.value') or 0, weight=p.get('DATA.weight') or 0,
                     cast=schema.CAST.get(p.get('SPIT.cast'), ''), delivery=schema.DELIVERY.get(p.get('SPIT.delivery'), ''))
        elif t == 'ENCH':
            r['kind'] = 'staff' if p.get('ENIT.type') == 12 else 'enchantment'
            r.update(cost=p.get('ENIT.cost') or 0, flags=p.get('ENIT.flags') or 0, charge=p.get('ENIT.charge') or 0,
                     cast=schema.CAST.get(p.get('ENIT.cast'), ''), delivery=schema.DELIVERY.get(p.get('ENIT.delivery'), ''))
        elif t == 'SHOU':
            r['kind'] = 'shout'
            words = []
            for w in p.get('SNAM') or []:
                wd, sp = _pair(w.get('word')), _pair(w.get('spell'))
                words.append({'word': wd, 'spell': sp, 'recovery': w.get('recovery') or 0})
            r['words'] = words
            r['school'], r['level'] = '', 0
        r['hide'] = not r['name']
        return r
    return {'rows': _rows(('SPEL', 'SHOU', 'ENCH', 'SCRL'), row, q)}


# ---------- arms and armour ----------
WEAPON_KINDS = {0: ('fist', 'Hand to hand'), 1: ('one', 'Sword'), 2: ('one', 'Dagger'), 3: ('one', 'War axe'),
                4: ('one', 'Mace'), 5: ('two', 'Greatsword'), 6: ('two', 'Battleaxe'), 7: ('bow', 'Bow'),
                8: ('staff', 'Staff'), 9: ('bow', 'Crossbow')}
SLOT_ORDER = (0x4, 0x200, 0x1, 0x2, 0x1000, 0x8, 0x80, 0x20, 0x40, 0x10, 0x100, 0x800, 0x400, 0x2000)
JEWEL = 0x20 | 0x40 | 0x1000


def _slot_name(slots):
    if slots & 0x2 and not slots & 0x4:
        return 'Head'                       # (hoods and helmets take the hair slot, many without the head's)
    for b in SLOT_ORDER:
        if slots & b:
            return schema.BODY[b]
    return ''


def arms(q):
    def row(k, t):
        p = _plain(k)
        r = _base(k, t)
        r['name'] = p.get('FULL') or ''
        r['value'] = p.get('DATA.value') or 0
        r['weight'] = p.get('DATA.weight') or 0
        r['ench'] = _pair(p.get('EITM'))
        words = {(w[1] if isinstance(w, list) and len(w) > 1 else '') for w in p.get('KWDA') or []}
        hidden = False
        if t == 'WEAP':
            d = _raw(k, 'DNAM')
            anim = d[0] if d else 0
            r['kind'], r['sub'] = WEAPON_KINDS.get(anim, ('other', 'Other'))
            if anim == 6 and 'WeapTypeWarhammer' in words:
                r['sub'] = 'Warhammer'
            r['damage'] = p.get('DATA.damage') or 0
            r['speed'] = p.get('DNAM.speed') or 0
            hidden = len(d) >= 14 and bool(struct.unpack_from('<H', d, 12)[0] & 0x80)
        elif t == 'ARMO':
            slots, kind = p.get('BOD2.slots') or 0, p.get('BOD2.kind')
            r['sub'] = _slot_name(slots)
            r['kind'] = ('shield' if slots & 0x200 else
                         'jewel' if kind == 2 and slots & JEWEL and not slots & (0x4 | 0x1 | 0x8 | 0x80) else
                         {0: 'light', 1: 'heavy', 2: 'cloth'}.get(kind, 'cloth'))
            r['armour'] = {0: 'Light', 1: 'Heavy', 2: 'Clothing'}.get(kind, '')
            r['rating'] = (p.get('DNAM.rating') or 0) / 100
            hidden = bool(_source(k)[1].flags & 0x4)
        else:
            d = _raw(k, 'DATA')
            flags = struct.unpack_from('<I', d, 4)[0] if len(d) >= 8 else 0
            r['kind'], r['sub'] = ('arrow', 'Arrow') if flags & 0x4 else ('bolt', 'Bolt')
            r['damage'] = p.get('DATA.damage') or 0
            hidden = bool(flags & 0x2)
        r['hide'] = hidden or not r['name']
        return r
    return {'rows': _rows(('WEAP', 'ARMO', 'AMMO'), row, q)}


GET = {'/api/gameplay/skills': skills, '/api/gameplay/magic': magic, '/api/gameplay/arms': arms}

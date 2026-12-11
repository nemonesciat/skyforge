"""People: player homes, companions and spouses, a person's dialogue and voices.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import json
import os
import re
import struct

import cellprops
import espwrite
import home
import hostos
import sound
import tes4
import voice

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- Player home (right-click in an interior › Make it a player home…) ----------
# As the game's own houses are (measured over Breezehome, Honeyside, Proudspire, Vlindrel Hall, Hjerim, 30 Nov 2026):
# the encounter zone NoResetZone (never resets: what's left there stays); a location of its own with LocTypeDwelling,
# LocTypeHouse and LocTypePlayerHouse (spouses move to such a place; the game's lines about the player's house look for
# it), inside the location the cell had; the cell Public (no trespassing) with no owner; the player's bed owned by
# PlayerBedOwnership (the bed of the player and a spouse), a housecarl's by PlayerHousecarlFaction; the doors leading
# out owned by PlayerFaction (their locks are the player's).
HOME = {'zone': 'Skyrim.esm:0F90B1', 'like': 'Skyrim.esm:01F86F', 'bed': 'PlayerBedOwnership',
        'housecarl': 'PlayerHousecarlFaction', 'doors': 'PlayerFaction',
        'keywords': ('LocTypeDwelling', 'LocTypeHouse', 'LocTypePlayerHouse')}
PUBLIC_AREA = 0x20


def _by_edid(edid, rtype=None):
    for fid in S._edid_all().get(edid.lower(), ()):
        if rtype is None or S.GD.forms[fid][1].tag == rtype:
            return S.GD.key(fid)
    return None


def _home_things(ck):
    things = S.cell(ck)['things'] if ck.startswith('+C') else S.cell_things(S.GD.from_key(ck))
    return [t for t in things if t.get('state') != 'removed']


def _beds(things):
    """The beds placed here, biggest first (a double before a single, a child's bed last; bedrolls left out)."""
    out = []
    for t in things:
        e = (t.get('base') or '').lower()
        if t.get('type') != 'FURN' or 'bed' not in e or 'bedroll' in e:
            continue
        ob = S._obnd(t.get('bkey')) if t.get('bkey') else None
        area = abs((ob[3] - ob[0]) * (ob[4] - ob[1])) if ob else 0
        out.append((('child' in e), -area, t['key'], t))
    return [x[3] for x in sorted(out, key=lambda x: x[:3])]


def home_info(ck):
    """{cell, name, home (it is one already), location, beds: [[key, name]], doors, respawns: [names of containers that
    respawn: what's put in them can go]}."""
    if not (ck.startswith('+C') or S.GD.from_key(ck) in S.GD.interiors):
        raise ValueError('A player home is an interior: open one.')
    cp = cellprops.current(S.GD, S.ED, ck)
    loc = cp.get('location')
    kws = set()
    if loc:
        try:
            kws = {(k[0] if isinstance(k, list) else k) for k in (S._plain_of(loc).get('KWDA') or [])}
        except (KeyError, ValueError):
            pass
    ph = S._by_edid('LocTypePlayerHouse', 'KYWD')
    things = S._home_things(ck)
    respawns = []
    for t in things:
        if t.get('type') == 'CONT' and t.get('bkey'):
            try:
                i, rec = S.GD.forms[S._base_fid(t['bkey'])]
                d = S.GD.plugins[i].fields(rec).get('DATA', b'\0')
                if d[0] & 2:
                    respawns.append(t.get('name') or t.get('base'))
            except (KeyError, ValueError):
                pass
    name = S.ED.places[ck].get('name') if ck.startswith('+C') else (S.ED.cellinfo.get('@' + ck) or {}).get('name', S.GD.name(S.GD.from_key(ck)))
    return {'cell': ck, 'name': name or '', 'home': bool(ph and ph in kws and cp.get('zone') == S.HOME['zone']),
            'location': [loc, S._label(loc)] if loc else None, 'zone': cp.get('zone'),
            'beds': [[t['key'], t.get('name') or t.get('base')] for t in S._beds(things)],
            'doors': sum(1 for t in things if t.get('door')), 'respawns': sorted(set(respawns))}


def home_make(body):
    """{cell, housecarl (a second bed for a housecarl), name}: the cell made a player home as the game's are. One Undo."""
    ck = body['cell']
    info = S.home_info(ck)
    name = (body.get('name') or info['name'] or 'Home').strip()
    label = 'Player home: %s' % name
    start = len(S.ED.undo)
    cp = cellprops.current(S.GD, S.ED, ck)
    # (a location of its own, inside the one the cell had, unless it has a player house location already)
    loc = cp.get('location')
    ph = S._by_edid('LocTypePlayerHouse', 'KYWD')
    kws = set()
    if loc:
        try:
            kws = {(k[0] if isinstance(k, list) else k) for k in (S._plain_of(loc).get('KWDA') or [])}
        except (KeyError, ValueError):
            pass
    if ph not in kws:
        stem = re.sub(r'[^A-Za-z0-9]', '', name)[:40] or 'Home'
        edid, n = stem + 'Location', 1
        while S._edid_taken(edid):
            n += 1
            edid = '%sLocation%d' % (stem, n)
        key = S.ED.new_record_key()
        e = {'_from': S.HOME['like'], '_type': 'LCTN', 'EDID': edid, '_only': ['EDID', 'FULL', 'KWDA'] + (['PNAM'] if loc else []),
             'FULL': name, 'KWDA': [k for k in (S._by_edid(w, 'KYWD') for w in S.HOME['keywords']) if k]}
        if loc:
            e['PNAM'] = loc
        S.ED.apply(label, {'%' + key: e})
        loc = key
    props = {'zone': S.HOME['zone'], 'location': loc, 'flags': (cp.get('flags') or 0) | S.PUBLIC_AREA}
    if cp.get('owner'):
        props['owner'] = None
    cellprops.set_props(S.GD, S.ED, {'id': ck, 'props': props}, lambda *a: None)
    # (the player's bed; a housecarl's when asked and there's another; the doors out)
    beds = S._beds(S._home_things(ck))
    own = []
    if beds:
        own.append((beds[0]['key'], S._by_edid(S.HOME['bed'], 'FACT')))
    if body.get('housecarl') and len(beds) > 1:
        own.append((beds[1]['key'], S._by_edid(S.HOME['housecarl'], 'FACT')))
    for t in S._home_things(ck):
        if t.get('door'):
            own.append((t['key'], S._by_edid(S.HOME['doors'], 'FACT')))
    for k, fac in own:
        if fac:
            S.ref_props_set({'key': k, 'set': {'owner': {'owner': fac, 'rank': None}}})
    if len(S.ED.undo) - start > 1:
        S.ED.merge_last(len(S.ED.undo) - start, label)
    return {'edits': S.ED.summary(), 'home': S.home_info(ck), 'bed': beds[0]['key'] if beds else None,
            'doors': sum(1 for k, f in own if f and f == S._by_edid(S.HOME['doors'], 'FACT'))}


# ---------- Companions (right-click a person › Companion…): follower, spouse, friend of the player ----------
# As the game's own followers and spouses are made (measured from its records, 30 Nov 2026): the generic "Follow me.
# I need your help." line asks PotentialFollowerFaction (the game's followers rank 0, CurrentFollowerFaction -1),
# not a Hireling, a voice in VoicesFollowerAll and GetRelationshipRank with the player >= 1 (Friend); marriage asks
# PotentialMarriageFaction, a voice in VoicesMarriageAll and the same friendship. The game's followers behave alike:
# aggressive, brave, no crimes, helps allies (Uthgerd, Faendal, Jenassa...).
COMPANION = {'follower': ('Skyrim.esm:05C84D', 0), 'current': ('Skyrim.esm:05C84E', -1),
             'spouse': ('Skyrim.esm:019809', 0), 'voices_follower': 'Skyrim.esm:0C78E7',
             'voices_spouse': 'Skyrim.esm:047A00', 'player': 'Skyrim.esm:000007'}
FOLLOWER_AI = {'AIDT.aggression': 1, 'AIDT.confidence': 3, 'AIDT.morality': 3, 'AIDT.assistance': 1}


def _plain_of(key):
    return {p['path']: p['value'] for p in S.record_plain(key if key.startswith('+R') else S.GD.from_key(key))}


def _flst_keys(key):
    """The forms in a form list, as keys."""
    try:
        got = S._plain_of(key).get('LNAM') or []
    except (KeyError, ValueError):
        return []
    return [v[0] if isinstance(v, list) else v for v in got]


def companion_get(npc):
    """{follower, spouse, friend: the player's relationship (rank name) or None, voice: [key, name], voice_ok:
    {follower, spouse}, voices: {follower, spouse: [[key, name]] of this person's sex}, behaves (as the game's
    followers), unique}."""
    npc = S._npc_key(npc)
    p = S._plain_of(npc)
    facs = {r['faction'][0]: r['rank'] for r in p.get('SNAM') or []}
    voice = p.get('VTCK') or ['', '']
    voice = voice[0] if isinstance(voice, list) else voice
    female = bool((p.get('ACBS.flags') or 0) & 1)
    rel = next((r for r in S.relationships(npc)['relationships'] if r['other'][0] == S.COMPANION['player']), None)

    def voices(lst):
        out = []
        for k in S._flst_keys(S.COMPANION[lst]):
            e = S._edid_of(k)
            if e.lower().startswith('female') == female:
                out.append([k, e])
        return sorted(out, key=lambda v: v[1])
    vf, vs = voices('voices_follower'), voices('voices_spouse')
    return {'npc': npc, 'name': S._rec_name(S._rfid(npc)), 'follower': S.COMPANION['follower'][0] in facs,
            'spouse': S.COMPANION['spouse'][0] in facs,
            'friend': rel['rank_name'] if rel and rel['rank'] <= 3 else None,
            'friend_key': rel['key'] if rel else None,
            'voice': [voice, S._edid_of(voice) if voice else ''],
            'voice_ok': {'follower': any(v[0] == voice for v in vf), 'spouse': any(v[0] == voice for v in vs)},
            'voices': {'follower': vf, 'spouse': vs},
            'behaves': all(p.get(k) == v for k, v in S.FOLLOWER_AI.items()),
            'unique': bool((p.get('ACBS.flags') or 0) & 0x20)}


def companion_set(body):
    """{npc, follower, spouse, voice (a voice type key, or none to keep), behave (the game's followers' behaviour),
    friend (default true)}: the person made (or no longer) a follower / someone to marry, as the game's own are; made
    the player's friend when either is on and they aren't one yet, unless friend is false (a quest makes them a friend
    later: until then the "Follow me" line doesn't show). One Undo. 'warnings': what would still stop it working in the
    game (not unique; a voice the game's follower or marriage lines don't have)."""
    npc = S._npc_key(body['npc'])
    now = S.companion_get(npc)
    p = S._plain_of(npc)
    rows = [dict({'faction': r['faction'][0], 'rank': r['rank']}, **({'_n': r['_n']} if '_n' in r else {}))
            for r in p.get('SNAM') or []]
    keep = {S.COMPANION['follower'][0], S.COMPANION['current'][0], S.COMPANION['spouse'][0]}
    rows = [r for r in rows if r['faction'] not in keep or
            (r['faction'] == S.COMPANION['spouse'][0] and body.get('spouse')) or
            (r['faction'] != S.COMPANION['spouse'][0] and body.get('follower'))]
    have = {r['faction'] for r in rows}
    if body.get('follower'):
        for k in ('follower', 'current'):
            if S.COMPANION[k][0] not in have:
                rows.append({'faction': S.COMPANION[k][0], 'rank': S.COMPANION[k][1]})
    if body.get('spouse') and S.COMPANION['spouse'][0] not in have:
        rows.append({'faction': S.COMPANION['spouse'][0], 'rank': S.COMPANION['spouse'][1]})
    ch = {'SNAM': rows}
    if body.get('voice'):
        if S._rec_type(body['voice']) != 'VTYP':
            raise ValueError('A voice is a Voice Type record.')
        ch['VTCK'] = body['voice']
    if body.get('behave'):
        ch.update(S.FOLLOWER_AI)
    who = now['name'] or npc
    label = 'Companion: %s' % who
    start = len(S.ED.undo)
    S.record_edit({'key': npc, 'set': ch, 'label': label})
    if (body.get('follower') or body.get('spouse')) and not now['friend'] and body.get('friend', True) is not False:
        if now['friend_key']:           # (an acquaintance or worse already: raised to Friend, not a second one made)
            S.record_edit({'key': now['friend_key'], 'set': {'DATA.rank': 3}, 'label': label})
        else:
            S.relationship_add({'npc': npc, 'other': S.COMPANION['player'], 'rank': 3})     # (Friend: rank 1 in game terms)
    if len(S.ED.undo) - start > 1:
        S.ED.merge_last(len(S.ED.undo) - start, label)
    got = S.companion_get(npc)
    warn = []
    if (body.get('follower') or body.get('spouse')) and not got['unique']:
        warn.append('Not unique (ACBS.flags 0x20): a follower or spouse should be one person; set it in the record.')
    for role in ('follower', 'spouse'):
        if body.get(role) and not got['voice_ok'][role]:
            warn.append('%s can\'t be a %s\'s voice: the game\'s %s lines are only in %s.' % (
                got['voice'][1] or 'No voice', role, role, ', '.join(v[1] for v in got['voices'][role][:8]) or 'none'))
    if (body.get('follower') or body.get('spouse')) and not got['friend']:
        warn.append('Not the player\'s friend yet: the "Follow me" line waits until something makes them one '
                    '(a quest step\'s friendship).')
    out = {'edits': S.ED.summary(), 'companion': got}
    if warn:
        out['warnings'] = warn
    return out


def relationship_remove(body):
    """A relationship taken away ({key}), one Undo: a new one is deleted; one of the load order's is written into
    the plugin marked deleted (as the CK deletes a record)."""
    key = body['key']
    if key.startswith('+R'):
        return S.record_delete(body)
    fid = S.GD.from_key(key)
    if fid not in S.GD.forms or S.GD.forms[fid][1].tag != 'RELA':
        raise ValueError('That isn\'t a relationship.')
    S.ED.apply('Remove relationship %s' % (S.GD.edid(fid) or key), {'%' + key: {'_deleted': True}})
    return {'edits': S.ED.summary()}


def skill_trees_of(key):
    """The skill trees (AVIF) a perk is in, with these edits: [{key, name}]. The game's perk menus show only those."""
    v = S._rfid(key)
    out = []
    avifs = [(S.GD.key(f), f) for f in S._types()[0].get('AVIF', ())]
    avifs += [(k[1:], None) for k, e in S.ED.records.items() if e.get('_type') == 'AVIF' and '_from' in e]
    for k, fid in avifs:
        if fid is None or '%' + k in S.ED.records:
            tree = next((p['value'] for p in S.record_plain(k if fid is None else fid) if p['path'] == 'PNAM'), [])
            hit = any((n.get('perk') or [''])[0] == key for n in tree)
        else:
            i, rec = S.GD.forms[fid]
            perks = (struct.unpack('<I', b)[0] for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))
                     if t == 'PNAM' and len(b) == 4)
            hit = any(p and S.GD.to_global(i, p) == v for p in perks)
        if hit:
            out.append({'key': k, 'name': S._rec_name(S._rfid(k))})
    return {'trees': out}


# ---------- a person's dialogue (the Dialogue card): their lines, and adding one as the CK would ----------
# a topic's subtype (DIAL SNAM) in words, for topics the player doesn't start (greetings, chatter, combat…)
SUBTYPES = {b'CUST': 'Topic', b'HELO': 'Hello', b'IDLE': 'Idle chatter', b'GBYE': 'Goodbye', b'ATCK': 'Attack',
            b'HIT_': 'Hit', b'FLEE': 'Flee', b'BLED': 'Bleedout', b'AVTH': 'Avoid threat', b'DETH': 'Death',
            b'LOOT': 'Looting', b'SWMW': 'Spots a weapon', b'TRES': 'Trespass', b'NOTA': 'Notices', b'ASSA': 'Assault',
            b'MURD': 'Murder', b'STEA': 'Steal', b'PICC': 'Pickpocket', b'RCUS': 'Recognises', b'GREE': 'Greeting',
            b'AGRE': 'Agree', b'REFU': 'Refuse', b'SHOW': 'Show', b'FFGP': 'Friendly fire', b'SCEN': 'Scene',
            b'FMFF': 'Follower: make a decision', b'FMTR': 'Follower: trade', b'FMWT': 'Follower: wait',
            b'FMBF': 'Follower: commands', b'BRIB': 'Bribe', b'INTI': 'Intimidate', b'PERS': 'Persuade',
            b'NOTI': 'Noticed', b'LOCT': 'Lost', b'TAUT': 'Taunt', b'POAT': 'Power attack', b'BLOC': 'Block',
            b'ALIL': 'Alert idle', b'NOTA': 'Notices', b'LOIL': 'Lost idle', b'NORM': 'Back to normal', b'ALKL': 'Ally killed'}
_said = {}          # {id(GD): {NPC_ form: [INFO forms]}}: lines conditioned on a person (GetIsID) or spoken by them


def _said_index():
    if id(S.GD) in S._said:
        return S._said[id(S.GD)]
    S._said.clear()
    idx = S._said[id(S.GD)] = {}
    for fid, (i, rec) in S.GD.forms.items():
        if rec.tag != 'INFO':
            continue
        for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)):
            v = None
            if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == 72 and b[0] >> 5 == 0:
                v = struct.unpack_from('<I', b, 12)[0]               # (GetIsID <someone> ==)
            elif t == 'ANAM' and len(b) == 4:
                v = struct.unpack('<I', b)[0]                        # (the speaker)
            if v:
                idx.setdefault(S.GD.to_global(i, v), []).append(fid)
    for k in idx:
        idx[k] = list(dict.fromkeys(idx[k]))
    return idx


def _person(key):
    """A person's base form key, from their key or a placed reference's."""
    if key.startswith('+R'):
        return key
    if key.startswith('+'):
        return S.ED.new[key]['base']
    fid = S.GD.from_key(key)
    if S.GD.forms[fid][1].tag in ('ACHR', 'REFR'):
        return S.GD.key(S._base_of(key))
    return key


def _first_line(plain):
    rows = next((p['value'] for p in plain if p['kind'] == 'responses'), [])
    return [r['text'] for r in rows]


def npc_dialogue(key):
    """What a person says: their lines grouped by the topic that starts them (what the player says, or the topic's
    editor ID), the unsaved ones included. {'npc', 'name', 'topics': [{topic, player, quest, lines: [{info, text,
    new, changed}]}]}."""
    npc = S._person(key)
    infos = []
    if not npc.startswith('+R'):
        infos = [S.GD.key(f) for f in S._said_index().get(S.GD.from_key(npc), [])]
    for k, e in S.ED.records.items():          # (unsaved new lines on this person)
        if e.get('_type') == 'INFO' and k[1:] not in infos and npc in S._keys_in(e.get('CTDA') or []) + S._keys_in(e.get('ANAM') or ''):
            infos.append(k[1:])
    topics = {}
    vt = S._person_voice_type(npc)
    for ik in infos:
        if ik.startswith('+R'):
            e = S._new_rec(ik)
            tk = e.get('_topic') or S.GD.key(S.GD.info_topic[S.GD.from_key(e['_from'])])
        else:
            tk = S.GD.key(S.GD.info_topic[S.GD.from_key(ik)]) if S.GD.from_key(ik) in S.GD.info_topic else ''
        if not tk:
            continue
        if tk not in topics:
            tp = {p['path']: p for p in S.record_plain(tk)}
            if tk.startswith('+R'):
                te = S._new_rec(tk)
                quest = te.get('QNAM') or ''
                edid = te.get('EDID', '')
            else:
                quest = tp['QNAM']['value']
                edid = S.GD.edid(S.GD.from_key(tk))
            sub = S.GD.fields(S.GD.from_key(S._new_rec(tk)['_from'] if tk.startswith('+R') else tk)).get('SNAM', b'')
            topics[tk] = {'topic': tk, 'player': tp['FULL']['value'], 'edid': edid,
                          'kind': S.SUBTYPES.get(sub, sub.decode('latin-1', 'replace').strip('\0_')) if sub else 'Topic',
                          'quest': S._rec_name(S._rfid(quest)) if quest else '', 'lines': []}
        voiced = (S.ED.records.get('%' + ik) or {}).get('_voice') or {}
        own = S._own_line(ik)
        row = {'info': ik, 'text': S._first_line(S.record_plain(ik)), 'new': ik.startswith('+R'), 'own': own,
               'changed': '%' + ik in S.ED.records and not espwrite.voice_only(S.ED.records['%' + ik]),
               'voiced': sorted(int(n) for n, v in voiced.items() if v and '|' not in str(n))}
        if not own:             # (a line of the game's: voiced at the game's own path, for this person's voice type)
            row.update(S.game_voice_state(ik, vt))
        topics[tk]['lines'].append(row)
    name = S._rec_name(S._rfid(npc))
    return {'npc': npc, 'name': name, 'topics': list(topics.values()), 'female': S._is_female(npc),
            'lips': bool(voice.lip_tool(os.path.dirname(S.GD.data_dir))), 'speech': hostos.speech_label(), 'vt': vt,
            'fuz': bool(voice.xwma_tool(os.path.dirname(S.GD.data_dir)))}


def _person_voice_type(npc):
    """A person's voice type's editor ID (their VTCK, or their template's), or ''."""
    try:
        if npc.startswith('+R'):
            e = S._new_rec(npc)
            if e.get('VTCK'):
                return S.GD.edid(S.GD.from_key(e['VTCK'])) or ''
            return voice.npc_voice_type(S.GD, S.GD.from_key(e['_from'])) or ''
        e = S.ED.records.get('%' + npc) or {}
        if e.get('VTCK'):
            return S.GD.edid(S.GD.from_key(e['VTCK'])) or ''
        return voice.npc_voice_type(S.GD, S.GD.from_key(npc)) or ''
    except (KeyError, ValueError, IndexError, TypeError):
        return ''


def _is_female(npc):
    try:
        e = S.ED.records.get('%' + npc) or {}
        if 'ACBS.flags' in e:
            return bool(int(e['ACBS.flags']) & 1)
        fid = S.GD.from_key(S._new_rec(npc)['_from']) if npc.startswith('+R') else S.GD.from_key(npc)
        b = S.GD.fields(fid).get('ACBS', b'')
        return bool(len(b) >= 4 and struct.unpack_from('<I', b)[0] & 1)
    except Exception:
        return False


def _own_line(ik):
    """A response of the plugin's own (a new one, or one the active file made): only those get voice files."""
    if ik.startswith('+R'):
        return True
    if not S.ACTIVE:
        return False
    try:
        return S.GD.names[S.GD.from_key(ik) >> 24] == S.ACTIVE.lower()
    except (ValueError, IndexError):
        return False


def _voice_base():
    """The folder the active plugin is saved in (Data, or its mod folder through MO2): voice files go beside it."""
    if not S.ACTIVE:
        return S.GD.data_dir
    return os.path.dirname(S.plugin_path(S.ACTIVE) or os.path.join(S.GD.data_dir, S.ACTIVE))


def _voice_made():
    try:
        return set(json.load(open(os.path.join(home.HOME, 'cache', 'voice-made.json'), encoding='utf-8')))
    except (OSError, ValueError):
        return set()


def _game_line_files(ik):
    """{n: {voice type folder: path under Data without extension}} of a response that isn't the plugin's own. A line
    added here to a game response (its lines changed in the edits) gets its file name too, as its siblings' with its
    own number, for the voice types they're said in (a tester, 5 Dec 2026: the added line had no play button, so no
    voice could be given to it)."""
    try:
        files = voice.game_line_files(S.GD, S.GD.from_key(ik))
    except (KeyError, ValueError, IndexError):
        return {}
    return voice.with_lines(files, (S.ED.records.get('%' + ik) or {}).get('TRDT'))


def _saved_game_voice(stem, made=None):
    """(path, extension) of the voice file Skyforge saved for a game line at stem, beside the active plugin, or None."""
    made = S._voice_made() if made is None else made
    at = hostos.ci_join(S._voice_base(), stem)
    for ext in ('fuz', 'wav'):
        if (at + '.' + ext).lower() in made and os.path.isfile(at + '.' + ext):
            return at + '.' + ext, ext
    return None


def game_voice_state(ik, vt=None):
    """A game response's voices as the page shows them: {types: {n: [voice types the game says it in]}, voiced:
    [n given a voice here (unsaved, or saved by Skyforge beside the active plugin)]}; vt: only that voice type."""
    files = S._game_line_files(ik)
    pending = (S.ED.records.get('%' + ik) or {}).get('_voice') or {}
    pending = {str(k).lower(): v for k, v in pending.items()}
    made = S._voice_made()
    voiced = []
    for n, vts in files.items():
        for t, stem in vts.items():
            if vt and t.lower() != vt.lower():
                continue
            p = pending.get('%d|%s' % (n, t.lower()), pending.get(str(n)))
            if p or (p is None and S._saved_game_voice(stem, made)):
                voiced.append(n)
                break
    # (the archives name folders in lower case: shown by the voice type's own editor ID)
    names = getattr(S.GD, '_vtyp_names', None)
    if names is None:
        names = S.GD._vtyp_names = {S.GD.edid(f).lower(): S.GD.edid(f) for f in S._types()[0].get('VTYP', ())}
    return {'types': {str(n): sorted(names.get(t.lower(), t) for t in v) for n, v in files.items()}, 'voiced': sorted(voiced)}


def voice_set(body):
    """A line's voice ({info, n: its response number, from 1; speak: Windows' voice saying its text, female; or wav:
    a recording, base64; or remove}): kept in cache/voice-src until Save, which puts it where the game looks and makes
    its .lip. One Undo. A response of the game's (or another plugin's) can have one too ({vt}: for that voice type
    only, else every voice type the game says it in): the record stays as it is; Save writes the voice file at the
    game's own path for it (Writer._write_game_voices)."""
    import base64
    import uuid
    ik, n = body['info'], int(body.get('n') or 1)
    own = S._own_line(ik)
    vt = (body.get('vt') or '').strip() if not own else ''
    if not own:
        files = S._game_line_files(ik)
        if not files:
            raise ValueError('No voice type says that line: nobody would be heard saying it.')
        if vt and not any(t.lower() == vt.lower() for t in files.get(n, {})):
            raise ValueError('The game has no %s voice for that line.' % vt)
    slot = '%d|%s' % (n, vt.lower()) if vt else str(n)
    entry = dict(S.ED.records.get('%' + ik) or {})
    voices = {str(k).lower(): v for k, v in (entry.get('_voice') or {}).items()}
    texts = dict(entry.get('_voice_text') or {})
    if body.get('remove'):
        label = "Take a line's voice away"
        if own:
            voices.pop(slot, None)
        else:
            mine = [k for k in voices if k == slot or (not vt and k.startswith('%d|' % n))]
            for k in mine:
                voices.pop(k)
            stems = [st for t, st in files.get(n, {}).items() if not vt or t.lower() == vt.lower()]
            if any(S._saved_game_voice(st) for st in stems):
                voices[slot] = ''               # (Save takes away the file it made: the game's own is heard again)
    else:
        path = os.path.join(voice.source_dir(), uuid.uuid4().hex + '.wav')
        rows = next((p['value'] for p in S.record_plain(ik) if p['kind'] == 'responses'), [])
        text = rows[n - 1]['text'] if 0 < n <= len(rows) else ''
        if body.get('wav') or body.get('fuz') or body.get('xwm'):
            # (a .fuz or .xwm too, as the game's own voices come (a tester, 3 Dec 2026): turned into the wav kept
            # here with the CK's xWMAEncode; a .fuz's own lip file is kept beside it (<wav>.lip) and Save uses it
            # rather than making one)
            kind = 'fuz' if body.get('fuz') else 'xwm' if body.get('xwm') else 'wav'
            b = base64.b64decode(body[kind])
            lip = b''
            if kind != 'wav':
                if kind == 'fuz':
                    lip, b = voice.fuz_unpack(b)
                elif b[:4] != b'RIFF' or b[8:12] != b'XWMA':
                    raise ValueError('That isn’t an .xwm sound.')
                b = voice.playable(os.path.dirname(S.GD.data_dir), b, 'xwm')
            voice.check_wav(b)
            with open(path, 'wb') as f:
                f.write(b)
            if lip:
                with open(path + '.lip', 'wb') as f:
                    f.write(lip)
            label = 'Voice a line (recording)'
        else:
            if not text.strip():
                raise ValueError('That line has no words to speak yet.')
            voice.speak(text, path, female=bool(body.get('female')))
            label = 'Voice a line (%s)' % (hostos.speech_label() or 'speech')
        voices[slot] = path
        if not own:
            texts[str(n)] = text
    if voices:
        entry['_voice'] = voices
        if texts:
            entry['_voice_text'] = texts
    else:
        entry.pop('_voice', None)
        entry.pop('_voice_text', None)
    S.ED.apply(label, {'%' + ik: entry or None})
    got = {'edits': S.ED.summary()}
    if own:
        got['voiced'] = sorted(int(k) for k, v in voices.items() if v and '|' not in k)
    else:
        got.update(S.game_voice_state(ik, vt or None))
    return got


def voice_names(ik):
    """Where the game looks for a line's voice: {lines: [{n, files: [{vt, path}]}], note}. path is under Data, without
    its extension: the game takes .fuz, else .xwm, else .wav (+ .lip). A line made since Save has no form ID yet, so
    no file name (a tester, 3 Dec 2026: "have information of .fuz name of dialogue")."""
    if ik.startswith('+'):
        return {'lines': [], 'note': 'Its file names come with its form ID: Save first.'}
    files = S._game_line_files(ik)
    lines = [{'n': n, 'files': [{'vt': vt, 'path': p} for vt, p in sorted(v.items())]} for n, v in sorted(files.items())]
    return {'lines': lines, 'note': '' if lines else 'Nobody says it: no speaker with a voice type (GetIsID or its speaker).'}


def _sound_template(rtype, tags, ok=lambda f: True):
    """A record of the game's own (Skyrim.esm) with exactly these fields, to make a new one from."""
    by, _w = S._types()
    for f in by.get(rtype, []):
        i, rec = S.GD.forms[f]
        if i == 0 and [t for t, _b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))] == tags and ok(f):
            return S.GD.key(f)
    raise ValueError('No %s of the game\'s to start from.' % rtype)


def sound_import(body):
    """New sound from a file / New music track from a file ({kind: 'sound' | 'music', name: the file's name, data:
    base64, edid, loop, marker: a sound marker too, to place it}). The file is kept in cache/sound-src (made .xwm with
    the CK's xwmaencode when it's there), a new SNDR (and SOUN) or MUST names it under the plugin's own folder, and
    Save copies it there. One Undo."""
    import base64
    import uuid
    kind = 'music' if body.get('kind') == 'music' else 'sound'
    plugin = S.ACTIVE or S.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): its sounds go in a folder named after it.')
    b = base64.b64decode(body.get('data') or '')
    info = sound.inspect(b)
    cache = sound.source_dir()
    tag = uuid.uuid4().hex
    src = os.path.join(cache, '%s.%s' % (tag, info['ext']))
    with open(src, 'wb') as f:
        f.write(b)
    game_dir = os.path.dirname(S.GD.data_dir)
    preview, use, note = (src if info['ext'] == 'wav' else None), src, ''
    try:
        if info['ext'] == 'wav':
            use = sound.convert(game_dir, src, os.path.join(cache, tag + '.xwm'), music=kind == 'music')
        else:
            preview = sound.convert(game_dir, src, os.path.join(cache, tag + '-hear.wav'))
    except sound.SoundError as e:
        note = str(e) if info['ext'] == 'wav' else 'It can\'t be heard here: %s' % e
    ext = os.path.splitext(use)[1][1:]
    name = sound.safe_name(body.get('name'))
    taken = [e['_sound']['file'] for e in S.ED.records.values() if isinstance(e, dict) and e.get('_sound')]
    rel = sound.free_name(os.path.dirname(S.plugin_path(plugin) or os.path.join(S.GD.data_dir, plugin)), kind, plugin,
                          name, ext, taken)
    edid = re.sub(r'[^A-Za-z0-9_]', '_', str(body.get('edid') or '').strip()) or re.sub(r'[^A-Za-z0-9_]', '_', name)
    base, n = edid, 1
    while S._edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    keep = {'src': use, 'file': rel, 'hear': preview, 'from': os.path.basename(str(body.get('name') or '')),
            'seconds': info['seconds'], 'kind': kind}
    path = 'Data\\' + rel
    made = {}
    if kind == 'music':
        frm = S._sound_template('MUST', ['EDID', 'CNAM', 'ANAM'],
                              lambda f: S.GD.fields(f)['CNAM'] == struct.pack('<I', 0x6ED7E048))
        main = S.ED.new_record_key()
        made['%' + main] = {'_from': frm, '_type': 'MUST', 'EDID': edid, 'ANAM': path, '_sound': keep}
    else:
        sfx = next((f for f in S._types()[0].get('SNCT', []) if S.GD.edid(f) == 'AudioCategorySFX'), None)
        frm = S._sound_template('SNDR', ['EDID', 'CNAM', 'GNAM', 'ANAM', 'ONAM', 'LNAM', 'BNAM'],
                              lambda f: sfx is None or struct.unpack('<I', S.GD.fields(f)['GNAM'])[0] & 0xFFFFFF == sfx & 0xFFFFFF)
        main = S.ED.new_record_key()
        e = {'_from': frm, '_type': 'SNDR', 'EDID': edid, 'ANAM': path, '_sound': keep}
        if body.get('loop'):
            e['LNAM.looping'] = 0x08
        made['%' + main] = e
        if body.get('marker'):
            medid, n = edid + 'Marker', 1
            while S._edid_taken(medid):
                n += 1
                medid = '%sMarker%d' % (edid, n)
            mk = S.ED.new_record_key()
            made['%' + mk] = {'_from': S._sound_template('SOUN', ['EDID', 'OBND', 'SDSC']), '_type': 'SOUN', 'EDID': medid,
                              'SDSC': main}
    S.ED.apply('New %s from %s' % ('music track' if kind == 'music' else 'sound', keep['from'] or name), made)
    return {'edits': S.ED.summary(), 'key': main, 'keys': [k[1:] for k in made], 'file': rel, 'xwm': ext == 'xwm',
            'note': note, 'hear': bool(preview)}


def sound_hear(key):
    """The bytes of a sound record's file to hear in the page (a .wav), or None: an import's own copy, else the
    first file a descriptor or track of the load order names (an .xwm decoded with the CK's xwmaencode, kept in
    cache/sound-hear)."""
    import hashlib
    e = S.ED.records.get('%' + key) or {}
    if e.get('_type') == 'SOUN' or (not key.startswith('+R') and S.GD.forms[S.GD.from_key(key)][1].tag == 'SOUN'):
        sd = e.get('SDSC') or next((p['value'] for p in S.record_plain(key) if p['path'] == 'SDSC'), '')
        return S.sound_hear(sd) if sd else None
    got = e.get('_sound')
    if got:
        return open(got['hear'], 'rb').read() if got.get('hear') and os.path.isfile(got['hear']) else None
    plain = {p['path']: p['value'] for p in S.record_plain(key)}
    path = (plain.get('ANAM') or '').split('\n')[0].strip().replace('/', '\\')
    if not path:
        return None
    rel = path[5:] if path.lower().startswith('data\\') else path.lstrip('\\')
    for want in (rel, rel[:-4] + '.wav', rel[:-4] + '.xwm'):
        try:
            b = S.GD.read_file(want)
        except (FileNotFoundError, OSError):
            continue
        if b[8:12] == b'WAVE':
            return b
        folder = os.path.join(home.HOME, 'cache', 'sound-hear')
        out = os.path.join(folder, hashlib.sha1(b).hexdigest()[:16] + '.wav')
        if not os.path.isfile(out):
            os.makedirs(folder, exist_ok=True)
            src = out[:-4] + '.xwm'
            open(src, 'wb').write(b)
            try:
                sound.convert(os.path.dirname(S.GD.data_dir), src, out)
            except sound.SoundError:
                return None
            finally:
                os.remove(src)
        return open(out, 'rb').read()
    return None


def voice_file(ik, n, vt=None, game=False):
    """A line's voice for the page to play, as wav bytes, or None: the one given here (kept until Save), else what
    Skyforge saved for a game line, else (game) the game's own from its archives (a .fuz decoded with the CK's
    xWMAEncode into cache/voice-play)."""
    n = int(n or 1)
    game_dir = os.path.dirname(S.GD.data_dir)
    if not game:
        pending = {str(k).lower(): v for k, v in ((S.ED.records.get('%' + ik) or {}).get('_voice') or {}).items()}
        path = pending.get('%d|%s' % (n, (vt or '').lower())) if vt else None
        path = path or pending.get(str(n))
        if path is None and not vt:
            path = next((v for k, v in pending.items() if k.startswith('%d|' % n) and v), None)
        if path and os.path.isfile(path):
            return open(path, 'rb').read()
        if path == '' or S._own_line(ik):
            return None
    vts = S._game_line_files(ik).get(n, {})
    stems = [st for t, st in sorted(vts.items()) if not vt or t.lower() == vt.lower()]
    for stem in stems:
        hit = voice.find_voice(S.GD, stem, archives_only=True) if game else S._saved_game_voice(stem)
        if hit and not game:
            hit = open(hit[0], 'rb').read(), hit[1]
        if hit:
            return voice.playable(game_dir, hit[0], hit[1])
    return None


_templates = {}


def _template(rtype, ok):
    """A record of the game's to make a new one from (its fields then mostly replaced: '_only')."""
    # (keyed by what's asked as well as the type: one key a type had given "Add a greeting" the plain topic (SNAM CUST)
    # cached by an earlier line, so greetings never played; Black Marsh's quests, 11 Dec 2026)
    k = (id(S.GD), rtype, getattr(ok, '__code__', ok))
    if k not in S._templates:
        S._templates[k] = next((S.GD.key(f) for f, (i, rec) in S.GD.forms.items() if rec.tag == rtype and i == 0 and ok(f, i, rec)), None)
        if S._templates[k] is None:
            raise ValueError('No %s in the game to start from.' % rtype)
    return S._templates[k]


def _dialogue_quest():
    """This plugin's dialogue quest (key), made new if there's none: '<plugin>Dialogue', starting with the game."""
    base = re.sub(r'\W', '', os.path.splitext(S.ACTIVE or 'Skyforge')[0]) or 'Skyforge'
    edid = base + 'Dialogue'
    for k, e in S.ED.records.items():
        if e.get('_type') == 'QUST' and e.get('EDID') == edid:
            return k[1:], {}
    f = next((f for f in S.GD.forms if S.GD.forms[f][1].tag == 'QUST' and S.GD.edid(f) == edid), None)
    if f is not None:
        return S.GD.key(f), {}
    tpl = S._template('QUST', lambda f, i, rec: set(S.GD.plugins[i].fields(rec)) <= {'EDID', 'FULL', 'DNAM', 'NEXT', 'ANAM', 'ENAM'})
    key = S.ED.new_record_key()
    e = {'_from': tpl, '_type': 'QUST', 'EDID': edid, 'FULL': base + ' dialogue', '_only': ['DNAM', 'NEXT', 'ANAM'],
         'DNAM.flags': 0x1, 'DNAM.priority': 50, 'DNAM.type': 0}
    return key, {'%' + key: e}


def dialogue_add(body):
    """A new line for a person ({npc, player, says}; topic: a topic key to add a response to instead): what the CK
    makes, as one Undo: the plugin's dialogue quest (once), a top-level branch, its topic (what the player says),
    and the response (what they answer), only when talking to this person (GetIsID). From a dialogue view (views.py):
    quest (that quest instead), branch (the topic goes into it instead of a new branch), link_from (a response whose
    'then the player can choose' gains the new topic, in the same Undo)."""
    npc = S._person(body['npc']) if body.get('npc') else None       # (none: a response for anyone the topic reaches)
    says = (body.get('says') or '').strip()
    if not says:
        raise ValueError('What do they say?')
    changes = dict(body.get('_changes') or {})
    topic = body.get('topic')
    if not topic:
        player = (body.get('player') or '').strip()
        if not player:
            raise ValueError('What does the player say?')
        quest, made = (body['quest'], {}) if body.get('quest') else S._dialogue_quest()
        changes.update(made)
        n = len([e for e in S.ED.records.values() if e.get('_type') == 'DIAL']) + 1
        stem = re.sub(r'\W', '', (S._rec_name(S._rfid(npc)) if npc else '') or 'Someone')[:20] + 'Topic'
        tedid, k = stem + '%02d' % n, n
        while S._edid_taken(tedid):
            k += 1
            tedid = stem + '%02d' % k
        dial_tpl = S._template('DIAL', lambda f, i, rec: S.GD.plugins[i].fields(rec).get('SNAM') == b'CUST'
                             and 'BNAM' in S.GD.plugins[i].fields(rec) and S.GD.plugins[i].fields(rec).get('DATA', b'xx')[1:2] == b'\0')
        br_tpl = S._template('DLBR', lambda f, i, rec: S.GD.plugins[i].fields(rec).get('DNAM') == b'\1\0\0\0')
        topic = S.ED.new_record_key()
        branch = body.get('branch') or S.ED.new_record_key()
        changes['%' + topic] = {'_from': dial_tpl, '_type': 'DIAL', 'EDID': tedid, 'FULL': player, 'QNAM': quest,
                                'BNAM': branch, 'PNAM.priority': 50.0, '_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']}
        if body.get('link_from'):
            lk = body['link_from']
            now = dict(S.ED.records.get('%' + lk, {}))
            had = next((x['value'] for x in S.record_plain(lk) if x['path'] == 'TCLT'), [])
            now['TCLT'] = [k for k, _n in had if k] + [topic]
            changes['%' + lk] = now
        if not body.get('branch'):
            changes['%' + branch] = {'_from': br_tpl, '_type': 'DLBR', 'EDID': tedid + 'Branch', 'QNAM': quest,
                                     'SNAM': topic, 'DNAM.flags': 1, 'TNAM.kind': 0, '_only': ['TNAM', 'DNAM']}
    info_tpl = S._template('INFO', lambda f, i, rec: [t for t, _b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))][:6] ==
                         ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3'])
    info = S.ED.new_record_key()
    cond = {'fn': 72, 'op': 0, 'value': 1.0, 'run': 0, 'p1': [npc, ''], 'p2': 0, 'ref': 0, 'p3': -1, 'or': False, 'flags': 0}
    changes['%' + info] = {'_from': info_tpl, '_type': 'INFO', 'EDID': '', '_topic': topic,
                           '_only': ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3'], 'ENAM.flags': 0,
                           'TRDT': [{'emotion': 0, 'value': 50, 'number': 1, 'flags': 0, 'text': says, 'notes': '', 'edits': ''}],
                           'CTDA': [cond] if npc else []}
    S.ED.apply('Dialogue: ' + says[:30], changes)
    return {'edits': S.ED.summary(), 'info': info, 'topic': topic}


def topic_view(key):
    """A topic's responses, the unsaved ones and changes included: [{info, lines, conds (a short summary), new,
    changed}], in the order the game keeps them."""
    if key.startswith('+R'):
        infos = []
    else:
        infos = [S.GD.key(f) for f in S.GD.topic_infos.get(S.GD.from_key(key), {})]
    infos += [k[1:] for k, e in S.ED.records.items() if e.get('_type') == 'INFO' and e.get('_topic') == key and k[1:] not in infos]
    out = []
    for ik in infos:
        p = {x['path']: x for x in S.record_plain(ik)}
        conds = p['CTDA']['value'] if 'CTDA' in p else []
        out.append({'info': ik, 'lines': [r['text'] for r in p['TRDT']['value']] if 'TRDT' in p else [],
                    'conds': ['%s%s' % (c['name'], (' ' + c['p1'][1]) if isinstance(c.get('p1'), list) and c['p1'][1] else '')
                              for c in conds[:3]] + (['…'] if len(conds) > 3 else []),
                    'new': ik.startswith('+R'), 'own': S._own_line(ik),
                    'changed': '%' + ik in S.ED.records and not espwrite.voice_only(S.ED.records['%' + ik])})
        r = out[-1]
        if r['own']:
            r['voiced'] = sorted(int(n) for n, v in ((S.ED.records.get('%' + ik) or {}).get('_voice') or {}).items()
                                 if v and '|' not in str(n))
        else:
            r.update(S.game_voice_state(ik))
    return {'topic': key, 'responses': out, 'speech': hostos.speech_label(),
            'fuz': bool(voice.xwma_tool(os.path.dirname(S.GD.data_dir)))}


def dialogue_greeting(body):
    """What a person says when you talk to them ({npc, says}): a response in the plugin's own Hello topic (made
    once, in its dialogue quest), only for this person. One Undo."""
    npc = S._person(body['npc'])
    says = (body.get('says') or '').strip()
    if not says:
        raise ValueError('What do they say?')
    quest, changes = S._dialogue_quest()
    hello = None
    for k, e in list(S.ED.records.items()) + list(changes.items()):
        if e.get('_type') == 'DIAL' and e.get('_hello'):
            hello = k[1:]
    base = re.sub(r'\W', '', os.path.splitext(S.ACTIVE or 'Skyforge')[0]) or 'Skyforge'
    if hello is None:                       # (one saved before: the plugin's own Hello topic by its editor ID)
        f = next((f for f in S.GD.forms if S.GD.forms[f][1].tag == 'DIAL' and S.GD.edid(f) == base + 'Hello'), None)
        hello = S.GD.key(f) if f is not None else None
    if hello is None:
        tpl = S._template('DIAL', lambda f, i, rec: S.GD.plugins[i].fields(rec).get('SNAM') == b'HELO')
        hello = S.ED.new_record_key()
        base = re.sub(r'\W', '', os.path.splitext(S.ACTIVE or 'Skyforge')[0]) or 'Skyforge'
        changes['%' + hello] = {'_from': tpl, '_type': 'DIAL', 'EDID': base + 'Hello', 'QNAM': quest, '_hello': True,
                                '_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']}
    got = S.dialogue_add({'npc': npc, 'topic': hello, 'says': says, '_changes': changes})
    return got


def dialogue_line(body):
    """A line's text changed ({info, text}; n: which spoken line, the first by default): one Undo."""
    ik, n = body['info'], int(body.get('n', 0))
    rows = next(p['value'] for p in S.record_plain(ik) if p['kind'] == 'responses')
    rows = [dict(r, sound=r['sound']) for r in rows]
    if n >= len(rows):
        raise ValueError('There\'s no line %d.' % (n + 1))
    rows[n]['text'] = body['text']
    return S.record_edit({'key': ik, 'set': {'TRDT': rows}, 'label': 'Dialogue: ' + body['text'][:30]})

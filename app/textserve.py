"""Find Text and the Dialogue library (CK parity: the Creation Kit's Edit › Find Text and Character › Filtered
Dialogue; a tester's idea, 3 Dec 2026: "a centralized Dialogue Library ... search a phrase like 'I'm hungry' ... an NPC
filter ... the .fuz voice file for each line, play, export or replace").

Every text the load order shows the player, read once a load in a thread of its own: names (FULL) on every kind,
descriptions and book text (DESC), what people say (INFO NAM1, one a response) and the player's prompts (INFO RNAM),
quest log entries (QUST CNAM) and objectives (NNAM), message buttons (MESG ITXT), short names (NPC_ SHRT), magic effect
descriptions (MGEF DNAM), note text (NOTE TNAM). Localized plugins' text comes from their strings files (GameData.text).
Unsaved edits are laid over: a changed record's own text replaces the game's, and new records count.

A search: the text as typed, anywhere in a text (case and spacing aside), as the CK's; parts joined by + must all be
there. Dialogue only:
by speaker (GetIsID or the line's speaker, as the Dialogue card finds them), voice type (the game's own voice files,
else the speakers' voice types), quest. Results carry the line's topic, quest, who says it and its voice types, so
the page can play the game's file, export it, or give the line a voice of the user's own (voice_set)."""
import re
import struct
import threading
import time

import tes4
import voice

S = None

TEXT = {'*': ('FULL', 'DESC'), 'INFO': ('NAM1', 'RNAM'), 'QUST': ('CNAM', 'NNAM'), 'MESG': ('ITXT',),
        'NPC_': ('SHRT',), 'MGEF': ('DNAM',), 'NOTE': ('TNAM',), 'BOOK': ('CNAM',)}
WHAT = {'FULL': 'Name', 'DESC': 'Description', 'NAM1': 'Line', 'RNAM': 'Player says', 'CNAM': 'Text', 'NNAM': 'Objective',
        'ITXT': 'Button', 'SHRT': 'Short name', 'DNAM': 'Description', 'TNAM': 'Text'}
LIMIT = 400

_index = {'gd': None, 'rows': None, 'state': 'none', 'done': 0, 'of': 0, 'secs': 0.0}
_lock = threading.Lock()


def bind(server):
    global S
    S = server


def _fields_for(tag):
    return TEXT['*'] + TEXT.get(tag, ())


def _build(gd):
    t0 = time.time()
    rows = []                  # (fid, tag, n, text)
    forms = list(gd.forms.items())
    _index.update(state='building', done=0, of=len(forms))
    want_all = set(TEXT['*'])
    for k, (fid, (i, rec)) in enumerate(forms):
        if k % 20000 == 0:
            _index['done'] = k
            if _index['gd'] is not gd:
                return
        if rec.tag in ('REFR', 'ACHR', 'NAVM', 'LAND', 'PGRE', 'PHZD', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA'):
            continue
        want = want_all.union(TEXT.get(rec.tag, ()))
        n = 0
        try:
            subs = tes4.iter_subrecords(gd.plugins[i].data(rec))
            for t, b in subs:
                if t not in want or not b:
                    continue
                if rec.tag == 'INFO' and t == 'NAM1':
                    n += 1
                if rec.tag == 'MGEF' and t == 'DNAM' and gd.plugins[i].localized and len(b) != 4:
                    continue
                txt = gd.text(i, rec.tag, t, b, fid)
                if txt and txt.strip():
                    rows.append((fid, t, n if t == 'NAM1' else 0, txt, _low(txt)))
        except Exception:
            continue
    if _index['gd'] is gd:
        _index.update(rows=rows, state='ready', done=len(forms), secs=round(time.time() - t0, 1))


def ensure():
    """The text index for the loaded game: built in a thread the first time it's asked for after a load."""
    gd = S.GD
    with _lock:
        if _index['gd'] is not gd:
            _index.update(gd=gd, rows=None, state='building', done=0, of=len(gd.forms))
            threading.Thread(target=_build, args=(gd,), daemon=True, name='findtext').start()
    return _index['state'] == 'ready'


def _low(text):
    return ' '.join(text.lower().replace('’', "'").split())


def _words(q):
    """What to look for: the text as typed (case and spacing aside), as the CK's Find Text does; with "quotes" or a
    + between, each part on its own (all of them in the text)."""
    q = (q or '').strip()
    parts = re.findall(r'"([^"]+)"', q) + [x for x in re.sub(r'"[^"]*"', ' ', q).split('+')]
    return [p for p in (_low(x) for x in parts) if p]


def _match(low, parts):
    return all(p in low for p in parts)


def _edited_rows():
    """Unsaved text: {record key: [(tag, n, text)]} from the edits, for records whose text changed or are new."""
    out = {}
    for k, e in S.ED.records.items():
        if not k.startswith('%') or not isinstance(e, dict):
            continue
        key = k[1:]
        rows = []
        for tag, v in e.items():
            if tag in ('FULL', 'DESC', 'RNAM', 'CNAM', 'NNAM', 'ITXT', 'SHRT', 'DNAM', 'TNAM') and isinstance(v, str):
                rows.append((tag, 0, v))
            elif isinstance(v, list) and v and all(isinstance(r, dict) and 'text' in r for r in v):
                for j, r in enumerate(v):
                    if isinstance(r.get('text'), str) and r['text'].strip():
                        rows.append(('NAM1', j + 1, r['text']))
        if rows or key.startswith('+R'):
            out[key] = rows
    return out


def _type_of(key):
    if key.startswith('+R'):
        return S._new_rec(key).get('_type', '')
    return S.GD.forms[S.GD.from_key(key)][1].tag


def _info_context(fid):
    """(topic key, player prompt, quest key, quest name) for an INFO of the load order."""
    gd = S.GD
    dial = gd.info_topic.get(fid)
    if dial is None:
        return '', '', '', ''
    df = gd.fields(dial)
    prompt = gd.text(gd.forms[dial][0], 'DIAL', 'FULL', df.get('FULL', b''), dial)
    rp = gd.fields(fid).get('RNAM')
    if rp:
        prompt = gd.text(gd.forms[fid][0], 'INFO', 'RNAM', rp, fid) or prompt
    qk = qn = ''
    if len(df.get('QNAM', b'')) == 4:
        q = gd.to_global(gd.forms[dial][0], struct.unpack('<I', df['QNAM'])[0])
        if q in gd.forms:
            qk, qn = gd.key(q), gd.name(q) or gd.edid(q)
    return gd.key(dial), prompt, qk, qn


def _speakers_of():
    """{INFO form: [NPC_ forms]}: the Dialogue card's index turned round."""
    got = getattr(S.GD, '_info_speakers', None)
    if got is None:
        got = {}
        for npc, infos in S._said_index().items():
            for f in infos:
                got.setdefault(f, []).append(npc)
        S.GD._info_speakers = got
    return got


def find_text(q):
    """GET /api/findtext ?q= text (parts joined by + all in it), kinds= types (comma), dialogue=1 (lines only), speaker= an NPC_
    key (also=1: and every line their voice type
    has), vt= a voice type's editor ID, quest= a QUST key, limit=. {state, done, of} while the index is made; then
    {rows, more, total}."""
    if not ensure():
        return {'state': _index['state'], 'done': _index['done'], 'of': _index['of']}
    parts = _words(q.get('q'))
    kinds = {k for k in (q.get('kinds') or '').split(',') if k}
    dialogue = q.get('dialogue') == '1'
    player = q.get('player') == '1'          # (the CK's Edit Player Dialogue: what the player says, topics and prompts)
    if dialogue:
        kinds = {'INFO', 'DIAL'} if player else {'INFO'}
    speaker, vt, quest = q.get('speaker') or '', (q.get('vt') or '').lower(), q.get('quest') or ''
    limit = min(int(q.get('limit') or LIMIT), 10 ** 6 if q.get('_all') else 2000)
    if not (parts or speaker or vt or quest):
        return {'state': 'ready', 'rows': [], 'more': False, 'total': 0, 'note': 'Type words to look for' + (', or choose who says it' if dialogue else '')}
    gd = S.GD
    said = None
    if speaker and q.get('also') == '1':
        # (their voice type too: most of what a person says is kept for anyone with that voice, not them by name)
        own = (S._person_voice_type(speaker) or '').lower()
        if own:
            said_too = set(S._said_index().get(gd.from_key(speaker), []))
            vt_of_speaker = own
        else:
            said_too, vt_of_speaker = None, ''
    else:
        said_too, vt_of_speaker = None, ''
    if speaker and not vt_of_speaker:
        try:
            said = set(S._said_index().get(gd.from_key(speaker), []))
        except (KeyError, ValueError):
            said = set()
    said_dials = {gd.info_topic.get(f) for f in said} if said and player else set()
    edited = _edited_rows()
    edited_fids = set()
    for k in edited:
        if not k.startswith('+R'):
            try:
                edited_fids.add(gd.from_key(k))
            except (KeyError, ValueError):
                pass
    out, total, seen = [], 0, set()

    vidx = voice.voice_index(gd)

    def fast_types(fid, n):
        # (the game's own voice files only: a lookup; lines it doesn't voice fall back to their speakers' voice types
        # in voice_types, worked out only for rows shown)
        got = vidx.get((gd.names[fid >> 24], fid & 0xFFFFFF)) if fid >> 24 < len(gd.names) else None
        if not got:
            return None
        return [v.lower() for v in (got.get(n) or got.get(1) or {})]

    def voice_types(fid, n):
        try:
            files = voice.game_line_files(gd, fid)
        except Exception:
            return []
        return sorted((files.get(n) or files.get(1) or {}).keys())

    def dial_quest(fid):
        # (the quest key of a line's topic, read once a topic)
        dial = gd.info_topic.get(fid)
        if dial is None:
            return ''
        if dial not in dq:
            df = gd.fields(dial)
            q2 = gd.to_global(gd.forms[dial][0], struct.unpack('<I', df['QNAM'])[0]) if len(df.get('QNAM', b'')) == 4 else None
            dq[dial] = gd.key(q2) if q2 in gd.forms else ''
        return dq[dial]
    dq = {}

    def dial_quest_of_dial(dial):
        if dial is None:
            return ''
        if dial not in dq:
            df = gd.fields(dial)
            q2 = gd.to_global(gd.forms[dial][0], struct.unpack('<I', df['QNAM'])[0]) if len(df.get('QNAM', b'')) == 4 else None
            dq[dial] = gd.key(q2) if q2 in gd.forms else ''
        return dq[dial]

    def keep(fid, tag, n, text, key=None, low=None):
        nonlocal total
        rtype = _type_of(key) if key else gd.forms[fid][1].tag
        if kinds and rtype not in kinds:
            return
        if dialogue and (tag not in ('RNAM', 'FULL') if player else tag != 'NAM1'):
            return
        if not _match(_low(text) if low is None else low, parts):
            return
        if said is not None and (fid is None or (fid not in said and not (player and fid in said_dials))):
            return
        info = rtype == 'INFO' and fid is not None and tag == 'NAM1'
        if info:
            # (the cheap tests first: over a person's thousands of lines the rest is read only for rows shown)
            if quest and dial_quest(fid) != quest:
                return
            if vt or (vt_of_speaker and fid not in said_too):
                have = fast_types(fid, n or 1)
                if have is None:
                    have = [v.lower() for v in voice_types(fid, n or 1)]
                if vt and vt not in have:
                    return
                if vt_of_speaker and fid not in said_too and vt_of_speaker not in have:
                    return
        elif player and fid is not None and (quest or said is not None):
            # (a topic's or prompt's quest; who it's said to: the lines answering it)
            dial = fid if rtype == 'DIAL' else gd.info_topic.get(fid)
            if quest and dial_quest_of_dial(dial) != quest:
                return
        elif quest or vt:
            return
        total += 1
        if len(out) >= limit:
            return
        row = {'key': key or gd.key(fid), 'type': rtype, 'field': tag, 'what': WHAT.get(tag, tag), 'n': n, 'text': text,
               'edid': (S._new_rec(key).get('EDID', '') if key and key.startswith('+R') else gd.edid(fid)) or '',
               'new': bool(key and key.startswith('+R')), 'changed': fid in edited_fids if fid is not None else True}
        if player and fid is not None:
            dial = fid if rtype == 'DIAL' else gd.info_topic.get(fid)
            qk = dial_quest_of_dial(dial)
            row.update(topic=gd.key(dial) if dial is not None else '', quest=qk,
                       questname=(gd.name(gd.from_key(qk)) or gd.edid(gd.from_key(qk))) if qk else '', vts=[], speakers=[], nspeakers=0,
                       what='Player says' if tag == 'RNAM' else 'Topic')
        if info:
            tk, prompt, qk, qn = _info_context(fid)
            sp = _speakers_of().get(fid, [])
            row.update(topic=tk, prompt=prompt, quest=qk, questname=qn, vts=voice_types(fid, n or 1),
                       speakers=[{'key': gd.key(x), 'name': gd.name(x) or gd.edid(x)} for x in sp[:6]], nspeakers=len(sp))
        out.append(row)

    game_of_edited = {}
    for fid, tag, n, text, low in _index['rows']:
        if fid in edited_fids:
            game_of_edited.setdefault(fid, []).append((tag, n, text))
            continue
        if parts and not _match(low, parts):
            continue
        keep(fid, tag, n, text, low=low)
    for key, rows in edited.items():
        fid = None if key.startswith('+R') else gd.from_key(key)
        if fid is not None and not rows:
            continue
        if fid is not None:
            # (only the fields the edit changed are its own; the rest are the game's)
            mine = {(t, n) for t, n, _x in rows}
            for tag, n, text in game_of_edited.get(fid, []):
                if (tag, n) not in mine and (tag, 0) not in mine and not (tag == 'NAM1' and any(t == 'NAM1' for t, _n, _x in rows)):
                    keep(fid, tag, n, text)
        for tag, n, text in rows:
            keep(fid, tag, n, text, key=key)
    return {'state': 'ready', 'rows': out, 'more': total > len(out), 'total': total,
            'speaker_vt': S._person_voice_type(speaker) if speaker else ''}


def voice_types_list(q):
    """GET /api/findtext/vts: every voice type's editor ID, for the Dialogue library's filter."""
    by, _w = S._types()
    return {'vts': sorted(S.GD.edid(f) for f in by.get('VTYP', ()) if S.GD.edid(f))}


def voice_export(q):
    """GET /api/voice/file ?info= &n= &vt=: the game's own voice file for a line (the .fuz, else .xwm or .wav, loose
    or from its archive) as bytes, with its file name: (bytes, name) or None."""
    fid = S.GD.from_key(q['info'])
    files = voice.game_line_files(S.GD, fid)
    n = int(q.get('n') or 1)
    by = files.get(n) or {}
    vt = (q.get('vt') or '').lower()
    stem = next((p for t, p in by.items() if t.lower() == vt), None) if vt else next(iter(by.values()), None)
    if not stem:
        return None
    got = voice.find_voice(S.GD, stem)
    if not got:
        return None
    data, ext = got
    return data, stem.split('\\')[-1] + '.' + ext


VOICE_MAX = 5000      # (files in one zip: a whole voice type is ~2-5k)


def voice_export_many(body):
    """POST /api/voice/files: many lines' voice files in one zip, each at its path under Data (Sound\\Voice\\<plugin>\\
    <voice type>\\<name>.fuz), so it unpacks as the game lays them out (a tester, 8 Dec 2026). body: lines [{info, n,
    vt}] (the rows ticked; vt empty = every voice type it has), or find {the Dialogue library's filters} = every line
    it finds; vt (optional) keeps one voice type. (zip bytes, file name, files, missing)."""
    import io
    import zipfile
    want_vt = (body.get('vt') or '').lower()
    lines = list(body.get('lines') or [])
    if body.get('find') is not None:
        got = find_text(dict(body['find'], dialogue='1', player='', _all='1', limit=str(10 ** 6)))
        if got.get('state') != 'ready':
            raise ValueError('Still reading the load order’s text: try again in a moment.')
        lines += [{'info': r['key'], 'n': r.get('n') or 1, 'vt': ''} for r in got['rows']
                  if r.get('field') == 'NAM1' and not r['key'].startswith('+R')]
    if not lines:
        raise ValueError('Tick some lines first, or search for some.')
    buf, n_files, missing, seen = io.BytesIO(), 0, 0, set()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:          # (.fuz and .xwm are compressed already)
        for ln in lines:
            try:
                fid = S.GD.from_key(ln['info'])
                by = voice.game_line_files(S.GD, fid).get(int(ln.get('n') or 1)) or {}
            except (KeyError, ValueError):
                missing += 1
                continue
            vt = (ln.get('vt') or want_vt or '').lower()
            stems = [p for t, p in by.items() if not vt or t.lower() == vt]
            if not stems:
                missing += 1
            for stem in stems:
                if stem.lower() in seen:
                    continue
                seen.add(stem.lower())
                found = voice.find_voice(S.GD, stem)
                if not found:
                    missing += 1
                    continue
                if n_files >= VOICE_MAX:
                    raise ValueError('That is more than %d voice files: narrow it by a voice type or a quest.' % VOICE_MAX)
                data, ext = found
                z.writestr(stem.replace('/', '\\').replace('\\', '/') + '.' + ext, data)
                n_files += 1
    if not n_files:
        raise ValueError('None of those lines has a voice file in the game.')
    return buf.getvalue(), 'Voice files (%d).zip' % n_files, n_files, missing


EMOTIONS = ('Neutral', 'Anger', 'Disgust', 'Fear', 'Sad', 'Happy', 'Surprise', 'Puzzled')


def export_dialogue(q):
    """The Dialogue library's lines as the CK's Export Dialogue writes them for voice actors: one row a line and voice
    type, tab-separated (opens in a spreadsheet): voice type, the voice file's path, plugin, quest, topic, form ID,
    response number, what the player said, the line, emotion and how strongly, notes. Same filters as the search,
    every match (not the first 400). (bytes, file name)."""
    got = find_text(dict(q, dialogue='1', player='', _all='1', limit=str(10 ** 6)))
    if got.get('state') != 'ready':
        raise ValueError('Still reading the load order’s text: try again in a moment.')
    gd = S.GD
    want_vt = (q.get('vt') or '').lower()
    cols = ['Voice type', 'File', 'Plugin', 'Quest', 'Topic', 'Form ID', 'Response', 'Player says', 'Line', 'Emotion',
            'Value', 'Notes']
    TAB, NL = chr(9), chr(13) + chr(10)
    out = [TAB.join(cols)]
    clean = lambda v: ' '.join(str(v).split())
    for r in got['rows']:
        if r['field'] != 'NAM1':
            continue
        fid = None if r['key'].startswith('+R') else gd.from_key(r['key'])
        emo = val = ''
        notes = ''
        if fid is not None:
            i, rec = gd.forms[fid]
            trdt = [b for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)) if t in ('TRDT', 'NAM2')]
            k = 0
            for t, b in ((t, b) for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)) if t in ('TRDT', 'NAM2')):
                if t == 'TRDT':
                    k += 1
                    if k == (r['n'] or 1) and len(b) >= 8:
                        e, v = struct.unpack_from('<II', b, 0)
                        emo, val = (EMOTIONS[e] if e < len(EMOTIONS) else e), v
                elif k == (r['n'] or 1):
                    notes = b.rstrip(bytes(1)).decode('cp1252', 'replace')
        files = voice.game_line_files(gd, fid) if fid is not None else {}
        by = files.get(r['n'] or 1) or files.get(1) or {}
        vts = [(vt, p) for vt, p in sorted(by.items()) if not want_vt or vt.lower() == want_vt]
        topic = gd.edid(gd.from_key(r['topic'])) if r.get('topic') else ''
        quest = gd.edid(gd.from_key(r['quest'])) if r.get('quest') else ''
        plugin = S.fname(fid >> 24) if fid is not None else (S.ACTIVE or S.NEW_NAME or '')
        for vt, path in vts or [('', '')]:
            out.append(TAB.join(clean(x) for x in (vt, path + '.fuz' if path else '', plugin, quest, topic,
                                                      r['key'].split(':')[-1], r['n'] or 1, r.get('prompt', ''), r['text'],
                                                      emo, val, notes)))
    bits = [gd.edid(gd.from_key(q['speaker'])) if q.get('speaker') else '', q.get('vt') or '',
            gd.edid(gd.from_key(q['quest'])) if q.get('quest') else '', q.get('q') or '']
    name = '-'.join(['Dialogue'] + [re.sub(r'[^A-Za-z0-9_]+', '', b)[:30] for b in bits if b]) + '.txt'
    return (chr(0xFEFF) + NL.join(out) + NL).encode('utf-8'), name


GET = {'/api/findtext': find_text, '/api/findtext/vts': voice_types_list}

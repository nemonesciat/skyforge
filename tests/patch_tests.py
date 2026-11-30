"""Tests for patch.py (File › Make patch) and mergein.py (File › Merge another plugin in); run.py picks them up.
Every plugin here is made up and written into a temporary folder; nothing goes into the game's Data."""
import os
import struct
import tempfile

import tes4


def _game():
    import sys
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):           # (run on its own, not through run.py)
        import run as main
    return main.game()


z = lambda t: t.encode() + b'\0'
u = lambda *v: struct.pack('<%dI' % len(v), *v)


def _plugin(path, masters, tops, desc='', next_id=0x900, light=False):
    """A plugin from [(record type, [Rec or Group])] top groups."""
    import plugintree
    enc = lambda fs: b''.join(struct.pack('<4sH', t.encode(), len(b)) + b for t, b in fs)
    head = [('HEDR', struct.pack('<fiI', 1.71, 1, next_id)), ('CNAM', z('Test'))] + ([('SNAM', z(desc))] if desc else [])
    for m in masters:
        head += [('MAST', z(m)), ('DATA', bytes(8))]
    tree = plugintree.Plugin.empty(enc(head), tes4.LIGHT if light else 0)
    for tag, kids in tops:
        tree.tops.append(plugintree.Group(plugintree.type_label(tag), tes4.G_TOP, kids=list(kids)))
    with open(path, 'wb') as f:
        f.write(tree.bytes())
    return path


def _rec(tag, fid, fields, flags=0):
    import fidmap
    import plugintree
    return plugintree.Rec.new(tag, flags, fid, fidmap.encode(fields))


def _fields(g, fid):
    i, rec = g.forms[fid]
    return list(tes4.iter_subrecords(g.plugins[i].data(rec)))


def _swap(fields, tag, values, count=None):
    """fields with every `tag` (and its count field) replaced by values, where the first one stood."""
    at = next(n for n, (t, _b) in enumerate(fields) if t in (tag, count))
    out = [(t, b) for t, b in fields if t not in (tag, count)]
    block = ([(count, struct.pack('<B' if count == 'LLCT' else '<I', len(values)))] if count else []) + [(tag, v) for v in values]
    out[at:at] = block
    return out


def _lvlo(level, item, n):
    return struct.pack('<HHIHH', level, 0, item, n, 0)


def _lvlos(fields):
    return [struct.unpack('<HHIHH', b) for t, b in fields if t == 'LVLO']


def _skyrim_only(g, tag, test):
    """A Skyrim.esm record of a kind no other loaded file changes, for which test(fields) holds."""
    return next(f for f, (i, r) in sorted(g.forms.items()) if i == 0 and r.tag == tag and f not in g.versions
                and not r.flags & 0x20 and test(_fields(g, f)))


def test_make_patch_merges_what_each_plugin_changed():
    """Three made-up plugins change the same leveled list, container, character, weapon keywords and form list of
    Skyrim.esm; the game would take only the last. Make patch keeps each one's additions, removals and changed entries
    (one plugin built on another adds only what's its own), says which plugin each came from, honours Bash tags when
    removals are taken 'tagged' (Delev / Relev in a description), and laid in as one Undo then saved (into a temporary
    folder) the new plugin's records read back as merged."""
    import collections
    import edits
    import espwrite
    import gamedata
    import home
    import patch
    import server
    g = _game()
    by = lambda e, t: next(f for f in g.forms if g.forms[f][1].tag == t and g.edid(f) == e)
    sword, steel, dagger = by('IronSword', 'WEAP'), by('SteelSword', 'WEAP'), by('IronDagger', 'WEAP')
    lvli = _skyrim_only(g, 'LVLI', lambda fs: len(_lvlos(fs)) >= 3 and len({e[2] for e in _lvlos(fs)}) == len(_lvlos(fs))
                        and not {e[2] for e in _lvlos(fs)} & {sword, steel, dagger})
    cont = _skyrim_only(g, 'CONT', lambda fs: sum(t == 'CNTO' for t, _b in fs) >= 2)
    flst = _skyrim_only(g, 'FLST', lambda fs: sum(t == 'LNAM' for t, _b in fs) >= 2)
    weap = _skyrim_only(g, 'WEAP', lambda fs: any(t == 'KWDA' and len(b) >= 8 for t, b in fs))
    kw = next(f for f in g.forms if g.forms[f][1].tag == 'KYWD' and f not in
              struct.unpack('<%dI' % (len(dict(_fields(g, weap))['KWDA']) // 4), dict(_fields(g, weap))['KWDA']))
    orig = _lvlos(_fields(g, lvli))
    work = tempfile.mkdtemp()
    a_fields = _swap(_fields(g, lvli), 'LVLO', [_lvlo(*e[:1], e[2], e[3]) for e in orig[1:]] + [_lvlo(1, sword, 1)], 'LLCT')
    b_fields = _swap(_fields(g, lvli), 'LVLO', [_lvlo(7 if k == 1 else e[0], e[2], e[3]) for k, e in enumerate(orig)] +
                     [_lvlo(1, steel, 2)], 'LLCT')
    c_fields = _swap(a_fields, 'LVLO', [b for t, b in a_fields if t == 'LVLO'] + [_lvlo(1, dagger, 1)], 'LLCT')
    cnto = [b for t, b in _fields(g, cont) if t == 'CNTO']
    kwda = struct.unpack('<%dI' % (len(dict(_fields(g, weap))['KWDA']) // 4), dict(_fields(g, weap))['KWDA'])
    lnam = [b for t, b in _fields(g, flst) if t == 'LNAM']
    a = _plugin(os.path.join(work, 'PatchA.esp'), ['Skyrim.esm'], [
        ('WEAP', [_rec('WEAP', weap, _swap(_fields(g, weap), 'KWDA', [u(*(kwda + (kw,)))], 'KSIZ'))]),
        ('CONT', [_rec('CONT', cont, _swap(_fields(g, cont), 'CNTO', cnto + [struct.pack('<Ii', sword, 3)], 'COCT'))]),
        ('LVLI', [_rec('LVLI', lvli, a_fields)]),
        ('FLST', [_rec('FLST', flst, _swap(_fields(g, flst), 'LNAM', lnam + [u(sword)]))])])
    b = _plugin(os.path.join(work, 'PatchB.esp'), ['Skyrim.esm'], [
        ('WEAP', [_rec('WEAP', weap, _swap(_fields(g, weap), 'KWDA', [u(*kwda[1:])], 'KSIZ'))]),
        ('CONT', [_rec('CONT', cont, _swap(_fields(g, cont), 'CNTO', cnto[1:], 'COCT'))]),
        ('LVLI', [_rec('LVLI', lvli, b_fields)]),
        ('FLST', [_rec('FLST', flst, _swap(_fields(g, flst), 'LNAM', lnam + [u(steel)]))])], desc='Made up. {{BASH:Relev}}')
    c = _plugin(os.path.join(work, 'PatchC.esp'), ['Skyrim.esm', 'PatchA.esp'], [('LVLI', [_rec('LVLI', lvli, c_fields)])])
    os.environ['SKYFORGE_LOOT'] = work          # (no LOOT lists here: the descriptions alone)
    try:
        g2 = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', a, b, c])
        tags, _src = patch.bash_tags(g2)
        assert tags.get('patchb.esp') == {'Relev'}, tags
        got = patch.plan(g2)
        recs = {r['key']: r for r in got['records']}
        k = g2.key
        assert set(recs) == {k(lvli), k(cont), k(weap), k(flst)}, list(recs)
        lv = {f['path']: f for f in recs[k(lvli)]['fields']}['LVLO']
        want = sorted([(7 if n == 1 else e[0], k(e[2]), e[3]) for n, e in enumerate(orig)][1:] +
                      [(1, k(sword), 1), (1, k(steel), 2), (1, k(dagger), 1)], key=lambda e: e[0])
        assert [(r['level'], r['item'], r['count']) for r in lv['rows']] == want, lv['rows']
        assert [x[1] for x in lv['added']] == [['PatchA.esp'], ['PatchB.esp'], ['PatchC.esp']], lv['added']
        assert lv['removed'][0][1] == ['PatchA.esp'] and lv['changed'][0][2] == 'PatchB.esp', lv
        assert recs[k(lvli)]['winner'] == 'PatchC.esp'
        ct = {f['path']: f for f in recs[k(cont)]['fields']}['CNTO']
        assert collections.Counter((r['item'], r['count']) for r in ct['rows']) == collections.Counter(
            [(k(struct.unpack('<Ii', x)[0]), struct.unpack('<Ii', x)[1]) for x in cnto[1:]] + [(k(sword), 3)])
        kws = {f['path']: f for f in recs[k(weap)]['fields']}['KWDA']['rows']
        assert sorted(kws) == sorted(k(x) for x in kwda[1:] + (kw,)), kws
        fl = {f['path']: f for f in recs[k(flst)]['fields']}['LNAM']['rows']
        assert fl == [k(struct.unpack('<I', x)[0]) for x in lnam] + [k(sword), k(steel)], fl
        # (taken 'tagged': PatchA has no Delev, so the entry it took out stays; PatchB's Relev keeps its change)
        t = {r['key']: r for r in patch.plan(g2, removals='tagged')['records']}
        rows = {f['path']: f for f in t[k(lvli)]['fields']}['LVLO']['rows']
        assert (orig[0][0], k(orig[0][2]), orig[0][3]) in [(r['level'], r['item'], r['count']) for r in rows]
        assert (7, k(orig[1][2]), orig[1][3]) in [(r['level'], r['item'], r['count']) for r in rows]
        kept = {f['path']: f for f in t[k(lvli)]['fields']}['LVLO']['kept']
        assert kept and kept[0][1] == ['PatchA.esp'], kept
        # (laid in as one Undo into a new plugin, saved into a temporary folder: the game reads the patch back merged)
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), None, 'TestPatch.esp'
        import patchserve
        r = patchserve.patch_make({})
        assert r['records'] == 4 and len(server.ED.undo) == 1, r
        old = home.BACKUPS
        home.BACKUPS = os.path.join(work, 'backups')
        try:
            out = tempfile.mkdtemp()
            espwrite.Writer(g2, server.ED, 'TestPatch.esp', out).write()
        finally:
            home.BACKUPS = old
        g3 = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', a, b, c, os.path.join(out, 'TestPatch.esp')])
        assert g3.forms[lvli][0] == 5
        assert sorted((e[0], g3.key(e[2]), e[3]) for e in _lvlos(_fields(g3, lvli))) == sorted(want)
        assert g3.plugins[5].header['masters'] == ['Skyrim.esm'], g3.plugins[5].header['masters']
        # (the patch is in the load order now: made again, nothing more to merge)
        assert not patch.plan(g3)['records']
    finally:
        os.environ.pop('SKYFORGE_LOOT', None)


def test_loot_masterlist_tags():
    """LOOT's masterlist read for Bash tags: block and inline lists, tags with conditions, '-Tag' taken away, plugin
    names that are patterns; the rest of the file (groups, messages, dirty info) passed over."""
    import patch
    text = """groups:
  - name: &g Default
plugins:
  - name: 'Update.esm'
    group: *g
    tag:
      - Delev
      - Invent.Add
      - name: Relev
        condition: 'checksum("Update.esm", 1234)'
    dirty:
      - crc: 0x1
  - name: 'cc[A-Z]{3}SSE[0-9]{3}.*\\.es(l|m)'
    tag: [ Delev, Keywords ]
  - name: 'Some Mod.esp'
    tag:
      - -Delev
      - Relev
    msg:
      - type: say
        content: 'tag: Nope'
"""
    got = patch.read_masterlist(text)
    by = {p if isinstance(p, str) else p.pattern: t for p, t in got}
    assert by['Update.esm'] == {'Delev': True, 'Invent.Add': True, 'Relev': True}, by
    pat = next(p for p, _t in got if not isinstance(p, str))
    assert pat.match('ccbgssse001-fish.esm') and not pat.match('ccbgssse001-fish.esp')
    assert by['Some Mod.esp'] == {'Delev': False, 'Relev': True}, by


def _merge_fixture(g, work):
    """P.esp (masters Skyrim, Update) with forms of its own linked to each other, an override of a Skyrim list and a
    thing placed in a Skyrim cell, a quest that starts with the game, a line, an interior with a thing in it, a
    character with FaceGen files and a voice file beside it; A.esp, the active file (master Skyrim only) with a
    keyword of its own on an item of its own."""
    import plugintree
    import gamedata
    by = lambda e, t: next(f for f in g.forms if g.forms[f][1].tag == t and g.edid(f) == e)
    sword = by('IronSword', 'WEAP')
    upd = next(f for f, (i, r) in g.forms.items() if i == 1 and f >> 24 == 1 and r.tag == 'KYWD')
    nord = by('NordRace', 'RACE')
    lvli = _skyrim_only(g, 'LVLI', lambda fs: len(_lvlos(fs)) >= 2)
    cell = next(c for c in sorted(g.interiors) if g.forms[c][0] == 0 and c not in g.versions)
    own = 2 << 24
    PKEY, PTHING, PLIST, PQUEST, PTOPIC, PINFO, PROOM, PREF, PREF2, PGUY = (own | x for x in range(0x800, 0x80A))
    updl = (1 << 24) | (upd & 0xFFFFFF)
    room_obj = PROOM & 0xFFFFFF
    room = plugintree.Group(room_obj % 10, tes4.G_INT_BLOCK, kids=[plugintree.Group((room_obj // 10) % 10, tes4.G_INT_SUBBLOCK, kids=[
        _rec('CELL', PROOM, [('EDID', z('PRoom')), ('DATA', b'\x01\x00')]),
        plugintree.Group(PROOM, tes4.G_CELL_CHILDREN, kids=[plugintree.Group(PROOM, tes4.G_CELL_TEMPORARY, kids=[
            _rec('REFR', PREF, [('NAME', u(PTHING)), ('DATA', bytes(24))])])])])])
    cobj = cell & 0xFFFFFF
    sky = plugintree.Group(cobj % 10, tes4.G_INT_BLOCK, kids=[plugintree.Group((cobj // 10) % 10, tes4.G_INT_SUBBLOCK, kids=[
        _rec('CELL', cell, _fields(g, cell)),
        plugintree.Group(cell, tes4.G_CELL_CHILDREN, kids=[plugintree.Group(cell, tes4.G_CELL_TEMPORARY, kids=[
            _rec('REFR', PREF2, [('NAME', u(sword)), ('DATA', bytes(24))])])])])])
    p = _plugin(os.path.join(work, 'P.esp'), ['Skyrim.esm', 'Update.esm'], [
        ('KYWD', [_rec('KYWD', PKEY, [('EDID', z('PKey'))])]),
        ('MISC', [_rec('MISC', PTHING, [('EDID', z('PThing')), ('KSIZ', u(2)), ('KWDA', u(PKEY, updl)), ('DATA', bytes(8))])]),
        ('NPC_', [_rec('NPC_', PGUY, [('EDID', z('PGuy')), ('ACBS', bytes(24)), ('RNAM', u(nord))])]),
        ('LVLI', [_rec('LVLI', PLIST, [('EDID', z('PList')), ('LVLD', b'\0'), ('LVLF', b'\x01'), ('LLCT', b'\x02'),
                                       ('LVLO', _lvlo(1, PTHING, 1)), ('LVLO', _lvlo(1, sword, 1))]),
                  _rec('LVLI', lvli, _swap(_fields(g, lvli), 'LVLO', [b for t, b in _fields(g, lvli) if t == 'LVLO'] + [_lvlo(1, PTHING, 2)], 'LLCT'))]),
        ('CELL', [room, sky]),
        ('DIAL', [_rec('DIAL', PTOPIC, [('EDID', z('PTopic')), ('QNAM', u(PQUEST))]),
                  plugintree.Group(PTOPIC, tes4.G_TOPIC_CHILDREN, kids=[_rec('INFO', PINFO, [('TRDT', bytes(24)), ('NAM1', z('Hello.'))])])]),
        ('QUST', [_rec('QUST', PQUEST, [('EDID', z('PQuest')), ('DNAM', struct.pack('<HBBi', 1, 0, 0, 0))])])],
        next_id=0x80A)
    for sub, ext in (('Meshes/Actors/Character/FaceGenData/FaceGeom', 'nif'), ('Textures/Actors/Character/FaceGenData/FaceTint', 'dds')):
        d = os.path.join(work, *sub.split('/'), 'P.esp')
        os.makedirs(d)
        open(os.path.join(d, '%08X.%s' % (PGUY & 0xFFFFFF, ext)), 'wb').write(ext.encode() * 4)
    v = os.path.join(work, 'Sound', 'Voice', 'P.esp', 'MaleNord')
    os.makedirs(v)
    open(os.path.join(v, 'PQuest_PTopic_%08X_1.wav' % (PINFO & 0xFFFFFF)), 'wb').write(b'RIFFwav')
    AKEY, ATHING = (1 << 24) | 0x800, (1 << 24) | 0x801
    a = _plugin(os.path.join(work, 'A.esp'), ['Skyrim.esm'], [
        ('KYWD', [_rec('KYWD', AKEY, [('EDID', z('AKey'))])]),
        ('MISC', [_rec('MISC', ATHING, [('EDID', z('AThing')), ('KSIZ', u(1)), ('KWDA', u(AKEY)), ('DATA', bytes(8))])])],
        next_id=0x802)
    g2 = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', a, p])
    return g2, {'sword': sword, 'upd': upd, 'lvli': lvli, 'cell': cell, 'a': a, 'p': p}


def test_merge_plugin_in():
    """A made-up plugin merged into the active file (both in a temporary folder): what it would do first (records,
    masters to add, FaceGen and voice files, nothing refused), asked for as one Undo, then Save: the merged plugin's
    forms are the active file's own under new form IDs, every link between them re-pointed, its override of a
    Skyrim list and the thing it placed in a Skyrim cell kept, its topic's line in the topic's group, its start-game
    quest in the active file's SEQ, Update.esm added as a master (the active file's own forms re-pointed with it),
    FaceGen and voice files copied under the new IDs; the merged plugin itself unchanged, and not loaded again."""
    import edits
    import espwrite
    import gamedata
    import home
    import mergein
    import patchserve
    import server
    g = _game()
    work = tempfile.mkdtemp()
    g2, f = _merge_fixture(g, work)
    p_bytes = open(f['p'], 'rb').read()
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), 'A.esp', None
    look = patchserve.merge_look({'plugin': 'P.esp'})
    assert not look['refuse'], look['refuse']
    assert look['own'] == 10 and look['overrides'] == 2 and look['placed'] == 2, look
    assert look['masters_added'] == ['Update.esm'], look['masters_added']
    assert len(look['files']['facegen']) == 2 and look['files']['voices'] == 1, look['files']
    assert 'P.esp' in look['choices'] and 'A.esp' not in look['choices']
    r = patchserve.merge_ask({'plugin': 'P.esp'})
    assert r['pending'] == ['P.esp'] and len(server.ED.undo) == 1, r
    assert any(g_['group'] == 'Plugins merged in' for g_ in server.changes_list()['groups'])
    old, made = home.BACKUPS, mergein._made_list
    home.BACKUPS = os.path.join(work, 'backups')
    mergein._made_list = lambda: os.path.join(work, 'merge-made.json')
    try:
        w = espwrite.Writer(g2, server.ED, 'A.esp', work)
        w.build()
        g2.plugins[2].close()                   # (Windows won't replace a file that's open, as server.save lets go)
        got = w.finish()
    finally:
        home.BACKUPS, mergein._made_list = old, made
    assert got['merged']['copied'] == 3 and not got['merged']['skipped'], got['merged']
    assert patchserve.after_save(['Skyrim.esm', 'Update.esm', 'A.esp', 'P.esp'], server.ED) == ['Skyrim.esm', 'Update.esm', 'A.esp']
    assert open(f['p'], 'rb').read() == p_bytes                 # (the merged plugin is never changed)
    g3 = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', f['a']])
    ai = 2
    assert g3.plugins[ai].header['masters'] == ['Skyrim.esm', 'Update.esm'], g3.plugins[ai].header['masters']
    ed = {g3.edid(x): x for x in g3.forms if g3.forms[x][0] == ai and g3.forms[x][1].tag not in ('REFR', 'INFO', 'CELL') or
          g3.forms[x][1].tag == 'CELL' and g3.edid(x) == 'PRoom'}
    for e in ('AKey', 'AThing', 'PKey', 'PThing', 'PList', 'PQuest', 'PTopic', 'PRoom', 'PGuy'):
        assert e in ed and ed[e] >> 24 == ai, (e, ed.get(e))
    kw = lambda x: list(struct.unpack('<%dI' % (len(g3.fields(x)['KWDA']) // 4), g3.fields(x)['KWDA']))
    assert [g3.to_global(ai, v) for v in kw(ed['AThing'])] == [ed['AKey']]
    assert [g3.to_global(ai, v) for v in kw(ed['PThing'])] == [ed['PKey'], f['upd']]
    assert [g3.to_global(ai, e[2]) for e in _lvlos(_fields(g3, ed['PList']))] == [ed['PThing'], f['sword']]
    assert g3.forms[f['lvli']][0] == ai and g3.to_global(ai, _lvlos(_fields(g3, f['lvli']))[-1][2]) == ed['PThing']
    assert g3.to_global(ai, struct.unpack('<I', g3.fields(ed['PTopic'])['QNAM'])[0]) == ed['PQuest']
    assert len(g3.topic_infos.get(ed['PTopic'], {})) == 1
    room = [x['base'] for x in g3.refs(ed['PRoom'])]
    assert room == [ed['PThing']], room
    assert f['sword'] in [x['base'] for x in g3.refs(f['cell']) if x['ref'] >> 24 == ai]
    seq = open(os.path.join(work, 'SEQ', 'A.seq'), 'rb').read()
    assert struct.unpack('<I', seq) == (g3.forms[ed['PQuest']][1].formid,), seq
    guy = '%08X' % (ed['PGuy'] & 0xFFFFFF)
    assert os.path.isfile(os.path.join(work, 'Meshes', 'Actors', 'Character', 'FaceGenData', 'FaceGeom', 'A.esp', guy + '.nif'))
    assert os.path.isfile(os.path.join(work, 'Textures', 'Actors', 'Character', 'FaceGenData', 'FaceTint', 'A.esp', guy + '.dds'))
    info = next(iter(g3.topic_infos[ed['PTopic']]))
    assert os.path.isfile(os.path.join(work, 'Sound', 'Voice', 'A.esp', 'MaleNord', 'PQuest_PTopic_%08X_1.wav' % (info & 0xFFFFFF)))
    # (every form ID in the merged file points at something there)
    import fidmap
    bad = []
    for x, (i, rec) in g3.forms.items():
        if i != ai or rec.tag in ('NAVM', 'LAND', 'NAVI'):
            continue
        for t, b in tes4.iter_subrecords(g3.plugins[i].data(rec)):
            fidmap.field(rec.tag, t, b, lambda v: bad.append((rec.tag, t, v)) or v if v and g3.to_global(i, v) not in g3.forms
                         and (v & 0xFFFFFF) >= 0x800 else v)
    assert not bad, bad[:5]


def test_merge_refuses_what_it_cant_do():
    """Merging is refused for the game's own files, for the active file itself, and when a script the plugin uses
    names it by file (GetFormFromFile would find nothing after the merge); a merged plugin is taken back with its
    Changes row's ×."""
    import edits
    import mergein
    import patchserve
    import server
    g = _game()
    work = tempfile.mkdtemp()
    g2, _f = _merge_fixture(g, work)
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), 'A.esp', None
    assert patchserve.merge_look({'plugin': 'Update.esm'})['refuse']
    assert patchserve.merge_look({'plugin': 'A.esp'})['refuse']
    assert 'error' in patchserve.merge_ask({'plugin': 'Skyrim.esm'})
    names, read = mergein._script_names, mergein._script_bytes
    mergein._script_names = lambda gd, i: ['PTestScript']
    mergein._script_bytes = lambda gd, name: iter([('scripts\\ptestscript.pex', b'\0GetFormFromFile\0p.esp\0')])
    try:
        got = patchserve.merge_look({'plugin': 'P.esp'})
        assert any('GetFormFromFile' in x for x in got['refuse']), got['refuse']
        assert got['scripts'][0]['names_it']
    finally:
        mergein._script_names, mergein._script_bytes = names, read
    patchserve.merge_ask({'plugin': 'P.esp'})
    assert mergein.pending(server.ED) == ['P.esp']
    server.changes_drop({'keys': ['$merge:P.esp']})
    assert mergein.pending(server.ED) == [] and len(server.ED.undo) == 2


def test_head_parts_copy():
    """Head parts (HDPT) copy field by field (merging a plugin with its own heads needs it): every field of the game's
    and DLC's head parts has a layout, and each form ID it names is a loaded form."""
    import fidmap
    g = _game()
    n = 0
    for f, (i, r) in g.forms.items():
        if r.tag != 'HDPT':
            continue
        n += 1
        for t, b in tes4.iter_subrecords(g.plugins[i].data(r)):
            fidmap.field('HDPT', t, b, lambda v: v if g.to_global(i, v) in g.forms else (_ for _ in ()).throw(
                AssertionError('%s %s points at nothing: %08X' % (g.key(f), t, v))))
    assert n > 700, n

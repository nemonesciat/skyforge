"""The last six record types in plain fields (schema.py): head parts (HDPT), footstep sets (FSTS), body part data
(BPTD), debris (DEBR), default objects (DOBJ), dialogue views (DLVW). Imported by tests/run.py. They read the game's own
files and write only to temp folders."""
import os
import struct
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import gamedata  # noqa: E402
import tes4  # noqa: E402

LAST_SIX = ('HDPT', 'FSTS', 'BPTD', 'DEBR', 'DOBJ', 'DLVW')


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _server():
    import edits
    import home
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    server.HEAD_PARTS = None
    return server, g, out


def _back(x):
    if x['kind'] == 'fids':
        return [k for k, _n in x['value']]
    return x['value']


def test_last_six_lay_back():
    """Every record of the six types in the game's own plugins (game, DLC, Creation Club) copies (every field's form
    IDs known) and its shown values laid back over it give the same fields byte for byte. Default objects' slots
    are all named (the CK's table, and six it lacks); a head part's files are one of each kind, in kind order."""
    import defaultobjects
    import fidmap
    import schema
    data = _game().data_dir
    seen = {}
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in LAST_SIX or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: _back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid),
                                       [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                for t, b in fields:
                    fidmap.field(rec.tag, t, b, lambda v: v, None)
                if rec.tag == 'DOBJ':
                    codes = [x['code'] for x in shown]
                    assert all(c in defaultobjects.SLOTS for c in codes) and len(set(codes)) == len(codes), (name, codes)
                if rec.tag == 'HDPT':
                    kinds = [struct.unpack('<I', b)[0] for t, b in fields if t == 'NAM0']
                    assert kinds == sorted(set(kinds)) and set(kinds) <= {0, 1, 2}, (name, hex(rec.formid), kinds)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert all(seen.get(t) for t in LAST_SIX) and all(schema.editable(t) for t in LAST_SIX), seen
    print('    %s' % ', '.join('%d %s' % (seen[t], t) for t in LAST_SIX))


def test_last_six_edits_saved():
    """One or two fields of each of the six changed through the Record panel's route, saved into a temporary folder
    and read back changed; a head part's new file goes in kind order, a footstep set's counts follow its lists."""
    import edits
    import espwrite
    server, g, out = _server()
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    first = {}
    for f in sorted(g.forms):
        t = g.forms[f][1].tag
        if t in LAST_SIX:
            first.setdefault(t, []).append(f)

    def pick(t, ok):
        return next(f for f in first[t] if ok(plain(f)))
    hdpt = pick('HDPT', lambda p: p['NAM1.tri']['value'] and not p['NAM1.race']['value'] and not p['NAM1.chargen']['value'])
    fsts = pick('FSTS', lambda p: len(p['DATA.run']['value']) > 1)
    bptd = pick('BPTD', lambda p: 'BPTN.1.BPNN' in p)
    debr = pick('DEBR', lambda p: 'DATA.1.model' in p)
    dobj = first['DOBJ'][0]
    dlvw = pick('DLVW', lambda p: len(p['BNAM']['value']) > 1)
    misc = [g.key(f) for f in g.forms if g.forms[f][1].tag == 'MISC'][:1]
    run = [k for k, _n in plain(fsts)['DATA.run']['value']]
    sets = {
        hdpt: {'NAM1.race': 'Actors\\Character\\Test\\RaceMorph.tri', 'NAM1.tri': 'Actors\\Character\\Test\\Part.tri',
               'DATA.flags': plain(hdpt)['DATA.flags']['value'] ^ 0x10, 'PNAM.type': 5},
        fsts: {'DATA.run': run[:-1]},
        bptd: {'BPTN.1.BPNN': 'NPC TestNode', 'BPTN.1.BPND.health': 42, 'BPTN.0.BPND.damage': 1.5},
        debr: {'DATA.1.chance': 33, 'DATA.1.model': 'Test\\Debris.nif', 'DATA.0.flags': 1},
        dobj: {'DNAM.GOLD': misc[0]},
        dlvw: {'DNAM.all': 0, 'BNAM': [k for k, _n in plain(dlvw)['BNAM']['value']][::-1]},
    }
    for f, s in sets.items():
        server.record_edit({'key': g.key(f), 'set': s})
    espwrite.Writer(g, server.ED, 'LastSix.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'LastSix.esp')])
    server.GD, server.ED = g2, edits.Edits()
    try:
        for f, s in sets.items():
            assert g2.forms[f][0] == len(g2.plugins) - 1, g.key(f)
            got = plain(f)
            for path, v in s.items():
                have = _back(got[path])
                assert (abs(have - v) < 1e-6 if isinstance(v, float) else have == v), (g.key(f), path, have, v)
        i, rec = g2.forms[hdpt]
        fs = list(tes4.iter_subrecords(g2.plugins[i].data(rec)))
        assert [struct.unpack('<I', b)[0] for t, b in fs if t == 'NAM0'] == [0, 1]
        n = [t for t, _b in fs].index('NAM0')
        assert [t for t, _b in fs[n:n + 4]] == ['NAM0', 'NAM1', 'NAM0', 'NAM1']
        i, rec = g2.forms[fsts]
        x = dict(tes4.iter_subrecords(g2.plugins[i].data(rec)))
        assert sum(struct.unpack('<5I', x['XCNT'])) * 4 == len(x['DATA'])
    finally:
        for p in g2.plugins:
            p.close()


def test_new_head_part():
    """New head part (the owner's new hair): Duplicate a woman's hair, give it a model, and it is offered at once in a
    Nord woman's Looks and the Face window's Parts, under Hair; saved, it is in the plugin with its own form ID. An
    extra part (DATA 0x08) is never offered by itself. Given to Lydia and saved, her face is baked with it and her
    head parts point at its new form ID."""
    import edits
    import espwrite
    import faceserve
    server, g, out = _server()
    edid = {g.edid(f): f for f in g.forms if g.forms[f][1].tag in ('RACE', 'NPC_', 'HDPT')}
    nord = g.key(edid['NordRace'])
    before = server.race_head_parts(nord, True)
    hairs = before['choices'][3]
    assert hairs, before['choices'].keys()
    src = hairs[0]['key']
    made = server.record_new({'from': src})['key']
    server.record_edit({'key': made, 'set': {'FULL': 'Test braid', 'MODL': 'Actors\\Character\\Test\\Braid.nif',
                                             'NAM1.tri': 'Actors\\Character\\Test\\Braid.tri'}})
    now = server.race_head_parts(nord, True)
    mine = [x for x in now['choices'][3] if x['key'] == made]
    assert mine and mine[0]['name'] == 'Test braid' and mine[0]['edid'].endswith('Copy'), mine
    assert len(now['choices'][3]) == len(hairs) + 1
    assert made not in [x['key'] for x in server.race_head_parts(nord, False)['choices'].get(3, [])]   # (a woman's)
    # (an extra part is never offered alone; a solid tint part, as a war paint or horns, is)
    parts = {}
    for f in g.forms:
        if g.forms[f][1].tag == 'HDPT':
            d = dict(tes4.iter_subrecords(g.plugins[g.forms[f][0]].data(g.forms[f][1])))
            parts[g.key(f)] = d['DATA'][0]
    offered = {x['key'] for rows in now['choices'].values() for x in rows}
    assert not [k for k in offered if k in parts and parts[k] & 0x08]
    # (the Face window asks the same: a Nord woman's Parts tab has it)
    woman = next(f for f in g.forms if g.forms[f][1].tag == 'NPC_' and _is_nord_woman(server, g, f, edid['NordRace']))
    face = faceserve.face({'key': g.key(woman)})
    assert made in [x['key'] for x in face['choices']['choices'][3]]
    # (saved: given to Lydia with a real hair's mesh and tri, her face is baked with it and she points at its new ID)
    import facegen
    import home
    lydia = 'Skyrim.esm:0A2C8E'
    real = {x['path']: x['value'] for x in server.record_plain(edid['HairFemaleNord06'])}
    server.record_edit({'key': made, 'set': {'MODL': real['MODL'], 'NAM1.tri': real['NAM1.tri']}})
    kinds = server.race_head_parts(nord, True, [k for k, _n in _plain(server, lydia)['PNAM']['value']])['have']
    own = [k for k, _n in _plain(server, lydia)['PNAM']['value'] if kinds.get(k) != 3]
    server.record_edit({'key': lydia, 'set': {'PNAM': own + [made]}})
    old = home.HOME, home.BACKUPS
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    try:
        res = espwrite.Writer(g, server.ED, 'NewHair.esp', out).write()
    finally:
        home.HOME, home.BACKUPS = old
    assert res['facegen'] == 1 and not res['warnings'], res
    edid_made = server.ED.records['%' + made]['EDID'].encode('ascii')
    assert edid_made in open(os.path.join(out, facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E)), 'rb').read()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NewHair.esp')])
    try:
        p = g2.plugins[-1]
        got = [(rec, dict(tes4.iter_subrecords(p.data(rec)))) for rec, _g in p.walk() if rec.tag == 'HDPT']
        assert len(got) == 1, got
        rec, d = got[0]
        flags = dict(tes4.iter_subrecords(g.plugins[g.forms[server._rfid(src)][0]].data(g.forms[server._rfid(src)][1])))['DATA']
        assert d['MODL'] == real['MODL'].encode('cp1252') + b'\0' and d['DATA'] == flags and d['EDID'] == edid_made + b'\0'
        assert d['FULL'] and real['NAM1.tri'].encode('cp1252') in b''.join(b for t, b in tes4.iter_subrecords(p.data(rec)) if t == 'NAM1')
        k = g2.key(g2.to_global(len(g2.plugins) - 1, rec.formid))
        server.GD, server.ED = g2, edits.Edits()
        server.HEAD_PARTS = None
        assert k in [x['key'] for x in server.race_head_parts(nord, True)['choices'][3]]
        assert k in [x for x, _n in _plain(server, lydia)['PNAM']['value']]
    finally:
        for p in g2.plugins:
            p.close()
        server.HEAD_PARTS = None


def _plain(server, key):
    return {x['path']: x for x in server.record_plain(key)}


def _is_nord_woman(server, g, f, race):
    i, rec = g.forms[f]
    d = dict(tes4.iter_subrecords(g.plugins[i].data(rec)))
    if 'RNAM' not in d or 'ACBS' not in d or 'TPLT' in d:
        return False
    return g.to_global(i, struct.unpack('<I', d['RNAM'])[0]) == race and struct.unpack_from('<I', d['ACBS'])[0] & 1

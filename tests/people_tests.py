"""Tests for people's looks and animations (hair tint in the Render Window and FaceGen, the face in plain words,
the sheet's Animations tab); run.py picks them up with its own. They read the game's files, write only into
temporary folders, and never start the game."""
import json
import os
import struct
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _server(g):
    import edits
    import server
    server.GD, server.ED = g, edits.Edits()
    return server


def _by(g, edid, tag):
    return next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid)


def test_npc_faces_lay_back():
    """Every character (NPC_) of the game's own plugins lays back byte for byte with its plain fields laid over it
    (the face too: shape sliders, presets, skin colour, tint layers; after a trip through JSON as the page sends it)."""
    import gamedata
    import schema
    import tes4
    data = _game().data_dir
    n = layers = 0

    def back(x):
        if x['kind'] == 'fids':
            return [k for k, _n in x['value']]
        if x['kind'] == 'list':
            return [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items()} for r in x['value']]
        return x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag != 'NPC_' or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode('NPC_', fields, lambda v: '', lambda v: '%08X' % v, text)
                changes = json.loads(json.dumps({x['path']: back(x) for x in shown}))
                got = schema.apply('NPC_', fields, changes, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, hex(rec.formid), [t for t, _b in fields][-8:], [t for t, _b in got][-8:])
                n += 1
                layers += len(changes['NAM9']['layers'])
        finally:
            p.close()
    assert n > 7000 and layers > 40000, (n, layers)
    print('    %d characters, %d tint layers, all lay back' % (n, layers))


def test_npc_face_edits():
    """A face changed in plain words: a slider, a preset, the skin colour, a tint layer's colour / preset / amount, one
    taken out, one added: each lands where the game keeps it, the rest of the record untouched (NAM9's last float,
    NAMA's unused one, TINC's fourth byte); a character with no sliders gets a NAM9 the game's shape. FaceGen at Save
    follows: a slider moves the head's vertices, the skin colour changes the tint."""
    import facegen
    import schema
    import tes4
    g = _game()
    lydia = g.from_key('Skyrim.esm:0A2C8E')
    i, rec = g.forms[lydia]
    fields = list(tes4.iter_subrecords(g.plugins[i].data(rec)))
    face = schema._face_decode(fields)
    assert len(face['sliders']) == 18 and face['presets'] and face['skin'].startswith('#') and len(face['layers']) > 3
    v = json.loads(json.dumps(face))
    v['sliders'][0] = 0.5                       # (nose longer)
    v['presets']['nose'] = 3
    v['skin'] = '#806040'
    v['layers'][0].update(color='#102030', value=40, preset=-1)
    gone = v['layers'].pop(1)
    v['layers'].append({'index': gone['index'], 'color': '#ff0000', 'value': 77, 'preset': -1})
    got = schema.apply('NPC_', fields, {'NAM9': v}, lambda k: 0, None)
    d = dict(got)
    assert struct.unpack('<19f', d['NAM9'])[0] == 0.5 and d['NAM9'][72:] == dict(fields)['NAM9'][72:]
    assert struct.unpack('<4i', d['NAMA'])[0] == 3 and d['NAMA'][4:8] == dict(fields)['NAMA'][4:8]
    assert [round(x * 255) for x in struct.unpack('<3f', d['QNAM'])] == [0x80, 0x60, 0x40]
    back = schema._face_decode(got)
    assert back['layers'][0]['color'] == '#102030' and back['layers'][0]['value'] == 40 and back['layers'][0]['preset'] == -1
    assert [x['index'] for x in back['layers']] == [x['index'] for x in v['layers']]
    tinc = [b for t, b in got if t == 'TINC']
    old_tinc = [b for t, b in fields if t == 'TINC']
    assert tinc[0][3] == old_tinc[0][3]         # (its fourth byte kept)
    assert [t for t, _b in got if t not in schema._TINT_TAGS] == [t for t, _b in fields if t not in schema._TINT_TAGS]
    same = lambda fl: [f for f in fl if f[0] not in ('NAM9', 'NAMA', 'QNAM') + schema._TINT_TAGS]
    assert same(got) == same(fields)
    # (one with no sliders: NAM9 made as the game's are, 18 sliders and FLT_MAX, where ORDER puts it)
    plain = next(f for f in g.forms if g.forms[f][1].tag == 'NPC_' and
                 'NAM9' not in dict(tes4.iter_subrecords(g.plugins[g.forms[f][0]].data(g.forms[f][1]))))
    pf = list(tes4.iter_subrecords(g.plugins[g.forms[plain][0]].data(g.forms[plain][1])))
    pv = schema._face_decode(pf)
    assert pv['sliders'] == [0.0] * 18
    assert schema.apply('NPC_', pf, {'NAM9': pv}, lambda k: 0, None) == pf      # (nothing added when nothing changed)
    pv['sliders'][5] = -0.25
    pg = schema.apply('NPC_', pf, {'NAM9': pv}, lambda k: 0, None)
    nam9 = dict(pg)['NAM9']
    assert len(nam9) == 76 and struct.unpack('<19f', nam9)[5] == -0.25 and nam9[72:] == schema._FLT_MAX
    tags = [t for t, _b in pg]
    order = schema.ORDER['NPC_']
    assert [order.index(t) for t in tags if t in order] == sorted(order.index(t) for t in tags if t in order)
    # FaceGen: the slider moves the head, the skin colour the tint
    src = facegen.Source(g)
    fn = lambda x: g.to_global(i, x) if x else 0
    mesh0, tint0 = facegen.build(src, lydia, fields, fn, 'Skyrim.esm')
    mesh1, tint1 = facegen.build(src, lydia, got, fn, 'Skyrim.esm')
    import nifwrite
    heads = lambda m: {b.f['name']: b.f['dyn'] for b in nifwrite.read(m).blocks if b.type == 'BSDynamicTriShape'}
    h0, h1 = heads(mesh0), heads(mesh1)
    moved = max(abs(a - b) for k in h0 for a, b in zip(h0[k], h1[k]))
    assert moved > 0.1, moved
    assert tint0 != tint1
    print('    Lydia: nose longer moves her head up to %.2f units; NAM9 made for %s' % (moved, g.edid(plain)))


def test_hair_tint():
    """Hair, brows and beard are tinted as the game does: the Render Window's mesh reader gives each hair-shader shape
    the colour baked in; a character's own hair colour (HCLF x 2 / 255), else its race's for the sex, else black, is
    what every game head checked bakes (and what FaceGen at Save writes); an unsaved hair colour shows at once."""
    import actors
    import facegen
    import nif
    import nifwrite
    g = _game()
    srv = _server(g)
    lydia = g.from_key('Skyrim.esm:0A2C8E')
    p = actors.parts(g, lydia)
    face = next(x['model'] for x in p['parts'] if x.get('face'))
    shapes = nif.mesh_from_nif(g.read_file(face))
    hair = [s['hair'] for s in shapes if s.get('hair')]
    black = _by(g, 'HairColor11Black', 'CLFM')
    want = [round(2 * c / 255, 3) for c in actors._R(g, black).first('CNAM')[:3]]
    assert len(hair) >= 3 and all(h == want for h in hair), (hair, want)        # (hair twice, brows)
    assert max(abs(x - y) for x, y in zip(p['hair'], want)) < 0.001 and p['looks'] == lydia
    # (the rule, over the game's heads: own colour, else the race's, else black)
    checked = 0
    src = facegen.Source(g)
    for fid, (i, rec) in g.forms.items():
        if rec.tag != 'NPC_' or checked >= 300:
            continue
        r = actors._R(g, fid)
        path = actors._facegen(g, fid)
        if not path or (len(r.first('ACBS') or b'') >= 24 and struct.unpack_from('<H', r.first('ACBS'), 22)[0] & 1 and r.fid('TPLT')):
            continue
        baked = [b.f['tail'][:3] for b in nifwrite.read(g.read_file(path)).blocks
                 if b.type == 'BSLightingShaderProperty' and b.f['shader_type'] == 6]
        if not baked:
            continue
        mine = actors.hair_color(g, fid)
        assert all(max(abs(x - y) for x, y in zip(t, mine)) < 0.001 for t in baked), (g.edid(fid), baked, mine)
        fg = facegen.hair_color(src, r.fid('HCLF') or 0, r.fid('RNAM'), actors._female(r))
        assert [round(x, 4) for x in fg] == [round(x, 4) for x in mine], (g.edid(fid), fg, mine)
        checked += 1
    assert checked >= 300
    # (no colour of its own: the race's)
    hath = g.from_key('Skyrim.esm:01339C')
    assert actors._R(g, hath).fid('HCLF') is None
    dark = _by(g, 'HairColor09DarkBrown', 'CLFM')
    assert actors.hair_color(g, hath) == [round(2 * c / 255, 4) for c in actors._R(g, dark).first('CNAM')[:3]]
    # (an unsaved hair colour: /api/actor gives it before Save makes the head again)
    blond = _by(g, 'HairColor04HoneyBlond', 'CLFM')
    srv.record_edit({'key': g.key(lydia), 'set': {'HCLF': g.key(blond)}})
    now = srv.actor_now(p)
    assert now['hair'] == actors.hair_color(g, lydia, blond) and now['hair'] != p['hair'] and now['looks'] == g.key(lydia)
    print('    %d game heads agree with the rule; Lydia blond at once' % checked)


def test_animations():
    """A character's Animations tab: its race's skeleton and behaviour graph for its sex (files found), its packages'
    idles, the idles whose conditions name it, its behaviour graph's idle tree; a race's for both sexes."""
    import tes4
    g = _game()
    srv = _server(g)
    lydia = g.from_key('Skyrim.esm:0A2C8E')
    a = srv.animations(g.key(lydia))
    assert [x['sex'] for x in a['skeleton']] == ['female'] and a['skeleton'][0]['found']
    assert a['skeleton'][0]['path'].lower().endswith('skeleton_female.nif')
    assert a['behaviour'][0]['path'].lower().endswith('defaultfemale.hkx') and a['behaviour'][0]['found']
    assert a['race']['edid'] == 'NordRace' and a['attacks'] > 10 and len(a['packages']) >= 3
    assert a['graph']['count'] > 500 and any(x['edid'] == 'IdleBook_ReadTG06' for x in a['graph']['roots'])
    # (a package that names idles, and a character whose conditions name them, found in the game)
    subs = lambda f: list(tes4.iter_subrecords(g.plugins[g.forms[f][0]].data(g.forms[f][1])))
    with_idles = {f for f in g.forms if g.forms[f][1].tag == 'PACK' and any(t == 'IDLA' for t, _b in subs(f))}
    who = pk = None
    for f in g.forms:
        if g.forms[f][1].tag == 'NPC_':
            hit = [g.to_global(g.forms[f][0], struct.unpack('<I', x)[0]) for t, x in subs(f) if t == 'PKID']
            hit = [h for h in hit if h in with_idles]
            if hit:
                who, pk = f, hit[0]
                break
    assert who, 'no character in the game has a package that names idles?'
    b = srv.animations(g.key(who))
    row = next(p for p in b['packages'] if p['key'] == g.key(pk))
    assert row['idles'], row
    named = next((r for r in srv._idles() if r[5] and next(iter(r[5])) in g.forms and g.forms[next(iter(r[5]))][1].tag == 'NPC_'), None)
    if named:
        c = srv.animations(g.key(next(iter(named[5]))))
        assert any(x['key'] == g.key(named[0]) for x in c['own'])
    race = srv.animations(g.key(_by(g, 'NordRace', 'RACE')))
    assert [x['sex'] for x in race['skeleton']] == ['male', 'female'] and len(race['behaviour']) == 2
    print('    Lydia: %d idles in her graph (%d at the top); %s plays %d from %s' % (
        a['graph']['count'], len(a['graph']['roots']), g.edid(who), len(row['idles']), g.edid(pk)))

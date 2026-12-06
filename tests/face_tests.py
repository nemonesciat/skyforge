"""Tests for the Face window (faceserve.py, facegen.preview / apply_sculpt / sculpt_from_head, web/face.js's morphing
done here the same way); run.py picks them up with its own. They read the game's files, write only into temporary
folders, and never start the game."""
import base64
import os
import random
import struct
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

LYDIA, MJOLL, BANDIT = 'Skyrim.esm:0A2C8E', 'Skyrim.esm:01336B', 'Skyrim.esm:039D51'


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


def _dyn(mesh):
    import nifwrite
    return {b.f['name']: b.f['dyn'] for b in nifwrite.read(mesh).blocks if b.type == 'BSDynamicTriShape'}


def _morphed(s, sliders, weight, sculpt=None, face=None):
    """A preview shape's positions as web/face.js fcMorph makes them (base + slider ends + thinness + sculpt)."""
    p = list(s['base'])

    def add(m, w):
        if m and w:
            for n, v in enumerate(m['i']):
                for c in range(3):
                    p[3 * v + c] += m['d'][3 * n + c] * w
    for k, x in enumerate(sliders):
        if x > 0:
            add(s['morphs'].get('%d+' % k), x)
        elif x < 0:
            add(s['morphs'].get('%d-' % k), -x)
    add(s['morphs'].get('skinny'), 1 - max(0, min(100, weight)) / 100)
    return p


def test_face_preview_is_the_bake():
    """The Face window's head, morphed in the page as its sliders and weight move, is the head Save bakes: for three
    characters with every slider, preset and the weight changed, each shape's positions agree within 0.002."""
    import facegen
    srv = _server(_game())
    import faceserve
    rnd = random.Random(7)
    for key in (LYDIA, MJOLL, BANDIT):
        v = faceserve._face_of(key)['value']
        v['sliders'] = [round(rnd.uniform(-1, 1), 2) for _ in v['sliders']]
        if v.get('presets'):
            v['presets'] = {'nose': 3, 'eyes': 5, 'lips': 7}
        faceserve._lay(key, {'NAM9': v, 'NAM7.weight': 30.0}, 'test')
        fields = faceserve._fields(key)
        d = faceserve.face({'key': key})
        assert len(d['sliders']) == 18 and d['sliders'][0][1] == 'sRSMNoseLength' and d['head'], key
        got = {s['name']: s for s in d['head']['shapes']}
        mesh, _t = facegen.build(facegen.Source(srv.GD), srv._rfid(key), fields, lambda x: x, 'Skyrim.esm', tint_too=False)
        baked = _dyn(mesh)
        assert set(got) == set(baked), (key, sorted(got), sorted(baked))
        sl = [float(x) for x in v['sliders']]
        for name, s in got.items():
            p, q = _morphed(s, sl, 30.0), baked[name]
            err = max(abs(p[3 * k + c] - q[4 * k + c]) for k in range(len(p) // 3) for c in range(3))
            assert err < 0.002, (key, name, err)
        assert any(s['morphs'] for s in got.values()) and any(s['face'] for s in got.values())
    srv.ED = __import__('edits').Edits()


def test_face_parts_lie_together():
    """Every part of a FaceGen head is placed by its head bone (the face and hair name NPC Spine2 first, whose node
    puts them 3-4 units off): in the view (nif.mesh_from_nif) and in facegen.frame, Lydia's brows lie on her face."""
    import facegen
    import nif
    import nifwrite
    g = _game()
    data = g.read_file(facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E))
    shapes = nif.mesh_from_nif(data)
    blocks = [b for b in nifwrite.read(data).blocks if b.type == 'BSDynamicTriShape']
    by = {b.f['name']: s for b, s in zip(blocks, shapes)}
    face, brows = by['FemaleHeadNord']['p'], by['FemaleBrowsHuman01']['p']
    pts = [face[k:k + 3] for k in range(0, len(face), 3)]
    near = sorted(min(sum((a - b) ** 2 for a, b in zip(brows[k:k + 3], q)) for q in pts) ** 0.5 for k in range(0, len(brows), 3))
    assert near[len(near) // 2] < 0.05, near[len(near) // 2]


def test_face_sculpt_baked():
    """A sculpt is laid on the face part's own positions after every morph; the brows, hairline and hair under it
    follow, the eyes don't; one made on another face part isn't laid on (and Save says so); a weight change alone
    makes the head again (NAM7 moves the neck's SkinnyMorph)."""
    import tempfile
    import edits
    import espwrite
    import facegen
    import home
    g = _game()
    srv = _server(g)
    import faceserve
    fields = faceserve._fields(LYDIA)
    src = facegen.Source(g)
    plain, _t = facegen.build(src, srv._rfid(LYDIA), fields, lambda x: x, 'Skyrim.esm', tint_too=False)
    base = _dyn(plain)
    face = base['FemaleHeadNord']
    nv = len(face) // 4
    # the forehead's points (the brows lie there): pushed 0.5 forward (the face's own +y)
    top = sorted(range(nv), key=lambda v: -face[4 * v + 2])[:300]
    sc = {'part': 'FemaleHeadNord', 'nv': nv, 'i': top, 'd': [x for _v in top for x in (0.0, 0.5, 0.0)]}
    rep = {}
    mesh, _t = facegen.build(src, srv._rfid(LYDIA), fields, lambda x: x, 'Skyrim.esm', rep, sculpt=sc, tint_too=False)
    got = _dyn(mesh)
    assert rep['sculpt'] == 'ok', rep
    for v in range(nv):
        want = face[4 * v + 1] + (0.5 if v in set(top) else 0.0)
        assert abs(got['FemaleHeadNord'][4 * v + 1] - want) < 1e-4
    moved = lambda name: sum(1 for k in range(len(base[name]) // 4) if abs(got[name][4 * k + 1] - base[name][4 * k + 1]) > 0.1)
    assert moved('HairLineFemaleNord02') > 0 and moved('HairFemaleNord02') > 0, (moved('HairLineFemaleNord02'), moved('HairFemaleNord02'))
    assert got['FemaleEyesHumanGreenHazel'] == base['FemaleEyesHumanGreenHazel']
    # another face part's sculpt: left out, said why
    rep = {}
    mesh, _t = facegen.build(src, srv._rfid(LYDIA), fields, lambda x: x, 'Skyrim.esm', rep,
                             sculpt=dict(sc, part='FemaleHeadHighElf'), tint_too=False)
    assert 'FemaleHeadHighElf' in rep['sculpt'] and _dyn(mesh)['FemaleHeadNord'] == face, rep
    # through the server (one Undo) and Save into a temporary Data folder
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    old = home.HOME, home.BACKUPS
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    try:
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': sc})
        assert srv.ED.summary()['undo'] == 'Sculpt the face' and srv.ED.records['%' + LYDIA] == {'_sculpt': sc}
        for bad in ({'part': 'x', 'nv': nv, 'i': [nv], 'd': [0, 0, 0]}, {'part': 'x', 'nv': nv, 'i': [1], 'd': [0, 0, 999]},
                    {'part': 'x', 'nv': nv, 'i': [1, 2], 'd': [0, 0, 0]}):
            try:
                faceserve.sculpt_set({'key': LYDIA, 'sculpt': bad})
                raise AssertionError('took %r' % bad)
            except ValueError:
                pass
        res = espwrite.Writer(g, srv.ED, 'FaceSculpt.esp', out).write()
        assert res['facegen'] == 1 and not res['warnings'], res
        saved = _dyn(open(os.path.join(out, facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E)), 'rb').read())
        assert max(abs(a - b) for a, b in zip(saved['FemaleHeadNord'], got['FemaleHeadNord'])) < 1e-5
        # the face part changed since: saved with a warning, the sculpt left out
        faceserve._lay(LYDIA, {'PNAM': [g.key(next(f for f in g.forms if g.edid(f) == 'FemaleHeadNordAstrid'))]}, 'test')
        res = espwrite.Writer(g, srv.ED, 'FaceSculpt2.esp', out).write()
        assert any('sculpting wasn\'t laid on' in w for w in res['warnings']), res
        # a weight change alone makes her head again
        srv.ED = edits.Edits()
        faceserve._lay(LYDIA, {'NAM7.weight': 20.0}, 'test')
        res = espwrite.Writer(g, srv.ED, 'FaceWeight.esp', out).write()
        assert res['facegen'] == 1, res
        # clearing it: no change left on a game record
        srv.ED = edits.Edits()
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': sc})
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': None})
        assert srv.ED.records.get('%' + LYDIA) is None
    finally:
        home.HOME, home.BACKUPS = old
        srv.ED = edits.Edits()


def test_face_values_lay_back_through_the_window():
    """What the Face window sends back unchanged (face, head parts, hair colour, complexion, weight, as the page has
    them) gives the same bytes, over 400 of the game's characters; each send is one Undo."""
    import json
    g = _game()
    srv = _server(g)
    import faceserve
    npcs = sorted(f for f, (i, r) in g.forms.items() if r.tag == 'NPC_' and not r.flags & 0x20)
    rnd = random.Random(11)
    n = 0
    for fid in rnd.sample(npcs, 400):
        key = g.key(fid)
        plain = srv.record_plain(key)
        val = lambda p: next((x['value'] for x in plain if x['path'] == p), None)
        set_ = {'NAM9': val('NAM9'), 'PNAM': [x[0] for x in val('PNAM') or []], 'HCLF': val('HCLF') or '',
                'FTST': val('FTST') or ''}
        if val('NAM7.weight') is not None:
            set_['NAM7.weight'] = val('NAM7.weight')
        set_ = json.loads(json.dumps(set_))
        srv.record_edit({'key': key, 'set': set_, 'label': 'test'})
        assert faceserve._fields(key) == srv._global_fields(fid), (key, g.edid(fid))
        n += 1
    assert n == 400 and len(srv.ED.undo) >= 400
    srv.ED = __import__('edits').Edits()


def test_face_import_kit():
    """Another character's face copied (one Undo; without their race only what fits), a face file out and back in
    (by editor ID when a key isn't loaded), and a head mesh fitted as sculpting (Lydia's own baked head: the
    differences of the CK's bake from Skyforge's, all small; another race's head: refused)."""
    import facegen
    g = _game()
    srv = _server(g)
    import faceserve
    face = lambda k: faceserve._face_of(k)
    mj = face(MJOLL)
    faceserve.copy({'key': LYDIA, 'from': MJOLL, 'race': True})
    ly = face(LYDIA)
    assert ly['parts'] == mj['parts'] and ly['hair'] == mj['hair'] and ly['value']['sliders'] == mj['value']['sliders']
    assert [(x['index'], x['color'], x['value']) for x in ly['value']['layers']] == [(x['index'], x['color'], x['value']) for x in mj['value']['layers']]
    assert srv.ED.summary()['undo'].startswith('Copy Mjoll')
    srv.undo_redo('undo')
    assert srv.ED.records.get('%' + LYDIA) is None
    try:
        faceserve.copy({'key': LYDIA, 'from': LYDIA})
        raise AssertionError('copied onto itself')
    except ValueError:
        pass
    # another race, without it: shape and skin go over, tint layers and parts its race hasn't got are left out
    elenwen = g.key(next(f for f in g.forms if g.edid(f) == 'Elenwen'))
    got = faceserve.copy({'key': LYDIA, 'from': elenwen, 'race': False})
    assert got['left'] and face(LYDIA)['race'] == mj['race'] and face(LYDIA)['value']['sliders'] == face(elenwen)['value']['sliders'], got
    srv.undo_redo('undo')
    got = faceserve.copy({'key': LYDIA, 'from': elenwen, 'race': True})
    assert not got['left'] and face(LYDIA)['race'] == face(elenwen)['race'] and face(LYDIA)['parts'] == face(elenwen)['parts']
    srv.undo_redo('undo')
    # a face file: out, and back in onto another character (keys spoilt: found by editor ID)
    p = faceserve.preset_get({'key': MJOLL})
    assert p['skyforge'] == 'face' and p['race']['edid'] == 'NordRace' and all(x['edid'] for x in p['parts'])
    for x in p['parts']:
        x['key'] = 'Missing.esp:000801'
    got = faceserve.preset_set({'key': LYDIA, 'preset': p, 'race': True})
    ly = face(LYDIA)
    assert ly['parts'] == mj['parts'] and ly['value']['sliders'] == mj['value']['sliders'] and not got['left'], got
    srv.undo_redo('undo')
    for bad in ({'skyforge': 'other'}, {'skyforge': 'face', 'face': {'sliders': 'x'}}):
        try:
            faceserve.preset_set({'key': LYDIA, 'preset': bad})
            raise AssertionError('took %r' % bad)
        except ValueError:
            pass
    # a head mesh: Lydia's own baked one fits as a small sculpt; a man's head doesn't fit a woman's face
    own = g.read_file(facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E))
    got = faceserve.from_nif({'key': LYDIA, 'data': base64.b64encode(own).decode()})
    sc = srv.ED.records['%' + LYDIA]['_sculpt']
    assert sc['part'] == 'FemaleHeadNord' and 0 < got['moved'] and max(abs(x) for x in sc['d']) < 0.05, (got, max(map(abs, sc['d'])))
    other = g.read_file(facegen.FACEGEOM % ('Skyrim.esm', 0x039D51))
    try:
        faceserve.from_nif({'key': LYDIA, 'data': base64.b64encode(other).decode()})
        raise AssertionError('fitted a man\'s head onto a woman')
    except ValueError as e:
        assert 'vertices' in str(e), e
    srv.ED = __import__('edits').Edits()


def test_face_sculpt_survives_the_next_save():
    """A sculpt saved once stays: the next Save that makes the head again (here only a weight change, as a new session
    with no sculpt in the edits) lays the kept sculpting on again (it had been lost: the save-twice sweep, 5 Dec 2026);
    the Face window shows it; clearing it on purpose clears it for good."""
    import tempfile
    import edits
    import espwrite
    import facegen
    import home
    import faceserve
    g = _game()
    srv = _server(g)
    fields = faceserve._fields(LYDIA)
    src = facegen.Source(g)
    plain, _t = facegen.build(src, srv._rfid(LYDIA), fields, lambda x: x, 'Skyrim.esm', tint_too=False)
    face = _dyn(plain)['FemaleHeadNord']
    nv = len(face) // 4
    top = sorted(range(nv), key=lambda v: -face[4 * v + 2])[:300]
    sc = {'part': 'FemaleHeadNord', 'nv': nv, 'i': top, 'd': [x for _v in top for x in (0.0, 0.5, 0.0)]}
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    old = home.HOME, home.BACKUPS
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    seen = []
    real = facegen.build

    def spy(*a, **k):
        seen.append(k.get('sculpt'))
        return real(*a, **k)
    facegen.build = spy
    try:
        srv.ED = edits.Edits()
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': sc})
        res = espwrite.Writer(g, srv.ED, 'Sculpted.esp', out).write()
        assert seen[-1] == sc
        assert res['faces'] == [LYDIA], res['faces']     # (the page draws her head anew from these)
        rel = facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E)
        assert facegen.kept_sculpt(rel) == sc
        # (a new session: nothing of the sculpt in the edits; only her weight changes)
        srv.ED = edits.Edits()
        assert faceserve._face_of(LYDIA)['sculpt'] == sc, 'copying a face takes the saved sculpting'
        assert faceserve.face({'key': LYDIA})['sculpt'] == sc, 'the Face window (GET /api/face) shows the saved sculpting'
        faceserve._lay(LYDIA, {'NAM7.weight': 20.0}, 'test')
        res = espwrite.Writer(g, srv.ED, 'Sculpted.esp', out).write()
        assert res['facegen'] == 1 and seen[-1] == sc, ('the sculpting was lost', seen[-1] is None)
        # (cleared on purpose: made without it, and forgotten)
        srv.ED = edits.Edits()
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': None})
        assert srv.ED.records['%' + LYDIA].get('_sculpt', 'missing') is None
        espwrite.Writer(g, srv.ED, 'Sculpted.esp', out).write()
        assert seen[-1] is None and facegen.kept_sculpt(rel) is None
    finally:
        facegen.build = real
        home.HOME, home.BACKUPS = old
        srv.ED = edits.Edits()


def test_face_shows_in_the_view_before_save():
    """/api/actor draws a character's unsaved face (sculpt or face fields) from a head made as Save will make it,
    under a path of its own that /api/mesh serves; with no face change it's the game's FaceGen head again (the
    owner, 5 Dec 2026: Apply showed nothing in the Render Window until a Save and a Refresh)."""
    import actors
    import edits
    import faceserve
    import viewserve
    g = _game()
    srv = _server(g)
    try:
        got = srv.actor_now(actors.parts(g, g.from_key(LYDIA)))
        head = [p['model'] for p in got['parts'] if p.get('face')]
        assert head and 'facegendata' in head[0].lower(), got['parts']
        plain = srv.mesh(head[0])['shapes']
        import facegen
        made, _t = facegen.build(facegen.Source(g), srv._rfid(LYDIA), faceserve._fields(LYDIA), lambda x: x, 'Skyrim.esm', tint_too=False)
        nv = len(_dyn(made)['FemaleHeadNord']) // 4
        face = next(s for s in plain if len(s['p']) == 3 * nv)
        top = sorted(range(nv), key=lambda v: -face['p'][3 * v + 2])[:200]
        sc = {'part': 'FemaleHeadNord', 'nv': nv, 'i': top, 'd': [x for _v in top for x in (0.0, 0.0, 3.0)]}
        faceserve.sculpt_set({'key': LYDIA, 'sculpt': sc})
        got = srv.actor_now(actors.parts(g, g.from_key(LYDIA)))
        heads = [p['model'] for p in got['parts'] if p.get('face')]
        assert len(heads) == 1 and heads[0].lower().startswith(viewserve.FACE_DIR), got['parts']
        shapes = srv.asset_answer('/api/mesh', heads[0], g)[0]['shapes']
        assert shapes and 'error' not in srv.mesh(heads[0]), srv.mesh(heads[0])
        moved = next(s for s in shapes if len(s['p']) == 3 * nv)
        assert max(moved['p'][3 * v + 2] - face['p'][3 * v + 2] for v in top) > 2.5
        # the same face asked again: the same head; another change: a new path
        assert srv.actor_now(actors.parts(g, g.from_key(LYDIA)))['parts'][-1]['model'] == heads[0]
        faceserve._lay(LYDIA, {'NAM7.weight': 10.0}, 'test')
        again = srv.actor_now(actors.parts(g, g.from_key(LYDIA)))['parts'][-1]['model']
        assert again != heads[0] and again.lower().startswith(viewserve.FACE_DIR)
        # Undo says which record it changed (the page draws that character anew)
        assert srv.undo_redo('undo')['records'] == [LYDIA]
        # changes undone: the FaceGen head again
        srv.ED = edits.Edits()
        got = srv.actor_now(actors.parts(g, g.from_key(LYDIA)))
        assert 'facegendata' in [p['model'] for p in got['parts'] if p.get('face')][0].lower()
    finally:
        srv.ED = edits.Edits()


def test_facegen_with_bones_at_the_origin():
    """A tester, 6 Dec 2026: every person Rigmor of Bruma adds had their head at their feet. That mod's FaceGen files
    leave every bone node at the origin (the game places heads on the actor's skeleton and never reads them); the
    game's own all put the bones at one set of places (nif.FACEGEN_BONES). Lydia's head with its bones zeroed the same
    way lands where her own does; her own file is drawn as before."""
    import facegen
    import nif
    g = _game()
    data = g.read_file(facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E))
    own = nif.mesh_from_nif(data)
    f = nif.Nif(data)
    zeroed = bytearray(data)
    n = 0
    for i, t in enumerate(f.types):
        b = f.block(i)
        if t == 'NiNode' and (b.get('name') or '') in nif.FACEGEN_BONES:
            raw = struct.pack('<3f', *b['t'])
            at = zeroed.find(raw)
            assert at > 0 and zeroed.find(raw, at + 1) < 0, b['name']
            zeroed[at:at + 12] = bytes(12)
            n += 1
    assert n >= 2
    assert all(abs(v) < 1e-6 for i, t in enumerate(nif.Nif(bytes(zeroed)).types) if t == 'NiNode'
               and (nif.Nif(bytes(zeroed)).block(i).get('name') or '') in nif.FACEGEN_BONES
               for v in nif.Nif(bytes(zeroed)).block(i)['t'])
    fixed = nif.mesh_from_nif(bytes(zeroed))
    assert len(fixed) == len(own)
    for a, b in zip(own, fixed):
        assert max(abs(x - y) for x, y in zip(a['p'], b['p'])) < 0.05, (a['tex'])

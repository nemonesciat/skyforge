"""Tests for views.py (dialogue views, region objects, previews); run.py picks them up with its own."""
import os
import struct

import gamedata
import tes4


def _game():
    import sys
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):           # (run on its own, not through run.py)
        import run as main
    return main.game()


def test_dialogue_view_reads_the_cks_layouts():
    """A quest's dialogue as boxes: DA01's views come from the CK's saved diagrams (Scripts.zip DialogueViews), every
    topic gets a box, links run between topics it shows; most of Skyrim.esm's views find their diagram."""
    import edits
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    q = {r['edid']: r for r in views.views_list()}
    d = views.dialogue_view(q['DA01']['key'])
    assert sum(v['from_ck'] for v in d['views']) >= 5, [(v['edid'], v['from_ck']) for v in d['views']]
    assert all(t['box'] and len(t['box']) == 4 for t in d['topics'].values())
    assert all(b['box'] for b in d['branches'].values())
    assert len(d['links']) > 20 and all(l[1] in d['topics'] and l[2] in d['topics'] for l in d['links'])
    dlvw = [f for f in g.forms if g.forms[f][1].tag == 'DLVW' and g.forms[f][0] == 0]
    found = sum(1 for f in dlvw if views.diagram(f))
    assert found > len(dlvw) // 2, (found, len(dlvw))
    print('    %d of Skyrim.esm\'s %d dialogue views have the CK\'s diagram' % (found, len(dlvw)))


def test_dialogue_where_a_line_sits():
    """A tester's case (4 Dec 2026): Find Text's "got some" row, Adrianne's Skyrim.esm:02AB9A, sits in Whiterun City
    Dialogue's Hello topic (Misc, no branch, hundreds of responses); its Record panel's Open the dialogue view sent the
    quest's first letter ('S') and the server's ValueError was "The dialogue couldn't be read". Now a key that isn't a
    quest is a sentence, and dialogue_where gives quest > branch > topic > response, the branch's too for DA01's."""
    import edits
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    bad = views.dialogue_view('S')
    assert 'error' in bad and 'quest' in bad['error'], bad
    assert 'error' in views.dialogue_where('S')
    w = views.dialogue_where('Skyrim.esm:02AB9A')
    assert w['type'] == 'INFO' and w['info']['key'] == 'Skyrim.esm:02AB9A' and 'Got some good pieces' in w['info']['line']
    t = w['topic']
    assert t['key'] == 'Skyrim.esm:02707A' and t['shared'] and t['subtype'] == 'HELO' and t['category_name'] == 'Misc', t
    assert t['responses'] > 200 and 1 <= t['at'] <= t['responses'], t
    assert w['branch'] is None and w['quest']['edid'] == 'DialogueWhiterun', w
    d = views.dialogue_view(w['quest']['key'])            # (what Open the dialogue view asks for now)
    assert t['key'] in d['topics'] and any(t['key'] in v['loose'] for v in d['views'])
    assert views.dialogue_where(t['key'])['topic']['at'] == 0
    q = next(r for r in views.views_list() if r['edid'] == 'DA01')
    d = views.dialogue_view(q['key'])
    br = next(b for b in d['branches'].values() if b['topics'])
    tk = br['topics'][0]
    ik = d['topics'][tk]['responses'][0]['info']
    w = views.dialogue_where(ik)
    assert w['branch']['key'] == br['key'] and w['topic']['key'] == tk and not w['topic']['shared'], w
    assert w['quest']['edid'] == 'DA01' and w['topic']['at'] == 1
    wb = views.dialogue_where(br['key'])
    assert wb['type'] == 'DLBR' and wb['topic'] is None and wb['quest']['key'] == q['key']


def test_dialogue_view_adds_topics_and_links():
    """From a view: a topic into an existing branch of a game quest, after one of its responses (one Undo, the
    response leads to it); a second as a new branch of the quest; a link made with record_edit. Saved and read back:
    the topics are the quest's, in their branches, the response's TCLT names the new topic; Undo takes one away."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    q = next(r for r in views.views_list() if r['edid'] == 'DA01')
    d = views.dialogue_view(q['key'])
    br = next(b for b in d['branches'].values() if b['topics'])
    t0 = br['topics'][0]
    resp = d['topics'][t0]['responses'][0]['info']
    got = views.dialogue_topic_add({'quest': q['key'], 'branch': br['key'], 'player': 'What brings you here?',
                                    'says': 'Just passing through.', 'link_from': resp})
    assert server.ED.summary()['undo'].startswith('Dialogue: ')
    d2 = views.dialogue_view(q['key'])
    assert got['topic'] in d2['branches'][br['key']]['topics']
    assert [resp, t0, got['topic']] in d2['links']
    other = views.dialogue_topic_add({'quest': q['key'], 'player': 'A new branch', 'says': 'Indeed.'})
    d3 = views.dialogue_view(q['key'])
    nb = d3['topics'][other['topic']]['branch']
    assert nb.startswith('+R') and d3['branches'][nb]['start'] == other['topic'] and d3['branches'][nb]['top']
    # (a link from the new topic's response back to the first one: record_edit, one Undo)
    ninfo = d3['topics'][other['topic']]['responses'][0]['info']
    server.record_edit({'key': ninfo, 'set': {'TCLT': [t0]}})
    assert [ninfo, other['topic'], t0] in views.dialogue_view(q['key'])['links']
    server.ED.do_undo()
    assert [ninfo, other['topic'], t0] not in views.dialogue_view(q['key'])['links']
    espwrite.Writer(g, server.ED, 'Views.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Views.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        me = len(g2.plugins) - 1
        mine = {g2.forms[f][1].tag: [] for f in g2.forms if f >> 24 == me}
        for f in g2.forms:
            if f >> 24 == me:
                mine[g2.forms[f][1].tag].append(f)
        assert sorted((t, len(v)) for t, v in mine.items()) == [('DIAL', 2), ('DLBR', 1), ('INFO', 2)], mine
        quest = g2.from_key(q['key'])
        for f in mine['DIAL']:
            assert struct.unpack('<I', g2.fields(f)['QNAM'])[0] == quest
        d4 = views.dialogue_view(q['key'])
        new_t = [k for k in d4['topics'] if g2.from_key(k) in mine['DIAL']]
        assert any(d4['topics'][k]['branch'] == br['key'] for k in new_t)
        assert any(l[0] == resp and l[2] in new_t for l in d4['links'])
        # (the changed response is an override in its topic's group; DA01's own views are untouched)
        i, rec = g2.forms[g2.from_key(resp)]
        assert i == me and rec.tag == 'INFO'
    finally:
        for p in g2.plugins:
            p.close()
        server.GD, server.ED = g, edits.Edits()


def test_region_objects():
    """A region's objects and grass (RDOT / RDGS, new sections in their RDAT) edited in plain fields; generated over the
    ground inside its area: one Undo, every object inside the area, on the ground, in the cells it covers, the same
    with the same seed; a region with no objects says so. Saved and read back: the entries lay back byte for byte."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    tam = next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel')
    regs = {r['edid']: r for r in views.regions(g.key(tam))}
    assert len(regs) > 200
    r = regs['AlexTundraSnow02']
    try:
        views.region_generate({'region': r['key']})
        assert False, 'no objects: refused'
    except ValueError as e:
        assert 'no objects' in str(e)
    rock = next(f for f in g.forms if g.forms[f][1].tag == 'STAT' and g.edid(f) == 'RockPileL01')
    grass = next(f for f in g.forms if g.forms[f][1].tag == 'GRAS')
    rows = [dict(object=g.key(rock), density=6.0, cluster=3, minslope=0, maxslope=40, flags=4, radius=300, minz=0, maxz=0,
                 sink=10, sinkvar=5, sizevar=20, turnx=0, turny=0, turnz=0)]
    server.record_edit({'key': r['key'], 'set': {'RDOT': rows, 'RDGS': [dict(grass=g.key(grass))]}})
    rd = views.region_data(r['key'])
    assert [o['object'] for o in rd['objects']] == [g.key(rock)] and rd['grass'] == [g.key(grass)]
    a = views.region_generate({'region': r['key'], 'seed': 7, 'preview': True})
    b = views.region_generate({'region': r['key'], 'seed': 7, 'preview': True})
    assert a == b and a['count'] > 0
    got = views.region_generate({'region': r['key'], 'seed': 7})
    assert got['count'] == a['count'] == len(got['keys'])
    assert server.ED.summary()['undo'].startswith('Region objects: AlexTundraSnow02')
    ground = views._Ground(tam)
    pts = rd['areas'][0]['points']
    for k in got['keys']:
        st = server.ED.get(k)
        x, y, z = st['p'][:3]
        assert any(views._inside(x, y, ar['points']) for ar in rd['areas'])
        h = ground.at(x, y)[0]
        assert h - 20 <= z <= h, (z, h)
        cx, cy = int(x // 4096), int(y // 4096)
        assert st['cell'] == g.key(g.grid(tam)[(cx, cy)])
    # (Obliterate: exactly those taken away, one Undo; Undo brings them back)
    pv = views.region_obliterate({'region': r['key'], 'preview': True})
    assert pv['count'] == len(got['keys']), (pv, len(got['keys']))
    ob = views.region_obliterate({'region': r['key']})
    assert ob['count'] == len(got['keys']) and all(server.ED.get(k) is None for k in got['keys'])
    assert server.ED.summary()['undo'].startswith('Obliterate region objects: AlexTundraSnow02')
    server.ED.do_undo()
    assert all(server.ED.get(k) is not None for k in got['keys'])
    # (only the cells asked for)
    one = got['cells'][0]
    c = views.region_generate({'region': r['key'], 'seed': 3, 'preview': True, 'cells': [one]})
    assert set(c['cells']) <= {one}
    server.ED.do_undo()
    assert all(server.ED.get(k) is None for k in got['keys'])
    espwrite.Writer(g, server.ED, 'Region.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Region.esp')])
    try:
        f = g2.from_key(r['key'])
        i, rec = g2.forms[f]
        fields = list(tes4.iter_subrecords(g2.plugins[i].data(rec)))
        tags = [t for t, _b in fields]
        rdot = next(b for t, b in fields if t == 'RDOT')
        assert len(rdot) == 52 and tags[tags.index('RDOT') - 1] == 'RDAT'
        assert struct.unpack_from('<I', fields[tags.index('RDOT') - 1][1])[0] == 2
        assert struct.unpack_from('<I', fields[tags.index('RDGS') - 1][1])[0] == 6
        assert abs(struct.unpack_from('<f', rdot, 8)[0] - 6.0) < 1e-6 and rdot[12] == 3
        server.GD, server.ED = g2, edits.Edits()
        rd2 = views.region_data(r['key'])
        assert rd2['objects'][0]['density'] == 6.0 and rd2['objects'][0]['radius'] == 300
        # (its shown values laid back give the same fields)
        import schema
        shown = schema.decode('REGN', fields, lambda v: '', lambda v: '%08X' % v, lambda t, b: tes4.zstr(b))
        back = {x['path']: ([{k: (v[0] if isinstance(v, list) else v) for k, v in row.items()} for row in x['value']]
                            if x['kind'] == 'list' else [k for k, _n in x['value']] if x['kind'] == 'fids' else x['value'])
                for x in shown}
        assert schema.apply('REGN', fields, back, lambda k: int(k, 16) if k else 0, lambda t: t.encode() + b'\0') == fields
    finally:
        for p in g2.plugins:
            p.close()
        server.GD, server.ED = g, edits.Edits()


def test_preview_info():
    """What the Object Window's preview draws: a static's model, a person's parts (actor), nothing for a keyword."""
    import edits
    import server
    import views
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    rock = next(f for f in g.forms if g.forms[f][1].tag == 'STAT' and g.edid(f) == 'RockPileL01')
    p = views.preview(g.key(rock))
    assert p['model'].lower().endswith('.nif') and not p['actor']
    assert views.preview('Skyrim.esm:0A2C8E')['actor']                 # (Lydia)
    kw = next(f for f in g.forms if g.forms[f][1].tag == 'KYWD')
    assert not views.preview(g.key(kw))['model']

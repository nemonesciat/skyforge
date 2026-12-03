"""Changes over time (changeserve.py): a place that changes in stages, the game's way. Made, edited, read back
from the edits and, after Save into a temp folder (never Data), from the plugin. Imported by tests/run.py."""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def test_change_over_time():
    """Three placed things in an interior: a barrel gone at stage 1, a crate there from stage 1, another from stage 2
    until 3. Markers: one a span, persistent, initially disabled unless stage 0 is in it; each thing's enable parent
    its span's marker. The quest: start-game, SkyforgeStages1 with the spans and cues as data. Saved: the plugin
    holds the markers, the things' XESP, the quest and its script beside it; the change reads back from the plugin
    alone. Undo takes it all back; a thing the game already switches is refused."""
    import changeserve
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import vmad
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = next(c for c in sorted(g.interiors) if g.edid(c) == 'WhiterunBanneredMare')
    free = [r for r in g.refs(cell) if r['type'] == 'REFR' and r['base'] in g.forms and not r['persistent']
            and 'XESP' not in g.fields(r['ref'])]
    a, b, c = (g.key(r['ref']) for r in free[:3])
    switched = next((r for r in g.refs(cell) if 'XESP' in g.fields(r['ref'])), None)
    made = changeserve.change_new({'name': 'The inn rebuilt'})
    key = made['key']
    assert made['stages'] and made['things'] == []
    q = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'QUST' and g.edid(f) == 'MQ104'))
    stages = [{'name': 'Work begins', 'cue': 'quest', 'quest': q, 'stage': 160, 'away': True},
              {'name': 'Walls up', 'cue': 'days', 'days': 3, 'away': True},
              {'name': 'Done', 'cue': 'days', 'days': 5, 'away': False}]
    got = changeserve.change_set({'key': key, 'name': 'The inn rebuilt', 'stages': stages,
                                  'things': [{'key': a, 'from': 0, 'until': 1}, {'key': b, 'from': 1, 'until': -1},
                                             {'key': c, 'from': 2, 'until': 3}]})
    assert got['problems'] == [], got['problems']
    spans = {t['key']: (t['from'], t['until']) for t in got['things']}
    assert spans == {a: (0, 1), b: (1, -1), c: (2, 3)}, spans
    props = changeserve._script(key)
    markers = [m[0] for m in props['Markers']]
    assert len(markers) == 3 and all(m.startswith('+') for m in markers)
    on = {(f, u): not server.ED.get(m)['props']['disabled'] for m, f, u in zip(markers, props['From'], props['Until'])}
    assert on == {(0, 1): True, (1, -1): False, (2, 3): False}, on
    assert props['Kinds'] == [1, 2, 2] and props['QuestStages'][0] == 160 and props['Away'] == [True, True, False]
    # (a thing the game already switches on and off is refused, with its parent named)
    if switched:
        try:
            changeserve.change_set({'key': key, 'name': 'x', 'stages': stages,
                                    'things': [{'key': g.key(switched['ref']), 'from': 1, 'until': -1}]})
            raise AssertionError('a thing with the game\'s enable parent was taken')
        except ValueError as e:
            assert 'enable parent' in str(e)
    # (a span changed: its old marker goes, a new one comes; Undo puts it back)
    n = len(server.ED.undo)
    changeserve.change_set({'key': key, 'name': 'The inn rebuilt', 'stages': stages,
                            'things': [{'key': a, 'from': 0, 'until': 1}, {'key': b, 'from': 1, 'until': -1},
                                       {'key': c, 'from': 1, 'until': -1}]})
    assert len(server.ED.undo) == n + 1
    assert len(changeserve._spans(changeserve._script(key))) == 2
    server.ED.do_undo()
    assert {t['key']: (t['from'], t['until']) for t in changeserve.change_of(key)['things']} == spans
    # (Save, into a temp folder)
    w = espwrite.Writer(g, server.ED, 'ChangeTest.esp', out)
    w.build()
    done = w.finish()
    assert 'SkyforgeStages1' in done['flow_scripts'], done
    assert os.path.isfile(os.path.join(out, 'Scripts', 'SkyforgeStages1.pex'))
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'ChangeTest.esp')])
    ai = g2.names.index('changetest.esp')
    qf = next(f for f, (i, rec) in g2.forms.items() if i == ai and rec.tag == 'QUST')
    assert g2.fields(qf)['DNAM'][0] & 1, 'starts with the game'
    v = vmad.decode(g2.fields(qf)['VMAD'], lambda x: g2.key(g2.to_global(ai, x)) if x else '', g2.edid, 'QUST')
    p2 = {p['name']: p['value'] for p in v['scripts'][0]['props']}
    mk = [g2.from_key(m[0]) for m in p2['Markers']]
    for m, f, u in zip(mk, p2['From'], p2['Until']):
        assert g2.forms[m][0] == ai and g2.forms[m][1].flags & 0x400, 'marker made and persistent'
        assert bool(g2.forms[m][1].flags & 0x800) == (f != 0), 'initially disabled unless stage 0 is in its span'
    for k, (f, u) in spans.items():
        x = g2.fields(g2.from_key(k))['XESP']
        i = mk.index(g2.to_global(ai, struct.unpack('<I', x[:4])[0]))
        assert (p2['From'][i], p2['Until'][i]) == (f, u)
    # (read back from the plugin alone)
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'ChangeTest.esp'
    back = changeserve.change_of(g2.key(qf))
    assert back['name'] == 'The inn rebuilt' and len(back['stages']) == 3
    assert {t['key']: (t['from'], t['until']) for t in back['things']} == spans
    assert [x['key'] for x in changeserve.change_list()['changes']] == [g2.key(qf)]


def test_change_near_and_use():
    """The player's own cues (the owner, 3 Dec 2026: "walk up, do something, and make it appear"): stage 1 when the
    player comes within 300 of a thing, stage 2 when they use another. The near thing and the used one are made
    persistent; the used one carries SkyforgeStagesUse1 pointing at the change's quest; the quest's Things and Radius
    hold them. Taken off the use cue, the thing loses the script. Saved: both scripts lie beside the plugin, and the
    used thing's VMAD reads back."""
    import changeserve
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import vmad
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = next(c for c in sorted(g.interiors) if g.edid(c) == 'WhiterunBanneredMare')
    free = [r for r in g.refs(cell) if r['type'] == 'REFR' and r['base'] in g.forms and not r['persistent']
            and 'XESP' not in g.fields(r['ref']) and 'VMAD' not in g.fields(r['ref'])]
    shown, near, used = (g.key(r['ref']) for r in free[:3])
    key = changeserve.change_new({'name': 'Walk up'})['key']
    stages = [{'cue': 'near', 'thing': [near, 'n'], 'radius': 300}, {'cue': 'use', 'thing': [used, 'u']}]
    got = changeserve.change_set({'key': key, 'name': 'Walk up', 'stages': stages,
                                  'things': [{'key': shown, 'from': 1, 'until': -1}]})
    assert got['problems'] == [], got['problems']
    props = changeserve._script(key)
    assert props['Kinds'] == [3, 4] and props['Radius'][0] == 300.0
    assert [t[0] for t in props['Things']] == [near, used]
    assert props['Away'] == [False, False], 'the player\'s own cues never wait for them to leave'
    assert server.ED.get(near)['props']['persistent'] and server.ED.get(used)['props']['persistent']
    sc = server.ED.get(used)['vmad']['scripts']
    assert [x['name'] for x in sc] == ['SkyforgeStagesUse1'] and sc[0]['props'][0]['value'][0] == key
    # (off the use cue: the script goes)
    changeserve.change_set({'key': key, 'name': 'Walk up', 'stages': [stages[0], {'cue': 'days', 'days': 1}],
                            'things': [{'key': shown, 'from': 1, 'until': -1}]})
    assert not server.ED.get(used)['vmad']['scripts']
    server.ED.do_undo()
    w = espwrite.Writer(g, server.ED, 'WalkUp.esp', out)
    w.build()
    done = w.finish()
    assert set(done['flow_scripts']) >= {'SkyforgeStages1', 'SkyforgeStagesUse1'}, done
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'WalkUp.esp')])
    ai = g2.names.index('walkup.esp')
    f = g2.from_key(used)
    assert g2.forms[f][0] == ai and g2.forms[f][1].flags & 0x400
    v = vmad.decode(g2.fields(f)['VMAD'], lambda x: g2.key(g2.to_global(ai, x)) if x else '', g2.edid, 'REFR')
    assert v['scripts'][0]['name'] == 'SkyforgeStagesUse1'
    # (a thing placed since the last Save as the cue, as a tester's lever: read back after Save with its saved key)
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    lever = server.place({'cell': g.key(cell), 'items': [{'base': server._ref_base(used)[0], 'p': [0, 0, 0, 0, 0, 0]}]})['keys'][0]
    key = changeserve.change_new({'name': 'Pull it'})['key']
    changeserve.change_set({'key': key, 'name': 'Pull it', 'stages': [{'cue': 'use', 'thing': [lever, 'Lever']}],
                            'things': [{'key': shown, 'from': 1, 'until': -1}]})
    espwrite.Writer(g, server.ED, 'PullIt.esp', out).write()
    g3 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'PullIt.esp')])
    server.GD, server.ED, server.ACTIVE = g3, edits.Edits(), 'PullIt.esp'
    q = changeserve.change_list()['changes'][0]['key']
    got = changeserve.change_get({'key': q})
    k = got['stages'][0]['thing'][0]
    assert not k.startswith('+') and k.lower().startswith('pullit.esp:'), got['stages']


def test_change_remove():
    """Remove (a tester's failed tries piled up in the list with no way out, 3 Dec 2026): an unsaved change goes
    whole; a saved one is emptied (no script, not started with the game) and leaves the list, its markers taken away
    and its things keeping no enable parent of it. One Undo each, and Undo brings it back."""
    import changeserve
    import edits
    import espwrite
    import gamedata
    import home
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    cell = next(c for c in sorted(g.interiors) if g.edid(c) == 'WhiterunBanneredMare')
    free = [r for r in g.refs(cell) if r['type'] == 'REFR' and r['base'] in g.forms and not r['persistent']
            and 'XESP' not in g.fields(r['ref']) and 'VMAD' not in g.fields(r['ref'])]
    a, near = g.key(free[0]['ref']), g.key(free[1]['ref'])
    key = changeserve.change_new({'name': 'Gone soon'})['key']
    changeserve.change_set({'key': key, 'name': 'Gone soon', 'stages': [{'cue': 'near', 'thing': [near, 'n'], 'radius': 300}],
                            'things': [{'key': a, 'from': 1, 'until': -1}]})
    n = len(server.ED.undo)
    changeserve.change_drop({'key': key})
    assert len(server.ED.undo) == n + 1 and changeserve.change_list()['changes'] == []
    assert not (server.ED.get(a) or {}).get('props', {}).get('parent')
    server.ED.do_undo()
    assert [c['key'] for c in changeserve.change_list()['changes']] == [key]
    espwrite.Writer(g, server.ED, 'GoneSoon.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'GoneSoon.esp')])
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'GoneSoon.esp'
    saved = changeserve.change_list()['changes'][0]['key']
    marker = changeserve.change_of(saved)['things'][0]
    changeserve.change_drop({'key': saved})
    assert changeserve.change_list()['changes'] == []
    q = server.ED.records['%' + saved]
    assert q['DNAM.flags'] == 0 and not q['VMAD']['scripts']
    assert not server.ED.get(a)['props'].get('parent')

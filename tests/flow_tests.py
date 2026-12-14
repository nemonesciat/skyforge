"""The quest flow (flowserve.py, flowscripts.py): a quest said as steps becomes the CK's records; Save writes them
and the helper scripts into a temp folder (never the game's Data). Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _by_edid(g, edid, tag):
    return next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid)


def _placed(g, tag, near_cell_edid=None):
    """A placed thing whose base is of this kind, not persistent, in an interior: something to pick up."""
    for c in sorted(g.interiors):
        if near_cell_edid and g.edid(c) != near_cell_edid:
            continue
        for r in g.refs(c):
            if r['base'] in g.forms and g.forms[r['base']][1].tag == tag and r['type'] == 'REFR' and not r['persistent']:
                return g.key(r['ref']), g.key(r['base'])
    raise AssertionError('no placed ' + tag)


def _server():
    import edits
    import home
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    return server, g, out


def test_flow_scripts_shipped():
    """Skyforge's two helper scripts are shipped compiled (app/data/scripts), with their sources; the quest one has a
    Fragment_<k> for every step the flow allows and the actions' properties."""
    import flowscripts
    got = flowscripts.shipped()
    assert set(got) == set(flowscripts.NAMES), got
    for name, (pex, psc) in got.items():
        b = open(pex, 'rb').read()
        assert b[:4] == b'\xfa\x57\xc0\xde', name           # (a Papyrus .pex)
        assert b[8:16] == bytes(8) and b'Skyforge\x00\x08Skyforge' in b[:80], 'no maker names, no time'
        import getpass
        import platform
        for who in (getpass.getuser(), platform.node()):
            assert who.encode('latin-1', 'replace') not in b, 'the PC\'s names in a shipped script'
        assert os.path.isfile(psc)
    src = flowscripts.quest_source()
    assert 'Function Fragment_%d()' % (flowscripts.STEPS - 1) in src
    for p in ('Steps', 'Kinds', 'Numbers', 'Things', 'Flow'):
        assert '%s Auto' % p in src.replace('Property ' + p, p), p
    assert open(got[flowscripts.QUEST][1], encoding='latin-1').read().replace('\r\n', '\n') == src


def test_flow_quest_made_and_saved():
    """A quest of three steps (talk to Ysolda; pick up a thing; give it to her, which ends it) made from the flow:
    one Undo; the quest starts with the game, a stage a step, the journal, objectives shown then done, a role on the
    thing with the game's own script that fires once the step before is done, a line said only by Ysolda while its
    step is next (and, for the give, only while the player has the thing) that sets the stage. Saved: the plugin
    reads back with all of it, the flow comes back from the plugin, and the two helper scripts lie in Scripts."""
    import espwrite
    import flowserve
    import gamedata
    import vmad
    server, g, out = _server()
    ysolda = g.key(_by_edid(g, 'Ysolda', 'NPC_'))
    thing, base = _placed(g, 'MISC')
    made = flowserve.flow_new({'title': 'The Lost Thing'})
    key = made['key']
    assert len(server.ED.undo) == 1
    flow = made['flow']
    flow['steps'] = [
        {'id': 1, 'stage': 10, 'when': {'kind': 'talk', 'who': ysolda, 'player': 'Need any help?',
                                         'says': 'I lost something by the river.'},
         'then': [{'kind': 'journal', 'text': 'Ysolda lost something.'}, {'kind': 'objective', 'text': 'Find it', 'target': thing}],
         'ends': ''},
        {'id': 2, 'stage': 20, 'when': {'kind': 'pickup', 'thing': thing},
         'then': [{'kind': 'objective', 'text': 'Bring it to Ysolda'}], 'ends': ''},
        {'id': 3, 'stage': 30, 'when': {'kind': 'give', 'who': ysolda, 'item': base, 'count': 1, 'player': 'I found it.',
                                         'says': 'Thank you!'},
         'then': [{'kind': 'gold', 'count': 100}, {'kind': 'journal', 'text': 'I gave it back.'}], 'ends': 'done'}]
    got = flowserve.flow_set({'key': key, 'flow': flow})
    assert got['problems'] == [], got['problems']
    assert len(server.ED.undo) == 2
    # (what it made, before Save)
    plain = {p['path']: p['value'] for p in server.record_plain(key)}
    assert [s['index'] for s in plain['INDX']] == [10, 20, 30]
    assert plain['INDX'][2]['logs'][0]['flags'] == flowserve.LOG_DONE
    assert [o['text'] for o in plain['QOBJ']] == ['Find it', 'Bring it to Ysolda']
    assert len(plain['ALST']) == 1 and plain['ALST'][0]['fill'] == 'forced'
    assert server.ED.get(thing)['props']['persistent'] is True, "the role's thing made persistent, as the CK does"
    infos = [k for k, e in server.ED.records.items() if e.get('_type') == 'INFO']
    assert len(infos) == 2, infos
    assert flowserve.flow_of(key)['title'] == 'The Lost Thing'
    # (a step taken out: its line goes too)
    fewer = dict(got['flow'], steps=got['flow']['steps'][1:])
    flowserve.flow_set({'key': key, 'flow': fewer})
    assert len([e for e in server.ED.records.values() if e.get('_type') == 'INFO']) == 1
    server.ED.do_undo()
    assert len([e for e in server.ED.records.values() if e.get('_type') == 'INFO']) == 2
    # (Save, into a temp folder)
    w = espwrite.Writer(g, server.ED, 'FlowTest.esp', out)
    w.build()
    done = w.finish()
    assert sorted(done['flow_scripts']) == ['SkyforgeFlowLine1', 'SkyforgeFlowQuest1'], done
    for n in done['flow_scripts']:
        assert os.path.isfile(os.path.join(out, 'Scripts', n + '.pex'))
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'FlowTest.esp')])
    ai = g2.names.index('flowtest.esp')
    q = next(f for f, (i, rec) in g2.forms.items() if i == ai and rec.tag == 'QUST')
    v = vmad.decode(g2.fields(q)['VMAD'], g2.key, g2.edid, 'QUST')
    sc = v['scripts'][0]
    assert sc['name'] == 'SkyforgeFlowQuest1'
    props = {p['name']: p['value'] for p in sc['props']}
    assert len(props['Steps']) == len(props['Kinds']) == len(props['Numbers']) == len(props['Things']) >= 4
    assert [f['stage'] for f in v['quest']['fragments']] == [10, 20, 30]
    al = v['quest']['aliases']
    assert al and al[0]['scripts'][0]['name'] == 'defaultsetStageAliasScript'
    ap = {p['name']: p['value'] for p in al[0]['scripts'][0]['props']}
    assert ap == {'stage': 20, 'prereqStageOPT': 10, 'TriggerType': 7}, ap
    import json
    assert json.loads(props['Flow'])['title'] == 'The Lost Thing'
    assert g2.fields(q)['DNAM'][0] & 1, 'starts with the game'
    import struct
    assert struct.unpack('<I', g2.fields(q)['ANAM'][:4])[0] >= len(al), 'the next alias ID covers the roles'
    # (the lines: in the quest, said by Ysolda only)
    own = [f for f, (i, rec) in g2.forms.items() if i == ai and rec.tag == 'INFO']
    assert len(own) == 2
    for f in own:
        iv = vmad.decode(g2.fields(f)['VMAD'], g2.key, g2.edid, 'INFO')
        assert iv['scripts'][0]['name'] == 'SkyforgeFlowLine1' and iv['info']['end']['function'] == 'Fragment_0', iv
    seq = os.path.join(out, 'SEQ', 'FlowTest.seq')
    assert os.path.isfile(seq) and os.path.getsize(seq) == 4, 'the start-game quest in SEQ'


def test_compiled_scripts_carry_no_names():
    """Every script Skyforge compiles loses the Windows user and computer names the CK's compiler writes into the
    .pex header (a published mod shares them with everyone): the header's text after the source name becomes
    'Skyforge'; the rest of the file is untouched; what isn't a .pex is left alone."""
    import struct
    import scripts

    def w(s):
        return struct.pack('>H', len(s)) + s
    head = bytes([0xFA, 0x57, 0xC0, 0xDE, 3, 2, 0, 1]) + struct.pack('>Q', 1234) + w(b'Mine.psc') + w(b'Jane Doe') + w(b'JANES-PC')
    body = bytes([0, 1]) + b'rest of the script'
    got = scripts.anonymous(head + body)
    assert b'Jane' not in got and b'JANES' not in got
    assert got.endswith(body) and b'Mine.psc' in got and got.count(b'Skyforge') == 2
    assert got[8:16] == struct.pack('>Q', 1234), 'the compile time kept'
    assert scripts.anonymous(head + body, when=0)[8:16] == bytes(8)
    assert scripts.anonymous(b'not a pex') == b'not a pex'
    import inspect
    assert 'anonymous(' in inspect.getsource(scripts.compile), 'every compile goes through it'


def test_flow_off_the_journal():
    """A quest kept off the journal (a tester, 3 Dec 2026: a person's own lines need a quest the player never sees):
    quest type None, no journal text and no objectives written, as the game's own dialogue quests; no step need end
    it. Its journal and objective rows stay in the flow, and ticking In the journal back brings them back."""
    import flowserve
    server, g, out = _server()
    ysolda = g.key(_by_edid(g, 'Ysolda', 'NPC_'))
    made = flowserve.flow_new({'title': 'Ysolda Chat'})
    key, flow = made['key'], made['flow']
    flow['journal'] = False
    flow['steps'] = [{'id': 1, 'stage': 10, 'when': {'kind': 'talk', 'who': ysolda, 'player': 'How is the market?',
                                                     'says': 'Busy as ever.'},
                      'then': [{'kind': 'journal', 'text': 'I talked to Ysolda.'}, {'kind': 'objective', 'text': 'Talk to her'}],
                      'ends': ''}]
    got = flowserve.flow_set({'key': key, 'flow': flow})
    assert got['problems'] == [], got['problems']
    plain = {p['path']: p['value'] for p in server.record_plain(key)}
    assert plain['DNAM.type'] == 0, plain['DNAM.type']
    assert not plain.get('QOBJ'), plain.get('QOBJ')
    assert all(not lg.get('text') for s in plain['INDX'] for lg in s['logs']), plain['INDX']
    assert [e for e in server.ED.records.values() if e.get('_type') == 'INFO'], 'the line is still made'
    assert flowserve.flow_of(key)['steps'][0]['then'][0]['kind'] == 'journal', 'the rows are kept'
    back = dict(got['flow'], journal=True, steps=[dict(got['flow']['steps'][0], ends='done')])
    flowserve.flow_set({'key': key, 'flow': back})
    plain = {p['path']: p['value'] for p in server.record_plain(key)}
    assert plain['DNAM.type'] == 8 and [o['text'] for o in plain['QOBJ']] == ['Talk to her']
    assert plain['INDX'][0]['logs'][0]['text'] == 'I talked to Ysolda.'


def test_flow_dialogue_tree():
    """A Talk step whose answer branches (the owner's yes, 3 Dec 2026): two choices, one with choices of its own.
    Each choice is a topic in the step's branch with one response; the first answer lists its choices (TCLT) and sets
    no stage; a leaf that moves the quest on carries SkyforgeFlowLine1, Back to the choices lists the parent's choices,
    Ends the talk has the Goodbye flag. A step with no choice moving it on is a problem. Saved: it all reads back."""
    import espwrite
    import flowserve
    import gamedata
    import struct
    import vmad
    server, g, out = _server()
    ysolda = g.key(_by_edid(g, 'Ysolda', 'NPC_'))
    made = flowserve.flow_new({'title': 'Ysolda Chat Tree'})
    key, flow = made['key'], made['flow']
    tree = [{'player': 'I\'ll find it.', 'says': 'Thank you.', 'end': 'next'},
            {'player': 'What\'s in it for me?', 'says': 'A hundred gold.', 'choices': [
                {'player': 'Deal.', 'says': 'Good.', 'end': 'next'},
                {'player': 'Not worth it.', 'says': 'Suit yourself.', 'end': 'stop'},
                {'player': 'Tell me more.', 'says': 'It was my mother\'s.', 'end': 'back'}]}]
    flow['steps'] = [{'id': 1, 'stage': 10, 'when': {'kind': 'talk', 'who': ysolda, 'player': 'Need any help?',
                                                     'says': 'I lost my ring.', 'choices': tree}, 'then': [], 'ends': 'done'}]
    got = flowserve.flow_set({'key': key, 'flow': flow})
    assert got['problems'] == [], got['problems']
    ids = [c['id'] for c in flowserve._walk(got['flow']['steps'][0]['when']['choices'])]
    assert len(set(ids)) == 5, ids
    infos = {k[1:]: e for k, e in server.ED.records.items() if e.get('_type') == 'INFO'}
    dials = {k[1:]: e for k, e in server.ED.records.items() if e.get('_type') == 'DIAL'}
    assert len(dials) == 6 and len(infos) == 6, (len(dials), len(infos))
    by_text = {e['TRDT'][0]['text']: e for e in infos.values()}
    topic_of = {e['FULL']: k for k, e in dials.items()}
    root = by_text['I lost my ring.']
    assert root['TCLT'] == [topic_of['I\'ll find it.'], topic_of['What\'s in it for me?']]
    assert not root['VMAD']['scripts'], 'the first answer sets no stage when it branches'
    assert by_text['Thank you.']['VMAD']['scripts'][0]['name'] == 'SkyforgeFlowLine1'
    assert by_text['Good.']['VMAD']['scripts'][0]['name'] == 'SkyforgeFlowLine1'
    assert by_text['Suit yourself.']['ENAM.flags'] == flowserve.GOODBYE
    assert by_text['It was my mother\'s.']['TCLT'] == [topic_of['Deal.'], topic_of['Not worth it.'], topic_of['Tell me more.']]
    assert all(e['BNAM'] == dials[topic_of['Need any help?']]['BNAM'] for e in dials.values()), 'one branch'
    # (no way on: a problem)
    bad = dict(got['flow'])
    bad['steps'] = [dict(bad['steps'][0], when=dict(bad['steps'][0]['when'], choices=[dict(tree[0], end='stop')]))]
    assert any('moves the quest on' in p['text'] for p in flowserve.problems(bad))
    # (a choice taken away: its records go)
    fewer = dict(got['flow'])
    fewer['steps'] = [dict(fewer['steps'][0], when=dict(fewer['steps'][0]['when'], choices=got['flow']['steps'][0]['when']['choices'][:1]))]
    flowserve.flow_set({'key': key, 'flow': fewer})
    assert len([e for e in server.ED.records.values() if e.get('_type') == 'INFO']) == 2
    server.ED.do_undo()
    # (Save, into a temp folder; read back)
    w = espwrite.Writer(g, server.ED, 'TreeTest.esp', out)
    w.build()
    w.finish()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'TreeTest.esp')])
    ai = g2.names.index('treetest.esp')
    own = [f for f, (i, rec) in g2.forms.items() if i == ai and rec.tag == 'INFO']
    assert len(own) == 6
    with_choices = [f for f in own if 'TCLT' in g2.fields(f)]
    assert len(with_choices) == 3, len(with_choices)
    bye = [f for f in own if struct.unpack('<H', g2.fields(f)['ENAM'][:2])[0] & 1]
    assert len(bye) == 1
    scripted = [f for f in own if 'VMAD' in g2.fields(f)]
    assert len(scripted) == 2, len(scripted)


def test_conditional_choices():
    """Conditional variable names survive a dialogue export alongside an item condition."""
    import scripts
    import flowserve
    import scriptserve
    import espwrite
    import gamedata
    import struct
    import tes4
    from unittest.mock import patch
    server, g, out = _server()
    source = """Scriptname Sample extends Quest Conditional
        Bool Property HasLetter = False Auto Conditional
        Bool Property HiddenFlag Auto Hidden Conditional
        Int Attempts Conditional
        Float Fraction = 1.0 Conditional
        Bool Property IgnoreMe Auto
        ; Bool Comment Conditional
        ;/ Bool Blocked Conditional /;
    """
    assert not scripts.condition_variables('Scriptname Other extends Quest\nBool HiddenFlag Conditional')
    quest = g.key(_by_edid(g, 'TG01', 'QUST'))
    with patch.object(scriptserve, 'vmad_get', return_value={'vmad': {'scripts': [{'name': 'Sample'}]}}), \
            patch.object(scripts, 'read', return_value={'text': source}):
        choices = scriptserve.quest_variables(quest)['variables']
    assert [v['vm'] for v in choices] == ['::HasLetter_var', '::HiddenFlag_var', 'Attempts', 'Fraction'], choices
    made = flowserve.flow_new({'title': 'Conditional dialogue test'})
    made['flow']['steps'][0]['ends'] = 'done'
    choice = dict(player='Done.', says='Thanks.', end='next', requiresItem=[flowserve.GOLD, 'Gold'],
                  requiresFlag=dict(quest=[quest, 'TG01'], name='pTG01BersiPaid', vm='::pTG01BersiPaid_var', value=False))
    who = g.key(_by_edid(g, 'Ysolda', 'NPC_'))
    made['flow']['steps'][0]['when'] = dict(kind='talk', who=who, player='News?', says='Well?', choices=[
        choice, dict(player='Later.', says='Goodbye.', end='stop')])
    got = flowserve.flow_set({'key': made['key'], 'flow': made['flow']})
    assert not got['problems'], got['problems']
    writer = espwrite.Writer(g, server.ED, 'ConditionalTest.esp', out)
    writer.build()
    writer.finish()
    loaded = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'ConditionalTest.esp')])
    try:
        found = 0
        for fid, (i, rec) in loaded.forms.items():
            if i != len(loaded.plugins)-1 or rec.tag != 'INFO':
                continue
            fields = list(tes4.iter_subrecords(loaded.plugins[i].data(rec)))
            conditions = [b for t,b in fields if t == 'CTDA']
            if not any(t == 'CIS2' for t,b in fields):
                continue
            found += 1
            assert [struct.unpack_from('<H', b, 8)[0] for b in conditions] == [72, 47, 629]
            assert struct.unpack_from('<I', conditions[1], 20)[0] == 1
            assert struct.unpack_from('<f', conditions[2], 4)[0] == 0
            assert loaded.key(loaded.to_global(i, struct.unpack_from('<I', conditions[2], 12)[0])) == quest
            assert dict(fields)['CIS2'] == b'::pTG01BersiPaid_var\0'
        assert found == 1
    finally:
        for plugin in loaded.plugins:
            plugin.close()

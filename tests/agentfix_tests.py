"""Fixes for what a coding agent ran into making a whole mod (docs/agent-mod-findings.md, 4 Dec 2026): form fields sent
back as [key, name] pairs, short edit answers, the game's 'none' form ID kept on Save, flow keys written as Save
names them, a placed thing given for a base, the ground's height for an agent. Saves go into temp folders only.
Imported by tests/run.py."""
import json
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


def _server():
    import edits
    import home
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    return server, g, out


def _key(g, tag, edid):
    return g.key(next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid))


def test_agent_pairs_short_answers_and_names():
    """new_record / edit_record take form fields as get_record shows them ([key, name]) and store keys, so the record
    still reads; edit_record answers with the changed fields only; a name another record has comes with a note."""
    import mcpserver
    server, g, out = _server()
    agent = mcpserver.Agent(server, 'tester')
    faendal = _key(g, 'NPC_', 'Faendal')
    pack = _key(g, 'PACK', 'DefaultSandboxEditorLocation512')
    bow = _key(g, 'WEAP', 'HuntingBow')
    got = agent.call('new_record', {'from': faendal, 'edid': 'CMTestHunter', 'set': {
        'PKID': [[pack, 'DefaultSandboxEditorLocation512']], 'CNTO': [{'item': [bow, 'Hunting Bow'], 'count': 1}],
        'FULL': 'Lydia'}})
    key = got['key']
    e = server.ED.records['%' + key]
    assert e['PKID'] == [pack] and e['CNTO'][0]['item'] == bow, (e.get('PKID'), e.get('CNTO'))
    plain = {p['path']: p['value'] for p in server.record_plain(key)}      # (reads: it broke before)
    assert plain['PKID'][0][0] == pack
    assert 'Lydia' in got.get('note', '') and 'HousecarlWhiterun' in got['note']
    # edit_record: only what changed comes back
    ans = agent.call('edit_record', {'key': key, 'set': {'FULL': 'Hilde the Hunter'}})
    assert set(ans) <= {'key', 'changed', 'unsaved', 'note'} and ans['changed'] == {'FULL': 'Hilde the Hunter'}
    assert len(json.dumps(ans)) < 3000
    full = agent.call('edit_record', {'key': key, 'set': {'FULL': 'Hilde'}, 'full': True})
    assert 'plain' in full
    # a value no field takes is refused, nothing stored
    n = len(server.ED.undo)
    try:
        agent.call('edit_record', {'key': key, 'set': {'PKID': [{'nonsense': 1}]}})
        raise AssertionError('accepted')
    except (ValueError, KeyError, TypeError):
        pass
    assert len(server.ED.undo) == n


def test_save_keeps_none_form_ids():
    """A copied record keeps the game's 0xFFFFFFFF ('none': a note that teaches nothing) as it is; re-based it had
    become Skyrim.esm:FFFFFF, which check_plugin then reported as a missing form."""
    import espwrite
    import gamedata
    import tes4
    server, g, out = _server()
    k = _key(g, 'BOOK', 'CWFortGreenwallNoteFood01')
    f = g.from_key(k)
    i, rec = g.forms[f]
    raw = dict(tes4.iter_subrecords(g.plugins[i].data(rec)))['DATA']
    assert raw[4:8] == b'\xff\xff\xff\xff'
    server.ED.apply('rename', {'%' + k: {'FULL': 'A Note'}})
    espwrite.Writer(g, server.ED, 'NoneFid.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NoneFid.esp')])
    try:
        i, rec = g2.forms[g2.from_key(k)]
        assert i == len(g2.plugins) - 1
        assert dict(tes4.iter_subrecords(g2.plugins[i].data(rec)))['DATA'][4:8] == b'\xff\xff\xff\xff'
    finally:
        for p in g2.plugins:
            p.close()


def test_save_names_flow_keys():
    """Unsaved keys inside a script's text property (the quest flow's Flow JSON) are written as Save names them;
    one Save doesn't know stays as it was."""
    import edits
    import espwrite
    server, g, out = _server()
    w = espwrite.Writer(g, edits.Edits(), 'Flow.esp', out)
    w.new_records = {'+R000801': 0x05000801}
    w.made = {'+000805': 0x05000805}
    w.place_fid = {'+C000802': 0x05000802}
    text = json.dumps({'steps': [{'when': {'thing': ['+000805', 'Book'], 'who': ['+R000801', 'Hilde']},
                                  'at': '+C000802', 'gone': '+00080F'}]})
    ch = {'VMAD': {'scripts': [{'name': 'SkyforgeFlowQuest1', 'props': [{'name': 'Flow', 'type': 2, 'value': text}]}]}}
    got = w._keys_saved(ch)
    v = got['VMAD']['scripts'][0]['props'][0]['value']
    assert '"Flow.esp:000805"' in v and '"Flow.esp:000801"' in v and '"Flow.esp:000802"' in v and '"+00080F"' in v
    assert ch['VMAD']['scripts'][0]['props'][0]['value'] == text          # (the edits themselves untouched)


def test_place_a_reference_says_its_base():
    """Placing a placed thing's key (look_around's ref, not its base) is refused with the base to use."""
    server, g, out = _server()
    ref = next(f for f in g.ref_cell if g.forms.get(f) and g.forms[f][1].tag == 'REFR')
    cell = g.key(g.ref_cell[ref])
    try:
        server.place({'cell': cell, 'items': [{'base': g.key(ref), 'p': [0, 0, 0, 0, 0, 0], 's': 1}]})
        raise AssertionError('placed')
    except ValueError as e:
        assert 'placed thing' in str(e) and 'its base is' in str(e), e


def test_agent_ground_at():
    """ground_at reads the ground's height (and water) at points outside, and what stands near them."""
    import mcpserver
    server, g, out = _server()
    agent = mcpserver.Agent(server, 'tester')
    got = agent.call('ground_at', {'points': [[9250, -48700], [-200, 200]], 'world': 'Skyrim.esm:00003C',
                                   'things': True})
    a, b = got['points']
    assert isinstance(a['ground'], float) and a['cell'] == [2, -12]
    assert isinstance(b['ground'], float)
    assert all(r['d'] <= 400 for r in a['near'])


def test_agent_flatten_ground():
    """flatten_ground levels a disc outside as one Undo (the middle at the height asked, the rim blended), moves
    what stands on the ground there with it, and Undo puts the ground back."""
    import mcpserver
    server, g, out = _server()
    agent = mcpserver.Agent(server, 'tester')
    w = 'Skyrim.esm:00003C'
    before = agent.call('ground_at', {'points': [[9250, -48700], [9400, -48700]], 'world': w})['points']
    got = agent.call('flatten_ground', {'x': 9250, 'y': -48700, 'r': 600, 'level': before[0]['ground'] + 120,
                                        'world': w})
    assert got['cells'] >= 1 and len(server.ED.undo) == 1
    after = agent.call('ground_at', {'points': [[9250, -48700], [9400, -48700]], 'world': w})['points']
    for p in after:
        assert abs(p['ground'] - (before[0]['ground'] + 120)) < 2, (before, after)
    server.ED.do_undo()
    back = agent.call('ground_at', {'points': [[9250, -48700]], 'world': w})['points']
    assert abs(back[0]['ground'] - before[0]['ground']) < 0.5


def test_agent_new_interior_says_its_water():
    """A new interior copies its look from a game cell, its water too (Black Marsh's Xi-Tsei Shrine, 11 Dec 2026, came
    out under water): new_interior says the height when the copy has water, and nothing when it hasn't."""
    import cellprops
    import mcpserver
    server, g, out = _server()
    agent = mcpserver.Agent(server, 'tester')
    wet = dry = None
    for c in g.interiors:
        p = cellprops.current(g, server.ED, g.key(c))
        if p.get('has_water') and p.get('water') is not None and -5000 < p['water'] < 5000:
            wet = wet or g.key(c)
        elif not p.get('has_water'):
            dry = dry or g.key(c)
        if wet and dry:
            break
    got = agent.call('new_interior', {'name': 'Wet Test', 'style': wet})
    assert isinstance(got.get('water'), float) and 'has_water' in got['water_note'], got
    got = agent.call('new_interior', {'name': 'Dry Test', 'style': dry})
    assert 'water' not in got, got

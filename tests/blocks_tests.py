"""Blocks (blocks.py, blockserve.py): scripts made of blocks, the three layers (a link, the game's own script,
Skyforge's blocks), the Papyrus engine compiled for real, and Save writing it all into a temp folder (never the game's
Data). Imported by tests/run.py."""
import os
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
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    server.ACTIVE = None
    return server, g, out


def _by_edid(g, edid, tag):
    return next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid)


def _every_block():
    """One stack using every check and every action (fields filled with something of the right kind)."""
    import blocks

    def fill(fields):
        d = {}
        for name, kind in fields:
            d[name] = {'t': 'who'} if kind in ('thing', 'actor') else 'Skyrim.esm:00000F' if kind.startswith('form:') \
                else '<' if kind == 'cmp' else 'x' if kind == 'text' else True if kind == 'bool' else 2
        return d
    checks = [dict(fill(c[2]), k=k, **({'not': True} if i % 2 else {})) for i, (k, c) in enumerate(blocks.CHECKS.items())]
    ops = [dict(fill(o[2]), op=k) for k, o in blocks.OPS.items()]
    return {'v': 1, 'events': [
        {'when': 'used', 'who': {'k': 'allies'}, 'often': {'k': 'times', 'n': 3, 'single': True, 'after': 'off'},
         'do': [{'op': 'if', 'checks': checks[:14], 'do': ops[:18], 'else': [
             {'op': 'if', 'any': True, 'checks': checks[14:], 'do': ops[18:]},
             {'op': 'menu', 'msg': 'Skyrim.esm:00000F', 'choices': [[{'op': 'gold', 'n': -5}], [], [{'op': 'note', 'text': 'b'}]]}]}]},
        {'when': 'hit', 'who': {'k': 'faction', 'x': 'Skyrim.esm:00000F'}, 'do': [{'op': 'gold', 'n': 5}]},
        {'when': 'timer', 'secs': 2, 'who': {'k': 'anyone'}, 'do': [{'op': 'toggle', 'thing': {'t': 'linked', 'kw': 'Skyrim.esm:00000F'}}]}]}


def test_blocks_scripts_shipped():
    """The four shipped block scripts (a thing, a person, a quest alias, a magic effect) are compiled, carry no maker's
    names, and their sources are exactly what blocks.py makes (so a rebuild can't drift from what's shipped)."""
    import blocks
    import flowscripts
    got = blocks.shipped()
    assert set(got) == set(blocks.SHIPPED) and tuple(blocks.SHIPPED) == flowscripts.BLOCKS, got
    for host, h in blocks.HOSTS.items():
        pex, psc = got[h['script']]
        b = open(pex, 'rb').read()
        assert b[:4] == b'\xfa\x57\xc0\xde' and b[8:16] == bytes(8), h['script']
        assert open(psc, encoding='latin-1').read().replace('\r\n', '\n') == blocks.interp_source(host), h['script']


def test_blocks_rows():
    """A stack laid out as rows for the shipped scripts: every jump goes forward (a run always ends), an If's false
    jump lands on its Else, a message box's choices each test the answer, each stack ends with a stop row."""
    import blocks
    st = {'events': [{'when': 'used', 'who': {'k': 'player'}, 'do': [
        {'op': 'if', 'checks': [{'k': 'stagedone', 'quest': 'Q', 'stage': 10}], 'do': [{'op': 'note', 'text': 'a'}],
         'else': [{'op': 'note', 'text': 'b'}]},
        {'op': 'menu', 'msg': 'M', 'choices': [[{'op': 'note', 'text': 'c'}], [{'op': 'note', 'text': 'd'}]]}]}]}
    rows, evs = blocks.rows_of(st)
    ops = [r['Op'] for r in rows]
    assert ops == [blocks.OP_IF, 27, blocks.OP_JUMP, 27, blocks.OP_MENU, blocks.OP_IF, 27, blocks.OP_IF, 27, 0], ops
    assert rows[0]['J'] == 3 and rows[2]['J'] == 4, 'false -> Else; the end of the do part jumps over the Else'
    assert rows[5]['A'] == 29 and rows[5]['B'] == 0 and rows[7]['B'] == 1 and rows[5]['J'] == 7
    for i, r in enumerate(rows):
        assert r['J'] == -1 or r['J'] > i, (i, r)
    assert evs[0]['EvStart'] == 0 and evs[0]['EvWho'] == blocks.WHO['player']
    v = blocks.vmad_script(_every_block())
    props = {p['name']: p['value'] for p in v['props']}
    n = len(props['Ops'])
    assert n <= blocks.MAX_ROWS and all(len(props[a]) == n for a, _t in blocks.ROW_ARRAYS)
    assert blocks.load(props['Blocks']) == _every_block()


def test_blocks_papyrus_compiles():
    """The Papyrus engine's script for a stack using every check and every action compiles with the CK's compiler,
    on each kind of thing (compiled in a temp folder; nothing written into Data)."""
    import blocks
    g = _game()
    for host in blocks.HOSTS:
        st = _every_block()
        if host == 'effect':
            st['events'][0]['when'] = 'effectstart'
        text, props = blocks.papyrus(st, host, 'SF_Test_%s' % host, g.edid if False else (lambda k: 'Gold001'))
        errs = blocks.compile_check(text, 'SF_Test_%s' % host, g.data_dir)
        assert errs == [], (host, errs[:5])
        assert 'SkyforgeBlocks' in text and props


def test_blocks_problems_and_advice():
    """Problems say what's missing in plain words; advice says where the game does it without a script (the owner,
    7 Dec 2026: a lock that names a key opens with no script)."""
    import blocks
    st = {'events': [{'when': 'used', 'who': {'k': 'player'}, 'do': [
        {'op': 'if', 'checks': [{'k': 'items', 'who': {'t': 'player'}, 'item': 'Skyrim.esm:00000F', 'cmp': '>=', 'n': 1}],
         'do': [{'op': 'unlock', 'thing': {'t': 'self'}}]}]}]}
    got = blocks.problems(st)
    assert [p for p in got if p.get('advice') and 'Lock' in p['text']], got
    bad = {'events': [{'when': 'read', 'who': {'k': 'player'}, 'do': [{'op': 'stage'}, {'op': 'note'}]}]}
    texts = [p['text'] for p in blocks.problems(bad, 'actor')]
    assert any('doesn' in t for t in texts) and any('quest' in t for t in texts) and any('message' in t for t in texts), texts
    assert blocks.problems({'events': []}) and not [p for p in blocks.problems(_every_block()) if not p.get('advice')]


def _lever_and_gate(g):
    """A placed NorLever01 and the gate it works through an Activate Parent, in the same cell (the game's own pair)."""
    import struct
    lever = _by_edid(g, 'NorLever01', 'ACTI')
    for cell in sorted(g.interiors):
        refs = g.refs(cell)
        levers = {r['ref'] for r in refs if r['base'] == lever}
        if not levers:
            continue
        for r in refs:
            f = g.fields(r['ref'])
            if 'XAPR' in f:
                parent = struct.unpack_from('<I', f['XAPR'], 0)[0]
                if parent in levers:
                    return g.key(parent), g.key(r['ref'])
    raise AssertionError('no lever with a gate')


def test_blocks_layers():
    """The three layers on the game's own things, each one Undo:
    1. the game's lever reads back as "when used by anyone: use the gate" (its Activate Parent), no script;
    2. adding a message makes it Skyforge's blocks: the gate's link to the lever goes, the lever gets SkyforgeBlocksRef1
       carrying the stack; Undo brings the link back;
    3. "when the player walks in: if stage 10 is done, stage 20" on a trigger box is written as the game's own
       defaultSetStageTrigSCRIPT with every property set, and reads back as the same blocks."""
    import blockserve
    server, g, out = _server()
    lever, gate = _lever_and_gate(g)
    got = blockserve.blocks_get({'key': lever})
    assert got['host'] == 'ref' and got['layer'] == 'link', got
    own = [s['name'] for s in server.vmad_get(lever)['vmad']['scripts']]      # (the lever's own, kept throughout)
    st = got['stack']
    assert st['events'][0]['when'] == 'used' and [b['thing']['k'] for b in st['events'][0]['do']] == [gate]
    # (2: no longer only a link)
    st2 = {'v': 1, 'events': [dict(st['events'][0], do=st['events'][0]['do'] + [{'op': 'note', 'text': 'Clank.'}])]}
    got2 = blockserve.blocks_set({'key': lever, 'stack': st2, 'engine': 'skyforge'})
    assert got2['layer'] == 'blocks' and got2['stack']['events'][0]['do'][-1]['text'] == 'Clank.', got2['layer']
    assert len(server.ED.undo) == 1
    assert not any(x.get('ref') == lever for x in (blockserve._activate_of(gate) or {}).get('refs') or []), 'link gone'
    assert [s['name'] for s in server.vmad_get(lever)['vmad']['scripts']] == own + ['SkyforgeBlocksRef1']
    server.ED.do_undo()
    assert blockserve.blocks_get({'key': lever})['layer'] == 'link'
    # (back to a plain link, by blocks: the script goes, the link stays)
    blockserve.blocks_set({'key': lever, 'stack': st2, 'engine': 'skyforge'})
    back = blockserve.blocks_set({'key': lever, 'stack': st, 'engine': 'skyforge'})
    assert back['layer'] == 'link' and [s['name'] for s in server.vmad_get(lever)['vmad']['scripts']] == own
    # (3: the game's own script)
    trig_base = _by_edid(g, 'defaultSetStageTRIG', 'ACTI')
    trig = next(g.key(r['ref']) for c in sorted(g.interiors) for r in g.refs(c) if r['base'] == trig_base)
    q = g.key(_by_edid(g, 'MQ101', 'QUST'))
    want = {'v': 1, 'events': [{'when': 'walkin', 'who': {'k': 'player'}, 'often': {'k': 'once', 'after': 'off'},
                                'do': [{'op': 'if', 'checks': [{'k': 'stagedone', 'quest': q, 'stage': 10}],
                                        'do': [{'op': 'stage', 'quest': q, 'stage': 20}]}]}]}
    got3 = blockserve.blocks_set({'key': trig, 'stack': want, 'engine': 'skyforge'})
    assert got3['layer'] == 'game' and got3['game_script'] == 'defaultSetStageTrigSCRIPT', got3
    sc = [s for s in server.vmad_get(trig)['vmad']['scripts'] if s['name'] == 'defaultSetStageTrigSCRIPT'][0]
    props = {p['name']: p['value'] for p in sc['props']}
    assert props['myQuest'][0] == q and props['stage'] == 20 and props['prereqStageOPT'] == 10
    assert props['doOnce'] is True and props['disableWhenDone'] is True
    assert got3['stack']['events'][0]['do'] == want['events'][0]['do']


def test_blocks_saved_and_read_back():
    """Skyforge's blocks on a placed lever, Saved into a temp folder: the plugin holds SkyforgeBlocksRef1 with the rows
    and the stack, the script's .pex lies in Scripts beside it, and the blocks read back from the saved plugin exactly
    as built."""
    import blockserve
    import edits
    import espwrite
    import gamedata
    import vmad
    server, g, out = _server()
    lever, gate = _lever_and_gate(g)
    msg = g.key(next(f for f in sorted(g.forms) if g.forms[f][1].tag == 'MESG'))
    st = {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'player'}, 'often': {'k': 'once'}, 'do': [
        {'op': 'use', 'thing': {'t': 'ref', 'k': gate}},
        {'op': 'menu', 'msg': msg, 'choices': [[{'op': 'gold', 'n': 50}], []]}]}]}
    got = blockserve.blocks_set({'key': lever, 'stack': st, 'engine': 'skyforge'})
    assert got['layer'] == 'blocks', got['problems']
    w = espwrite.Writer(g, server.ED, 'BlocksTest.esp', out)
    w.build()
    done = w.finish()
    assert 'SkyforgeBlocksRef1' in done['flow_scripts'], done['flow_scripts']
    assert os.path.isfile(os.path.join(out, 'Scripts', 'SkyforgeBlocksRef1.pex'))
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'BlocksTest.esp')])
    v = vmad.decode(g2.fields(g2.from_key(lever))['VMAD'], g2.key, g2.edid)
    assert 'SkyforgeBlocksRef1' in [s['name'] for s in v['scripts']], [s['name'] for s in v['scripts']]
    server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'BlocksTest.esp'
    back = blockserve.blocks_get({'key': lever})
    assert back['layer'] == 'blocks' and back['stack'] == st, back['stack']
    assert any(t['key'] == lever for t in blockserve.blocks_list()['things'])


def test_blocks_on_a_quest_alias():
    """A quest alias's death sets a stage: written on the alias as the game's defaultSetStageOnDeathRefAlias (the
    quest's own fragments and other aliases untouched), and read back as the same blocks."""
    import blockserve
    server, g, out = _server()
    import vmad
    qf = _by_edid(g, 'MQ101', 'QUST')
    q = g.key(qf)
    before = vmad.decode(g.fields(qf)['VMAD'], g.key, g.edid, 'QUST')
    aid = 0
    st = {'v': 1, 'events': [{'when': 'death', 'who': {'k': 'anyone'}, 'often': {'k': 'once'},
                              'do': [{'op': 'stage', 'quest': q, 'stage': 900}]}]}
    got = blockserve.blocks_set({'key': '%s#%d' % (q, aid), 'stack': st})
    assert got['host'] == 'alias' and got['layer'] == 'game' and got['game_script'] == 'defaultSetStageOnDeathRefAlias', got
    shape, _e, _l = server._quest_shape(q)
    assert shape['quest']['fragments'] == before['quest']['fragments']
    assert len(shape['quest']['aliases']) in (len(before['quest']['aliases']), len(before['quest']['aliases']) + 1)
    assert got['stack']['events'][0]['do'] == st['events'][0]['do']
    assert '%s#%d' % (q, aid) in [t['key'] for t in blockserve.blocks_list()['things']], 'listed in Gameplay › Blocks'


def test_blocks_reusable():
    """Make reusable (the owner's choice, 7 Dec 2026): a stack's placed things become blanks this thing fills; put on a
    second thing it starts with the same fills, which it can change; changing the shared blocks on one rewrites the
    other in the same Undo, each keeping its own fills; the Papyrus engine's text has the blanks as properties."""
    import blocks
    import blockserve
    server, g, out = _server()
    lever, gate = _lever_and_gate(g)
    cell = g.ref_cell[g.from_key(lever)]
    other = next(g.key(r['ref']) for r in g.refs(cell) if g.key(r['ref']) not in (lever, gate) and r['type'] == 'REFR'
                 and g.forms.get(r['base'], (0, None))[1] is not None and g.forms[r['base']][1].tag == 'ACTI')
    st = {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'player'}, 'do': [
        {'op': 'toggle', 'thing': {'t': 'ref', 'k': gate}}, {'op': 'note', 'text': 'One.'}]}]}
    blockserve.blocks_set({'key': lever, 'stack': st})
    got = blockserve.reusable_make({'key': lever, 'name': 'GateSwitch'})
    r = got['stack']['reusable']
    assert r['name'] == 'GateSwitch' and len(r['blanks']) == 1 and got['stack']['fills'][r['blanks'][0]['id']]['k'] == gate
    assert got['stack']['events'][0]['do'][0]['thing'] == {'blank': r['blanks'][0]['id']}
    assert [x['name'] for x in blockserve.reusables()['reusables']] == ['GateSwitch']
    got2 = blockserve.reusable_attach({'key': other, 'name': 'GateSwitch'})
    assert got2['stack']['fills'] == got['stack']['fills']
    # (the second thing's own fill)
    mine = dict(got2['stack'], fills={r['blanks'][0]['id']: {'t': 'ref', 'k': other}})
    blockserve.blocks_set({'key': other, 'stack': mine})
    # (the shared blocks changed on the first: the second follows, its fill kept, one Undo)
    n = len(server.ED.undo)
    changed = dict(got['stack'], events=[dict(got['stack']['events'][0], do=got['stack']['events'][0]['do'][:1] +
                                               [{'op': 'note', 'text': 'Two.'}])])
    blockserve.blocks_set({'key': lever, 'stack': changed})
    assert len(server.ED.undo) == n + 1
    back = blockserve.blocks_get({'key': other})['stack']
    assert back['events'][0]['do'][1]['text'] == 'Two.' and back['fills'][r['blanks'][0]['id']]['k'] == other
    server.ED.do_undo()
    assert blockserve.blocks_get({'key': other})['stack']['events'][0]['do'][1]['text'] == 'One.'
    text, props = blocks.papyrus(changed, 'ref', 'SF_T_GateSwitch', lambda k: '')
    assert 'ObjectReference Property Gate' in text or 'ObjectReference Property Thing' in text, text[:400]
    v = blocks.papyrus_vmad(changed, 'ref', 'SF_T_GateSwitch', props)
    assert any(p['type'] == 1 and p['value'][0] == gate for p in v['props'])


def test_blocks_papyrus_engine():
    """Engine Papyrus: the stack is written as an ordinary script (SF_<plugin>_<editor ID>), compiled with the CK's
    compiler (here into temp folders), and put on the thing with its properties filled and the stack in
    SkyforgeBlocks; it reads back as the same blocks, engine Papyrus. A stack that can't compile changes nothing."""
    import shutil
    import zipfile
    import blockserve
    import hostos
    server, g, out = _server()
    src = os.path.join(out, 'src')
    with zipfile.ZipFile(hostos.ci_join(g.data_dir, 'Scripts.zip')) as z:
        for n in z.namelist():
            if n.lower().endswith(('.psc', '.flg')):
                z.extract(n, os.path.join(out, 'game'))
    game_src = next(os.path.join(r, '') for r, _d, fs in os.walk(os.path.join(out, 'game')) if 'TESV_Papyrus_Flags.flg' in fs)
    os.makedirs(src)
    blockserve.ELSEWHERE = {'folder': src, 'extra_imports': [game_src], 'out_dir': os.path.join(out, 'pex')}
    try:
        server.ACTIVE = 'BlocksTest.esp'
        lever, gate = _lever_and_gate(g)
        q = g.key(_by_edid(g, 'MQ101', 'QUST'))
        st = {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'player'}, 'often': {'k': 'once'}, 'do': [
            {'op': 'use', 'thing': {'t': 'ref', 'k': gate}}, {'op': 'stage', 'quest': q, 'stage': 10}]}]}
        got = blockserve.blocks_set({'key': lever, 'stack': st, 'engine': 'papyrus'})
        assert got['layer'] == 'blocks' and got['engine'] == 'papyrus', got
        name = [s for s in server.vmad_get(lever)['vmad']['scripts'] if s['name'].startswith('SF_BlocksTest_')][0]
        props = {p['name']: p['value'] for p in name['props']}
        assert props['MQ101'][0] == q and 'SkyforgeBlocks' in props, props
        assert os.path.isfile(os.path.join(out, 'pex', name['name'] + '.pex'))
        assert got['stack'] == st
        n = len(server.ED.undo)
        bad = {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'player'}, 'do': [{'op': 'stage', 'quest': '', 'stage': 1}]}]}
        got2 = blockserve.blocks_set({'key': lever, 'stack': bad, 'engine': 'papyrus'})
        assert got2['engine'] == 'skyforge' and got2['problems'], 'unfinished: kept as Skyforge blocks until whole'
        assert len(server.ED.undo) == n + 1
    finally:
        blockserve.ELSEWHERE = None
        shutil.rmtree(os.path.join(out, 'game'), ignore_errors=True)


def test_blocks_ready_to_share():
    """Get ready to share with blocks on a thing (Skyforge's script), a trigger box (the game's own script) and a quest
    alias (Skyforge's alias script): Skyforge's two scripts go in the zip; the game's own isn't called missing (every copy
    of the game has it)."""
    import zipfile
    import blockserve
    import espwrite
    import release
    server, g, out = _server()
    lever, gate = _lever_and_gate(g)
    blockserve.blocks_set({'key': lever, 'stack': {'v': 1, 'events': [{'when': 'used', 'who': {'k': 'player'},
                                                                       'do': [{'op': 'note', 'text': 'Hi.'}]}]}})
    trig_base = _by_edid(g, 'defaultSetStageTRIG', 'ACTI')
    trig = next(g.key(r['ref']) for c in sorted(g.interiors) for r in g.refs(c) if r['base'] == trig_base)
    q = g.key(_by_edid(g, 'MQ101', 'QUST'))
    got = blockserve.blocks_set({'key': trig, 'stack': {'v': 1, 'events': [{'when': 'walkin', 'who': {'k': 'player'},
                                 'often': {'k': 'once'}, 'do': [{'op': 'stage', 'quest': q, 'stage': 20}]}]}})
    assert got['layer'] == 'game'
    blockserve.blocks_set({'key': '%s#0' % q, 'stack': {'v': 1, 'events': [{'when': 'hit', 'who': {'k': 'player'},
                                                                           'do': [{'op': 'note', 'text': 'Ow.'}]}]}})
    w = espwrite.Writer(g, server.ED, 'BlocksShare.esp', out)
    w.build()
    w.finish()
    info = release.summary(out, 'BlocksShare.esp')
    assert {'SkyforgeBlocksRef1', 'SkyforgeBlocksAlias1', 'defaultSetStageTrigSCRIPT'} <= set(info['scripts']), info['scripts']
    packed = release.pack(out, 'BlocksShare.esp', out_dir=os.path.join(out, 'rel'), archive=False)
    names = zipfile.ZipFile(packed['zip']).namelist()
    assert 'Scripts/SkyforgeBlocksRef1.pex' in names and 'Scripts/SkyforgeBlocksAlias1.pex' in names, names
    assert packed['missing_scripts'] == [], packed['missing_scripts']


def test_scripts_without_source_and_blocks_on_a_response():
    """A tester (8 Dec 2026) opened a mod's dialogue response: its fragment script was only compiled, packed in the
    mod's archive, and Skyforge told him to unpack the game's sources; Blocks opened on it showed a lone grey line he
    read as a blank window. Now: a script with no source says where its compiled script is and what can be done, and
    Blocks on a response says where a response's script is written (the Papyrus card), and the Scripts card offers no
    Blocks button there."""
    import scriptserve
    import blockserve
    server, g, _out = _server()
    # (a game response script that's only compiled: TIF__ scripts are in the game's script archive)
    pex = next(n for a in g.archives() for n in a.files if n.startswith('scripts' + chr(92) + 'tif__') and n.endswith('.pex'))
    name = pex.split(chr(92))[-1][:-4]
    msg = scriptserve.no_source_why(name + 'NotAScript')
    assert 'no compiled script either' in msg, msg
    msg = scriptserve.no_source_why(name)
    assert 'only its compiled script' in msg and '.bsa' in msg and 'unpack' not in msg, msg
    # (Blocks on a response: refused with the way to its script; the Scripts card shows no Blocks button for it)
    info = next(f for f in g.forms if g.forms[f][1].tag == 'INFO')
    host, _how, why = blockserve._host(g.key(info))
    assert host is None and 'Papyrus card' in why, why
    v = server.vmad_get(g.key(info))
    assert v['blocks'] is False and 'Papyrus card' in v['why'], v


def test_script_sources_read_from_archives():
    """A tester (8 Dec 2026): Rigmor packs its script sources in its BSA (Source\\Scripts inside it) and Skyforge said
    the scripts had no source. Sources are now read from the load order's archives after the loose folders: shown,
    listed in the Scripts panel, and handed to the compiler as an import folder (written once into the cache)."""
    import bsa
    import bsawrite
    import home
    import scripts
    import scriptserve
    server, g, out = _server()
    sep = chr(92)
    arc = os.path.join(out, 'Packed.bsa')
    text = 'Scriptname SkyforgeArchTest01 extends Quest' + chr(10) + 'Int Property Count Auto' + chr(10)
    bsawrite.write(arc, {'source' + sep + 'scripts' + sep + 'SkyforgeArchTest01.psc': text.encode('cp1252'),
                         'scripts' + sep + 'source' + sep + 'SkyforgeArchTest02.psc': b'Scriptname SkyforgeArchTest02',
                         # (a mod's own folder: sources kept "in another folder" of its BSA)
                         'scripts' + sep + 'mymod' + sep + 'SkyforgeArchTest03.psc': b'Scriptname SkyforgeArchTest03',
                         # (one in both: the standard folder's copy wins)
                         'source' + sep + 'scripts' + sep + 'SkyforgeArchTest04.psc': b'Scriptname SkyforgeArchTest04 ; standard',
                         'zz' + sep + 'SkyforgeArchTest04.psc': b'Scriptname SkyforgeArchTest04 ; other'})
    a = bsa.Archive(arc)
    keep_arch, keep_home = g.archives, home.HOME
    try:
        g.archives = lambda: list(keep_arch()) + [a]
        scriptserve._ARCH.clear()
        home.HOME = out
        got = scripts.read('SkyforgeArchTest01')
        assert got['from'] == 'archive' and got['archive'] == 'Packed.bsa' and 'Int Property Count' in got['text'], got
        assert scripts.read('SkyforgeArchTest02')['from'] == 'archive'
        assert scripts.read('SkyforgeArchTest03')['from'] == 'archive'
        assert 'standard' in scripts.read('SkyforgeArchTest04')['text']
        assert [p['name'] for p in scripts.properties('SkyforgeArchTest01')] == ['Count']
        rows = {r['name'].lower(): r for r in scripts.listing('skyforgearchtest')['scripts']}
        assert rows['skyforgearchtest01']['from'] == 'archive' and rows['skyforgearchtest01']['mod'] == 'Packed.bsa', rows
        d = scripts.archived_folder()
        assert d and os.path.isfile(os.path.join(d, 'skyforgearchtest01.psc'))
        assert scripts.archived_folder() == d          # (written once for the same archives)
    finally:
        g.archives = keep_arch
        home.HOME = keep_home
        scriptserve._ARCH.clear()
        a.close()


def test_import_text_tables():
    """File > Import text (the Creation Kit's hidden Import, which CKPE shows): a table of names, dialogue lines, quest
    stage log entries or objectives read back by its column names (Skyforge's or the CK's), shown first (plan), then
    changed as one Undo; rows naming nothing loaded are counted, not guessed."""
    import textimport
    server, g, _out = _server()
    T, N = chr(9), chr(10)
    sword = _by_edid(g, 'IronSword', 'WEAP')
    table = 'Form ID' + T + 'Editor ID' + T + 'Type' + T + 'Name' + N + '%08X' % sword + T + 'IronSword' + T + 'WEAP' + T + 'Iron Blade' + N
    table += 'FFFFFF00' + T + 'NoSuchThing' + T + 'WEAP' + T + 'Nothing' + N
    p = textimport.plan(table)
    assert p['kind'] == 'names' and len(p['changes']) == 1 and p['changes'][0]['new'] == 'Iron Blade', p
    assert len(p['missing']) == 1
    r = textimport.apply(table)
    assert r['done'] == 1 and server.ED.summary()['undo'].startswith('Import names'), r
    assert next(x for x in server.record_plain(g.key(sword)) if x.get('path') == 'FULL')['value'] == 'Iron Blade'
    # (the CK's own column names for dialogue: FORMID, RESPONSE INDEX, RESPONSE TEXT)
    info = g.from_key('Skyrim.esm:01362F')
    t2 = 'FORMID' + T + 'RESPONSE INDEX' + T + 'RESPONSE TEXT' + N + '%08X' % info + T + '1' + T + 'You people are monsters, all of you.' + N
    p2 = textimport.plan(t2)
    assert p2['kind'] == 'dialogue' and p2['changes'][0]['what'] == 'line 1', p2
    textimport.apply(t2)
    rows = next(x for x in server.record_plain(g.key(info)) if x.get('path') == 'TRDT')['value']
    assert rows[0]['text'] == 'You people are monsters, all of you.' and len(rows) >= 2 and rows[1]['text'], rows
    # (a quest's objective and a stage's log entry, as Export text writes them)
    mq = _by_edid(g, 'MQ101', 'QUST')
    t3 = 'Form ID' + T + 'Quest' + T + 'Objective' + T + 'Text' + N + '%08X' % mq + T + 'MQ101' + T + '30' + T + 'Find the Keep' + N
    p3 = textimport.plan(t3)
    assert p3['kind'] == 'objectives' and p3['changes'][0]['new'] == 'Find the Keep', p3
    textimport.apply(t3)
    obs = next(x for x in server.record_plain(g.key(mq)) if x.get('path') == 'QOBJ')['value']
    assert next(o for o in obs if o['index'] == 30)['text'] == 'Find the Keep'
    stages = next(x for x in server.record_plain(g.key(mq)) if x.get('path') == 'INDX')['value']
    st = next(s for s in stages if any(l.get('text') for l in s.get('logs') or []))
    li = next(i for i, l in enumerate(st['logs']) if l.get('text'))
    t4 = 'Form ID' + T + 'Quest' + T + 'Stage' + T + 'Entry' + T + 'Log entry' + N + '%08X' % mq + T + 'MQ101' + T + str(st['index']) + T + str(li) + T + 'A new journal line.' + N
    p4 = textimport.plan(t4)
    assert p4['kind'] == 'stages' and len(p4['changes']) == 1, p4
    textimport.apply(t4)
    stages = next(x for x in server.record_plain(g.key(mq)) if x.get('path') == 'INDX')['value']
    assert next(s for s in stages if s['index'] == st['index'])['logs'][li]['text'] == 'A new journal line.'
    # (one Undo takes one import back)
    server.undo_redo('undo')
    stages = next(x for x in server.record_plain(g.key(mq)) if x.get('path') == 'INDX')['value']
    assert next(s for s in stages if s['index'] == st['index'])['logs'][li]['text'] != 'A new journal line.'

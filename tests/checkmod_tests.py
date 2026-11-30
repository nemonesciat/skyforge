"""Check my mod (checkmod.py) and the Overridden by badges: made-up broken plugins (written in temporary folders,
never into Data), the game's own masters checked as if they were a plugin, a new plugin's unsaved edits checked
the way Save would write them, and which later plugin changes a form after the active file."""
import os
import struct
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import gamedata     # noqa: E402
import tes4         # noqa: E402

_GD = []


def _game():
    if not _GD:
        _GD.append(gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm']))
    return _GD[0]


def _home(out):
    import home
    home.HOME = out
    home.BACKUPS = os.path.join(out, 'backups')


def _own_home(fn):
    """A test run with Skyforge's folder (cache, backups) in a temporary one, put back after: other tests' caches
    (the survey, condition functions) live in the real one."""
    import functools

    @functools.wraps(fn)
    def run():
        import home
        was = home.HOME, home.BACKUPS
        try:
            return fn()
        finally:
            home.HOME, home.BACKUPS = was
    return run


def _plugin(path, masters, records, light=False):
    """A plugin made from [(tag, form ID, [(field, bytes)])], each in its own top group: written only into path."""
    import fidmap
    import plugintree
    head = [('HEDR', struct.pack('<fiI', 1.7, len(records), 0x900))]
    head.append(('CNAM', b'Skyforge tests\0'))
    for m in masters:
        head += [('MAST', m.encode() + b'\0'), ('DATA', b'\0' * 8)]
    tree = plugintree.Plugin.empty(fidmap.encode(head), tes4.LIGHT if light else 0)
    for tag, fid, fields in records:
        tree.top(tag).kids.append(plugintree.Rec.new(tag, 0, fid, fidmap.encode(fields)))
    with open(path, 'wb') as fh:
        for chunk in tree.chunks():
            fh.write(chunk)
    return tes4.PluginFile(path)


def _z(s):
    return s.encode('cp1252') + b'\0'


def _by_title(got):
    return {f['title']: f for f in got['findings']}


def test_checkmod_compiled_scripts():
    """Property types come out of the compiled scripts (.pex), up their extends chain to the game's native ones."""
    import checkmod
    sc = checkmod.Scripts(_game())
    a = sc.get('Actor')
    assert a is not None and a.parent.lower() == 'objectreference', a and a.parent
    assert sc.prop_type('TimedAbilityScript', 'pAbilityToRemove') == ('spell', True)
    assert sc.prop_type('TimedAbilityScript', 'NotThere') == (None, True)
    assert sc.holds('Actor') == {'ACHR'} and 'REFR' in sc.holds('MineOreScript') and sc.holds('Form') is None
    assert sc.holds('Sound') == {'SOUN'}            # (Papyrus's Sound is a SOUN: measured over Skyrim.esm's scripts)
    assert sc.missing('NoSuchScriptAnywhere') and not sc.missing('Actor')


@_own_home
def test_checkmod_made_up_broken_plugin():
    """A made-up plugin with one of each problem: every one is found, graded, and each row opens its record."""
    import checkmod
    import vmad
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    _home(out)
    iron = next(f for f in g.forms if g.forms[f][1].tag == 'WEAP' and g.edid(f) == 'IronSword')
    plain = next(f for f in g.forms if g.forms[f][1].tag == 'NPC_' and len(g.fields(f).get('ACBS', b'')) >= 4
                 and not struct.unpack_from('<I', g.fields(f)['ACBS'])[0] & 0x20)
    misc = lambda edid, model: [('EDID', _z(edid)), ('OBND', bytes(12)), ('MODL', _z(model)), ('DATA', struct.pack('<If', 5, 1))]
    lvlo = lambda fid: ('LVLO', struct.pack('<HHIHH', 1, 0, fid, 1, 0))
    vm = vmad.encode({'version': 5, 'objfmt': 2, 'scripts': [
        {'name': 'TimedAbilityScript', 'status': 0, 'props': [
            {'name': 'pAbilityToRemove', 'type': 1, 'status': 1, 'value': [iron & 0xFFFFFF, '', -1, 0]},
            {'name': 'pHoursToWait', 'type': 3, 'status': 1, 'value': 4},
            {'name': 'pNotThere', 'type': 3, 'status': 1, 'value': 1}]},
        {'name': 'CMNoSuchScript', 'status': 0, 'props': []},
        {'name': 'MineOreScript', 'status': 0, 'props': [
            {'name': 'ResourceCountTotal', 'type': 3, 'status': 1, 'value': 3}]}]}, lambda k: k)
    vm_nowhere = vmad.encode({'version': 5, 'objfmt': 2, 'scripts': [
        {'name': 'TimedAbilityScript', 'status': 0, 'props': [
            {'name': 'pAbilityToRemove', 'type': 1, 'status': 1, 'value': [0xFFFFF1, '', -1, 0]}]}]}, lambda k: k)
    alias = lambda n, flags, fill: [('ALST', struct.pack('<I', n)), ('ALID', _z('Alias%d' % n)),
                                   ('FNAM', struct.pack('<I', flags)), fill, ('ALED', b'')]
    quest = [('EDID', _z('CMTestQuest')), ('DNAM', bytes(12)), ('ANAM', struct.pack('<I', 4))] + \
        alias(0, 0, ('ALUA', struct.pack('<I', plain & 0xFFFFFF))) + \
        alias(1, 0, ('ALFR', struct.pack('<I', iron & 0xFFFFFF))) + \
        alias(2, 0x2, ('ALFR', struct.pack('<I', iron & 0xFFFFFF))) + \
        alias(3, 0, ('ALUA', struct.pack('<I', 0x000007)))          # (the player: the engine's own, fine)
    own = 0x02000000
    # (a navmesh with two door triangles: one names a door that isn't there, one a door that isn't a load door)
    import navmesh
    static_door = next(f for f in g.forms if g.forms[f][1].tag == 'REFR' and f >> 24 == 0 and not g.fields(f).get('XTEL')
                       and g.forms[g.to_global(0, struct.unpack('<I', g.fields(f)['NAME'])[0])][1].tag == 'STAT')
    nvnm = navmesh.encode({'version': 12, 'magic': 0xA5E9A03C, 'world': 0, 'cell': 0, 'verts': [(0, 0, 0)] * 3,
                           'tris': [[0, 1, 2, -1, -1, -1, 0, 0]] * 2, 'links': [],
                           'doors': [[0, 0xE48B73F3, own | 0x8F0], [1, 0xE48B73F3, static_door & 0xFFFFFF]], 'cover': [],
                           'divisor': 0, 'grid_size': (0, 0), 'bounds': (0,) * 6, 'cells': []})
    p = _plugin(os.path.join(out, 'Broken.esp'), ['Skyrim.esm', 'Update.esm'], [
        ('MISC', own | 0x800, misc('CMLonelyThing', 'Clutter\\NoSuchMesh01.nif')),
        ('MISC', own | 0x801, misc('CMDup', 'Clutter\\Basket01.nif')),
        ('MISC', own | 0x802, misc('CMDup', 'Clutter\\Basket01.nif')),
        ('MISC', own | 0x803, misc('IronSword', 'Clutter\\Basket01.nif')),
        ('LVLI', own | 0x804, [('EDID', _z('CMList')), ('LVLD', b'\0'), ('LVLF', b'\1'), ('LLCT', b'\3'),
                               lvlo(own | 0x801), lvlo(own | 0x8FF), lvlo(0x00FFFFF0)]),
        ('ACTI', own | 0x805, [('EDID', _z('CMScripted')), ('VMAD', vm), ('OBND', bytes(12)), ('MODL', _z('Clutter\\Basket01.nif'))]),
        ('ACTI', own | 0x806, [('EDID', _z('CMScripted2')), ('VMAD', vm_nowhere), ('OBND', bytes(12))]),
        ('QUST', own | 0x807, quest),
        ('NAVM', own | 0x809, [('NVNM', nvnm)]),
        ('MISC', own | 0x808, [('EDID', _z('CMPastMasters')), ('OBND', bytes(12)), ('DATA', struct.pack('<If', 5, 1)),
                               ('KSIZ', struct.pack('<I', 1)), ('KWDA', struct.pack('<I', 0x05000123))]),
    ])
    try:
        got = checkmod.check_plugin(g, p, 'Broken.esp')
    finally:
        p.close()
    f = _by_title(got)
    lvl = lambda t: f[t]['level']
    texts = lambda t: ' / '.join(r['text'] for r in f[t]['rows'])
    assert lvl('Links to nothing') == 'fix' and f['Links to nothing']['count'] == 2, texts('Links to nothing')
    assert 'Broken.esp:0008FF' in texts('Links to nothing') and 'Skyrim.esm:FFFFF0' in texts('Links to nothing')
    assert lvl('Links past the masters') == 'fix' and '05000123' in texts('Links past the masters')
    assert lvl('Script properties of the wrong kind') == 'fix' and 'pAbilityToRemove' in texts('Script properties of the wrong kind')
    assert lvl('Script properties pointing nowhere') == 'fix' and 'Skyrim.esm:FFFFF1' in texts('Script properties pointing nowhere')
    assert lvl('Scripts that aren\'t there') == 'look' and 'CMNoSuchScript' in texts('Scripts that aren\'t there')
    assert f['Scripts that aren\'t there']['count'] == 1           # (TimedAbilityScript, MineOreScript are there)
    assert lvl('Properties the script hasn\'t got') == 'info' and 'pNotThere' in texts('Properties the script hasn\'t got')
    assert 'ResourceCountTotal' not in texts('Properties the script hasn\'t got')
    assert lvl('Editor IDs used twice') == 'fix' and f['Editor IDs used twice']['count'] == 2
    assert lvl('Editor IDs another plugin uses') == 'look' and 'IronSword is also Skyrim.esm' in texts('Editor IDs another plugin uses')
    q = texts('Quest aliases that can\'t fill')
    assert lvl('Quest aliases that can\'t fill') == 'fix' and f['Quest aliases that can\'t fill']['count'] == 2, q
    assert 'Alias0' in q and 'Unique' in q and 'Alias1' in q and 'Alias2' not in q and 'Alias3' not in q
    assert lvl('Meshes that aren\'t there') == 'fix' and 'NoSuchMesh01' in texts('Meshes that aren\'t there')
    assert 'triangle 0' in texts('Navmesh doors without a door') and 'Broken.esp:0008F0' in texts('Navmesh doors without a door')
    assert 'triangle 1' in texts('Navmesh doors at a door that leads nowhere')
    unused = {r['key'] for r in f['New things nothing uses']['rows']}
    assert 'Broken.esp:000800' in unused and 'Broken.esp:000801' not in unused   # (0x801 is in the list)
    assert all(r['go'] == {'kind': 'record', 'key': r['key']} for r in f['Links to nothing']['rows'])
    assert [x['level'] for x in got['findings']] == sorted((x['level'] for x in got['findings']),
                                                            key=['fix', 'look', 'info'].index)


@_own_home
def test_checkmod_light_limit():
    """A light plugin's own form IDs outside 0x800-0xFFF (header 1.70) are a Needs fixing; inside, a Good to know
    with how many of the 2,048 are used."""
    import checkmod
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    _home(out)
    rec = lambda fid, e: ('MISC', fid, [('EDID', _z(e)), ('OBND', bytes(12)), ('DATA', struct.pack('<If', 1, 1))])
    p = _plugin(os.path.join(out, 'Small.esl'), ['Skyrim.esm'], [rec(0x01000800, 'CMa'), rec(0x01001000, 'CMb')], light=True)
    try:
        f = _by_title(checkmod.check_plugin(g, p, 'Small.esl', files=False))
    finally:
        p.close()
    assert f['Too many records for a light plugin']['level'] == 'fix'
    assert [r['key'] for r in f['Too many records for a light plugin']['rows']] == ['Small.esl:001000']
    p = _plugin(os.path.join(out, 'Fits.esl'), ['Skyrim.esm'], [rec(0x01000800, 'CMa')], light=True)
    try:
        f = _by_title(checkmod.check_plugin(g, p, 'Fits.esl', files=False))
    finally:
        p.close()
    assert f['Light plugin']['level'] == 'info' and '1 of the 2,048' in f['Light plugin']['detail']


@_own_home
def test_checkmod_game_masters_nearly_clean():
    """The game's own masters checked as if they were a plugin (measured 29 Nov 2026 over all five; Update.esm and
    Hearthfires here, the quick ones): no dead links, script properties of the wrong kind, aliases that can't fill
    or missing scripts in Update.esm; in Hearthfires only the two meshes it really lacks (BYOHFarmRoofBeamsAll.nif
    and one other, named by house-part tokens)."""
    import checkmod
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    _home(out)
    got = checkmod.check_plugin(g, g.plugins[1], 'Update.esm', 1, files=False)
    fix = [f for f in got['findings'] if f['level'] == 'fix']
    assert not fix, [(f['title'], f['rows'][:2]) for f in fix]
    assert not any(f['kind'] == 'scripts' and f['level'] != 'info' for f in got['findings'])
    hf = tes4.PluginFile(os.path.join(g.data_dir, 'Hearthfires.esm'))
    try:
        got = checkmod.check_plugin(g, hf, 'Hearthfires.esm')
    finally:
        hf.close()
    fix = [f for f in got['findings'] if f['level'] == 'fix']
    assert [f['kind'] for f in fix] == ['files'], [(f['title'], f['rows'][:3]) for f in fix]
    assert len({r['text'] for r in fix[0]['rows']}) == 2 and 'BYOHFarmRoofBeamsAll' in fix[0]['rows'][0]['text']
    assert got['records'] > 18000


@_own_home
def test_checkmod_unsaved_new_plugin():
    """A new plugin's unsaved edits checked as Save would write them (nothing written into Data): a new item
    nothing uses is found under its page key '+R…', a door led one way to a game door is found under its own '+…'
    key with its new place to open, and the check leaves the edits as they were."""
    import edits
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    _home(out)
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.NEW_LIGHT = g, edits.Edits(), None, 'CheckModTest.esp', False
    by = lambda e: g.key(next(f for f in g.forms if g.edid(f) == e))
    sword = server.record_new({'from': by('IronSword')})['key']
    place = server.new_place({'name': 'Check Hall'})['key']
    door = server.place({'cell': place, 'items': [{'base': by('NorDoorSmLoad01'), 'p': [0, -200, 0, 0, 0, 0], 's': 1}]})['keys'][0]
    # (one way: to a game door that leads elsewhere)
    game_door = next(r for r in g.forms if g.forms[r][1].tag == 'REFR' and g.fields(r).get('XTEL'))
    server.ED.apply('Lead', {door: dict(server._ref_state(door), tel={'door': g.key(game_door), 'p': [0, 0, 0, 0, 0, 0]})})
    before = repr(server.ED.summary())
    got = server.checkmod.checkmod_get()
    assert repr(server.ED.summary()) == before and not got.get('saved')
    f = _by_title(got)
    assert [r['key'] for r in f['New things nothing uses']['rows']] == [sword], f['New things nothing uses']
    assert f['New things nothing uses']['rows'][0]['go'] == {'kind': 'record', 'key': sword}
    rows = f['Doors with no way back']['rows']
    assert len(rows) == 1 and rows[0]['key'] == door and rows[0]['go'] == {'kind': 'thing', 'key': door, 'cell': place}, rows
    assert not os.path.exists(os.path.join(g.data_dir, 'CheckModTest.esp'))
    assert not [x for x in os.listdir(os.path.join(out, 'cache')) if x.startswith('checkmod-')]   # (its copy gone)
    # (nothing loaded as active and nothing changed: nothing to check)
    server.ED, server.NEW_NAME = edits.Edits(), None
    assert server.checkmod.checkmod_get().get('nothing')


def test_overridden_by_later_plugin():
    """Overridden by: with Update.esm as the active file and Dawnguard after it, a form both change says Dawnguard
    wins (and that the active file has its own version); one only the active file has says nothing; with
    Dawnguard active (loaded last) nothing is overridden."""
    import server
    d = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm', 'Dawnguard.esm'])
    try:
        both = next(f for f, vs in d.versions.items() if [i for i, _r in vs][-2:] == [1, 2])
        mine = next(f for f, vs in d.versions.items() if vs[-1][0] == 1)
        server.GD, server.ACTIVE = d, 'Update.esm'
        got = server.checkmod.overridden_post({'keys': [d.key(both), d.key(mine), '+R000801', 'nonsense']})['overridden']
        assert set(got) == {d.key(both)} and got[d.key(both)]['by'] == 'Dawnguard.esm' and got[d.key(both)]['mine'], got
        server.ACTIVE = 'Dawnguard.esm'
        assert not server.checkmod.overridden([d.key(both)])
        server.ACTIVE = None
        assert not server.checkmod.overridden([d.key(both)])
    finally:
        server.ACTIVE = None
        for p in d.plugins:
            p.close()

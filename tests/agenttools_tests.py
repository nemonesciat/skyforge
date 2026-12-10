"""The tools for making a whole mod through a coding agent (agenttools.py through mcpserver.handle)."""
import io
import json
import os
import struct
import sys
import tempfile
import wave
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _png(w, h, rgba):
    rows = b''.join(b'\x01' + bytes(
        (rgba[(y * w + x) * 4 + c] - (rgba[(y * w + x - 1) * 4 + c] if x else 0)) & 255
        for x in range(w) for c in range(4)) for y in range(h))      # (filter 1, Sub, on every row)

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def _agent_setup():
    import edits
    import home
    import mcpserver
    import server
    import assets
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    assets.STAGE = os.path.join(out, 'imported')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'AgentMod.esp'
    r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                       'params': {'protocolVersion': '2025-06-18', 'clientInfo': {'name': 'tester'}}}, None)

    def call(tool, **a):
        res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                                        'params': {'name': tool, 'arguments': a}}, sid)['result']
        text = res['content'][0]['text']
        return res['isError'], (json.loads(text) if not res['isError'] else text)
    return server, g, out, call, sid


def test_agent_png_to_dds():
    """A colour PNG (filtered rows) reads back exactly; it becomes a compressed DDS the page's reader takes."""
    import agenttools
    import dds
    w, h = 8, 4
    px = b''.join(bytes(t) for t in [(x * 30, y * 60, 200, 255 if x < 6 else 128) for y in range(h) for x in range(w)])
    ww, hh, back = agenttools.png_rgba(_png(w, h, px))
    assert (ww, hh) == (w, h) and back == px
    d = agenttools.to_dds(_png(w, h, px), 'x.png')
    assert d[:4] == b'DDS ' and d[84:88] == b'DXT5', d[84:88]
    assert dds.info(d)


def test_agent_tools_make_a_mod():
    """Through the MCP handler: the tool list has the new tools; a quest flow made and changed; a character's line
    added, voiced from a .wav and listed; a game mesh copied with a picture of one's own (its texture path changed,
    every other byte the same) and its PNG made a texture; a placed thing's properties read and set; the routes listed
    with their documentation; Save refused through skyforge_api. Every change one Undo marked with the agent's name."""
    import agenttools
    import assets
    import mcpserver
    import nif
    server, g, out, call, sid = _agent_setup()
    names = {t['name'] for t in mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, sid)['result']['tools']}
    assert {'quest_flow', 'set_quest_flow', 'voice_line', 'import_model', 'skyforge_api', 'ask_user_to_save'} <= names
    # quest flow
    err, got = call('quest_flow', new_title='The Hollow Cairn')
    assert not err, got
    q = got['key']
    assert server.ED.undo[-1][0].startswith(mcpserver.MARK + 'tester: ')
    flow = got['flow']
    flow['steps'][0]['name'] = 'Ask the hunter'
    err, got = call('set_quest_flow', quest=q, flow=flow)
    assert not err and got['flow']['steps'][0]['name'] == 'Ask the hunter', got
    assert isinstance(got['problems'], list)
    # a character's line, voiced
    npc = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'NPC_' and g.edid(f).startswith('Lucan')))
    err, got = call('add_dialogue', npc=npc, player='Any news?', says='Only that the Golden Claw is still missing.')
    assert not err, got
    err, got = call('person_dialogue', npc=npc)
    mine = [ln for t in got['topics'] for ln in t['lines'] if ln.get('new')]
    assert mine and 'Golden Claw' in mine[0]['text'][0], [ln for t in got['topics'] for ln in t['lines'] if ln.get('new')]
    wav = os.path.join(out, 'line.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(b'\0\0' * 22050)
    err, got = call('voice_line', info=mine[0]['info'], file=wav)
    assert not err, got
    assert server.ED.undo[-1][0].startswith(mcpserver.MARK + 'tester: ')
    # a game mesh with a picture of one's own
    mesh = None
    for f, (i, rec) in g.forms.items():
        if rec.tag == 'MISC':
            m = (g.plugins[i].fields(rec).get('MODL') or b'').split(b'\0')[0].decode('cp1252')
            if not m:
                continue
            try:
                data = g.read_file('meshes\\' + m)
            except (FileNotFoundError, OSError, KeyError):
                continue
            if assets.textures_named(data):
                mesh = ('meshes\\' + m, data)
                break
    assert mesh
    old_tex = assets.textures_named(mesh[1])[0]
    png = os.path.join(out, 'MyPicture.png')
    with open(png, 'wb') as fh:
        fh.write(_png(4, 4, bytes([200, 30, 30, 255] * 16)))
    new, n = agenttools.retexture(mesh[1], {old_tex: 'textures\\AgentMod\\MyPicture.dds'})
    assert n >= 1 and 'textures\\AgentMod\\MyPicture.dds'.lower() in [t.lower() for t in assets.textures_named(new)]
    a, b = nif.Nif(mesh[1]), nif.Nif(new)
    assert a.types == b.types and all(a.data[a.offsets[k]:a.offsets[k] + a.sizes[k]] == b.data[b.offsets[k]:b.offsets[k] + b.sizes[k]]
                                      for k in range(len(a.types)) if a.types[k] != 'BSShaderTextureSet')
    err, got = call('import_model', game_model=mesh[0], retexture_map={old_tex: png}, name='RedThing')
    assert not err, got
    assert got['model'].lower().startswith('agentmod\\') and got['retextured'] >= 1
    assert assets.staged('textures\\agentmod\\mypicture.dds')[:4] == b'DDS '
    assert 'textures\\agentmod\\mypicture.dds' in server.ED.meta['$assets']
    # placed things' properties
    door = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'REFR')
    err, got = call('thing_properties', ref=door)
    assert not err and 'properties' in got, got
    # routes and refusals
    err, got = call('skyforge_api_routes', query='companion')
    assert not err and any(r['route'] == '/api/companion' for r in got['routes']), got
    err, got = call('skyforge_api_routes', route='/api/companion')
    assert not err and any(h['doc'] and 'follower' in h['doc'] for h in got['handlers']), got
    err, text = call('skyforge_api', route='/api/save', method='POST', body={})
    assert err and 'isn\'t for agents' in text
    err, text = call('skyforge_api', route='/api/play', method='POST', body={})
    assert err


def test_agents_may_generate_lod():
    """World > Generate LOD is open to agents (the owner, 4 Dec 2026): it writes only beside the plugin, never over a file
    Skyforge didn't make, and backs up its own first. Save and Play stay refused."""
    import agenttools
    assert not agenttools._denied('POST', '/api/lod/generate')
    assert not agenttools._denied('GET', '/api/lod/progress')
    assert agenttools._denied('POST', '/api/save') and agenttools._denied('POST', '/api/play')


def test_agent_activity_log():
    """Every call goes into the activity log in words: the agent's own sentence (tell_user), a step done with what it
    changed, a refusal with its reason; asked by version, only what's new comes back."""
    import mcpserver
    server, g, out, call, sid = _agent_setup()
    v0 = mcpserver.activity(0, 0)['log_v']
    call('tell_user', text='Starting with the quest.')
    call('quest_flow', new_title='Log Test')
    call('skyforge_api', route='/api/save', method='POST', body={})
    got = mcpserver.activity(0, v0)
    rows = {e['tool']: e for e in got['log']}
    assert rows['tell_user']['state'] == 'say' and rows['tell_user']['what'] == 'Starting with the quest.'
    assert rows['quest_flow']['state'] == 'done' and rows['quest_flow']['what'] == 'Log Test' and 'Log Test' in rows['quest_flow']['text']
    assert rows['skyforge_api']['state'] == 'failed' and "isn't for agents" in rows['skyforge_api']['text']
    assert mcpserver.activity(0, got['log_v'])['log'] == []


def test_agent_big_answers_fit():
    """An answer too big for an agent's link (a land preview was ~12 MB and dropped it, 4 Dec 2026) comes back with its
    small parts whole and the big ones as a note of their size, and a sentence on asking for less; small answers whole."""
    import agenttools
    big = {'report': {'cells': 144}, 'cells': [{'land': list(range(3000))} for _ in range(144)]}
    got = agenttools._fit(big, '/api/landgen/make')
    assert got['report'] == {'cells': 144} and got['cells']['items'] == 144 and 'too many' in got['note']
    small = {'a': 1}
    assert agenttools._fit(small, '/x') is small


def test_agent_dungeon_waits_for_its_own_layout():
    """build_dungeon waits for the layout it asked for: right after asking, the status still says the last one is
    ready, and that one was built again whatever the seed (a coding agent's ice cave came out the same twice)."""
    import agenttools
    calls = []
    status = iter([{'state': 'ready', 'id': 3}, {'state': 'working', 'id': 4}, {'state': 'ready', 'id': 4}])

    def http(method, route, query=None, body=None, timeout=900):
        calls.append((method, route, body))
        if route == '/api/dungeon':
            return {'state': 'ready', 'kits': [{'id': 'ice'}]} if method == 'GET' else {'key': '+C1', 'job': body['job']}
        if route == '/api/dungeon/plan':
            return {'id': 4, 'state': 'working'} if method == 'POST' else next(status)
        if route == '/api/survey':                  # (furnishing asks for the game's rooms first)
            return {'state': 'ready'}
        raise AssertionError(route)
    keep = agenttools._http, agenttools.time.sleep
    agenttools._http, agenttools.time.sleep = http, lambda s: None
    try:
        class A:
            cell = None
        got = agenttools.x_build_dungeon(A(), 'Test', style='ice', seed=5)
    finally:
        agenttools._http, agenttools.time.sleep = keep
    made = [b for m, r, b in calls if m == 'POST' and r == '/api/dungeon']
    assert made and made[0]['job'] == 4, calls


def test_agent_routes_say_what_they_need_and_when_to_stop():
    """Run 5 (5 Dec 2026) called /api/room and /api/furnish twenty times, each answered "Not found: key", until its
    working memory ran out: a missing field is named with the fields the route reads, a route with a tool of its own
    names the tool, and the third failure in a row of one route says stop."""
    import threading
    import agenttools
    import server
    srv_, g, out, call, sid = _agent_setup()
    httpd = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    agenttools.PORT['port'] = httpd.server_address[1]
    try:
        err, text = call('skyforge_api', route='/api/furnish', method='POST', body={'cell': 'nowhere'})
        assert err and 'furnish_room' in text, text
        texts = []
        for _n in range(3):
            err, text = call('skyforge_api', route='/api/room', method='POST', body={'cell': '+C000800'})
            assert err, text
            texts.append(text)
        assert 'needs "key"' in texts[0] and 'Not found' not in texts[0], texts[0]
        assert 'STOP' not in texts[1] and 'STOP' in texts[2], texts
        need, _opt = agenttools._route_fields(agenttools.Agent if False else type('A', (), {'srv': server})(), '/api/room')
        assert 'key' in need, need
    finally:
        httpd.shutdown()


def test_agent_builds_the_outside_with_its_door():
    """build_outside (the owner, 5 Dec 2026: a new interior's door belongs on a NEW building the agent places, after five
    local-model runs put it alone in a field, sideways by a house or inside one): the game's own outside of the house
    the interior was built from, rigid, turned to face where asked, standing at the game's height over the levelled
    ground, its door leading in and back, one Undo."""
    import math
    import exteriorserve
    server, g, out, call, sid = _agent_setup()
    src = exteriorserve._game_cell('RiverwoodSvensHouse')
    inside_ref, out_ref, ocell = exteriorserve._door_out(src)
    ibase = next(r['base'] for r in g.refs(src) if r['ref'] == inside_ref)
    ED = server.ED
    key = ED.new_place_key()
    idoor = ED.new_key()
    ED.apply('house', {key: {'kind': 'interior', 'edid': 'AgSvenCopy', 'name': 'Copy', 'like': g.key(src),
                             'house': {'from': g.key(src)}},
                       idoor: {'base': g.key(ibase), 'cell': key, 'p': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 's': 1.0}})
    seen = exteriorserve.info({'interior': key})
    assert seen['building'] == 'Farmhouse06' and seen['pieces'] >= 3, seen
    tam = next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    cell = g.key(g.grid(tam)[(2, -12)])
    x, y = 9250.0, -48700.0          # (a hillside by Riverwood, off the road)
    steps = len(ED.undo)
    err, got = call('build_outside', interior=key, place=cell, x=x, y=y, facing=90)
    assert not err, got
    assert len(ED.undo) == steps + 1, [u[0] for u in ED.undo[-3:]]
    door = got['door']
    assert got['building'] == 'Farmhouse06' and got['linked_to'] == idoor and got['pieces'] == seen['pieces'] - 1, got
    assert ED.new[door]['tel']['door'] == idoor and ED.new[idoor]['tel']['door'] == door
    d = ED.new[door]['p']
    o = exteriorserve.outside_of(src)
    facing = (d[5] + o['front']) % (2 * math.pi)
    assert abs(facing - math.pi / 2) < 1e-3, math.degrees(facing)
    err, gnd = call('ground_at', points=[[d[0], d[1]]], world='Tamriel')
    assert abs(d[2] - (gnd['points'][0]['ground'] + o['sill'])) < 3, (d, gnd, o['sill'])
    # (the pieces stand round the door as the game's stand round its own)
    mine = [ED.new[k] for k in ED.new if ED.new[k].get('base') and g.edid(g.from_key(ED.new[k]['base'])) == 'Farmhouse06'
            and ED.new[k].get('cell') != key]
    assert len(mine) == 1
    want = next(p for p in o['pieces'] if g.edid(g.from_key(p[0])) == 'Farmhouse06')
    assert abs(math.hypot(mine[0]['p'][0] - d[0], mine[0]['p'][1] - d[1]) - math.hypot(want[1], want[2])) < 1
    assert abs((mine[0]['p'][2] - d[2]) - want[3]) < 1
    err, back = call('undo_last_change')
    assert not err and door not in ED.new and not ED.new[idoor].get('tel'), back
    # (an interior not made from a game one says what to give)
    k2 = ED.new_place_key()
    ED.apply('empty', {k2: {'kind': 'interior', 'edid': 'AgEmpty', 'name': 'Empty'}})
    err, text = call('build_outside', interior=k2, place=cell, x=x, y=y)
    assert err and 'like' in text, text


def test_agent_copies_a_game_place_layout():
    """copy_layout (towns session, 6 Dec 2026, a swamp world's villages: the game's own places are the best plans for a
    repainted kit): a game location's pieces laid down elsewhere turned as asked, a twin swapped in for a piece by its
    model, the ground made the shape the game's is there, load doors locked, roads never cleared, one Undo."""
    import math
    import layoutserve
    server, g, out, call, sid = _agent_setup()
    ED = server.ED
    err, seen = call('copy_layout', x=0, y=0, from_place='RagnvaldLocation', preview=True)
    assert not err and seen['pieces'] >= 40 and seen['from'] == 'RagnvaldLocation', seen
    plan = layoutserve._plan({'from': 'RagnvaldLocation'})
    mid = plan['middle']
    one = max([p for p in plan['pieces'] if p['type'] == 'STAT'], key=lambda p: math.hypot(p['ref']['pos'][0] - mid[0], p['ref']['pos'][1] - mid[1]))
    twin = g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'RockCliff07'))
    x, y = 22000.0, -60000.0          # (open ground south of Riverwood)
    steps = len(ED.undo)
    err, got = call('copy_layout', x=x, y=y, world='Tamriel', from_place='RagnvaldLocation', turn=90,
                    swap={one['model']: 'RockCliff07'})
    assert not err, got
    assert len(ED.undo) == steps + 1, [u[0] for u in ED.undo[-3:]]
    assert got['keys'] == seen['pieces'] and got['ground_cells'] > 0, got
    mine = {k: ED.new[k] for k in list(ED.new)[-got['keys']:]}
    assert sum(1 for st in mine.values() if st['base'] == twin) >= 1
    # (turned 90 clockwise: a piece east of the middle now stands south of the new middle)
    ox, oy = one['ref']['pos'][0] - mid[0], one['ref']['pos'][1] - mid[1]
    want = (x + oy, y - ox)
    assert any(math.hypot(st['p'][0] - want[0], st['p'][1] - want[1]) < 1 for st in mine.values()), want
    # (heights as the game's over its ground: a piece's height over the middle kept)
    dz = got['level'] - layoutserve._Ground(g.key(plan['world'])).at(*mid)
    assert any(abs(st['p'][2] - (one['ref']['pos'][2] + dz)) < 1 for st in mine.values())
    # (the new ground has the game's shape: its height at a piece equals the game's there, moved by dz)
    here = layoutserve._Ground(g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and
                                         g.edid(f) == 'Tamriel')))
    gp = layoutserve._Ground(g.key(plan['world'])).at(one['ref']['pos'][0], one['ref']['pos'][1])
    assert abs(here.at(*want) - (gp + dz)) < 60, (here.at(*want), gp + dz)   # (steep steps eased: _ease_steps)
    assert all(mine[k].get('props', {}).get('lock', {}).get('level') == 255 for k in got.get('doors') or [])
    # (only under and round the pieces: ground beyond the fade from every piece, round the town, is untouched)
    dist = layoutserve._distance_to([(p, st['p'][0], st['p'][1], st['p'][2], st['p'][3:6]) for p, st in
                                     zip(plan['pieces'], [mine[k] for k in list(mine)])], 300.0, 99999.0)
    free = None
    for i in range(-80, 81, 4):
        for j in range(-80, 81, 4):
            px, py = x + i * 100, y + j * 100
            if dist(px, py) > layoutserve.FADE_MAX + 100 and math.hypot(i * 100, j * 100) < got['radius'] + 3000:
                free = (px, py)
                break
        if free:
            break
    assert free, 'no open ground inside the copy to check'
    tam_key = g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'Tamriel'))
    with_copy = layoutserve._Ground(tam_key).at(*free)
    err, back = call('undo_last_change')
    assert abs(layoutserve._Ground(tam_key).at(*free) - with_copy) < 0.01, (free, with_copy)
    assert not err and not any(k in ED.new for k in mine)
    err, text = call('copy_layout', x=0, y=0, from_place='NoSuchPlaceAnywhere', preview=True)
    assert err and 'location' in text, text
    # (near: asked for a spot in a lake, the town goes to the dry shore close by rather than raising the lake bed)

    class Lake:
        def at(self, px, py):
            return -500.0 if px > 1000 else 80.0 + 0.001 * px

        def water(self, px, py):
            return 0.0
    # (Morthal: every load door comes with its building (a house across a cell border sits in a cell of its own
    # location; it came as a lone door), and the houses round the town's own cells come too)
    import exteriorserve
    mo = layoutserve._plan({'from': 'MorthalLocation'})
    built = [p for p in mo['pieces'] if p['type'] in ('STAT', 'SCOL') and p['model'].startswith('architecture')]
    doors = [p for p in mo['pieces'] if p['door']]
    assert doors
    for d in doors:
        assert any(exteriorserve._dist_to_box(exteriorserve._obnd(b['ref']['base']), b['ref']['pos'], b['ref']['scale'] or 1.0,
                                              b['ref']['rot'][2], d['ref']['pos'][0], d['ref']['pos'][1])
                   <= layoutserve.DOOR_NEAR for b in built), d['ref']['pos']
    # (a snowy building with no twin comes as its plain self, same model: Morthal's smithy had left its steps alone)
    assert any('smith01' in p['model'] and 'snow' not in (g.edid(g.from_key(p['base'])) or '').lower()
               for p in mo['pieces']), [p['model'] for p in mo['pieces'] if 'smith' in p['model']]
    # (ground lifted out of the water takes the dry land's texture, not its lake bed: one read as ice patches)
    import landgen
    old = [-100.0 if kk < 16 else 200.0 for rr in range(33) for kk in range(33)]
    lifted = [{'land': {'h': [50.0 if kk < 16 else 200.0 for rr in range(33) for kk in range(33)],
                        'q': [{'base': 'x', 'bkey': 'Skyrim.esm:0A0001', 'layers': [
                            {'key': 'Skyrim.esm:0A0002', 'tex': 'y', 'a': [1.0 if (i % 17) + 16 * (q % 2) >= 16 else 0.0
                                                                          for i in range(289)]}]} for q in range(4)]}}]
    assert layoutserve._repaint_raised(lifted, [(old, 0.0)]) > 0
    fr = landgen.quarter_fractions(lifted[0]['land']['q'][0])
    assert fr.get('Skyrim.esm:0A0002', [0] * 289)[0] > 0.9, fr     # (a lifted point: the dry ground's texture now)
    # (a place by water lays its water on the world's: Dawnstar copied onto itself with a height asked far off still puts
    # its ship where the game has it; a level by the land alone had sunk it under the world's water)
    da = layoutserve._plan({'from': 'DawnstarLocation'})
    ship = next(p for p in da['pieces'] if 'ship' in (g.edid(p['ref']['base']) or '').lower())
    n_before = len(ED.undo)
    err, got2 = call('copy_layout', x=da['middle'][0], y=da['middle'][1], world='Tamriel', from_place='DawnstarLocation',
                     level=5000, clear=False, ground='keep')
    assert not err, got2
    st = next(ED.new[k] for k in list(ED.new)[-got2['keys']:] if ED.new[k]['base'] == g.key(ship['ref']['base']))
    assert abs(st['p'][2] - ship['ref']['pos'][2]) < 1, (st['p'][2], ship['ref']['pos'][2])
    call('undo_last_change')
    assert len(ED.undo) == n_before
    # (Dawnstar copied far inland: its boats stay out, its street pieces lie on the ground as it now is)
    err, got3 = call('copy_layout', x=22000, y=-60000, world='Tamriel', from_place='DawnstarLocation', match_water=False)
    assert not err, got3
    assert got3['dropped'].get('boat far from water', 0) >= 1, got3['dropped']
    new3 = [ED.new[k] for k in list(ED.new)[-got3['keys']:]]
    assert not any('ship' in (g.edid(g.from_key(st['base'])) or '').lower() for st in new3 if ':' in st['base'])
    tam3 = layoutserve._Ground(g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'Tamriel')))
    chunks = [st for st in new3 if 'roadchunk' in (g.edid(g.from_key(st['base'])) or '').lower()]
    for st in chunks:
        assert abs(st['p'][2] - tam3.at(st['p'][0], st['p'][1])) < 120, st['p']
    call('undo_last_change')
    assert len(ED.undo) == n_before
    # (no step over what the game's ground keeps: a 3,000 cliff across two changed cells is eased, they still meet)
    cliff = [{'land': {'h': [3000.0 if kk >= 20 else 0.0 for rr in range(33) for kk in range(33)]}},
             {'land': {'h': [3000.0] * (33 * 33)}}]
    layoutserve._ease_steps(cliff, [(0, 0), (1, 0)], Lake())
    h0, h1 = cliff[0]['land']['h'], cliff[1]['land']['h']
    for h in (h0, h1):
        for rr in range(33):
            for kk in range(32):
                assert abs(h[rr * 33 + kk + 1] - h[rr * 33 + kk]) <= layoutserve.STEP_MAX + 1, (rr, kk)
    assert all(abs(h0[rr * 33 + 32] - h1[rr * 33]) < 1e-6 for rr in range(33))
    offs = [(dx, dy) for dx in (-800, 0, 800) for dy in (-800, 0, 800)]
    bx, by = layoutserve._driest(Lake(), offs, 2500.0, 0.0, 4000.0, 24)
    assert bx + 800 <= 1000 and bx > -1500, (bx, by)


def test_agent_sees_a_plan_and_checks_what_floats():
    """plan_picture (agents couldn't see what they built: a barrow's way in faced a hill until the owner's screenshot,
    4 Dec 2026): a PNG comes back as an image beside its description, the plugin's things counted; check_placed finds a
    thing the agent left in the air and the z that sets it down."""
    import base64
    import mcpserver
    server, g, out, call, sid = _agent_setup()
    tam = next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    cell = g.key(g.grid(tam)[(2, -12)])
    err, gnd = call('ground_at', points=[[9250, -48700]], world='Tamriel')
    z = gnd['points'][0]['ground']
    barrel = next(g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'CONT' and g.edid(f) == 'BarrelFood01')
    err, put = call('place_objects', place=cell, items=[{'base': barrel, 'x': 9250, 'y': -48700, 'z': z + 300}])
    assert not err, put
    res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 9, 'method': 'tools/call',
                                    'params': {'name': 'plan_picture', 'arguments': {'place': cell, 'size': 160}}}, sid)['result']
    assert not res['isError'], res
    kinds = [c['type'] for c in res['content']]
    assert kinds == ['text', 'image'], kinds
    png = base64.b64decode(res['content'][1]['data'])
    assert png[:8] == b'\x89PNG\r\n\x1a\n' and len(png) > 500
    told = json.loads(res['content'][0]['text'])
    assert told['outside'] and told['counts'] and os.path.exists(told['file']), told
    os.remove(told['file'])
    err, chk = call('check_placed', place=cell, x=9250, y=-48700, radius=600)
    assert not err and chk['floating'], chk
    f = chk['floating'][0]
    assert f['gap'] > 250 and abs(f['fix_z'] - (z + 300 - f['gap'])) < 1, f


def test_agent_place_map_marker():
    """place_map_marker: a named, typed map marker on the ground of a world of the agent's own (z found there), one
    Undo; a type the game hasn't got is refused in words."""
    import edits
    server, g, out, call, sid = _agent_setup()
    try:
        server.ED = edits.Edits()
        wk = server.new_world({'name': 'Marker Land', 'size': 4, 'height': 300, 'water': -200})['key']
        err, got = call('place_map_marker', name='Lookout', x=1000, y=1500, type='Landmark', travel=True, world=wk)
        assert not err, got
        e = server.ED.new[got['key']]
        assert e['base'] == 'Skyrim.esm:000010' and e['cell'] == wk + '|0,0' and abs(e['p'][2] - 300) < 1, e
        assert e['props']['marker'] == {'name': 'Lookout', 'type': 11, 'flags': 2} and e['props']['persistent'], e
        assert e['props']['loctypes'] == ['Skyrim.esm:10F63C']
        err, text = call('place_map_marker', name='Nowhere', x=0, y=0, type='Spaceport', world=wk)
        assert err and 'No map marker type' in text, text
    finally:
        server.ED = edits.Edits()


def test_agent_makes_a_world_from_a_height_map():
    """new_world_from_heightmap (a province from a Tamriel heightmap, 6 Dec 2026): a 16-bit picture becomes a
    worldspace of its own size (not size x size), its heights in a file of their own (the edits hold only its id), the
    cells meeting along every edge; Save writes every cell's LAND with exactly those heights and NAM0/NAM9 round them;
    preview makes nothing; world_checklist lists what the world still needs; one Undo."""
    import math
    import espwrite
    import land
    import pngio
    import relief
    import tes4
    server, g, out, call, sid = _agent_setup()
    keep = relief.folder
    relief.folder = lambda: os.path.join(out, 'worlds')
    try:
        w, h = 96, 64                                   # (3 x 2 cells at 32 pixels a cell)
        vals = []
        for y in range(h):
            for x in range(w):
                d = math.hypot(x - 60, y - 30)
                vals.append(26000 if x < 12 else int(30000 + 8000 * math.exp(-(d / 18.0) ** 2)))
        pic = os.path.join(out, 'hm.png')
        with open(pic, 'wb') as f:
            f.write(pngio.write_gray16(w, h, vals))
        steps = len(server.ED.undo)
        err, pre = call('new_world_from_heightmap', file=pic, name='Test Marsh', px_per_cell=32, preview=True)
        assert not err and pre['cells'] == [3, 2] and len(server.ED.undo) == steps, pre
        err, got = call('new_world_from_heightmap', file=pic, name='Test Marsh', px_per_cell=32, sea=30000,
                        vscale=0.5, sea_z=0)
        assert not err, got
        assert len(server.ED.undo) == steps + 1 and got['cells'] == [3, 2] and got['bounds'] == [-1, -1, 1, 0], got
        assert -2100 <= got['lowest'] <= -1900 and 3900 <= got['highest'] <= 4100, got
        key = got['key']
        pl = server.ED.places[key]
        assert pl['relief'] and not server.ED.land                    # (heights in their own file)
        rel = relief.load(pl['relief'])
        cells = {(c['x'], c['y']): c['land']['h'] for c in server.own_world_cells(key, relief.cells(pl))}
        assert len(cells) == 6 and all(hh == rel.cell(x, y) for (x, y), hh in cells.items())
        for (x, y), hh in cells.items():
            if (x + 1, y) in cells:
                assert [hh[r * 33 + 32] for r in range(33)] == [cells[(x + 1, y)][r * 33] for r in range(33)]
            if (x, y + 1) in cells:
                assert hh[32 * 33:] == cells[(x, y + 1)][:33]
            assert all(v % 8 == 0 for v in hh)
        err, chk = call('world_checklist', world=key)
        nav = next(i for i in chk['items'] if i['item'] == 'navmesh')
        assert not err and nav['ok'] is False and len(nav['cells']) == 6, chk
        espwrite.Writer(g, server.ED, 'ReliefTest.esp', out).write()
        p = tes4.PluginFile(os.path.join(out, 'ReliefTest.esp'))
        try:
            lands, cell_at, nam = {}, None, None
            for r, _grp in p.walk():
                if r.tag == 'WRLD':
                    f = p.fields(r)
                    nam = (struct.unpack('<2f', f['NAM0']), struct.unpack('<2f', f['NAM9']))
                elif r.tag == 'CELL':
                    xclc = p.fields(r).get('XCLC')
                    cell_at = struct.unpack_from('<ii', xclc) if xclc else None
                elif r.tag == 'LAND' and cell_at is not None:
                    lands[cell_at] = land.heights_of(p.fields(r)['VHGT'])
        finally:
            p.close()
        assert nam == ((-4096.0, -4096.0), (8192.0, 4096.0)), nam
        assert sorted(lands) == sorted(cells), sorted(lands)
        for xy, hh in cells.items():
            assert [round(v) for v in lands[xy]] == [round(v) for v in hh], xy
        err, back = call('undo_last_change')
        assert key not in server.ED.places
    finally:
        relief.folder = keep


def test_height_map_world_faces_north():
    """The picture's top is the world's north and its right the east (6 Dec 2026: the first version stored the
    picture's top row as the world's south, so every imported land came out upside down, and a north-south symmetric
    test didn't see it); turn turns the land clockwise as seen from above (a spot north of the middle ends up east)."""
    import pngio
    import relief
    out = __import__('tempfile').mkdtemp(prefix='skyforge-relief-')
    keep = relief.folder
    relief.folder = lambda: out
    try:
        w = h = 128                                         # (4 x 4 cells at 32 pixels a cell)
        def spot(cx, cy):
            return [60000 if (x - cx) ** 2 + (y - cy) ** 2 < 100 else 1000 for y in range(h) for x in range(w)]
        pic = os.path.join(out, 'n.png')
        for name, (cx, cy), turn, want in (('north', (64, 16), 0, (0, 1)), ('east', (112, 64), 0, (1, 0)),
                                           ('north turned 90', (64, 16), 90, (1, 0))):
            with open(pic, 'wb') as f:
                f.write(pngio.write_gray16(w, h, spot(cx, cy)))
            relief.make('t', pic, 32, turn=turn, sea=0, vscale=1, sea_z=0)
            r = relief.load('t')
            best = max(relief.cells({'relief': 't'}), key=lambda c: max(r.cell(*c)))
            got = (1 if best[0] > 0 else -1 if best[0] < -1 else 0, 1 if best[1] > 0 else -1 if best[1] < -1 else 0)
            assert got == want, (name, best)
    finally:
        relief.folder = keep


def test_height_map_read_without_pillow():
    """Skyforge's own Windows Python has numpy but not Pillow (the owner, 6 Dec 2026: "bundle numpy"): the picture is
    read with Skyforge's PNG reader into numpy, and the world made from it is the same as with Pillow."""
    import sys
    import pngio
    import relief
    out = __import__('tempfile').mkdtemp(prefix='skyforge-relief-')
    keep = relief.folder
    relief.folder = lambda: out
    pic = os.path.join(out, 'p.png')
    w = h = 96
    with open(pic, 'wb') as f:
        f.write(pngio.write_gray16(w, h, [int(30000 + 20000 * ((x * 7 + y * 13) % 97) / 97.0) for y in range(h) for x in range(w)]))
    try:
        W, H, get, A = relief._read_picture(pic)
        relief.make('with', pic, 32, sea=30000, vscale=0.5, sea_z=0)
        was = sys.modules.get('PIL')
        sys.modules['PIL'] = None                       # (as if Pillow weren't there)
        try:
            W2, H2, get2, A2 = relief._read_picture(pic)
            assert get2 is None and A2 is not None, 'numpy kept without Pillow'
            assert (W2, H2) == (W, H) and float(abs(A2 - A).max()) < 1.0
            relief.make('without', pic, 32, sea=30000, vscale=0.5, sea_z=0)
        finally:
            if was is None:
                del sys.modules['PIL']
            else:
                sys.modules['PIL'] = was
        a, b = relief.load('with'), relief.load('without')
        assert max(abs(x - y) for x, y in zip(a.h, b.h)) < 1.0
    finally:
        relief.folder = keep


def test_height_map_shaping():
    """A height map shaped as the game's regions are (a swamp province: the map's lowlands were rolling hills, 23 degrees on
    the middle, where Skyrim's marsh is near flat): the curve maps heights over the sea (lowlands pressed, hills kept),
    detail adds noise only within its band of height, the sea floor is left as it was, and the same seed makes the same
    land."""
    import array
    import relief
    w = n = 129
    sea_z = -14000.0
    vals = [sea_z - 500 if i < 20 else sea_z + (i - 20) * 100.0 for j in range(n) for i in range(w)]   # (a ramp)
    h = array.array('f', vals)
    relief.shape(h, w, n, sea_z, curve=[[0, 30], [3000, 260], [7000, 800]], detail=None)
    row = [h[64 * w + i] - sea_z for i in range(w)]
    assert row[0] == -500                                             # (the sea floor as it was)
    assert abs(row[50] - 260) < 1, row[50]                           # (3,000 over the sea -> 260)
    assert abs(row[90] - 800) < 1, row[90]                           # (7,000 -> 800)
    assert abs(row[100] - 935) < 1, row[100]                         # (8,000: the last slope, 540 in 4,000, carried on)
    det = [{'amps': {'256': 40, '512': 70}, 'from': -200, 'to': 300, 'fade': 100}]
    a1, a2 = array.array('f', vals), array.array('f', vals)
    relief.shape(a1, w, n, sea_z, curve=[[0, 30], [3000, 260], [7000, 800]], detail=det, seed=3)
    relief.shape(a2, w, n, sea_z, curve=[[0, 30], [3000, 260], [7000, 800]], detail=det, seed=3)
    assert list(a1) == list(a2)
    moved = [abs(a1[j * w + i] - h[j * w + i]) for j in range(n) for i in range(w)]
    for i in range(w):
        z = h[64 * w + i] - sea_z
        if z < -200 - 100 or z > 300 + 100:
            assert all(abs(a1[j * w + i] - h[j * w + i]) < 1e-3 for j in range(n)), i
    assert max(moved) > 20


def test_height_map_mounds_only_raise():
    """detail with mounds (Skyrim's marsh is flat ground with mounds, skew +4, not even bumps) never lowers the
    ground; patchy varies its strength, so some ground is left smooth."""
    import array
    import relief
    w = n = 129
    vals = [100.0] * (w * n)
    h = array.array('f', vals)
    relief.shape(h, w, n, 0.0, detail=[{'amps': {'256': 40, '512': 70}, 'from': -200, 'to': 300, 'mounds': True,
                                       'patchy': 1.2, 'patch_size': 4096}], seed=5)
    up = [v - 100 for v in h]
    assert min(up) >= -1e-3 and max(up) > 30
    assert sum(1 for v in up if v < 0.5) > len(up) * 0.2              # (smooth patches left)


def test_height_map_world_painted():
    """A height map world's ground painted as the game's regions paint theirs, by bands of height (a swamp province: Marsh
    by the water, the Reach on the rolling land); a dropped texture never shows (Skyrim's marsh is frozen: its snow left
    out), a swapped one shows as its replacement; drawn cells and the saved LAND carry those textures."""
    import math
    import espwrite
    import pngio
    import relief
    import tes4
    server, g, out, call, sid = _agent_setup()
    keep = relief.folder
    relief.folder = lambda: os.path.join(out, 'worlds')
    try:
        def ltex(e):
            return next(g.key(f) for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == e)
        mud, snow, frozen, grass, rock = (ltex('LRiverMud01'), ltex('LSnow01'), ltex('LFrozenMarshGrass01'),
                                          ltex('LReachGrass01'), ltex('LRocks01'))
        low = {'tex': {str(b): {mud: 30, snow: 30, frozen: 40} for b in range(180)}}
        high = {'tex': {str(b): {rock: 100} for b in range(180)}}
        w, h = 96, 64
        vals = [int(30000 + 9000 * max(0.0, 1 - math.hypot(x - 70, y - 32) / 30.0)) for y in range(h) for x in range(w)]
        pic = os.path.join(out, 'p.png')
        with open(pic, 'wb') as f:
            f.write(pngio.write_gray16(w, h, vals))
        relief.make('pt', pic, 32, sea=29000, vscale=1.0, sea_z=0)
        got = relief.paint('pt', [{'region': low, 'to': 2000, 'fade': 300, 'drop_keys': {snow}},
                                  {'region': high, 'from': 2000, 'fade': 300}], seed=1, swap={frozen: grass})
        assert snow not in got['keys'] and frozen not in got['keys'], got
        assert {mud, grass, rock} <= set(got['keys']), got
        # (a band's own swap: the high band's rock made snow there only; the low band keeps no snow)
        alt = relief.paint('pt', [{'region': low, 'to': 2000, 'fade': 300, 'drop_keys': {snow}},
                                  {'region': high, 'from': 2000, 'fade': 300, 'swap_keys': {rock: snow}}], seed=1,
                           swap={frozen: grass})
        assert snow in alt['keys'] and rock not in alt['keys'], alt
        relief.paint('pt', [{'region': low, 'to': 2000, 'fade': 300, 'drop_keys': {snow}},
                            {'region': high, 'from': 2000, 'fade': 300}], seed=1, swap={frozen: grass})
        server.ED.apply('w', {'+C000900': {'kind': 'world', 'edid': 'PaintTest', 'name': 'Paint', 'size': 3,
                                           'height': 0.0, 'water': 0.0, 'like': None, 'ltex': mud, 'relief': 'pt'}})
        pl = server.ED.places['+C000900']
        cells = server.own_world_cells('+C000900', relief.cells(pl))
        shown = set()
        for c in cells:
            for q in c['land']['q']:
                shown.add(q['bkey'])
                shown |= {l['key'] for l in q['layers']}
        assert snow not in shown and frozen not in shown and rock in shown and (mud in shown or grass in shown), shown
        espwrite.Writer(g, server.ED, 'PaintTest.esp', out).write()
        p = tes4.PluginFile(os.path.join(out, 'PaintTest.esp'))
        try:
            used = set()
            for r, _grp in p.walk():
                if r.tag == 'LAND':
                    for tag, data in tes4.iter_subrecords(p.data(r)):
                        if tag in ('BTXT', 'ATXT'):
                            used.add(struct.unpack_from('<I', data)[0] & 0xFFFFFF)
        finally:
            p.close()
        assert (g.from_key(rock) & 0xFFFFFF) in used and (g.from_key(snow) & 0xFFFFFF) not in used, used
    finally:
        relief.folder = keep


def test_agent_lays_a_road():
    """lay_road: a preview changes nothing and names its pieces; laid, it is one Undo marked as the agent's, its pieces
    the game's road pieces in the cells they stand in; plan_picture then shows them as the plugin's."""
    import base64
    import mcpserver
    server, g, out, call, sid = _agent_setup()
    pts = [[2000, -49000], [9000, -47500]]
    err, pre = call('lay_road', points=pts, world='Tamriel', preview=True)
    assert not err and pre['preview'] and pre['plan'] and not server.ED.undo, pre
    assert all(p['edid'].startswith('RoadStraight') for p in pre['plan']), pre['plan']
    err, got = call('lay_road', points=pts, world='Tamriel')
    assert not err and got['placed'] == len(pre['plan']) + pre.get('plan_more', 0), got
    assert len(server.ED.undo) == 1 and 'tester' in server.ED.undo[0][0], server.ED.undo[0][0]
    first = server.ED.get(got['first_keys'][0])
    assert first['base'] == pre['plan'][0]['base'] and not first['cell'].startswith('+')
    err, bad = call('lay_road', points=[[2000, -49000]], world='Tamriel')
    assert err and 'two points' in bad, bad
    res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 9, 'method': 'tools/call', 'params': {
        'name': 'plan_picture', 'arguments': {'place': first['cell'], 'x': 5500, 'y': -49000, 'radius': 4000,
                                              'size': 240}}}, sid)['result']
    assert not res['isError'], res
    png = base64.b64decode(res['content'][1]['data'])
    assert png[:8] == b'\x89PNG\r\n\x1a\n'
    import json
    told = json.loads(res['content'][0]['text'])
    os.remove(told['file'])


def test_agent_shapes_a_bench_and_a_ramp():
    """shape_path and ramp_ground: previews change nothing; done, each is one Undo marked as the agent's; a grade
    past 0.6 is refused in words."""
    server, g, out, call, sid = _agent_setup()
    err, pre = call('shape_path', points=[[2000, -49000], [5000, -48500]], world='Tamriel', grade=0.05, preview=True)
    assert not err and pre['preview'] and not server.ED.undo and abs(pre['grade'] - 0.05) < 1e-6, pre
    err, got = call('ramp_ground', start=[2000, -49000], end=[3500, -49000], world='Tamriel', width=384)
    assert not err and got['cells'] >= 1 and len(server.ED.undo) == 1 and 'tester' in server.ED.undo[0][0], got
    err, bad = call('shape_path', points=[[2000, -49000], [2500, -49000]], world='Tamriel', grade=0.9, preview=True)
    assert err and 'grade' in bad, bad


def test_agent_retexture_with_a_glow_and_the_games_own_picture():
    """For a swamp mod's giant tree (6 Dec 2026): a game mesh retextured with a glow map glows where the map is bright, as the
    game's glowing mushrooms do (shader type Glow, Glow Map flag, the glow map in the texture set's third slot, the
    emissive colour and strength); every block but those two kinds is kept byte for byte, and the view reads the glow.
    A texture the mesh doesn't draw with is refused by name. game_texture gives the game's own picture as a .png
    (shown to the agent too) to repaint and give back."""
    import agenttools
    import home
    import nif
    server, g, out, call, sid = _agent_setup()
    home_was = home.HOME
    home.HOME = out
    try:
        mesh = r'meshes\landscape\trees\wrtempletree02.nif'
        bark = r'textures\architecture\whiterun\WRTreeAliveBark01.dds'
        data = g.read_file(mesh)
        new, n = agenttools.retexture(data, {}, {bark: (r'textures\AgentMod\SapGlow.dds', (1.0, 0.7, 0.2), 3.0)})
        assert n == 1
        a, b = nif.Nif(data), nif.Nif(new)
        assert a.types == b.types
        for k, t in enumerate(a.types):
            if t not in ('BSShaderTextureSet', 'BSLightingShaderProperty'):
                assert a.data[a.offsets[k]:a.offsets[k] + a.sizes[k]] == b.data[b.offsets[k]:b.offsets[k] + b.sizes[k]], t
        glowing = [b.block(k) for k, t in enumerate(b.types) if t == 'BSLightingShaderProperty'
                   and b.block(b.block(k)['texset'])['textures'][0].lower() == bark.lower()]
        assert glowing and all(s['shader_type'] == agenttools.GLOW_SHADER and s['shader_flags2'] & nif.SLSF2_GLOW_MAP
                               and s['shader_flags'] & agenttools.SLSF1_OWN_EMIT for s in glowing)
        assert all(abs(s['emissive'][1] - 0.7) < 1e-6 and s['emissive_mult'] == 3.0 for s in glowing)
        assert b.block(glowing[0]['texset'])['textures'][2] == r'textures\AgentMod\SapGlow.dds'
        others = [b.block(k) for k, t in enumerate(b.types) if t == 'BSLightingShaderProperty' and b.block(k) not in glowing]
        assert others and all(s['shader_type'] == 0 and not s['shader_flags2'] & nif.SLSF2_GLOW_MAP for s in others)
        assert any(s.get('glow', '').lower() == r'textures\agentmod\sapglow.dds' for s in nif.mesh_from_nif(new))
        try:
            agenttools.retexture(data, {}, {r'textures\nothing\here.dds': ('x.dds', (1, 1, 1), 1)})
            assert False, 'a texture the mesh lacks was taken'
        except ValueError as e:
            assert 'here.dds' in str(e) and 'wrtreealivebark01' in str(e).lower(), e
        # the game's own picture, out as a .png, back in with a glow through the tool
        err, got = call('game_texture', path=bark, size=256)
        assert not err, got
        assert got['file'].startswith(out) and os.path.isfile(got['file']) and got['width'] <= 256
        w, h, px = agenttools.png_rgba(open(got['file'], 'rb').read())
        assert (w, h) == (got['width'], got['height']) and max(px[0::4]) > 40      # (a picture, not black)
        glow_png = os.path.join(out, 'SapGlow.png')
        with open(glow_png, 'wb') as fh:
            fh.write(_png(4, 4, bytes([255, 180, 60, 255] * 16)))
        err, got = call('import_model', game_model=mesh, retexture_map={bark: got['file']}, glow_map={bark: glow_png},
                        glow_colour=[1, 0.7, 0.2], glow_strength=3, name='HistTree')
        assert not err, got
        assert got['retextured'] == 2
        err, got = call('import_model', game_model=mesh, glow_map={bark: glow_png}, glow_colour=[2, 0, 0], name='Bad')
        assert err and 'glow_colour' in got
    finally:
        home.HOME = home_was


def test_a_statics_distant_models_are_fields():
    """CK parity (6 Dec 2026, a swamp world's mountains: their copies kept the game's grey distant models): a static's
    distant models (MNAM, four paths of 260 bytes) show as four model fields, levels 4 / 8 / 16 / 32; one set to a new
    path keeps the others, a meshes\\ prefix comes off, a too-long path and a level the game hasn't are refused, all
    four cleared takes MNAM away; the record written reads back with them."""
    import espwrite
    import gamedata
    server, g, out, call, sid = _agent_setup()
    src = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'MountainCliff01')
    err, got = call('new_record', **{'from': src, 'edid': 'MyMod_TestCliff', 'set': {}})
    assert not err, got
    key = got['key']
    err, rec = call('get_record', key=key)
    lod = {f['path']: f['value'] for f in rec['fields'] if f['path'].startswith('MNAM.')}
    assert lod == {'MNAM.4': r'LOD\Mountains\MountainCliff01_LOD_0L.nif', 'MNAM.8': r'LOD\Mountains\MountainCliff01_LOD_1.nif',
                   'MNAM.16': r'LOD\Mountains\MountainCliff01_LOD_2.nif', 'MNAM.32': ''}, lod
    err, got = call('edit_record', key=key, set={'MNAM.4': r'meshes\MyMod\LOD\TestCliff_LOD_0.nif'})
    assert not err, got
    err, rec = call('get_record', key=key)
    lod = {f['path']: f['value'] for f in rec['fields'] if f['path'].startswith('MNAM.')}
    assert lod['MNAM.4'] == r'MyMod\LOD\TestCliff_LOD_0.nif' and lod['MNAM.8'].endswith('_LOD_1.nif'), lod
    for bad, why in (({'MNAM.5': 'x.nif'}, 'levels'), ({'MNAM.8': 'a' * 300 + '.nif'}, '259')):
        err, got = call('edit_record', key=key, set=bad)
        assert err and why in str(got), (bad, got)
    espwrite.Writer(g, server.ED, 'TestLod.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'TestLod.esp')])
    n = len(g2.plugins) - 1
    mine = [f for f, (i, r) in g2.forms.items() if i == n]
    mn = g2.fields(mine[0])['MNAM']
    assert len(mn) == 1040 and mn[:260].split(b'\0')[0] == rb'MyMod\LOD\TestCliff_LOD_0.nif', mn[:60]
    err, got = call('edit_record', key=key, set={'MNAM.4': '', 'MNAM.8': '', 'MNAM.16': ''})
    assert not err, got
    err, rec = call('get_record', key=key)
    assert all(not f['value'] for f in rec['fields'] if f['path'].startswith('MNAM.')), rec['fields']


def test_a_data_master_is_written_as_one():
    """A big mod keeps its assets' base records in a data master of their own, as Tamriel Rebuilt keeps Tamriel_Data
    (the owner, 6 Dec 2026): a new .esm is written with the master flag (light too when asked, its forms from FE 800),
    an .esp stays a plain plugin, and Save takes an .esm name. Its copies read back with their new models."""
    import espwrite
    import gamedata
    import inspect
    import tes4
    server, g, out, call, sid = _agent_setup()
    src = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'WRTempleTree02Roots')
    err, got = call('new_record', **{'from': src, 'edid': 'MyMod_TestRoots', 'set': {'MODL': r'MyMod\Test\Roots.nif'}})
    assert not err, got
    espwrite.Writer(g, server.ED, 'TestData.esm', out, light=True).write()
    espwrite.Writer(g, server.ED, 'TestPlain.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'TestData.esm'),
                                                                     os.path.join(out, 'TestPlain.esp')])
    data, plain = g2.plugins[-2], g2.plugins[-1]
    assert data.header['flags'] & tes4.MASTER and data.header['flags'] & tes4.LIGHT, hex(data.header['flags'])
    assert not plain.header['flags'] & (tes4.MASTER | tes4.LIGHT), hex(plain.header['flags'])
    n = len(g2.plugins) - 2
    mine = [f for f, (i, r) in g2.forms.items() if i == n]
    assert len(mine) == 1 and (mine[0] & 0xFFFFFF) >= 0x800
    assert tes4.zstr(g2.fields(mine[0])['MODL']) == r'MyMod\Test\Roots.nif'
    assert "'.esm'" in inspect.getsource(inspect.unwrap(server.save)) and "'.esm'" in inspect.getsource(server._check_new_name)


def test_light_esp_stays_light():
    """New plugin › Light .esp (ESP-FE, a tester, 7 Dec 2026): an .esp with the light flag, its own forms from 800, no
    master flag. Saved again as an existing file (Save passes light only for an .esl name), it keeps the flag and the
    Writer still holds it to a light plugin's 4,096 records."""
    import espwrite
    import gamedata
    import tes4
    server, g, out, call, sid = _agent_setup()
    src = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'WRTempleTree02Roots')
    err, got = call('new_record', **{'from': src, 'edid': 'MyMod_FERoots'})
    assert not err, got
    espwrite.Writer(g, server.ED, 'TestFE.esp', out, light=True).write()
    path = os.path.join(out, 'TestFE.esp')
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    fe = g2.plugins[-1]
    assert fe.header['flags'] & tes4.LIGHT and not fe.header['flags'] & tes4.MASTER, hex(fe.header['flags'])
    mine = [f for f, (i, r) in g2.forms.items() if i == len(g2.plugins) - 1]
    assert len(mine) == 1 and 0x800 <= (mine[0] & 0xFFFFFF) <= 0xFFF, [hex(f) for f in mine]
    w = espwrite.Writer(g, server.ED, 'TestFE.esp', out, light=False)       # (as Save asks for an existing .esp)
    w.write()
    assert w.light, 'a light .esp saved again lost the light limit'
    g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    assert g3.plugins[-1].header['flags'] & tes4.LIGHT, hex(g3.plugins[-1].header['flags'])


def test_new_record_with_a_model_takes_its_bounds():
    """A record made with a model (new_record's set MODL) gets its bounds from that mesh, as the Model field's edit does:
    a bush copied as a tall tree had kept the bush's 114 high and was left out of the distant trees (Black Marsh's
    bamboo, 6 Dec 2026). Saved and read back; a model not there yet keeps the path and the old bounds."""
    import struct
    import assets
    import espwrite
    import gamedata
    server, g, out, call, sid = _agent_setup()
    bush = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'TREE' and g.edid(f) == 'TreeReachBush01')
    tall = r'landscape\trees\treepineforest01.nif'
    err, got = call('new_record', **{'from': bush, 'edid': 'MyMod_TallTree', 'set': {'MODL': tall}})
    assert not err, got
    err, got2 = call('new_record', **{'from': bush, 'edid': 'MyMod_NotYet', 'set': {'MODL': r'MyMod\NotYet.nif'}})
    assert not err, got2
    want = assets.bounds(server.model_bytes('meshes' + chr(92) + tall))
    espwrite.Writer(g, server.ED, 'TestBounds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'TestBounds.esp')])
    n = len(g2.plugins) - 1
    mine = {g2.edid(f): f for f, (i, r) in g2.forms.items() if i == n}
    ob = struct.unpack('<6h', g2.fields(mine['MyMod_TallTree'])['OBND'][:12])
    assert list(ob) == list(want) and ob[5] > 1000, (ob, want)
    old = struct.unpack('<6h', g2.fields(g2.from_key(bush))['OBND'][:12])
    assert struct.unpack('<6h', g2.fields(mine['MyMod_NotYet'])['OBND'][:12]) == old


def test_agent_retexture_reaches_effects():
    """For the Hist's grove (6 Dec 2026): a mesh's effects (Blackreach's giant mushroom keeps its cyan sparkle in an
    effect shader, a mist its cloud picture) are retextured with the rest and can be given a colour: the effect's
    picture and colour change, its block grows by the longer name, everything else is kept byte for byte, the view
    still reads it, and an effect the mesh doesn't have is refused by name."""
    import agenttools
    import nif
    server, g, out, call, sid = _agent_setup()
    mesh = r'meshes\clutter\blackreach\blackreachgiantmushroom01.nif'
    fx = r'textures\dungeons\azurasstar\AzuraCrystal01.dds'
    data = g.read_file(mesh)
    new, n = agenttools.retexture(data, {fx: r'textures\AgentMod\AmberSpores01.dds'}, None, {fx: ((1.0, 0.6, 0.15), 2.5)})
    assert n >= 1
    a, b = nif.Nif(data), nif.Nif(new)
    assert a.types == b.types
    for k, t in enumerate(a.types):
        if t != 'BSEffectShaderProperty':
            assert a.data[a.offsets[k]:a.offsets[k] + a.sizes[k]] == b.data[b.offsets[k]:b.offsets[k] + b.sizes[k]], t
    eff = [k for k, t in enumerate(b.types) if t == 'BSEffectShaderProperty' and b.block(k)['file']]
    assert eff and all(b.block(k)['file'] == r'textures\AgentMod\AmberSpores01.dds' for k in eff)
    for k in eff:
        at, after = agenttools._effect_at(b, k)
        m = struct.unpack_from('<I', new, at)[0]
        r, gg, bb = struct.unpack_from('<3f', new, at + 4 + m + after)
        assert (round(r, 3), round(gg, 3), round(bb, 3)) == (1.0, 0.6, 0.15)
        assert abs(struct.unpack_from('<f', new, at + 4 + m + after + 16)[0] - 2.5) < 1e-6
        assert b.sizes[k] == a.sizes[k] + len(r'textures\AgentMod\AmberSpores01.dds') - len(a.block(k)['file'])
    assert any(s.get('alpha') == 'fx' and 'amberspores01' in s['tex'].lower() for s in nif.mesh_from_nif(new))
    try:
        agenttools.retexture(data, {}, None, {r'textures\effects\nothere.dds': ((1, 1, 1), 1)})
        assert False, 'an effect the mesh lacks was taken'
    except ValueError as e:
        assert 'nothere.dds' in str(e)
    err, got = call('import_model', game_model=mesh, fx_colour={fx: [1, 0.6, 0.15, 2.5]}, name='AmberMushroom')
    assert not err, got


def test_vary_makes_a_family_of_one_mesh():
    """Vary (the owner, 6 Dec 2026: "randomly transform plants and trees to make them vary organically"): a seed bends,
    twists, waves and lumps a game tree; the same seed gives the same bytes, another seed another shape; only the
    shapes' corners, normals, tangents, bounding spheres and the bounds box change (every other block byte for byte);
    the tree's foot holds still (its collision still fits); normals stay unit; every shape reads back. Nothing asked
    for, a bad amount and an unknown one are refused, and import_model / vary_model make the variants."""
    import math
    import struct
    import agenttools
    import nif
    import vary
    server, g, out, call, sid = _agent_setup()
    mesh = r'meshes\landscape\trees\reachtree01.nif'
    data = g.read_file(mesh)
    amt = dict(bend=0.25, twist=60, wave=0.08, noise=0.03)
    a1, info = vary.vary(data, 1, **amt)
    assert vary.vary(data, 1, **amt)[0] == a1
    a2, _ = vary.vary(data, 2, **amt)
    assert len(a1) == len(data) == len(a2) and a1 != data and a2 != a1
    assert 'collision' in info and info['moved'] > 20
    n0, n1 = nif.Nif(data), nif.Nif(a1)
    assert n0.types == n1.types
    for k, t in enumerate(n0.types):
        if t not in vary.SHAPES and t != 'BSBound':
            assert n0.data[n0.offsets[k]:n0.offsets[k] + n0.sizes[k]] == n1.data[n1.offsets[k]:n1.offsets[k] + n1.sizes[k]], t
    p0, p1 = nif.mesh_from_nif(data), nif.mesh_from_nif(a1)
    assert len(p0) == len(p1) and all(len(x['p']) == len(y['p']) for x, y in zip(p0, p1))
    allp = [(s['p'][j:j + 3], q['p'][j:j + 3]) for s, q in zip(p0, p1) for j in range(0, len(s['p']), 3)]
    z0 = min(a[2] for a, _b in allp)
    z1 = max(a[2] for a, _b in allp)
    low = [math.dist(a, b) for a, b in allp if a[2] < z0 + 0.05 * (z1 - z0)]
    assert low and max(low) < 1e-3, max(low)                 # (the foot on the ground, unmoved)
    lowish = [math.dist(a, b) for a, b in allp if a[2] < z0 + 0.2 * (z1 - z0)]
    assert max(lowish) < 3, max(lowish)                      # (barely, up to a fifth: the trunk keeps its solid)
    assert max(math.dist(a, b) for a, b in allp) > 50
    for k, t in enumerate(n1.types):
        if t in vary.SHAPES:
            sph, desc, nv, start = vary._layout(a1, n1, k)
            if desc >> 44 & nif.VF_NORMAL and nv:
                o = ((desc >> 16) & 0xF) * 4
                for j in range(0, nv, 37):
                    v = [x / 127.5 - 1 for x in a1[start + j * (desc & 0xF) * 4 + o:][:3]]
                    assert abs(math.sqrt(sum(x * x for x in v)) - 1) < 0.03, v
    for bad, why in ((dict(), 'at least one'), (dict(bend=5), 'bend'), (dict(wobble=1), 'wobble')):
        try:
            agenttools.vary_mesh(data, dict(bad, seed=1))
            assert False, bad
        except ValueError as e:
            assert why in str(e), (bad, e)
    err, got = call('import_model', game_model=r'meshes\landscape\plants\swordfern01.nif', name='FernVaried',
                    vary={'seed': 4, 'bend': 0.3, 'twist': 90, 'taper': 0.4})
    assert not err and got['varied']['seed'] == 4, got
    err, got = call('vary_model', game_model=r'meshes\landscape\plants\swordfern01.nif', count=3, seed=10,
                    name='SwampFern', bend=0.3, wave=0.1)
    assert not err and [m['model'] for m in got['models']][-1].endswith('SwampFern03.nif'), got
    assert [m['varied']['seed'] for m in got['models']] == [10, 11, 12]


def test_vary_bends_convex_collision_with_the_model():
    """A model's convex solids bend with it (6 Dec 2026: a swamp world's varied trees leaned off their own trunk
    solids): the game's basket keeps one convex solid on a plain body; varied, its corners are the old ones moved as
    the surface is, every face plane has the radius between it and the corners, each corner is on three faces at
    least, Skyforge's Havok reader reads the solid back, and the foot is free to move (no held-still part); a mesh with
    Havok's compressed mesh (a rock) is held still at its foot and says how far its surface moved inside the solid."""
    import math
    import struct
    import havok
    import nif
    import vary
    server, g, out, call, sid = _agent_setup()
    data = g.read_file(r'meshes\clutter\basket01.nif')
    amt = dict(bend=0.4, twist=60, noise=0.05)
    new, info = vary.vary(data, 3, **amt)
    assert 'bent with it' in info['collision'], info
    n0, n1 = nif.Nif(data), nif.Nif(new)
    assert n0.types == n1.types
    i = n1.types.index('bhkConvexVerticesShape')
    o = n1.offsets[i]
    r = struct.unpack_from('<f', new, o + 4)[0]
    nv = struct.unpack_from('<I', new, o + 32)[0]
    pts = [struct.unpack_from('<3f', new, o + 36 + 16 * k) for k in range(nv)]
    npl = struct.unpack_from('<I', new, o + 36 + 16 * nv)[0]
    planes = [struct.unpack_from('<4f', new, o + 40 + 16 * nv + 16 * k) for k in range(npl)]
    assert n1.sizes[i] == 40 + 16 * (nv + npl) and npl >= 4
    tol = 1e-4
    assert all(vary._dot(pl, q) + pl[3] <= -r + tol for pl in planes for q in pts)
    assert all(sum(1 for pl in planes if abs(vary._dot(pl, q) + pl[3] + r) <= tol) >= 3 for q in pts)
    o0 = n0.offsets[i]
    old = [struct.unpack_from('<3f', data, o0 + 36 + 16 * k) for k in range(struct.unpack_from('<I', data, o0 + 32)[0])]
    assert any(math.dist(a, b) > 1e-3 for a in old for b in pts[:1])
    got = havok.collision(new)
    assert got['bodies'] and got['bodies'][0]['shapes'][0].get('hull'), got
    assert len(nif.mesh_from_nif(new)) == len(nif.mesh_from_nif(data))
    rock, info = vary.vary(g.read_file(r'meshes\landscape\rocks\wetrocks\rockl02wet.nif'), 3, noise=0.06)
    assert 'touching it held still' in info['collision'] and 'use smaller' not in info['collision'], info


def test_vary_window_keeps_finds_remakes_and_deletes_a_family():
    """Tools › Vary's server side (docs/vary.md): a record described (a TREE gets the tree preset, its compressed
    collision said); a preview drawn from memory (nothing kept); Keep makes the siblings (meshes under the plugin's
    meshes\\Vary\\, copies of the record with them, bounds from the new mesh, the recipe beside them) as ONE Undo;
    the family is found again from its recipe; Remake is one Undo; a placed sibling isn't deleted until another is
    named for its placements, then they move to it and the record goes, one Undo, and Undo brings it back."""
    import assets
    import varyserve
    server, g, out, call, sid = _agent_setup()
    key = next(g.key(f) for f, (i, r) in g.forms.items() if r.tag == 'TREE' and g.edid(f) == 'TreeReachTree01')
    src = varyserve.source(key)
    assert src['kind'] == 'tree' and src['collision'] == 'held' and src['notes'] and src['tris'] > 100, src
    staged_before = set(server.ED.meta.get('$assets') or {})
    pv = varyserve.preview({'model': src['model'], 'seed': 3, 'amounts': src['preset']})
    assert pv['shapes'] and pv['info']['moved'] > 1 and 'held still' in pv['info']['collision'], pv['info']
    assert set(server.ED.meta.get('$assets') or {}) == staged_before, 'a preview keeps nothing'
    for bad, why in (({'family': 'no good'}, 'Name the family'), ({'family': 'Ok', 'members': []}, '1 to 24')):
        try:
            varyserve.keep(dict({'key': key, 'members': [{'seed': 1}]}, **bad))
            assert False, bad
        except ValueError as e:
            assert why in str(e), (bad, e)
    n0 = len(server.ED.undo)
    got = varyserve.keep({'key': key, 'family': 'TestSwampTree', 'members': [
        {'seed': 1, 'amounts': src['preset']}, {'seed': 2, 'amounts': dict(src['preset'], twist=60)}]})
    assert len(server.ED.undo) == n0 + 1, 'Keep is one Undo'
    made = got['made']
    assert [m['edid'] for m in made] == ['TestSwampTree01', 'TestSwampTree02'], made
    for m in made:
        rec = varyserve._record(m['key'])
        assert rec['model'] == m['model'] and m['model'].startswith('AgentMod' + chr(92) + 'Vary' + chr(92)), (rec, m)
        assert assets.staged('meshes' + chr(92) + m['model']) is not None
    fams = varyserve.families()['families']
    assert len(fams) == 1 and fams[0]['family'] == 'TestSwampTree' and not fams[0]['stale'], fams
    assert [m['edid'] for m in fams[0]['members']] == ['TestSwampTree01', 'TestSwampTree02']
    assert all(m['there'] and m['placed'] == 0 for m in fams[0]['members'])
    assert varyserve.source(made[0]['key'])['family'] == 'TestSwampTree'
    n1 = len(server.ED.undo)
    assert varyserve.remake({'family': 'TestSwampTree'})['remade'] == 2 and len(server.ED.undo) == n1 + 1
    # (placed once; deleting asks for another sibling, then moves the placement to it)
    pk = server.ED.new_key()
    server.ED.apply('place', {pk: {'base': made[0]['key'], 'cell': 'test', 'p': [0, 0, 0, 0, 0, 0]}})
    ask = varyserve.delete({'key': made[0]['key']})
    assert 'ask' in ask and ask['placed'] == 1, ask
    n2 = len(server.ED.undo)
    got = varyserve.delete({'key': made[0]['key'], 'to': made[1]['key']})
    assert got['moved'] == 1 and len(server.ED.undo) == n2 + 1, got
    assert server.ED.get(pk)['base'] == made[1]['key']
    fams = varyserve.families()['families']
    assert [m['edid'] for m in fams[0]['members']] == ['TestSwampTree02'], fams
    server.ED.do_undo()
    assert server.ED.get(pk)['base'] == made[0]['key'] and ('%' + made[0]['key']) in server.ED.records
    # (an agent's vary_model given a record makes a family the window lists, with the kind's preset)
    err, got = call('vary_model', key=key, count=2, seed=7, name='AgentSwampTree')
    assert not err and [m['edid'] for m in got['made']] == ['AgentSwampTree01', 'AgentSwampTree02'], got
    assert got['made'][0]['amounts'] == src['preset']
    assert 'AgentSwampTree' in [f['family'] for f in varyserve.families()['families']]


def test_agent_stretch_makes_reeds_taller():
    """For a swamp mod's reeds (6 Dec 2026): import_model stretch scales a game mesh: [1, 1, 1.6] makes the beach grass
    1.6 times as tall and no wider (every vertex, the bounding sphere), every byte but the positions kept; a mesh with
    collision (a rock: its Havok shape would stay the old size) and a bad stretch are refused."""
    import agenttools
    import nif
    server, g, out, call, sid = _agent_setup()
    mesh = r'meshes\landscape\grass\beachgrassobj01.nif'
    data = g.read_file(mesh)
    new = agenttools.stretch_mesh(data, [1, 1, 1.6])
    assert len(new) == len(data)
    a, b = nif.Nif(data), nif.Nif(new)
    assert a.types == b.types
    shapes = [k for k, t in enumerate(a.types) if t == 'BSTriShape']
    assert shapes
    for k in shapes:
        va, vb = a.block(k)['verts'], b.block(k)['verts']
        assert len(va) == len(vb) and len(va) > 9
        for j in range(0, len(va), 3):
            assert abs(vb[j] - va[j]) < 1e-4 and abs(vb[j + 1] - va[j + 1]) < 1e-4
            assert abs(vb[j + 2] - 1.6 * va[j + 2]) < 1e-3
        assert a.block(k)['uv'] == b.block(k)['uv']
    za = max(a.block(shapes[0])['verts'][2::3])
    zb = max(nif.mesh_from_nif(new)[0]['p'][2::3])
    assert abs(zb - 1.6 * za) < 1e-2, (za, zb)
    for k, t in enumerate(a.types):
        if t not in ('BSTriShape', 'BSBound') and k:
            assert a.data[a.offsets[k]:a.offsets[k] + a.sizes[k]] == b.data[b.offsets[k]:b.offsets[k] + b.sizes[k]], t
    for bad, why in ((r'meshes\landscape\rocks\rockl01.nif', 'collision'),):
        try:
            agenttools.stretch_mesh(g.read_file(bad), 2)
            assert False, bad
        except ValueError as e:
            assert why in str(e)
    try:
        agenttools.stretch_mesh(data, [1, 0])
        assert False
    except ValueError as e:
        assert 'stretch' in str(e)
    err, got = call('import_model', game_model=mesh, stretch=[1, 1, 1.6], name='TallReeds')
    assert not err, got
    err, got = call('import_model', game_model=r'meshes\landscape\rocks\rockl01.nif', stretch=2, name='BigRock')
    assert err and 'collision' in str(got)

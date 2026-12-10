"""The Creation Kit's View gaps (3 Dec 2026): the sky over a place (sky.py, /api/sky), grass from the ground's
textures (/api/grass) and Refresh (/api/view/refresh). Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _server():
    import edits
    import server
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    return server, g


def _fid(g, tag, edid):
    return next(f for f in g.forms if g.forms[f][1].tag == tag and g.edid(f) == edid)


def test_sky_weathers_by_region_and_climate():
    """Near Whiterun the Tundra region's weathers (as the game picks them), most likely first, each with the game's
    colours for dawn, day, dusk and night; a city world takes its parent's climate; where no region is, the climate;
    a climate changed in World properties (unsaved) is the one used."""
    import sky
    server, g = _server()
    tam = g.key(_fid(g, 'WRLD', 'Tamriel'))
    got = server.sky_here(tam, 4, -2)
    assert got['from']['kind'] == 'region' and got['from']['edid'] == 'WeatherTundra', got['from']
    ws = got['weathers']
    assert ws[0]['edid'] == 'SkyrimCloudyTU' and ws[0]['chance'] == 45
    assert [w['chance'] for w in ws] == sorted((w['chance'] for w in ws), reverse=True)
    for w in ws:
        for row in ('upper', 'ambient', 'sunlight', 'horizon', 'fogfar'):
            assert len(w['colours'][row]) == 4 and all(c.startswith('#') and len(c) == 7 for c in w['colours'][row]), (w['edid'], row)
        assert len(w['ambient']['above']) == 4 and w['fog']['day'][1] > 0
    assert got['times'] == [5.5, 10.0, 16.0, 20.5]
    # (a world using its parent's climate)
    assert g.edid(sky.climate_of(g, _fid(g, 'WRLD', 'WhiterunWorld'))) == 'SkyrimClimate'
    # (no cell there: the climate's own list)
    out = server.sky_here(tam, 200, 200)
    assert out['from']['kind'] == 'climate' and out['from']['edid'] == 'SkyrimClimate'
    # (World properties' climate, unsaved)
    bc = g.key(_fid(g, 'CLMT', 'BlackreachClimate'))
    server.ED.cellinfo['@' + tam] = {'wprops': {'climate': bc}}
    out = server.sky_here(tam, 200, 200)
    assert out['from']['edid'] == 'BlackreachClimate' and out['weathers'][0]['edid'] == 'BlackreachWeather'
    server.ED.cellinfo.pop('@' + tam)


def test_grass_from_landscape_textures():
    """Each landscape texture's grass (LTEX GNAM -> GRAS): the field grass grows TundraGrass01 and TundraGrassObj04 at
    the game's densities; its NoGrass twin none; every grass model is a mesh the game has."""
    server, g = _server()
    field, bare = g.key(_fid(g, 'LTEX', 'LFieldGrass01')), g.key(_fid(g, 'LTEX', 'LFieldGrass01NoGrass'))
    got = server.grass_of([field, bare, 'Skyrim.esm:FFFFFF'])
    assert got[bare] == []
    names = {x['model'].rsplit('\\', 1)[-1]: x for x in got[field]}
    assert set(names) == {'TundraGrass01.nif', 'TundraGrassObj04.nif'}, names
    assert names['TundraGrass01.nif']['density'] == 40 and names['TundraGrass01.nif']['max'] == 28
    assert 'Skyrim.esm:FFFFFF' not in got
    every = [g.key(f) for f in g.forms if g.forms[f][1].tag == 'LTEX']
    for lst in server.grass_of(every).values():
        for x in lst:
            assert x['model'].lower().startswith('meshes\\') and 0 < x['density'] <= 100 and x['flags'] & 4
            assert g.read_file(x['model'])[:20].startswith(b'Gamebryo File Format'), x['model']


def test_view_refresh_forgets_meshes():
    """View › Refresh: the meshes read so far are forgotten (read again from the files when next asked)."""
    server, g = _server()
    server.mesh('meshes\\clutter\\bucket01.nif')
    assert server._meshes
    got = server.view_refresh()
    assert got['meshes'] >= 1 and not server._meshes


def test_normal_maps_and_cell_lighting():
    """The owner, 7 Dec 2026: dungeon walls' cracks and edges 'look painted on'. Each mesh shape comes with its normal
    map (the texture set's second slot), sent at 512 across; the page draws it lit per pixel. An interior's lighting
    is its own with its lighting template's parts laid in where the inherit bits say (Nightcaller Temple takes its
    ambient from one), as the game lights it."""
    import os
    import struct
    import cellprops
    import dds
    server, g = _server()
    p = r'meshes\Dungeons\Nordic\Temple\BgHalls\NorTmpHallBgColumn03.nif'
    server._meshes.pop(p, None)
    shapes = server.mesh(p, g)['shapes']
    nm = [s['nm'] for s in shapes if s.get('nm')]
    assert nm and all(n.lower().endswith('_n.dds') and n.lower().startswith('textures\\') for n in nm), nm
    small = server.texture_file(nm[0], g, False, 512)
    assert dds.info(small) and max(struct.unpack_from('<II', small, 12)) <= 512
    full = server.texture_file(nm[0], g)
    assert max(struct.unpack_from('<II', full, 12)) >= max(struct.unpack_from('<II', small, 12))
    # (effects and water carry none)
    assert all(not s.get('nm') for s in shapes if s['alpha'] in ('fx', 'water'))
    # (an interior with a lighting template: the inherited parts are the template's, the rest its own)
    key = g.key(_fid(g, 'CELL', 'NightcallerTemple01'))
    d = server.cell_props(key)
    own, look = d['props']['light'], d['look']
    tpl = cellprops.template_light(g, d['props']['template'])
    assert d['props']['template'] and tpl and look['from_template']
    for name, bit in cellprops._BIT.items():
        if name in look and name in tpl and own.get('inherit', 0) & bit:
            assert look[name] == tpl[name], name
        elif name in own and not own.get('inherit', 0) & bit:
            assert look[name] == own[name], name
    assert all(look[k].startswith('#') for k in ('amb_zp', 'amb_zn', 'directional'))
    # (outside: no interior lighting)
    tam = g.key(_fid(g, 'WRLD', 'Tamriel'))
    assert cellprops.look(g, {'interior': False, 'light': None, 'template': None}) is None and tam
    # (the page: lit materials with the normal map, the cell's look on the lights, the flat light kept as the toggle)
    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')
    world = open(os.path.join(web, 'world.js'), encoding='utf-8').read()
    assert 'm.normalMap = t' in world and 'MeshPhongMaterial' in world and 's.nm)' in world and '&max=' in world
    assert 'W.cellLook' in world and 'W.gameLight' in world
    assert 'd.look' in open(os.path.join(web, 'cellprops.js'), encoding='utf-8').read()


def test_weather_edits_show_in_the_sky():
    """The Weather window (10 Dec 2026, testers' ask): an unsaved change to a weather's colours or fog shows in the
    sky at once (sky.py reads the edits); a new weather (a copy) can be previewed anywhere (first=); where a weather can
    come up is listed (climates and weather regions, with chances)."""
    server, g = _server()
    tam = g.key(_fid(g, 'WRLD', 'Tamriel'))
    k = g.key(_fid(g, 'WTHR', 'SkyrimCloudyTU'))
    nam0 = next(f for f in server.record_plain(k) if f['path'] == 'NAM0')['value']
    nam0[0][1] = '#ff0000'
    server.record_edit({'key': k, 'set': {'NAM0': nam0, 'FNAM.dayfar': 12345.0}})
    w = server.sky_here(tam, 4, -2)['weathers'][0]
    assert w['edid'] == 'SkyrimCloudyTU' and w['edited'] and w['colours']['upper'][1] == '#ff0000', w['colours']['upper']
    assert w['fog']['day'][1] == 12345
    made = server.record_new({'from': k, 'set': {'EDID': 'TestStormWeather'}})
    nk = made['key']
    out = server.sky_here(tam, 4, -2, nk)
    assert out['weathers'][0]['key'] == nk and out['weathers'][0]['edid'] == 'TestStormWeather', out['weathers'][0]
    assert out['weathers'][0]['colours']['upper'][1] == '#ff0000'      # (a copy of the changed one)
    uses = server.weather_uses(k)['uses']
    assert any(u['kind'] == 'region' and u['edid'] == 'WeatherTundra' and u['chance'] == 45 for u in uses), uses
    assert not server.weather_uses(nk)['uses']

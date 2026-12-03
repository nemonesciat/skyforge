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

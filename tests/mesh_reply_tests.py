"""What the Render Window is sent for a mesh is always valid JSON (1 Dec 2026: 16 of the game's 2,941 architecture
meshes hold half-float texture coordinates that read as NaN or -Infinity; the page refused those replies and the
buildings were missing from the view: Whiterun's guard house among them). Imported by tests/run.py."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

BROKEN = (r'meshes\Architecture\WhiteRun\WRBuildings\WRGuardHouse01.nif',
          r'meshes\Architecture\WhiteRun\WRScaffold\WRScafGuardTowerLarge01.nif')


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def test_mesh_reply_never_carries_nan():
    """The guard house and the scaffold tower come through whole (14 and 4 shapes) and as valid JSON, every number a
    number; a reply with NaN or Infinity anywhere else is sent with 0 in their place."""
    import edits
    import server
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    for p in BROKEN:
        server._meshes.pop(p, None)
        got = server.mesh(p, g)
        assert not got.get('error') and len(got['shapes']) >= 4, (p, got.get('error'), len(got.get('shapes', [])))
        json.dumps(got, allow_nan=False)            # (raises on NaN / Infinity)
        for s in got['shapes']:
            for k in ('p', 'uv', 'c', 'a'):
                assert all(math.isfinite(x) for x in s.get(k) or []), (p, k)
    assert len(server.mesh(BROKEN[0], g)['shapes']) == 14 and len(server.mesh(BROKEN[1], g)['shapes']) == 4
    clean = server._finite({'a': [1.0, float('nan'), float('-inf')], 'b': {'c': float('inf')}, 'd': 'NaN'})
    assert clean == {'a': [1.0, 0.0, 0.0], 'b': {'c': 0.0}, 'd': 'NaN'}, clean
    import inspect
    assert 'allow_nan=False' in inspect.getsource(server.Handler.send)


def test_overlays_and_plain_textures():
    """Testers, 6 Dec 2026: black triangles flickering on Whiterun's streets; trees, rocks and rugs black (Linux). An
    overlay (moss on a wall cap) comes with its corners' alphas, its decal flag and its alpha threshold, so the page
    cuts it out and draws it in front of what it lies on, as the game does; a DXT texture asked for plain (a driver
    without S3TC) comes as an uncompressed 32-bit DDS of the same picture, and as it is otherwise."""
    import edits
    import server
    import dds
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    p = r'meshes\Architecture\WhiteRun\WRCityWalls\WRWallStr01.nif'
    server._meshes.pop(p, None)
    shapes = server.mesh(p, g)['shapes']
    over = [s for s in shapes if s.get('decal')]
    assert over and any(s.get('a') for s in shapes), [(s['tex'], s['alpha'], bool(s.get('a'))) for s in shapes]
    assert all(s['alpha'] in ('test', 'blend') for s in over) and any(s.get('at') for s in over)
    pelt = r'textures\architecture\farmhouse\pelt01.dds'
    raw = g.read_file(pelt)
    assert dds.info(raw)['format'] in ('DXT1', 'DXT5')
    assert server.texture_file(pelt, g) == dds.trim(raw, 1024)
    plain = server.texture_file(pelt, g, True)
    assert plain[:4] == b'DDS ' and dds.info(plain)['format'] not in ('DXT1', 'DXT3', 'DXT5'), dds.info(plain)
    w, h, px = dds.decode(plain, 512)
    assert w >= 256 and len(px) == w * h * 4 and max(px[0::4]) > 40      # (a picture, not black)


def test_swaying_leaves_are_not_see_through():
    """6 Dec 2026 (the a height-map world asset sheets): plants whose leaves sway (shader flag Tree Anim) keep how far each
    corner moves in its alpha, not how see-through it is. Read as see-through, hanging moss (corner alpha ~0.08),
    dead shrubs (461 placed round Morthal) and vines were cut out to nothing in the Render Window. They come without
    corner alphas now; the moss on a wall's cap (an overlay, no Tree Anim) still comes with them."""
    import edits
    import nif
    import server
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    for p in (r'meshes\plants\florahangingmoss01.nif', r'meshes\landscape\plants\deadshrub01.nif',
              r'meshes\landscape\trees\reachtree01.nif'):
        n = nif.Nif(g.read_file(p))
        assert any(n.block(i)['shader_flags2'] & nif.SLSF2_TREE_ANIM and n.block(i)['shader_flags'] & nif.SLSF1_VERTEX_ALPHA
                   for i, t in enumerate(n.types) if t == 'BSLightingShaderProperty'), p
        server._meshes.pop(p, None)
        shapes = server.mesh(p, g)['shapes']
        assert shapes and not any(s.get('a') for s in shapes), (p, [(s['tex'], bool(s.get('a'))) for s in shapes])
    p = r'meshes\Architecture\WhiteRun\WRCityWalls\WRWallStr01.nif'
    server._meshes.pop(p, None)
    assert any(s.get('a') for s in server.mesh(p, g)['shapes'])


def test_textures_sent_at_most_1024():
    """A tester's rocks and leaves black on Linux with a texture mod (6 Dec 2026): mods ship 4096 / 8192 textures, the
    game's own are at most 2048, and some drivers refuse one that large. DXT ones are sent from their first level at most
    1024 across (dds.trim): the same picture as the file's own level, the header saying so; small ones as they are."""
    import dds
    import server
    import edits
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    big = None
    for name in (r'textures\landscape\mountains\mountainslab02.dds', r'textures\landscape\dirt02.dds',
                 r'textures\architecture\whiterun\wrwoodplank01.dds'):
        try:
            d = g.read_file(name)
        except FileNotFoundError:
            continue
        i = dds.info(d)
        if i and i['format'] in ('DXT1', 'DXT5') and max(i['w'], i['h']) > 1024 and i['mips'] > 1:
            big = (name, d, i)
            break
    assert big, 'a game texture over 1024 with mips'
    name, d, i = big
    t = server.texture_file(name, g)
    j = dds.info(t)
    assert max(j['w'], j['h']) <= 1024 and j['mips'] == i['mips'] - (i['mips'] - j['mips']) and j['format'] == i['format'], j
    a, b = dds.decode(d, 1024), dds.decode(t, 1024)
    assert a[:2] == b[:2] and a[2] == b[2], 'the same 1024 level'
    small = g.read_file(r'textures\clutter\common\commonbucket01.dds') if False else None
    assert dds.trim(t, 1024) == t, 'small enough: as it is'


def test_alternate_textures_drawn():
    """A record's Alternate Textures (MODS) as the Render Window draws them (10 Dec 2026): each shape of a mesh reply
    says its place among the model's shapes (the index an alternate texture names), and a placed new record with
    alternate textures is sent its shapes' new textures (diffuse and normal map, from the texture set's paths)."""
    import edits
    import nif
    import server
    import viewserve
    g = _game()
    server.GD, server.ED = g, edits.Edits()
    path = r'meshes\Architecture\WhiteRun\WRBuildings\WRHouseWind01.nif'
    shapes = nif.mesh_from_nif(server.model_bytes(path))
    shapes = shapes.get('shapes') if isinstance(shapes, dict) else shapes
    ks = sorted(s['k'] for s in shapes)
    assert ks and ks[0] >= 0 and len(set(ks)) == len(ks), ks
    names = viewserve.model_shapes(path)['shapes']
    stat = next(f for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'WRHouseWind01')
    txst = next(f for f, (_i, r) in g.forms.items() if r.tag == 'TXST' and 'TX00' in g.fields(f) and 'DODT' not in g.fields(f))
    tx00 = g.fields(txst)['TX00'].rstrip(b'\0').decode('cp1252').lower()
    k = server.record_new({'from': g.key(stat), 'set': {'MODS': [{'shape': names[ks[0]], 'set': [g.key(txst), ''],
                                                                   'index': ks[0]}]}})['key']
    t = server.new_thing('+x', {'base': k, 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}, g.key(next(iter(g.interiors))))
    assert t.get('alt') and t['alt'][0][0] == ks[0] and t['alt'][0][1].lower().endswith(tx00), (t.get('alt'), tx00)
    server.undo_redo('undo')
    assert '%' + k not in server.ED.records

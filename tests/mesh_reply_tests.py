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

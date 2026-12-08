"""Vary's stretch (a tester, 8 Dec 2026: a placed thing has one size, so a longer wall has to be a new model)."""
import math
import sys


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _bounds(pts):
    return [min(p[a] for p in pts) for a in range(3)] + [max(p[a] for p in pts) for a in range(3)]


def _hull_points(data):
    import havok
    out = []
    for b in havok.collision(data)['bodies']:
        for s in b['shapes']:
            assert 'hull' in s, s.keys()
            out += [tuple(c + d for c, d in zip(havok._apply(s['R'], p), s['t'])) for p in s['hull']]
    return out


def test_vary_stretches_a_building_piece_and_remakes_its_collision():
    """Stretch X 2 on a Riften wall, floor and stairs (Havok's compressed mesh): the drawn corners are exactly twice
    as far along X from the origin, the rest unchanged; normals stay unit; the collision is made again as convex boxes
    that cover the stretched old collision within a few units (a floor's top exact) and Skyforge's Havok reader reads
    them; blocks other than the shapes and the collision keep their bytes. A convex solid (the basket) stretches as
    the model does. Nothing to do is refused."""
    import boxcoll
    import nif
    import vary
    g = _game()
    for mesh in (r'meshes\architecture\riften\interior\smallroombasement\rifrmsmbasewall01.nif',
                 r'meshes\architecture\riften\interior\smallroombasement\rifrmsmbasefloor01.nif',
                 r'meshes\architecture\riften\interior\smallroombasement\rifrmsmbasefloorstairs01.nif'):
        data = g.read_file(mesh)
        out, info = vary.vary(data, 1, sx=2.0)
        assert info.get('boxes'), info
        s0, s1 = nif.mesh_from_nif(data), nif.mesh_from_nif(out)
        assert len(s0) == len(s1)
        for a, b in zip(s0, s1):
            for k in range(0, len(a['p']), 3):
                x0, y0, z0 = a['p'][k:k + 3]
                x1, y1, z1 = b['p'][k:k + 3]
                assert abs(x1 - 2 * x0) < 0.05 and abs(y1 - y0) < 0.05 and abs(z1 - z0) < 0.05, (mesh, k)
            for k in range(0, len(b.get('n') or []), 3):
                assert abs(math.hypot(*b['n'][k:k + 3]) - 1) < 0.05
        _c, tris = boxcoll.pieces(data, lambda x, y, z: (2 * x, y, z))
        want = _bounds([p for t in tris for p in t])
        got = _bounds(_hull_points(out))
        for a in range(3):          # (the core is drawn in by the convex radius: at most ~3.5 units)
            assert got[a] - 4.5 <= want[a] <= got[a] + 4.5 and got[a + 3] - 4.5 <= want[a + 3] <= got[a + 3] + 4.5, (mesh, want, got)
        n0, n1 = nif.Nif(data), nif.Nif(out)
        for k, t in enumerate(n0.types):
            if t in ('BSXFlags', 'BSLightingShaderProperty', 'BSShaderTextureSet'):
                assert n0.data[n0.offsets[k]:n0.offsets[k] + n0.sizes[k]] == n1.data[n1.offsets[k]:n1.offsets[k] + n1.sizes[k]], t
        assert n1.types[n1.block(0)['collision']] == 'bhkCollisionObject'
    basket = g.read_file(r'meshes\clutter\basket01.nif')
    b0 = _bounds(_hull_points(basket))
    out, info = vary.vary(basket, 1, sz=1.5)
    b1 = _bounds(_hull_points(out))
    assert 'bent' in info['collision'] and b1[5] - b1[2] > 1.4 * (b0[5] - b0[2]), (b0, b1)
    try:
        vary.vary(basket, 1, sx=1.0)
        raise AssertionError('nothing to do was taken')
    except vary.VaryError:
        pass

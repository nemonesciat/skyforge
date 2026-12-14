"""Meshes written from code (app/nifmake.py): SE statics with textures, cut-out leaves and convex collision, laid out as the
game's own and read back by Skyforge's readers (nif.mesh_from_nif, havok.collision, nifwrite). The comparison with the
game reads Skyrim - Meshes*.bsa. Imported by tests/run.py."""
import math
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_nifmake_hut_reads_back():
    """A round hut (Model Maker's): blocks in the game's order, drawn as built, collision a fixed static of convex parts
    in place."""
    import havok
    import modelkinds
    import nif
    import nifmake
    import nifwrite
    shapes, solids, p, _t = modelkinds.make('round_hut')
    data = nifmake.build('Hut', shapes, solids)
    assert nifmake.check(data, shapes, solids) == []
    n = nif.Nif(data)
    k = len(solids)
    assert n.types[:2] == ['BSFadeNode', 'BSXFlags'] and n.types[2:2 + k] == ['bhkConvexVerticesShape'] * k
    assert n.types[2 + k:5 + k] == ['bhkListShape', 'bhkRigidBody', 'bhkCollisionObject']
    assert n.types[5 + k:] == ['BSTriShape', 'BSLightingShaderProperty', 'BSShaderTextureSet'] * len(shapes)
    assert n.sizes[n.types.index('bhkRigidBody')] == 250
    f = nifwrite.read(data)
    root = f.blocks[0].f
    assert root['flags'] == 0x8000E and root['collision'] == 4 + k and len(root['children']) == len(shapes)
    assert struct.unpack_from('<I', data, n.offsets[1] + 4)[0] == 130          # BSX: Havok + articulated
    for b in f.blocks:
        if b.type == 'BSTriShape':
            assert b.f['desc'] == nifmake.DESC_PLAIN and b.f['flags'] == 0x8000E and b.f['psize'] == 0
        if b.type == 'BSLightingShaderProperty':
            assert (b.f['flags1'], b.f['flags2'], b.f['clamp']) == (0x82400301, 0x8001, 3), b.f
        if b.type == 'BSShaderTextureSet':
            assert len(b.f['textures']) == 9 and b.f['textures'][0].startswith('textures' + chr(92) + 'architecture')
    got = havok.collision(data)
    body = got['bodies'][0]
    assert len(got['bodies']) == 1 and body['layer_name'] == 'static' and body['motion'] == havok.MO_FIXED
    assert body['mass'] == 0 and abs(body['friction'] - 0.5) < 1e-6 and len(body['shapes']) == k
    assert all(0.5 < s['radius'] <= 0.05 * havok.HAVOK + 1e-6 for s in body['shapes'])     # (thin walls draw in less)
    # the hull round the wall pieces reaches the wall's outside, not past it; the doorway is open below the door's top
    R, dh = p['radius'], p['door_height']
    for s in body['shapes'][:-2]:
        xy = [math.hypot(v[0], v[1]) for v in s['hull']]
        assert R - 13 < min(xy) and max(xy) < R - s['radius'] + 0.01, (xy, s['radius'])
    front = [v for s in body['shapes'][:-2] for v in s['hull'] if v[1] < -150 and abs(v[0]) < 25 and v[2] < dh - 5]
    assert not front, front
    drawn = nif.mesh_from_nif(data)
    zs = [z for s in drawn for z in s['p'][2::3]]
    tip = p['wall_height'] + 14 + p['roof_rise']
    assert -7 < min(zs) < 0 and abs(max(zs) - (tip + 34)) < 1e-3, (min(zs), max(zs))


def test_nifmake_directions_and_leaves():
    """The tangent runs down the picture, the bitangent across it (as the game's); a cut-out shape carries the game's
    plants' NiAlphaProperty and shader flags; colours, both sides and a glow map are written as asked."""
    import nif
    import nifmake
    import nifwrite
    quad = {'p': [0, 0, 0, 100, 0, 0, 100, 0, 100, 0, 0, 100], 'uv': [0, 1, 1, 1, 1, 0, 0, 0], 'i': [0, 1, 2, 0, 2, 3],
            'tex': 'plants' + chr(92) + 'leaves01.dds', 'alpha': True, 'double': True,
            'c': [1, 0.5, 0.5, 1] * 4}
    glow = dict(nifmake.box(0, 0, 0, 10, 10, 10, 'x.dds'), glow='x_g.dds', glow_mult=2.0)
    data = nifmake.build('Leaf', [quad, glow])
    assert nifmake.check(data, [quad, glow]) == []
    f = nifwrite.read(data)
    sh = [b.f for b in f.blocks if b.type == 'BSTriShape'][0]
    assert sh['desc'] == nifmake.DESC_COLOURS
    stride = nifwrite.stride(sh['desc'])
    for k in range(4):
        v = sh['vdata'][k * stride:(k + 1) * stride]
        bx = struct.unpack_from('<f', v, 12)[0]
        normal = [c / 127.5 - 1 for c in v[20:23]]
        tangent = [c / 127.5 - 1 for c in v[24:27]]
        bitangent = (bx, v[23] / 127.5 - 1, v[27] / 127.5 - 1)
        assert normal[1] < -0.99                     # (faces -y: anticlockwise seen from there)
        assert tangent[2] < -0.99                    # v grows downward: down the picture is -z here
        assert bitangent[0] > 0.99                   # u grows along +x
        assert tuple(v[28:32]) == (255, 128, 128, 255)
    al = [b.f for b in f.blocks if b.type == 'NiAlphaProperty']
    assert len(al) == 1 and (al[0]['flags'], al[0]['threshold']) == (0x12EC, 128)
    shaders = [b.f for b in f.blocks if b.type == 'BSLightingShaderProperty']
    assert (shaders[0]['shader_type'], shaders[0]['flags1'], shaders[0]['flags2']) == (0, 0x82400300, 0x8031)
    assert (shaders[1]['shader_type'], shaders[1]['flags2'] & 0x40, shaders[1]['emissive']) == (2, 0x40, [1.0, 1.0, 1.0, 2.0])
    assert [b.f['textures'][2] for b in f.blocks if b.type == 'BSShaderTextureSet'][1] == 'textures\\x_g.dds'
    back = nif.mesh_from_nif(data)
    assert back[0]['alpha'] == 'test' and back[0]['double'] and back[1].get('glow')
    # lily pads: no collision at all (no BSXFlags, no Havok blocks), drawn from both sides
    import modelkinds
    pad, none, _p, _t = modelkinds.make('lily_pads', painted={'leaf': 'x_leaf.dds', 'flower': 'x_flower.dds'})
    data = nifmake.build('Pads', pad, none)
    assert nifmake.check(data, pad, none) == [] and not any(t.startswith('bhk') or t == 'BSXFlags' for t in nif.Nif(data).types)


def test_nifmake_hulls_and_refusals():
    """Convex hulls from loose corners; what check catches; what build refuses."""
    import nifmake
    cube = [(x, y, z) for x in (0, 70) for y in (0, 70) for z in (0, 70)] + [(35, 35, 35), (10, 20, 30)]
    planes, corners = nifmake.convex_planes(cube)
    assert len(planes) == 6 and len(corners) == 8                  # (corners inside are left out)
    core, hp, r = nifmake.hull(cube)
    assert abs(r - 0.05) < 1e-9 and all(abs(c - 0.05) < 1e-3 or abs(c - 0.95) < 1e-3 for p in core for c in p)
    thin = nifmake.hull(nifmake.solid_points(nifmake.box_solid(0, 0, 0, 100, 100, 2)))
    assert thin[2] < 0.05 / 4 * 2                                   # (a thin board draws in less)
    tip = nifmake.cone_solid(100, 0, 200)
    assert len(nifmake.convex_planes(nifmake.solid_points(tip))[0]) == 13
    for bad in ([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)], [(0, 0, 0), (1, 1, 1), (2, 2, 2)]):
        try:
            nifmake.convex_planes(bad)
            raise AssertionError('a flat solid was taken')
        except nifmake.MakeError:
            pass
    wall = nifmake.box(0, 0, 0, 100, 10, 200, 'x.dds')
    solids = [nifmake.box_solid(0, 0, 0, 100, 10, 200, 'stone')]
    data = nifmake.build('Wall', [wall], solids)
    assert nifmake.check(data, [wall], solids) == []
    assert any('texture' in w for w in nifmake.check(data, [dict(wall, tex='y.dds')], solids))
    assert any('where it was asked' in w for w in nifmake.check(data, [wall], [nifmake.box_solid(0, 0, 0, 100, 10, 260)]))
    assert any('collision read back' in w for w in nifmake.check(data, [wall], []))
    # a plane moved inwards: a core corner now lies outside it
    import nif
    n = nif.Nif(data)
    o = n.offsets[n.types.index('bhkConvexVerticesShape')]
    nv = struct.unpack_from('<I', data, o + 32)[0]
    bad = bytearray(data)
    d = struct.unpack_from('<f', bad, o + 40 + 16 * nv + 12)[0]
    struct.pack_into('<f', bad, o + 40 + 16 * nv + 12, d + 0.3)
    assert any("doesn't close" in w for w in nifmake.check(bytes(bad), [wall], solids))
    assert struct.unpack_from('<I', data, o)[0] == nifmake.MATERIALS['stone']
    for shapes in ([], [dict(wall, i=wall['i'] + [0, 1, 99])], [dict(wall, uv=[])], [dict(wall, tex='')],
                   [dict(wall, p=[float('nan')] + wall['p'][1:])]):
        try:
            nifmake.build('Bad', shapes)
            raise AssertionError('built %r' % shapes[:1])
        except nifmake.MakeError:
            pass
    try:
        nifmake.build('Bad', [wall], [{'box': (0, 0, 0, 1, 1, 1), 'material': 'cheese'}])
        raise AssertionError('an unknown material was taken')
    except nifmake.MakeError:
        pass


def test_nifmake_like_the_games():
    """Set beside one of the game's own plain statics with convex collision (the rolled rug): the same block order,
    collision object flags, body layout and settings, hull header (radius, properties) and plane convention."""
    import nif
    import nifmake
    from run import game
    gd = game()
    rug = gd.read_file('meshes\\clutter\\common\\rug02rolled.nif')
    g = nif.Nif(rug)
    wall = nifmake.box(0, 0, 0, 100, 100, 200, 'x.dds')
    ours = nifmake.build('Wall', [wall], [nifmake.box_solid(0, 0, 0, 100, 100, 200, 'carpet')])
    o = nif.Nif(ours)
    assert [t for t in g.types if t != 'NiAlphaProperty'] == o.types
    blk = lambda n, d, t: d[n.offsets[n.types.index(t)]:n.offsets[n.types.index(t)] + n.sizes[n.types.index(t)]]
    assert blk(g, rug, 'bhkCollisionObject')[4:6] == blk(o, ours, 'bhkCollisionObject')[4:6]
    gb, ob = blk(g, rug, 'bhkRigidBody'), blk(o, ours, 'bhkRigidBody')
    assert len(gb) == len(ob) == 250
    for at, size in ((4, 4), (12, 4), (16, 12), (28, 4), (36, 4), (48, 1), (164, 16), (180, 4), (184, 40), (224, 8), (244, 6)):
        assert gb[at:at + size] == ob[at:at + size], (at, gb[at:at + size].hex(), ob[at:at + size].hex())
    gh, oh = blk(g, rug, 'bhkConvexVerticesShape'), blk(o, ours, 'bhkConvexVerticesShape')
    assert gh[:32] == oh[:32]                                      # (carpet, radius 0.05, two empty properties)
    for d, n in ((rug, g), (ours, o)):
        pts, planes, r = nifmake._hull_block(d, n, n.types.index('bhkConvexVerticesShape'))
        worst = [max(sum(a * b for a, b in zip(pl[:3], q)) + pl[3] for q in pts) for pl in planes]
        assert all(abs(w + r) < 1e-4 for w in worst), worst      # (core corners exactly the radius inside each face)
    gs, os_ = blk(g, rug, 'BSLightingShaderProperty'), blk(o, ours, 'BSLightingShaderProperty')
    # (no name, type 0; then emissive, clamp, alpha, refraction, glossiness; spec strength and lighting (the rug's
    # specular colour is its own))
    assert len(gs) == len(os_) == 100 and gs[:8] == os_[:8] and gs[44:76] == os_[44:76] and gs[88:] == os_[88:]
    assert gs[16:20] == os_[16:20]                                 # (shader flags 1: specular, shadows)


def test_nifmake_translucent():
    import nifmake
    shape = dict(nifmake.box(0, 0, 0, 10, 10, 10, 'glass.dds'), see=0.4)
    assert not nifmake.check(nifmake.build('Glass', [shape]), [shape])

"""Import a model (gltf.py, meshtidy.py, meshlook.py, modelimport.py; Model Maker › Import…, the import_model tool's glb):
small hand-made .glb / .gltf files read with their nodes' transforms and pictures; a thin frame and a loose crumb taken
off, a dense shape reduced to a budget with its texture seams kept; a normal map baked the game's way (red along u,
green along v, down the picture); seamless pictures; hulls round many-faced corners closing; made into a temp plugin
(mesh, pictures, collision read back, a Static, the recipe opened again, the agent's tool) and saved. No game files
needed but for the Make. Temp folders only. Imported by tests/run.py."""
import json
import math
import os
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _png(w, h, rgba):
    import zlib
    raw = b''.join(b'\x00' + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))


def _blob(n=40, bumps=0.06, seam=False):
    """A lumpy upright capsule (Y-up, about 2 tall), n rings: a picture-to-3D model's kind of shape. seam: texture
    coordinates wrapped round it, the corners along u = 0/1 doubled (a seam)."""
    P, T, UV = [], [], []
    rings, around = n, 2 * n
    idx = {}
    for i in range(rings + 1):
        th = math.pi * i / rings
        for j in range(around + (1 if seam else 0)):
            ph = 2 * math.pi * j / around
            r = 0.4 * (1 + bumps * math.sin(5 * ph) * math.sin(4 * th)) * (math.sin(th) if 0 < i < rings else 0)
            idx[i, j] = len(P) // 3
            P += [r * math.cos(ph), 1 - math.cos(th), -r * math.sin(ph)]
            UV += [j / around, i / rings]
    w = around + (1 if seam else 0)
    for i in range(rings):
        for j in range(around):
            a, b = idx[i, j], idx[i + 1, j]
            c, d = idx[i + 1, (j + 1) % w if not seam else j + 1], idx[i, (j + 1) % w if not seam else j + 1]
            T += [a, b, c, a, c, d]
    return {'p': P, 'i': T, 'uv': UV}


def _with_frame_and_crumb(m):
    """A thin flat frame behind the shape (as Hunyuan3D's output had: bars as many triangles as a part of the model,
    so only their thinness tells them apart) and a loose crumb."""
    P, T = list(m['p']), list(m['i'])

    def box(x0, y0, z0, x1, y1, z1, div=1):
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        for axis in range(3):
            for side in (0, 1):
                a, b = [k for k in range(3) if k != axis]
                base = len(P) // 3
                for i in range(div + 1):
                    for j in range(div + 1):
                        q = [0.0, 0.0, 0.0]
                        q[axis] = hi[axis] if side else lo[axis]
                        q[a] = lo[a] + (hi[a] - lo[a]) * i / div
                        q[b] = lo[b] + (hi[b] - lo[b]) * j / div
                        P.extend(q)
                for i in range(div):
                    for j in range(div):
                        c0 = base + i * (div + 1) + j
                        quad = (c0, c0 + div + 1, c0 + div + 2, c0 + 1)
                        if (axis == 1) == bool(side):
                            quad = quad[::-1]
                        T.extend((quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]))
    t = 0.012                       # (the frame's sheet: thinner than 2 % of the model's size)
    box(-1.0, 0.0, -0.5, 1.0, 0.06, -0.5 + t, 12)
    box(-1.0, 1.94, -0.5, 1.0, 2.0, -0.5 + t, 12)
    box(-1.0, 0.0, -0.5, -0.94, 2.0, -0.5 + t, 12)
    box(0.94, 0.0, -0.5, 1.0, 2.0, -0.5 + t, 12)
    box(0.8, 1.5, 0.3, 0.84, 1.54, 0.34)            # a loose crumb
    return {'p': P, 'i': T}


def test_gltf_reads_glb_and_gltf():
    import gltf
    # a .glb: two shapes (one with texture coordinates and an embedded picture), read back as written
    cube = {'p': [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], 'i': [0, 1, 2, 0, 2, 3], 'uv': [0, 0, 1, 0, 1, 1, 0, 1],
            'material': 0}
    pic = _png(2, 2, bytes([255, 0, 0, 255] * 4))
    data = gltf.write_glb([cube, {'p': [0, 0, 1, 1, 0, 1, 0, 1, 1], 'i': [0, 1, 2]}], [pic], [{'image': 0}])
    got = gltf.read(data)
    assert len(got['shapes']) == 2 and got['shapes'][0]['i'] == [0, 1, 2, 0, 2, 3]
    assert got['shapes'][0]['uv'] == [0, 0, 1, 0, 1, 1, 0, 1] and got['shapes'][1].get('uv') is None
    assert got['materials'][0]['image'] == 0 and got['images'][0]['kind'] == 'png'
    w, h, px = gltf.picture_rgba(got['images'][0])
    assert (w, h) == (2, 2) and px[:4] == bytes([255, 0, 0, 255])
    # Y-up made Z-up, its front (+Z) facing -Y
    assert gltf.to_skyrim([1, 2, 3]) == [1, -3, 2]
    # a .gltf: its buffer in a .bin beside it, a node moved, turned 90 degrees about Y and scaled, under a parent
    # that's mirrored (the winding turned back so the faces still face out)
    blob = struct.pack('<9f', 0, 0, 0, 1, 0, 0, 0, 1, 0) + struct.pack('<3H', 0, 1, 2) + b'\0\0'
    s = math.sqrt(0.5)
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'children': [1], 'scale': [1, 1, -1]},
                     {'mesh': 0, 'translation': [10, 0, 0], 'rotation': [0, s, 0, s], 'scale': [2, 2, 2]}],
           'meshes': [{'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1}]}],
           'buffers': [{'uri': 'tri.bin', 'byteLength': len(blob)}],
           'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': 36}, {'buffer': 0, 'byteOffset': 36, 'byteLength': 6}],
           'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 3, 'type': 'VEC3'},
                         {'bufferView': 1, 'componentType': 5123, 'count': 3, 'type': 'SCALAR'}]}
    text = json.dumps(doc).encode()
    try:
        gltf.read(text)
        raise AssertionError('read without its .bin')
    except gltf.GltfError as e:
        assert 'tri.bin' in str(e)
    got = gltf.read(text, {'tri.bin': blob}.get)['shapes'][0]
    p = [round(v, 5) for v in got['p']]
    # (1, 0, 0) scaled 2, turned 90 about Y -> (0, 0, -2), moved +10 x -> (10, 0, -2), mirrored z -> (10, 0, 2)
    assert p[3:6] == [10, 0, 2] and p[6:9] == [10, 2, 0], p
    assert got['i'] == [0, 2, 1]                        # (mirrored: the winding turned back)
    # a compressed model is refused with what to do
    doc['extensionsRequired'] = ['KHR_draco_mesh_compression']
    try:
        gltf.read(json.dumps(doc).encode(), {'tri.bin': blob}.get)
        raise AssertionError('read a Draco model')
    except gltf.GltfError as e:
        assert 'without mesh compression' in str(e)
    for bad in (b'glTF\x01\0\0\0', b'hello', b''):
        try:
            gltf.read(bad)
            raise AssertionError('read %r' % bad)
        except gltf.GltfError:
            pass


def test_meshtidy_frame_crumb_and_reduce():
    import gltf
    import meshtidy
    shape = _blob(48)
    m = _with_frame_and_crumb(shape)
    m['p'] = gltf.to_skyrim(m['p'])
    n0 = meshtidy.triangles(m)
    assert [len(p) > 1000 for p in meshtidy.pieces(m)] == [True, True, False]    # (the shape, the frame, a crumb)
    m, loose = meshtidy.drop_loose(m)
    assert loose == 1
    b = meshtidy.bounds(m['p'])
    m, thin = meshtidy.drop_thin(m, max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) * 0.02)
    b = meshtidy.bounds(m['p'])
    assert thin > 0 and b[3] - b[0] < 0.95 and b[5] - b[2] > 1.9, b    # (the frame's 2 across gone; 2 tall kept)
    assert meshtidy.triangles(m) >= meshtidy.triangles(shape) - 30 and meshtidy.triangles(m) < n0
    # stood on the ground at its middle, 150 tall
    k = meshtidy.place(m, height=150)
    b = meshtidy.bounds(m['p'])
    assert abs(b[2]) < 1e-6 and abs(b[5] - 150) < 1e-6 and abs(b[0] + b[3]) < 1e-6 and k > 70
    # reduced: to the budget, its outline kept, every edge still between two triangles (a closed shape stays closed)
    t = time.time()
    low = meshtidy.reduce(m, 1000)
    secs = time.time() - t
    assert 900 <= meshtidy.triangles(low) <= 1000 and secs < 30, (meshtidy.triangles(low), secs)
    lb = meshtidy.bounds(low['p'])
    assert all(abs(x - y) < 4 for x, y in zip(lb, b)), (lb, b)
    place, _n = meshtidy.weld(low)
    edges = {}
    for i in range(0, len(low['i']), 3):
        g = [place[x] for x in low['i'][i:i + 3]]
        for j in range(3):
            e = tuple(sorted((g[j], g[(j + 1) % 3])))
            edges[e] = edges.get(e, 0) + 1
    assert set(edges.values()) == {2}, set(edges.values())


def test_meshtidy_reduce_keeps_seams():
    import meshtidy
    m = _blob(40, seam=True)
    low = meshtidy.reduce(m, 800)
    assert meshtidy.triangles(low) <= 800
    orig = {(m['uv'][2 * k], m['uv'][2 * k + 1]) for k in range(len(m['p']) // 3)}
    assert all((low['uv'][2 * k], low['uv'][2 * k + 1]) in orig for k in range(len(low['p']) // 3))   # (never made up)
    # the seam's corners are still there twice, u 0 on one side and 1 on the other, and no triangle spans it
    us = {}
    for k in range(len(low['p']) // 3):
        key = (round(low['p'][3 * k], 6), round(low['p'][3 * k + 1], 6), round(low['p'][3 * k + 2], 6))
        us.setdefault(key, set()).add(low['uv'][2 * k])
    doubled = [v for v in us.values() if v >= {0.0, 1.0}]
    assert len(doubled) >= 3, len(doubled)
    for i in range(0, len(low['i']), 3):
        u = [low['uv'][2 * x] for x in low['i'][i:i + 3]]
        assert max(u) - min(u) < 0.5, u


def test_meshlook_normal_map_the_games_way():
    """A flat square (low) baked from a square with a round bump (high): red grows to the bump's right (u), green
    below it (v, down the picture: DirectX's, as the game's and the Render Window's), flat elsewhere."""
    import meshlook
    n = 80
    P, T = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -50 + 100 * i / n, -50 + 100 * j / n
            P += [x, y, 8 * math.exp(-(x * x + y * y) / 200.0)]
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            T += [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]
    high = {'p': P, 'i': T}
    low = {'p': [-50, -50, 0, 50, -50, 0, 50, 50, 0, -50, 50, 0], 'i': [0, 1, 2, 0, 2, 3]}
    at = meshlook.atlas(low, 64, pad=2)
    col, nrm = meshlook.bake(at, high, 64)

    def px(x, y):
        """The normal map's pixel over the world point (x, y)."""
        # (the chart from above: u along +x, v along -y (down the picture is south))
        us = [at['uv'][2 * k] for k in range(4)]
        vs = [at['uv'][2 * k + 1] for k in range(4)]
        u = min(us) + (x + 50) / 100 * (max(us) - min(us))
        v = min(vs) + (50 - y) / 100 * (max(vs) - min(vs))
        o = 4 * (int(v * 64) * 64 + int(u * 64))
        return nrm[o], nrm[o + 1], nrm[o + 2]
    flat = px(-40, 40)
    assert all(abs(a - b) <= 6 for a, b in zip(flat, (128, 128, 255))), flat
    west, east = px(-12, 0), px(12, 0)          # (west of the top the surface faces west: red low; east: high)
    assert west[0] < 110 < 146 < east[0], (west, east)
    north, south = px(0, 12), px(0, -12)        # (north faces north = up the picture = against v: green low)
    assert north[1] < 110 < 146 < south[1], (north, south)
    assert all(a == 255 for a in col[3::4])


def test_meshlook_atlas_packing_edges_and_crevices():
    """The picture well used and no two charts overlapping; a box's corners shade sharp; a groove painted darker."""
    import meshlook
    import meshtidy
    m = _blob(30, bumps=0.2)
    meshtidy.place(m, height=150)
    low = meshtidy.reduce(m, 1200)
    at = meshlook.atlas(low, 512)
    assert at['fill'] >= 0.6, at['fill']               # (the totem's 4,000 triangles: 0.79)
    box = {}
    for t, c in enumerate(at['tchart']):
        for x in at['i'][3 * t:3 * t + 3]:
            u, v = at['uv'][2 * x] * 512, at['uv'][2 * x + 1] * 512
            b = box.setdefault(c, [1e9, 1e9, -1e9, -1e9])
            b[0], b[1], b[2], b[3] = min(b[0], u), min(b[1], v), max(b[2], u), max(b[3], v)
    bs = list(box.values())
    assert all(0 <= b[0] and b[2] <= 512 and 0 <= b[1] and b[3] <= 512 for b in bs)
    assert not any(a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01
                   for i, a in enumerate(bs) for b in bs[i + 1:])
    # a box: every corner's normal is its own face's (the sides split where the picture does)
    P = [x for z in (0, 1) for y in (0, 1) for x0 in (0, 1) for x in (x0 * 10, y * 10, z * 10)]
    T = []
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        a, b, c, d = f
        T += [a, b, c, a, c, d]
    cube = meshlook.atlas({'p': P, 'i': T}, 64)
    for t in range(len(cube['i']) // 3):
        A, B, C = (cube['p'][3 * x:3 * x + 3] for x in cube['i'][3 * t:3 * t + 3])
        fn = meshlook._unit(meshlook._cross(meshlook._sub(B, A), meshlook._sub(C, A)))
        for x in cube['i'][3 * t:3 * t + 3]:
            assert meshlook._dot(fn, cube['n'][3 * x:3 * x + 3]) > 0.999
    # a flat square with a groove cut across it: the groove's pixels darker than the flat
    n = 60
    HP, HT = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -50 + 100 * i / n, -50 + 100 * j / n
            HP += [x, y, -4 * math.exp(-(x * x) / 8.0)]
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            HT += [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]
    sq = meshlook.atlas({'p': [-50, -50, 0, 50, -50, 0, 50, 50, 0, -50, 50, 0], 'i': [0, 1, 2, 0, 2, 3]}, 64)
    col, _nrm = meshlook.bake(sq, {'p': HP, 'i': HT}, 64, colour=(0.6, 0.6, 0.6), crevices=1.0)
    us = [sq['uv'][2 * k] for k in range(4)]
    vs = [sq['uv'][2 * k + 1] for k in range(4)]
    at_ = lambda x, y: col[4 * (int((min(vs) + (50 - y) / 100 * (max(vs) - min(vs))) * 64) * 64 +
                                 int((min(us) + (x + 50) / 100 * (max(us) - min(us))) * 64))]
    assert at_(0, 10) < at_(-35, 10) - 25, (at_(0, 10), at_(-35, 10))
    # (a texture's pattern at strength 0: its average colour all over; at 1, its pattern)
    check = (8, 8, bytes(v for y in range(8) for x in range(8) for v in ((250,) * 3 if (x + y) % 2 else (10,) * 3) + (255,)))
    even = meshlook.bake(sq, {'p': HP, 'i': HT}, 64, texture=check, tex_units=10, crevices=0.0, strength=0.0)[0]
    full = meshlook.bake(sq, {'p': HP, 'i': HT}, 64, texture=check, tex_units=10, crevices=0.0, strength=1.0)[0]
    assert max(even[0::4]) - min(even[0::4]) <= 1 and abs(even[0] - 130) <= 2, (min(even[0::4]), max(even[0::4]))
    assert max(full[0::4]) - min(full[0::4]) > 200
    flat = meshlook.bake(sq, {'p': HP, 'i': HT}, 64, colour=(0.6, 0.6, 0.6), crevices=0.0)[0]
    assert flat[0::4][:64 * 64].count(153) > 0.9 * sum(1 for v in col[3::4] if v)


def test_meshlook_seamless_and_normal_from_picture():
    import random
    import meshlook
    rnd = random.Random(3)
    w = h = 32
    # (a picture that doesn't repeat: brighter to the right and down, a little grain)
    px = bytes(v for y in range(h) for x in range(w) for v in (
        min(255, x * 6 + rnd.randrange(8)), min(255, y * 6 + rnd.randrange(8)), 100, 255))
    out = meshlook.seamless(w, h, px, 0.3)

    def jump(p):        # (mean colour change across the repeat's join, both ways)
        d = 0
        for y in range(h):
            d += sum(abs(p[4 * (y * w) + c] - p[4 * (y * w + w - 1) + c]) for c in range(2))
        for x in range(w):
            d += sum(abs(p[4 * x + c] - p[4 * ((h - 1) * w + x) + c]) for c in range(2))
        return d / (2 * w * 2)

    def step(p):        # (the biggest mean change between neighbouring columns or rows inside)
        cols = max(sum(abs(p[4 * (y * w + x) + c] - p[4 * (y * w + x + 1) + c]) for y in range(h) for c in range(2))
                   for x in range(w - 1)) / (h * 2)
        rows = max(sum(abs(p[4 * (y * w + x) + c] - p[4 * ((y + 1) * w + x) + c]) for x in range(w) for c in range(2))
                   for y in range(h - 1)) / (w * 2)
        return max(cols, rows)
    assert jump(px) > 80 and jump(out) <= step(out) + 1, (jump(px), jump(out), step(out))
    flat = meshlook.normal_from_picture(8, 8, bytes([90, 90, 90, 255] * 64))
    assert flat[:3] == bytes([127, 127, 255]) or flat[:3] == bytes([128, 128, 255]), flat[:4]
    # brighter to the right: the surface rises that way, so it faces left (red low)
    ramp = bytes(v for y in range(8) for x in range(8) for v in (x * 30, x * 30, x * 30, 255))
    assert meshlook.normal_from_picture(8, 8, ramp, wrap=False)[4 * 27] < 100
    assert meshlook.flip_green(bytes([1, 2, 3, 4])) == bytes([1, 253, 3, 4])


def test_nifmake_hull_round_many_faced_corners():
    import meshlook
    import meshtidy
    import nifmake
    m = _blob(24, bumps=0.15)
    meshtidy.place(m, height=150)
    solids = meshlook.hulls(m['p'], 2, 'stone')
    assert len(solids) == 2 and all(4 <= len(s['points']) <= 40 for s in solids)
    shape = {'p': m['p'], 'i': m['i'], 'uv': m['uv'], 'tex': 'textures\\x\\y.dds'}
    data = nifmake.build('Blob', [shape], solids)
    assert nifmake.check(data, [shape], solids) == []
    # (a cone's tip still made the old way: Model Maker's solids unchanged)
    tip = nifmake.cone_solid(100, 0, 200)
    assert nifmake._closes(*nifmake.hull(nifmake.solid_points(tip)))


def test_modelimport_make_into_plugin():
    import agenttools
    import assets
    import edits
    import espwrite
    import gamedata
    import gltf
    import havok
    import home
    import modelimport
    import modelserve
    import nif
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-modelimport-')
    keep = (assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED,
            server.keep_recovery)
    assets.STAGE, assets.MADE = os.path.join(out, 'stage'), os.path.join(out, 'imported.json')
    home.BACKUPS, home.HOME = os.path.join(out, 'backups'), out
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'ImportTest.esp'
    # (Make keeps a recovery copy, as every change does: at server.RECOVERY, fixed to the real home when the server
    # module was read; never written from a test)
    server.keep_recovery = lambda force=False: None
    bs = chr(92)
    try:
        # an AI tool's kind of model: shape only, a frame round it, ~9,000 triangles
        m = _with_frame_and_crumb(_blob(48))
        glb = gltf.write_glb([m], generator='ComfyUI')
        path = os.path.join(out, 'totem.glb')
        with open(path, 'wb') as f:
            f.write(glb)
        info = modelimport.open_model({'path': path})
        assert info['ai'] and not info['own_look'] and info['suggest']['thin'] > 0 and info['suggest']['height'] == 150
        src = modelimport._source(info['token'])
        opts = dict(info['suggest'], budget=1200, texture='textures' + bs + 'architecture' + bs + 'farmhouse' + bs + 'thatch02.dds',
                    size=512)
        pv = modelimport.run(src, opts, preview=True)
        assert pv['after'] <= 1200 and pv['before'] > 9000 and pv['note']['thin'] > 0 and pv['note']['loose'] == 1
        assert pv['normal'] == 'baked from the full model' and len(pv['solids']) == 1
        assert server.ED.meta.get('$assets') is None                     # (a preview keeps nothing)
        try:
            modelimport.make_now(src, dict(opts, name='1 bad'))
            raise AssertionError('took a bad name')
        except ValueError:
            pass
        got = modelimport.make_now(src, dict(opts, name='MarshTotem'))
        assert got['model'] == 'ImportTest' + bs + 'MarshTotem.nif' and got['edid'] == 'MarshTotem'
        assert got['collision_read_back'] == 1 and got['tris'] <= 1200
        data = assets.staged('meshes' + bs + got['model'])
        drawn = nif.mesh_from_nif(data)
        assert len(drawn) == 1 and len(drawn[0]['i']) // 3 == got['tris']
        assert drawn[0]['tex'].lower() == ('textures' + bs + 'importtest' + bs + 'marshtotem.dds')
        b = got['bounds']
        assert abs(b[2]) < 0.5 and abs(b[5] - 150) < 1 and b[3] - b[0] < 100     # (on the ground, 150 tall, no frame)
        body = havok.collision(data)['bodies']
        assert len(body) == 1 and body[0]['layer'] == 1 and body[0]['motion'] == havok.MO_FIXED
        for t in got['textures']:
            assert assets.staged(t)[:4] == b'DDS '
        have = {x.lower() for x in server.ED.meta['$assets']}
        assert all(t.lower() in have for t in got['textures'] + ['meshes' + bs + got['model']])
        e = server.ED.records['%' + got['key']]
        assert e['MODL']['path'] == got['model'] and len(e['MODL']['obnd']) == 6
        # Model Maker's Made here lists it; opened again from the file kept with its recipe, with its settings
        assert [r['name'] for r in modelserve.recipes()] == ['MarshTotem'] and modelserve.recipes()[0]['kind'] == 'import'
        again = modelimport.reopen({'name': 'MarshTotem'})
        assert again['token'] == info['token'] and again['settings']['budget'] == 1200
        n = len(server.ED.records)
        re = modelimport.make_now(src, dict(opts, name='MarshTotem', height=200))
        assert re['key'] == got['key'] and re.get('again') and len(server.ED.records) == n
        # a model with its own texture coordinates and picture keeps them; its normal map is made from the picture
        own = _blob(20, seam=True)
        own['material'] = 0
        pic = _png(16, 16, bytes(v for k in range(256) for v in (k % 16 * 16, 90, 40, 255)))
        p2 = os.path.join(out, 'own.glb')
        with open(p2, 'wb') as f:
            f.write(gltf.write_glb([own], [pic], [{'image': 0}]))
        i2 = modelimport.open_model({'path': p2})
        assert i2['own_look'] and i2['suggest']['thin'] == 0
        o2 = modelimport.make_now(modelimport._source(i2['token']), dict(i2['suggest'], name='OwnLook', record=False))
        assert o2['look'] == 'its own pictures' and o2['normal'] == 'made from its picture' and o2['key'] is None
        assert [t.split(bs)[-1] for t in o2['textures']] == ['OwnLook.dds', 'OwnLook_n.dds']
        # a picture made seamless with its normal map, kept as the plugin's texture
        tx = modelimport.keep_texture(pic, 'ImportTest', 'MarshStone', seamless=True)
        assert tx['texture'] == 'textures' + bs + 'ImportTest' + bs + 'MarshStone.dds' and tx['normal'].endswith('_n.dds')
        # the agent's tool: try_only keeps nothing; then made, with a picture laid on and two solids
        class Agent:
            srv = server
        n = len(server.ED.records)
        tried = agenttools.x_import_model(Agent(), glb=path, triangles=800, try_only=True)
        assert tried['triangles'][2] <= 800 and len(server.ED.records) == n and 'name' in tried['use']
        pp = os.path.join(out, 'stone.png')
        with open(pp, 'wb') as f:
            f.write(pic)
        made = agenttools.x_import_model(Agent(), glb=path, name='MarshTotemB', height=180, triangles=900, picture=pp,
                                         solids=2, picture_size=512)
        assert made['solids'] == 2 and made['collision_read_back'] == 2 and made['key'] and 'place_objects' in made['use']
        assert abs(made['bounds'][5] - 180) < 1
        tex = agenttools.x_import_texture(Agent(), pp, name='MarshStone2', seamless=True, normal_map=True)
        assert tex['normal'].endswith('MarshStone2_n.dds')
        # saved: the Statics carry their models
        espwrite.Writer(g, server.ED, 'ImportTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'ImportTest.esp')])
        try:
            by = {g2.edid(f): f for f in g2.forms if f >> 24 == len(g2.plugins) - 1}
            for edid in ('MarshTotem', 'MarshTotemB'):
                i, rec = g2.forms[by[edid]]
                f = g2.plugins[i].fields(rec)
                assert rec.tag == 'STAT' and f['MODL'].rstrip(b'\0').decode().lower() == ('importtest' + bs + edid + '.nif').lower()
        finally:
            for p in g2.plugins:
                p.close()
    finally:
        (assets.STAGE, assets.MADE, home.BACKUPS, home.HOME, server.ACTIVE, server.NEW_NAME, server.ED,
         server.keep_recovery) = keep

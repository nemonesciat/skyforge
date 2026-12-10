"""Reads glTF 2.0 models (.glb, or .gltf with its .bin and pictures) as AI tools (Hunyuan3D, Meshy, Tripo), Blender and
most 3D programs write them: every triangle mesh in the default scene with its node's place, turn and scale applied,
positions, normals, texture coordinates, corner colours, and each material's colour and normal-map pictures (PNG or
JPEG bytes as they were stored). Standard library only.

glTF is Y-up, metres, with a model's front facing +Z; `read` gives it as it is in the file. `to_skyrim` turns it Z-up
with its front facing -Y (towards the Creation Kit's camera as a new object first shows), which keeps a triangle's
corners anticlockwise seen from outside, as glTF and Skyrim both have them.

Texture coordinates: glTF's (0, 0) is the picture's top left, as DirectX's and the game's are: they're kept as stored."""
import base64
import json
import math
import struct

MAGIC = 0x46546C67            # 'glTF'
_COMP = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
_WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
_NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


class GltfError(ValueError):
    pass


def _split_glb(data):
    if len(data) < 20:
        raise GltfError('The .glb is too short to hold a model.')
    magic, version, length = struct.unpack_from('<III', data, 0)
    if magic != MAGIC:
        raise GltfError('That isn\'t a .glb (binary glTF) file.')
    if version != 2:
        raise GltfError('Only glTF 2.0 is read (this file is version %d).' % version)
    p, doc, binary = 12, None, b''
    while p + 8 <= min(length, len(data)):
        n, kind = struct.unpack_from('<II', data, p)
        body = data[p + 8:p + 8 + n]
        if kind == 0x4E4F534A:            # JSON
            doc = json.loads(bytes(body).rstrip(b' \0\t\r\n').decode('utf-8'))
        elif kind == 0x004E4942 and not binary:          # BIN
            binary = bytes(body)
        p += 8 + n + (-n % 4)
    if doc is None:
        raise GltfError('The .glb has no JSON part.')
    return doc, binary


def _uri_bytes(uri, sidecar):
    if uri.startswith('data:'):
        head, _, body = uri.partition(',')
        return base64.b64decode(body) if ';base64' in head else body.encode('latin-1')
    if sidecar is None:
        raise GltfError('The model keeps %s in a file of its own: choose that file with the .gltf.' % uri)
    got = sidecar(uri)
    if got is None:
        raise GltfError('The model needs %s beside it: choose that file with the .gltf.' % uri)
    return got


def _mat_mul(a, b):
    """4 x 4 column-major (glTF's order) a * b."""
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def _node_matrix(nd):
    if 'matrix' in nd:
        return [float(x) for x in nd['matrix']]
    tx, ty, tz = nd.get('translation', (0, 0, 0))
    qx, qy, qz, qw = nd.get('rotation', (0, 0, 0, 1))
    sx, sy, sz = nd.get('scale', (1, 1, 1))
    r = [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy + qz * qw), 2 * (qx * qz - qy * qw),
         2 * (qx * qy - qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz + qx * qw),
         2 * (qx * qz + qy * qw), 2 * (qy * qz - qx * qw), 1 - 2 * (qx * qx + qy * qy)]
    return [r[0] * sx, r[1] * sx, r[2] * sx, 0, r[3] * sy, r[4] * sy, r[5] * sy, 0,
            r[6] * sz, r[7] * sz, r[8] * sz, 0, tx, ty, tz, 1]


class _Reader:
    def __init__(self, doc, binary, sidecar):
        self.doc, self.binary, self.sidecar = doc, binary, sidecar
        self._buffers = {}

    def buffer(self, i):
        if i not in self._buffers:
            b = self.doc['buffers'][i]
            if 'uri' in b:
                self._buffers[i] = _uri_bytes(b['uri'], self.sidecar)
            else:
                self._buffers[i] = self.binary
        return self._buffers[i]

    def view(self, i):
        v = self.doc['bufferViews'][i]
        buf = self.buffer(v['buffer'])
        o = v.get('byteOffset', 0)
        return buf, o, v.get('byteLength', len(buf) - o), v.get('byteStride')

    def accessor(self, i):
        """The accessor's values, flat (count x width), as floats (normalized integers scaled to 0..1 / -1..1) or ints."""
        a = self.doc['accessors'][i]
        fmt, size = _COMP[a['componentType']]
        width, count = _WIDTH[a['type']], a['count']
        if 'bufferView' in a:
            buf, o, _n, stride = self.view(a['bufferView'])
            o += a.get('byteOffset', 0)
            elem = size * width
            if not stride or stride == elem:
                need = o + elem * count
                if need > len(buf):
                    raise GltfError('An accessor runs past the end of its buffer.')
                vals = list(struct.unpack_from('<%d%s' % (width * count, fmt), buf, o))
            else:
                one = struct.Struct('<%d%s' % (width, fmt))
                vals = []
                for k in range(count):
                    vals.extend(one.unpack_from(buf, o + k * stride))
        else:
            vals = [0] * (width * count)
        sp = a.get('sparse')
        if sp:
            ifmt, isz = _COMP[sp['indices']['componentType']]
            buf, o, _n, _s = self.view(sp['indices']['bufferView'])
            idx = struct.unpack_from('<%d%s' % (sp['count'], ifmt), buf, o + sp['indices'].get('byteOffset', 0))
            buf, o, _n, _s = self.view(sp['values']['bufferView'])
            sv = struct.unpack_from('<%d%s' % (sp['count'] * width, fmt), buf, o + sp['values'].get('byteOffset', 0))
            for k, ix in enumerate(idx):
                vals[ix * width:(ix + 1) * width] = sv[k * width:(k + 1) * width]
        if a.get('normalized') and a['componentType'] in _NORM:
            top = _NORM[a['componentType']]
            vals = [max(-1.0, v / top) for v in vals]
        elif a['componentType'] == 5126:
            pass
        return vals

    def image(self, i):
        im = self.doc['images'][i]
        if 'bufferView' in im:
            buf, o, n, _s = self.view(im['bufferView'])
            data = bytes(buf[o:o + n])
        else:
            data = _uri_bytes(im['uri'], self.sidecar)
        kind = 'png' if data[:8] == b'\x89PNG\r\n\x1a\n' else 'jpeg' if data[:2] == b'\xff\xd8' else \
            'webp' if data[8:12] == b'WEBP' else 'other'
        return {'name': im.get('name') or im.get('uri') or 'image%d' % i, 'kind': kind, 'data': data}


def _texture_image(doc, info):
    if not info or 'index' not in info:
        return None
    t = doc.get('textures', [])[info['index']]
    src = t.get('source')
    for ext in ('EXT_texture_webp', 'KHR_texture_basisu', 'MSFT_texture_dds'):
        if src is None and ext in t.get('extensions', {}):
            src = t['extensions'][ext].get('source')
    return src


def read(data, sidecar=None):
    """A .glb's or .gltf's bytes -> {shapes: [{p, i, n, uv, c, material}], materials: [{name, colour, image, normal,
    alpha, cut, double}], images: [{name, kind, data}], generator}. Positions are as the file has them (Y-up) with each
    node's transform applied. sidecar(uri) -> bytes of a file a .gltf names (None: not given). Shapes without
    triangles (points, lines) are left out; triangle strips and fans are made plain triangles."""
    if data[:4] == b'glTF':
        doc, binary = _split_glb(data)
    else:
        try:
            doc = json.loads(data.decode('utf-8-sig'))
        except (UnicodeDecodeError, ValueError):
            raise GltfError('That isn\'t a glTF model (.glb or .gltf).')
        binary = b''
        if not isinstance(doc, dict) or 'asset' not in doc:
            raise GltfError('That isn\'t a glTF model (.glb or .gltf).')
    ver = str(doc.get('asset', {}).get('version', '2.0'))
    if not ver.startswith('2'):
        raise GltfError('Only glTF 2.0 is read (this file is version %s).' % ver)
    for ext in doc.get('extensionsRequired', []):
        if ext in ('KHR_draco_mesh_compression', 'EXT_meshopt_compression'):
            raise GltfError('The model is compressed (%s): export it again without mesh compression.' % ext)
    rd = _Reader(doc, binary, sidecar)
    mats = []
    for m in doc.get('materials', []):
        pbr = m.get('pbrMetallicRoughness', {})
        mats.append({'name': m.get('name') or '', 'colour': [float(x) for x in pbr.get('baseColorFactor', (1, 1, 1, 1))],
                     'image': _texture_image(doc, pbr.get('baseColorTexture')),
                     'normal': _texture_image(doc, m.get('normalTexture')),
                     'alpha': m.get('alphaMode', 'OPAQUE'), 'cut': float(m.get('alphaCutoff', 0.5)),
                     'double': bool(m.get('doubleSided'))})
    shapes = []
    nodes = doc.get('nodes', [])
    scenes = doc.get('scenes', [])
    if scenes:
        roots = scenes[doc.get('scene', 0)].get('nodes', [])
    else:
        kids = {c for nd in nodes for c in nd.get('children', [])}
        roots = [k for k in range(len(nodes)) if k not in kids]
    I4 = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    stack = [(r, I4) for r in roots]
    seen = 0
    while stack:
        ni, parent = stack.pop()
        seen += 1
        if seen > 100000:
            raise GltfError('The model\'s nodes loop into each other.')
        nd = nodes[ni]
        M = _mat_mul(parent, _node_matrix(nd))
        for c in nd.get('children', []):
            stack.append((c, M))
        if 'mesh' in nd:
            for prim in doc['meshes'][nd['mesh']].get('primitives', []):
                s = _primitive(rd, prim, M)
                if s:
                    shapes.append(s)
    if not shapes:
        raise GltfError('The model has no triangles.')
    images = [rd.image(k) for k in range(len(doc.get('images', [])))]
    return {'shapes': shapes, 'materials': mats, 'images': images,
            'generator': str(doc.get('asset', {}).get('generator', ''))}


def _primitive(rd, prim, M):
    mode = prim.get('mode', 4)
    if mode not in (4, 5, 6):
        return None
    at = prim.get('attributes', {})
    if 'POSITION' not in at:
        return None
    if 'KHR_draco_mesh_compression' in prim.get('extensions', {}):
        raise GltfError('The model is Draco-compressed: export it again without mesh compression.')
    pos = rd.accessor(at['POSITION'])
    n = len(pos) // 3
    idx = rd.accessor(prim['indices']) if 'indices' in prim else list(range(n))
    if mode == 5:
        idx = [x for k in range(len(idx) - 2) for x in ((idx[k], idx[k + 1], idx[k + 2]) if k % 2 == 0
                                                         else (idx[k + 1], idx[k], idx[k + 2]))]
    elif mode == 6:
        idx = [x for k in range(1, len(idx) - 1) for x in (idx[0], idx[k], idx[k + 1])]
    idx = idx[:len(idx) - len(idx) % 3]
    if idx and (max(idx) >= n or min(idx) < 0):
        raise GltfError('A triangle names a corner the model doesn\'t have.')
    # (the node's transform: positions by the whole matrix, normals by its turn; a mirrored node flips the winding)
    m = M
    P = []
    for k in range(n):
        x, y, z = pos[3 * k:3 * k + 3]
        P += [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13],
              m[2] * x + m[6] * y + m[10] * z + m[14]]
    det = (m[0] * (m[5] * m[10] - m[9] * m[6]) - m[4] * (m[1] * m[10] - m[9] * m[2]) + m[8] * (m[1] * m[6] - m[5] * m[2]))
    if det < 0:
        idx = [x for k in range(0, len(idx), 3) for x in (idx[k], idx[k + 2], idx[k + 1])]
    out = {'p': P, 'i': idx, 'material': prim.get('material')}
    if 'NORMAL' in at:
        nm = rd.accessor(at['NORMAL'])
        N = []
        for k in range(n):
            x, y, z = nm[3 * k:3 * k + 3]
            v = (m[0] * x + m[4] * y + m[8] * z, m[1] * x + m[5] * y + m[9] * z, m[2] * x + m[6] * y + m[10] * z)
            ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
            N += [v[0] / ln, v[1] / ln, v[2] / ln]
        out['n'] = N
    if 'TEXCOORD_0' in at:
        out['uv'] = rd.accessor(at['TEXCOORD_0'])
    if 'COLOR_0' in at:
        c = rd.accessor(at['COLOR_0'])
        acc = rd.doc['accessors'][at['COLOR_0']]
        if acc['componentType'] in _NORM and not acc.get('normalized'):
            top = _NORM[acc['componentType']]
            c = [v / top for v in c]
        if acc['type'] == 'VEC3':
            c = [x for k in range(n) for x in (c[3 * k], c[3 * k + 1], c[3 * k + 2], 1.0)]
        out['c'] = [min(1.0, max(0.0, v)) for v in c]
    return out


def to_skyrim(p):
    """Y-up (glTF) positions or normals -> Z-up, the model's front (+Z) facing -Y: (x, y, z) -> (x, -z, y)."""
    out = [0.0] * len(p)
    out[0::3] = p[0::3]
    out[1::3] = [-v for v in p[2::3]]
    out[2::3] = p[1::3]
    return out


def picture_rgba(img):
    """(w, h, RGBA bytes rows from the top) of a model's picture: PNG always (standard library); JPEG and WebP only with
    Pillow installed (else a GltfError saying so)."""
    if img['kind'] == 'png':
        import agenttools
        return agenttools.png_rgba(img['data'])
    try:
        import io
        from PIL import Image
    except ImportError:
        raise GltfError('The model\'s picture %s is a %s: Skyforge reads PNG itself, and %s only with Pillow (pip '
                        'install pillow). Or choose a texture for it instead.' % (img['name'], img['kind'].upper(),
                                                                                  img['kind'].upper()))
    try:
        im = Image.open(io.BytesIO(img['data'])).convert('RGBA')
    except Exception as e:
        raise GltfError('The model\'s picture %s can\'t be read: %s' % (img['name'], e))
    return im.width, im.height, im.tobytes()


def write_glb(shapes, images=(), materials=None, generator='Skyforge'):
    """A small .glb from shapes [{p, i, uv?, n?, c?, material?}] (Y-up), images [png bytes], materials [{image?,
    colour?}]: for tests and for handing a model on. Indices u32, floats f32."""
    views, accs, blob = [], [], bytearray()

    def add(vals, fmt, ctype, kind, target=None, minmax=False):
        while len(blob) % 4:
            blob.append(0)
        o = len(blob)
        blob.extend(struct.pack('<%d%s' % (len(vals), fmt), *vals))
        v = {'buffer': 0, 'byteOffset': o, 'byteLength': len(blob) - o}
        if target:
            v['target'] = target
        views.append(v)
        a = {'bufferView': len(views) - 1, 'componentType': ctype, 'count': len(vals) // _WIDTH[kind], 'type': kind}
        if minmax:
            w = _WIDTH[kind]
            a['min'] = [min(vals[k::w]) for k in range(w)]
            a['max'] = [max(vals[k::w]) for k in range(w)]
        accs.append(a)
        return len(accs) - 1
    prims = []
    for s in shapes:
        at = {'POSITION': add(s['p'], 'f', 5126, 'VEC3', 34962, True)}
        if s.get('n'):
            at['NORMAL'] = add(s['n'], 'f', 5126, 'VEC3', 34962)
        if s.get('uv'):
            at['TEXCOORD_0'] = add(s['uv'], 'f', 5126, 'VEC2', 34962)
        if s.get('c'):
            at['COLOR_0'] = add(s['c'], 'f', 5126, 'VEC4', 34962)
        pr = {'attributes': at, 'indices': add(s['i'], 'I', 5125, 'SCALAR', 34963), 'mode': 4}
        if s.get('material') is not None:
            pr['material'] = s['material']
        prims.append(pr)
    doc = {'asset': {'version': '2.0', 'generator': generator}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'mesh': 0}], 'meshes': [{'primitives': prims}], 'accessors': accs, 'bufferViews': views}
    if images:
        im = []
        for b in images:
            while len(blob) % 4:
                blob.append(0)
            views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(b)})
            blob.extend(b)
            im.append({'bufferView': len(views) - 1, 'mimeType': 'image/png'})
        doc['images'] = im
        doc['textures'] = [{'source': k} for k in range(len(images))]
    if materials:
        doc['materials'] = [{'pbrMetallicRoughness': dict(
            {'baseColorFactor': m.get('colour', [1, 1, 1, 1])},
            **({'baseColorTexture': {'index': m['image']}} if m.get('image') is not None else {}))} for m in materials]
    while len(blob) % 4:
        blob.append(0)
    doc['buffers'] = [{'byteLength': len(blob)}]
    js = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    js += b' ' * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack('<III', MAGIC, 2, total) + struct.pack('<II', len(js), 0x4E4F534A) + js
            + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob))

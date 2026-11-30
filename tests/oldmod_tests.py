"""Update an old mod (updatemod.py, oldmesh.py): imported by tests/run.py.

There are no mods for the original Skyrim in the game's files, so the tests make them: old meshes from the game's own
SE meshes (as_old() lays a BSTriShape back out as NiTriShape + NiTriShapeData, a skin partition and a particle system
in the old layout), an old plugin from the game's own records (form version 43, header 0.94), and a version 104
archive (write_bsa104). Converting them back must give the game's own bytes."""
import os
import random
import shutil
import struct
import sys
import tempfile
import zipfile
import zlib

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)

import bsa          # noqa: E402
import bsawrite     # noqa: E402
import nif          # noqa: E402
import nifwrite     # noqa: E402
import oldmesh      # noqa: E402
import tes4         # noqa: E402
import updatemod    # noqa: E402

DATA = None


def _data_dir():
    global DATA
    if DATA is None:
        import gamedata
        DATA = gamedata.find_data_dir()
    return DATA


def _meshes():
    return bsa.Archive(os.path.join(_data_dir(), 'Skyrim - Meshes0.bsa'))


# ---------- making old things from the game's own ----------

def _vertices(vd, desc, n):
    """SE packed vertices -> lists (positions, uv, normals, tangents, bitangents, colours, skin)."""
    st = (desc & 0xF) * 4
    fl = desc >> 44
    off = {k: ((desc >> s) & 0xF) * 4 for k, s in (('uv', 8), ('n', 16), ('t', 20), ('c', 24), ('s', 28))}
    P, U, N, T, B, C = [], [], [], [], [], []
    for k in range(n):
        p = k * st
        x, y, z, bx = struct.unpack_from('<4f', vd, p)
        P.append((x, y, z))
        if fl & oldmesh.VF_UV:
            U.append(struct.unpack_from('<2e', vd, p + off['uv']))
        by = bz = 0.0
        if fl & oldmesh.VF_NORMAL:
            b = vd[p + off['n']:p + off['n'] + 4]
            N.append(tuple(c / 127.5 - 1 for c in b[:3]))
            by = b[3] / 127.5 - 1
        if fl & oldmesh.VF_TANGENT:
            b = vd[p + off['t']:p + off['t'] + 4]
            T.append(tuple(c / 127.5 - 1 for c in b[:3]))
            bz = b[3] / 127.5 - 1
            B.append((bx, by, bz))
        if fl & oldmesh.VF_COLORS:
            C.append(tuple(c / 255.0 for c in vd[p + off['c']:p + off['c'] + 4]))
    return P, U, N, T, B, C


def _shape_data(P, U, N, T, B, C, tris, sphere):
    n = len(P)
    flags = (1 if U else 0) | (0x1000 if T else 0)
    out = [struct.pack('<iHBBB', 0, n, 0, 0, 1), struct.pack('<%df' % (3 * n), *[c for v in P for c in v]),
           struct.pack('<HIB', flags, 0, 1 if N else 0)]
    if N:
        out.append(struct.pack('<%df' % (3 * n), *[c for v in N for c in v]))
        if T:
            out.append(struct.pack('<%df' % (3 * n), *[c for v in T for c in v]))
            out.append(struct.pack('<%df' % (3 * n), *[c for v in B for c in v]))
    out.append(struct.pack('<4f', *sphere))
    out.append(struct.pack('<B', 1 if C else 0))
    if C:
        out.append(struct.pack('<%df' % (4 * n), *[c for v in C for c in v]))
    if U:
        out.append(struct.pack('<%df' % (2 * n), *[c for v in U for c in v]))
    out.append(struct.pack('<Hi', 0, -1))
    out.append(struct.pack('<HIB', len(tris) // 3, len(tris), 1))
    out.append(struct.pack('<%dH' % len(tris), *tris))
    out.append(struct.pack('<H', 0))
    return b''.join(out)


def _old_shape(av, data, skin, shader, alpha):
    return av + struct.pack('<iiIiBii', data, skin, 0, -1, 0, shader, alpha)


def as_old(se):
    """An SE mesh laid out as the original Skyrim's (Bethesda version 83): each BSTriShape a NiTriShape with a new
    NiTriShapeData at the end, skin partitions and particle systems in the old layout."""
    f = oldmesh.read(se)
    assert f.bsver == 100
    nf = nifwrite.read(se)
    for i, t in enumerate(list(f.types)):
        d = f.blocks[i]
        if t == 'BSTriShape':
            av = d[:oldmesh._av_end(d)]
            b = nf.blocks[i].f
            if b['skin'] >= 0:
                si = nf.blocks[b['skin']].f
                part = nf.blocks[si['partition']].f
                n = len(part['vdata']) // part['vsize']
                P, U, N, T, B, C = _vertices(part['vdata'], part['desc'], n)
                tris = []
                old = [struct.pack('<I', len(part['parts']))]
                for p in part['parts']:
                    glob = list(struct.unpack('<%dH' % (3 * p['nt']), p['tris']))
                    tris += glob
                    local = {g: k for k, g in enumerate(p['vmap'])}
                    old.append(struct.pack('<5H', len(p['vmap']), p['nt'], len(p['bones']), 0, p['nw']))
                    old.append(struct.pack('<%dH' % len(p['bones']), *p['bones']))
                    old.append(struct.pack('<B%dH' % len(p['vmap']), 1, *p['vmap']))
                    old.append(b'\x01' + p['weights'])
                    old.append(b'\x01' + struct.pack('<%dH' % len(glob), *[local[g] for g in glob]))
                    old.append(b'\x01' + p['bidx'] + b'\0\0')
                f.blocks[si['partition']] = b''.join(old)
            else:
                P, U, N, T, B, C = _vertices(b['vdata'], b['desc'], b['nverts'])
                tris = b['tris']
            f.types.append('NiTriShapeData')
            f.blocks.append(_shape_data(P, U, N, T, B, C, tris, b['sphere']))
            f.types[i] = 'NiTriShape'
            f.blocks[i] = _old_shape(av, len(f.blocks) - 1, b['skin'], b['shader'], b['alpha'])
        elif t in oldmesh.PSYS:
            q = oldmesh._av_end(d)
            skin, sh, al = struct.unpack_from('<iii', d, q + 16)
            fn = d[q + 36:q + 44]
            data = struct.unpack_from('<i', d, q + 44)[0]
            f.blocks[i] = _old_shape(d[:q], data, skin, sh, al) + fn + d[q + 48:]
    f.bsver = oldmesh.LE
    return oldmesh.write(f)


def write_bsa104(path, files):
    """The original Skyrim's archive (version 104): 16-byte folder records, zlib-compressed files."""
    by = {}
    for name, data in files.items():
        n = bsawrite.norm(name)
        folder, fname = n.rsplit('\\', 1)
        by.setdefault(folder, []).append((fname, data))
    folders = sorted(by, key=lambda x: bsawrite.tes_hash(x, True))
    for fo in folders:
        by[fo].sort(key=lambda x: bsawrite.tes_hash(x[0]))
    dlen = sum(len(fo) + 1 for fo in folders)
    flen = sum(len(fn) + 1 for v in by.values() for fn, _d in v)
    head = 36 + 16 * len(folders)
    blocks, pos = [], head
    for fo in folders:
        blocks.append(pos)
        pos += 1 + len(fo) + 1 + 16 * len(by[fo])
    data_at = pos + flen
    blobs, recs = [], {}
    at = data_at
    for fo in folders:
        for fn, d in by[fo]:
            blob = struct.pack('<I', len(d)) + zlib.compress(d)
            recs[(fo, fn)] = (at, len(blob))
            blobs.append(blob)
            at += len(blob)
    out = [struct.pack('<4sIIIIIIII', b'BSA\0', 104, 36, 0x7, len(folders), len(files), dlen, flen, 0x3)]
    for fo, b in zip(folders, blocks):
        out.append(struct.pack('<QII', bsawrite.tes_hash(fo, True), len(by[fo]), b + flen))
    for fo in folders:
        out.append(struct.pack('<B', len(fo) + 1) + fo.encode() + b'\0')
        for fn, _d in by[fo]:
            o, s = recs[(fo, fn)]
            out.append(struct.pack('<QII', bsawrite.tes_hash(fn), s, o))
    for fo in folders:
        for fn, _d in by[fo]:
            out.append(fn.encode() + b'\0')
    with open(path, 'wb') as fh:
        fh.write(b''.join(out + blobs))


def old_plugin(records, header=0.94, masters=('Skyrim.esm',)):
    """A plugin as the original Skyrim's Creation Kit saved them: header 0.94, every record at form version 43.
    records: [(type, flags, form id, subrecord bytes, form version)], each in a top group of its type."""
    hedr = struct.pack('<fiI', header, len(records), 0x801)
    sub = b'HEDR' + struct.pack('<H', 12) + hedr + b'CNAM' + struct.pack('<H', 5) + b'test\0'
    for m in masters:
        b = m.encode() + b'\0'
        sub += b'MAST' + struct.pack('<H', len(b)) + b + b'DATA' + struct.pack('<H', 8) + b'\0' * 8
    out = [struct.pack('<4sIIIIHH', b'TES4', len(sub), 0, 0, 0, 43, 0), sub]
    by = {}
    for r in records:
        by.setdefault(r[0], []).append(r)
    for t, rs in by.items():
        body = b''
        for typ, flags, fid, data, fv in rs:
            raw = data
            if flags & updatemod.COMPRESSED:
                raw = struct.pack('<I', len(data)) + zlib.compress(data)
            body += struct.pack('<4sIIIIHH', typ.encode(), len(raw), flags, fid, 0, fv, 0) + raw
        out.append(struct.pack('<4sI4siI', b'GRUP', 24 + len(body), t.encode(), 0, 0) + b'\0' * 4 + body)
    return b''.join(out)


def _sub(tag, data):
    return tag.encode() + struct.pack('<H', len(data)) + data


# ---------- the tests ----------

def _same_but(a, b):
    """Offsets where two equal-length byte strings differ."""
    return [k for k in range(min(len(a), len(b))) if a[k] != b[k]] + ([len(a)] if len(a) != len(b) else [])


def test_old_meshes_round_trip():
    """Game meshes laid out as the original Skyrim's and converted back give the game's own bytes: statics (every
    byte), armour (every block but the shape's bound, which the game leaves 0 and Skyforge fills in) and particle
    systems."""
    a = _meshes()
    rnd = random.Random(7)
    names = [n for n in a.files if n.endswith('.nif')]
    statics, skinned, psys = [], [], []
    for name in rnd.sample(names, len(names)):
        d = a.read(name)
        try:
            n = nif.Nif(d)
        except nif.NifError:
            continue
        ts = set(n.types)
        if 'BSDynamicTriShape' in ts or 'BSTriShape' not in ts and not ts & set(oldmesh.PSYS):
            continue
        if ts & set(oldmesh.PSYS):
            if len(psys) < 12:
                psys.append((name, d))
        elif 'NiSkinPartition' in ts:
            if len(skinned) < 20 and 'BSDismemberSkinInstance' in ts:
                skinned.append((name, d))
        elif len(statics) < 60:
            statics.append((name, d))
        if len(statics) >= 60 and len(skinned) >= 20 and len(psys) >= 12:
            break
    same = differ = held = 0
    for name, se in statics:
        old = as_old(se)
        assert oldmesh.version_of(old) == (12, 83)
        back, res = oldmesh.convert(old)
        assert res.shapes == nif.Nif(se).types.count('BSTriShape'), name
        if back == se:
            same += 1
            continue
        # (the only difference allowed: the shader's vertex colours flag where the shape has no colours, which the
        # game sometimes leaves on; and the 4 'unknown' bytes after a position without a tangent, Skyforge's 0)
        differ += 1
        fa, fb = oldmesh.read(se), oldmesh.read(back)
        if res.placeholders:
            # (a block whose references aren't known: the old data blocks stay, as empty extra data, at the end here)
            held += 1
            assert fb.types[len(fa.types):] == ['NiStringExtraData'] * res.placeholders, name
            fb.types, fb.blocks = fb.types[:len(fa.types)], fb.blocks[:len(fa.blocks)]
        assert fa.types == fb.types, name
        for t, x, y in zip(fa.types, fa.blocks, fb.blocks):
            if x != y:
                assert t in ('BSLightingShaderProperty', 'BSEffectShaderProperty', 'BSTriShape'), (name, t)
    assert same >= 45, (same, differ)
    for name, se in skinned:
        back, res = oldmesh.convert(as_old(se))
        assert res.skinned >= 1, name
        fa, fb = oldmesh.read(se), oldmesh.read(back)
        assert fa.types == fb.types, name
        for k, (t, x, y) in enumerate(zip(fa.types, fa.blocks, fb.blocks)):
            if t == 'BSTriShape':
                q = oldmesh._av_end(x)
                assert x[:q] == y[:q] and x[q + 16:] == y[q + 16:], (name, k)
            elif t == 'NiSkinPartition' and x != y:
                # (a shape without tangents (model-space normals): the game keeps a leftover value in the 4 bytes after
                # each position, which an old mesh without tangents can't give back)
                desc = struct.unpack_from('<Q', x, 12)[0]
                assert not (desc >> 44) & oldmesh.VF_TANGENT, (name, _same_but(x, y)[:5])
                st = (desc & 0xF) * 4
                size = struct.unpack_from('<I', x, 4)[0]
                bad = [o for o in _same_but(x, y) if not (20 <= o < 20 + size and (o - 20) % st in (12, 13, 14, 15))]
                assert not bad, (name, bad[:5])
            elif t != 'BSLightingShaderProperty':
                assert x == y, (name, t, _same_but(x, y)[:5])
        assert [s['i'] for s in nif.mesh_from_nif(se)] == [s['i'] for s in nif.mesh_from_nif(back)], name
    for name, se in psys:
        back, res = oldmesh.convert(as_old(se))
        assert res.particles >= 1
        fa, fb = oldmesh.read(se), oldmesh.read(back)
        for t, x, y in zip(fa.types, fa.blocks, fb.blocks):
            if t in oldmesh.PSYS:
                assert x == y, (name, _same_but(x, y)[:5])
    print('    %d statics (%d byte for byte, %d with placeholders), %d armour, %d particle meshes' % (len(statics), same, held, len(skinned), len(psys)))


def test_old_mesh_tangents_and_head_parts():
    """A shape without tangents gets them worked out as the game's are (V's way, then U's), and a head part becomes a
    BSDynamicTriShape with its positions in the dynamic list, as the game's."""
    a = _meshes()
    se = a.read('meshes\\clutter\\bucket01.nif')
    nf = nifwrite.read(se)
    i = next(k for k, b in enumerate(nf.blocks) if b.type == 'BSTriShape')
    b = nf.blocks[i].f
    P, U, N, T, B, C = _vertices(b['vdata'], b['desc'], b['nverts'])
    tan, bit = oldmesh.tangent_space(P, U, N, b['tris'])
    close = sum(1 for x, y in zip(tan, T) if sum(p * q for p, q in zip(x, y)) > 0.9)
    assert close > 0.9 * len(T), (close, len(T))
    close = sum(1 for x, y in zip(bit, B) if sum(p * q for p, q in zip(x, y)) > 0.9)
    assert close > 0.9 * len(B), (close, len(B))
    # a game hair: as old, then back as a head part
    hair = next(n for n in a.files if n.startswith('meshes\\actors\\character\\character assets\\hair\\') and n.endswith('.nif'))
    se = a.read(hair)
    assert 'BSDynamicTriShape' in nif.Nif(se).types, hair
    back, res = oldmesh.convert(as_old_dynamic(se), head_part=True)
    want = nifwrite.read(se)
    got = nifwrite.read(back)
    assert [b.type for b in got.blocks] == [b.type for b in want.blocks], hair
    for x, y in zip(want.blocks, got.blocks):
        if x.type == 'BSDynamicTriShape':
            assert x.f['desc'] == y.f['desc'] and x.f['nverts'] == y.f['nverts'], hair
            assert max(abs(p - q) for p, q in zip(x.f['dyn'], y.f['dyn'])) < 1e-4
        if x.type == 'NiSkinPartition':
            assert x.f['desc'] == y.f['desc'] and x.f['vdata'] == y.f['vdata'], hair
    assert [len(s['i']) for s in nif.mesh_from_nif(se)] == [len(s['i']) for s in nif.mesh_from_nif(back)]


def as_old_dynamic(se):
    """A head part (BSDynamicTriShape, positions in the dynamic list) laid out as the old game's NiTriShape."""
    f = oldmesh.read(se)
    nf = nifwrite.read(se)
    for i, t in enumerate(list(f.types)):
        if t != 'BSDynamicTriShape':
            continue
        d = f.blocks[i]
        b = nf.blocks[i].f
        si = nf.blocks[b['skin']].f
        part = nf.blocks[si['partition']].f
        n = len(part['vdata']) // part['vsize']
        desc = part['desc']
        st = (desc & 0xF) * 4
        off = {k: ((desc >> s) & 0xF) * 4 for k, s in (('uv', 8), ('n', 16), ('t', 20), ('c', 24))}
        fl = desc >> 44
        P = [tuple(b['dyn'][4 * k:4 * k + 3]) for k in range(n)]
        U, N, T, B, C = [], [], [], [], []
        vd = part['vdata']
        for k in range(n):
            p = k * st
            U.append(struct.unpack_from('<2e', vd, p + off['uv']))
            nb, tb = vd[p + off['n']:p + off['n'] + 4], vd[p + off['t']:p + off['t'] + 4]
            N.append(tuple(c / 127.5 - 1 for c in nb[:3]))
            T.append(tuple(c / 127.5 - 1 for c in tb[:3]))
            B.append((b['dyn'][4 * k + 3], nb[3] / 127.5 - 1, tb[3] / 127.5 - 1))
            if fl & oldmesh.VF_COLORS:
                C.append(tuple(c / 255.0 for c in vd[p + off['c']:p + off['c'] + 4]))
        tris, old = [], [struct.pack('<I', len(part['parts']))]
        for p in part['parts']:
            glob = list(struct.unpack('<%dH' % (3 * p['nt']), p['tris']))
            tris += glob
            local = {g: k for k, g in enumerate(p['vmap'])}
            old += [struct.pack('<5H', len(p['vmap']), p['nt'], len(p['bones']), 0, p['nw']),
                    struct.pack('<%dH' % len(p['bones']), *p['bones']), struct.pack('<B%dH' % len(p['vmap']), 1, *p['vmap']),
                    b'\x01' + p['weights'], b'\x01' + struct.pack('<%dH' % len(glob), *[local[g] for g in glob]),
                    b'\x01' + p['bidx'] + b'\0\0']
        f.blocks[si['partition']] = b''.join(old)
        f.types.append('NiTriShapeData')
        f.blocks.append(_shape_data(P, U, N, T, B, C, tris, b['sphere']))
        f.types[i] = 'NiTriShape'
        f.blocks[i] = _old_shape(d[:oldmesh._av_end(d)], len(f.blocks) - 1, b['skin'], b['shader'], b['alpha'])
    f.bsver = oldmesh.LE
    return oldmesh.write(f)


def test_old_plugin_converted():
    """An old plugin made of the game's own records (STAT, WATR, REFR with the fields that grew in SE; a compressed
    one; one below form version 40) comes out as the SE Creation Kit saves: header 1.70, records at 44, STAT DNAM 12,
    WATR DNAM 232 (+1.0), XLIG 20, every other byte the same; the record below 40 untouched."""
    sk = tes4.PluginFile(os.path.join(_data_dir(), 'Skyrim.esm'))
    want = {'STAT': [], 'WATR': [], 'HDPT': []}
    for r, _g in sk.walk():
        if r.tag in want and len(want[r.tag]) < 6:
            f = sk.fields(r)
            if r.tag == 'STAT' and len(f.get('DNAM', b'')) != 8:
                continue
            if r.tag == 'WATR' and len(f.get('DNAM', b'')) != 228:
                continue
            want[r.tag].append((r, sk.data(r)))
        if all(len(v) >= 6 for v in want.values()):
            break
    recs = []
    for t, rs in want.items():
        for k, (r, d) in enumerate(rs):
            recs.append((t, updatemod.COMPRESSED if k == 1 else 0, r.formid, d, 43 if k < 5 else 39))
    xlig = _sub('NAME', struct.pack('<I', 0x10C0E3)) + _sub('XLIG', struct.pack('<4f', 1, 2, 3, 4)) + \
        _sub('DATA', struct.pack('<6f', 0, 0, 0, 0, 0, 0))
    recs.append(('REFR', 0, 0x01000801, xlig, 43))
    big = _sub('EDID', b'Big\0') + _sub('XXXX', struct.pack('<I', 70000)) + b'DESC\0\0' + b'x' * 70000
    recs.append(('BOOK', 0, 0x01000802, big, 43))
    old = old_plugin(recs)
    new, info = updatemod.convert_plugin(old)
    assert info['header'] == [0.94, 1.7] and info['records'] == len(recs)
    assert info['grown'] == {'STAT DNAM': 5, 'WATR DNAM': 5, 'REFR XLIG': 1}, info['grown']
    assert info['older'] == 3 and info['bumped'] == len(recs) - 3
    assert len(info['heads']) == 6 and all(h.startswith('meshes\\') for h in info['heads'])
    path = os.path.join(tempfile.mkdtemp(), 'Old.esp')
    with open(path, 'wb') as fh:
        fh.write(new)
    p = tes4.PluginFile(path)
    try:
        assert p.header['version'] == 1.7 and p.header['masters'] == ['Skyrim.esm']
        got = [(r, p.data(r)) for r, _g in p.walk()]
        assert len(got) == len(recs)
        for (t, flags, fid, data, fv), (r, d) in zip(recs, got):
            assert r.tag == t and r.formid == fid and r.flags == flags
            nfv = struct.unpack_from('<H', p.mm, r.offset + 20)[0]
            assert nfv == (39 if fv == 39 else 44)
            a, b = dict(tes4.iter_subrecords(data)), dict(tes4.iter_subrecords(d))
            if fv == 39:
                assert d == data
                continue
            for tag in a:
                if (t, tag) in (('STAT', 'DNAM'), ('WATR', 'DNAM'), ('REFR', 'XLIG')):
                    extra = b'\0' * 4 if t != 'WATR' else struct.pack('<f', 1.0)
                    assert b[tag] == a[tag] + extra, (t, tag)
                else:
                    assert b[tag] == a[tag], (t, tag)
        assert struct.unpack_from('<H', p.mm, 20)[0] == 44
    finally:
        p.close()
    assert updatemod.plugin_is_old(old) and not updatemod.plugin_is_old(new)


def _test_mod(folder, with_archive=True):
    """A small old mod: a plugin, loose old meshes (a static and an armour piece), an archive (104) with an old mesh,
    a texture and a 32-bit animation, a 32-bit SKSE plugin, a script."""
    a = _meshes()
    os.makedirs(os.path.join(folder, 'meshes', 'test'), exist_ok=True)
    stat = a.read('meshes\\clutter\\bucket01.nif')
    armour = next(a.read(n) for n in sorted(a.files) if n.startswith('meshes\\armor\\iron\\') and n.endswith('.nif')
                  and 'NiSkinPartition' in nif.Nif(a.read(n)).types)
    for name, se in (('bucket.nif', stat), ('cuirass.nif', armour)):
        with open(os.path.join(folder, 'meshes', 'test', name), 'wb') as fh:
            fh.write(as_old(se))
    sk = tes4.PluginFile(os.path.join(_data_dir(), 'Skyrim.esm'))
    r = next(r for r, _g in sk.walk() if r.tag == 'STAT' and len(sk.fields(r).get('DNAM', b'')) == 8)
    with open(os.path.join(folder, 'OldMod.esp'), 'wb') as fh:
        fh.write(old_plugin([('STAT', 0, r.formid, sk.data(r), 43)]))
    sk.close()
    hkx = b'\x57\xE0\xE0\x57\x10\xC0\xC0\x10' + b'\0' * 8 + bytes([4, 1, 0, 1]) + b'\0' * 40
    dds_ok = b'DDS ' + struct.pack('<7I', 124, 0x1007, 64, 64, 0, 0, 1) + b'\0' * 44 + struct.pack('<II4sI', 32, 4, b'DXT1', 0) + b'\0' * 40 + b'\0' * 2048
    dds_odd = b'DDS ' + struct.pack('<7I', 124, 0x1007, 64, 64, 0, 0, 1) + b'\0' * 44 + struct.pack('<II4sI', 32, 0x40, b'\0\0\0\0', 16) + b'\0' * 40 + b'\0' * 8192
    if with_archive:
        write_bsa104(os.path.join(folder, 'OldMod.bsa'), {
            'meshes\\test\\inarchive.nif': as_old(stat), 'textures\\test\\a.dds': dds_ok,
            'meshes\\actors\\character\\animations\\oldmod\\wave.hkx': hkx, 'textures\\test\\b.dds': dds_odd})
    os.makedirs(os.path.join(folder, 'skse', 'plugins'))
    dll = b'MZ' + b'\0' * 58 + struct.pack('<I', 64) + b'PE\0\0' + struct.pack('<H', 0x14C) + b'\0' * 64
    with open(os.path.join(folder, 'skse', 'plugins', 'old.dll'), 'wb') as fh:
        fh.write(dll)
    os.makedirs(os.path.join(folder, 'scripts'))
    with open(os.path.join(folder, 'scripts', 'oldmod.pex'), 'wb') as fh:
        fh.write(b'\xFA\x57\xC0\xDE' + b'\0' * 60)
    return stat, armour


def test_update_an_old_mod():
    """The whole job on a made-up old mod, from a folder and from a zip: plugin, archive (104 -> 105, its mesh
    converted, its 32-bit animation left out), loose meshes converted and read back, the rest copied, the report and
    the zip; the mod's own files untouched; Skyrim's Data folder refused."""
    root = tempfile.mkdtemp()
    src = os.path.join(root, 'Old Mod-1234-1-0-1600000000')
    os.makedirs(src)
    stat, _armour = _test_mod(src)
    before = {os.path.join(dp, f): open(os.path.join(dp, f), 'rb').read() for dp, _d, fn in os.walk(src) for f in fn}
    out = os.path.join(root, 'updated')
    seen = []
    look = updatemod.look(src)
    assert look['name'] == 'Old Mod' and look['old'] and look['old_meshes'] == 2 and look['dlls'] == 1
    assert [x['version'] for x in look['archives']] == [104]
    rep = updatemod.run(src, out, True, lambda d, t, w: seen.append((d, t)), _data_dir())
    after = {os.path.join(dp, f): open(os.path.join(dp, f), 'rb').read() for dp, _d, fn in os.walk(src) for f in fn}
    assert before == after, 'the mod was changed'
    assert seen and seen[-1][0] == seen[-1][1], seen[-3:]
    d = rep['data']
    assert rep['plugins'][0]['state'] == 'converted' and rep['plugins'][0]['header'] == [0.94, 1.7]
    assert rep['archives'][0]['state'] == 'converted' and rep['archives'][0]['version'] == [104, 105]
    assert rep['meshes']['converted'] == 3 and rep['meshes']['skinned'] == 1 and not rep['meshes']['failed']
    assert rep['left_out']['dlls'] == ['skse/plugins/old.dll']
    assert len(rep['left_out']['animations']) == 1 and 'wave.hkx' in rep['left_out']['animations'][0]
    assert [x[1].startswith('16-bit') for x in rep['textures']] == [True], rep['textures']
    assert rep['copied'].get('scripts') == 1
    arc = bsa.Archive(os.path.join(d, 'OldMod.bsa'))
    try:
        assert arc.version == 105 and sorted(arc.files) == ['meshes\\test\\inarchive.nif', 'textures\\test\\a.dds', 'textures\\test\\b.dds']
        assert arc.read('meshes\\test\\inarchive.nif') == stat
    finally:
        arc.close()
    with open(os.path.join(d, 'meshes', 'test', 'bucket.nif'), 'rb') as fh:
        assert fh.read() == stat
    with open(os.path.join(d, 'meshes', 'test', 'cuirass.nif'), 'rb') as fh:
        got = fh.read()
    assert oldmesh.version_of(got) == (12, 100) and nif.mesh_from_nif(got)
    assert updatemod.plugin_header(open(os.path.join(d, 'OldMod.esp'), 'rb').read())[0] == 1.7
    assert not os.path.exists(os.path.join(d, 'skse', 'plugins', 'old.dll'))
    text = open(os.path.join(rep['out'], 'Update report.txt'), encoding='utf-8').read()
    assert 'permission' in text and 'nothing has been tried in the game' in text
    with zipfile.ZipFile(rep['zip']) as z:
        names = set(z.namelist())
    assert {'OldMod.esp', 'OldMod.bsa', 'meshes/test/bucket.nif', 'scripts/oldmod.pex'} <= names, names
    # again: the earlier result (Skyforge's) is replaced, not added beside
    rep2 = updatemod.run(src, out, False, None, _data_dir())
    assert rep2['out'] == rep['out'] and not rep2['zip'] and os.listdir(out) == ['Old Mod']
    # from a zip, laid out in a folder of its own inside
    zp = os.path.join(root, 'OldModZip.zip')
    with zipfile.ZipFile(zp, 'w') as z:
        for path in before:
            z.write(path, 'Old Mod/Data/' + os.path.relpath(path, src).replace('\\', '/'))
        z.writestr('Old Mod/readme.txt', 'hello')
    rep3 = updatemod.run(zp, out, False, None, _data_dir())
    assert rep3['root'] == 'Old Mod/Data' and rep3['outside'] == 1
    assert rep3['meshes']['converted'] == 3 and rep3['archives'][0]['state'] == 'converted'
    # refused: the game's Data folder, a .7z
    for bad in (_data_dir(), os.path.join(root, 'x.7z')):
        try:
            updatemod.run(bad, out, False, None, _data_dir())
        except updatemod.UpdateError:
            pass
        else:
            raise AssertionError('not refused: %s' % bad)
    shutil.rmtree(root, ignore_errors=True)


def test_update_as_its_own_process():
    """The way the server runs it: python updatemod.py <job>, the status file saying running, then done with the
    report (or error with a sentence)."""
    import json
    import subprocess
    root = tempfile.mkdtemp()
    src = os.path.join(root, 'Tiny')
    os.makedirs(src)
    _test_mod(src, with_archive=False)
    status = os.path.join(root, 'status.json')
    for path, want in ((src, 'done'), (os.path.join(root, 'nothing here'), 'error')):
        job = os.path.join(root, 'job.json')
        with open(job, 'w', encoding='utf-8') as fh:
            json.dump({'path': path, 'out': os.path.join(root, 'updated'), 'zip': False, 'status': status,
                       'game_data': _data_dir()}, fh)
        subprocess.run([sys.executable, os.path.join(APP, 'updatemod.py'), job], capture_output=True, timeout=300)
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
        assert st['state'] == want, st
        if want == 'done':
            assert st['report']['meshes']['converted'] == 2 and st['report']['plugins'][0]['state'] == 'converted'
            assert not os.path.exists(os.path.join(st['report']['out'], updatemod.BUSY))
        else:
            assert 'no folder or .zip' in st['error'], st
    shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    import time
    import traceback
    bad = 0
    for k, v in sorted(dict(globals()).items()):
        if k.startswith('test_') and callable(v):
            t = time.time()
            try:
                v()
                print('ok    %-34s %.1fs' % (k, time.time() - t))
            except Exception:                           # noqa: BLE001
                bad += 1
                print('FAIL  %s' % k)
                traceback.print_exc()
    sys.exit(1 if bad else 0)

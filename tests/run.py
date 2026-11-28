"""Skyforge's tests: py -3 tests/run.py. They read the game's own files (Skyrim SE must be installed) and never
write anything into the game."""
import os
import random
import sys
import time
import traceback

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
sys.path.insert(0, APP)

import bc7          # noqa: E402
import bsa          # noqa: E402
import dds          # noqa: E402
import gamedata     # noqa: E402
import lz4frame     # noqa: E402
import nif          # noqa: E402
import tes4         # noqa: E402

GD = None


def game():
    global GD
    if GD is None:
        GD = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
    return GD


def test_lz4_pure_python():
    """The standard-library LZ4 decoder agrees with an archive's file as read either way."""
    g = game()
    arch = next(a for a in g.archives() if a.version == 105 and 'meshes0' in a.path.lower())
    path = 'meshes\\clutter\\bucket01.nif'
    want = arch.read(path)
    saved, lz4frame._fast = lz4frame._fast, None
    try:
        assert arch.read(path) == want
    finally:
        lz4frame._fast = saved


def test_skyrim_header():
    p = g = game().plugins[0]
    assert p.header['version'] >= 1.7, p.header
    assert p.localized and p.master and not p.light


def test_localized_names():
    g = game()
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    assert g.name(cell) == 'The Bannered Mare', g.name(cell)
    assert g.describe(g.from_key('Skyrim.esm:01A26F'))[2] == 'Whiterun'


def test_cell_refs():
    g = game()
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    refs = g.refs(cell)
    assert len(refs) > 300 and all(r['pos'] for r in refs if r['type'] == 'REFR')


def test_meshes_parse():
    """A sample of the game's meshes reads whole, and a static gives triangles with its texture."""
    g = game()
    shapes = nif.mesh_from_nif(g.read_file('meshes\\clutter\\bucket01.nif'))
    assert shapes and shapes[0]['tex'].lower().endswith('bucket01.dds') and shapes[0]['i']
    arch = next(a for a in g.archives() if 'meshes1' in a.path.lower())
    files = sorted(f for f in arch.files if f.endswith('.nif'))
    random.seed(7)
    for f in random.sample(files, 150):
        nif.mesh_from_nif(arch.read(f))


def test_textures_decode():
    g = game()
    w, h, px = dds.decode(g.read_file('textures\\clutter\\bucket01.dds'), 64)
    assert w >= 64 and len(px) == w * h * 4


def test_fidmap_knows_every_field():
    """Every field of the references, cells and worlds Update.esm has is in fidmap's table."""
    import fidmap
    g = game()
    p = g.plugins[1]
    for rec, _ in p.walk():
        if rec.tag in fidmap.LAYOUTS:
            for tag, b in tes4.iter_subrecords(p.data(rec)):
                assert fidmap.field(rec.tag, tag, b, lambda v: v) is not None


def test_save_round_trip():
    """Edits inside and outside saved into a new plugin (in a temporary folder, never Data), read back on top of
    the game, then saved again into the same file."""
    import struct
    import tempfile
    import edits
    import espwrite
    import home
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    refs = [r for r in g.refs(mare) if r['type'] == 'REFR' and r['base'] in g.forms]
    a, b = refs[3], refs[4]
    st = lambda r, **kw: dict({'p': list(r['pos']) + list(r['rot']), 's': r['scale'], 'removed': False}, **kw)
    ed = edits.Edits()
    ed.apply('Move', {g.key(a['ref']): st(a, s=1.25)})
    ed.apply('Delete', {g.key(b['ref']): st(b, removed=True)})
    ed.apply('Place', {ed.new_key(): {'base': g.key(a['base']), 'cell': g.key(mare), 'p': [1, 2, 3, 0, 0, 0], 's': 1}})
    assert ed.do_undo()[0] == 'Place' and ed.do_redo()[0] == 'Place'
    got = espwrite.Writer(g, ed, 'Test.esp', out).write()
    assert got['new'] == 1 and got['changed'] == 2
    path = os.path.join(out, 'Test.esp')
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    me = len(g2.plugins) - 1
    i, r = g2.forms[a['ref']]
    assert i == me and struct.unpack('<f', g2.plugins[i].fields(r)['XSCL'])[0] == 1.25
    i, r = g2.forms[b['ref']]
    assert i == me and r.flags & espwrite.INITIALLY_DISABLED
    assert g2.ref_cell[a['ref']] == mare
    ed2 = edits.Edits()
    ed2.apply('Move', {g2.key(a['ref']): st(a, s=1.0)})
    g2.plugins[me].close()
    assert espwrite.Writer(g2, ed2, 'Test.esp', out).write()['backup']
    g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    i, r = g3.forms[a['ref']]
    assert 'XSCL' not in g3.plugins[i].fields(r)
    assert sum(1 for f, (i, r) in g3.forms.items() if i == me and f >> 24 == me) == 1     # the placed one is kept
    for p in g2.plugins + g3.plugins:
        p.close()


def test_bc7_reserved_mode():
    assert bc7.block(bytes(16)) == [(0, 0, 0, 0)] * 16


def main():
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    failed = 0
    for name, fn in tests:
        t = time.time()
        try:
            fn()
            print('ok    %-28s %.1fs' % (name, time.time() - t))
        except Exception:
            failed += 1
            print('FAIL  %s' % name)
            traceback.print_exc()
    print('%d of %d passed' % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

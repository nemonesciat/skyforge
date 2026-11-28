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

"""A mesh the game would choke on is refused at Import and before Save (11 Dec 2026: broken models kept reaching the
game). A game mesh passes; the same mesh with its compressed collision pointed at a side node (the 6 Dec crash) is
refused by meshrules, by Import, and by Save's check. Imported by tests/run.py."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game_mesh_with_cms(g):
    import nifwrite
    for a in g.archives():
        for name in a.files:
            if not name.startswith('meshes\\clutter\\') or not name.endswith('.nif'):
                continue
            data = a.read(name)
            if b'bhkCompressedMeshShape' not in data:
                continue
            nf = nifwrite.read(data)
            if any(b.type == 'NiNode' for b in nf.blocks[1:]):
                return name, data
    raise AssertionError('no game clutter mesh with a compressed collision mesh')


def test_broken_mesh_refused():
    import assets
    import meshrules
    import nifwrite
    import shutil
    import tempfile
    from run import game
    g = game()
    name, data = _game_mesh_with_cms(g)
    assert meshrules.faults(data) == [], name
    nf = nifwrite.read(data)
    side = next(i for i, b in enumerate(nf.blocks) if i and b.type == 'NiNode')
    cms = next(b for b in nf.blocks if b.type == 'bhkCompressedMeshShape')
    raw = bytearray(cms.f['raw'])
    struct.pack_into('<i', raw, 0, side)
    cms.f['raw'] = bytes(raw)
    bad = nifwrite.write(nf)
    assert meshrules.faults(bad), 'a compressed collision pointing at a side node is refused'
    try:
        assets.import_model('Test.esp', 'Broken', bad, [], lambda p: True)
        raise AssertionError('Import took it')
    except ValueError as e:
        assert 'wasn\'t taken' in str(e), e
    keep = assets.STAGE
    assets.STAGE = tempfile.mkdtemp(prefix='skyforge-meshrules-')
    try:
        rel = 'meshes\\test\\broken.nif'
        p = os.path.join(assets.STAGE, *rel.split('\\'))
        os.makedirs(os.path.dirname(p))
        with open(p, 'wb') as f:
            f.write(bad)
        got = assets.faults({rel: 1})
        assert got and got[0][0] == rel, got
    finally:
        shutil.rmtree(assets.STAGE, ignore_errors=True)
        assets.STAGE = keep


if __name__ == '__main__':
    test_broken_mesh_refused()
    print('ok')

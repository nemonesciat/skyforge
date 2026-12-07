"""The mesh maker writes a tree's root (BSLeafAnimNode, as most of the game's tree and bush meshes have) or a static's
(BSFadeNode); Skyforge's mesh writer reads and writes BSLeafAnimNode. (The game also has 40 tree records on BSFadeNode
meshes, potato plants and vine walls, that work: a plain root alone doesn't crash it.)"""
import os
import tempfile


def test_mesh_maker_tree_root():
    import struct
    import edits
    import espwrite
    import gamedata
    import home
    import nif
    import nifmake
    import nifwrite
    import checkmod
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    leaf = nifmake.box(-10, -10, 0, 10, 10, 300, 'textures\\landscape\\trees\\reachtree01bark.dds')
    data_fade = nifmake.build('TestTree', [leaf])
    data_leaf = nifmake.build('TestTree', [leaf], root='BSLeafAnimNode')
    assert nifwrite.read(data_fade).blocks[0].type == 'BSFadeNode'
    n = nifwrite.read(data_leaf)
    assert n.blocks[0].type == 'BSLeafAnimNode'
    assert nifwrite.read(nifwrite.write(n)).blocks[0].type == 'BSLeafAnimNode'
    assert len(nif.mesh_from_nif(data_leaf)) == 1
    try:
        nifmake.build('TestTree', [leaf], root='NiNode')
        raise AssertionError('took an odd root')
    except nifmake.MakeError:
        pass
    _unused = (struct, edits, espwrite, gamedata, home, checkmod, server, g)

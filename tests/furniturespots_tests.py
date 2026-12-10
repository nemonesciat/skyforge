"""The mesh maker writes furniture spots (a BSFurnitureMarkerNode, as every game chair and bed has) and named points
(an AttachLight node, where a light record's light sits), so a new chair, bed or lantern can be made from code."""


def test_mesh_maker_furniture_spots_and_light_point():
    import nif
    import nifmake
    import nifwrite
    from run import game
    g = game()
    # (a game chair's spot read and copied to a new stool of the same seat height)
    chair = nifmake.markers_of(g.read_file('meshes\\furniture\\common\\commonchair01.nif'))
    assert len(chair) == 1 and chair[0]['anim'] == 1 and abs(chair[0]['p'][2] - 34.0) < 0.01, chair
    bed = nifmake.markers_of(g.read_file('meshes\\furniture\\common\\commonbeddouble01.nif'))
    assert [m['anim'] for m in bed] == [2, 2], bed
    seat = nifmake.box(-20, -20, 0, 20, 20, 34, 'textures\\clutter\\common\\woodplanks01.dds')
    solid = [nifmake.box_solid(-20, -20, 0, 20, 20, 34)]
    data = nifmake.build('TestStool', [seat], solid, markers=chair, nodes=[{'name': 'AttachLight', 'p': (0, 0, 60)}])
    assert nifmake.check(data, [seat], solid) == []
    back = nifmake.markers_of(data)
    assert len(back) == 1 and back[0]['p'] == chair[0]['p'] and back[0]['entry'] == chair[0]['entry'], back
    n = nifwrite.read(data)
    kinds = [b.type for b in n.blocks]
    assert kinds[:3] == ['BSFadeNode', 'BSXFlags', 'BSFurnitureMarkerNode'], kinds
    light = [b for b in n.blocks if b.type == 'NiNode']
    assert len(light) == 1 and light[0].f['name'] == 'AttachLight' and list(light[0].f['t']) == [0.0, 0.0, 60.0]
    assert len(nif.mesh_from_nif(data)) == 1               # (the named point isn't a shape)
    assert nifmake.markers_of(nifmake.build('Plain', [seat])) == []
    try:
        nifmake.save('unused.nif', 'Bad', [seat], solid, markers=[{'p': (0, 0, 0), 'anim': 70000}])
        raise AssertionError('took a spot that does not fit')
    except Exception as e:
        assert not isinstance(e, AssertionError), e


def test_marker_only_models_still_drawn():
    """A model made only of shapes with no material (the game's invisible chair marker) is drawn, so it can be seen and
    picked with View › Markers on; one that has a real shape too leaves its helpers out (Hearthfire's planter). The
    1.1.1 build's smoke check found Breezehome's and Riverwood's chair markers drawn empty, 10 Dec 2026."""
    import nif
    from run import game
    g = game()
    marker = nif.mesh_from_nif(g.read_file('meshes\\furniture\\chairinvisiblesingle.nif'))
    assert len(marker) == 2 and all(len(s['i']) for s in marker), [len(s['i']) for s in marker]
    chair = nif.mesh_from_nif(g.read_file('meshes\\furniture\\common\\commonchair01.nif'))
    assert chair and all(s['tex'] for s in chair)

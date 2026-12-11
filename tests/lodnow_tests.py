"""Generate LOD sees far models set since Save (11 Dec 2026, Black Marsh: 151 road strips' MNAM set unsaved were left out
of a whole run). Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_lod_models_see_unsaved_far_models():
    import edits
    import objlod
    import server
    from run import game
    g = game()
    keep = (server.GD, server.ED)
    try:
        server.GD, server.ED = g, edits.Edits()
        saved = objlod.lod_models(g)
        had = next(iter(saved))                                         # (a static with far models already)
        bare = next(f for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and f not in saved)
        server.ED.records['%' + g.key(bare)] = {'MNAM.4': 'Test\\Far4.nif', 'MNAM.16': {'path': 'Test\\Far16.nif'}}
        server.ED.records['%' + g.key(had)] = {'MNAM.4': '', 'MNAM.8': '', 'MNAM.16': ''}
        now = objlod.lod_models_now(server)
        assert now[bare] == ('Test\\Far4.nif', '', 'Test\\Far16.nif'), now.get(bare)
        assert had not in now, 'far models taken away since Save'
        assert objlod.lod_models(g) is saved and had in saved, 'the saved table is left as it was'
    finally:
        server.GD, server.ED = keep


if __name__ == '__main__':
    test_lod_models_see_unsaved_far_models()
    print('ok')

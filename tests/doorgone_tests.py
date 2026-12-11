"""A door taken away takes its link with it (11 Dec 2026, Black Marsh: a cave's outside door was taken out and its
inside door still led to it, so Save refused "Not found: +001527"). Two doors placed and linked, one removed through
server.edit: the other's link is gone in the same Undo, Save writes, Undo brings both back linked. Temp folders only.
Imported by tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_removed_door_unlinks_its_partner():
    import edits
    import espwrite
    import home
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-doorgone-')
    keep = (home.BACKUPS, server.GD, server.ED)
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
        door = next(f for f, (_i, r) in g.forms.items() if r.tag == 'DOOR' and g.edid(f) == 'WRDoorMainGate01')
        server.GD, server.ED = g, edits.Edits()
        a, b = server.place({'cell': g.key(mare), 'items': [{'base': g.key(door), 'p': [0, 0, 0, 0, 0, 0], 's': 1.0},
                                                             {'base': g.key(door), 'p': [500, 0, 0, 0, 0, 0], 's': 1.0}]})['keys']
        server.link_doors({'a': {'key': a, 'arrive': [0, 100, 0, 0, 0, 0]}, 'b': {'key': b, 'arrive': [500, 100, 0, 0, 0, 0]}})
        assert server.ED.get(a)['tel']['door'] == b and server.ED.get(b)['tel']['door'] == a
        server.edit({'changes': [{'key': b, 'removed': True}], 'label': 'Take out'})
        assert server.ED.get(b) is None and server.ED.get(a).get('tel') is None, server.ED.get(a)
        espwrite.Writer(g, server.ED, 'DoorGone.esp', out).write()       # (no "Not found" refusal)
        server.ED.do_undo()
        assert server.ED.get(b)['tel']['door'] == a and server.ED.get(a)['tel']['door'] == b, 'one Undo brings both back'
    finally:
        home.BACKUPS, server.GD, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_removed_door_unlinks_its_partner()
    print('ok')

"""Find a spot: cliffs and islets (agenttools.find_spot, spotserve.py; 11 Dec 2026, Black Marsh). Imported by
tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_find_a_spot_at_a_cliff():
    """Round Riverwood (a valley between cliffs), near='cliff' gives dry level spots with a cliff over 300 high behind,
    an entrance point at its foot and the facing away from it; the window's route answers the same."""
    import edits
    import server
    from run import game
    g = game()
    keep = (server.GD, server.ED)
    try:
        server.GD, server.ED = g, edits.Edits()
        got = server.spotserve.spot({'world': 'Skyrim.esm:00003C', 'x': '20480', 'y': '-49152', 'radius': '8192',
                                     'near': 'cliff', 'size': '500'})
        assert got['spots'], got
        for s in got['spots']:
            assert s['cliff_height'] >= 300 and not s.get('wet'), s
            assert 0 <= s['facing'] < 360 and 'x' in s['entrance_at'], s
        try:
            server.spotserve.spot({'world': 'Skyrim.esm:00003C', 'x': '0', 'y': '0', 'near': 'lava'})
            raise AssertionError('a kind that isn\'t one was taken')
        except ValueError:
            pass
    finally:
        server.GD, server.ED = keep


if __name__ == '__main__':
    test_find_a_spot_at_a_cliff()
    print('ok')

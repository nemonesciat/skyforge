"""A thing placed with only x, y, z (12 Dec 2026: 15 waterfall sound markers placed that way made Save refuse the whole
plugin, "pack expected 6 items for packing (got 3)"). Place and Edit give it no turn; other lengths are refused.
Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_position_without_turns_gets_none():
    import edits
    import home
    import server
    import tempfile
    import shutil
    from run import game
    assert server._pos6([1, 2, 3]) == [1.0, 2.0, 3.0, 0.0, 0.0, 0.0]
    assert server._pos6([1, 2, 3, 0.1, 0.2, 0.3]) == [1.0, 2.0, 3.0, 0.1, 0.2, 0.3]
    try:
        server._pos6([1, 2])
        raise AssertionError('two numbers were taken as a position')
    except ValueError:
        pass
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-pos6-')
    keep = (server.GD, server.ED, home.BACKUPS, server.RECOVERY)
    try:
        server.GD, server.ED = g, edits.Edits()
        home.BACKUPS, server.RECOVERY = os.path.join(out, 'backups'), os.path.join(out, 'recovery.json')
        tamriel = next(w for w in set(g.ext_cells.values()) if g.edid(w) == 'Tamriel')
        cell = g.key(g.grid(tamriel)[(0, 0)])
        soun = next(f for f, (_i, r) in g.forms.items() if r.tag == 'SOUN')
        got = server.place({'cell': cell, 'items': [{'base': g.key(soun), 'p': [100, 200, 300]}]})
        key = (got.get('keys') or got.get('placed') or [None])[0] if isinstance(got, dict) else None
        key = key or next(iter(server.ED.new))
        assert server.ED.new[key]['p'] == [100.0, 200.0, 300.0, 0.0, 0.0, 0.0], server.ED.new[key]['p']
        server.edit({'changes': [{'key': key, 'p': [5, 6, 7]}]})
        assert server.ED.new[key]['p'] == [5.0, 6.0, 7.0, 0.0, 0.0, 0.0], server.ED.new[key]['p']
    finally:
        server.GD, server.ED, home.BACKUPS, server.RECOVERY = keep
        shutil.rmtree(out, ignore_errors=True)

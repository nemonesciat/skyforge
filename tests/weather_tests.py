"""Weathers of one's own (weatherserve.py): a variant of a game weather keeps each colour's brightness while its hue
turns toward the tint, leaves the sun, stars and glare alone, scales the fog distances, is one Undo, and saves and
reads back with the same field sizes as the game's. Temp folders only. Imported by tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_weather_variant():
    import edits
    import espwrite
    import gamedata
    import server
    import weatherserve as W
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-weather-')
    keep = (server.ACTIVE, server.NEW_NAME)
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'WeatherTest.esp'
    try:
        src = next(g.key(f) for f in g.forms if g.edid(f) == 'SkyrimFogMA')
        rows = server.record_plain(src)
        rows = rows.get('plain', []) if isinstance(rows, dict) else rows
        before = {r['path']: r.get('value') for r in rows if 'path' in r}
        n = len(server.ED.undo)
        got = W.make_variant({'from': src, 'edid': 'SkyforgeMarshHaze', 'tint': '#5a7a3a', 'amount': 0.6,
                              'dark': 0.8, 'fog': 0.5})
        assert len(server.ED.undo) == n + 1, 'one Undo'
        rows = server.record_plain(got['key'])
        rows = rows.get('plain', []) if isinstance(rows, dict) else rows
        after = {r['path']: r.get('value') for r in rows if 'path' in r}
        assert after['EDID'] == 'SkyforgeMarshHaze'
        for i in W.KEEP_ROWS:
            assert after['NAM0'][i] == before['NAM0'][i], i
        lum = lambda h: W._lum(W._rgb(h))
        moved = 0
        for i, (a, b) in enumerate(zip(before['NAM0'], after['NAM0'])):
            if i in W.KEEP_ROWS:
                continue
            for ca, cb in zip(a, b):
                if lum(ca) > 0.05:
                    assert abs(lum(cb) - 0.8 * lum(ca)) < 0.08, (i, ca, cb)     # (its brightness, times dark)
                    r, gg, bb = W._rgb(cb)
                    moved += gg >= r and gg >= bb                              # (green-leaning, as the tint)
        assert moved > 20, moved
        assert abs(after['FNAM.dayfar'] - 0.5 * before['FNAM.dayfar']) < 1
        espwrite.Writer(g, server.ED, 'WeatherTest.esp', out).write()
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'WeatherTest.esp')])
        try:
            f = next(f for f in g2.forms if f >> 24 == len(g2.plugins) - 1 and g2.edid(f) == 'SkyforgeMarshHaze')
            i, rec = g2.forms[f]
            mine = g2.plugins[i].fields(rec)
            j, orig = g.forms[g.from_key(src)]
            theirs = g.plugins[j].fields(orig)
            assert len(mine['NAM0']) == len(theirs['NAM0']) and len(mine['DALC']) == len(theirs['DALC'])
            assert mine['NAM0'] != theirs['NAM0']
        finally:
            for p in g2.plugins:
                p.close()
    finally:
        server.ACTIVE, server.NEW_NAME = keep
        shutil.rmtree(out, ignore_errors=True)

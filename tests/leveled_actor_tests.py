"""A leveled character list placed as a character (11 Dec 2026, Black Marsh's camps and road threats: the game places
LVLN as ACHR, the level picking who appears; Skyforge had refused them). Placed through server.place, saved, read back
as an ACHR whose base is the list; the view draws it as the list's first character. Temp folders only. Imported by
tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_leveled_list_placed_as_a_character():
    import actors
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import tes4
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-lvln-')
    keep = (home.BACKUPS, server.GD, server.ED)
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
        lvl = next(f for f, (_i, r) in g.forms.items() if r.tag == 'LVLN' and g.edid(f) == 'LCharBanditMelee1H')
        server.GD, server.ED = g, edits.Edits()
        got = server.place({'cell': g.key(mare), 'items': [{'base': g.key(lvl), 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}]})
        (key,) = got['keys']
        t = server.new_thing(key, server.ED.get(key), g.key(mare))
        assert t and t.get('actor'), t
        assert actors.parts(g, lvl)['parts'], 'drawn as the list\'s first character'
        espwrite.Writer(g, server.ED, 'Lvln.esp', out).write()
        p = tes4.PluginFile(os.path.join(out, 'Lvln.esp'))
        recs = [(rec.tag, p.fields(rec)) for rec, _path in p.walk() if rec.tag in ('ACHR', 'REFR')]
        p.close()
        assert len(recs) == 1 and recs[0][0] == 'ACHR', [r[0] for r in recs]
        g2 = gamedata.GameData(g.data_dir, [pl.path for pl in g.plugins] + [os.path.join(out, 'Lvln.esp')])
        placed = [r for r in g2.refs(mare) if r['base'] == lvl]
        assert len(placed) == 1, 'the list is the character\'s base'
        for pl in g2.plugins:
            pl.close()
    finally:
        home.BACKUPS, server.GD, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_leveled_list_placed_as_a_character()
    print('ok')

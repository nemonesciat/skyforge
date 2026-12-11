"""A leveled character list is never placed itself (11 Dec 2026, Black Marsh: 248 road threats placed as ACHR on their
LVLN crashed the game while it loaded their cell; all 10,504 of Skyrim.esm's placed characters stand on an NPC_). Placing
a LVLN is refused with a sentence that says what to do: a character whose Template is the list, placed as an ACHR.
Temp folders only. Imported by tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_leveled_list_placed_as_a_character():
    import edits
    import espwrite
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
        npc = next(f for f, (_i, r) in g.forms.items() if r.tag == 'NPC_' and g.edid(f) == 'LvlBanditMelee1H')
        server.GD, server.ED = g, edits.Edits()
        try:
            server.place({'cell': g.key(mare), 'items': [{'base': g.key(lvl), 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}]})
            raise AssertionError('a leveled list was placed')
        except ValueError as e:
            assert 'leveled list' in str(e) and 'Template' in str(e), e
        got = server.place({'cell': g.key(mare), 'items': [{'base': g.key(npc), 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}]})
        assert len(got['keys']) == 1
        espwrite.Writer(g, server.ED, 'Lvln.esp', out).write()
        p = tes4.PluginFile(os.path.join(out, 'Lvln.esp'))
        recs = [rec.tag for rec, _path in p.walk() if rec.tag in ('ACHR', 'REFR')]
        p.close()
        assert recs == ['ACHR'], recs
    finally:
        home.BACKUPS, server.GD, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_leveled_list_placed_as_a_character()
    print('ok')

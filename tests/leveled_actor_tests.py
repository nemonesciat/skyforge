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
        # (Health names a plugin saved before this rule: its character turned to stand on the list itself)
        import struct
        import gamedata
        import health
        import plugintree
        path = os.path.join(out, 'Lvln.esp')
        title = 'Characters placed on a leveled list'
        mine = lambda gg: [f for f in health.check(gg) if (f.get('plugin') or '').lower() == 'lvln.esp']
        g1 = gamedata.GameData(g.data_dir, [pl.path for pl in g.plugins] + [path])
        assert not [f for f in mine(g1) if f['title'] == title]
        for pl in g1.plugins:
            pl.close()
        tree = plugintree.Plugin.read(path)
        achr = next(r for r, _h, _p in tree.records() if r.tag == 'ACHR')
        data = bytearray(achr.data())
        pos = 0
        while pos + 6 <= len(data):
            t, size = bytes(data[pos:pos + 4]), struct.unpack_from('<H', data, pos + 4)[0]
            if t == b'NAME':
                struct.pack_into('<I', data, pos + 6, lvl & 0xFFFFFF)       # (master 0, Skyrim.esm)
                break
            pos += 6 + size
        achr.set_data(bytes(data), achr.flags)
        with open(path + '.tmp', 'wb') as f:
            for ch in tree.chunks():
                f.write(ch)
        os.replace(path + '.tmp', path)
        g2 = gamedata.GameData(g.data_dir, [pl.path for pl in g.plugins] + [path])
        found = [f for f in mine(g2) if f['title'] == title]
        for pl in g2.plugins:
            pl.close()
        assert found and found[0]['level'] == 'fix' and found[0]['count'] == 1, mine(g2)
    finally:
        home.BACKUPS, server.GD, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_leveled_list_placed_as_a_character()
    print('ok')

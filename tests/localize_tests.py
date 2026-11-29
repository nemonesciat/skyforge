"""Localized plugins and translations (localize.py): run by run.py (imported there). Temporary folders only."""
import os
import struct

import gamedata
import strings
import tes4


def _game():
    import run
    return run.game()


def test_strings_files_build_back():
    """The game's own strings files (Skyrim's, Update's) parse and build back byte for byte."""
    import localize
    g = _game()
    for stem in ('skyrim', 'update'):
        for kind in strings.TABLES:
            data = bytes(g.read_file('strings\\%s_english.%s' % (stem, kind)))
            assert localize.build(strings.parse(data, kind), kind) == data, (stem, kind)


def test_localized_master_round_trip():
    """Update.esm given its text back and localized again with its IDs kept: every record as it was (the list of
    fields that hold text is right), the same IDs with the same texts."""
    import localize
    import plugintree
    g = _game()
    path = g.plugins[g.names.index('update.esm')].path
    tree = plugintree.Plugin.read(path)
    before = [r.data() for r, _h, _p in tree.records()]
    tables, _read = localize.read_tables(g.read_file, 'Update.esm', 'english')
    keep, missing = localize.delocalize_tree(tree, tables)
    assert not missing and len(keep) > 1500 and not tree.header.flags & tes4.LOCALIZED
    again = localize.localize_tree(tree, keep)
    assert [r.data() for r, _h, _p in tree.records()] == before
    assert all(tables[k][sid] == t for k in again for sid, t in again[k].items())


def _name(g, fid):
    i, rec = g.forms[fid]
    return g.text(i, rec.tag, 'FULL', g.plugins[i].fields(rec).get('FULL', b''), fid)


def _raw(g, fid, tag='FULL'):
    i, rec = g.forms[fid]
    return g.plugins[i].fields(rec).get(tag)


def test_localize_save_and_translate():
    """A plugin saved, localized (its text in Strings files), loaded back with the same texts; saved again with new
    edits (its IDs kept, new ones added, old strings files backed up); its texts exported, a French translation
    imported and read back in French; delocalized with the same texts again. All in a temporary folder."""
    import tempfile
    import edits
    import espwrite
    import home
    import localize
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED = g, edits.Edits()
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    sword, dagger, steel = by('IronSword'), by('IronDagger'), by('SteelSword')
    book = next(f for f, (i, r) in g.forms.items() if r.tag == 'BOOK' and i == 0 and _name(g, f))
    server.record_edit({'key': g.key(sword), 'set': {'FULL': 'Skyforge Blade'}})
    server.record_edit({'key': g.key(book), 'set': {'FULL': 'Skyforge Notes', 'DESC': 'Line one.\r\nLine two: é ü.'}})
    server.record_new({'from': g.key(steel), 'set': {'FULL': 'Skyforge Second Blade', 'EDID': 'SkyforgeBlade2'}})
    w = espwrite.Writer(g, server.ED, 'Loc.esp', out)
    w.write()
    path = os.path.join(out, 'Loc.esp')
    new_fid = list(w.new_records.values())[0]
    # localize it
    got = localize.localize_file(path, 'english', home.BACKUPS)
    assert got['texts'] >= 4 and len(got['written']) == 3
    assert os.path.isfile(os.path.join(out, 'Strings', 'Loc_english.STRINGS'))
    load = lambda: gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    g2 = load()
    me = len(g2.plugins) - 1
    mine = (me << 24) | (new_fid & 0xFFFFFF)
    assert g2.plugins[me].localized and len(_raw(g2, sword)) == 4
    assert _name(g2, sword) == 'Skyforge Blade' and _name(g2, book) == 'Skyforge Notes' and _name(g2, mine) == 'Skyforge Second Blade'
    i, rec = g2.forms[book]
    assert g2.text(i, 'BOOK', 'DESC', g2.plugins[i].fields(rec)['DESC'], book) == 'Line one.\r\nLine two: é ü.'
    sword_id = _raw(g2, sword)
    # Save into the localized file: IDs kept, new texts added
    server.GD, server.ED = g2, edits.Edits()
    server.record_edit({'key': g2.key(dagger), 'set': {'FULL': 'Skyforge Knife'}})
    server.record_edit({'key': g2.key(book), 'set': {'FULL': 'Skyforge Notes, Revised'}})
    g2.plugins[me].close()
    got = espwrite.Writer(g2, server.ED, 'Loc.esp', out).write()
    assert got['strings'] and len(got['strings']['backups']) == 3 and got['strings']['languages'] == ['english']
    g3 = load()
    assert g3.plugins[me].localized and _raw(g3, sword) == sword_id
    assert _name(g3, sword) == 'Skyforge Blade' and _name(g3, dagger) == 'Skyforge Knife'
    assert _name(g3, book) == 'Skyforge Notes, Revised' and _name(g3, mine) == 'Skyforge Second Blade'
    assert struct.unpack('<I', _raw(g3, dagger))[0] > struct.unpack('<I', sword_id)[0]
    # a translation table out and a French one in
    text, n, have = localize.export_table(path, g3.read_file, 'english', 'french')
    assert n >= 5 and have == 0 and '<SSTXMLRessources>' in text
    sid = '%06X' % struct.unpack('<I', sword_id)[0]
    at = text.index('sID="%s"' % sid)
    a = text.index('<Dest>', at) + 6
    b = text.index('</Dest>', a)
    text = text[:a] + 'Lame de Skyforge' + text[b:]
    got = localize.import_table(path, g3.read_file, text, 'french', 'english', home.BACKUPS)
    assert got['translated'] == n and got['unknown'] == 0
    assert os.path.isfile(os.path.join(out, 'Strings', 'Loc_french.ILSTRINGS'))
    g4 = load()
    g4.lang = 'french'
    assert _name(g4, sword) == 'Lame de Skyforge' and _name(g4, dagger) == 'Skyforge Knife'
    assert _name(g3, sword) == 'Skyforge Blade'                          # (English as it was)
    i, rec = g4.forms[book]
    assert g4.text(i, 'BOOK', 'DESC', g4.plugins[i].fields(rec)['DESC'], book) == 'Line one.\r\nLine two: é ü.'
    csv_text, n2, have2 = localize.export_table(path, g4.read_file, 'english', 'french', 'csv')
    table, _meta = localize.parse_table(csv_text)
    assert (n2, have2) == (n, 1), (n2, have2, n)
    assert table[('strings', int(sid, 16))] == 'Lame de Skyforge'
    # delocalize: text back in the plugin
    for gd in (g2, g3, g4):
        for p in gd.plugins:
            p.close()
    got = localize.delocalize_file(path, 'english', g.read_file, home.BACKUPS)
    assert got['missing'] == 0
    g5 = load()
    assert not g5.plugins[me].localized and _raw(g5, sword) == b'Skyforge Blade\0'
    assert _name(g5, dagger) == 'Skyforge Knife' and _name(g5, mine) == 'Skyforge Second Blade'
    for p in g5.plugins:
        p.close()
    server.GD, server.ED = g, edits.Edits()

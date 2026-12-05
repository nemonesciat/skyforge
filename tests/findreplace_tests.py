"""Find Text's Replace (a tester, 4 Dec 2026: "Ctrl+F ... Replace text, like Notepad++"): Search and replace's Text tab
covers every plain text field the Record panel edits, not only names and descriptions. Saves go into temp folders
only. Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def test_replace_text_in_more_fields():
    """A book's text (DESC), prompts and short names are found and replaced like names: each row says what it is, one Undo,
    saved into a temp plugin and read back changed; fields not asked for stay out."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import tes4
    import useinfo
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')

    # a prompt (FLOR / ACTI RNAM) and a short name (NPC_ SHRT)
    tp = useinfo.text_preview(server, {'find': 'Harvest', 'replace': 'Gather', 'case': True, 'fields': ['RNAM']})
    assert tp['rows'] and all(r['field'] == 'RNAM' and r['what'] == 'prompt' for r in tp['rows'])
    assert any(r['type'] == 'FLOR' for r in tp['rows'])
    tp = useinfo.text_preview(server, {'find': 'Lydia', 'replace': 'Lyd', 'case': True, 'word': True, 'fields': ['SHRT']})
    assert any(r['type'] == 'NPC_' and r['what'] == 'short name' for r in tp['rows'])

    # a book's text: replaced in one book, saved, read back
    tb = {'find': 'Talos', 'replace': 'Tiber Septim', 'case': True, 'word': True, 'fields': ['DESC']}
    tp = useinfo.text_preview(server, tb)
    rows = [r for r in tp['rows'] if r['type'] == 'BOOK']
    assert rows and all(r['what'] == 'book text' for r in rows)
    # (names were not asked for: no FULL rows)
    assert not any(r['field'] == 'FULL' for r in tp['rows'])
    one = rows[0]
    got = useinfo.text_apply(server, dict(tb, only=[one['id']]))
    assert got['changed'] == 1 and len(server.ED.undo) == 1
    espwrite.Writer(g, server.ED, 'FindReplace.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'FindReplace.esp')])
    try:
        me = len(g2.plugins) - 1
        i, rec = g2.forms[g2.from_key(one['key'])]
        assert i == me
        raw = dict(tes4.iter_subrecords(g2.plugins[i].data(rec)))['DESC']
        text = g2.text(i, 'BOOK', 'DESC', raw, g2.from_key(one['key']))
        assert text == one['after'] and 'Tiber Septim' in text
    finally:
        for p in g2.plugins:
            p.close()
    server.ED.do_undo()
    assert not server.ED.records



def test_replace_dialogue_lines():
    """Dialogue lines (each response's NAM1) are found and replaced (a tester, 5 Dec 2026: Find Text found 186 lines with
    Talos, Replace offered ~10, the prompts). With only Dialogue lines (types INFO) no book or armour is touched; the
    change lays over the response's lines as the Dialogue card does, saved into a temp plugin and read back."""
    import edits
    import espwrite
    import gamedata
    import home
    import server
    import tes4
    import useinfo
    g = _game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    body = {'find': 'Talos', 'replace': 'Tiber', 'case': True, 'word': True,
            'fields': ['FULL', 'DESC', 'CNAM', 'DNAM', 'RNAM', 'SHRT', 'TNAM', 'RDMP', 'NAM1'], 'types': ['INFO']}
    tp = useinfo.text_preview(server, body)
    assert len(tp['rows']) > 100, len(tp['rows'])
    assert {r['type'] for r in tp['rows']} == {'INFO'} and any(r['field'] == 'NAM1' for r in tp['rows'])
    one = next(r for r in tp['rows'] if r['field'] == 'NAM1')
    got = useinfo.text_apply(server, dict(body, only=[one['id']]))
    assert got['changed'] == 1 and len(server.ED.undo) == 1
    # (the preview again sees the changed line from the edits, not the game's)
    again = useinfo.text_preview(server, dict(body, find='Tiber', replace='Talos'))
    assert any(r['key'] == one['key'] and r['n'] == one['n'] for r in again['rows'])
    espwrite.Writer(g, server.ED, 'ReplaceLines.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'ReplaceLines.esp')])
    try:
        fid = g2.from_key(one['key'])
        i, rec = g2.forms[fid]
        assert i == len(g2.plugins) - 1
        lines = [g2.text(i, 'INFO', 'NAM1', b, fid) for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'NAM1']
        assert lines[one['n']] == one['after'], (lines, one)
    finally:
        for p in g2.plugins:
            p.close()

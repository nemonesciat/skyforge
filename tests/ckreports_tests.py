"""The Creation Kit's Character and Gameplay menu reports (ckreports.py). Imported by tests/run.py."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _server():
    import edits
    import server
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    g = main.game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    return server, g


def test_ck_character_reports():
    """Over the whole load order: neutral lines (each a Neutral response with its quest and text), voice totals per
    quest, the relationships table, a quest's scene scripts, the idle tree; the active-file scope refuses without a
    saved active file."""
    import ckreports
    server, g = _server()
    t = time.time()
    n = ckreports.neutral_dialogue('all', limit=50)
    assert n['total'] > 1000 and len(n['rows']) == 50 and all(r['key'] for r in n['rows'])
    v = ckreports.voice_totals('all')
    assert v['lines'] > 20000 and v['rows'][0]['lines'] >= v['rows'][-1]['lines']
    mq = next(r for r in v['rows'] if r['quest'] == 'MQ101')
    assert mq['lines'] > 50 and mq['topics'] > 5, mq
    data, name = ckreports.relationships_csv('all')
    text = data.decode('utf-8-sig')
    assert text.startswith('Form ID,Editor ID,Plugin,Parent') and text.count('\r\n') > 500 and name.endswith('.csv')
    assert 'Lover' in text and 'Ally' in text
    mq101 = g.key(next(f for f in g.forms if g.forms[f][1].tag == 'QUST' and g.edid(f) == 'MQ101'))
    data, name = ckreports.scene_scripts('all', mq101)
    s = data.decode('utf-8-sig')
    assert 'Phase 1' in s and 'Actors:' in s and s.count('=====') >= 3, s[:400]
    got = ckreports.idle_tree()
    tree, acts = got['idles'], got['actions']
    keys = set(x['key'] for x in tree)
    assert len(tree) > 3000 and 30 < len(acts) < 120 and 'ActionMoveStart' in acts.values()     # (3,353 in Skyrim.esm + Update.esm)
    assert all(not x['parent'] or x['parent'] in keys or x['parent'] in acts for x in tree)
    try:
        ckreports.neutral_dialogue('active')
        assert False
    except ValueError:
        pass
    print('    reports in %.1f s' % (time.time() - t))

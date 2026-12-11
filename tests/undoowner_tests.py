"""Undo steps belong to whoever made them (11 Dec 2026, Black Marsh: two agents in one Skyforge, every step made while
one agent's long call ran was marked as that agent's, and "take back my last step" could take another's). Temp
folders only. Imported by tests/run.py."""
import json
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_undo_steps_belong_to_who_made_them():
    """Steps made at once by two threads (an agent's call and the user) are each marked as their maker's; an agent's
    tool call marks its own step; another agent can't take it back, the user's step is never an agent's."""
    import edits
    import home
    import mcpserver
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-owner-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Owner.esp'
        # (two threads at once: one an agent's, one the user's)
        ed = server.ED
        go = threading.Event()

        def agent_side():
            edits.who_is('alpha')
            go.wait()
            ed.apply('Place 3', {'+X1': {'a': 1}})
            edits.who_is(None)
        t = threading.Thread(target=agent_side)
        t.start()
        go.set()
        ed.apply('Move it', {'+X2': {'b': 2}})                 # (the user's, meanwhile)
        t.join()
        labels = sorted(l for l, _s in ed.undo)
        assert labels == sorted(['Move it', edits.MARK + 'alpha: Place 3']), labels
        server.ED = edits.Edits()

        def session(name):
            r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'clientInfo': {'name': name}}}, None)
            return sid

        def call(sid, tool, **a):
            res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                                            'params': {'name': tool, 'arguments': a}}, sid)['result']
            return res['isError'], res['content'][0]['text']
        a, b = session('alpha'), session('beta')
        iron = next(g.key(f) for f in g.forms if g.forms[f][1].tag == 'WEAP' and g.edid(f) == 'IronSword')
        err, text = call(a, 'new_record', **{'from': iron, 'edid': 'OwnerTestSword'})
        assert not err, text
        assert server.ED.undo[-1][0].startswith(edits.MARK + 'alpha:'), server.ED.undo[-1][0]
        err, text = call(b, 'undo_last_change')
        assert err and "another agent" in text, text            # (beta can't take alpha's step back)
        server.ED.apply('Paint the ground', {'+X3': {'c': 3}})  # (the user's: never an agent's)
        assert server.ED.undo[-1][0] == 'Paint the ground'
        err, text = call(a, 'undo_last_change')
        assert err and "user" in text, text
        assert edits.who() is None                              # (nothing left marked on this thread after a call)
    finally:
        edits.who_is(None)
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY) = keep
        import shutil
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_undo_steps_belong_to_who_made_them()
    print('ok')

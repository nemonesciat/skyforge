"""Stand-in keys outlive a Save (savedkeys.py; 11 Dec 2026, Black Marsh: cells pointed at music regions by stand-ins
from before a Save stopped the next Save, and a stand-in could name a different new thing once numbering started
again). Temp folders only. Imported by tests/run.py."""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_stand_in_keys_outlive_a_save():
    """A record, a place and a placed thing made, saved (a temp plugin): their stand-ins are remembered with their
    saved keys; the next edits never give out the same numbers; an agent's call with an old stand-in reaches the saved
    record and is told so; a stand-in among the unsaved edits is left alone; the map comes back after a restart."""
    import edits
    import espwrite
    import home
    import mcpserver
    import savedkeys
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-keys-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY,
            os.environ.get('SKYFORGE_SAVED_KEYS'), dict(savedkeys.MAP), savedkeys.NEXT)
    os.environ['SKYFORGE_SAVED_KEYS'] = os.path.join(out, 'saved-keys.json')
    savedkeys.MAP.clear()
    savedkeys.NEXT = 0x800
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Keys.esp'
        r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                           'params': {'protocolVersion': '2025-06-18', 'clientInfo': {'name': 'tester'}}}, None)

        def call(tool, **a):
            res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                                            'params': {'name': tool, 'arguments': a}}, sid)['result']
            assert not res['isError'], res['content'][0]['text']
            return json.loads(res['content'][0]['text'])
        iron = next(g.key(f) for f in g.forms if g.forms[f][1].tag == 'WEAP' and g.edid(f) == 'IronSword')
        rec = call('new_record', **{'from': iron, 'edid': 'KeysTestSword'})['key']
        place = call('new_interior', name='Keys Test Room')['key']
        thing = server.place({'cell': place, 'items': [{'base': iron, 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}]})['keys'][0]
        assert rec.startswith('+R') and place.startswith('+C') and thing.startswith('+'), (rec, place, thing)
        before = server.ED.next
        w = espwrite.Writer(g, server.ED, 'Keys.esp', out)
        w.write()
        server._remember_keys(w, 'Keys.esp', server.ED.next)
        saved = {k: savedkeys.MAP.get(k) for k in (rec, place, thing)}
        assert all(v and v.startswith('Keys.esp:') for v in saved.values()), saved

        # (the next run of edits: numbers past every one given out, so an old stand-in can't name a new thing)
        server.ED = edits.Edits()
        assert server.ED.next >= before, (hex(server.ED.next), hex(before))
        assert server.ED.new_record_key() not in (rec, place, thing)

        # (an old stand-in in a request: read as its saved key, and said)
        got, moved = savedkeys.translate({'cell': place, 'items': [{'base': rec}], 'text': 'keep ' + rec},
                                         server.keys_live)
        assert got['cell'] == saved[place] and got['items'][0]['base'] == saved[rec], got
        assert got['text'] == 'keep ' + rec                      # (only whole keys)
        assert moved == {place: saved[place], rec: saved[rec]}, moved
        # (through an agent's call: the saved record is the one reached, and the answer names the move. The saved
        # plugin isn't loaded here, so the call itself may be refused; the translation shows in the refusal's key)
        res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
                                        'params': {'name': 'get_record', 'arguments': {'key': rec}}}, sid)['result']
        text = res['content'][0]['text']
        assert saved[rec] in text and ('%s is now %s' % (rec, saved[rec]) in text or 'keys_moved' in text), text[:300]

        # (a stand-in among the unsaved edits is never translated)
        server.ED.records['%' + rec] = {'_from': iron, '_type': 'WEAP', 'EDID': 'Again'}
        got, moved = savedkeys.translate({'key': rec}, server.keys_live)
        assert got['key'] == rec and not moved
        del server.ED.records['%' + rec]

        # (after a restart: the map and the numbering come back from the home folder)
        savedkeys.MAP.clear()
        savedkeys.NEXT = 0x800
        savedkeys._loaded = False
        assert savedkeys.start() >= before
        assert savedkeys.MAP.get(thing) == saved[thing]
    finally:
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY, env, m, n) = keep
        if env is None:
            os.environ.pop('SKYFORGE_SAVED_KEYS', None)
        else:
            os.environ['SKYFORGE_SAVED_KEYS'] = env
        savedkeys.MAP.clear()
        savedkeys.MAP.update(m)
        savedkeys.NEXT = n
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_stand_in_keys_outlive_a_save()
    print('ok')

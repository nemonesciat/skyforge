"""Unsaved-work copies are listed without reading them whole (the Black Marsh showcase, 9 Dec 2026: three copies of
hundreds of MB were read in full at every start, minutes and gigabytes before Skyforge answered)."""
import json
import os
import tempfile


def test_recovery_copies_listed_by_their_head():
    """A big copy is listed from its first bytes (its edits are never parsed: here they aren't even JSON) with its
    size; a small one is read whole, and counts kept beside a copy (<copy>.info) are used instead; the start-up offer and
    'another Skyforge's copy' read only the head too."""
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = (home.BACKUPS, server.RECOVERY, server._recovery_waiting[0])
    try:
        home.BACKUPS = os.path.join(out, 'backups')
        os.makedirs(home.BACKUPS)
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server._REC_SEEN.clear()
        head = {'active': 'Big.esp', 'when': 1765000000.0, 'pid': 1, 'load': {'plugins': ['Big.esp']}}
        with open(server.RECOVERY, 'w', encoding='utf-8') as f:
            f.write(json.dumps(head)[:-1] + ', "edits": ')
            f.write('x' * (server.RECOVERY_BIG + 1024))           # (not JSON: a whole read would fail)
        small = os.path.join(home.BACKUPS, 'recovery-20261208-101010.json')
        with open(small, 'w', encoding='utf-8') as f:
            json.dump(dict(head, active='Small.esp', edits={'refs': {'a': 1, 'b': 2}, 'new': {'+000800': {}}}), f)
        server._recovery_waiting[0] = True
        got = {r['id']: r for r in server.recoveries()}
        big = got['recovery.json']
        assert big['plugin'] == 'Big.esp' and big['changed'] == -1 and big['size'] > server.RECOVERY_BIG, big
        s = got['recovery-20261208-101010.json']
        assert (s['plugin'], s['changed'], s['new']) == ('Small.esp', 2, 1), s
        assert not os.path.exists(small + '.info'), 'listing writes nothing'
        server._rec_counts_keep(small, {'changed': 5, 'new': 0})       # (as keep_recovery keeps them)
        server._REC_SEEN.clear()
        s2 = {r['id']: r for r in server.recoveries()}['recovery-20261208-101010.json']
        assert s2['changed'] == 5, 'the kept counts are used, not the file read again'
        found = server.recovery_found()
        assert found and found['plugin'] == 'Big.esp' and found['changed'] == -1, found
        assert server._rec_head(server.RECOVERY)['pid'] == 1
    finally:
        home.BACKUPS, server.RECOVERY, server._recovery_waiting[0] = keep
        server._REC_SEEN.clear()

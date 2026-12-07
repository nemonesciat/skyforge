"""Find what crashes (findcrash.py, findcrashserve.py) against a pretend game: the real game is never started.
Imported by tests/run.py."""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

KINDS = ['Cypress', 'Fern', 'MossRock', 'Mushroom', 'Lianas', 'Palm', 'Reeds', 'Lily', 'Bamboo', 'Banana']


def _search(crashes, hint=None, flaky=False, names=KINDS):
    import findcrash
    seen = {'n': 0, 'culprit': 0}

    def ask(present):
        seen['n'] += 1
        got = 'crash' if crashes(set(present)) else 'loads'
        if flaky and got == 'crash' and present == ['MossRock']:
            seen['culprit'] += 1
            if seen['culprit'] > 1:
                return 'loads'
        return got
    s = findcrash.Search(names, ask, hint=lambda: hint, sizes={n: i + 1 for i, n in enumerate(names)})
    return s.run(), seen['n']


def test_find_what_crashes_search():
    """One kind that crashes is found in a handful of rounds (both ends checked first, the kind loaded twice alone);
    a crash log's kind is tried first and saves rounds; two kinds that crash only together are named as such; nothing to
    find when everything loads, or when it crashes with none of them; a crash that comes and goes is said to."""
    res, n = _search(lambda p: 'MossRock' in p)
    assert res['found'] == 'MossRock' and n <= 2 + 2 * 4 + 1, (res, n)
    assert res['steps'][0]['present'] == KINDS and res['steps'][1]['present'] == []
    assert [s['got'] for s in res['steps'][-2:]] == ['crash', 'crash'] and res['steps'][-1]['present'] == ['MossRock']
    hinted, n2 = _search(lambda p: 'MossRock' in p, hint='MossRock')
    assert hinted['found'] == 'MossRock' and n2 == 4, (hinted, n2)       # (all, none, the hinted kind, once more)
    together, _n = _search(lambda p: {'Cypress', 'Banana'} <= p)
    assert together['found'] is None and set(together['together']) >= {'Cypress', 'Banana'}, together
    assert 'only together' in together['why']
    none, n3 = _search(lambda p: False)
    assert none['found'] is None and n3 == 1 and 'didn\'t crash' in none['why'], none
    saved, n4 = _search(lambda p: True)
    assert saved['found'] is None and n4 == 2 and 'what\'s saved' in saved['why'], saved
    flaky, _n = _search(lambda p: 'MossRock' in p, flaky=True)
    assert flaky['found'] is None and 'comes and goes' in flaky['why'], flaky


def test_find_what_crashes_groups_and_copies():
    """Placed things are grouped by their base's family (numbers dropped), a game thing turned into another kind goes
    with that kind, ground and navmesh are kinds of their own; a test copy keeps only the kinds asked for, and new
    records and places always."""
    import edits
    import findcrash
    ed = edits.Edits()
    names = {'X:000801': 'MM_MossRock01', 'X:000802': 'MM_MossRock05', 'X:000803': 'MM_Fern02', '+R000801': 'MM_Lily01'}
    ed.new['+000800'] = {'base': 'X:000801', 'cell': 'C', 'p': [0] * 6, 's': 1.0}
    ed.new['+000801'] = {'base': 'X:000802', 'cell': 'C', 'p': [0] * 6, 's': 1.0}
    ed.new['+000802'] = {'base': '+R000801', 'cell': 'C', 'p': [0] * 6, 's': 1.0}
    ed.refs['Skyrim.esm:012345'] = {'base': 'X:000803', 'p': [0] * 6, 's': 1.0}
    ed.refs['Skyrim.esm:012346'] = {'p': [1] * 6, 's': 1.0}
    ed.land['#Skyrim.esm:000D74'] = {'h': [0] * 1089}
    ed.records['%+R000801'] = {'_from': 'X:000803', '_type': 'STAT', 'EDID': 'MM_Lily01'}
    ed.places['+C000801'] = {'kind': 'interior', 'edid': 'MyRoom'}
    gs = findcrash.groups(ed, None, names.get)
    assert sorted(gs) == ['Game things moved or removed', 'Ground', 'MM_Fern', 'MM_Lily', 'MM_MossRock'], sorted(gs)
    assert len(gs['MM_MossRock']) == 2 and gs['MM_Fern'] == [('ref', 'Skyrim.esm:012345')]
    cp = findcrash.keep_only(ed, gs, ['MM_MossRock'])
    assert sorted(cp.new) == ['+000800', '+000801'] and not cp.refs and not cp.land, (cp.new, cp.refs)
    assert '%+R000801' in cp.records and '+C000801' in cp.places
    assert len(ed.new) == 3 and len(ed.refs) == 2 and ed.land, 'the edits themselves were changed'


def test_find_what_crashes_job():
    """The job's rounds with a pretend Play: the game comes up, a test copy holding the bad kind dies at once, one
    without it lives past ALIVE and is closed; the job finds the kind and closes the game every round it loaded."""
    import edits
    import findcrash
    import findcrashserve as F
    import playtest
    ed = edits.Edits()
    for i, k in enumerate(KINDS):
        ed.new['+%06X' % (0x800 + i)] = {'base': 'X:%06X' % (0x900 + i), 'cell': 'C', 'p': [0] * 6, 's': 1.0}
    name_of = {'X:%06X' % (0x900 + i): k for i, k in enumerate(KINDS)}.get
    gs = findcrash.groups(ed, None, name_of)
    game = {'on': False, 'closed': 0, 'played': 0}
    keep = (playtest.game_running, dict(playtest.STATE))

    def play(body, unsaved=None):
        assert body['mode'] == 'here' and unsaved is not None
        game['played'] += 1
        bad = any(n['base'] == 'X:%06X' % (0x900 + KINDS.index('MossRock')) for n in unsaved.new.values())
        game['on'] = True
        if bad:
            threading.Timer(0.15, lambda: game.update(on=False)).start()

    def close():
        game['closed'] += 1
        game['on'] = False
    try:
        playtest.game_running = lambda: game['on']
        playtest.STATE.update(running=False, last=None)
        F.JOB.clear()
        F.JOB.update(state='running', steps=[], started=time.time(), stop=False)
        F.run(ed, gs, {}, {'mode': 'here', 'cell': 'C', 'p': [0, 0, 0, 0]}, play=play, close=close, alive=0.6,
              start_wait=3, poll=0.05)
        assert F.JOB['state'] == 'done' and F.JOB['result']['found'] == 'MossRock', F.JOB
        loads = sum(1 for s in F.JOB['steps'] if s['got'] == 'loads')
        assert game['closed'] == loads and game['played'] == len(F.JOB['steps']), (game, F.JOB['steps'])
    finally:
        playtest.game_running = keep[0]
        playtest.STATE.clear()
        playtest.STATE.update(keep[1])
        F.JOB.clear()
        F.JOB['state'] = 'none'

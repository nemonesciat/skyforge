"""The toolbar's Group (edits.Edits.group_open / group_close; app.js groupToggle): what's done while it's on becomes
one Undo, steps from before it stay their own, Undo past its start and Redo don't fold them in. Imported by
tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_edit_group():
    import edits
    e = edits.Edits()
    mv = lambda x: e.apply('Move', {'A': {'p': [x]}})
    mv(1)                                   # before the group
    e.group_open()
    mv(2); mv(3); mv(4)
    e.do_undo()                             # Undo works inside it
    assert e.get('A') == {'p': [3]} and e.group_state()['n'] == 2
    mv(5)
    label = e.group_close()
    assert label.startswith('Group: 3 changes'), label
    assert len(e.undo) == 2 and e.undo[0][0] == 'Move'
    e.do_undo()
    assert e.get('A') == {'p': [1]}, 'one Undo takes the whole group back'
    e.do_undo()
    assert e.get('A') is None and e.summary()['group'] is None

    # Undo past the start of an open group, then Redo: the earlier step comes back as its own, not the group's
    e = edits.Edits()
    mv(1); mv(2)
    e.group_open()
    mv(3)
    e.do_undo(); e.do_undo()                # the group's step, then one from before it
    e.do_redo(); e.do_redo()
    mv(4)
    e.group_close()
    assert [u[0] for u in e.undo] == ['Move', 'Move', e.undo[2][0]] and e.undo[2][0].startswith('Group: 2 changes')
    e.do_undo()
    assert e.get('A') == {'p': [2]}

    # Undo past the start, then a new change: nothing from before is folded in
    e = edits.Edits()
    mv(1); mv(2)
    e.group_open()
    e.do_undo()                             # (from before the group)
    mv(9)
    e.group_close()
    assert len(e.undo) == 2 and e.undo[0][0] == 'Move' and e.undo[1][0].startswith('Group: 1 change')
    assert e.group_close() is None, 'closing a closed group does nothing'

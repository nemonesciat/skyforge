"""Small editor basics that need the server: the Undo history list (Edit › Undo history)."""
S = None            # (server.py)


def bind(server):
    global S
    S = server


def undo_list(_q=None):
    """The steps Undo and Redo would take, newest first: {undo: [label], redo: [label]}."""
    ed = S.ED
    return {'undo': [lab for lab, _b in reversed(ed.undo)][:200],
            'redo': [lab for lab, _b in reversed(getattr(ed, 'redo', []))][:200]}


GET = {'/api/undo/list': undo_list}

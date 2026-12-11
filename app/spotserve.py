"""Find a spot from the window (right-click outside › Find a spot near here…; GET /api/spot?world=&x=&y=&near=&size=&radius=):
agenttools.find_spot as it is, for the user too (11 Dec 2026, Black Marsh: cliff entrances and islets were searched for
by hand-written scripts)."""
S = None


def bind(server):
    global S
    S = server


class _Asker:
    """What find_spot reads of an agent: the server, the open place, the world last looked at."""
    def __init__(self, srv):
        self.srv, self.cell, self.last_world = srv, None, None


def spot(q):
    import agenttools
    num = lambda k, d=None: float(q[k]) if q.get(k) not in (None, '') else d
    near = q.get('near') or None
    if near not in (None, 'water', 'road', 'cliff', 'islet'):
        raise ValueError('near is one of water, road, cliff, islet (or none: flat and clear).')
    return agenttools.x_find_spot(_Asker(S), x=num('x'), y=num('y'), radius=num('radius', 8192), near=near,
                                  size=num('size', 500), world=q.get('world'))


GET = {'/api/spot': spot}

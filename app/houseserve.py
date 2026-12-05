"""The server's side of New house (house.py: one of the game's own houses of a style, kind and size, rebuilt as a new
interior). The game's houses are listed once a load in a thread (~6 s; GET /api/house says 'learning' meanwhile);
POST /api/house/plan picks the house (the seed chooses among those of the size) and GET /api/house/plan gives its
preview (an outline of its pieces by floor); Make (POST /api/house) puts it into a new interior as one Undo: the place
with the house's own look (like = its cell: lighting, image space, music), every piece of its shell (walls, floors,
stairs, upper floors), doors, lights and light effects; with contents, its furniture and things too (nothing a quest,
person or script uses); then, as asked, a player home and a navmesh. Routes go on landserve's (GET in the lock, FREE
before it), as townserve's do."""
import threading

import house
import landserve

S = None
_CAT = {'gd': None, 'cat': None, 'state': 'none', 'error': ''}
_JOB = {'job': None}
_LEARN = {'proc': None}            # (kept for _stop_helpers: no process any more)


def bind(server):
    global S
    S = server
    landserve.GET.update(GET)
    landserve.FREE.update(FREE)


def _catalogue():
    """The game's houses for the load order now, or None while they're being listed (started here if need be)."""
    gd = S.GD
    if _CAT['gd'] is gd and _CAT['cat'] is not None:
        return _CAT['cat']
    if _CAT['gd'] is not gd:                            # (a failed listing waits for learn_start to be asked again)
        _CAT.update(gd=gd, cat=None, state='learning', error='')

        def run():
            try:
                cat = house.catalogue(gd)
                if _CAT['gd'] is gd:
                    _CAT.update(cat=cat, state='ready')
            except Exception as e:                      # (said in the dialog, not swallowed)
                if _CAT['gd'] is gd:
                    _CAT.update(state='error', error=str(e) or type(e).__name__)
        threading.Thread(target=run, name='house-list', daemon=True).start()
    return None


def learnt():
    return _catalogue()


def status(q=None):
    """GET /api/house: {state: learning | ready | error, what; ready: kits, sizes, kinds}."""
    cat = _catalogue()
    if cat is not None:
        return {'state': 'ready', 'kits': house.kits(cat), 'sizes': list(house.SIZES),
                'kinds': [[k, v['label']] for k, v in house.KINDS.items()]}
    if _CAT['state'] == 'error':
        return {'state': 'error', 'error': 'Listing the game\'s houses failed: ' + _CAT['error']}
    return {'state': 'learning', 'done': 0, 'total': 0, 'what': "Listing the game's houses"}


def learn_start(body=None):
    """POST /api/house/learn: start listing the game's houses (seconds; nothing to do when listed)."""
    if _CAT['state'] == 'error' and _CAT['gd'] is S.GD:
        _CAT.update(gd=None)                            # (asked again: try again)
    return status()


OPTS = ('kit', 'size', 'kind', 'seed')


def _outline(h):
    """The house's pieces for the preview: [x, y, floor] with x, y rounded, floors numbered from the lowest."""
    pts = h['outline']
    if not pts:
        return [], []
    levels = h.get('levels') or [min(p[2] for p in pts)]      # (house.catalogue's: heights with 6+ pieces)
    out = []
    for x, y, z in pts:
        f = max([i for i, lz in enumerate(levels) if z >= lz - 32] or [0])
        out.append([x, y, f])
    return out, levels


def plan_start(body):
    """POST /api/house/plan {kit, size, kind, seed}: which house to build, and its preview."""
    cat = _catalogue()
    if cat is None:
        raise ValueError("Skyforge is still listing the game's houses: try again in a few seconds.")
    kit = body.get('kit')
    if kit not in cat:
        raise ValueError('The game has no houses built from that style of pieces. The styles: %s.' % ', '.join(
            house.KITS.get(k, k) for k in cat))
    old = _JOB['job']
    opts = {k: body[k] for k in OPTS if k in body}
    opts['seed'] = int(opts.get('seed', 0))
    job = {'id': (old['id'] + 1) if old else 1, 'state': 'working', 'done': 0, 'total': 0,
           'what': 'Choosing a house', 'opts': opts, 'got': None, 'error': ''}
    _JOB['job'] = job
    try:
        job['got'] = house.plan(cat, kit, opts.get('size', 'medium'), opts.get('kind', 'home'), opts['seed'])
        job['state'] = 'ready'
    except ValueError as e:
        job.update(state='error', error=str(e))
    return plan_job()


def plan_job(q=None):
    """GET /api/house/plan: the chosen house's preview."""
    job = _JOB['job']
    if not job:
        return {'state': 'none'}
    out = {k: job[k] for k in ('id', 'state', 'done', 'total', 'what', 'error', 'opts')}
    h = job['got']
    if job['state'] == 'ready' and h:
        pts, levels = _outline(h)
        name = h['edid']
        try:
            name = S.GD.name(S.GD.from_key(h['cell'])) or name
        except (KeyError, ValueError):
            pass
        out['preview'] = {'source': h['cell'], 'edid': h['edid'], 'name': name, 'floors': len(levels) or 1,
                          'pieces': h['pieces'], 'others': h['others'], 'outline': pts, 'entrance': h['entrance']}
    return out


def _view_from(h):
    """Where the camera starts: a step in from the entrance door towards the middle of the ground floor, at eye height,
    looking in. ([x, y, z], yaw as the Render Window's: radians from +x, anticlockwise.)"""
    import math
    low = h['levels'][0] if h.get('levels') else 0
    ground = [p for p in h['outline'] if p[2] < low + 192] or h['outline'] or [[0, 0, 0]]
    cx = sum(p[0] for p in ground) / len(ground)
    cy = sum(p[1] for p in ground) / len(ground)
    ent = h.get('entrance')
    if not ent:
        return [cx, cy, low + 160], 0.0
    x, y, z = ent[:3]
    d = math.hypot(cx - x, cy - y) or 1.0
    step = min(220.0, d * 0.5)
    return [x + (cx - x) * step / d, y + (cy - y) * step / d, z + 110], math.atan2(cy - y, cx - x)


def make(body):
    """POST /api/house {job, name, furnish, home, housecarl, navmesh}: the chosen house into a new interior, as one
    Undo. furnish: true = the house's own furniture and things. {key, entrance, look, placed, home, navmesh, edits}."""
    job = _JOB['job']
    if not job or job['state'] != 'ready' or int(body.get('job', 0)) != job['id']:
        raise ValueError('That house is gone: choose it again.')
    h, opts = job['got'], job['opts']
    kind = opts.get('kind', 'home')
    GD, ED = S.GD, S.ED
    with S._lock:
        if not S._known_cell(h['cell']):
            raise ValueError("The house this was to be built from isn't in the load order now.")
        name = (body.get('name') or '').strip() or '%s %s' % (house.KITS.get(opts['kit'], 'New').split(' (')[0],
                                                              house.KINDS[kind]['label'])
        key = ED.new_place_key()
        changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name,
                         'like': h['cell'], 'house': {'kit': opts['kit'], 'opts': opts, 'kind': kind, 'from': h['cell']}}}
        n = 0
        for it in house.pieces(GD, h['cell'], contents=bool(body.get('furnish', True))):
            changes[ED.new_key()] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']],
                                     's': float(it.get('s', 1.0))}
            n += 1
        title = 'New house: %s (from %s)' % (name, h['edid'])
        n0 = len(ED.undo)
        ED.apply(title, changes)
        made_home = None
        if body.get('home'):
            try:
                made_home = S.home_make({'cell': key, 'name': name, 'housecarl': bool(body.get('housecarl'))}).get('home')
            except (ValueError, KeyError) as e:
                made_home = {'why': str(e)}
        nav = None
        if body.get('navmesh'):
            try:
                r = S.navmesh_generate({'cell': key})
                nav = r.get('stats') or r.get('why') or 'previewed'
            except (ValueError, KeyError) as e:
                nav = str(e)
        ED.merge_last(len(ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
        job['state'] = 'used'
        at, look = _view_from(h)
        return {'key': key, 'entrance': at, 'look': look,
                'from': h['edid'], 'placed': n, 'home': made_home, 'navmesh': nav, 'edits': ED.summary()}


GET = {'/api/house': status, '/api/house/plan': plan_job}
FREE = {'/api/house/learn': learn_start, '/api/house/plan': plan_start, '/api/house': make}

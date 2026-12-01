"""The server's side of New house (houselearn.py learns the game's houses as tiles, house.py lays one out): learning
as its own low-priority process, once a load order (cache/houselearn-<hash>.json); a layout made in a thread (GET
/api/house/plan says how far, then the preview: rooms, doorways, the entrance, what the check found); Make puts the
one previewed into a new interior as one Undo: the place (its look, XCLL and lighting template, copied from the game
house most of its tiles came from), every piece, door, light and light effect, the entrance door at the front, the
rooms kept with the place; then, as asked, each room furnished as the kind of house, the place made a player home,
a navmesh. Routes go on landserve's (GET in the lock, FREE before it), as townserve's do."""
import json
import os
import subprocess
import sys
import threading

import dunshell
import home
import hostos
import house
import houselearn
import landserve

S = None
_LEARN = {'proc': None, 'data': None, 'name': None, 'last': None}
_JOB = {'job': None, 'shapes': None}


def bind(server):
    global S
    S = server
    landserve.GET.update(GET)
    landserve.FREE.update(FREE)


def _skip():
    return S.ACTIVE or S.NEW_NAME


def _files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'houselearn-job.json'), os.path.join(folder, 'houselearn-status.json')


def learnt():
    """What was learnt (read once a load order, kept), or None."""
    name = houselearn.cache_name(S.GD, _skip())
    if _LEARN['name'] != name:
        _LEARN['data'] = houselearn.cached(S.GD, _files()[0], _skip())
        _LEARN['name'] = name if _LEARN['data'] is not None else None
    return _LEARN['data']


def status(q=None):
    """GET /api/house: {state: none | learning | ready | error, done, total, what; ready: kits, sizes, kinds}."""
    folder, _job, st_path = _files()
    if os.path.isfile(os.path.join(folder, houselearn.cache_name(S.GD, _skip()))) and learnt() is not None:
        return {'state': 'ready', 'kits': house.kits(learnt()), 'sizes': list(house.SIZES),
                'kinds': [[k, v['label']] for k, v in house.KINDS.items()]}
    p = _LEARN['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(st_path, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write: the last one read)
        st = dict(_LEARN.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _LEARN['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'Learning stopped (code %s).' % p.returncode}
    if st.get('state') == 'running':
        st['state'] = 'learning'
    return st


def learn_start(body=None):
    """POST /api/house/learn: start learning the game's houses (nothing happens if learnt or learning already)."""
    st = status()
    if st['state'] in ('ready', 'learning'):
        return st
    hostos.need_memory('houses', "Learning the game's houses")         # (measured needs: hostos.NEEDS_MB)
    folder, job, st_path = _files()
    os.makedirs(folder, exist_ok=True)
    lo = getattr(S, 'LOADOUT', None)
    home.write_json(job, {'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': _skip(),
                          'mo2': lo.spec() if lo and hasattr(lo, 'spec') else
                          ([lo.instance.folder, lo.profile] if lo else None),
                          'out': folder, 'status': st_path, 'limit': (body or {}).get('limit')})
    if os.path.isfile(st_path):
        os.remove(st_path)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _LEARN['last'] = None
    _LEARN['proc'] = subprocess.Popen(
        [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'houselearn.py'), job],
        creationflags=flags, stdout=subprocess.DEVNULL, stderr=open(os.path.join(folder, 'houselearn-log.txt'), 'w'))
    return {'state': 'learning', 'done': 0, 'total': 0, 'what': 'Starting'}


OPTS = ('kit', 'size', 'kind', 'seed', 'wings', 'rooms')


def plan_start(body):
    """POST /api/house/plan {kit, size, kind, seed, wings}: a layout made in a thread, each try checked for leaks."""
    data = learnt()
    if data is None:
        raise ValueError("Skyforge hasn't learnt the game's houses yet.")
    kit = body.get('kit')
    if kit not in data['kits']:
        raise ValueError('Skyforge has not learnt that kit of houses.')
    old = _JOB['job']
    if old and old['state'] == 'working':
        raise ValueError('A house is being laid out already.')
    opts = {k: body[k] for k in OPTS if k in body}
    opts['seed'] = int(opts.get('seed', 0))
    job = {'id': (old['id'] + 1) if old else 1, 'state': 'working', 'done': 0, 'total': 0,
           'what': 'Laying it out', 'opts': opts, 'got': None, 'error': ''}
    _JOB['job'] = job
    gd = S.GD
    if _JOB['shapes'] is None or _JOB['shapes'].gd is not gd:
        _JOB['shapes'] = dunshell.Shapes(gd)
    shapes = _JOB['shapes']

    def progress(done, total, what):
        job.update(done=done, total=total, what=what)

    def run():
        try:
            job['got'] = house.plan(data, opts['kit'], opts.get('size', 'medium'), opts.get('kind', 'home'),
                                    opts['seed'], bool(opts.get('wings', True)), shapes, gd, rooms=opts.get('rooms'),
                                    progress=progress)
            job['state'] = 'ready'
        except Exception as e:
            job.update(state='error', error=str(e) or type(e).__name__)
    threading.Thread(target=run, name='house-plan', daemon=True).start()
    return plan_job()


def plan_job(q=None):
    """GET /api/house/plan: how the layout is getting on; when ready, its preview."""
    job = _JOB['job']
    if not job:
        return {'state': 'none'}
    out = {k: job[k] for k in ('id', 'state', 'done', 'total', 'what', 'error', 'opts')}
    got = job['got']
    if job['state'] == 'ready' and got:
        out['preview'] = {'rooms': got['rooms'], 'doors': got['doors'], 'entrance': got['entrance'],
                          'door': got['door'], 'tiles': got['tiles'], 'counts': got['counts'],
                          'report': {k: v for k, v in got['report'].items() if k not in ('leak_at', 'wrong_at')},
                          'leak_at': got['report'].get('leak_at', [])[:20]}
    return out


def make(body):
    """POST /api/house {job, name, furnish, fullness, home, housecarl, navmesh}: the previewed layout into a new
    interior, as one Undo. {key, entrance, look, rooms, counts, furnished, home, navmesh, edits}."""
    job = _JOB['job']
    if not job or job['state'] != 'ready' or int(body.get('job', 0)) != job['id']:
        raise ValueError('That layout is gone: lay it out again.')
    got, data = job['got'], learnt()
    opts = job['opts']
    K = data['kits'][opts['kit']]
    kind = opts.get('kind', 'home')
    GD, ED = S.GD, S.ED
    with S._lock:
        like = next((c for c in got['like'] if S._known_cell(c)), None) or \
            next((h['cell'] for h in K['houses'] if h.get('ok') and S._known_cell(h['cell'])), None)
        name = (body.get('name') or '').strip() or '%s %s' % (K.get('label', 'New').split(' (')[0], house.KINDS[kind]['label'])
        key = ED.new_place_key()
        rooms_kept = [{k: r[k] for k in ('id', 'kind', 'label', 'rects', 'z', 'mid', 'floor', 'passage')}
                      for r in got['rooms']]
        for r in rooms_kept:
            r['cell'] = None
        changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'like': like,
                         'house': {'kit': opts['kit'], 'opts': opts, 'kind': kind}, 'rooms': rooms_kept}}
        n = 0
        for it in got['items']:
            try:
                if S._base_fid(it['base']) not in GD.forms:
                    continue
            except (KeyError, ValueError):
                continue
            changes[ED.new_key()] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']],
                                     's': float(it.get('s', 1.0))}
            n += 1
        title = 'New house: %s (%d rooms)' % (name, len(got['rooms']))
        n0 = len(ED.undo)
        ED.apply(title, changes)
        furnished, fails = 0, []
        if body.get('furnish') and S.survey_data() is not None:
            place = house.KINDS[kind]['place']
            sv = S.survey_data()
            if place not in sv.get('contents', {}):
                place = next((k for k in sv['contents'] if place.split('+')[-1] in k), place)
            for r in got['rooms']:
                try:
                    S.furnish_room({'cell': key, 'point': r['floor'], 'kind': place,
                                    'fullness': body.get('fullness', 'normal'), 'seed': opts['seed'] + furnished})
                    furnished += 1
                except (ValueError, KeyError) as e:
                    fails.append(str(e))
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
        return {'key': key, 'entrance': got['entrance'], 'look': got.get('look', 0.0), 'rooms': rooms_kept,
                'counts': got['counts'], 'placed': n, 'furnished': furnished, 'furnish_fails': fails[:5],
                'home': made_home, 'navmesh': nav, 'report': {k: v for k, v in got['report'].items()
                                                              if k not in ('leak_at', 'wrong_at')},
                'edits': ED.summary()}


GET = {'/api/house': status, '/api/house/plan': plan_job}
FREE = {'/api/house/learn': learn_start, '/api/house/plan': plan_start, '/api/house': make}

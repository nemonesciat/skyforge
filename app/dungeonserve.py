"""New dungeon (dunlearn.py learns the game's dungeons as sections; dungeon.py joins them), as the server runs it.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import collections
import json
import os
import subprocess
import sys
import threading

import dungeon
import dunlearn
import dunprove
import dunshell
import dunstyle
import home
import hostos
import survey

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- New dungeon (dunlearn.py learns the game's dungeons as sections; dungeon.py joins them) ----------
# Learning runs as its own low-priority process like the survey (a few minutes, once a load order); a layout is
# made in a thread (GET /api/dungeon/plan says how far, then what it made: the rooms for the preview); Make puts
# the one previewed into a new interior as one Undo.
_DUN = {'proc': None, 'last': None, 'name': None, 'data': None, 'job': None, 'shapes': None, 'prover': None,
        'prover_name': None}


def _dun_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'dunsec-job.json'), os.path.join(folder, 'dunsec-status.json')


def _dun_data():
    """What was learnt (read once a load order, kept), or None."""
    folder = S._dun_files()[0]
    name = dunlearn.cache_name(S.GD, S._survey_skip())
    if S._DUN['name'] != name:
        S._DUN['data'] = dunlearn.cached(S.GD, folder, S._survey_skip())
        S._DUN['name'] = name if S._DUN['data'] is not None else None
    return S._DUN['data']


def dungeon_status():
    """{state: none | learning | ready | error, done, total, what, kits, sizes}: what New dungeon can build from."""
    folder, _job, status = S._dun_files()
    if os.path.isfile(os.path.join(folder, dunlearn.cache_name(S.GD, S._survey_skip()))) and S._dun_data() is not None:
        return {'state': 'ready', 'kits': dungeon.kits(S._DUN['data']) + _own_kits(), 'sizes': list(dungeon.SIZES),
                'proving': S._dun_prover()}
    p = S._DUN['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write: the last one read)
        st = dict(S._DUN.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    S._DUN['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'Learning stopped (code %s).' % p.returncode}
    if st.get('state') == 'running':
        st['state'] = 'learning'
    return st


def dungeon_learn():
    """Start learning the game's dungeons (nothing happens if learnt or learning already)."""
    st = S.dungeon_status()
    if st['state'] in ('ready', 'learning'):
        return st
    hostos.need_memory('dungeons', "Learning the game's dungeons")         # (measured needs: hostos.NEEDS_MB)
    folder, job, status = S._dun_files()
    os.makedirs(folder, exist_ok=True)
    lo = S.LOADOUT
    home.write_json(job, {'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': S._survey_skip(),
                          'mo2': lo.spec() if lo else None, 'out': folder, 'status': status})
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    S._DUN['last'] = None
    S._DUN['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dunlearn.py'), job],
                                    creationflags=flags, stdout=subprocess.DEVNULL,
                                    stderr=open(os.path.join(folder, 'dunsec-log.txt'), 'w'))
    return {'state': 'learning', 'done': 0, 'total': 0, 'what': 'Starting'}


PROVERS = 3                 # (background processes walking the learnt joints, at most: each about 1.5 GB)


def _dun_prover():
    """The background walk of the learnt joints (dunprove.py): started once the dungeons are learnt, below normal
    priority, a few processes sharing the pairs, once a load order (each saves as it goes and carries on from there
    next time; each stops when this Skyforge does). {state, done, total} over them all."""
    folder = S._dun_files()[0]
    name = dunprove.prove_name(S.GD, S._survey_skip())
    # (as many as there's room for: a core each to spare, and 2 GB free each; never fewer than one)
    free = survey._free_mb()
    n = max(1, min(S.PROVERS, (os.cpu_count() or 2) // 4, (free // 2048) if free else 1))
    status = [os.path.join(folder, 'dunprove-status-%d.json' % i) for i in range(n)]
    procs = S._DUN['prover'] or []
    if S._DUN['prover_name'] != name and all(p.poll() is not None for p in procs):
        lo = S.LOADOUT
        flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
        procs = []
        for i in range(n):
            job = os.path.join(folder, 'dunprove-job-%d.json' % i)
            home.write_json(job, {'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins],
                                  'skip': S._survey_skip(), 'mo2': lo.spec() if lo else None,
                                  'out': folder, 'status': status[i], 'parent': os.getpid(), 'share': i, 'shares': n})
            if os.path.isfile(status[i]):
                os.remove(status[i])
            procs.append(subprocess.Popen(
                [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dunprove.py'), job],
                creationflags=flags, stdout=subprocess.DEVNULL,
                stderr=open(os.path.join(folder, 'dunprove-log-%d.txt' % i), 'w')))
        S._DUN['prover'], S._DUN['prover_name'] = procs, name
    done = total = 0
    states = []
    for s in status:
        try:
            with open(s, encoding='utf-8') as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            st = {'state': 'running', 'done': 0, 'total': 0}
        states.append(st.get('state'))
        done += st.get('done') or 0
        total += st.get('total') or 0
    state = 'running' if 'running' in states else 'error' if 'error' in states else 'ready'
    return {'state': state, 'done': done, 'total': total}


DUN_OPTS = ('size', 'seed', 'sprawl', 'complexity', 'climb', 'loot', 'danger', 'water', 'contents')


def dungeon_plan(body):
    """Make a layout in a thread: {style, size, seed, sprawl, complexity, climb, loot, danger, water, contents}. Every
    joint is walked for gaps (dungeon.sealed), pairs seen before are remembered. GET dungeon_job() for how far."""
    data = S._dun_data()
    if data is None:
        raise ValueError("Skyforge hasn't learnt the game's dungeons yet.")
    style = body.get('style')
    own = None
    if str(style or '').startswith(dunstyle.PREFIX):
        own, data = _own_data(style, data)
    if style not in data['styles']:
        raise ValueError('Skyforge has not learnt that style of dungeon.')
    if own is not None and not data['styles'][style]['sections']:
        raise ValueError('No section of %s is made whole by its twins yet: GET /api/dungeon/style_check?style=%s says '
                         'which game pieces to twin next.' % (own['label'], style))
    old = S._DUN['job']
    if old and old['state'] == 'working':
        raise ValueError('A layout is being made already.')
    opts = {k: body[k] for k in S.DUN_OPTS if k in body}
    opts['seed'] = int(opts.get('seed', 0))
    job = {'id': (old['id'] + 1) if old else 1, 'state': 'working', 'done': 0, 'total': 0, 'what': 'Laying it out',
           'style': style, 'opts': opts, 'got': None, 'error': '', 'data': data if own is not None else None}
    S._DUN['job'] = job
    gd = S.GD
    if S._DUN['shapes'] is None or S._DUN['shapes'].gd is not gd:
        S._DUN['shapes'] = dunshell.Shapes(gd)
    shapes = S._DUN['shapes']
    verdicts = os.path.join(home.HOME, 'cache', dunlearn.cache_name(gd, S._survey_skip()).replace('dunsec-', 'dunjoint-'))
    proven = os.path.join(home.HOME, 'cache', dunprove.prove_name(gd, S._survey_skip()))

    def progress(done, total, what):
        job.update(done=done, total=total, what=what)

    made_path = verdicts.replace('dunjoint-', 'dunmade-')

    def run():
        try:
            # (layouts given before, by style: another seed never gives one of them again while others close up)
            try:
                with open(made_path, encoding='utf-8') as f:
                    made_all = json.load(f)
            except (OSError, ValueError):
                made_all = {}
            made = made_all.setdefault(style, {})
            got = dungeon.sealed(gd, data, style, verdicts, progress, shapes, prove_path=proven, made=made, **opts)
            try:
                home.write_json(made_path, made_all)
            except OSError:
                pass
            job['got'] = dunstyle.swap(got, own) if own is not None else got
            job['state'] = 'ready'
        except Exception as e:          # (no layout closed up; a file closed under it by Save)
            job.update(state='error', error=str(e) or type(e).__name__)
    threading.Thread(target=run, name='dungeon-plan', daemon=True).start()
    return S.dungeon_job()


def dungeon_job():
    """How the layout being made is getting on; when ready, its preview: rooms (outlines, kinds), joints, entrance."""
    job = S._DUN['job']
    if not job:
        return {'state': 'none'}
    out = {k: job[k] for k in ('id', 'state', 'done', 'total', 'what', 'error', 'style', 'opts')}
    got = job['got']
    if job['state'] == 'ready' and got:
        out['preview'] = {'rooms': got['rooms'], 'joints': [j['at'] for j in got['joints']], 'entrance': got['entrance'],
                          'water': got['water'], 'counts': got['counts'], 'rooms_n': got['rooms_n'],
                          'checked': got.get('checked', 0)}
    return out


def dungeon_make(body):
    """The previewed layout (job id) into a new interior (or into: an interior there already, emptied first: its
    doors from outside are linked again by the caller, link_doors): the place (its look from the style's commonest cell),
    everything placed, the water height, the rooms kept with the place (so Furnish this room knows them), and with
    contents 'furnish' each room furnished as the kind of place its game cell is. All one Undo. {key, entrance,
    rooms, counts, furnished}."""
    job = S._DUN['job']
    if not job or job['state'] != 'ready' or int(body.get('job', 0)) != job['id']:
        raise ValueError('That layout is gone: make it again.')
    got, data = job['got'], job.get('data') or S._dun_data()
    style = job['style']
    like = next((c for c in dungeon.style_cell(data, style) if S._known_cell(c)), None)
    own = data['styles'][style].get('own')
    if own and own.get('like'):
        try:
            like = S.layoutserve._record(own['like'])
        except ValueError:
            pass
    label = data['styles'][style].get('label', 'Dungeon')
    name = (body.get('name') or '').strip() or label
    rooms_kept = [{k: r[k] for k in ('id', 'kind', 'label', 'kinds', 'rects', 'bounds', 'z', 'mid', 'from', 'cell', 'floor', 'passage')}
                  for r in got['rooms']]
    into = body.get('into')
    if into:
        # (made again inside an interior that is there: everything in it taken out, the cell itself (its name, what
        # leads to it, its map marker outside) kept)
        c0 = S.cell(into)
        if c0.get('exterior'):
            raise ValueError('A dungeon is made into an interior, not the world outside.')
        key = into
        emptied = [{'key': t['key'], 'removed': True} for t in c0['things'] if not _gone(t)]
        changes = {}
        name = c0.get('name') or name
    else:
        key = S.ED.new_place_key()
        changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'like': like,
                         'dungeon': {'style': style, 'opts': job['opts'], 'from': own['from'] if own else style},
                         'rooms': rooms_kept}}
    n = 0
    for it in got['items']:
        if S._base_fid(it['base']) not in S.GD.forms:
            continue
        changes[S.ED.new_key()] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']],
                                 's': float(it.get('s', 1.0))}
        n += 1
    # (where `coc` puts the player: a step in from the entrance, on its floor, facing in; without one the game drops
    # them anywhere, under the floor (a copied house, 1 Dec 2026))
    import math
    import house as _house
    ex, ey, ez = got['entrance'][:3]
    changes[S.ED.new_key()] = {'base': _house.COC_BASE, 'cell': key, 's': 1.0,
                               'p': [float(ex), float(ey), float(ez), 0.0, 0.0, round(math.pi / 2 - got.get('look', 0.0), 4)]}
    n += 1
    title = 'New dungeon: %s (%d rooms)' % (name, got['rooms_n'])
    n0 = len(S.ED.undo)
    if into and emptied:
        S.edit({'label': title, 'changes': emptied})
    S.ED.apply(title, changes)
    if got['water'] is not None:
        S.cell_props_set({'id': key, 'props': {'has_water': True, 'water': got['water']}})
    furnished = []
    if job['opts'].get('contents') == 'furnish' and S.survey_data() is not None:
        sv = S.survey_data()
        for r in got['rooms']:
            if r['passage']:
                continue
            kind = (sv['places'].get(r['cell']) or {}).get('kind') if r.get('cell') else None
            kind = kind if kind and kind != 'none' else S._cell_kind(r['cell'], sv) if r.get('cell') else None
            if not kind:
                continue
            try:
                S.furnish_room({'cell': key, 'point': r['floor'], 'kind': kind, 'fullness': 'normal',
                              'seed': job['opts']['seed']})
                furnished.append(r['id'])
            except (ValueError, KeyError):
                pass
    put_back, holes_left = _put_back(key, got.get('left_out') or ()) if own else (0, None)
    dressed = {}
    if own and own.get('dress') and str(style).startswith(dunstyle.PREFIX):
        # (the style's own decor over the floor as built: its "dress" rules)
        try:
            dressed = dungeon_restyle({'cell': key, 'style': style, 'swap': False,
                                       'seed': job['opts'].get('seed', 1)})['dressed']
        except ValueError:
            pass
    S.ED.merge_last(len(S.ED.undo) - n0, title)
    S._DUN['job'] = dict(job, state='used')
    return {'key': key, 'entrance': got['entrance'], 'look': got.get('look', 0.0), 'rooms': rooms_kept, 'counts': got['counts'], 'placed': n,
            'furnished': len(furnished), 'dressed': dressed, 'put_back': put_back, 'holes': holes_left,
            'edits': S.ED.summary()}


# ---------- dungeon styles of one's own (dunstyle.py: a mod's pieces as twins of the game's) ----------
def _own_files():
    gd = S.GD
    return dunstyle.find(gd.data_dir, getattr(gd, 'view', None), home.HOME)


def _own(style):
    """A style file read and its names looked up: the dunstyle.resolve() dict, with 'id' and 'path'."""
    path = _own_files().get(style)
    if not path:
        raise ValueError('There is no dungeon style %s (style files: Data\\Skyforge\\DungeonStyles\\*.json, or '
                         'dungeon-styles in Skyforge\'s home folder).' % style)
    R = dunstyle.resolve(dunstyle.load(path), S.layoutserve._record)
    return dict(R, id=style, path=path)


def _own_data(style, data):
    """(the style, the learnt data with the style added as one more, cut to the sections its twins make whole)."""
    R = _own(style)
    base = dungeon.style_data(data, R['from'])
    if not base:
        raise ValueError('%s twins pieces of "%s", a style Skyforge has not learnt (the styles: %s).' % (
            R['label'], R['from'], ', '.join(sorted(data['styles']))))
    return R, dict(data, styles=dict(data['styles'], **{style: dunstyle.derive(base, R)}))


def _own_kits():
    """The style files as New dungeon lists styles; one that can't be read is listed with what's wrong."""
    data = S._DUN['data']
    out = []
    for sid, path in sorted(_own_files().items()):
        try:
            R, d = _own_data(sid, data)
            st = d['styles'][sid]
            kinds = {}
            for sec in st['sections']:
                kinds[sec['kind']] = kinds.get(sec['kind'], 0) + 1
            out.append({'id': sid, 'label': R['label'], 'sections': len(st['sections']), 'cells': st.get('cells', 0),
                        'kinds': kinds, 'own': True, 'from': R['from'], 'twins': len(R['twins']),
                        'missing': R['missing'][:20]})
        except (ValueError, KeyError) as e:
            out.append({'id': sid, 'label': os.path.splitext(os.path.basename(path))[0], 'sections': 0, 'cells': 0,
                        'kinds': {}, 'own': True, 'error': str(e)})
    return out


def dungeon_style_check(style, piece=None):
    """Checks a dungeon style of one's own: each twin against its game piece (footprint, floor height, the openings
    in each side, collision: dunstyle.check_twin), the names that weren't found, and how far the twins go
    (sections made whole of the game style's, by kind, and the game pieces that would make the most more whole next).
    piece: only the twin of that game piece. {style, label, from, twins: [{game, own, ok, problems, measured}],
    missing, coverage}."""
    data = S._dun_data()
    if data is None:
        raise ValueError("Skyforge hasn't learnt the game's dungeons yet (New dungeon learns them).")
    R, d = _own_data(style, data)
    gd = S.GD
    if S._DUN['shapes'] is None or S._DUN['shapes'].gd is not gd:
        S._DUN['shapes'] = dunshell.Shapes(gd)
    shapes = S._DUN['shapes']
    import havok

    def model(k):
        try:
            return gd.describe(S._base_fid(k))[3]
        except (KeyError, ValueError):
            return ''

    def has_collision(m):
        try:
            return bool(havok.collision(gd.read_file('meshes\\' + m))) if m else None
        except Exception:
            return None
    want = S.layoutserve._record(piece) if piece else None
    rows = []
    for g, o in R['twins'].items():
        if want and want not in (g, o):
            continue
        gm, om = model(g), model(o)
        problems, m = dunstyle.check_twin(dunstyle.tris_of(shapes, gm), dunstyle.tris_of(shapes, om),
                                          has_collision(om), has_collision(gm))
        rows.append({'game': g, 'game_edid': gd.edid(S._base_fid(g)) if gm else '', 'game_model': gm,
                     'own': o, 'own_model': om, 'ok': not problems, 'problems': problems, 'measured': m})
    base = dungeon.style_data(data, R['from'])
    cov = dunstyle.coverage(base, R['twins'])
    for row in cov['next']:
        try:
            row.insert(1, gd.edid(S._base_fid(row[0])))
        except (KeyError, ValueError):
            row.insert(1, '')
    return {'style': style, 'label': R['label'], 'from': R['from'], 'file': R['path'], 'twins': rows,
            'bad': sum(1 for r in rows if not r['ok']), 'missing': R['missing'],
            'usable_sections': len(d['styles'][style]['sections']), 'coverage': cov,
            'about': 'coverage.next: [game piece, editor ID, sections its twin would make whole now, uses]'}


def dungeon_room_at(cell_key, point):
    """The room of a New dungeon place a point is in ({id, kind, label, from}), or None."""
    pl = S.ED.places.get(cell_key) or {}
    x, y = point[0], point[1]
    for r in pl.get('rooms') or ():
        if any(a <= x <= c and b <= y <= d for a, b, c, d in r['rects']) and abs(point[2] - r['z']) < 600:
            return r
    return None


def _known_cell(k):
    try:
        return S.GD.from_key(k) in S.GD.interiors
    except (KeyError, ValueError):
        return False


LOOSE = ('MISC', 'ALCH', 'BOOK', 'WEAP', 'ARMO', 'INGR', 'AMMO', 'KEYM', 'SLGM', 'SCRL', 'LIGH', 'FLOR')
# (what walls a place in: its statics. Doors open, and clutter, furniture, plants and lights are walked round, not
# walls: with them in, a closed door left whole rooms unwalked and undressed)
HOLE_KINDS = ('STAT', 'SCOL')


def _cell_shell(cell, shapes=None, leave=()):
    """An interior's things as one dunshell.Shell, with the spots from which its floor is walked: (shell, placed
    things, starts, the cell). shapes: a dunshell.Shapes to read the models with; by default one of its own, let go
    with the shell (kept in _DUN, every model a big dungeon has held in memory for good: 7 GB after four xanmeers).
    leave: base form IDs left out of the shell (things measured against the walls, not walls themselves)."""
    c = S.cell(cell)
    if c.get('exterior'):
        raise ValueError('That is outside: this works in interiors.')
    gd = S.GD
    shapes = shapes or dunshell.Shapes(gd)
    import house as _house
    sh, placed, at = dunshell.Shell(), [], []
    for t in c['things']:
        if _gone(t) or t.get('disabled'):
            continue
        if t['type'] == 'DOOR' or t.get('bkey') == _house.COC_BASE:
            at.append(t['p'][:3])
        if t['type'] not in HOLE_KINDS or (leave and t.get('bkey') and S._base_fid(t['bkey']) in leave):
            continue
        m = t.get('model') or ''
        if m.lower().startswith('meshes\\'):
            m = m[7:]
        if not m:
            continue
        p = t['p']
        sh.add(shapes.get(m), p[:3], p[3:6], t.get('s') or 1.0, sided=t['type'] in ('STAT', 'SCOL'))
        placed.append(t)
    # (walked from its doors and where coc puts the player: from beside any thing would start some on its roofs)
    starts = [s for s in (dunshell.start_near(sh, d[0], d[1], d[2] + 8, 320) for d in at) if s]
    if not starts:
        raise ValueError('No floor to stand on beside a door.')
    return sh, placed, starts, c


def _water_of(cell):
    """An interior's water height, or None."""
    try:
        p = S.cell_props(cell)['props']
    except Exception:
        return None
    return p.get('water') if p.get('has_water') else None


PUT_BACK_NEAR = 48.0


def _gone(t):
    """A thing of a cell listing taken out (S.cell lists a removed thing with state 'removed', no flag of its own:
    rebuilt into its cell, a xanmeer's old pieces were walked as floor and dressed until this)."""
    return t.get('removed') or t.get('state') == 'removed'


def _covers(it, hole, pad=PUT_BACK_NEAR):
    """Would a thing (base, p, s) close a hole: does the look (from its 'from' through its 'at', on to LOOK) pass
    through its bounds (OBND, turned and scaled with it), pad round? A left-out piece goes back only where it would
    block the look, not because it stood near one (a Nordic dragon statue and snowy rubble came back), and a look
    that met nothing is placed only roughly along its way, so the whole way is tried."""
    import math
    import furnishserve
    ob = furnishserve._obnd(it['base'])
    if not ob:
        return False
    a, b = hole['from'], hole['at']
    d = [b[k] - a[k] for k in range(3)]
    n = math.sqrt(sum(v * v for v in d)) or 1.0
    d = [v / n for v in d]
    p, sc = it['p'], float(it.get('s') or 1.0)
    rz = p[5] if len(p) > 5 else 0.0
    c, s_ = math.cos(rz), math.sin(rz)

    def local(x, y, z):
        return ((x * c - y * s_) / sc, (x * s_ + y * c) / sc, z / sc)
    o = local(a[0] - p[0], a[1] - p[1], a[2] - p[2])
    v = local(d[0], d[1], d[2])
    q = pad / sc
    lo, hi = 0.0, dunshell.LOOK / sc
    for k in range(3):                       # (the slabs: the look's stretch inside the box, if any)
        b0, b1 = ob[k] - q, ob[k + 3] + q
        if abs(v[k]) < 1e-9:
            if not b0 <= o[k] <= b1:
                return False
            continue
        t0, t1 = (b0 - o[k]) / v[k], (b1 - o[k]) / v[k]
        if t0 > t1:
            t0, t1 = t1, t0
        lo, hi = max(lo, t0), min(hi, t1)
        if lo > hi:
            return False
    return True


def _put_back(cell, left_out, rounds=3):
    """A dungeon of one's own style with the game's architecture its style left out (Nordic rubble, a root tangle
    that walled a cave): where the place now shows the void, what was left out standing there goes back. Round by round
    until no hole has anything left out near it. (how many put back, holes still found)."""
    import math
    left = [it for it in left_out if S._base_fid(it['base']) in S.GD.forms]
    n = 0
    holes = None
    shapes = dunshell.Shapes(S.GD)              # (read once for the rounds, let go after)
    for _r in range(rounds):
        try:
            sh, _placed, starts, _c = _cell_shell(cell, shapes)
        except ValueError:
            return n, None
        holes, _w = dunshell.holes(sh, starts, back_faces=False, water=_water_of(cell))
        if not holes or not left:
            break
        back = [it for it in left if any(math.dist(it['p'][:3], h['from']) < dunshell.LOOK + 1000 and _covers(it, h)
                                         for h in holes)]
        if not back:
            break
        S.ED.apply('Put back', {S.ED.new_key(): {'base': it['base'], 'cell': cell, 'p': [float(v) for v in it['p']],
                                                 's': float(it.get('s', 1.0))} for it in back})
        n += len(back)
        left = [it for it in left if it not in back]
    return n, len(holes) if holes is not None else None


def dungeon_holes(cell, back=True):
    """Where an interior shows the void to someone walking it (any interior; a made dungeon's twins as they are, which
    New dungeon's own check walked as the game's pieces): its floor walked; from spots over it, looks all round and up
    at eye height; one that meets nothing (LOOK) or meets a wall from behind (back: drawn one-sided, the void behind
    it shows) went out. {cell, holes: [{at, from, why, near: [{key, base, model}]}], things, starts, walked (spots
    stood on)}."""
    import math
    sh, placed, starts, _c = _cell_shell(cell)
    got, walked = dunshell.holes(sh, starts, back_faces=back, water=_water_of(cell))
    for h in got:
        a = h['at']
        near = sorted(placed, key=lambda t: math.dist(t['p'][:3], a))[:3]
        h['near'] = [{'key': t['key'], 'base': t.get('base'), 'model': t.get('model')} for t in near]
    return {'cell': cell, 'holes': got, 'things': len(placed), 'starts': len(starts), 'walked': walked}


AGAINST_REACH = 160.0
AGAINST_FRONT = 64.0     # (how far in front of a thing the look back to its wall starts)


def against_walls(body):
    """Things that back onto a wall set right against it ({cell, bases: [editor ID or key], back?: 0, apply?: true}):
    each thing of those bases (its front +y, as the game's furniture and dress rules have it) is moved straight back
    (or out, when it stood partly in the wall) until its origin is 'back' units from the wall behind it, measured at
    40 and 100 over its foot, looking back from AGAINST_FRONT in front of it; one with no wall within AGAINST_REACH
    stays. A glowing tablet stood up to 31 units off the wall (owner, in game, 7 Dec 2026: "stands
    floating off the wall"). One Undo. {moved: [{key, base, from, to}], stayed, edits}"""
    import math
    cell = body['cell']
    back = float(body.get('back') or 0.0)
    import layoutserve
    fids = {S._base_fid(layoutserve._record(b)) for b in body.get('bases') or ()}
    fids.discard(None)
    if not fids:
        raise ValueError('Name the things to set against the walls: bases, by editor ID or key.')
    sh, _placed, _starts, c = _cell_shell(cell, leave=fids)
    moved, stayed, changes = [], 0, []
    for t in c['things']:
        if _gone(t) or not t.get('bkey') or S._base_fid(t['bkey']) not in fids:
            continue
        p = list(t['p'])
        rz = p[5] if len(p) > 5 else 0.0
        d = (-math.sin(rz), -math.cos(rz), 0.0)          # (behind it: its front is +y)
        # (looked for from in front of it, back toward the wall: one stood partly in the wall already, and a look
        # from its origin met the stone's far side and pushed it deeper)
        dist = None
        for h in (40.0, 100.0):
            o = (p[0] - d[0] * AGAINST_FRONT, p[1] - d[1] * AGAINST_FRONT, p[2] + h)
            got = dunshell.ray(sh, o, d, AGAINST_REACH + AGAINST_FRONT)
            if got and (dist is None or got[0] - AGAINST_FRONT < dist):
                dist = got[0] - AGAINST_FRONT
        if dist is None or abs(dist - back) < 1.0:
            stayed += 1
            continue
        to = [p[0] + d[0] * (dist - back), p[1] + d[1] * (dist - back)] + p[2:]
        moved.append({'key': t['key'], 'base': t.get('base') or t.get('bkey'), 'from': p[:3],
                      'to': [round(v, 2) for v in to[:3]]})
        changes.append({'key': t['key'], 'p': [round(v, 4) for v in to]})
    if changes and body.get('apply', True):
        S.edit({'label': 'Set against the walls: %d' % len(changes), 'changes': changes})
    return {'moved': moved, 'stayed': stayed, 'edits': S.ED.summary()}


def dungeon_restyle(body):
    """A dungeon style's contents laid over an interior already made ({cell, style: 'own:...', seed?, swap?, dress?}):
    the game things its "contents" swap put as its own, those it drops taken out, then its "dress" rules' decor
    scattered over the floor a person walks. One Undo. {swapped, dropped, dressed: {base: n}, edits}."""
    import random
    cell, style = body['cell'], body['style']
    R = _own(style)
    c = S.cell(cell)
    changes, n_sw, n_dr = {}, 0, 0
    if body.get('swap', True):
        sw, drop = R.get('swap') or {}, R.get('drop') or set()
        for t in c['things']:
            b = t.get('bkey')
            if _gone(t) or not b:
                continue
            if b in drop:
                changes[t['key']] = {'key': t['key'], 'removed': True}
                n_dr += 1
            elif b in sw:
                changes[t['key']] = {'key': t['key'], 'base': sw[b]}
                n_sw += 1
        # (what lay on something taken out goes with it: a plate on a dropped table would hang in the air)
        import math
        import furnishserve
        gone = [t for t in c['things'] if changes.get(t['key'], {}).get('removed')]
        for t in c['things']:
            if t['key'] in changes or _gone(t) or t['type'] not in LOOSE:
                continue
            for g in gone:
                ob = furnishserve._obnd(g['bkey'])
                if not ob:
                    continue
                gp, sc = g['p'], g.get('s') or 1.0
                dx, dy = t['p'][0] - gp[0], t['p'][1] - gp[1]
                rz = gp[5]
                lx = (dx * math.cos(rz) - dy * math.sin(rz)) / sc
                ly = (dx * math.sin(rz) + dy * math.cos(rz)) / sc
                lz = (t['p'][2] - gp[2]) / sc
                if ob[0] - 8 <= lx <= ob[3] + 8 and ob[1] - 8 <= ly <= ob[4] + 8 and ob[2] + 4 <= lz <= ob[5] + 48:
                    changes[t['key']] = {'key': t['key'], 'removed': True}
                    n_dr += 1
                    break
    title = 'Restyle %s: %s' % (c.get('name') or cell, R.get('label') or style)
    n0 = len(S.ED.undo)
    if changes:
        S.edit({'label': title, 'changes': list(changes.values())})
    dressed = collections.Counter()
    if body.get('dress', True) and R.get('dress'):
        sh, placed, starts, c2 = _cell_shell(cell)
        walked = dunshell.spots(sh, starts)
        water = c2.get('water') if c2.get('has_water') else None
        spots = dunstyle.spot_kinds(sh, walked, water)
        got = dunstyle.dress(spots, R['dress'], random.Random(body.get('seed', 1)), [t['p'] for t in placed])
        add = {}
        for it in got:
            if S._base_fid(it['base']) not in S.GD.forms:
                continue
            add[S.ED.new_key()] = {'base': it['base'], 'cell': cell, 'p': it['p'], 's': it['s']}
            dressed[S.GD.describe(S._base_fid(it['base']))[1] or it['base']] += 1
        if add:
            S.ED.apply(title, add)
    if len(S.ED.undo) - n0 > 1:
        S.ED.merge_last(len(S.ED.undo) - n0, title)
    return {'swapped': n_sw, 'dropped': n_dr, 'dressed': dict(dressed), 'edits': S.ED.summary()}

"""Find what crashes, the job (findcrash.py has the search): each round Play here at the same spot from a test copy
holding only some kinds of the unsaved changes; the game alive after ALIVE seconds = loads (it's closed), gone sooner
= crash. Started by the user (the page asks first and says how many times the game will start); Stop ends it between
rounds and closes the game. Bound like the other *serve modules.

GET  /api/findcrash        {state: none|running|done|stopped|error, step, steps, result, kinds}
POST /api/findcrash        {cell, p, options} starts; refused with nothing unsaved, or while it runs
POST /api/findcrash/stop
"""
import threading
import time

import findcrash
import playtest

S = None
ALIVE = 90              # seconds the game must live for 'loads' (the night's crashes came at 12-22 s, two at 60-86 s)
START_WAIT = 300        # seconds for the test copy to be written and the game to appear
JOB = {'state': 'none'}
_LOCK = threading.Lock()


def bind(server):
    global S
    S = server


def _name_of(bkey):
    if bkey.startswith('+R'):
        e = S.ED.records.get('%' + bkey) or {}
        return e.get('EDID') or bkey
    return S.GD.edid(S.GD.from_key(bkey)) or bkey


def _model_groups(gs, ed):
    """{model path, lower: group name}: a crash log's mesh back to its kind."""
    out = {}
    for name, ids in gs.items():
        for kind, key in ids[:200]:
            st = ed.new.get(key) if kind == 'new' else ed.refs.get(key) if kind == 'ref' else None
            b = (st or {}).get('base')
            if not b:
                continue
            try:
                model = S.GD.describe(S._base_fid(b))[3]
            except Exception:
                model = None
            if model:
                import crashlog
                out.setdefault(crashlog._model_key(model), name)
    return out


def status(q=None):
    with _LOCK:
        out = dict(JOB)
    if out.get('started'):
        out['seconds'] = round(time.time() - out['started'])
    return out


def start(body):
    with _LOCK:
        if JOB.get('state') == 'running':
            raise ValueError('Find what crashes is running already.')
    if playtest.game_running():
        raise ValueError('Skyrim is running: close it first.')
    with S._lock:
        ed = S.ED
        if not ed:
            raise ValueError('There are no unsaved changes to look through: it works on what isn\'t saved yet.')
        import copy
        import edits
        snap = edits.Edits.from_json(copy.deepcopy(ed.to_json()))
        gs = findcrash.groups(snap, S.GD, _name_of)
        models = _model_groups(gs, snap)
    if not gs:
        raise ValueError('None of the unsaved changes are placed things, ground or navmesh: nothing to leave out.')
    body = {'mode': 'here', 'cell': body['cell'], 'p': body['p'], 'options': dict(body.get('options') or {}, save='')}
    with _LOCK:
        JOB.clear()
        JOB.update(state='running', step='Starting', steps=[], started=time.time(), stop=False,
                   kinds={n: len(v) for n, v in gs.items()})
    threading.Thread(target=run, args=(snap, gs, models, body), daemon=True).start()
    return status()


def stop(body=None):
    with _LOCK:
        if JOB.get('state') == 'running':
            JOB['stop'] = True
            JOB['step'] = 'Stopping after this round'
    return status()


class Stopped(Exception):
    pass


def _say(t):
    with _LOCK:
        JOB['step'] = t


def run(snap, gs, models, body, play=None, close=None, alive=ALIVE, start_wait=START_WAIT, poll=2.0):
    """The rounds (play(body, unsaved) starts the game; close() ends it: the server's own unless given)."""
    play = play or S.play
    close = close or playtest.close_game
    last_hint = {'v': None}

    def ask(present):
        if JOB.get('stop'):
            raise Stopped()
        unsaved = findcrash.keep_only(snap, gs, present)
        t0 = time.time()
        while playtest.STATE.get('running') and time.time() - t0 < 60:     # (the last round put back first)
            time.sleep(poll)
        play(body, unsaved=unsaved)
        t = time.time()
        while not playtest.game_running():
            if time.time() - t > start_wait:
                raise RuntimeError('Skyrim didn\'t start within %d seconds.' % start_wait)
            time.sleep(poll)
        t1 = time.time()
        while playtest.game_running() and time.time() - t1 < alive:
            if JOB.get('stop'):
                close()
                raise Stopped()
            time.sleep(poll)
        if playtest.game_running():
            close()
            got = 'loads'
        else:
            got = 'crash'
            time.sleep(4)                           # (watch_run reads the crash log as the game goes)
            run_ = playtest.STATE.get('last') or {}
            if run_.get('log'):
                try:
                    import crashlog
                    lg = crashlog.read(run_['log'])
                    paths = [m['path'] for m in lg.get('models') or []] + lg.get('stack_models', []) + lg.get('nifs', [])
                    last_hint['v'] = next((models[crashlog._model_key(p)] for p in paths
                                           if crashlog._model_key(p) in models), None)
                except Exception:
                    pass
        t = time.time()
        while playtest.game_running() and time.time() - t < 30:
            time.sleep(1)
        with _LOCK:
            JOB['steps'] = JOB.get('steps', []) + [{'present': present, 'got': got, 'seconds': round(time.time() - t1)}]
        return got

    sizes = {n: len(v) for n, v in gs.items()}
    try:
        res = findcrash.Search(list(gs), ask, _say, lambda: last_hint['v'], sizes).run()
        with _LOCK:
            JOB.update(state='done', result={k: v for k, v in res.items() if k != 'steps'}, step='Done')
    except Stopped:
        with _LOCK:
            JOB.update(state='stopped', step='Stopped')
    except Exception as e:                          # (said in the page, the game closed)
        try:
            if playtest.game_running():
                close()
        except Exception:
            pass
        with _LOCK:
            JOB.update(state='error', error=str(e) if isinstance(e, (ValueError, RuntimeError)) else
                       'Find what crashes stopped: %s' % e)


GET = {'/api/findcrash': status}
POST = {'/api/findcrash': start, '/api/findcrash/stop': stop}

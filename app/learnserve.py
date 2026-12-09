"""Learn from the game (the interiors' survey) and Update an old mod: their own low-priority processes, as the server runs them.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import json
import os
import subprocess
import sys
import time

import gamedata
import home
import hostos
import survey
import updatemod

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- Learn from the game: the interiors' survey (survey.py) as its own low-priority process ----------
_SURVEY = {'proc': None, 'data': None, 'name': None}


def _survey_skip():
    """The plugin being made: left out of what's learnt."""
    return S.ACTIVE or S.NEW_NAME


def _survey_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'survey-job.json'), os.path.join(folder, 'survey-status.json')


def survey_status():
    """{state: none | running | ready | error, done, total, what}: learnt already for this load order, or how far."""
    folder, _job, status = S._survey_files()
    if os.path.isfile(os.path.join(folder, survey.cache_name(S.GD, S._survey_skip()))):
        return {'state': 'ready'}
    p = S._SURVEY['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write: the last one read)
        st = dict(S._SURVEY.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    S._SURVEY['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'The survey stopped (code %s).' % p.returncode}
    elif st.get('state') == 'running' and st.get('total'):
        # (about how long is left, from the pace since it was first seen running: the owner, 9 Dec 2026, waited 8
        # minutes on an agent's dungeon not knowing this was what it waited for)
        now, done = time.time(), int(st.get('done') or 0)
        seen = S._SURVEY.get('seen')
        if not seen or seen[1] > done:
            seen = S._SURVEY['seen'] = (now, done)
        if done > seen[1] and now - seen[0] >= 15:
            st = dict(st, left=round((st['total'] - done) * (now - seen[0]) / (done - seen[1])))
    return st


def survey_start():
    """Start learning (once a load order; nothing happens if it's learnt or learning already)."""
    st = S.survey_status()
    if st['state'] == 'ready' or (st['state'] == 'running' and S._SURVEY['proc'] is not None and S._SURVEY['proc'].poll() is None):
        return st
    hostos.need_memory('survey', 'Learning from the game')         # (measured needs: hostos.NEEDS_MB)
    folder, job, status = S._survey_files()
    os.makedirs(folder, exist_ok=True)
    lo = S.LOADOUT
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': S._survey_skip(),
                   'mo2': lo.spec() if lo else None, 'out': folder, 'status': status}, fh)
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    S._SURVEY['last'] = None
    S._SURVEY['seen'] = None
    S._SURVEY['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'survey.py'), job],
                                       creationflags=flags, stdout=subprocess.DEVNULL,
                                       stderr=open(os.path.join(folder, 'survey-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'}


def survey_data():
    """What was learnt, for the generators (read once, kept), or None while it isn't learnt yet."""
    folder = S._survey_files()[0]
    name = survey.cache_name(S.GD, S._survey_skip())
    if S._SURVEY['name'] != name:
        S._SURVEY['data'] = survey.cached(S.GD, folder, S._survey_skip())
        S._SURVEY['name'] = name if S._SURVEY['data'] is not None else None
    return S._SURVEY['data']


# ---------- Update an old mod (updatemod.py): its own low-priority process, like the survey; no game needed ----------
_OLDMOD = {'proc': None, 'last': None}


def _oldmod_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'oldmod-job.json'), os.path.join(folder, 'oldmod-status.json')


def _oldmod_out():
    return os.path.join(home.HOME, 'updated')


def oldmod_status():
    """{state: none | running | done | error, done, total, what, report}: the last update asked for in this run."""
    p = S._OLDMOD['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(S._oldmod_files()[2], encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write, or not started yet: the last one read)
        st = dict(S._OLDMOD.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    S._OLDMOD['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'It stopped (code %s): the log is cache/oldmod-log.txt.' % p.returncode}
        if S._OLDMOD.get('stopped'):
            st = {'state': 'stopped'}
    return st


def oldmod_start(body):
    path = str(body.get('path') or '').strip().strip('"')
    if not path:
        raise ValueError('Paste the old mod\'s folder or .zip first.')
    st = S.oldmod_status()
    if st['state'] == 'running':
        raise ValueError('An update is running already: wait for it, or stop it.')
    updatemod.Source(path).close()            # (refused here, in a sentence, when it can't be read)
    folder, job, status = S._oldmod_files()
    os.makedirs(folder, exist_ok=True)
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'path': path, 'out': S._oldmod_out(), 'zip': body.get('zip', True) is not False,
                   'game_data': gamedata.find_data_dir(), 'status': status}, fh)
    if os.path.isfile(status):
        os.remove(status)
    s = S._settings()
    s['oldmods'] = [path] + [x for x in s.get('oldmods', []) if isinstance(x, str) and x.lower() != path.lower()][:5]
    home.write_json(home.SETTINGS, s)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    S._OLDMOD.update(last=None, stopped=False)
    S._OLDMOD['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'updatemod.py'), job],
                                       creationflags=flags, stdout=subprocess.DEVNULL,
                                       stderr=open(os.path.join(folder, 'oldmod-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Reading the mod'}


def oldmod_stop():
    p = S._OLDMOD['proc']
    if p is not None and p.poll() is None:
        S._OLDMOD['stopped'] = True
        p.terminate()
        p.wait(10)
    return S.oldmod_status()


def oldmod_found():
    """The old mods asked for before (the paths typed or pasted into the dialog), to pick again."""
    recent = [x for x in S._settings().get('oldmods', []) if isinstance(x, str) and os.path.exists(x)]
    return {'recent': [{'name': updatemod.mod_name(x), 'path': x} for x in recent], 'out': S._oldmod_out()}


def oldmod_show(body):
    """The result in File Explorer: the report or the zip selected in its folder (only Skyforge's updated folder)."""
    path = os.path.normpath(str(body.get('path') or ''))
    if not path or not updatemod._inside(path, S._oldmod_out()) or not os.path.exists(path):
        raise ValueError('That isn\'t one of Skyforge\'s updated mods.')
    if os.name == 'nt':
        subprocess.Popen(['explorer', '/select,', path] if os.path.isfile(path) else ['explorer', path])
    else:
        hostos.detached(['xdg-open', os.path.dirname(path) if os.path.isfile(path) else path])
    return {'shown': path}

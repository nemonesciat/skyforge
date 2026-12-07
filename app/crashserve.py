"""What happened to the games Play started: the last run and the history (playtest.watch_run), and a crash log read
into plain words (crashlog.py) with the records that use the mesh it names. Bound like the other *serve modules.

GET /api/play/last            the last run, with its report when it crashed
GET /api/play/history         the last 30 runs (newest first)
GET /api/play/report?id=      one run's report {run, headline, said, suspect, log}
GET /api/play/log?id=         its crash log's text (shown in the page, nothing opened outside it)
"""
import json
import os

import crashlog
import gamedata
import playtest

S = None
_MODELS = {'gd': None, 'by': None}


def bind(server):
    global S
    S = server


def _history():
    try:
        with open(playtest.HISTORY, encoding='utf-8') as f:
            got = json.load(f)
        return [h for h in got if isinstance(h, dict)]
    except (OSError, ValueError):
        return []


def _run(rid):
    last = playtest.STATE.get('last')
    if last and str(last.get('id')) == str(rid):
        return last
    return next((h for h in _history() if str(h.get('id')) == str(rid)), None)


def _by_model():
    """{model path under meshes\\, lower: [fid]} over the records of plugins that aren't the game's own (a crash's mesh is
    nearly always a mod's), made once a load."""
    gd = S.GD
    if _MODELS['gd'] is gd and _MODELS['by'] is not None:
        return _MODELS['by']
    official = {n.lower() for n in gamedata.OFFICIAL}
    skip = {i for i, n in enumerate(gd.names) if n in official or n.startswith('cc') or n == '_resourcepack.esl'}
    by = {}
    for fid, (i, rec) in list(gd.forms.items()):
        if i in skip:
            continue
        try:
            m = gd.fields(fid).get('MODL')
        except Exception:
            continue
        if m:
            key = crashlog._model_key(m.split(b'\0', 1)[0].decode('cp1252', 'replace'))
            by.setdefault(key, []).append(fid)
    _MODELS.update(gd=gd, by=by)
    return by


def find_model(path):
    """[(editor ID, plugin, placed count or None)] of the loaded records whose model is that mesh."""
    if not S.GD:
        return []
    fids = _by_model().get(crashlog._model_key(path), [])
    uses = None
    try:
        import shelfserve
        ix = shelfserve._IX if shelfserve._IX.get('gd') is S.GD and shelfserve._IX.get('state') == 'ready' else None
        uses = ix['uses'] if ix else None              # (only when it's made already: never started for this)
    except Exception:
        uses = None
    out = []
    for fid in fids[:12]:
        i = S.GD.forms[fid][0]
        out.append((S.GD.edid(fid) or '', os.path.basename(S.GD.plugins[i].path), uses.get(fid) if uses else None))
    return out


def report(q):
    """One run, with its crash log read (when there is one)."""
    rid = (q or {}).get('id') or ((playtest.STATE.get('last') or {}).get('id'))
    run = _run(rid) if rid else None
    if not run:
        raise ValueError('No game started from Skyforge has been seen yet.')
    out = {'run': run}
    if run.get('log') and os.path.isfile(run['log']):
        log = crashlog.read(run['log'])
        with S._lock:
            out.update(crashlog.summary(log, find_model, run.get('active') or S.ACTIVE))
        out['log'] = run['log']
    elif run.get('verdict') == 'likely':
        out.update(headline='Skyrim closed %d seconds after it started' % run.get('seconds', 0),
                   said=['That soon, it most likely crashed. No crash logger is installed, so the game left no word of why.',
                         'Install Crash Logger SSE (an SKSE plugin) and play again: Skyforge then reads its log and names the '
                         'mesh or plugin it crashed on.'],
                   suspect=None, get_logger=crashlog.GET_LOGGER)
    else:
        out.update(headline='Skyrim closed after %s' % _dur(run.get('seconds', 0)), said=[], suspect=None)
    return out


def _dur(s):
    s = int(s or 0)
    return '%d seconds' % s if s < 120 else '%d minutes' % round(s / 60)


def last(q=None):
    run = playtest.STATE.get('last')
    if not run:
        return {'run': None}
    return report({'id': run['id']}) if run.get('verdict') != 'closed' else {'run': run}


def history(q=None):
    return {'runs': _history()}


def log_text(q):
    run = _run((q or {}).get('id'))
    if not run or not run.get('log') or not os.path.isfile(run['log']):
        raise ValueError('That run left no crash log.')
    with open(run['log'], 'rb') as f:
        text = f.read(400_000).decode('utf-8', 'replace')
    return {'path': run['log'], 'text': text}


GET = {'/api/play/last': last, '/api/play/history': history, '/api/play/report': report, '/api/play/log': log_text}

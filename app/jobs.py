"""Long jobs and honest time left (11 Dec 2026, Black Marsh: Generate LOD was told as 35-45 minutes and ran over two
hours, its ground tiles on one core; a restart in the middle stopped it before it wrote the distant buildings and
trees, which then had to be made again).

A job says how far it is (step: done of total, what); the time left is worked out from how fast THIS part of it is
going, measured, never guessed: once a part has run REST seconds and done MIN_DONE of its total, left = what's left of
it at its own pace. A part = a run of steps with the same total and the same first word of 'what' (LOD's object
tiles, tree tiles, land tiles); a later part's length isn't known until it starts, so 'left' is this part's and says
so. running() lists the jobs (GET /api/jobs, skyforge_status, File › Quit asks before stopping one)."""
import threading
import time

REST = 15.0
MIN_DONE = 3
_lock = threading.Lock()
JOBS = {}


def start(name, title):
    with _lock:
        now = time.time()
        JOBS[name] = {'name': name, 'title': title, 'started': now, 'done': 0, 'total': 0, 'what': '', 'part': None,
                      'part_started': now, 'part_done0': 0}


def step(name, done, total, what=''):
    with _lock:
        j = JOBS.get(name)
        if j is None:
            return
        part = (int(total or 0), (str(what or '').split() or [''])[0].lower())
        if part != j['part']:
            j.update(part=part, part_started=time.time(), part_done0=int(done or 0))
        j.update(done=int(done or 0), total=int(total or 0), what=str(what or ''))


def end(name):
    with _lock:
        JOBS.pop(name, None)


def _left(j, now):
    t = now - j['part_started']
    d = j['done'] - j['part_done0']
    if not j['total'] or t < REST or d < MIN_DONE:
        return None
    return max(0.0, (j['total'] - j['done']) * t / d)


def said(sec):
    if sec is None:
        return 'working out how long'
    if sec < 90:
        return 'about %d s left' % max(5, round(sec / 5) * 5)
    if sec < 5400:
        return 'about %d min left' % round(sec / 60)
    return 'about %.1f h left' % (sec / 3600)


def running():
    now = time.time()
    with _lock:
        out = []
        for j in JOBS.values():
            left = _left(j, now)
            out.append({'name': j['name'], 'title': j['title'], 'done': j['done'], 'total': j['total'], 'what': j['what'],
                        'for': round(now - j['started']), 'left': None if left is None else round(left),
                        'left_said': said(left) + (' (this part)' if left is not None else '')})
        return out

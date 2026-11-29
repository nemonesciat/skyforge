"""Walk the learnt dungeon sections' joints for gaps in the background (dungeon.prove), so New dungeon seldom has to
while you wait. Its own low-priority process, started by the server once the dungeons are learnt; it saves as it goes
(cache/dunprove-<load order>.json) and picks up where it stopped. python dunprove.py <job.json>"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dungeon  # noqa: E402
import dunlearn  # noqa: E402
import survey  # noqa: E402


def alive(pid):
    """Is that process still running? (Windows: os.kill(pid, 0) would end it, so the process handle is asked.)"""
    if not pid:
        return True
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))         # (PROCESS_QUERY_LIMITED_INFORMATION)
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259     # (STILL_ACTIVE)
        finally:
            k.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def prove_name(gd, skip=None):
    return dunlearn.cache_name(gd, skip).replace('dunsec-', 'dunprove-')


def main(job_path):
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    status = job['status']
    try:
        survey._put(status, state='running', done=0, total=0, what='Reading the plugins')
        gd = survey._load(job)
        data = dunlearn.cached(gd, job['out'], job.get('skip'))
        if data is None:
            survey._put(status, state='error', error='The dungeons are not learnt yet.')
            return
        last = [0.0]

        def progress(done, total, what):
            if time.time() - last[0] > 1.0 or done == total:
                last[0] = time.time()
                survey._put(status, state='running', done=done, total=total, what=what)
        # (it stops with the Skyforge that started it: never left walking on its own for hours)
        parent = job.get('parent')
        share, shares = job.get('share', 0), job.get('shares', 1)
        stem, ext = os.path.splitext(os.path.join(job['out'], prove_name(gd, job.get('skip'))))
        walked, ok = dungeon.prove(gd, data, '%s-%d%s' % (stem, share, ext), progress,
                                   stop=lambda: not alive(parent), share=share, shares=shares)
        survey._put(status, state='ready', done=1, total=1, what='', walked=walked, sealed=ok)
    except Exception as e:
        import traceback
        traceback.print_exc()
        survey._put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])

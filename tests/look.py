"""Skyforge started for an agent's look in the browser (.claude/launch.json 'skyforge'): py -3 tests/look.py [server.py's
arguments]. It runs on a throwaway home in Temp (SKYFORGE_HOME), never the real one: a look-run on the real home kept
its edits in recovery.json there, offered to the owner at their next start as unsaved work, and wrote over their
skyforge_running.json. The real skyforge_settings.json is copied in (read, never written), so the look shows the same
game and load order. The home is removed when the run ends; one left by a run that was killed (stopping a preview
ends the process without a goodbye) is removed at the next start, once its process is gone."""
import atexit
import os
import re
import runpy
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'app')
PREFIX = 'skyforge-look-'


def _alive(pid):
    sys.path.insert(0, APP)
    try:
        import hostos
        return hostos.pid_alive(pid)
    except Exception:
        return True                 # (not sure: left for a later start)


def clear_old(temp=None):
    """Homes of earlier look-runs whose process is gone: removed. Returns how many."""
    temp = temp or tempfile.gettempdir()
    n = 0
    for name in os.listdir(temp):
        m = re.match(re.escape(PREFIX) + r'(\d+)-', name)
        if m and int(m.group(1)) != os.getpid() and not _alive(int(m.group(1))):
            shutil.rmtree(os.path.join(temp, name), True)
            n += 1
    return n


def make_home(real=ROOT):
    """A new throwaway home with a copy of the real settings."""
    h = tempfile.mkdtemp(prefix='%s%d-' % (PREFIX, os.getpid()))
    src = os.path.join(real, 'skyforge_settings.json')
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join(h, 'skyforge_settings.json'))
    return h


def main():
    h = make_home()
    os.environ['SKYFORGE_HOME'] = h         # (before anything of Skyforge's is imported: home.HOME is set then)
    clear_old()
    atexit.register(shutil.rmtree, h, True)
    print('look-run home (removed at the end): %s' % h, flush=True)
    sys.argv = [os.path.join(APP, 'server.py')] + sys.argv[1:]
    sys.path.insert(0, APP)
    try:
        runpy.run_path(sys.argv[0], run_name='__main__')
    finally:
        shutil.rmtree(h, True)


if __name__ == '__main__':
    main()

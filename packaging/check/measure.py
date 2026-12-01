"""What Skyforge costs a PC: time and memory of each step, measured (not estimated) on this PC.

    py -3 packaging\\check\\measure.py [out folder]

Runs with an empty home of its own (as a new user's first start: nothing learnt yet), the game and DLC loaded:
the load, the record lists, the shelf's index, a big outdoor area; then each background learner the page starts
(survey, dungeons, land, houses, towns), one at a time, each to its end, as the page starts them (the server's own
start functions), with the peak memory of its processes (a learner may start helpers of its own). Writes
<out>\\measure.json and prints a table. Never starts the game."""
import ctypes
import json
import os
import sys
import tempfile
import time
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'app')
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'out', 'measure'))
os.makedirs(OUT, exist_ok=True)
os.environ['SKYFORGE_HOME'] = tempfile.mkdtemp(prefix='skyforge-measure-')
os.environ['SKYFORGE_NO_GAME'] = '1'
sys.path.insert(0, APP)


class PMC(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                ('PeakPagefileUsage', ctypes.c_size_t)]


k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)
k32.OpenProcess.restype = wintypes.HANDLE
psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]


def mem(pid=None):
    """(working set, peak working set) of a process, in MB; 0s when it's gone."""
    h = k32.GetCurrentProcess() if pid is None else k32.OpenProcess(0x1000 | 0x0010, False, pid)
    if not h:
        return 0, 0
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    ok = psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb)
    if pid is not None:
        k32.CloseHandle(h)
    return (c.WorkingSetSize / 2**20, c.PeakWorkingSetSize / 2**20) if ok else (0, 0)


def children(pid):
    """Every process started by pid, and theirs."""
    import hostos  # noqa: F401  (for the same snapshot structure as hostos.running)

    class E(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                    ('heap', ctypes.c_void_p), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                    ('parent', wintypes.DWORD), ('prio', ctypes.c_long), ('flags', wintypes.DWORD),
                    ('exe', ctypes.c_wchar * 260)]
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    pairs = []
    e = E()
    e.size = ctypes.sizeof(E)
    ok = k32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(e))
    while ok:
        pairs.append((e.pid, e.parent))
        ok = k32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(e))
    k32.CloseHandle(ctypes.c_void_p(snap))
    out, todo = set(), [pid]
    while todo:
        p = todo.pop()
        for c, par in pairs:
            if par == p and c not in out:
                out.add(c)
                todo.append(c)
    return out


def free_mb():
    class MS(ctypes.Structure):
        _fields_ = [('len', wintypes.DWORD), ('load', wintypes.DWORD), ('total', ctypes.c_ulonglong),
                    ('avail', ctypes.c_ulonglong), ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong),
                    ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong), ('ext', ctypes.c_ulonglong)]
    m = MS()
    m.len = ctypes.sizeof(MS)
    k32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total / 2**20, m.avail / 2**20


ROWS = []


def step(name, fn):
    t = time.time()
    before = mem()[0]
    got = fn()
    after, peak = mem()
    ROWS.append({'step': name, 'seconds': round(time.time() - t, 1), 'mb_after': round(after), 'mb_added': round(after - before),
                 'mb_peak_so_far': round(peak)})
    print('%-34s %7.1f s  %6d MB now (+%d)  peak %d MB' % (name, ROWS[-1]['seconds'], after, after - before, peak), flush=True)
    return got


def helper(name, start, proc_of, timeout=1800):
    """A learner run to its end: its processes' combined peak (sampled every 0.5 s) and how long it took."""
    t = time.time()
    start()
    p = proc_of()
    if p is None:
        print('%-34s did not start' % name, flush=True)
        return
    peak, top = 0.0, 0
    while time.time() - t < timeout:
        pids = {p.pid} | children(p.pid)
        now = sum(mem(x)[0] for x in pids)
        peak, top = max(peak, now), max(top, len(pids))
        if p.poll() is not None and not children(p.pid):
            break
        time.sleep(0.5)
    ROWS.append({'step': name, 'seconds': round(time.time() - t, 1), 'helper_peak_mb': round(peak), 'processes': top})
    print('%-34s %7.1f s  helpers peak %d MB together (%d processes)' % (name, time.time() - t, peak, top), flush=True)


def main():
    total, avail = free_mb()
    print('This PC: %.1f GB memory, %.1f GB free, %d processors' % (total / 1024, avail / 1024, os.cpu_count()), flush=True)
    import edits
    import gamedata
    import server
    g = step('Load the game and DLC', lambda: gamedata.GameData())
    server.GD, server.ED = g, edits.Edits()
    step('Record lists (Object Window)', server._types)
    import shelfserve

    def shelf():
        shelfserve.index()
        while shelfserve.index() is None:
            time.sleep(0.2)
    step('Shelf index', shelf)
    tam = next(f for f in g.forms if g.forms[f][1].tag == 'WRLD' and g.edid(f) == 'Tamriel')
    import outside
    step('Outside: 9 x 9 cells round Riverwood', lambda: outside.cells(g, tam, [(x, y) for x in range(1, 10) for y in range(-15, -6)], server.cell_things))
    step('Who uses what (Use info)', lambda: __import__('useinfo').usage_info(server, 'Skyrim.esm:012E49'))
    import landserve
    import houseserve
    import townserve
    helper('Learn: survey of interiors', server.survey_start, lambda: server._SURVEY.get('proc'))
    helper('Learn: dungeons', server.dungeon_learn, lambda: server._DUN.get('proc'))
    helper('Learn: land', lambda: landserve.learn_start({}), lambda: landserve._LEARN.get('proc'))
    helper('Learn: houses', lambda: houseserve.learn_start({}), lambda: houseserve._LEARN.get('proc'))
    helper('Learn: towns', lambda: townserve.learn_start({}), lambda: townserve._LEARN.get('proc'))
    with open(os.path.join(OUT, 'measure.json'), 'w', encoding='utf-8') as f:
        json.dump({'pc': {'memory_gb': round(total / 1024, 1), 'free_gb': round(avail / 1024, 1), 'cpus': os.cpu_count()},
                   'rows': ROWS}, f, indent=1)
    print('Written', os.path.join(OUT, 'measure.json'))


if __name__ == '__main__':
    main()

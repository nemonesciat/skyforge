"""Which screen the game opens on (Play options › Screen; the owner, 10 Dec 2026: "I ALWAYS want it to launch on the
4K monitor", the main screen being a smaller one).

Skyrim draws its window on the MAIN screen and ignores SkyrimPrefs.ini's iLocation X/Y there (tried twice on 10 Dec
2026: at 0,0 with iLocation 5760,-1332 in the file). Moving its window once it shows works (measured the same day:
SetWindowPos onto the 4K screen, the game drew there). So after every Play, Skyforge watches for SkyrimSE.exe's
window and puts it on the chosen screen, at that screen's size, and keeps it there for HOLD seconds while the game
starts its renderer. Windows only; read-only to everything but that one window.

Settings 'play_screen' {name, x, y, w, h}: found again by its device name, else by the same place (device names can
change after a restart); None = where Skyrim puts it."""
import ctypes
import os
import threading
import time

GAME_EXE = 'skyrimse.exe'
WAIT = 300.0             # (seconds to wait for the game's window after Play)
HOLD = 60.0              # (seconds it's kept on the screen after it shows)
_PERMON2 = -4            # (DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2: real pixels, whatever the scaling)

if os.name == 'nt':
    from ctypes import wintypes
    _u = ctypes.WinDLL('user32', use_last_error=True)
    _k = ctypes.WinDLL('kernel32', use_last_error=True)
    _u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    _u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    _ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _u.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
    _u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _u.IsWindowVisible.argtypes = [wintypes.HWND]
    _u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                wintypes.UINT]
    _MONPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                  wintypes.LPARAM)
    _u.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT), _MONPROC, wintypes.LPARAM]

    class _MONINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT), ('rcWork', wintypes.RECT),
                    ('dwFlags', wintypes.DWORD), ('szDevice', wintypes.WCHAR * 32)]
    _u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONINFO)]

    class _PENTRY(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                    ('heap', ctypes.c_void_p), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                    ('parent', wintypes.DWORD), ('prio', ctypes.c_long), ('flags', wintypes.DWORD),
                    ('exe', ctypes.c_wchar * 260)]
    _k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    _k.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PENTRY)]
    _k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PENTRY)]
    _k.CloseHandle.argtypes = [ctypes.c_void_p]


def _real_pixels():
    try:
        _u.SetThreadDpiAwarenessContext(ctypes.c_void_p(_PERMON2))
    except (AttributeError, OSError, NameError):
        pass


def screens():
    """[{name, x, y, w, h, primary}], the main screen first; [] off Windows."""
    if os.name != 'nt':
        return []
    _real_pixels()
    out = []

    def one(h, _dc, _r, _l):
        i = _MONINFO()
        i.cbSize = ctypes.sizeof(_MONINFO)
        if _u.GetMonitorInfoW(h, ctypes.byref(i)):
            r = i.rcMonitor
            out.append({'name': i.szDevice, 'x': r.left, 'y': r.top, 'w': r.right - r.left, 'h': r.bottom - r.top,
                        'primary': bool(i.dwFlags & 1)})
        return True
    _u.EnumDisplayMonitors(None, None, _MONPROC(one), 0)
    out.sort(key=lambda m: (not m['primary'], m['x'], m['y']))
    return out


def title(m):
    n = m['name'].rsplit('DISPLAY', 1)[-1]
    return 'Screen %s: %d x %d%s' % (n, m['w'], m['h'], ' (main)' if m['primary'] else '')


def find_screen(want):
    """The screen a saved choice means now: by device name, else the one in the same place; None if gone."""
    if not want:
        return None
    have = screens()
    m = next((s for s in have if s['name'] == want.get('name')), None)
    if m is None:
        m = next((s for s in have if (s['x'], s['y'], s['w'], s['h']) ==
                  (want.get('x'), want.get('y'), want.get('w'), want.get('h'))), None)
    return m


def _pids(exe):
    snap = _k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return set()
    try:
        e = _PENTRY()
        e.size = ctypes.sizeof(_PENTRY)
        got = set()
        ok = _k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.exe.lower() == exe:
                got.add(e.pid)
            ok = _k.Process32NextW(snap, ctypes.byref(e))
        return got
    finally:
        _k.CloseHandle(snap)


def window_of(pids):
    """The biggest visible top-level window of these processes, or None."""
    best = [None, 0]

    def one(h, _l):
        pid = wintypes.DWORD()
        _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and _u.IsWindowVisible(h):
            r = wintypes.RECT()
            _u.GetWindowRect(h, ctypes.byref(r))
            area = (r.right - r.left) * (r.bottom - r.top)
            if area > best[1]:
                best[:] = [h, area]
        return True
    _u.EnumWindows(_ENUM(one), 0)
    return best[0]


def rect(h):
    r = wintypes.RECT()
    _u.GetWindowRect(h, ctypes.byref(r))
    return (r.left, r.top, r.right - r.left, r.bottom - r.top)


def put(h, m):
    """The window onto screen m at its size, not brought forward, not reordered."""
    _u.SetWindowPos(h, None, m['x'], m['y'], m['w'], m['h'], 0x0014)       # (SWP_NOZORDER | SWP_NOACTIVATE)
    return rect(h) == (m['x'], m['y'], m['w'], m['h'])


def follow(want, exe=GAME_EXE, pids=None, wait=WAIT, hold=HOLD, poll=0.5):
    """In a thread: once the game's window shows (up to `wait` s), put it on the chosen screen and keep it there for
    `hold` s. Nothing when no screen is chosen, it's gone, or it's the main one. Returns the thread or None; its
    result is in the thread's .result (True once placed)."""
    if os.name != 'nt':
        return None
    m = find_screen(want)
    if m is None or m['primary']:
        return None

    def run():
        _real_pixels()
        end, since = time.time() + wait, None
        while time.time() < end:
            h = window_of(pids if pids is not None else _pids(exe))
            if h:
                since = since or time.time()
                if rect(h) != (m['x'], m['y'], m['w'], m['h']):
                    t.result = put(h, m) or t.result
                else:
                    t.result = True
                if time.time() - since > hold:
                    return
            elif since:
                return                              # (the game closed)
            time.sleep(poll)
    t = threading.Thread(target=run, daemon=True)
    t.result = False
    t.start()
    return t

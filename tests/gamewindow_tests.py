"""Play options › Screen (gamewindow.py): the game's window is put on the chosen screen once it shows. Tried on a
stand-in window of this process that is fully see-through, click-through and never activated, so nothing on any
screen changes while the test runs. Skipped with one screen or off Windows."""
import ctypes
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))


def test_game_window_put_on_chosen_screen():
    import gamewindow as gw
    if os.name != 'nt':
        return
    others = [m for m in gw.screens() if not m['primary']]
    if not others:
        return
    from ctypes import wintypes
    u = ctypes.WinDLL('user32')
    u.CreateWindowExW.restype = wintypes.HWND
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                  wintypes.HINSTANCE, wintypes.LPVOID]
    u.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD]
    u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u.DestroyWindow.argtypes = [wintypes.HWND]
    target = others[-1]
    # (the main screen is never a target; a screen that isn't there any more means nothing is done)
    assert gw.follow({'name': 'gone', 'x': -1, 'y': -1, 'w': 1, 'h': 1}, pids={os.getpid()}, wait=1) is None
    main = next(m for m in gw.screens() if m['primary'])
    assert gw.follow({'name': main['name']}, pids={os.getpid()}, wait=1) is None
    # (a saved choice is found again by its place when Windows renumbers the screens)
    assert gw.find_screen({'name': 'renamed', 'x': target['x'], 'y': target['y'], 'w': target['w'],
                           'h': target['h']})['name'] == target['name']
    t = gw.follow({'name': target['name']}, pids={os.getpid()}, wait=20, hold=1, poll=0.1)
    time.sleep(0.3)
    # WS_EX_NOACTIVATE | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT, WS_POPUP, off-screen and 1 x 1
    h = u.CreateWindowExW(0x08080000 | 0x80 | 0x20, 'STATIC', 'stand-in', 0x80000000, -32000, -32000, 1, 1, None,
                          None, None, None)
    assert h
    try:
        assert u.SetLayeredWindowAttributes(h, 0, 0, 2)          # (see-through before it's shown)
        u.ShowWindow(h, 8)                                         # (SW_SHOWNA)
        end = time.time() + 10
        while t.is_alive() and time.time() < end:
            msg = wintypes.MSG()
            while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u.DispatchMessageW(ctypes.byref(msg))
            time.sleep(0.05)
        assert gw.rect(h) == (target['x'], target['y'], target['w'], target['h']) and t.result
    finally:
        u.DestroyWindow(h)


if __name__ == '__main__':
    test_game_window_put_on_chosen_screen()
    print('ok')

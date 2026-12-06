"""Start Skyrim with a Mod Organizer 2 profile's mods, without MO2 running: the way MO2 itself does it.

MO2 doesn't start the game with mods by itself: its usvfs library (usvfs_x64.dll in MO2's folder) lays folders
over others for one process and every process that one starts (SKSE's loader starts the game). Skyforge calls the
same library, from the user's own MO2 install, with the same layers MO2 would make for the profile:

    each mod that's on, lowest priority first, over Data (later ones win), then overwrite, which also takes what
    the game writes into Data (MO2's "create target");
    the profile's plugins.txt and loadorder.txt over the game's own (AppData\\Local\\<edition folder>);
    its INIs over My Games when the profile keeps its own (settings.ini LocalSettings=true), its saves likewise.

Play here adds its test plugin and a copy of the profile's plugins.txt with it switched on, from a temporary
folder: nothing of the user's is written, so nothing is put back afterwards, and MO2 may even stay open.

This runs as a process of its own (python vfsplay.py <job.json>): usvfs is loaded into whatever process makes the
layers, and that mustn't be Skyforge's server (its own saves into Data would be redirected, a crash would take it
down). It writes <job>.status.json as it goes (state: starting / running / done / error) and ends when the game
and everything started with it have closed.

The usvfs calls and flags are those of usvfs's public header (usvfs.h, ModOrganizer2/usvfs), the same exports
found in MO2's usvfs_x64.dll: usvfsCreateParameters, usvfsSetInstanceName, usvfsCreateVFS,
usvfsVirtualLinkDirectoryStatic, usvfsVirtualLinkFile, usvfsCreateProcessHooked, usvfsGetVFSProcessList,
usvfsDisconnectVFS, usvfsFreeParameters."""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes

LINKFLAG_FAILIFEXISTS = 0x01
LINKFLAG_MONITORCHANGES = 0x02
LINKFLAG_CREATETARGET = 0x04       # (files made under the destination go into this source: MO2's overwrite)
LINKFLAG_RECURSIVE = 0x08
LOG_ERROR = 3
CRASHDUMPS_NONE = 0
USVFS_DLL = 'usvfs_x64.dll'


# ---------- what to lay over what (no usvfs needed: tested on made-up instances) ----------

def edition_folder(data_dir):
    import hostos
    return hostos.game_folder_name(data_dir)


def links(lo, data_dir, local_appdata, my_games, extra_files=(), plugins_txt=None, start_ini=None):
    """[(source, destination, flags, is_folder)] for a mo2.Loadout, in the order usvfs is given them (later wins).
    extra_files: [(source file, destination)] laid on last (Play here's plugin); plugins_txt / start_ini: files to
    lay over the game's own instead of the profile's (Play here's copies: start_ini is a Skyrim.ini with the start
    cell, as the game takes sStartingCell only from Skyrim.ini, not SkyrimCustom.ini: 1 Dec 2026)."""
    import mo2
    out = []
    for name, folder in lo.layers():
        if folder == data_dir or name == 'Data folder':
            continue
        if not os.path.isdir(folder):
            continue
        overwrite = os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(lo.instance.overwrite_dir))
        out.append((folder, data_dir, LINKFLAG_RECURSIVE | (LINKFLAG_CREATETARGET if overwrite else 0), True))
    appdata = os.path.join(local_appdata, edition_folder(data_dir))
    for fn in ('plugins.txt', 'loadorder.txt'):
        src = plugins_txt if (fn == 'plugins.txt' and plugins_txt) else os.path.join(lo.folder, fn)
        if os.path.isfile(src):
            out.append((src, os.path.join(appdata, fn), 0, False))
    settings = mo2.read_ini(os.path.join(lo.folder, 'settings.ini')).get('General', {})
    if str(settings.get('LocalSettings', 'false')).lower() == 'true':
        for fn in ('Skyrim.ini', 'SkyrimPrefs.ini', 'SkyrimCustom.ini'):
            src = os.path.join(lo.folder, fn.lower())
            if not os.path.isfile(src):
                src = os.path.join(lo.folder, fn)
            if fn == 'Skyrim.ini' and start_ini:
                src = start_ini
            if os.path.isfile(src):
                out.append((src, os.path.join(my_games, fn), 0, False))
    elif start_ini:
        out.append((start_ini, os.path.join(my_games, 'Skyrim.ini'), 0, False))
    if str(settings.get('LocalSaves', 'false')).lower() == 'true':
        saves = os.path.join(lo.folder, 'saves')
        os.makedirs(saves, exist_ok=True)
        out.append((saves, os.path.join(my_games, 'Saves'), LINKFLAG_RECURSIVE | LINKFLAG_CREATETARGET, True))
    for src, dst in extra_files:
        out.append((src, dst, 0, False))
    out += root_plan(lo, os.path.dirname(os.path.normpath(data_dir)))[0]
    return out


# (Root Builder, the MO2 plugin: a mod's top-level "Root" folder goes into the game's folder beside SkyrimSE.exe,
# where ENB, SKSE installed as a mod and preloaders such as Engine Fixes' part 2 live. Programs and libraries can't
# come through usvfs: usvfsCreateProcessHooked refuses a program that's only in a layer (error 2, measured 6 Dec 2026),
# and the game loads its libraries from its folder before any hook. Root Builder itself links those (its default
# link extensions exe, dll); the rest it lays in, as Skyforge does here.)
ROOT_LINKED = ('.exe', '.dll')


def root_folders(lo):
    """[(layer name, its Root folder)] of the mods that are on and overwrite, lowest priority first."""
    out = []
    for name, folder in lo.layers():
        if name == 'Data folder' or folder == getattr(lo, 'data_dir', None) or not os.path.isdir(folder):
            continue
        root = next((os.path.join(folder, d) for d in os.listdir(folder)
                     if d.lower() == 'root' and os.path.isdir(os.path.join(folder, d))), None)
        if root:
            out.append((name, root))
    return out


def root_plan(lo, game_dir):
    """What Root Builder's folders give the game: ([(Root folder, game folder, flags, True)] for usvfs, {file in the
    game folder: the Root file it is} for programs and libraries, linked for the game's run (the highest mod wins;
    never one the game folder has of its own), [layer names])."""
    lay, files, names = [], {}, []
    for name, root in root_folders(lo):
        names.append(name)
        lay.append((root, game_dir, LINKFLAG_RECURSIVE, True))
        for d, dirs, fns in os.walk(root):
            for fn in fns:
                if os.path.splitext(fn)[1].lower() in ROOT_LINKED:
                    rel = os.path.relpath(os.path.join(d, fn), root)
                    files[os.path.normcase(os.path.join(game_dir, rel))] = (os.path.join(game_dir, rel), os.path.join(d, fn))
    linked = {dst: src for dst, src in files.values() if not os.path.lexists(dst)}
    return lay, linked, names


def executables(instance):
    """MO2's configured executables for the instance: [{title, binary, arguments, cwd}] in its order."""
    import mo2
    sect = mo2.read_ini(instance.ini_path).get('customExecutables', {})
    out = []
    try:
        n = int(sect.get('size', 0))
    except ValueError:
        n = 0
    for i in range(1, n + 1):
        b = sect.get('%d\\binary' % i) or ''
        if not b:
            continue
        out.append({'title': sect.get('%d\\title' % i) or os.path.basename(b), 'binary': os.path.normpath(b),
                    'arguments': (sect.get('%d\\arguments' % i) or '').replace('\\"', '"'),
                    'cwd': os.path.normpath(sect.get('%d\\workingDirectory' % i) or os.path.dirname(b))})
    return out


def find_usvfs(instance=None):
    """The folder holding usvfs_x64.dll: the user's MO2 install (a portable instance's own folder, the usual places,
    the folder its nxm link handler is registered in, the folders of its configured tools), or None."""
    import mo2
    cands = []
    if instance is not None:
        cands.append(instance.folder)
        cands += [os.path.dirname(e['binary']) for e in executables(instance)]
    cands += list(mo2.COMMON)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\nxm\shell\open\command') as k:
            cmd = winreg.QueryValueEx(k, '')[0]
        exe = cmd.split('"')[1] if cmd.startswith('"') else cmd.split(' ')[0]
        cands.insert(0, os.path.dirname(exe))
    except (OSError, IndexError, ImportError):
        pass
    for d in cands:
        if d and os.path.isfile(os.path.join(d, USVFS_DLL)):
            return d
    return None


# ---------- the helper process ----------

class STARTUPINFOW(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR), ('lpDesktop', wintypes.LPWSTR),
                ('lpTitle', wintypes.LPWSTR), ('dwX', wintypes.DWORD), ('dwY', wintypes.DWORD),
                ('dwXSize', wintypes.DWORD), ('dwYSize', wintypes.DWORD), ('dwXCountChars', wintypes.DWORD),
                ('dwYCountChars', wintypes.DWORD), ('dwFillAttribute', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD), ('lpReserved2', ctypes.c_void_p),
                ('hStdInput', wintypes.HANDLE), ('hStdOutput', wintypes.HANDLE), ('hStdError', wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wintypes.HANDLE), ('hThread', wintypes.HANDLE), ('dwProcessId', wintypes.DWORD),
                ('dwThreadId', wintypes.DWORD)]


NOT_GAME = ('steam.exe', 'steamwebhelper.exe', 'steamservice.exe', 'steamerrorreporter.exe', 'gameoverlayui.exe')


def _is_game(pid):
    """Is this process in the layers part of the game (not Steam and its helpers)? Unknown names count as the game."""
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.OpenProcess(0x1000, False, pid)             # (PROCESS_QUERY_LIMITED_INFORMATION)
    if not h:
        return True
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return True
        return os.path.basename(buf.value).lower() not in NOT_GAME
    finally:
        k32.CloseHandle(h)


def _put(path, **kw):
    import home
    home.write_json(path, kw, None)         # (whole or not at all, retried while the server is reading it)


def run(job):
    """Make the layers, start the program inside them, wait for it and its children, take the layers down."""
    status = job['status']
    _put(status, state='starting')
    folder = job['usvfs']
    os.add_dll_directory(folder)
    u = ctypes.WinDLL(os.path.join(folder, USVFS_DLL))
    u.usvfsCreateParameters.restype = ctypes.c_void_p
    u.usvfsSetInstanceName.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    u.usvfsSetDebugMode.argtypes = [ctypes.c_void_p, wintypes.BOOL]
    u.usvfsSetLogLevel.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.usvfsSetCrashDumpType.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.usvfsCreateVFS.argtypes = [ctypes.c_void_p]
    u.usvfsCreateVFS.restype = wintypes.BOOL
    u.usvfsFreeParameters.argtypes = [ctypes.c_void_p]
    u.usvfsVirtualLinkDirectoryStatic.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_uint]
    u.usvfsVirtualLinkDirectoryStatic.restype = wintypes.BOOL
    u.usvfsVirtualLinkFile.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_uint]
    u.usvfsVirtualLinkFile.restype = wintypes.BOOL
    u.usvfsCreateProcessHooked.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                           wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
                                           ctypes.POINTER(STARTUPINFOW), ctypes.POINTER(PROCESS_INFORMATION)]
    u.usvfsCreateProcessHooked.restype = wintypes.BOOL
    u.usvfsGetVFSProcessList.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(wintypes.DWORD)]
    u.usvfsGetVFSProcessList.restype = wintypes.BOOL
    p = u.usvfsCreateParameters()
    u.usvfsSetInstanceName(p, job['name'].encode('ascii', 'replace'))
    u.usvfsSetDebugMode(p, False)
    u.usvfsSetLogLevel(p, LOG_ERROR)
    u.usvfsSetCrashDumpType(p, CRASHDUMPS_NONE)
    if not u.usvfsCreateVFS(p):
        u.usvfsFreeParameters(p)
        return _put(status, state='error', error='usvfs could not make its layers.')
    failed = []
    for src, dst, flags, is_dir in job['links']:
        ok = (u.usvfsVirtualLinkDirectoryStatic if is_dir else u.usvfsVirtualLinkFile)(src, dst, flags)
        if not ok:
            failed.append(src)
    si = STARTUPINFOW()
    si.cb = ctypes.sizeof(STARTUPINFOW)
    pi = PROCESS_INFORMATION()
    cmd = ctypes.create_unicode_buffer('"%s" %s' % (job['exe'], job.get('args') or ''))
    if not u.usvfsCreateProcessHooked(job['exe'], cmd, None, None, False, 0, None, job['cwd'], ctypes.byref(si),
                                      ctypes.byref(pi)):
        err = ctypes.get_last_error() or ctypes.GetLastError()
        u.usvfsDisconnectVFS()
        u.usvfsFreeParameters(p)
        return _put(status, state='error', error='Windows would not start %s (error %d).' % (job['exe'], err))
    _put(status, state='running', pid=pi.dwProcessId, failed=failed[:20])
    k32 = ctypes.WinDLL('kernel32')
    k32.CloseHandle(pi.hThread)
    # (wait for every process in the layers: the loader ends once the game it started is running)
    k32.WaitForSingleObject(pi.hProcess, 0xFFFFFFFF)
    k32.CloseHandle(pi.hProcess)
    quiet = 0
    while quiet < 3:
        n = ctypes.c_size_t(256)
        ids = (wintypes.DWORD * 256)()
        alive = u.usvfsGetVFSProcessList(ctypes.byref(n), ids)
        # (only the game's own programs keep the layers up: Steam, started from inside them when the game restarts
        # through it, lives on for hours and once kept Play saying "Skyrim is running already", 1 Dec 2026)
        others = [ids[i] for i in range(n.value) if ids[i] != os.getpid() and _is_game(ids[i])] if alive else []
        quiet = 0 if others else quiet + 1
        time.sleep(1.0)
    u.usvfsDisconnectVFS()
    u.usvfsFreeParameters(p)
    _put(status, state='done')


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as f:
        j = json.load(f)
    try:
        run(j)
    except Exception as e:                  # (said in the status file: the server reads it)
        _put(j['status'], state='error', error='%s: %s' % (type(e).__name__, e))

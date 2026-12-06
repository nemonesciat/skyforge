"""What differs between Windows and Linux (Skyrim SE under Steam's Proton), in one place.

On Windows everything here does what Skyforge always did. On Linux:
- Steam lives in ~/.steam/steam, ~/.local/share/Steam (or Flatpak's / Snap's copies); its libraryfolders.vdf names
  the other libraries, as on Windows.
- The game runs inside a Proton prefix: <library>/steamapps/compatdata/489830/pfx, a Windows folder tree of its own.
  My Games (Skyrim.ini, saves) and AppData\\Local (plugins.txt) are in there, under drive_c/users/steamuser.
- Windows programs (the Creation Kit's PapyrusCompiler, LipGenerator, SKSE's loader) run through Proton (or Wine)
  when there is one; their file arguments are given as Z:\\ paths, which Wine maps to /.
- The file system tells case apart, the game doesn't: `ci_path` finds 'meshes\\Clutter\\x.nif' as it's spelt on disk.

Tests point SYSTEM, USER_HOME and PROC at made-up trees: nothing here needs a real Linux to be exercised."""
import os
import re
import shutil
import struct
import subprocess
import sys

STEAM_APP = 489830
SYSTEM = 'windows' if os.name == 'nt' else ('mac' if sys.platform == 'darwin' else 'linux')
USER_HOME = None        # (tests: a made-up home folder)
PROC = '/proc'          # (tests: a made-up process table)
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def windows():
    return SYSTEM == 'windows'


def _home():
    return USER_HOME or os.path.expanduser('~')


def _join(*parts):
    """os.path.join, but '/' between parts off Windows even when the tests run on Windows."""
    return os.path.join(*parts) if windows() else '/'.join(p.rstrip('/\\') if i < len(parts) - 1 else p
                                                         for i, p in enumerate(parts))


# ---------- case-insensitive lookups ----------

def ci_path(base, rel):
    """The real path of `rel` under `base` (rel with / or \\, any case), or None when nothing matches. On Windows
    the file system ignores case already: base joined with rel, if it's there."""
    parts = [p for p in re.split(r'[\\/]+', rel or '') if p and p != '.']
    if windows():
        p = os.path.join(base, *parts)
        return p if os.path.exists(p) else None
    cur = base
    for part in parts:
        names = _names(cur)
        hit = part if part in names[1] else names[0].get(part.lower())     # (its own spelling first, when there)
        if hit is None:
            return None
        cur = _join(cur, hit)
    return cur


_LISTS = {}     # folder -> (its mtime, ({lower name: name}, {names})): most lookups are for files only in archives


def _names(folder):
    try:
        t = os.stat(folder).st_mtime_ns
    except OSError:
        return {}, set()
    got = _LISTS.get(folder)
    if got and got[0] == t:
        return got[1]
    try:
        listed = os.listdir(folder)
    except OSError:
        return {}, set()
    low = {}
    for n in sorted(listed, reverse=True):     # (two spellings of one name: the first sorted wins)
        low[n.lower()] = n
    if len(_LISTS) > 20000:
        _LISTS.clear()
    _LISTS[folder] = (t, (low, set(listed)))
    return _LISTS[folder][1]


def ci_join(base, rel):
    """Where `rel` under `base` is, or would be: the existing spelling of every folder that's there, rel's own
    spelling for the rest (for files about to be written)."""
    parts = [p for p in re.split(r'[\\/]+', rel or '') if p and p != '.']
    if windows():
        return os.path.join(base, *parts)
    cur = base
    for i, part in enumerate(parts):
        found = ci_path(cur, part)
        if not found:
            return _join(cur, *parts[i:])
        cur = found
    return cur


# ---------- Steam and the Proton prefix ----------

def steam_roots():
    """Steam's own folders off Windows (each holding steamapps), the usual places, first found first."""
    h = _home()
    cands = [_join(h, '.steam', 'steam'), _join(h, '.steam', 'root'), _join(h, '.local', 'share', 'Steam'),
             _join(h, '.var', 'app', 'com.valvesoftware.Steam', '.local', 'share', 'Steam'),
             _join(h, 'snap', 'steam', 'common', '.local', 'share', 'Steam')]
    out, seen = [], set()
    for c in cands:
        if not os.path.isdir(_join(c, 'steamapps')):
            continue
        real = os.path.realpath(c)
        if real in seen:
            continue
        seen.add(real)
        out.append(c)
    return out


def steam_libraries():
    """Every Steam library: Steam's own folders and the others libraryfolders.vdf names (Linux paths there)."""
    out = []
    for root in steam_roots():
        out.append(root)
        vdf = _join(root, 'steamapps', 'libraryfolders.vdf')
        try:
            with open(vdf, encoding='utf-8', errors='replace') as f:
                out += re.findall(r'"path"\s+"([^"]+)"', f.read())
        except OSError:
            pass
    seen, uniq = set(), []
    for p in out:
        k = os.path.realpath(p) if os.path.exists(p) else p
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def _steamapps_of(data_dir):
    """The steamapps folder a Steam game's Data folder sits in (…/steamapps/common/<game>/Data), or None."""
    if not data_dir:
        return None
    game = os.path.dirname(data_dir.rstrip('\\/'))
    sa = os.path.dirname(os.path.dirname(game))
    return sa if os.path.basename(sa).lower() == 'steamapps' else None


def compat_data(data_dir=None):
    """The game's Proton folder (…/steamapps/compatdata/489830, holding pfx), or None: beside the game first (Steam
    puts it in the game's library), then in every library."""
    if windows():
        return None
    data_dir = data_dir or _data_dir()
    places = []
    sa = _steamapps_of(data_dir)
    if sa:
        places.append(_join(sa, 'compatdata', str(STEAM_APP)))
    places += [_join(lib, 'steamapps', 'compatdata', str(STEAM_APP)) for lib in steam_libraries()]
    for p in places:
        if os.path.isdir(_join(p, 'pfx')):
            return p
    return None


def prefix(data_dir=None):
    """The game's Wine prefix (…/compatdata/489830/pfx), or None."""
    c = compat_data(data_dir)
    return _join(c, 'pfx') if c else None


def _user_dir(data_dir=None):
    pfx = prefix(data_dir)
    if not pfx:
        return None
    return ci_join(pfx, 'drive_c/users/steamuser')


def _known_folder(guid):
    """A folder Windows keeps for the user (SHGetKnownFolderPath), wherever it was moved: OneDrive's folder backup,
    another drive, a company's redirected profile. None if Windows won't say."""
    try:
        import ctypes
        from ctypes import wintypes
        import uuid

        class GUID(ctypes.Structure):
            _fields_ = [('d1', wintypes.DWORD), ('d2', wintypes.WORD), ('d3', wintypes.WORD), ('d4', ctypes.c_ubyte * 8)]
        u = uuid.UUID(guid)
        g = GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) != 0:
            return None
        try:
            return out.value or None
        finally:
            ctypes.windll.ole32.CoTaskMemFree(out)
    except Exception:
        return None


FOLDERID_DOCUMENTS = 'FDD39AD0-238F-46AF-ADB4-6C85480369C7'
FOLDERID_LOCAL_APPDATA = 'F1B32785-6FBA-4FCF-9D55-7B8E7F157091'


def documents(data_dir=None):
    """The Documents folder the game sees. Windows: where Windows says it is (SKYFORGE_DOCUMENTS for tests), which
    is NOT always ~\\Documents: OneDrive's folder backup (on by default in Windows 11's setup) moves it into
    OneDrive, and a moved Documents is common. Linux: the prefix's (newer Wine 'Documents', older 'My Documents');
    with no prefix yet ~/Documents, only so callers have a path to say."""
    if os.environ.get('SKYFORGE_DOCUMENTS'):
        return os.environ['SKYFORGE_DOCUMENTS']
    if windows():
        return _known_folder(FOLDERID_DOCUMENTS) or os.path.join(_home(), 'Documents')
    user = _user_dir(data_dir)
    if not user:
        return _join(_home(), 'Documents')
    for name in ('Documents', 'My Documents'):
        p = ci_path(user, name)
        if p and os.path.isdir(p):
            return p
    return _join(user, 'Documents')


# ---------- which edition of the game ----------
# The editions keep their settings and plugins.txt in folders of their own name (learnt from MO2's own Skyrim SE
# plugin, game_skyrimse.dll: "Skyrim Special Edition GOG", "Skyrim Special Edition EPIC"; Galaxy64.dll and
# EOSSDK-Win64-Shipping.dll beside the game are how it tells them apart). The Microsoft Store / Game Pass copy's
# "Skyrim Special Edition MS" is what mod managers use; not seen on a real one here.
EDITION_FOLDER = {'steam': 'Skyrim Special Edition', 'gog': 'Skyrim Special Edition GOG',
                  'epic': 'Skyrim Special Edition EPIC', 'ms': 'Skyrim Special Edition MS'}
EDITION_NAME = {'steam': 'Steam', 'gog': 'GOG', 'epic': 'Epic Games', 'ms': 'Microsoft Store / Game Pass'}


def edition(data_dir=None):
    """'steam', 'gog', 'epic' or 'ms', from the files beside the game (SKYFORGE_EDITION for tests). Steam when
    nothing else is there, as before."""
    if os.environ.get('SKYFORGE_EDITION'):
        return os.environ['SKYFORGE_EDITION']
    d = data_dir or _data_dir()
    if not d:
        return 'steam'
    game = os.path.dirname(os.path.normpath(d))
    for name, ed in (('Galaxy64.dll', 'gog'), ('EOSSDK-Win64-Shipping.dll', 'epic'), ('MicrosoftGame.config', 'ms'),
                     ('appxmanifest.xml', 'ms')):
        if ci_path(game, name):
            return ed
    return 'steam'


def game_folder_name(data_dir=None):
    """The folder name the game keeps its own things under, in My Games and in AppData\\Local."""
    return EDITION_FOLDER.get(edition(data_dir), EDITION_FOLDER['steam'])


def my_games(data_dir=None):
    """Documents/My Games/<the edition's folder>: Skyrim.ini, SkyrimPrefs.ini, SkyrimCustom.ini, Saves."""
    return ci_join(documents(data_dir), 'My Games/' + game_folder_name(data_dir))


def local_appdata(data_dir=None):
    """%LOCALAPPDATA% as the game sees it (SKYFORGE_LOCALAPPDATA for tests)."""
    if os.environ.get('SKYFORGE_LOCALAPPDATA'):
        return os.environ['SKYFORGE_LOCALAPPDATA']
    if windows():
        return os.environ.get('LOCALAPPDATA') or _known_folder(FOLDERID_LOCAL_APPDATA) or \
            os.path.join(_home(), 'AppData', 'Local')
    user = _user_dir(data_dir)
    if not user:
        return _join(_home(), '.local', 'share')
    for rel in ('AppData/Local', 'Local Settings/Application Data'):
        p = ci_path(user, rel)
        if p and os.path.isdir(p):
            return p
    return _join(user, 'AppData', 'Local')


def plugins_txt(data_dir=None):
    """The game's plugins.txt: AppData\\Local\\<the edition's folder>\\plugins.txt."""
    return ci_join(local_appdata(data_dir), game_folder_name(data_dir) + '/plugins.txt')


def _data_dir():
    try:
        import gamedata
        return gamedata.find_data_dir()
    except Exception:
        return None


# ---------- running programs ----------

def _windows_processes():
    """The names of every running program, lower case, from Windows itself (a Toolhelp snapshot: no program run, no
    text to decode); None if that fails."""
    try:
        import ctypes
        from ctypes import wintypes

        class ENTRY(ctypes.Structure):
            _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                        ('heap', ctypes.c_void_p), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                        ('parent', wintypes.DWORD), ('prio', ctypes.c_long), ('flags', wintypes.DWORD),
                        ('exe', ctypes.c_wchar * 260)]
        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        snap = k32.CreateToolhelp32Snapshot(2, 0)          # (TH32CS_SNAPPROCESS)
        if not snap or snap == ctypes.c_void_p(-1).value:
            return None
        try:
            e = ENTRY()
            e.size = ctypes.sizeof(ENTRY)
            names = set()
            ok = k32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(e))
            while ok:
                names.add(e.exe.lower())
                ok = k32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(e))
            return names or None
        finally:
            k32.CloseHandle(ctypes.c_void_p(snap))
    except Exception:
        return None


def pid_alive(pid):
    """Is the process with this number still running? (Windows: opened and asked for its exit code; never signalled:
    os.kill there would stop it.)"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if windows():
        try:
            import ctypes
            k32 = ctypes.WinDLL('kernel32', use_last_error=True)
            k32.OpenProcess.restype = ctypes.c_void_p
            h = k32.OpenProcess(0x1000, False, pid)        # (PROCESS_QUERY_LIMITED_INFORMATION)
            if not h:
                return ctypes.get_last_error() == 5        # (access denied: it's there, someone else's)
            try:
                code = ctypes.c_ulong()
                return bool(k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))) and code.value == 259
            finally:
                k32.CloseHandle(ctypes.c_void_p(h))
        except Exception:
            return False
    if os.path.isdir(_join(PROC, str(pid))):
        return True
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def running(exe):
    """Is a program of this name running? Windows: Windows' own list of processes (tasklist only if that fails, its
    output read as bytes whatever its code page: reading it as text could crash on a non-English Windows' letters);
    Linux: /proc (a Proton game's process is named after its .exe, its command line starts with the Windows path).
    Every "is Skyrim / MO2 open" check in Skyforge comes here."""
    low = exe.lower()
    if windows():
        names = _windows_processes()
        if names is not None:
            return low in names
        try:
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + exe, '/NH'], capture_output=True,
                                 creationflags=NO_WINDOW, timeout=10).stdout
            return low.encode('ascii', 'replace') in out.lower()
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        pids = [d for d in os.listdir(PROC) if d.isdigit()]
    except OSError:
        return False
    for pid in pids:
        d = _join(PROC, pid)
        try:
            with open(_join(d, 'comm'), encoding='utf-8', errors='replace') as f:
                if f.read().strip().lower() == low[:15]:
                    return True
            with open(_join(d, 'cmdline'), 'rb') as f:
                first = f.read().split(b'\0')[0].decode('utf-8', 'replace')
            if re.split(r'[\\/]', first)[-1].lower() == low:
                return True
        except OSError:
            continue
    return False


def detached(cmd, cwd=None, env=None):
    """Start a program that outlives Skyforge, with no console window."""
    if windows():
        return subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
    return subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def steam_command(appid=STEAM_APP):
    """How to have Steam start a game off Windows: steam -applaunch, Flatpak's Steam, else the steam:// link."""
    steam = shutil.which('steam')
    if steam:
        return [steam, '-applaunch', str(appid)]
    if shutil.which('flatpak') and os.path.isdir(_join(_home(), '.var', 'app', 'com.valvesoftware.Steam')):
        return ['flatpak', 'run', 'com.valvesoftware.Steam', '-applaunch', str(appid)]
    opener = shutil.which('xdg-open')
    if opener:
        return [opener, 'steam://rungameid/%d' % appid]
    return None


def start_steam_game(appid=STEAM_APP):
    """Ask Steam to start the game (it brings Proton along on Linux)."""
    if windows():
        os.startfile('steam://rungameid/%d' % appid)
        return
    cmd = steam_command(appid)
    if not cmd:
        raise OSError('Steam wasn\'t found (no steam, flatpak or xdg-open command).')
    detached(cmd)


def find_proton(data_dir=None):
    """The Proton the game is set to use (compatdata's config_info names its folder), else the newest installed
    (steamapps/common/Proton*, compatibilitytools.d/*). The path of its `proton` script, or None."""
    if windows():
        return None
    cdata = compat_data(data_dir)
    if cdata:
        try:
            with open(_join(cdata, 'config_info'), encoding='utf-8', errors='replace') as f:
                for line in f:
                    m = re.match(r'(\S.*?)/(?:files|dist)/', line.strip())
                    if m and os.path.isfile(_join(m.group(1), 'proton')):
                        return _join(m.group(1), 'proton')
        except OSError:
            pass
    found = []
    for lib in steam_libraries():
        common = _join(lib, 'steamapps', 'common')
        try:
            found += [_join(common, d) for d in os.listdir(common) if d.lower().startswith('proton')]
        except OSError:
            pass
    for root in steam_roots():
        tools = _join(root, 'compatibilitytools.d')
        try:
            found += [_join(tools, d) for d in os.listdir(tools)]
        except OSError:
            pass
    found = [d for d in found if os.path.isfile(_join(d, 'proton'))]
    if not found:
        return None
    def rank(d):
        name = os.path.basename(d).lower()
        nums = [int(n) for n in re.findall(r'\d+', name)]
        return ('experimental' in name, nums)
    return _join(max(found, key=rank), 'proton')


class NoRunner(OSError):
    """Off Windows with neither Proton nor Wine: a Windows program can't be run."""


def windows_runner(data_dir=None):
    """(command prefix, extra environment, name) for running a Windows .exe: ([], {}, '') on Windows; Proton with the
    game's prefix; Wine (the game's prefix if there is one); None when neither is here."""
    if windows():
        return [], {}, ''
    proton = find_proton(data_dir)
    cdata = compat_data(data_dir)
    if proton and cdata:
        roots = steam_roots()
        env = {'STEAM_COMPAT_DATA_PATH': cdata, 'STEAM_COMPAT_CLIENT_INSTALL_PATH': roots[0] if roots else '',
               'SteamAppId': str(STEAM_APP), 'SteamGameId': str(STEAM_APP), 'WINEDEBUG': '-all'}
        return [proton, 'run'], env, 'Proton'
    wine = shutil.which('wine64') or shutil.which('wine')
    if wine:
        env = {'WINEDEBUG': '-all'}
        if cdata:
            env['WINEPREFIX'] = _join(cdata, 'pfx')
        return [wine], env, 'Wine'
    return None


def win_path(p):
    """A path as a Windows program sees it: itself on Windows; Z:\\<absolute path> under Wine/Proton."""
    if windows():
        return p
    a = p if p.startswith('/') else os.path.abspath(p).replace('\\', '/')
    return 'Z:' + a.replace('/', '\\')


def run_windows(exe, args, data_dir=None, **kw):
    """subprocess.run of a Windows program: directly on Windows (no window), through Proton/Wine elsewhere. Raises
    NoRunner when it can't be run here."""
    r = windows_runner(data_dir)
    if r is None:
        raise NoRunner('%s is a Windows program and there\'s no Proton or Wine here to run it.' % os.path.basename(exe))
    pre, extra, _name = r
    if windows():
        return subprocess.run([exe] + list(args), creationflags=NO_WINDOW, **kw)
    env = dict(kw.pop('env', None) or os.environ, **extra)
    return subprocess.run(pre + [exe] + list(args), env=env, **kw)


def can_run_windows(data_dir=None):
    return windows_runner(data_dir) is not None


def pe_version(path):
    """(major, minor, build, private) from a Windows program's VS_FIXEDFILEINFO, read from the file itself (works
    anywhere), or None."""
    try:
        with open(path, 'rb') as f:
            b = f.read()
    except OSError:
        return None
    p = b.rfind(b'\xbd\x04\xef\xfe')
    if p < 0 or p + 16 > len(b):
        return None
    ms, ls = struct.unpack_from('<II', b, p + 8)
    return ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF


# ---------- the editor's window ----------

APP_BROWSERS = ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'microsoft-edge',
                'microsoft-edge-stable', 'brave-browser', 'vivaldi')


def app_window_command(url):
    """A command opening url in a window of its own (a Chromium-family browser's --app mode), or None off Windows
    without one; xdg-open is the caller's fallback (a normal browser tab)."""
    if windows():
        for base in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA')):
            edge = os.path.join(base or '', 'Microsoft', 'Edge', 'Application', 'msedge.exe')
            if base and os.path.isfile(edge):
                return [edge, '--app=' + url, '--window-size=1440,900']
        return None
    for name in APP_BROWSERS:
        b = shutil.which(name)
        if b:
            return [b, '--app=' + url, '--window-size=1440,900']
    return None


def open_window(url):
    """Skyforge's page in a window of its own if a browser can make one, else the default browser. True if a
    program was started."""
    cmd = app_window_command(url)
    if cmd:
        try:
            detached(cmd) if not windows() else subprocess.Popen(cmd)
            return True
        except OSError:
            pass
    if not windows():
        opener = shutil.which('xdg-open')
        if opener:
            try:
                detached([opener, url])
                return True
            except OSError:
                pass
    import webbrowser
    return webbrowser.open(url)


# ---------- speech ----------

def speech():
    """Which text-to-speech Skyforge can use: 'windows' (System.Speech), 'espeak-ng' / 'espeak', or None."""
    if windows():
        return 'windows'
    for name in ('espeak-ng', 'espeak'):
        if shutil.which(name):
            return name
    return None


def speech_label():
    s = speech()
    return {'windows': 'Windows\' voice', 'espeak-ng': 'eSpeak NG', 'espeak': 'eSpeak'}.get(s, '')


# ---------- choosing a folder: the system's own dialog ----------

# Windows' folder dialog (IFileOpenDialog, the one Explorer-style programs use), through PowerShell, parented to the
# window in front (Skyforge's) so it opens over it; prints the chosen folder, nothing when cancelled
_PICK_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class SkyforgePick {
  [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogCo {}
  [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IShellItem {
    void BindToHandler(IntPtr a, ref Guid b, ref Guid c, out IntPtr d); void GetParent(out IShellItem p);
    void GetDisplayName(uint sigdn, [MarshalAs(UnmanagedType.LPWStr)] out string name);
  }
  [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IFileDialog {
    [PreserveSig] int Show(IntPtr parent);
    void SetFileTypes(uint c, IntPtr f); void SetFileTypeIndex(uint i); void GetFileTypeIndex(out uint i);
    void Advise(IntPtr e, out uint c); void Unadvise(uint c); void SetOptions(uint o); void GetOptions(out uint o);
    void SetDefaultFolder(IShellItem i); void SetFolder(IShellItem i); void GetFolder(out IShellItem i);
    void GetCurrentSelection(out IShellItem i); void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string n);
    void GetFileName(out IntPtr n); void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string t);
    void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string t);
    void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string t); void GetResult(out IShellItem i);
  }
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHCreateItemFromParsingName(string path, IntPtr bc, ref Guid riid, out IShellItem item);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  public static string Pick(string title, string start) {
    IFileDialog d = (IFileDialog)new FileOpenDialogCo();
    d.SetOptions(0x20 | 0x40 | 0x800);           // pick folders, file system only, must exist
    d.SetTitle(title); d.SetOkButtonLabel("Add folder");
    if (!String.IsNullOrEmpty(start)) {
      try { Guid g = typeof(IShellItem).GUID; IShellItem it; SHCreateItemFromParsingName(start, IntPtr.Zero, ref g, out it); d.SetFolder(it); } catch {}
    }
    if (d.Show(GetForegroundWindow()) != 0) return "";
    IShellItem r; d.GetResult(out r); string path; r.GetDisplayName(0x80058000, out path); return path;
  }
}
'@
[SkyforgePick]::Pick($env:SKYFORGE_PICK_TITLE, $env:SKYFORGE_PICK_START)
"""


def pick_folder(title='Choose a folder', start=''):
    """The system's own folder dialog: the chosen folder, '' when cancelled, None when there's none to show (then the
    path is typed instead). Windows: Explorer's folder dialog; Linux: zenity or kdialog when installed."""
    try:
        if windows():
            env = dict(os.environ, SKYFORGE_PICK_TITLE=title, SKYFORGE_PICK_START=start or '')
            out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-STA', '-Command', _PICK_PS],
                                 capture_output=True, env=env, timeout=3600,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if out.returncode:
                return None
            return out.stdout.decode('utf-8', 'replace').strip().lstrip('\ufeff')
        if shutil.which('zenity'):
            cmd = ['zenity', '--file-selection', '--directory', '--title=' + title] + (['--filename=' + start + '/'] if start else [])
        elif shutil.which('kdialog'):
            cmd = ['kdialog', '--getexistingdirectory', start or _home(), '--title', title]
        else:
            return None
        out = subprocess.run(cmd, capture_output=True, timeout=3600)
        return out.stdout.decode('utf-8', 'replace').strip() if out.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return None


# ---------- memory: what the background learners need before they start ----------
# Measured 30 Nov 2026 from an empty home (packaging/check/measure.py): peak memory of each learner's processes,
# rounded up. Editing itself is about 1 GB.
NEEDS_MB = {'survey': 2800, 'dungeons': 2000, 'land': 1800, 'towns': 1100}
RESERVE_MB = 700            # (left for Windows, the page and Skyforge itself while a learner runs)


def memory():
    """(total, free) memory in MB, or (0, 0) when it can't be read (then nothing is refused)."""
    if windows():
        try:
            import ctypes
            from ctypes import wintypes

            class MS(ctypes.Structure):
                _fields_ = [('len', wintypes.DWORD), ('load', wintypes.DWORD), ('total', ctypes.c_ulonglong),
                            ('avail', ctypes.c_ulonglong), ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong),
                            ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong), ('ext', ctypes.c_ulonglong)]
            m = MS()
            m.len = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.total // 2**20, m.avail // 2**20
        except Exception:
            pass
        return 0, 0
    try:
        got = {}
        with open('/proc/meminfo') as f:
            for line in f:
                k, _, v = line.partition(':')
                got[k] = int(v.split()[0]) // 1024
        return got.get('MemTotal', 0), got.get('MemAvailable', 0)
    except (OSError, ValueError):
        return 0, 0


def need_memory(what, title):
    """Refuse (ValueError, a sentence for the page) to start a learner that would push this PC into swapping, which
    freezes everything rather than failing: NEEDS_MB[what] plus a reserve must be free. SKYFORGE_MEMORY_MB pretends
    so much is free (tests)."""
    total, free = memory()
    if os.environ.get('SKYFORGE_MEMORY_MB'):
        free = int(os.environ['SKYFORGE_MEMORY_MB'])
    need = NEEDS_MB.get(what, 0) + RESERVE_MB
    if free and free < need:
        raise ValueError('%s needs about %.1f GB of free memory; %.1f GB is free now. Close other programs (Skyrim, '
                         'a browser with many tabs) and try again.' % (title, need / 1024.0, free / 1024.0))



# ---------- which programs have a file open (Windows: the Restart Manager, as Windows' own "file in use" asks) ----------
def file_holders(path):
    """[{pid, name, exe}] of the programs that have path open, or [] (nothing, or not Windows, or Windows wouldn't
    say). Save uses it to name the program that keeps it from replacing a plugin, instead of guessing (testers,
    30 Nov and 5 Dec 2026: "held open by another program" with nothing of theirs open)."""
    if not windows():
        return []
    import ctypes
    from ctypes import wintypes
    try:
        rm = ctypes.WinDLL('rstrtmgr')
        k32 = ctypes.WinDLL('kernel32')
    except OSError:
        return []

    class UNIQUE(ctypes.Structure):
        _fields_ = [('pid', wintypes.DWORD), ('start', wintypes.FILETIME)]

    class INFO(ctypes.Structure):
        _fields_ = [('proc', UNIQUE), ('app', ctypes.c_wchar * 256), ('svc', ctypes.c_wchar * 64),
                    ('kind', wintypes.DWORD), ('status', wintypes.DWORD), ('session', wintypes.DWORD),
                    ('restartable', wintypes.BOOL)]
    handle = wintypes.DWORD()
    key = ctypes.create_unicode_buffer(33)
    if rm.RmStartSession(ctypes.byref(handle), 0, key):
        return []
    out = []
    try:
        files = (wintypes.LPCWSTR * 1)(os.path.abspath(path))
        if rm.RmRegisterResources(handle, 1, files, 0, None, 0, None):
            return []
        need, n, why = wintypes.UINT(0), wintypes.UINT(0), wintypes.DWORD(0)
        r = rm.RmGetList(handle, ctypes.byref(need), ctypes.byref(n), None, ctypes.byref(why))
        if r not in (0, 234) or not need.value:              # (234: more data, the list's size in need)
            return []
        infos = (INFO * need.value)()
        n = wintypes.UINT(need.value)
        if rm.RmGetList(handle, ctypes.byref(need), ctypes.byref(n), infos, ctypes.byref(why)):
            return []
        k32.OpenProcess.restype = wintypes.HANDLE
        for i in range(n.value):
            pid = infos[i].proc.pid
            exe = ''
            h = k32.OpenProcess(0x1000, False, pid)            # (PROCESS_QUERY_LIMITED_INFORMATION)
            if h:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if k32.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, buf, ctypes.byref(size)):
                    exe = buf.value
                k32.CloseHandle(wintypes.HANDLE(h))
            out.append({'pid': pid, 'name': infos[i].app or os.path.basename(exe), 'exe': exe})
    finally:
        rm.RmEndSession(handle)
    return out


def command_line(pid):
    """A process's command line (Windows, through its own process list), or ''."""
    if not windows():
        try:
            with open(_join(PROC, str(pid), 'cmdline'), 'rb') as f:
                return f.read().replace(b'\0', b' ').decode('utf-8', 'replace')
        except OSError:
            return ''
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                              '(Get-CimInstance Win32_Process -Filter "ProcessId=%d").CommandLine' % int(pid)],
                             capture_output=True, creationflags=NO_WINDOW, timeout=20)
        return out.stdout.decode('utf-8', 'replace').strip()
    except (OSError, subprocess.SubprocessError):
        return ''

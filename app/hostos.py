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


def documents(data_dir=None):
    """The Documents folder the game sees: Windows' own, or the prefix's (newer Wine 'Documents', older 'My
    Documents'). Off Windows with no prefix yet: ~/Documents, only so callers have a path to say."""
    if windows():
        return os.path.join(_home(), 'Documents')
    user = _user_dir(data_dir)
    if not user:
        return _join(_home(), 'Documents')
    for name in ('Documents', 'My Documents'):
        p = ci_path(user, name)
        if p and os.path.isdir(p):
            return p
    return _join(user, 'Documents')


def my_games(data_dir=None):
    """Documents/My Games/Skyrim Special Edition: Skyrim.ini, SkyrimPrefs.ini, Saves."""
    return ci_join(documents(data_dir), 'My Games/Skyrim Special Edition')


def local_appdata(data_dir=None):
    """%LOCALAPPDATA% as the game sees it: plugins.txt is in its 'Skyrim Special Edition'."""
    if windows():
        return os.environ.get('LOCALAPPDATA', '')
    user = _user_dir(data_dir)
    if not user:
        return _join(_home(), '.local', 'share')
    for rel in ('AppData/Local', 'Local Settings/Application Data'):
        p = ci_path(user, rel)
        if p and os.path.isdir(p):
            return p
    return _join(user, 'AppData', 'Local')


def _data_dir():
    try:
        import gamedata
        return gamedata.find_data_dir()
    except Exception:
        return None


# ---------- running programs ----------

def running(exe):
    """Is a program of this name running? Windows: tasklist; Linux: /proc (a Proton game's process is named after
    its .exe, its command line starts with the Windows path)."""
    low = exe.lower()
    if windows():
        try:
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + exe, '/NH'], capture_output=True, text=True,
                                 creationflags=NO_WINDOW, timeout=10).stdout
            return low in out.lower()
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

"""Mod Organizer 2: a profile read as the game would see it through MO2, and a new plugin given a mod folder of its own.

MO2 leaves Skyrim's Data folder alone. Each mod sits in its own folder under mods\\ holding what would go in Data; a
profile says which are on and in what priority (modlist.txt, highest first), which plugins are on (plugins.txt, '*'
before the ones that are) and their order (loadorder.txt). When MO2 starts the game it lays them over Data in a
virtual folder: Data lowest, then the mods by priority, overwrite on top. A Loadout works out the same picture from the
files, so Skyforge needn't be started through MO2 (and a Skyforge that was, sees MO2's virtual folder directly: then
it simply reads Data). After FOLab's loadout.py and mo2write.py, retargeted to Skyrim Special Edition.

Writes: only when a new plugin is saved (new_mod): a mod folder of its own marked as Skyforge's in its meta.ini, and a
line in each of the profile's lists, their old copies in backups\\mo2 first. MO2 rewrites those lists when it closes,
so that's refused while MO2 is open. An existing plugin is saved where it is (its mod folder, or Data).
"""
import fnmatch
import os
import re
import shutil
import time

import bsa
import gamedata
import home
import hostos
import tes4

GAME_NAMES = ('skyrim special edition', 'skyrimse', 'skyrim se', 'skyrim anniversary edition', 'skyrim vr')
HIDDEN = '.mohidden'
MARK = 'madeBySkyforge=true'
LISTS = ('modlist.txt', 'plugins.txt', 'loadorder.txt')
COMMON = [r'C:\Modding\MO2', r'C:\MO2', r'C:\Mod Organizer 2', r'C:\ModOrganizer', r'C:\Games\MO2',
          r'C:\Games\Mod Organizer 2', r'D:\Modding\MO2', r'D:\MO2', r'D:\Mod Organizer 2', r'E:\Modding\MO2']
PLUGIN_EXT = ('.esp', '.esm', '.esl')


def in_wine():
    """Running the Windows build under Wine (or Proton): ntdll has Wine's own export."""
    try:
        import ctypes
        return hasattr(ctypes.windll.ntdll, 'wine_get_version')
    except (AttributeError, OSError):
        return False


def under_mo2():
    """Did MO2 start this program? Then its virtual folder is in this process already: Data shows the mods.
    Never under Wine (4 Dec 2026, a Linux tester running the Windows build: Skyforge said "Started from Mod Organizer
    2", locked every Data folders control and the Path box, and loaded only the base game; MO2's usvfs doesn't run
    under Wine anyway). On Windows the library must really be loaded from a file of that name."""
    if in_wine():
        return False
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetModuleHandleW.restype = ctypes.c_void_p
        k.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        k.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
        for name in ('usvfs_x64.dll', 'usvfs_x86.dll'):
            h = k.GetModuleHandleW(name)
            if not h:
                continue
            buf = ctypes.create_unicode_buffer(1024)
            n = k.GetModuleFileNameW(h, buf, 1024)
            path = buf.value[:n] if n else ''
            if path and os.path.basename(path).lower() == name and os.path.isfile(path):
                return True
        return False
    except (AttributeError, OSError):
        return False


def unavailable():
    """Why MO2 profiles aren't offered here, or '' (Windows). MO2 is a Windows program: on Linux it runs inside a Wine
    prefix of its own with Windows paths in its files, which Skyforge doesn't follow."""
    if hostos.windows():
        return ''
    return ('On Linux Skyforge doesn\'t look for Mod Organizer 2 by itself: give its folder (the one with '
            'ModOrganizer.ini, or its mods folder) on the Data folders tab, and its profiles are offered here.')


def mo2_running():
    return hostos.running('ModOrganizer.exe')


# ---------- MO2's files ----------

def _read_text(path):
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError:
        return []
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252', 'replace')
    return text.splitlines()


def _value(v):
    """A value as Qt's settings file keeps it."""
    v = v.strip()
    m = re.fullmatch(r'@ByteArray\((.*)\)', v)
    if m:
        v = m.group(1)
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        v = v[1:-1]
    return v.replace('\\\\', '\\').replace('\\"', '"')


def read_ini(path):
    """{section: {key: value}}, keys keeping their case (not configparser: % and 1\\title keys are ordinary here)."""
    out, sec = {}, 'General'
    for line in _read_text(path):
        s = line.strip()
        if not s or s[0] in ';#':
            continue
        if s[0] == '[' and s[-1] == ']':
            sec = s[1:-1]
        elif '=' in s:
            k, v = s.split('=', 1)
            out.setdefault(sec, {})[k.strip()] = _value(v)
    return out


def native(path, near=''):
    """A path from MO2's own files as this system spells it. On Windows: as it is. Elsewhere MO2 runs under Wine or
    Proton and writes Windows paths: Z:\\home\\me\\… is /home/me/…; another drive is the Wine prefix's own
    (<prefix>/dosdevices/c: and so on, the prefix found above `near`, the instance folder); an unknown drive is left as
    it is."""
    if hostos.windows() or not re.match(r'^[A-Za-z]:[\\/]', path or ''):
        return path
    letter, rest = path[0].lower(), path[3:].replace('\\', '/')
    if letter == 'z':
        return '/' + rest
    d = os.path.abspath(near or '.')
    while True:
        dev = os.path.join(d, 'dosdevices', letter + ':')
        if os.path.exists(dev):
            return os.path.join(dev, rest)
        if letter == 'c' and os.path.isdir(os.path.join(d, 'drive_c')):
            return os.path.join(d, 'drive_c', rest)
        up = os.path.dirname(d)
        if up == d:
            return path
        d = up


class Instance:
    """An MO2 instance: a folder with ModOrganizer.ini (beside the program when portable, else
    %LOCALAPPDATA%\\ModOrganizer\\<name>)."""

    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        self.ini_path = os.path.join(self.folder, 'ModOrganizer.ini')
        if not os.path.isfile(self.ini_path):
            raise FileNotFoundError('There\'s no ModOrganizer.ini in %s.' % self.folder)
        ini = read_ini(self.ini_path)
        g, s = ini.get('General', {}), ini.get('Settings', {})
        self.game_name = g.get('gameName', '')
        self.game_path = os.path.normpath(native(g['gamePath'], self.folder)) if g.get('gamePath') else ''
        self.selected = g.get('selected_profile', '')
        self.base = self._folder(s.get('base_directory'), self.folder, self.folder)
        self.mods_dir = self._folder(s.get('mod_directory'), os.path.join(self.base, 'mods'), self.base)
        self.profiles_dir = self._folder(s.get('profiles_directory'), os.path.join(self.base, 'profiles'), self.base)
        self.overwrite_dir = self._folder(s.get('overwrite_directory'), os.path.join(self.base, 'overwrite'), self.base)
        self.name = os.path.basename(self.folder)
        self.is_skyrim = self.game_name.strip().lower() in GAME_NAMES

    @staticmethod
    def _folder(value, default, base):
        return os.path.normpath(native(value.replace('%BASE_DIR%', base), base)) if value else os.path.normpath(default)

    @property
    def data_dir(self):
        return os.path.join(self.game_path, 'Data') if self.game_path else ''

    def profiles(self):
        if not os.path.isdir(self.profiles_dir):
            return []
        return sorted(d for d in os.listdir(self.profiles_dir) if os.path.isfile(os.path.join(self.profiles_dir, d, 'modlist.txt')))


def find_instances(extra=()):
    """[Instance] for Skyrim SE: the usual places, the folders MO2's link handler knows, and the ones given."""
    folders, seen, out = [], set(), []
    if not hostos.windows() and not extra:          # (on Linux only the folders the user gave: remembered())
        return []
    root = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ModOrganizer')
    if hostos.windows() and os.path.isdir(root):
        folders += [os.path.join(root, d) for d in sorted(os.listdir(root))]
        handler = read_ini(os.path.join(root, 'nxmhandler.ini')).get('handlers', {})
        folders += [os.path.dirname(v) for k, v in handler.items() if k.endswith('executable')]
    folders += list(extra) + COMMON
    for d in folders:
        key = os.path.normcase(os.path.abspath(d))
        if key in seen or not os.path.isfile(os.path.join(d, 'ModOrganizer.ini')):
            continue
        seen.add(key)
        try:
            inst = Instance(d)
        except (OSError, ValueError):
            continue
        if inst.is_skyrim:
            out.append(inst)
    return out


def remembered():
    """MO2 folders the user pointed Skyforge at (File › Data folders: an instance folder or its mods folder), kept in
    the settings: where it doesn't look by itself (Linux, an instance somewhere of one's own)."""
    try:
        import json
        with open(home.SETTINGS, encoding='utf-8') as f:
            got = json.load(f).get('mo2_folders') or []
        return [x for x in got if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def instance_of(path):
    """The MO2 instance a folder is (it holds ModOrganizer.ini) or whose mods folder it is, as an Instance, else None.
    (A Linux tester, 7 Dec 2026, gave Data folders his MO2 mods folder: each mod a folder of its own, so Skyforge
    offered only the first mod in it.)"""
    p = os.path.normpath(path)
    for d in (p, os.path.dirname(p)):
        if os.path.isfile(os.path.join(d, 'ModOrganizer.ini')):
            try:
                inst = Instance(d)
            except (OSError, ValueError):
                return None
            if d == p or os.path.normcase(p) == os.path.normcase(inst.mods_dir):
                return inst
    return None


def choices():
    """What the Data dialog offers: [{folder, instance, profile, title, selected}] for every Skyrim profile found."""
    out = []
    for inst in find_instances(remembered()):
        for p in inst.profiles():
            out.append({'folder': inst.folder, 'instance': inst.name, 'profile': p, 'title': '%s › %s' % (inst.name, p),
                        'selected': p == inst.selected, 'data': inst.data_dir})
    return out


def read_modlist(path):
    """[{'name', 'on', 'unmanaged'}] as the file has them: highest priority first."""
    out = []
    for line in _read_text(path):
        s = line.strip()
        if s and s[0] in '+-*':
            out.append({'name': s[1:], 'on': s[0] != '-', 'unmanaged': s[0] == '*'})
    return out


def read_plugins(path):
    """[(name, on)] in the file's order; Skyrim SE's lists put '*' before the plugins that are on."""
    return [(l.strip().lstrip('*'), l.strip().startswith('*')) for l in _read_text(path) if l.strip() and not l.lstrip().startswith('#')]


class Layers:
    """Folders laid over one another as if they were one Data folder, lowest priority first, a later one winning: what
    GameData reads through (`view`: path, under, archives_like) and where plugins are found, from their real paths. A
    Loadout (an MO2 profile) and datafolders.Folders (extra folders, as OpenMW's data= lines) are both one; layers()
    says which folders, kind which it is."""
    kind = ''
    title = ''
    data_dir = ''
    _index = _plugins = None

    def layers(self):
        raise NotImplementedError

    def spec(self):
        """What a job in another process opens this again from (JSON; datafolders.reopen)."""
        raise NotImplementedError

    def extra_script_dirs(self):
        """Folders where scripts made before a plugin had a name were put (Get ready to share looks there too)."""
        return []

    def index(self):
        """{lower path under Data, backslashes: (real file, the layer that wins)}. Walked once."""
        if self._index is None:
            found = {}
            for layer, folder in self.layers():
                for d, dirs, files in os.walk(folder):
                    dirs[:] = [x for x in dirs if not x.endswith(HIDDEN)]
                    rel_dir = os.path.relpath(d, folder)
                    for fn in files:
                        if fn.endswith(HIDDEN) or (rel_dir == '.' and fn.lower() == 'meta.ini'):
                            continue
                        found[bsa.norm(fn if rel_dir == '.' else os.path.join(rel_dir, fn))] = (os.path.join(d, fn), layer)
            self._index = found
        return self._index

    def path(self, rel):
        hit = self.index().get(bsa.norm(rel))
        return hit[0] if hit else None

    def who(self, rel):
        hit = self.index().get(bsa.norm(rel))
        return hit[1] if hit else None

    def under(self, top):
        pre = bsa.norm(top).rstrip('\\') + '\\'
        return [(rel, hit[0]) for rel, hit in self.index().items() if rel.startswith(pre)]

    def archives_like(self, pattern):
        pat = pattern.lower()
        return [self.index()[r][0] for r in sorted(self.index()) if '\\' not in r and r.endswith('.bsa') and fnmatch.fnmatchcase(r, pat)]

    def plugin_files(self):
        """{lower name: name as spelt}: every plugin at the top of any layer that's on."""
        if self._plugins is None:
            self._plugins = {rel: os.path.basename(hit[0]) for rel, hit in self.index().items()
                             if '\\' not in rel and rel.endswith(PLUGIN_EXT)}
        return self._plugins

    def plugin_path(self, name):
        hit = self.index().get(name.lower())
        return hit[0] if hit else None

    def official(self):
        """The game, its DLC and the Creation Club plugins it always loads, in its order (those present)."""
        on = self.plugin_files()
        return [on[n.lower()] for n in gamedata.official_plugins(self.data_dir) if n.lower() in on]

    def _listed(self, order, on):
        """[(name, on)]: the always-loaded ones first, then the names in order (those present), then any plugin no
        list mentions (off). on: {lower name: on}."""
        out, seen = [], set()
        for n in self.official():
            seen.add(n.lower())
            out.append((n, True))
        for n in list(order) + sorted(self.plugin_files().values()):
            low = n.lower()
            if low in seen or low not in self.plugin_files():
                continue
            seen.add(low)
            out.append((self.plugin_files()[low], on.get(low, False)))
        return out


class Loadout(Layers):
    """A profile as MO2's virtual folder would show it."""
    kind = 'mo2'

    def __init__(self, instance, profile):
        self.instance, self.profile = instance, profile
        self.folder = os.path.join(instance.profiles_dir, profile)
        if not os.path.isfile(os.path.join(self.folder, 'modlist.txt')):
            raise FileNotFoundError('The profile "%s" isn\'t in %s.' % (profile, instance.profiles_dir))
        self.title = '%s › %s' % (instance.name, profile)
        self.data_dir = instance.data_dir
        self.modlist = read_modlist(os.path.join(self.folder, 'modlist.txt'))
        self.plugin_list = read_plugins(os.path.join(self.folder, 'plugins.txt'))
        self.order_list = [n for n, _on in read_plugins(os.path.join(self.folder, 'loadorder.txt'))]

    def layers(self):
        """(name, folder), lowest priority first: the real Data, the mods that are on, overwrite."""
        out = [('Data folder', self.data_dir)] if self.data_dir else []
        for m in reversed(self.modlist):
            if m['on'] and not m['unmanaged'] and not m['name'].endswith('_separator'):
                out.append((m['name'], os.path.join(self.instance.mods_dir, m['name'])))
        out.append(('Overwrite', self.instance.overwrite_dir))
        return out

    def spec(self):
        return [self.instance.folder, self.profile]

    def extra_script_dirs(self):
        return [self.instance.overwrite_dir]

    def listed(self):
        """[(name, on)] in the profile's order: the always-loaded ones first, then loadorder.txt, then plugins.txt, then
        any plugin a mod has that neither lists (off)."""
        return self._listed(self.order_list + [n for n, _o in self.plugin_list], {n.lower(): o for n, o in self.plugin_list})

    def summary(self):
        mods = [m for m in self.modlist if not m['unmanaged'] and not m['name'].endswith('_separator')]
        return {'title': self.title, 'instance': self.instance.folder, 'profile': self.profile, 'data': self.data_dir,
                'mods_on': sum(1 for m in mods if m['on']), 'mods': len(mods),
                'plugins_on': sum(1 for _n, o in self.listed() if o), 'plugins': len(self.plugin_files())}


def open_loadout(folder, profile):
    inst = Instance(folder)
    if not inst.is_skyrim:
        raise ValueError('That MO2 instance is for %s, not Skyrim Special Edition.' % (inst.game_name or 'another game'))
    return Loadout(inst, profile)


# ---------- a new plugin's own mod folder ----------

def _read_lines(path):
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        text, enc = raw.decode('utf-8-sig'), 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    except UnicodeDecodeError:
        text, enc = raw.decode('cp1252', 'replace'), 'cp1252'
    return text.splitlines(), (enc, '\r\n' if b'\r\n' in raw or not raw else '\n')


def _write_lines(path, lines, how):
    enc, end = how
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        f.write((end.join(lines) + end).encode(enc, 'replace'))
    home.replace(tmp, path)


def is_mine(folder):
    try:
        with open(os.path.join(folder, 'meta.ini'), encoding='utf-8', errors='replace') as f:
            return any(l.strip() == MARK for l in f)
    except OSError:
        return False


def new_mod_folder(lo, plugin, make=True, lists=True):
    """Where a new plugin goes: a mod folder named after it (refused if MO2 has one of that name it didn't get from
    Skyforge, or while MO2 is open). make: and made, with its meta.ini (after the plugin has been built, so a failed
    Save leaves nothing behind). The profile's lists aren't touched until list_mod. lists=False: for scripts compiled
    before the plugin's first Save, which only need the folder (MO2 being open doesn't matter then)."""
    name = os.path.splitext(plugin)[0].strip().rstrip('.')
    if not name or any(c in name for c in '<>:"/\\|?*'):
        raise ValueError('"%s" can\'t be the name of a mod folder.' % name)
    folder = os.path.join(lo.instance.mods_dir, name)
    if os.path.exists(folder) and not is_mine(folder):
        raise ValueError('MO2 already has a mod called "%s" that Skyforge didn\'t make: give the plugin another name.' % name)
    if lists and mo2_running():
        raise ValueError('Mod Organizer 2 is open, and it rewrites its lists when it closes. Close MO2, then Save again '
                         '(your changes are kept meanwhile).')
    if not make:
        return folder
    os.makedirs(folder, exist_ok=True)
    if is_mine(folder):
        return folder
    with open(os.path.join(folder, 'meta.ini'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('[General]\ngameName=SkyrimSE\nmodid=0\nversion=\ncomments=Made in Skyforge\n%s\n' % MARK)
    return folder


def list_mod(lo, folder, plugin):
    """The mod on, at the top of modlist.txt (highest priority), and its plugin on and last in plugins.txt and
    loadorder.txt. The lists' old copies go to backups\\mo2 first."""
    keep = os.path.join(home.BACKUPS, 'mo2', time.strftime('%Y-%m-%d %H%M%S'))
    os.makedirs(keep, exist_ok=True)
    for fn in LISTS:
        p = os.path.join(lo.folder, fn)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(keep, fn))
    name = os.path.basename(folder)
    same = lambda a, b: a.strip().lower() == b.lower()
    path = os.path.join(lo.folder, 'modlist.txt')
    lines, how = _read_lines(path)
    lines = [l for l in lines if not (l[:1] in '+-' and same(l[1:], name))]
    at = 0
    while at < len(lines) and lines[at].lstrip().startswith('#'):
        at += 1
    lines.insert(at, '+' + name)
    _write_lines(path, lines, how)
    for fn, mark in (('plugins.txt', '*'), ('loadorder.txt', '')):
        path = os.path.join(lo.folder, fn)
        if os.path.isfile(path):
            lines, how = _read_lines(path)
            lines = [l for l in lines if not same(l.lstrip('*'), plugin)] + [mark + plugin]
            _write_lines(path, lines, how)
        elif fn == 'plugins.txt':
            _write_lines(path, ['*' + plugin], ('utf-8', '\r\n'))
    return keep

"""The game's data as one thing: its Data folder, plugins in load order, archives, and an index of every form.
Read-only."""
import glob
import os
import re
import struct
import threading

import bsa
import hostos
import strings
import tes4

_ARCHIVES_LOCK = threading.Lock()
STEAM_APP = 489830
# The game's own files, in the order the launcher loads them
OFFICIAL = ['Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'HearthFires.esm', 'Dragonborn.esm']
# (then the Creation Club content the game lists in Skyrim.ccc beside SkyrimSE.exe, in that order, those present)

# Base record types that are drawn from a mesh (MODL)
class NotLoaded(KeyError, ValueError):
    """A form key of a plugin that isn't loaded: a KeyError (not found) that's also a ValueError, which is what the code
    catching from_key's failures has always caught."""


MODEL_TYPES = {'STAT', 'MSTT', 'FURN', 'CONT', 'DOOR', 'LIGH', 'MISC', 'ACTI', 'TACT', 'IDLM', 'BOOK', 'WEAP',
               'ARMO', 'ALCH', 'AMMO', 'KEYM', 'SCRL', 'SLGM', 'INGR', 'TREE', 'FLOR', 'GRAS', 'ADDN', 'ARTO',
               'HAZD', 'BPTD', 'MOVS', 'SCOL'}     # (SCOL: static collections, drawn by their MODL)
REF_TYPES = {'REFR', 'ACHR', 'PGRE', 'PMIS', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA', 'PHZD', 'NAVM'}
# Form IDs below this are made by the game itself, not by any plugin (markers such as 0x20)
BUILTIN_LIMIT = 0x800


GAME_FOLDER = 'Skyrim Special Edition'
GAME_EXE = 'SkyrimSE.exe'
# Where Windows is told a program lives: (hive, key, value). Steam itself, then the game as its launcher, Steam's
# uninstaller and GOG's each write it down.
_STEAM_KEYS = [('HKCU', r'Software\Valve\Steam', 'SteamPath'), ('HKLM', r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath'),
               ('HKLM', r'SOFTWARE\Valve\Steam', 'InstallPath')]
_STEAM_USUAL = [r'C:\Program Files (x86)\Steam', r'C:\Program Files\Steam']
_GAME_KEYS = [('HKLM', r'SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition', 'Installed Path'),
              ('HKLM', r'SOFTWARE\Bethesda Softworks\Skyrim Special Edition', 'Installed Path'),
              ('HKLM', r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App %d' % STEAM_APP, 'InstallLocation'),
              # (GOG: Special Edition 1711230643, Anniversary Edition 1162721350, as MO2's Skyrim SE plugin has them)
              ('HKLM', r'SOFTWARE\WOW6432Node\GOG.com\Games\1711230643', 'path'),
              ('HKLM', r'SOFTWARE\GOG.com\Games\1711230643', 'path'),
              ('HKLM', r'SOFTWARE\WOW6432Node\GOG.com\Games\1162721350', 'path'),
              ('HKLM', r'SOFTWARE\GOG.com\Games\1162721350', 'path')]


def _epic_installs():
    """Where the Epic Games launcher installed Skyrim SE: its manifests (ProgramData\\Epic\\EpicGamesLauncher\\Data\\
    Manifests\\*.item, JSON) name every game's InstallLocation; the ones with SkyrimSE.exe in them."""
    import json
    root = os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'Epic', 'EpicGamesLauncher', 'Data',
                        'Manifests')
    out = []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for n in names:
        if not n.lower().endswith('.item'):
            continue
        try:
            with open(os.path.join(root, n), encoding='utf-8', errors='replace') as f:
                loc = json.load(f).get('InstallLocation') or ''
        except (OSError, ValueError, AttributeError):
            continue
        if loc and os.path.isfile(os.path.join(loc, GAME_EXE)):
            out.append(os.path.normpath(loc))
    return out


def _registry(hive, key, value):
    """A text value Windows keeps, or '' (also anywhere that isn't Windows)."""
    try:
        import winreg
        with winreg.OpenKey(getattr(winreg, {'HKCU': 'HKEY_CURRENT_USER', 'HKLM': 'HKEY_LOCAL_MACHINE'}[hive]), key) as k:
            v = winreg.QueryValueEx(k, value)[0]
        return v if isinstance(v, str) else ''
    except (ImportError, OSError):
        return ''


def _steam_libraries():
    """Every Steam library folder: Steam's own folder, wherever Windows says it is, and the others its list names."""
    if not hostos.windows():                # (Linux: ~/.steam, ~/.local/share/Steam… and their libraryfolders.vdf)
        return hostos.steam_libraries()
    # (the usual places first, spelt as they always were; the registry writes Steam's path in lower case)
    roots = list(_STEAM_USUAL) + [_registry(*k) for k in _STEAM_KEYS]
    out = []
    for root in roots:
        if not root:
            continue
        root = os.path.normpath(root)
        vdf = os.path.join(root, 'steamapps', 'libraryfolders.vdf')
        if os.path.isfile(vdf):
            out.append(root)
            with open(vdf, encoding='utf-8', errors='replace') as f:
                out += [os.path.normpath(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    return _once(out)


def _once(paths):
    """Each folder once, however its letters are cased; the first spelling stays."""
    seen = {}
    for p in paths:
        seen.setdefault(os.path.normcase(p), p)
    return list(seen.values())


def data_dir_from(path):
    """The game's Data folder from whatever was pointed at: Data itself, the game's folder, or a file in either
    (SkyrimSE.exe, Skyrim.esm). None if the game isn't there. Never Steam's download folder: files held open
    there stop Steam moving them into place ("disk write error")."""
    p = os.path.normpath(os.path.expandvars((path or '').strip().strip('"')))
    if not p or p == '.':
        return None
    if os.path.isfile(p):
        p = os.path.dirname(p)
    for d in (p, os.path.join(p, 'Data')):
        if os.path.isfile(os.path.join(d, 'Skyrim.esm')) and 'steamapps\\downloading' not in d.lower().replace('/', '\\'):
            return d
    return None


def _chosen():
    """The folder the user pointed Skyforge at (`remember_data_dir`), while the game is still there."""
    import json
    import home
    try:
        with open(home.SETTINGS, encoding='utf-8') as f:
            return data_dir_from(json.load(f).get('game_data') or '')
    except (OSError, ValueError, AttributeError):
        return None


def remember_data_dir(path):
    """Keep the user's own answer to where the game is. Returns the Data folder, or None if the game isn't there."""
    import json
    import home
    d = data_dir_from(path)
    if not d:
        return None
    p = home.SETTINGS
    try:
        with open(p, encoding='utf-8') as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    s['game_data'] = d
    home.write_json(p, s)
    return d


def looked_in():
    """Every place Skyforge looks for the game by itself, for saying where it looked. SKYFORGE_HIDE_GAME (tests and
    page walks only): nowhere, as on a PC without Skyrim, so the first start's "where is Skyrim?" can be walked."""
    if os.environ.get('SKYFORGE_HIDE_GAME'):
        return []
    out = [os.path.join(lib, 'steamapps', 'common', GAME_FOLDER) for lib in _steam_libraries()]
    out += [os.path.normpath(v) for v in (_registry(*k) for k in _GAME_KEYS) if v]
    if hostos.windows():
        out += _epic_installs()
    return _once(out)


def find_data_dir():
    """SKYFORGE_DATA, else the folder the user chose, else the game wherever Steam, the game's own launcher or GOG
    put it. None when it's nowhere to be found: the server then asks (`server.NO_GAME`)."""
    env = os.environ.get('SKYFORGE_DATA')
    if env:
        return env
    d = _chosen()
    if d:
        return d
    for place in looked_in():
        d = data_dir_from(place)
        if d:
            return d
    return None


def official_plugins(data_dir):
    """The plugins the game always loads, in its order: the game and its DLC, then the Creation Club content
    Skyrim.ccc lists (Anniversary Edition and single purchases), those present in Data."""
    names = list(OFFICIAL)
    try:
        with open(os.path.join(os.path.dirname(data_dir), 'Skyrim.ccc'), encoding='utf-8', errors='replace') as f:
            names += [ln.strip() for ln in f if ln.strip() and not ln.startswith('#')]
    except OSError:
        pass
    present = {n.lower(): n for n in os.listdir(data_dir)} if os.path.isdir(data_dir) else {}
    return [present[n.lower()] for n in dict.fromkeys(names) if n.lower() in present]


# SkyrimSE.exe's own sResourceArchiveList (read from the program, docs/exe-research.md: cache/exe-tables/ini.json);
# used when no ini sets it
BUILTIN_ARCHIVES = ('Skyrim - Misc.bsa, Skyrim - Shaders.bsa, Skyrim - Textures.bsa, Skyrim - Meshes.bsa, '
                    'Skyrim - Animations.bsa, Skyrim - Voices.bsa, Skyrim - VoicesExtra.bsa, Skyrim - Interface.bsa, '
                    'Skyrim - Sounds.bsa, MarketplaceTextures.bsa, Skyrim - Patch.bsa')


def job_plugins(paths, skip=None):
    """The plugins a background helper (survey, dungeon learner and provers, land and town learners) opens: all but
    the one being made. They used to open it too, only not learn from it, and kept it open while they ran, so Save
    couldn't replace it ("held open by another program": testers, 30 Nov 2026). Their cache names leave it out too."""
    if not skip:
        return list(paths)
    return [p for p in paths if os.path.basename(p).lower() != skip.lower()]


# What a learner (survey, dungeon, land and town learners) starts from: places. A plugin that adds none of these and
# changes no other file's forms only adds base records nothing in the learnt places points at.
HOLD_MAX = 64 << 20         # (a plugin up to this size is read into memory, not kept open: GameData._open)
HOLD_TOTAL = 512 << 20
PLACED_TAGS = {'WRLD', 'CELL', 'LAND', 'REGN'} | REF_TYPES


def _shapes_places(gd, i):
    """Whether plugin i could change what a learner learns: it changes another file's form, or adds a place or
    something placed (kept per GameData: walked once, stopping at the first such record)."""
    memo = gd.__dict__.setdefault('_shapes_places', {})
    if i not in memo:
        p = gd.plugins[i]
        own = len(p.header['masters'])
        memo[i] = False
        for rec, _path in p.walk():
            if (rec.formid >> 24) < own or rec.tag in PLACED_TAGS:
                memo[i] = True
                break
    return memo[i]


def learnt_from(gd, skip_plugin=None):
    """The plugins a learner's result can depend on, in load order: the game's own files always, any other that
    changes a form or adds places or placed things, and the masters those need (whose base records they place).
    A data master that only adds models and textures for a mod (a tester's BlackMarsh_Data.esm, 6 Dec 2026) is left
    out, so rebuilding it doesn't make Skyrim's own land, interiors and towns be learnt again."""
    skip = (skip_plugin or '').lower()
    official = {n.lower() for n in OFFICIAL}
    try:
        official |= {n.lower() for n in official_plugins(gd.data_dir)}
    except OSError:
        pass
    want = set()
    for i, name in enumerate(gd.names):
        if name != skip and (name in official or _shapes_places(gd, i)):
            want.add(name)
    stack = list(want)
    while stack:                        # (the masters of what's kept: the base records it places live there)
        i = gd.names.index(stack.pop())
        for m in gd.plugins[i].header['masters']:
            m = m.lower()
            if m != skip and m in gd.names and m not in want:
                want.add(m)
                stack.append(m)
    return [i for i, n in enumerate(gd.names) if n in want]


def learn_cache_name(gd, prefix, version, skip_plugin=None):
    """'<prefix>-<hash>.json' for a learner's cache: the plugins it can learn from (learnt_from) with their sizes and
    times, and its version. With every loaded plugin counting, the hash is the one every learner used before (all
    the plugins but the active one), so what was learnt then is still found."""
    import hashlib
    h = hashlib.sha1()
    for i in learnt_from(gd, skip_plugin):
        name = gd.names[i]
        try:
            st = os.stat(gd.plugins[i].path)
            h.update(('%s|%d|%d;' % (name, st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.encode('utf-8'))
    h.update(b'v%d' % version)
    return '%s-%s.json' % (prefix, h.hexdigest()[:16])


def seq_name(plugin):
    """A plugin's SEQ file name as the game and the CK look for it: the name cut at its FIRST dot ('My.Mod.esp' ->
    'My.seq'), not its last (docs/exe-research.md)."""
    return os.path.basename(plugin).split('.', 1)[0] + '.seq'


def _ini_folder(data_dir):
    if os.environ.get('SKYFORGE_INI_FOLDER'):
        return os.environ['SKYFORGE_INI_FOLDER']
    return hostos.my_games(data_dir)


def _ini_archive_lists(path):
    """{key lower: value} of an ini's [Archive] sResourceArchiveList / List2, or {} (no file, no such keys)."""
    got, sect = {}, ''
    try:
        with open(path, encoding='latin-1') as f:
            for ln in f:
                st = ln.strip()
                if st.startswith('['):
                    sect = st.strip('[]').strip().lower()
                elif sect == 'archive' and '=' in st and not st.startswith(';'):
                    k, v = st.split('=', 1)
                    if k.strip().lower() in ('sresourcearchivelist', 'sresourcearchivelist2'):
                        got[k.strip().lower()] = v.strip()
    except OSError:
        pass
    return got


def archive_names(data_dir, plugins):
    """The archives the game opens, in its order (SkyrimSE.exe 1.7.104, docs/exe-research.md): sResourceArchiveList
    then sResourceArchiveList2 (Skyrim.ini, SkyrimCustom.ini winning; else the game folder's Skyrim_default.ini,
    which the game copies when there's no Skyrim.ini; else its built-in list), Update.bsa, then for each plugin in
    load order '<plugin>.bsa' and '<plugin> - Textures.bsa', each once."""
    folder = _ini_folder(data_dir)
    lists = {}
    if folder and os.path.isfile(os.path.join(folder, 'Skyrim.ini')):
        for name in ('Skyrim.ini', 'SkyrimCustom.ini'):
            lists.update(_ini_archive_lists(os.path.join(folder, name)))
    else:
        lists.update(_ini_archive_lists(os.path.join(os.path.dirname(data_dir.rstrip('\\/')), 'Skyrim_default.ini')))
    first = lists.get('sresourcearchivelist', BUILTIN_ARCHIVES)
    second = lists.get('sresourcearchivelist2', '')
    names = [a.strip() for a in (first + ',' + second).split(',') if a.strip()] + ['Update.bsa']
    for n in plugins:
        stem = os.path.splitext(n)[0]
        names += [stem + '.bsa', stem + ' - Textures.bsa']
    seen, out = set(), []
    for a in names:
        if a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out


class GameData:
    """Plugins in load order with every form indexed by its load-order form ID (last plugin wins).

    A global form ID here is (plugin index << 24) | object ID, whatever kind of plugin: the game itself packs light
    plugins into FE xxx, but Skyforge only needs each form told apart, and keys ('Skyrim.esm:01A26F') are what lasts."""

    def __init__(self, data_dir=None, plugins=None, progress=None):
        self.data_dir = data_dir or find_data_dir()
        if not self.data_dir:
            raise FileNotFoundError('Skyrim Special Edition Data folder not found (set SKYFORGE_DATA)')
        names = plugins or official_plugins(self.data_dir)
        self._lang = None       # (the game's language: `lang`, checked against its strings when first asked)
        self._said = strings.language(hostos.my_games(self.data_dir), None) or \
            strings.steam_language(self.data_dir) or 'english'
        tes4.set_language(self._said)       # (plugins' own text read and written in its code page)
        self._strings = {}      # plugin index -> strings.Strings, for localized plugins
        self.plugins = self._open(names)
        # (by file name: a plugin loaded from elsewhere, like an opened mod's copy, is still known by its name)
        self.names = [os.path.basename(n).lower() for n in names]
        self.forms = {}         # global form ID -> (plugin index, Record)
        self.cell_refs = {}     # global CELL form ID -> {global ref form ID: (plugin index, Record)}
        self.ref_cell = {}      # global ref form ID -> global CELL form ID
        self.versions = {}      # global form ID -> [(plugin index, Record)] when more than one file has it, in order
        self.info_topic = {}    # global INFO form ID -> its DIAL
        self.topic_infos = {}   # global DIAL form ID -> {INFO: True} in the order the files give them
        self.interiors = set()
        self.ext_cells = {}         # global exterior CELL form ID -> its WRLD
        self.world_persistent = {}  # WRLD -> its persistent CELL
        self.land = {}              # CELL -> (plugin index, LAND Record)
        self._grids = {}            # WRLD -> {(x, y): CELL}, filled when asked
        self._persist_grid = {}     # WRLD -> {(x, y): [ref form ID]}, its persistent refs by where they stand
        # (progress(done, total, what): bytes read so far of all of them, for the page's bar; a tester, 5 Dec 2026:
        # "user can't say for sure if the program is loading or already done")
        sizes = [os.path.getsize(p.path) if os.path.isfile(p.path) else 0 for p in self.plugins]
        total, done = sum(sizes) or 1, 0
        for i, p in enumerate(self.plugins):
            tick = None
            if progress:
                what = 'Reading %s (%d of %d)' % (os.path.basename(p.path), i + 1, len(self.plugins))
                progress(done, total, what)
                tick = lambda off, d=done, w=what: progress(d + off, total, w)
            self._index(i, p, tick)
            done += sizes[i]
        if progress:
            progress(total, total, 'Read %d files' % len(self.plugins))
        self._archives = None
        self.overlay = None         # the open mod's own files, looked for first (library.Overlay)
        self.view = None            # an MO2 loadout: loose files and archives come through it (loadout.py)

    def _open(self, names):
        """The plugins opened: the game's own mapped, as always (never written by anything, and big); any other read
        whole into memory and let go, up to HOLD_MAX a file and HOLD_TOTAL in all, so a tool rebuilding a mod's file
        (a data master, a patch) can while Skyforge runs. Bigger ones stay mapped; changed_on_disk() tells of either."""
        official = {n.lower() for n in self._official()}
        out, held = [], 0
        for n in names:
            path = n if os.path.isabs(n) else os.path.join(self.data_dir, n)
            hold = False
            if os.path.basename(n).lower() not in official:
                try:
                    size = os.path.getsize(path)
                except OSError:
                    size = None         # (opened through MO2's virtual Data: mapped as before)
                hold = size is not None and size <= HOLD_MAX and held + size <= HOLD_TOTAL
                held += size if hold else 0
            out.append(tes4.PluginFile(path, held=hold))
        return out

    def _official(self):
        """The game's own plugins: its masters and the Creation Club's (Skyrim.ccc)."""
        got = list(OFFICIAL)
        try:
            got += official_plugins(self.data_dir)
        except OSError:
            pass
        return got

    def changed_on_disk(self, but=None):
        """The loaded plugins whose files changed on disk since they were read (rebuilt by another tool), but the one
        named (the active file, which Save writes): file names as spelt on disk."""
        but = (but or '').lower()
        return [os.path.basename(p.path) for n, p in zip(self.names, self.plugins)
                if n != but and not p.mm.closed and p.changed_on_disk()]

    def to_global(self, i, formid):
        """A form ID as plugin i wrote it, re-based on the load order (its high byte names the owning file)."""
        return self._table(i)[formid >> 24] | (formid & 0xFFFFFF)

    def _table(self, i):
        """Plugin i's high byte -> its file's place in the load order (<< 24), made once: a master not loaded, or a
        byte past the masters, is the plugin itself (as tes4.PluginFile.owner says). 3.3 million conversions on a
        load: worked out name by name each time they were over half of it (28 Nov 2026)."""
        tabs = self.__dict__.setdefault('_tables', {})
        t = tabs.get(i)
        if t is None:
            masters = self.plugins[i].header['masters']
            at = {n: k for k, n in enumerate(self.names)}
            t = [at.get(masters[b].lower(), i) << 24 if b < len(masters) else i << 24 for b in range(256)]
            tabs[i] = t
        return t

    def key(self, fid):
        """A form's lasting name, 'Skyrim.esm:01A26F': stays right whatever the load order becomes."""
        return '%s:%06X' % (self.plugins[fid >> 24].path.replace('\\', '/').rsplit('/', 1)[-1], fid & 0xFFFFFF)

    def from_key(self, key):
        name, low = key.rsplit(':', 1)
        try:
            i = self.names.index(name.lower())
        except ValueError:
            # (a key of a plugin that isn't loaded now (the page still showing a place from before File › Data): said
            # in words, as a KeyError like any form not found, instead of "'x.esp' is not in list")
            raise NotLoaded('%s (%s isn\'t loaded)' % (key, name)) from None
        return (i << 24) | int(low, 16)

    def source(self, fid):
        """(plugin index, Record) of the winning record for a form, as the game would load it."""
        return self.forms[fid]

    def _index(self, i, p, tick=None):
        tab = self._table(i)
        g = lambda fid: tab[fid >> 24] | (fid & 0xFFFFFF)
        forms, versions, cell_refs, ref_cell = self.forms, self.versions, self.cell_refs, self.ref_cell
        ref_groups = (tes4.G_CELL_PERSISTENT, tes4.G_CELL_TEMPORARY, tes4.G_CELL_VWD)
        n = 0
        for rec, path in p.walk():
            n += 1
            if tick is not None and not n & 0x7FFF:     # (how far into the file, every 32,768 records: the bar moves)
                tick(rec.offset)
            f = rec.formid
            fid = tab[f >> 24] | (f & 0xFFFFFF)
            entry = (i, rec)
            had = forms.get(fid)
            if had is not None:             # (another file's version: every version kept, for the Versions card)
                versions.setdefault(fid, [had]).append(entry)
            forms[fid] = entry
            tag = rec.tag
            if tag in REF_TYPES:
                # (three in four records are placed references, and one sits straight in its cell's group: the last
                # on its path; looked for further up only if a file nests it oddly)
                gtype, label, _off = path[-1] if path else (None, 0, 0)
                if gtype not in ref_groups:
                    label = next((lab for gt, lab, _o in reversed(path) if gt in ref_groups), None)
                    if label is None:
                        continue
                c = tab[label >> 24] | (label & 0xFFFFFF)
                refs = cell_refs.get(c)
                if refs is None:
                    refs = cell_refs[c] = {}
                refs[fid] = entry
                ref_cell[fid] = c
            elif tag == 'CELL':
                if path and path[0][1] == 0x4C4C4543 and len(path) >= 2 and path[1][0] == tes4.G_INT_BLOCK:
                    self.interiors.add(fid)                   # top group 'CELL' (label as int) holds interiors
                else:
                    world = next((lab for gt, lab, _o in path if gt == tes4.G_WORLD_CHILDREN), None)
                    if world is not None:
                        # a grid cell sits in an exterior block; the one straight in the world's group is its
                        # persistent cell, holding everything the world keeps loaded
                        if any(gt == tes4.G_EXT_BLOCK for gt, _l, _o in path):
                            self.ext_cells[fid] = g(world)
                        else:
                            self.world_persistent[g(world)] = fid
            elif tag == 'INFO':
                topic = next((lab for gt, lab, _o in reversed(path) if gt == tes4.G_TOPIC_CHILDREN), None)
                if topic is not None:
                    t = g(topic)
                    self.info_topic[fid] = t
                    self.topic_infos.setdefault(t, {})[fid] = True
            elif tag == 'LAND':
                cell = next((lab for gt, lab, _o in reversed(path) if gt in (tes4.G_CELL_TEMPORARY, tes4.G_CELL_CHILDREN)), None)
                if cell is not None:
                    self.land[g(cell)] = entry

    def fields(self, fid):
        i, rec = self.forms[fid]
        return self.plugins[i].fields(rec)

    def ref_fields(self, entry):
        i, rec = entry
        return i, self.plugins[i].fields(rec)

    def edid(self, fid):
        e = self.fields(fid).get('EDID')
        return tes4.zstr(e) if e else ''

    def describe(self, fid):
        """(type, editor ID, display name, model path or '') for a base form."""
        i, rec = self.forms[fid]
        f = self.plugins[i].fields(rec)
        # (apparel lying in the world uses its ground model, MOD2; MODL is the one worn)
        m = f.get('MOD2') or f.get('MODL', b'') if rec.tag == 'ARMO' else f.get('MODL', b'')
        return (rec.tag, tes4.zstr(f.get('EDID', b'')), self.text(i, rec.tag, 'FULL', f.get('FULL', b''), fid),
                tes4.zstr(m) if rec.tag in MODEL_TYPES else '')

    def strings_of(self, i):
        if i not in self._strings:
            self._strings[i] = strings.Strings(self.names[i], strings.beside(self.plugins[i].path, self.read_file), self.lang)
        return self._strings[i]

    def text(self, i, record_type, field, raw, fid=None):
        """A text field as the game shows it: from plugin i's Strings files when that plugin is localized (the field
        then holds a 4-byte ID), else the text itself. An override that kept its master's ID without carrying the
        text (Creation Club plugins overriding Skyrim's cells do) reads it from the file that made the form."""
        if not raw:
            return ''
        if self.plugins[i].localized and len(raw) == 4:
            sid, kind = struct.unpack('<I', raw)[0], strings.table_for(record_type, field)
            got = self.strings_of(i).get(sid, kind)
            if got is None and fid is not None and (fid >> 24) != i and self.plugins[fid >> 24].localized:
                got = self.strings_of(fid >> 24).get(sid, kind, strict=True)
            return got if got is not None else ''
        return tes4.zstr(raw)

    def name(self, fid):
        """A form's display name (FULL), '' if it has none."""
        i, rec = self.forms[fid]
        return self.text(i, rec.tag, 'FULL', self.plugins[i].fields(rec).get('FULL', b''), fid)

    def navmeshes(self, cell):
        return [e for e in self.cell_refs.get(cell, {}).values() if e[1].tag == 'NAVM']

    @staticmethod
    def model_path(btype, model):
        """A base form's MODL as a path under Data (Skyrim's trees are meshes like the rest)."""
        return 'meshes\\' + model.lstrip('\\/')

    # --- outside: worldspaces and their grid of cells ---

    CELL_SIZE = 4096

    def worlds(self):
        return sorted(f for f, (i, r) in self.forms.items() if r.tag == 'WRLD')

    def grid(self, world):
        """{(x, y): CELL} for a worldspace's exterior cells."""
        if world not in self._grids:
            out = {}
            for c, w in self.ext_cells.items():
                if w == world:
                    xclc = self.fields(c).get('XCLC')
                    if xclc and len(xclc) >= 8:
                        out[struct.unpack_from('<ii', xclc)] = c
            self._grids[world] = out
        return self._grids[world]

    def cell_grid(self, cell):
        xclc = self.fields(cell).get('XCLC')
        return struct.unpack_from('<ii', xclc) if xclc and len(xclc) >= 8 else None

    def parent_world(self, world, flag):
        """The world this one takes something from (flag: 1 land, 2 LOD, 4 map, 8 water...), or None."""
        f = self.fields(world)
        if 'WNAM' not in f:
            return None
        use = struct.unpack_from('<H', f['PNAM'])[0] if 'PNAM' in f and len(f['PNAM']) >= 2 else 0
        i = self.forms[world][0]
        return self.to_global(i, struct.unpack_from('<I', f['WNAM'])[0]) if use & flag else None

    def land_at(self, world, x, y):
        """(plugin index, LAND Record) for a grid square, from the world's parent when it borrows its land."""
        c = self.grid(world).get((x, y))
        if c is not None and c in self.land:
            return self.land[c]
        parent = self.parent_world(world, 1)
        return self.land_at(parent, x, y) if parent is not None and parent != world else None

    def land_cell(self, world, x, y):
        """The cell whose LAND a grid square shows: its own, or its parent world's when it borrows the land (Whiterun's
        and the other walled cities' worlds draw Tamriel's ground)."""
        c = self.grid(world).get((x, y))
        if c is not None and c in self.land:
            return c
        parent = self.parent_world(world, 1)
        return self.land_cell(parent, x, y) if parent is not None and parent != world else None

    def persistent_in(self, world, x, y):
        """The refs a world keeps always loaded that stand in grid square (x, y)."""
        if world not in self._persist_grid:
            out = {}
            pc = self.world_persistent.get(world)
            for rfid, entry in self.cell_refs.get(pc, {}).items():
                i, f = self.ref_fields(entry)
                if 'DATA' in f and len(f['DATA']) >= 12:
                    px, py = struct.unpack_from('<2f', f['DATA'])
                    out.setdefault((int(px // self.CELL_SIZE), int(py // self.CELL_SIZE)), []).append(rfid)
            self._persist_grid[world] = out
        return self._persist_grid[world].get((x, y), [])

    def refs(self, cell):
        """Every placed thing in a cell (navmeshes apart): dicts with the ref, its base form, position, rotation (radians) and scale.
        An exterior cell includes the world's always-loaded things standing in it."""
        out = []
        entries = dict(self.cell_refs.get(cell, {}))
        if cell in self.ext_cells:
            xy = self.cell_grid(cell)
            pc = self.world_persistent.get(self.ext_cells[cell])
            for rfid in self.persistent_in(self.ext_cells[cell], *xy) if xy else ():
                entries[rfid] = self.cell_refs[pc][rfid]
        for rfid, entry in sorted(entries.items()):
            i, f = self.ref_fields(entry)
            if entry[1].flags & tes4.DELETED or entry[1].tag == 'NAVM':
                continue
            base = self.to_global(i, struct.unpack_from('<I', f['NAME'])[0]) if 'NAME' in f else None
            pos = rot = None
            if 'DATA' in f and len(f['DATA']) >= 24:
                v = struct.unpack_from('<6f', f['DATA'])
                pos, rot = v[:3], v[3:]
            scale = struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0
            es = f.get('XESP')
            out.append({'ref': rfid, 'type': entry[1].tag, 'base': base, 'pos': pos, 'rot': rot, 'scale': scale,
                        'persistent': bool(entry[1].flags & tes4.PERSISTENT), 'leads': 'XTEL' in f,
                        'plugin': i,            # (the plugin whose record wins: the active file's own are "mine")
                        # (its enable parent and whether it's the opposite of it: for the Render Window's
                        # Select / Hide enable children, as the CK's Ctrl+1 / Shift+1)
                        'parent': (self.to_global(i, struct.unpack_from('<I', es)[0]), bool(es[4] & 1))
                        if es and len(es) >= 5 else None})
        return out

    # --- archives and loose files ---

    @property
    def lang(self):
        """The game's language as its Strings files name it: the ini's sLanguage, else the language picked in Steam
        (appmanifest_489830.acf; before, a German game whose Skyrim.ini wasn't found had every name empty), else
        English; and only one the game has strings for (else English, else the one it has)."""
        if self._lang is None:
            said = self._said
            have = self._string_languages()
            self._lang = said if said in have or not have else ('english' if 'english' in have else sorted(have)[0])
            tes4.set_language(self._lang)
        return self._lang

    @lang.setter
    def lang(self, v):
        self._lang = v

    def _string_languages(self):
        """The languages Skyrim.esm's strings are there in (loose in Data\\Strings or in the archives)."""
        got = set()
        pat = re.compile(r'^strings\\skyrim_([a-z]+)\.strings$')
        try:
            for n in os.listdir(os.path.join(self.data_dir, 'Strings')):
                m = pat.match('strings\\' + n.lower())
                if m:
                    got.add(m.group(1))
        except OSError:
            pass
        for a in self.archives():
            for f in a.files:
                if f.startswith('strings\\skyrim_'):
                    m = pat.match(f)
                    if m:
                        got.add(m.group(1))
        return got

    def archives(self):
        """BSAs in the order the game searches them: later ones win, like plugins."""
        got = self._archives
        if got is not None:
            return got
        # (the server's threads all ask at once as a place opens: none may see a list that's only part made, or a file in
        # an archive not reached yet reads as missing)
        with _ARCHIVES_LOCK:
            if self._archives is not None:
                return self._archives
            # (as SkyrimSE.exe opens them (docs/exe-research.md): the ini's sResourceArchiveList and List2, Update.bsa,
            # then each plugin's '<plugin>.bsa' and '<plugin> - Textures.bsa', no other name: '<plugin> - Meshes.bsa'
            # isn't loaded by the game unless an ini names it, so it isn't here either)
            names = archive_names(self.data_dir, self.names)
            # (the game's own stay mapped, as its plugins; a mod's is let go between reads, so a tool can rebuild it)
            own = {a.lower() for a in archive_names(self.data_dir, self._official())}
            if self.view:
                found = []
                for a in names:
                    found += self.view.archives_like(glob.escape(a))
                made = []
                for p in dict.fromkeys(found):
                    try:                    # (one mod's broken archive mustn't stop the rest of a loadout loading)
                        made.append(bsa.Archive(p, let_go=os.path.basename(p).lower() not in own))
                    except (OSError, ValueError, struct.error) as e:
                        print('archive left out: %s: %s' % (p, e), flush=True)
            else:
                found = []
                for a in names:
                    p = hostos.ci_path(self.data_dir, a) if not hostos.windows() else os.path.join(self.data_dir, a)
                    if p and os.path.isfile(p):
                        found.append(p)
                made = [bsa.Archive(p, let_go=os.path.basename(p).lower() not in own) for p in dict.fromkeys(found)]
            self._archives = made
        return made

    def loose_path(self, rel):
        """The loose file the game would use for a path under Data, or None."""
        if self.view:
            return self.view.path(rel)
        if not hostos.windows():            # (rel is 'meshes\\x.nif', lower case: Linux tells case apart)
            p = hostos.ci_path(self.data_dir, rel)
            return p if p and os.path.isfile(p) else None
        p = os.path.join(self.data_dir, rel)
        return p if os.path.isfile(p) else None

    def find_file(self, rel):
        """Where a game file comes from: 'loose', an archive's file name, or None."""
        rel = bsa.norm(rel)
        if self.overlay and self.overlay.path(rel):
            return 'your mod'
        if self.loose_path(rel):
            return 'loose'
        for a in reversed(self.archives()):
            if rel in a.files:
                return os.path.basename(a.path)
        return None

    def mesh_list(self):
        """Every .nif in the meshes folder the game can load (archives and loose files), relative to that folder as
        records name them, sorted. Built once."""
        if getattr(self, '_mesh_list', None) is None:
            found = set()
            for a in self.archives():
                found.update(f[7:] for f in a.files if f.startswith('meshes\\') and f.endswith('.nif'))
            if self.view:
                found.update(rel[7:] for rel, _p in self.view.under('meshes') if rel.endswith('.nif'))
            root = hostos.ci_join(self.data_dir, 'meshes')
            for d, _dirs, files in os.walk(root) if not self.view else ():
                for f in files:
                    if f.lower().endswith('.nif'):
                        found.add(bsa.norm(os.path.relpath(os.path.join(d, f), root)))
            self._mesh_list = sorted(found)
        return sorted(self._mesh_list + self.overlay.meshes()) if self.overlay else self._mesh_list

    def read_file(self, rel):
        rel = bsa.norm(rel)
        p = (self.overlay.path(rel) if self.overlay else None) or self.loose_path(rel)
        if p and os.path.isfile(p):
            with open(p, 'rb') as f:
                return f.read()
        for a in reversed(self.archives()):
            if rel in a.files:
                return a.read(rel)
        raise FileNotFoundError(rel)

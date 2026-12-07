"""Extra data folders, as OpenMW's data= lines: folders the owner lists in File › Data, laid over Skyrim's Data folder in
order, each read as if it were part of Data (plugins at its top, loose files, archives, strings), a later one winning.
Built on mo2.Layers, the machinery an MO2 profile is read through, so GameData.view, Save and scripts treat both alike.
A way to keep mods apart in folders of their own; Data stays the default place for new work.

Which plugins are on, and their order, come from the game's own plugins.txt (as for Data alone), and File › Load order
edits it, folder plugins included. Save writes a plugin into the folder it came from; a new plugin into Data, or into
the folder marked "new plugins" (for whoever wants Data left as it is), with its SEQ, voices, meshes and scripts
beside it.

Skyrim itself sees only Data. Play here lays the folders into it for that one game (lay(): a junction for each
folder Data hasn't got, hard links for single files, so nothing is copied on the same drive: 18,000 files in about a
second; a file in Data a folder covers is set aside, not overwritten) and takes them away when the
game closes (take_back(), from play-restore.json, so a Skyforge closed meanwhile tidies up at its next start). Nothing
watches the folders or runs while the game plays: they're read once per File › Data load, and once more per Play here.

Only folders the owner types in File › Data are ever read."""
import home
import os
import shutil
import time

import hostos
import mo2

# what a game's Data folder has at its top, besides plugins and archives (any one of these makes a folder look like Data)
DATA_DIRS = {'meshes', 'textures', 'scripts', 'sound', 'music', 'interface', 'strings', 'seq', 'source', 'skse',
             'lodsettings', 'grass', 'materials', 'shadersfx', 'video', 'facegen', 'dialogueviews', 'terrain',
             'trees', 'vis', 'lsdata', 'calientetools', 'nemesis_engine', 'platform', 'netscriptframework'}
TOP_FILES = ('.esp', '.esm', '.esl', '.bsa')
TITLE = 'Data and extra folders'


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def labels(folders):
    """A short name for each folder: its own name, or its last two parts when that's 'Data' or another has it too."""
    base = [os.path.basename(f.rstrip('\\/')) or f for f in folders]
    out = []
    for f, b in zip(folders, base):
        if b.lower() == 'data' or sum(1 for x in base if x.lower() == b.lower()) > 1:
            parts = os.path.normpath(f).split(os.sep)
            b = os.sep.join(parts[-2:]) if len(parts) >= 2 else f
        out.append(b)
    return out


class Folders(mo2.Layers):
    """Skyrim's Data folder, then the listed folders, lowest priority first. write: the folder a new plugin goes into
    (Data itself, one of the folders; None: Data)."""
    kind = 'folders'
    title = TITLE

    def __init__(self, data_dir, folders, write=None, plugin_list=()):
        self.data_dir = os.path.normpath(data_dir) if data_dir else ''
        self.folders = [os.path.normpath(f) for f in folders]
        self.names = labels(self.folders)
        known = {_key(f) for f in self.folders} | ({_key(self.data_dir)} if self.data_dir else set())
        self.write = os.path.normpath(write) if write and _key(write) in known else None
        self.plugin_list = list(plugin_list)

    def layers(self):
        out = [('Data folder', self.data_dir)] if self.data_dir else []
        return out + [(n, f) for n, f in zip(self.names, self.folders) if os.path.isdir(f)]

    def label(self, folder):
        k = _key(folder)
        if self.data_dir and k == _key(self.data_dir):
            return 'Data folder'
        for n, f in zip(self.names, self.folders):
            if _key(f) == k:
                return n
        return folder

    def listed(self):
        """[(name, on)]: the always-loaded ones, then the game's plugins.txt order, then the rest (off)."""
        return self._listed([n for n, _o in self.plugin_list], {n.lower(): o for n, o in self.plugin_list})

    def new_home(self):
        """The folder a new plugin is saved into: the one marked, else Data. ValueError when the marked one's gone."""
        if not self.write:
            return self.data_dir
        if not os.path.isdir(self.write):
            raise ValueError('The folder for new plugins, %s, isn\'t there any more.' % self.write)
        return self.write

    def spec(self):
        return {'data': self.data_dir, 'folders': self.folders, 'write': self.write, 'plugins': self.plugin_list}

    def summary(self):
        n = {}
        for rel, hit in self.index().items():
            if '\\' not in rel and rel.endswith(mo2.PLUGIN_EXT):
                n[hit[1]] = n.get(hit[1], 0) + 1
        rows = [{'path': f, 'label': lb, 'missing': not os.path.isdir(f), 'plugins': n.get(lb, 0)}
                for f, lb in zip(self.folders, self.names)]
        return {'title': self.title, 'data': self.data_dir, 'folders': rows, 'write': self.write,
                'write_label': self.label(self.write) if self.write else 'Data folder',
                'plugins_on': sum(1 for _n, o in self.listed() if o), 'plugins': len(self.plugin_files())}


def reopen(spec):
    """A Layers again from spec() (in a job's own process): an MO2 profile [folder, profile], or extra folders."""
    if isinstance(spec, dict):
        return Folders(spec.get('data'), spec.get('folders') or [], spec.get('write'), spec.get('plugins') or [])
    return mo2.open_loadout(*spec)


# ---------- is a folder laid out as Data? ----------

def _top(path, limit=400):
    try:
        with os.scandir(path) as it:
            out = []
            for e in it:
                out.append(e)
                if len(out) >= limit:
                    break
            return out
    except OSError:
        return None


def looks_like_data(path):
    """'data' (plugins, archives or Data's own folders at its top), 'empty' (nothing in it: fine for new plugins), or
    '' (something else: a download's own folder, a mod manager's folder…)."""
    top = _top(path)
    if top is None:
        return ''
    if not top:
        return 'empty'
    for e in top:
        low = e.name.lower()
        if (e.is_file() and low.endswith(TOP_FILES)) or (e.is_dir() and low in DATA_DIRS):
            return 'data'
    return ''


def inner_data(path, depth=2):
    """Folders inside path (up to depth down) that look like Data, nearest first (a download's 'Data' or the mod's
    own folder inside it)."""
    found, level = [], [path]
    for _ in range(depth):
        nxt = []
        for d in level:
            for e in sorted(_top(d) or [], key=lambda e: e.name.lower()):
                if e.is_dir():
                    if looks_like_data(e.path) == 'data':
                        found.append(e.path)
                    else:
                        nxt.append(e.path)
        if found:
            return found
        level = nxt[:50]
    return found


def check(path, data_dir, others=()):
    """Whether a folder can be added: {'ok', 'path' (cleaned), 'why', 'inside' (a folder in it laid out as Data, to
    offer instead), 'empty'}. others: the folders listed already."""
    p = (path or '').strip().strip('"').strip()
    out = {'ok': False, 'path': p, 'why': '', 'inside': None, 'empty': False}
    if not p:
        out['why'] = 'Type or paste a folder.'
        return out
    p = os.path.normpath(os.path.expanduser(p))
    out['path'] = p
    if not os.path.isabs(p):
        out['why'] = 'Give the whole path, starting with the drive (C:\\…).'
        return out
    if not os.path.isdir(p):
        out['why'] = 'There\'s no folder at %s.' % p
        return out
    k = _key(p)
    if data_dir:
        d = _key(data_dir)
        if k == d:
            out['why'] = 'That\'s Skyrim\'s own Data folder: it\'s always there, under the others.'
            return out
        if k.startswith(d + os.sep):
            out['why'] = 'That folder is inside Skyrim\'s Data folder, so it\'s read as part of Data already.'
            return out
        if d.startswith(k + os.sep):
            out['why'] = 'That folder holds Skyrim\'s Data folder: add a folder laid out as Data instead.'
            return out
    for o in others:
        ok = _key(o)
        if ok == k:
            out['why'] = 'That folder is in the list already.'
            return out
        if k.startswith(ok + os.sep) or ok.startswith(k + os.sep):
            out['why'] = 'That folder is inside %s, or holds it, which is in the list: one of the two is enough.' % o
            return out
    inst = mo2.instance_of(p)
    if inst is not None:
        # (an MO2 folder: each mod a folder of its own, which only MO2's profile puts together; offered as that profile
        # instead of the first mod inside it, a Linux tester, 7 Dec 2026)
        profiles = inst.profiles()
        if not inst.is_skyrim:
            out['why'] = 'That\'s Mod Organizer 2\'s folder for %s, not Skyrim Special Edition.' % (inst.game_name or 'another game')
            return out
        if not profiles:
            out['why'] = 'That\'s Mod Organizer 2\'s folder, but it has no profiles (profiles\\<name>\\modlist.txt).'
            return out
        prof = inst.selected if inst.selected in profiles else profiles[0]
        out['mo2'] = {'folder': inst.folder, 'profile': prof, 'profiles': profiles}
        out['why'] = ('That\'s Mod Organizer 2\'s %s: each mod is a folder of its own, put together by an MO2 profile. '
                      'Load its profile instead: every mod that\'s on, in MO2\'s order.' %
                      ('mods folder' if os.path.normcase(p) == os.path.normcase(inst.mods_dir) else 'folder'))
        return out
    kind = looks_like_data(p)
    if kind:
        out.update(ok=True, empty=kind == 'empty')
        return out
    inner =[f for f in inner_data(p) if not (data_dir and _key(f) == _key(data_dir))]
    out['why'] = ('That folder isn\'t laid out as Data: there are no plugins, archives or folders such as meshes or '
                  'textures at its top.')
    if inner:
        out['inside'] = inner[0]
        out['why'] += ' %s inside it is.' % os.path.relpath(inner[0], p)
    return out


# ---------- Play here: the folders laid into Data for one game, taken away after ----------

# where Skyforge, or Play here's own plugin, writes into Data: never behind a junction (what's written would land in
# the owner's folder, and the play plugin's folders are removed whole after), nor any folder holding one of them
WRITES = ('seq', 'scripts', 'source', 'strings', 'grass', 'lodsettings', 'sound\\voice',
          'meshes\\actors\\character\\facegendata', 'textures\\actors\\character\\facegendata',
          'meshes\\terrain', 'textures\\terrain', 'meshes\\lod', 'textures\\lod')


def _writes_near(d):
    """True when folder d (lower, backslashes) is, holds, or is inside a place Skyforge writes into."""
    return any(d == w or d.startswith(w + '\\') or w.startswith(d + '\\') for w in WRITES)


def lay_plan(lo):
    """What Play here lays into Data: ([(folder under Data, the extra folder's own)] to junction whole, [(file under
    Data, real file)] to link one by one), paths spelt as the folder spells them. A folder is junctioned whole when
    Data has none of that name, every file under it comes from one extra folder (none covered by a later one or
    sharing it with another), and Skyforge never writes there; the rest go file by file. Read afresh: what's on disk."""
    folder = {lb: f for lb, f in lo.layers()}
    data = _key(lo.data_dir) + os.sep
    files = []
    for _rel, (real, layer) in lo.index().items():
        if _key(real).startswith(data) or layer not in folder:
            continue
        files.append((os.path.relpath(real, folder[layer]), real, layer))
    owner = {}                                      # lower folder -> the one layer all its files come from, or ''
    for rel, _real, layer in files:
        d = os.path.dirname(rel).lower()
        while d:
            owner[d] = layer if owner.get(d, layer) == layer else ''
            d = os.path.dirname(d)
    in_data = {}

    def free(d):                                    # (Data has no folder of that name)
        if d not in in_data:
            in_data[d] = not os.path.lexists(hostos.ci_join(lo.data_dir, d))
        return in_data[d]
    junctions, links, taken = {}, [], set()
    for rel, real, layer in files:
        parts = os.path.dirname(rel).split(os.sep) if os.path.dirname(rel) else []
        hit = None
        for i in range(1, len(parts) + 1):
            d_real = os.sep.join(parts[:i])
            d = d_real.lower()
            if d in taken:
                hit = d
                break
            if owner.get(d) == layer and not _writes_near(d) and free(d):
                junctions[d] = (d_real, os.path.join(folder[layer], d_real))
                taken.add(d)
                hit = d
                break
        if hit is None:
            links.append((rel, real))
    return list(junctions.values()), links


def _junction(target, at):
    """A directory junction at `at` showing `target` (no administrator rights needed); a symlink off Windows."""
    if hostos.windows():
        import _winapi
        _winapi.CreateJunction(target, at)
    else:
        os.symlink(target, at, target_is_directory=True)


def _is_link_dir(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return os.path.islink(path) or bool(getattr(st, 'st_file_attributes', 0) & 0x400)   # (a reparse point)


def lay(lo, note):
    """Lay the extra folders' files into Data: a folder Data hasn't got as one junction to the extra folder's own;
    single files as hard links (copies when the folder's on another drive); a file of Data's own one covers renamed
    aside (name + .mohidden, which Skyforge and MO2 skip), never overwritten. note(record) is called with what to take
    away before anything changes, to keep it on disk. Returns the record: {data, junctions, laid, hidden, dirs,
    copied, when}."""
    data = lo.data_dir
    joins, plan = lay_plan(lo)
    hidden, dirs = [], set()
    for rel, _src in plan:
        dst = hostos.ci_join(data, rel)
        if os.path.lexists(dst):
            if os.path.lexists(dst + mo2.HIDDEN):
                raise ValueError('Data has %s and %s both: one was set aside earlier and never put back. Look at '
                                 'them, keep the right one, then Play here again.' % (rel, rel + mo2.HIDDEN))
            hidden.append(rel)
    for d in [os.path.dirname(r) for r, _s in plan + joins]:
        while d and not os.path.isdir(hostos.ci_join(data, d)) and d not in dirs:
            dirs.add(d)
            d = os.path.dirname(d)
    record = {'data': data, 'junctions': [r for r, _s in joins], 'laid': [r for r, _s in plan], 'hidden': hidden,
              'dirs': sorted(dirs, key=len), 'copied': 0, 'when': time.time()}
    note(record)
    for rel in hidden:
        dst = hostos.ci_join(data, rel)
        home.replace(dst, dst + mo2.HIDDEN)
    for d in record['dirs']:
        os.makedirs(hostos.ci_join(data, d), exist_ok=True)
    for rel, src in joins:
        _junction(src, hostos.ci_join(data, rel))
    for rel, src in plan:
        dst = hostos.ci_join(data, rel)
        try:
            os.link(src, dst)
        except FileNotFoundError:
            continue                        # (gone from the folder since it was read)
        except OSError:
            shutil.copy2(src, dst)          # (another drive: hard links stay on one)
            record['copied'] += 1
    return record


def take_back(record):
    """Undo lay(): the junctions removed (the link only: never what it shows), the laid files removed (Data's own
    never: one whose setting aside didn't happen is left), what was set aside put back, the folders it made removed
    when empty. Safe to call twice."""
    data = record['data']
    for rel in record.get('junctions', []):
        at = hostos.ci_join(data, rel)
        if _is_link_dir(at):
            try:
                os.rmdir(at) if hostos.windows() else os.remove(at)
            except OSError:
                pass
    hidden = set(record.get('hidden', []))
    for rel in record.get('laid', []):
        dst = hostos.ci_join(data, rel)
        if rel in hidden and not os.path.lexists(dst + mo2.HIDDEN):
            continue                        # (still Data's own: it was never set aside)
        try:
            os.remove(dst)
        except OSError:
            pass
    for rel in hidden:
        dst = hostos.ci_join(data, rel)
        if os.path.lexists(dst + mo2.HIDDEN) and not os.path.lexists(dst):
            home.replace(dst + mo2.HIDDEN, dst)
    for d in sorted(record.get('dirs', []), key=len, reverse=True):
        try:
            os.rmdir(hostos.ci_join(data, d))
        except OSError:
            pass

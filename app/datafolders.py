"""Extra data folders, as OpenMW's data= lines: folders the owner lists in File › Data, laid over Skyrim's Data folder in
order, each read as if it were part of Data (plugins at its top, loose files, archives, strings), a later one winning.
Built on mo2.Layers, the machinery an MO2 profile is read through, so GameData.view, Save and scripts treat both alike.

Which plugins are on, and their order, come from the game's own plugins.txt (as for Data alone); a plugin it doesn't
mention is off. Save writes a plugin into the folder it came from; a new plugin into the folder marked "new plugins
here" (never Data unless that is the one marked), with its SEQ, voices, meshes and scripts beside it.

Skyrim itself sees none of these folders: only a mod manager's virtual folder could show them to it. So Play here and
File › Load order are refused in this mode, and compiled scripts go into the plugin's folder, where the game finds them
only through a mod manager (or once the folder's contents are installed into Data).

Only folders the owner types in File › Data are ever read."""
import os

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
    (Data itself, one of the folders, or None: then a new plugin can't be saved until one is marked)."""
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
        """The folder a new plugin is saved into, or ValueError saying how to choose one."""
        if not self.write:
            raise ValueError('No folder is marked for new plugins: in File › Data › Folders…, mark the one a new '
                             'plugin should go into.')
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
                'write_label': self.label(self.write) if self.write else None,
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
    kind = looks_like_data(p)
    if kind:
        out.update(ok=True, empty=kind == 'empty')
        return out
    inner = [f for f in inner_data(p) if not (data_dir and _key(f) == _key(data_dir))]
    out['why'] = ('That folder isn\'t laid out as Data: there are no plugins, archives or folders such as meshes or '
                  'textures at its top.')
    if inner:
        out['inside'] = inner[0]
        out['why'] += ' %s inside it is.' % os.path.relpath(inner[0], p)
    return out

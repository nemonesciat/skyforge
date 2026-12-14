"""Papyrus scripts the way the Creation Kit keeps them: sources in Data\\Source\\Scripts (the game's own come zipped in
Data\\Scripts.zip and are unpacked only when the owner says so, as the CK asks), SKSE's in Data\\Scripts\\Source,
compiled .pex in Data\\Scripts. Compiling runs the CK's own compiler as the CK does:

    "Papyrus Compiler\\PapyrusCompiler.exe" <name>.psc -f="TESV_Papyrus_Flags.flg" -i="<imports>" -o="<out>"

from the game folder, with no window. It compiles into a folder of its own first; a .pex that's already in
Data\\Scripts is copied to backups\\scripts before the new one takes its place, and so is a source Skyforge saves
over. Nothing of the game's own (Scripts.zip, the BSAs) is ever written.

Through Mod Organizer 2 (PLACE, set by the server) a plugin's sources and .pex go into its mod folder instead, and
sources are read and imported across the profile's mods by priority, as MO2 shows them to the game."""
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

import gamedata
import home
import hostos

NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]{0,127}$')
ZIP_DIR = 'Source/Scripts/'
ERROR = re.compile(r'^(.*?)\((\d+),(\d+)\):\s*(.*)$')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class ScriptError(ValueError):
    """Something about a script the owner should be told plainly."""


# Through Mod Organizer 2 the server sets PLACE: a callable giving where Skyforge writes the active plugin's scripts and
# the folders read under it, or None for Skyrim's Data folder alone. {'data': Data, 'root': the folder written into
# (the plugin's mod folder, a new plugin's mods\\<stem>, MO2's overwrite when there's no plugin yet, or Data),
# 'layers': [(name, folder)] highest priority first (MO2's order: overwrite, the mods that are on, Data), 'label',
# 'make': a callable that makes root (a new mod folder, with its meta.ini) before anything is written, or None}.
PLACE = None

# Script sources packed in the load order's archives (a mod's .psc in its BSA, under Source\Scripts or Scripts\Source):
# the server sets ARCHIVED to a callable giving {name lower: (archive, path in it)}, the last archive in load order
# winning. Read after the loose folders and before the game's zip; extracted once into the cache for compiling (a
# tester, 8 Dec 2026: Rigmor's dialogue sources sit in its BSA and Skyforge said there were none).
ARCHIVED = None


def _archived():
    try:
        return ARCHIVED() if ARCHIVED else {}
    except Exception:
        return {}


def archived_folder():
    """A folder holding every archived script source, written once for this set of archives (by their names, sizes
    and times), for the compiler's imports; None when no archive holds one."""
    arch = _archived()
    if not arch:
        return None
    import hashlib
    sig = hashlib.sha1()
    for k in sorted(arch):
        a, rel = arch[k]
        try:
            st = os.stat(a.path)
            sig.update(('%s|%s|%d|%d;' % (k, rel, st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            sig.update(k.encode('utf-8'))
    d = os.path.join(home.HOME, 'cache', 'archived-sources', sig.hexdigest()[:16])
    done = os.path.join(d, '.complete')         # (written last: a folder without it was cut short, and is written again)
    if not os.path.isfile(done):
        os.makedirs(d, exist_ok=True)
        for k, (a, rel) in arch.items():
            try:
                with open(os.path.join(d, os.path.basename(rel)), 'wb') as f:
                    f.write(a.read(rel))
            except Exception:
                continue
        try:
            with open(done, 'w') as f:
                f.write(str(len(arch)))
        except OSError:
            pass
    return d if os.path.isdir(d) else None


def where(data_dir=None, place=None):
    if place is None and data_dir is None and PLACE:
        place = PLACE()
    d = data_dir or (place or {}).get('data') or gamedata.find_data_dir()
    game = os.path.dirname(d)
    if not hostos.windows():                # (Linux tells case apart: each folder as it's spelt on disk)
        w = {'data': d, 'game': game, 'compiler': hostos.ci_join(game, 'Papyrus Compiler/PapyrusCompiler.exe'),
             'zip': hostos.ci_join(d, 'Scripts.zip'), 'source': hostos.ci_join(d, 'Source/Scripts'),
             'skse': hostos.ci_join(d, 'Scripts/Source'), 'out': hostos.ci_join(d, 'Scripts')}
    else:
        w = {'data': d, 'game': game,
             'compiler': os.path.join(game, 'Papyrus Compiler', 'PapyrusCompiler.exe'),
             'zip': os.path.join(d, 'Scripts.zip'),
             'source': os.path.join(d, 'Source', 'Scripts'),            # (the CK's: where yours go too)
             'skse': os.path.join(d, 'Scripts', 'Source'),              # (SKSE's, the old place)
             'out': os.path.join(d, 'Scripts')}
    w['unpack'] = w['source']               # (the game's own sources go into Data, as the CK unpacks them)
    w['layers'] = [('Data folder', d)]
    w['label'], w['make'] = 'Data', None
    if place:
        root = place['root']
        w['source'] = os.path.join(root, 'Source', 'Scripts')
        w['skse'] = os.path.join(root, 'Scripts', 'Source')
        w['out'] = os.path.join(root, 'Scripts')
        seen, layers = set(), []
        for name, folder in [(place.get('label') or '', root)] + list(place.get('layers') or []):
            k = os.path.normcase(os.path.abspath(folder))
            if k not in seen:
                seen.add(k)
                layers.append((name, folder))
        w['layers'], w['label'], w['make'] = layers, place.get('label') or root, place.get('make')
    return w


def _layer_dirs(w):
    """[(folder, kind, layer name)] where sources are read from, highest priority first: each layer's Source\\Scripts
    then its Scripts\\Source (SKSE's old place); the folder written into is 'own'."""
    out = []
    for i, (name, folder) in enumerate(w['layers']):
        own = i == 0
        out.append((os.path.join(folder, 'Source', 'Scripts'), 'own' if own or len(w['layers']) == 1 else 'mod', name))
        out.append((os.path.join(folder, 'Scripts', 'Source'), 'skse', name))
    return out


def _make(w):
    """The folder written into, made first when it's a new mod folder (refused plainly if it can't be)."""
    if w.get('make'):
        try:
            w['make']()
        except ValueError as e:
            raise ScriptError(str(e))


def _zip_names(w):
    if not os.path.isfile(w['zip']):
        return {}
    with zipfile.ZipFile(w['zip']) as z:
        return {os.path.basename(n)[:-4].lower(): n for n in z.namelist()
                if n.startswith(ZIP_DIR) and n.lower().endswith('.psc') and '/' not in n[len(ZIP_DIR):]}


def status(data_dir=None, place=None):
    w = where(data_dir, place)
    names = _zip_names(w)
    have = os.path.isdir(w['unpack']) and sum(1 for f in os.listdir(w['unpack']) if f.lower().endswith('.psc'))
    flags = any(os.path.isfile(os.path.join(d, 'TESV_Papyrus_Flags.flg')) for d in imports(w))
    return {'compiler': os.path.isfile(w['compiler']) and hostos.can_run_windows(w['data']), 'zip': bool(names), 'in_zip': len(names),
            'unpacked': bool(flags), 'sources': have or 0, 'source_dir': w['source'], 'dest': w['label']}


def unpack(data_dir=None, progress=None):
    """The game's script sources out of Scripts.zip into Data\\Source\\Scripts, as the CK offers to. A file already
    there is left as it is (it may be a mod's or the owner's). Returns {'written', 'kept'}."""
    w = where(data_dir)
    if not os.path.isfile(w['zip']):
        raise ScriptError('Scripts.zip isn\'t in the Data folder: install the Creation Kit first.')
    os.makedirs(w['unpack'], exist_ok=True)
    written = kept = 0
    with zipfile.ZipFile(w['zip']) as z:
        names = [n for n in z.namelist() if n.startswith(ZIP_DIR) and not n.endswith('/') and '/' not in n[len(ZIP_DIR):]]
        for k, n in enumerate(names):
            dst = os.path.join(w['unpack'], os.path.basename(n))
            if os.path.exists(dst):
                kept += 1
            else:
                with z.open(n) as src, open(dst, 'wb') as out:
                    shutil.copyfileobj(src, out)
                written += 1
            if progress and k % 200 == 0:
                progress(k / len(names))
    return {'written': written, 'kept': kept}


def listing(q='', data_dir=None, limit=4000, place=None):
    """Scripts by name: where each one's source is (yours / a mod's in Data\\Source\\Scripts, SKSE's, or only in the
    game's zip), and whether a compiled .pex is loose in Data\\Scripts. Through MO2: yours = the plugin's mod
    folder, then the mods that are on by priority ('mod', with its name), as MO2 shows them to the game."""
    w = where(data_dir, place)
    q = q.lower()
    zipped = _zip_names(w)
    out = {}

    def add(folder, kind, layer):
        if os.path.isdir(folder):
            for f in os.listdir(folder):
                if f.lower().endswith('.psc'):
                    k = f[:-4].lower()
                    if k not in out:
                        out[k] = {'name': f[:-4], 'from': 'game' if k in zipped else kind}
                        if kind == 'mod' and k not in zipped:
                            out[k]['mod'] = layer
    for folder, kind, layer in _layer_dirs(w):
        add(folder, kind, layer)
    for k, n in zipped.items():
        out.setdefault(k, {'name': os.path.basename(n)[:-4], 'from': 'game', 'zipped': True})
    for k, (a, rel) in _archived().items():
        out.setdefault(k, {'name': os.path.basename(rel)[:-4], 'from': 'archive', 'mod': os.path.basename(a.path)})
    pex = set()
    for _name, folder in w['layers']:
        d = os.path.join(folder, 'Scripts')
        if os.path.isdir(d):
            pex |= {f[:-4].lower() for f in os.listdir(d) if f.lower().endswith('.pex')}
    rows = sorted((r for k, r in out.items() if not q or q in k), key=lambda r: (r['from'] != 'own', r['name'].lower()))
    for r in rows:
        r['compiled'] = r['name'].lower() in pex
    return {'total': len(rows), 'scripts': rows[:limit]}


def _find(name, w):
    for folder, kind, _layer in _layer_dirs(w):
        p = os.path.join(folder, name + '.psc')
        if os.path.isfile(p):
            return p, kind
    return None, None


def read(name, data_dir=None, place=None):
    """A script's source: from Data\\Source\\Scripts or SKSE's folder, else straight out of the game's zip (read only:
    saving it writes it to Data\\Source\\Scripts). Through MO2: the plugin's mod folder, then the mods that are on,
    highest priority first, then Data; saving writes into the plugin's mod folder."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    w = where(data_dir, place)
    p, kind = _find(name, w)
    if p:
        return {'name': name, 'text': open(p, encoding='cp1252', errors='replace').read(), 'path': p,
                'from': {'skse': 'skse', 'mod': 'mod'}.get(kind, 'source')}
    got = _archived().get(name.lower())
    if got:
        a, rel = got
        try:
            text = a.read(rel).decode('cp1252', 'replace')
        except Exception:
            text = None
        if text is not None:
            return {'name': os.path.basename(rel)[:-4], 'text': text, 'path': '', 'from': 'archive',
                    'archive': os.path.basename(a.path)}
    zipped = _zip_names(w)
    n = zipped.get(name.lower())
    if n:
        with zipfile.ZipFile(w['zip']) as z:
            return {'name': os.path.basename(n)[:-4], 'text': z.read(n).decode('cp1252', 'replace'), 'path': '',
                    'from': 'zip'}
    raise ScriptError('There\'s no script called %s.' % name)


def _backup(path, sub):
    d = os.path.join(home.BACKUPS, 'scripts', sub)
    os.makedirs(d, exist_ok=True)
    base, ext = os.path.splitext(os.path.basename(path))
    shutil.copy2(path, os.path.join(d, '%s-%s%s' % (base, time.strftime('%Y%m%d-%H%M%S'), ext)))


def carry(names, src_root, dst_root):
    """A plugin saved as another into a folder of its own (Save as through MO2): the scripts it names that sit in its
    old folder (Scripts\\<name>.pex, Source\\Scripts\\<name>.psc) copied beside the new one, so it plays and packs
    the same. The old ones stay (the old plugin still uses them); a different file already there goes to backups
    first. Returns the copied files' paths under dst_root."""
    if os.path.normcase(os.path.abspath(src_root)) == os.path.normcase(os.path.abspath(dst_root)):
        return []
    out = []
    for name in names:
        if not NAME.match(name or ''):
            continue
        for sub, ext, kind in (('Scripts', '.pex', 'pex'), (os.path.join('Source', 'Scripts'), '.psc', 'source')):
            src = hostos.ci_path(src_root, os.path.join(sub, name + ext))
            if not (src and os.path.isfile(src)):
                continue
            d = os.path.join(dst_root, sub)
            dst = os.path.join(d, os.path.basename(src))
            old = next((os.path.join(d, f) for f in os.listdir(d) if f.lower() == os.path.basename(src).lower()), None) \
                if os.path.isdir(d) else None
            if old:
                if open(old, 'rb').read() == open(src, 'rb').read():
                    continue
                _backup(old, kind)
                os.remove(old)
            os.makedirs(d, exist_ok=True)
            shutil.copy2(src, dst)
            out.append(os.path.join(sub, os.path.basename(src)))
    return out


def save(name, text, data_dir=None, folder=None, place=None):
    """A script's source saved into Data\\Source\\Scripts (the old one, if any, to backups\\scripts\\source first).
    Its first line has to name it: Papyrus wants 'Scriptname <file name>'."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    m = re.search(r'^\s*scriptname\s+(\w+)', text, re.I | re.M)
    if not m or m.group(1).lower() != name.lower():
        raise ScriptError('The script has to start with "Scriptname %s" (the name of its file).' % name)
    w = where(data_dir, place)
    dest = folder or w['source']            # (folder: somewhere else, for tests)
    if not folder:
        _make(w)
    os.makedirs(dest, exist_ok=True)
    p = os.path.join(dest, name + '.psc')
    data = text.replace('\r\n', '\n').replace('\n', '\r\n').encode('cp1252', 'replace')
    if os.path.isfile(p):
        if open(p, 'rb').read() == data:
            return {'path': p, 'changed': False}
        _backup(p, 'source')
    with open(p, 'wb') as f:
        f.write(data)
    return {'path': p, 'changed': True}


PROP = re.compile(r'^\s*(\w+)(\[\])?\s+property\s+(\w+)(?:\s*=\s*([^;{]+?))?\s*((?:\s+(?:auto|autoreadonly|hidden|conditional))*)\s*(?:[;{].*)?$', re.I)
EXTENDS = re.compile(r'^\s*scriptname\s+\w+\s+extends\s+(\w+)', re.I | re.M)
SCALAR = {'int': 3, 'float': 4, 'bool': 5, 'string': 2}


def condition_variables(text):
    """Scalar conditional declarations in a Papyrus source, including hidden properties."""
    text = re.sub(r';/.*?/;|\{.*?\}', '', text, flags=re.S)
    text = re.sub(r';[^\n]*', '', text).replace('\\\n', ' ')
    if not re.search(r'^\s*scriptname\b[^\n]*\bconditional\b', text, re.I | re.M):
        return []
    rows = []
    for line in text.splitlines():
        match = re.fullmatch(r'\s*(bool|int|float)\s+(?:(property)\s+)?([a-z_]\w*)'
                             r'(?:\s*=\s*[^\s]+)?\s+((?:(?:auto|hidden|conditional)\s*)+)', line, re.I)
        if not match:
            continue
        kind, prop, name, flags = match.groups()
        flags = flags.lower().split()
        if 'conditional' in flags and (not prop or 'auto' in flags):
            rows.append(dict(name=name, type=kind.lower(), vm='::%s_var' % name if prop else name))
    return rows


def properties(name, data_dir=None, depth=6, place=None):
    """The properties a script declares that can be filled in (Auto, not Hidden), its own and those of the scripts it
    extends as far as their sources go: [{name, type (VMAD's: 1 object … 15 bool[]), of (the declared type),
    default, script}]."""
    out, seen = [], set()
    while name and depth > 0:
        try:
            text = read(name, data_dir, place)['text']
        except ScriptError:
            break
        for ln in text.splitlines():
            m = PROP.match(ln)
            flags = (m.group(5) or '').lower().split() if m else []
            if not m or 'hidden' in flags or 'auto' not in flags:      # (only Auto ones are filled: not
                continue                                               # read-only constants or code-backed ones)
            pname = m.group(3)
            if pname.lower() in seen:
                continue
            seen.add(pname.lower())
            base = SCALAR.get(m.group(1).lower(), 1)
            out.append({'name': pname, 'type': base + (10 if m.group(2) else 0), 'of': m.group(1) + (m.group(2) or ''),
                        'default': (m.group(4) or '').strip(), 'script': name})
        m = EXTENDS.search(text)
        name = m.group(1) if m else None
        depth -= 1
    return out


def template(name, extends):
    return 'Scriptname %s extends %s\n\n' % (name, extends)


def imports(w):
    """Import folders, first wins: SKSE's (its Actor, Form… carry SKSE's functions), then Data\\Source\\Scripts.
    Through MO2 the same for each layer, highest priority first (the plugin's own mod folder, overwrite, the mods
    that are on, Data), so a script resolves to the copy MO2 would show the game."""
    out = []
    for _name, folder in w['layers']:
        out += [d for d in (os.path.join(folder, 'Scripts', 'Source'), os.path.join(folder, 'Source', 'Scripts'))
                if os.path.isdir(d)]
    return out


MO2_PROXY = ('The compiler didn\'t run: Skyforge was started from Mod Organizer 2, and MO2 couldn\'t put its virtual '
             'folder into the compiler (a 32-bit program: MO2 uses usvfs_proxy_x86.exe for it, which an antivirus may '
             'have blocked or removed). Start Skyforge on its own and choose your MO2 profile in File › Data: '
             'scripts then compile with every mod\'s sources and MO2 isn\'t needed.')
MAX_IMPORTS = 30000                         # (characters: Windows' command line holds 32,767)


def ready(data_dir=None, extra_imports=(), place=None):
    """The import folders, once it's sure a compile can run: the compiler is there and the game's sources are
    unpacked. Raises ScriptError saying what's missing (checked before anything is written)."""
    w = where(data_dir, place)
    if not os.path.isfile(w['compiler']):
        raise ScriptError('The Papyrus compiler isn\'t there (%s): install the Creation Kit.' % w['compiler'])
    if not hostos.can_run_windows(w['data']):
        raise ScriptError('The Papyrus compiler is a Windows program and there\'s no Proton or Wine here to run it.')
    imp = list(extra_imports) + imports(w)
    packed = archived_folder()      # (last: a loose copy of a script wins over one in an archive, as in the game)
    if packed:
        imp.append(packed)
    if not any(os.path.isfile(os.path.join(d, 'TESV_Papyrus_Flags.flg')) for d in imp):
        raise ScriptError('The game\'s script sources aren\'t unpacked yet: they are needed to compile (Scripts panel, '
                          'Unpack the game\'s sources).')
    if len(';'.join(imp)) > MAX_IMPORTS:
        raise ScriptError('Too many mods have script sources (%d folders) for the compiler\'s command line.' % len(imp))
    return imp


def anonymous(pex, when=None):
    """A compiled script without its maker's names: the CK's compiler writes the Windows user name and the computer's
    name into every .pex header (magic FA57C0DE, version, game, compile time u64, then source file, user and machine
    as big-endian u16-length text), and a mod shares them with everyone who downloads it. Both become 'Skyforge';
    when: a compile time to write instead (0 for Skyforge's shipped scripts, so a rebuild is byte for byte the same).
    The game reads none of them. Anything not a .pex is returned as it was."""
    import struct
    if len(pex) < 18 or pex[:4] != b'\xfa\x57\xc0\xde':
        return pex
    p = 16
    out = bytearray(pex[:8]) + (struct.pack('>Q', when) if when is not None else pex[8:16])
    n = struct.unpack_from('>H', pex, p)[0]
    out += pex[p:p + 2 + n]                 # (the source file's name stays)
    p += 2 + n
    for _ in range(2):                      # (user, then machine)
        n = struct.unpack_from('>H', pex, p)[0]
        p += 2 + n
        out += struct.pack('>H', 8) + b'Skyforge'
    return bytes(out) + pex[p:]


def compiler_args(name, imp, out):
    """The compiler's arguments; folders as the program sees them (Z:\\… under Wine)."""
    return [name + '.psc', '-f=TESV_Papyrus_Flags.flg', '-i=' + ';'.join(hostos.win_path(d) for d in imp),
            '-o=' + hostos.win_path(out)]


def compile(name, data_dir=None, extra_imports=(), out_dir=None, timeout=180, place=None):
    """Compile one script with the CK's compiler. {'ok', 'errors': [{line, col, text, file}], 'log', 'pex'}. The .pex
    is made in a folder of Skyforge's own, then put in Data\\Scripts (or out_dir), any old one backed up first."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    w = where(data_dir, place)
    imp = ready(data_dir, extra_imports, place)
    tmp = tempfile.mkdtemp(prefix='skyforge-pex-')
    try:
        try:
            if hostos.windows():
                cmd = [w['compiler'], name + '.psc', '-f=TESV_Papyrus_Flags.flg', '-i=' + ';'.join(imp), '-o=' + tmp]
                run = subprocess.run(cmd, cwd=w['game'], capture_output=True, text=True, errors='replace', timeout=timeout,
                                     creationflags=NO_WINDOW)
            else:                           # (through Proton or Wine: folders as Z:\ paths)
                run = hostos.run_windows(w['compiler'], compiler_args(name, imp, tmp), data_dir=w['data'],
                                         cwd=w['game'], capture_output=True, text=True, errors='replace',
                                         timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise ScriptError('The compiler took longer than %d seconds and was stopped.' % timeout)
        except hostos.NoRunner as e:
            raise ScriptError(str(e))
        except OSError as e:
            import mo2
            if hostos.windows() and mo2.under_mo2():
                raise ScriptError(MO2_PROXY + '\n\n(%s)' % e)
            raise ScriptError('Windows wouldn\'t start the Papyrus compiler: %s' % e)
        log = (run.stdout or '') + (run.stderr or '')
        errors = []
        for ln in log.splitlines():
            m = ERROR.match(ln.strip())
            if m:
                errors.append({'file': re.split(r'[\\/]', m.group(1))[-1], 'line': int(m.group(2)), 'col': int(m.group(3)),
                               'text': m.group(4)})
        made = os.path.join(tmp, name + '.pex')
        if not os.path.isfile(made):
            made = next((os.path.join(tmp, f) for f in os.listdir(tmp) if f.lower() == name.lower() + '.pex'), None)
        if not made:
            if not errors and hostos.windows():
                import mo2
                if mo2.under_mo2():
                    # (a tester, 6 Dec 2026: "trying to compile scripts gives USVFS proxy error". Started from MO2,
                    # every program Skyforge starts is put in MO2's virtual folder; the compiler is 32-bit, so MO2
                    # needs its usvfs_proxy_x86.exe for that, which antiviruses often block or quarantine. Loaded
                    # through the profile in File > Data instead, Skyforge gives the compiler every mod's sources
                    # itself and MO2 isn't involved.)
                    raise ScriptError(MO2_PROXY + ('\n\n' + log.strip()[-600:] if log.strip() else ''))
            return {'ok': False, 'errors': errors, 'log': log}
        dest_dir = out_dir or w['out']
        if not out_dir:
            _make(w)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, os.path.basename(made))
        old = next((os.path.join(dest_dir, f) for f in os.listdir(dest_dir) if f.lower() == os.path.basename(made).lower()), None)
        if old:
            _backup(old, 'pex')
            os.remove(old)
        with open(made, 'rb') as f:
            pex = f.read()
        with open(made, 'wb') as f:
            f.write(anonymous(pex))
        home.replace(made, dest)
        return {'ok': True, 'errors': errors, 'log': log, 'pex': dest}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

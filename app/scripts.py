"""Papyrus scripts the way the Creation Kit keeps them: sources in Data\\Source\\Scripts (the game's own come zipped in
Data\\Scripts.zip and are unpacked only when the owner says so, as the CK asks), SKSE's in Data\\Scripts\\Source,
compiled .pex in Data\\Scripts. Compiling runs the CK's own compiler as the CK does:

    "Papyrus Compiler\\PapyrusCompiler.exe" <name>.psc -f="TESV_Papyrus_Flags.flg" -i="<imports>" -o="<out>"

from the game folder, with no window. It compiles into a folder of its own first; a .pex that's already in
Data\\Scripts is copied to backups\\scripts before the new one takes its place, and so is a source Skyforge saves
over. Nothing of the game's own (Scripts.zip, the BSAs) is ever written."""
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


def where(data_dir=None):
    d = data_dir or gamedata.find_data_dir()
    game = os.path.dirname(d)
    if not hostos.windows():                # (Linux tells case apart: each folder as it's spelt on disk)
        return {'data': d, 'game': game, 'compiler': hostos.ci_join(game, 'Papyrus Compiler/PapyrusCompiler.exe'),
                'zip': hostos.ci_join(d, 'Scripts.zip'), 'source': hostos.ci_join(d, 'Source/Scripts'),
                'skse': hostos.ci_join(d, 'Scripts/Source'), 'out': hostos.ci_join(d, 'Scripts')}
    return {'data': d, 'game': game,
            'compiler': os.path.join(game, 'Papyrus Compiler', 'PapyrusCompiler.exe'),
            'zip': os.path.join(d, 'Scripts.zip'),
            'source': os.path.join(d, 'Source', 'Scripts'),            # (the CK's: where yours go too)
            'skse': os.path.join(d, 'Scripts', 'Source'),              # (SKSE's, the old place)
            'out': os.path.join(d, 'Scripts')}


def _zip_names(w):
    if not os.path.isfile(w['zip']):
        return {}
    with zipfile.ZipFile(w['zip']) as z:
        return {os.path.basename(n)[:-4].lower(): n for n in z.namelist()
                if n.startswith(ZIP_DIR) and n.lower().endswith('.psc') and '/' not in n[len(ZIP_DIR):]}


def status(data_dir=None):
    w = where(data_dir)
    names = _zip_names(w)
    have = os.path.isdir(w['source']) and sum(1 for f in os.listdir(w['source']) if f.lower().endswith('.psc'))
    flags = os.path.isfile(os.path.join(w['source'], 'TESV_Papyrus_Flags.flg'))
    return {'compiler': os.path.isfile(w['compiler']) and hostos.can_run_windows(w['data']), 'zip': bool(names), 'in_zip': len(names),
            'unpacked': bool(flags), 'sources': have or 0, 'source_dir': w['source']}


def unpack(data_dir=None, progress=None):
    """The game's script sources out of Scripts.zip into Data\\Source\\Scripts, as the CK offers to. A file already
    there is left as it is (it may be a mod's or the owner's). Returns {'written', 'kept'}."""
    w = where(data_dir)
    if not os.path.isfile(w['zip']):
        raise ScriptError('Scripts.zip isn\'t in the Data folder: install the Creation Kit first.')
    os.makedirs(w['source'], exist_ok=True)
    written = kept = 0
    with zipfile.ZipFile(w['zip']) as z:
        names = [n for n in z.namelist() if n.startswith(ZIP_DIR) and not n.endswith('/') and '/' not in n[len(ZIP_DIR):]]
        for k, n in enumerate(names):
            dst = os.path.join(w['source'], os.path.basename(n))
            if os.path.exists(dst):
                kept += 1
            else:
                with z.open(n) as src, open(dst, 'wb') as out:
                    shutil.copyfileobj(src, out)
                written += 1
            if progress and k % 200 == 0:
                progress(k / len(names))
    return {'written': written, 'kept': kept}


def listing(q='', data_dir=None, limit=4000):
    """Scripts by name: where each one's source is (yours / a mod's in Data\\Source\\Scripts, SKSE's, or only in the
    game's zip), and whether a compiled .pex is loose in Data\\Scripts."""
    w = where(data_dir)
    q = q.lower()
    zipped = _zip_names(w)
    out = {}

    def add(folder, kind):
        if os.path.isdir(folder):
            for f in os.listdir(folder):
                if f.lower().endswith('.psc'):
                    k = f[:-4].lower()
                    if k not in out:
                        out[k] = {'name': f[:-4], 'from': 'game' if k in zipped else kind}
    add(w['source'], 'own')
    add(w['skse'], 'skse')
    for k, n in zipped.items():
        out.setdefault(k, {'name': os.path.basename(n)[:-4], 'from': 'game', 'zipped': True})
    pex = {f[:-4].lower() for f in os.listdir(w['out'])} if os.path.isdir(w['out']) else set()
    rows = sorted((r for k, r in out.items() if not q or q in k), key=lambda r: (r['from'] != 'own', r['name'].lower()))
    for r in rows:
        r['compiled'] = r['name'].lower() in pex
    return {'total': len(rows), 'scripts': rows[:limit]}


def _find(name, w):
    for folder in (w['source'], w['skse']):
        p = os.path.join(folder, name + '.psc')
        if os.path.isfile(p):
            return p
    return None


def read(name, data_dir=None):
    """A script's source: from Data\\Source\\Scripts or SKSE's folder, else straight out of the game's zip (read only:
    saving it writes it to Data\\Source\\Scripts)."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    w = where(data_dir)
    p = _find(name, w)
    if p:
        return {'name': name, 'text': open(p, encoding='cp1252', errors='replace').read(), 'path': p,
                'from': 'skse' if p.startswith(w['skse']) else 'source'}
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


def save(name, text, data_dir=None, folder=None):
    """A script's source saved into Data\\Source\\Scripts (the old one, if any, to backups\\scripts\\source first).
    Its first line has to name it: Papyrus wants 'Scriptname <file name>'."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    m = re.search(r'^\s*scriptname\s+(\w+)', text, re.I | re.M)
    if not m or m.group(1).lower() != name.lower():
        raise ScriptError('The script has to start with "Scriptname %s" (the name of its file).' % name)
    w = where(data_dir)
    dest = folder or w['source']            # (folder: somewhere else, for tests)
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


def properties(name, data_dir=None, depth=6):
    """The properties a script declares that can be filled in (Auto, not Hidden), its own and those of the scripts it
    extends as far as their sources go: [{name, type (VMAD's: 1 object … 15 bool[]), of (the declared type),
    default, script}]."""
    out, seen = [], set()
    while name and depth > 0:
        try:
            text = read(name, data_dir)['text']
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
    """Import folders, first wins: SKSE's (its Actor, Form… carry SKSE's functions), then Data\\Source\\Scripts."""
    return [d for d in (w['skse'], w['source']) if os.path.isdir(d)]


def ready(data_dir=None, extra_imports=()):
    """The import folders, once it's sure a compile can run: the compiler is there and the game's sources are
    unpacked. Raises ScriptError saying what's missing (checked before anything is written)."""
    w = where(data_dir)
    if not os.path.isfile(w['compiler']):
        raise ScriptError('The Papyrus compiler isn\'t there (%s): install the Creation Kit.' % w['compiler'])
    if not hostos.can_run_windows(w['data']):
        raise ScriptError('The Papyrus compiler is a Windows program and there\'s no Proton or Wine here to run it.')
    imp = list(extra_imports) + imports(w)
    if not any(os.path.isfile(os.path.join(d, 'TESV_Papyrus_Flags.flg')) for d in imp):
        raise ScriptError('The game\'s script sources aren\'t unpacked yet: they are needed to compile (Scripts panel, '
                          'Unpack the game\'s sources).')
    return imp


def compiler_args(name, imp, out):
    """The compiler's arguments; folders as the program sees them (Z:\\… under Wine)."""
    return [name + '.psc', '-f=TESV_Papyrus_Flags.flg', '-i=' + ';'.join(hostos.win_path(d) for d in imp),
            '-o=' + hostos.win_path(out)]


def compile(name, data_dir=None, extra_imports=(), out_dir=None, timeout=180):
    """Compile one script with the CK's compiler. {'ok', 'errors': [{line, col, text, file}], 'log', 'pex'}. The .pex
    is made in a folder of Skyforge's own, then put in Data\\Scripts (or out_dir), any old one backed up first."""
    if not NAME.match(name or ''):
        raise ScriptError('A script name is letters, digits and _ only.')
    w = where(data_dir)
    imp = ready(data_dir, extra_imports)
    tmp = tempfile.mkdtemp(prefix='skyforge-pex-')
    try:
        try:
            if hostos.windows():
                cmd = [w['compiler'], name + '.psc', '-f=TESV_Papyrus_Flags.flg', '-i=' + ';'.join(imp), '-o=' + tmp]
                run = subprocess.run(cmd, cwd=w['game'], capture_output=True, text=True, timeout=timeout,
                                     creationflags=NO_WINDOW)
            else:                           # (through Proton or Wine: folders as Z:\ paths)
                run = hostos.run_windows(w['compiler'], compiler_args(name, imp, tmp), data_dir=w['data'],
                                         cwd=w['game'], capture_output=True, text=True, errors='replace',
                                         timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise ScriptError('The compiler took longer than %d seconds and was stopped.' % timeout)
        except hostos.NoRunner as e:
            raise ScriptError(str(e))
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
            return {'ok': False, 'errors': errors, 'log': log}
        dest_dir = out_dir or w['out']
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, os.path.basename(made))
        old = next((os.path.join(dest_dir, f) for f in os.listdir(dest_dir) if f.lower() == os.path.basename(made).lower()), None)
        if old:
            _backup(old, 'pex')
            os.remove(old)
        shutil.move(made, dest)
        return {'ok': True, 'errors': errors, 'log': log, 'pex': dest}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

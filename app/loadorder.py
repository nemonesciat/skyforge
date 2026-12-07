"""The game's load order: plugins.txt read, checked, sorted and written (File > Load order).

Skyrim SE keeps the order in %LOCALAPPDATA%\\Skyrim Special Edition\\plugins.txt, one plugin a line, '*' in front of
the ones that are on. The game and its DLC and the Creation Club plugins Skyrim.ccc lists always load first and
aren't written there. Whatever the file says, plugins flagged as masters (ESM, and ESL files) load before the rest.

Writing: the old plugins.txt is copied to backups/loadorder first, then the new one replaces it in one step; refused
while Skyrim runs or while Play here has plugins.txt changed. Put back = the newest backup becomes plugins.txt again
(the current one is kept as a backup too). Mod Organizer 2 keeps its own list in its profile and writes that one
over the game's when it starts the game, so this edits the game's own list only.
"""
import os
import shutil
import struct
import time

import gamedata
import home
import playtest
import tes4

BACKUPS = os.path.join(home.BACKUPS, 'loadorder')
FULL_MAX = 254          # 0x00..0xFD; 0xFE holds the light plugins, 0xFF the game's own new forms
LIGHT_MAX = 4096
_HEADERS = {}           # path -> ((mtime, size), info): headers read once while the file is unchanged


def path():
    return playtest.plugins_txt()


def read_txt(p=None):
    """[(name, on)] in the file's order, and the comment lines it starts with."""
    rows, head = [], []
    try:
        with open(p or path(), encoding='utf-8', errors='replace') as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                if ln.startswith('#'):
                    if not rows:
                        head.append(ln)
                    continue
                rows.append((ln.lstrip('*'), ln.startswith('*')))
    except OSError:
        pass
    return rows, head


def _info(data_dir, name, p=None):
    p = p or os.path.join(data_dir, name)
    try:
        st = os.stat(p)
    except OSError:
        return None
    stamp = (st.st_mtime, st.st_size)
    hit = _HEADERS.get(p)
    if hit and hit[0] == stamp:
        return hit[1]
    try:
        f = tes4.PluginFile(p)
        info = {'master': f.master, 'light': f.light, 'masters': list(f.header['masters']),
                'version': f.header['version'], 'author': f.header['author']}
        f.close()
    except (OSError, ValueError, struct.error) as e:
        info = {'error': str(e), 'master': False, 'light': False, 'masters': []}
    _HEADERS[p] = (stamp, info)
    return info


def busy_reason():
    if playtest.game_running():
        return 'Skyrim is running: close it first (it writes plugins.txt itself).'
    if os.path.exists(playtest.RESTORE):
        return 'Play here has plugins.txt changed until the game closes: change the load order after that.'
    return None


def read(data_dir=None, active=None, lo=None):
    """{plugins: [{name, on, official, master, light, masters, missing, error, folder}], busy, path, backups}: the
    game's always-loaded plugins first, then plugins.txt's order, then the plugins in Data it doesn't mention (off).
    lo: extra data folders (datafolders.Folders): their plugins count as present too, each row saying its folder; or
    an MO2 profile (mo2.Loadout): its own order and which are on, which is what the game gets when MO2 starts it."""
    data_dir = data_dir or gamedata.find_data_dir()
    where = {}
    if lo is not None:
        present = dict(lo.plugin_files())
        for low in present:
            real, layer = lo.index()[low]
            where[low] = (real, None if layer == 'Data folder' else layer)
    else:
        present = {n.lower(): n for n in os.listdir(data_dir) if n.lower().endswith(('.esm', '.esp', '.esl'))}
    here = lambda low: where[low][0] if low in where else os.path.join(data_dir, present[low])
    official = gamedata.official_plugins(data_dir)
    off_low = {n.lower() for n in official}
    if lo is not None and getattr(lo, 'kind', '') == 'mo2':
        listed = lo.listed()        # (the profile's loadorder.txt and plugins.txt: MO2 hands the game those, not ours)
    else:
        listed, _head = read_txt()
    out, seen = [], set()

    def add(name, on, official=False):
        low = name.lower()
        if low in seen:
            return
        seen.add(low)
        real = present.get(low)
        info = _info(data_dir, real, here(low)) if real else None
        row = {'name': real or name, 'on': bool(on or official), 'official': official, 'missing': real is None,
               'active': bool(active and active.lower() == low), 'folder': where.get(low, (0, None))[1]}
        row.update(info or {'master': low.endswith(('.esm', '.esl')), 'light': low.endswith('.esl'), 'masters': []})
        out.append(row)

    for n in official:
        add(n, True, True)
    for n, on in listed:
        if n.lower() not in off_low:
            add(n, on)
    def when(low):
        try:                                    # (started from MO2, a mod's plugin can open but not stat: see data_files)
            return os.path.getmtime(here(low))
        except OSError:
            return 0.0
    for low in sorted(present, key=when):
        add(present[low], False)
    return {'plugins': out, 'busy': busy_reason(), 'path': path(), 'backups': len(backups())}


def loads_as(rows):
    """The order the game really loads the ones that are on: masters first, each group in the list's order."""
    on = [r for r in rows if r['on'] and not r.get('missing')]
    return [r for r in on if r['master']] + [r for r in on if not r['master']]


def problems(rows):
    """{name: [text]}: masters missing, off or loading after; and the slot counts over the game's limits."""
    order = loads_as(rows)
    at = {r['name'].lower(): i for i, r in enumerate(order)}
    known = {r['name'].lower(): r for r in rows}
    out = {}
    for i, r in enumerate(order):
        for m in r.get('masters', []):
            ml = m.lower()
            if ml not in known or known[ml].get('missing'):
                out.setdefault(r['name'], []).append('needs %s, which isn\'t in Data' % m)
            elif ml not in at:
                out.setdefault(r['name'], []).append('needs %s, which is off' % m)
            elif at[ml] > i:
                out.setdefault(r['name'], []).append('needs %s, which loads after it' % m)
    full = sum(1 for r in order if not r['light'])
    light = sum(1 for r in order if r['light'])
    over = []
    if full > FULL_MAX:
        over.append('%d full plugins on: the game holds %d' % (full, FULL_MAX))
    if light > LIGHT_MAX:
        over.append('%d light plugins on: the game holds %d' % (light, LIGHT_MAX))
    return {'plugins': out, 'over': over, 'full': full, 'light': light}


def sort(rows):
    """Each plugin after its masters and masters before the rest, as the game needs; otherwise the order kept (a
    stable sort: nothing moves that doesn't have to). The always-loaded ones stay at the top."""
    top = [r for r in rows if r.get('official')]
    rest = [r for r in rows if not r.get('official')]
    groups = [r for r in rest if r['master']], [r for r in rest if not r['master']]
    done, out = {r['name'].lower() for r in top}, list(top)
    for group in groups:
        names = {r['name'].lower(): r for r in group}
        visiting = set()

        def place(r):
            low = r['name'].lower()
            if low in done or low in visiting:
                return
            visiting.add(low)
            for m in r.get('masters', []):
                if m.lower() in names:
                    place(names[m.lower()])
            visiting.discard(low)
            done.add(low)
            out.append(r)
        for r in group:
            place(r)
    return out


def backups():
    try:
        return sorted((n for n in os.listdir(BACKUPS) if n.endswith('plugins.txt')), reverse=True)
    except OSError:
        return []


def _keep_old():
    p = path()
    if os.path.exists(p):
        os.makedirs(BACKUPS, exist_ok=True)
        name = '%s plugins.txt' % time.strftime('%Y-%m-%d %H%M%S')
        n = 1
        while os.path.exists(os.path.join(BACKUPS, name)):
            n += 1
            name = '%s (%d) plugins.txt' % (time.strftime('%Y-%m-%d %H%M%S'), n)
        shutil.copy2(p, os.path.join(BACKUPS, name))
        return name
    return None


def write(rows, data_dir=None):
    """rows: [{name, on}] in order (the always-loaded ones may be among them: they aren't written). The old file
    goes to backups/loadorder first. Returns {written, backup}."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    data_dir = data_dir or gamedata.find_data_dir()
    official = {n.lower() for n in gamedata.official_plugins(data_dir)}
    seen, lines = set(), []
    for r in rows:
        name = str(r.get('name', '')).strip()
        low = name.lower()
        if not low.endswith(('.esm', '.esp', '.esl')) or any(c in name for c in '\r\n*\\/:'):
            raise ValueError('%r isn\'t a plugin name.' % name)
        if low in seen:
            raise ValueError('%s is in the list twice.' % name)
        seen.add(low)
        if low in official:
            continue
        lines.append(('*' if r.get('on') else '') + name)
    _rows, head = read_txt()
    head = head or ['# This file is used by Skyrim to keep track of your downloaded content.',
                    '# Please do not modify this file.']
    kept = _keep_old()
    p = path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.skyforge-tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(head + lines) + '\n')
    home.replace(tmp, p)
    return {'written': len(lines), 'backup': kept}


def put_back():
    """The newest backup becomes plugins.txt again; the current one is kept as a backup first."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    older = backups()
    if not older:
        raise ValueError('There\'s no earlier load order in backups\\loadorder.')
    src = os.path.join(BACKUPS, older[0])
    with open(src, 'rb') as f:
        data = f.read()
    _keep_old()
    os.remove(src)                    # (so a second Put back goes one further back, not to what was just kept)
    p = path()
    tmp = p + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    home.replace(tmp, p)
    return {'restored': older[0]}


# ---------- an MO2 profile's own lists (the owner, 6 Dec 2026: "can i change my mo2 ... load order with skyforge?",
# a tester whose ground lost to a later mod). MO2 hands the game its profile's plugins.txt (the ones on, '*') and
# keeps the order in loadorder.txt (every plugin, the game's own first); it writes both over the game's own list when
# it starts the game, so through MO2 these are what count. Written only while MO2 and the game are closed (MO2 writes
# its lists as it closes); both old files go to backups\loadorder\mo2 <profile>\<time> first, and Put back returns the
# newest pair. ----------
MO2_HEAD = '# This file was automatically generated by Mod Organizer.'


def mo2_busy(lo):
    import mo2
    if playtest.game_running():
        return 'Skyrim is running: close it first.'
    if mo2.mo2_running():
        return ('Mod Organizer 2 is open, and it writes its lists over ours when it closes. Close MO2, then save the '
                'load order again.')
    if os.path.exists(playtest.RESTORE):
        return 'Play has the profile\'s lists changed until the game closes: change the load order after that.'
    return None


def _mo2_dir(lo):
    safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in (lo.title or lo.profile))
    return os.path.join(BACKUPS, 'mo2 ' + safe.strip())


def mo2_backups(lo):
    try:
        return sorted((n for n in os.listdir(_mo2_dir(lo)) if os.path.isdir(os.path.join(_mo2_dir(lo), n))), reverse=True)
    except OSError:
        return []


def _mo2_keep(lo):
    when = time.strftime('%Y-%m-%d %H%M%S')
    dest = os.path.join(_mo2_dir(lo), when)
    n = 1
    while os.path.exists(dest):
        n += 1
        dest = os.path.join(_mo2_dir(lo), '%s (%d)' % (when, n))
    os.makedirs(dest)
    for fn in ('plugins.txt', 'loadorder.txt'):
        p = os.path.join(lo.folder, fn)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(dest, fn))
    return os.path.basename(dest)


def write_mo2(lo, rows, data_dir=None):
    """rows as write() takes them, into the MO2 profile lo's plugins.txt (the ones on with '*', the game's own left
    out) and loadorder.txt (every plugin in order, the game's own first), in MO2's own format. Returns {written,
    backup, profile}."""
    import mo2
    why = mo2_busy(lo)
    if why:
        raise ValueError(why)
    data_dir = data_dir or gamedata.find_data_dir()
    official = gamedata.official_plugins(data_dir)
    off_low = {n.lower() for n in official}
    seen, order, plug = set(), [], []
    for r in rows:
        name = str(r.get('name', '')).strip()
        low = name.lower()
        if not low.endswith(('.esm', '.esp', '.esl')) or any(c in name for c in '\r\n*\\/:'):
            raise ValueError('%r isn\'t a plugin name.' % name)
        if low in seen:
            raise ValueError('%s is in the list twice.' % name)
        seen.add(low)
        if low in off_low:
            continue
        order.append(name)
        plug.append(('*' if r.get('on') else '') + name)
    order = list(official) + order
    kept = _mo2_keep(lo)
    for fn, lines in (('plugins.txt', plug), ('loadorder.txt', order)):
        p = os.path.join(lo.folder, fn)
        how = mo2._read_lines(p)[1] if os.path.isfile(p) else ('utf-8', '\r\n')
        mo2._write_lines(p, [MO2_HEAD] + lines, how)
    return {'written': len(plug), 'backup': kept, 'profile': lo.title}


def put_back_mo2(lo):
    """The newest backed-up pair becomes the profile's lists again; the current pair is kept as a backup first."""
    why = mo2_busy(lo)
    if why:
        raise ValueError(why)
    older = mo2_backups(lo)
    if not older:
        raise ValueError('There\'s no earlier load order of %s in backups\\loadorder.' % lo.title)
    src = os.path.join(_mo2_dir(lo), older[0])
    data = {}
    for fn in ('plugins.txt', 'loadorder.txt'):
        p = os.path.join(src, fn)
        if os.path.isfile(p):
            with open(p, 'rb') as f:
                data[fn] = f.read()
    _mo2_keep(lo)
    shutil.rmtree(src, ignore_errors=True)       # (a second Put back goes one further back)
    for fn, raw in data.items():
        p = os.path.join(lo.folder, fn)
        tmp = p + '.skyforge-tmp'
        with open(tmp, 'wb') as f:
            f.write(raw)
        home.replace(tmp, p)
    return {'restored': older[0], 'profile': lo.title}

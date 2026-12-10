"""Play here, Open in game, Give it to me: starting Skyrim where you're working.

No scripts, and no start-up command: SkyrimSE.exe 1.7.104 reads sStartingConsoleCommand only in its shutdown routine
(docs/exe-research.md, 30 Nov 2026), so a `coc` there fired as the game closed. Play here writes:
- Skyforge Play.esp (a regular plugin), beside your plugin in Data: the edits you haven't saved yet (a test copy: your plugin
  isn't touched until you Save), the open cell's arrival marker (COCMarkerHeading) moved to the spot you chose, or one
  added there; an outside cell without an editor ID gets one, so `coc` can find it; for Give it to me, the item lying
  where you arrive.
- Skyrim.ini [General] (backed up first; NOT SkyrimCustom.ini: the game ignored sStartingCell there and stopped at
  the title screen, 30 Nov - 1 Dec 2026): a new character: sStartingCell=<cell> (the game's developer setting: a new
  game starts in that cell, at its arrival marker, past the title screen and the opening; works). The file is put
  back exactly as it was.
- A saved character, the toggles (tgm, tdetect, tcl, tai, tmm 1) and the hour: console lines handed back to the page
  for the player to type (start()'s 'console').
- plugins.txt with your plugin and the play plugin on.
- With extra data folders (File › Data folders…): their files laid into Data for this one game, as junctions
  and hard links (datafolders.lay), whatever of Data's own they cover set aside; taken away again after (datafolders.take_back).
Then it starts the game: through skse64_loader.exe when the SKSE there matches the game's version, else Steam.
When the game closes, Skyrim.ini and plugins.txt are put back exactly as they were and the files above removed.
Nothing runs meanwhile but a check every few seconds for whether the game's still open.
What to put back is kept on disk (play-restore.json), so a Skyforge closed meanwhile tidies up next time it starts.

Open in game: only your plugin switched on, no start-up command: load your own save from the menu."""
import copy
import ctypes
import json
import os
import shutil
import struct
import subprocess
import threading
import time

import edits
import espwrite
import gamedata
import home
import hostos

PLAY_PLUGIN = 'Skyforge Play.esp'
BAT = 'skyforgeplay.txt'
RESTORE = os.path.join(home.HOME, 'play-restore.json')
COC_MARKER = 'Skyrim.esm:000032'
EXE = 'SkyrimSE.exe'
STATE = {'running': False, 'phase': '', 'started': 0.0}
HISTORY = os.path.join(home.HOME, 'cache', 'play-history.json')


def watch_run(data_dir, plugin_dirs, active, how, wait_start=180.0, poll=2.0):
    """Every game Play starts, however (Skyforge's own start, MO2's layers, MO2 itself), watched in a thread of its own:
    when it started and closed, then any crash log written meanwhile (crashlog.py). The result is STATE['last'] (the
    page shows a crash when it appears) and the newest line of play-history.json (the last 30 runs). A night of Black
    Marsh crashes (6-7 Dec 2026) was read wrong for hours: "crash after 4 s" was a harness's count, the game had lived
    12 s, and nothing named the mesh."""
    def run():
        import crashlog
        t = time.time()
        while time.time() - t < wait_start and not game_running():
            time.sleep(poll)
        if not game_running():
            return
        t0 = time.time()
        STATE['last'] = None
        while game_running():
            time.sleep(poll)
        t1 = time.time()
        time.sleep(3)                               # (the logger finishes its file as the game goes)
        logs = crashlog.logs_since(t0, data_dir)
        logger = crashlog.logger_present(plugin_dirs)
        rec = {'id': int(t0 * 1000), 'started': round(t0, 1), 'ended': round(t1, 1), 'seconds': round(t1 - t0),
               'verdict': crashlog.run_verdict(t1 - t0, logs, logger), 'log': logs[0] if logs else None,
               'logger': logger, 'active': active, 'how': how}
        try:
            with open(HISTORY, encoding='utf-8') as f:
                hist = json.load(f)
        except (OSError, ValueError):
            hist = []
        try:
            os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
            home.write_json(HISTORY, ([rec] + [h for h in hist if isinstance(h, dict)])[:30])
        except OSError:
            pass
        STATE['last'] = rec                         # (after the history: whoever sees it can find it there too)
    threading.Thread(target=run, daemon=True).start()


def close_game():
    """End Skyrim (Find what crashes, after a round that loaded; never anything else): as Task Manager's End task.
    What Play changed is put back by its own watcher once the game is gone."""
    if hostos.windows():
        subprocess.run(['taskkill', '/F', '/IM', EXE], capture_output=True, timeout=20,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    else:
        subprocess.run(['pkill', '-f', EXE], capture_output=True, timeout=20)
    t = time.time()
    while game_running() and time.time() - t < 20:
        time.sleep(0.5)


TOGGLES = {'god': 'tgm', 'unseen': 'tdetect', 'noclip': 'tcl', 'noai': 'tai', 'map': 'tmm 1'}


class CantPlay(ValueError):
    pass


# ---------- where things are ----------

def ini_path():
    """Skyrim.ini in the edition's My Games folder, wherever Windows keeps Documents (hostos.my_games; Linux: in
    the game's Proton prefix)."""
    return hostos.ci_join(hostos.my_games(), 'Skyrim.ini')


def custom_ini_path():
    """SkyrimCustom.ini beside Skyrim.ini: read after it, and its [General] keys win (docs/exe-research.md)."""
    folder = os.path.dirname(ini_path())
    if not hostos.windows():
        return hostos.ci_join(folder, 'SkyrimCustom.ini')
    return os.path.join(folder, 'SkyrimCustom.ini')


def saves_dir():
    if not hostos.windows():
        return hostos.ci_join(os.path.dirname(ini_path()), 'Saves')
    return os.path.join(os.path.dirname(ini_path()), 'Saves')


def plugins_txt():
    return hostos.plugins_txt()


def game_dir(data_dir):
    return os.path.dirname(data_dir.rstrip('\\/'))


def exe_version(path):
    """(major, minor, build, private) of a Windows program's file version, or None."""
    if not hostos.windows():                # (no version.dll: read from the file itself)
        return hostos.pe_version(path)
    try:
        v = ctypes.windll.version
        size = v.GetFileVersionInfoSizeW(path, None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        v.GetFileVersionInfoW(path, 0, size, buf)
        p, n = ctypes.c_void_p(), ctypes.c_uint()
        v.VerQueryValueW(buf, '\\', ctypes.byref(p), ctypes.byref(n))
        info = ctypes.string_at(p.value, n.value)
        ms, ls = struct.unpack_from('<II', info, 8)
        return ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF
    except (AttributeError, OSError, ValueError):
        return None


def skse(gdir):
    """(loader path, why not) — SKSE is used when its loader is there with the library made for this game's version."""
    loader = os.path.join(gdir, 'skse64_loader.exe')
    if not os.path.isfile(loader):
        return None, 'SKSE isn\'t installed'
    ver = exe_version(os.path.join(gdir, EXE))
    if not ver:
        return loader, ''
    dll = 'skse64_%d_%d_%d.dll' % ver[:3]
    if not os.path.isfile(os.path.join(gdir, dll)):
        return None, 'the SKSE there is for another version of the game (it needs %s)' % dll
    return loader, ''


def game_running():
    return hostos.running(EXE)


def launch_plan(gdir, data_dir=None):
    """How the game would be started, without starting it: ('skse', command, environment) | ('exe', command, which
    copy) | ('steam', command or None, why SKSE isn't used). Windows: SKSE's loader, else (GOG, Epic) SkyrimSE.exe,
    else the steam:// link; the Game Pass copy can't be started (CantPlay). Linux: SKSE's loader through the game's
    Proton, else `steam -applaunch 489830`."""
    loader, why = skse(gdir)
    if loader:
        if hostos.windows():
            return 'skse', [loader], None
        r = hostos.windows_runner(data_dir)
        if r and r[2] == 'Proton':
            return 'skse', r[0] + [loader], dict(os.environ, **r[1])
        why = 'SKSE needs Proton to start it here'
    ed = hostos.edition(data_dir or os.path.join(gdir, 'Data'))
    if ed == 'ms':
        raise CantPlay('Play here can\'t start the Microsoft Store / Game Pass copy of Skyrim: Windows keeps its '
                       'program locked. Start it yourself; the plugin is saved where it finds it.')
    if ed != 'steam' and hostos.windows():
        # (GOG and Epic: the game's own program, as MO2 starts them; the steam:// link only works for Steam's copy)
        return 'exe', [os.path.join(gdir, EXE)], '%s copy' % hostos.EDITION_NAME[ed]
    if hostos.windows():
        return 'steam', None, why
    return 'steam', hostos.steam_command(gamedata.STEAM_APP), why


# (while the tests run (SKYFORGE_NO_GAME, set by tests/run.py and the test files), nothing may start the game, SKSE,
# the launcher or Steam, whatever route asks: 30 Nov 2026 a test whose stand-in for start() was passed by a new
# route started the owner's Skyrim through MO2. The refusal is here, where things are started, not in each test)
GAME_PROGRAMS = ('skyrimse.exe', 'skse64_loader.exe', 'skyrimselauncher.exe', 'steam.exe', 'tesv.exe')


def no_game_check(exe=None, gdir=None):
    if not os.environ.get('SKYFORGE_NO_GAME'):
        return
    low = os.path.normpath(exe or '').lower()
    if exe is None or os.path.basename(low) in GAME_PROGRAMS or (gdir and low.startswith(os.path.normpath(gdir).lower() + os.sep)):
        raise CantPlay('Not started: Skyforge is being tested (SKYFORGE_NO_GAME), and tests never start the game.')


def need_steam(data_dir):
    """Steam's copy started by SKSE (or inside an MO2 profile's layers) needs Steam already running: with Steam closed
    the game asks Windows for steam://run/489830 and Steam starts it its own way, through the old launcher, without
    SKSE, the mods or the play plugin (the owner, 1 Dec 2026: "play here is trying to start default game launcher";
    MO2 asks to start Steam first for the same reason). Said before anything is changed."""
    if hostos.windows() and hostos.edition(data_dir) == 'steam' and not hostos.running('steam.exe'):
        raise CantPlay('Steam isn\'t running: start Steam (and sign in), then press Play again. Started without it, '
                       'Skyrim restarts itself through Steam\'s own launcher and leaves SKSE, your mods and the test '
                       'plugin behind.')


def launch(gdir, data_dir=None):
    """Start the game (see launch_plan). Returns how, for the page: 'SKSE' or 'Steam (why not SKSE)'."""
    no_game_check(None)
    how, cmd, extra = launch_plan(gdir, data_dir)
    if how == 'skse':
        if hostos.windows():
            subprocess.Popen(cmd, cwd=gdir, creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
        else:
            hostos.detached(cmd, cwd=gdir, env=extra)
        return 'SKSE'
    if how == 'exe':
        subprocess.Popen(cmd, cwd=gdir, creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
        return 'the game (%s)' % extra
    if hostos.windows():
        os.startfile('steam://rungameid/%d' % gamedata.STEAM_APP)
    elif cmd:
        hostos.detached(cmd)
    else:
        raise CantPlay('Steam wasn\'t found (no steam or xdg-open command): Play here starts the game through it.')
    return 'Steam' + (' (%s)' % extra if extra else '')


# ---------- saved characters ----------

def _wstr(b, p):
    n = struct.unpack_from('<H', b, p)[0]
    return b[p + 2:p + 2 + n].decode('cp1252', 'replace'), p + 2 + n


def save_info(path):
    """A save's character: {file, name, level, place, race, when}, from the start of the .ess."""
    with open(path, 'rb') as f:
        b = f.read(2048)
    if not b.startswith(b'TESV_SAVEGAME'):
        return None
    p = 13 + 4 + 4 + 4                              # magic, header size, version, save number
    name, p = _wstr(b, p)
    level = struct.unpack_from('<I', b, p)[0]
    place, p = _wstr(b, p + 4)
    _date, p = _wstr(b, p)
    race, p = _wstr(b, p)
    return {'file': os.path.splitext(os.path.basename(path))[0], 'name': name, 'level': level, 'place': place,
            'race': race.replace('Race', ''), 'when': os.path.getmtime(path)}


def saves(limit=40):
    """The newest saves, one line each (the newest of each character first)."""
    d = saves_dir()
    try:
        files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith('.ess')), key=os.path.getmtime, reverse=True)
    except OSError:
        return []
    out = []
    for f in files[:limit]:
        try:
            got = save_info(f)
        except (OSError, struct.error, UnicodeError):
            got = None
        if got:
            out.append(got)
    return out


# ---------- the files Play here changes, and putting them back ----------

def _read(path):
    try:
        with open(path, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _keep(paths_made, gdir, data_dir):
    """Write down what to put back before changing anything."""
    # (Skyrim.ini is where the start cell goes: 28 Nov 2026 it started a new character at the spot from there; moved
    # to SkyrimCustom.ini on 30 Nov after reading SkyrimSE.exe, every Play here stopped at the title screen (the owner,
    # 1 Dec 2026): the game doesn't take sStartingCell from SkyrimCustom.ini. Backed up here, put back exactly)
    keep = {'ini': ini_path(), 'plugins': plugins_txt(), 'made': paths_made}
    folder = os.path.join(home.BACKUPS, 'play')
    os.makedirs(folder, exist_ok=True)
    for k in ('ini', 'plugins'):
        b = _read(keep[k])
        keep[k + '_had'] = b is not None
        if b is not None:
            with open(os.path.join(folder, k), 'wb') as f:
                f.write(b)
    keep['when'] = time.time()
    home.write_json(RESTORE, keep, None)


def restore():
    """Put Skyrim.ini and plugins.txt back as they were and take away what Play here made. Safe to call any time."""
    if not os.path.exists(RESTORE):
        return False
    with open(RESTORE, encoding='utf-8') as f:
        keep = json.load(f)
    folder = os.path.join(home.BACKUPS, 'play')
    for k in ('ini', 'custom', 'plugins'):          # ('ini': Skyrim.ini, from a Play here of an older Skyforge)
        if k not in keep:
            continue
        src = os.path.join(folder, k)
        if keep.get(k + '_had') and os.path.exists(src):
            shutil.copyfile(src, keep[k])
        elif k in ('custom', 'ini') and not keep.get(k + '_had') and os.path.exists(keep[k]):
            try:
                os.remove(keep[k])                  # (there was none before: the one Play here made goes)
            except OSError:
                pass
    for f in keep.get('files', []):                  # (a start through MO2: the profile's lists, the INI it hands over)
        try:
            if f['had'] and os.path.exists(f['backup']):
                shutil.copyfile(f['backup'], f['path'])
            elif not f['had'] and os.path.exists(f['path']):
                os.remove(f['path'])
        except OSError:
            pass
    root = keep.get('root')
    for p in keep.get('made', []):
        try:
            if os.path.isdir(p):
                shutil.rmtree(p)                    # (only ever a folder of the play plugin's own)
            else:
                os.remove(p)
        except OSError:
            pass
        if root:                                    # (folders made in MO2's overwrite for it, if now empty; never overwrite)
            d = os.path.dirname(p)
            while os.path.normcase(d).startswith(os.path.normcase(root) + os.sep) and os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
                d = os.path.dirname(d)
    for d in keep.get('dirs', []):                  # (folders Play made, deepest first: only when empty)
        try:
            os.rmdir(d)
        except OSError:
            pass
    for p, old in keep.get('putback', []):          # (FaceGen the play plugin wrote over: Skyforge's own, from a Save)
        try:
            shutil.copy2(old, p)
        except OSError:
            pass
    if keep.get('laid'):                            # (the extra data folders' files, laid into Data for the game)
        import datafolders
        datafolders.take_back(keep['laid'])
    os.remove(RESTORE)
    STATE.update(running=False, phase='')
    return True


def restore_if_left():
    """At start: a Play here left unfinished (Skyforge closed while the game ran) is tidied once the game's gone."""
    if os.path.exists(root_record()) and not game_running():
        root_links_remove()
    if os.path.exists(RESTORE) and not game_running():
        try:
            with open(RESTORE, encoding='utf-8') as f:
                through_mo2 = json.load(f).get('mo2')
        except (OSError, ValueError):
            through_mo2 = False
        import mo2
        if through_mo2 and mo2.mo2_running():
            return                                  # (MO2 still open would write its lists over what's put back)
        restore()


# ---------- writing the start ----------

def _set_ini(keys, path=None):
    """[General] keys set (added when missing) in Skyrim.ini, every other line kept byte for byte (the file is backed
    up before and put back after the game): {'sStartingCell': 'WhiterunBanneredMare', ...}. Not SkyrimCustom.ini: the
    game didn't start in the cell from there (see _keep)."""
    path = path or ini_path()
    # (latin-1 reads any byte and writes it back the same: an existing file's other lines stay exactly as they were)
    lines = (_read(path) or b'').decode('latin-1').splitlines()
    low = {k.lower(): k for k in keys}
    out, in_general, done = [], False, set()

    def rest():
        for k, v in keys.items():
            if k.lower() not in done:
                out.append('%s=%s' % (k, v))
                done.add(k.lower())
    for ln in lines:
        st = ln.strip()
        if st.startswith('['):
            if in_general:
                rest()
            in_general = st.lower() == '[general]'
        elif in_general and '=' in st and st.split('=', 1)[0].strip().lower() in low:
            k = st.split('=', 1)[0].strip().lower()
            if k not in done:
                out.append('%s=%s' % (low[k], keys[low[k]]))
                done.add(k)
            continue
        out.append(ln)
    if in_general:
        rest()
    if len(done) < len(keys):
        out = ['[General]'] + ['%s=%s' % (k, v) for k, v in keys.items() if k.lower() not in done] + out
    home.write_text(path, '\n'.join(out) + '\n', encoding='latin-1', newline='\r\n')


def _masters_of(gd, name, seen=None):
    """A loaded plugin's masters that aren't the game's own (gamedata.OFFICIAL, always on), theirs first."""
    seen = set() if seen is None else seen
    official = {n.lower() for n in gamedata.OFFICIAL}
    out = []
    pf = next((p for p in getattr(gd, 'plugins', []) if os.path.basename(p.path).lower() == name.lower()), None)
    for m in (pf.header.get('masters') if pf is not None else []) or []:
        low = m.lower()
        if low in official or low.startswith('cc') or low in seen:
            continue
        seen.add(low)
        out += _masters_of(gd, m, seen) + [m]
    return out


def _set_plugins(on):
    """plugins.txt with these plugins switched on (added at the end when missing)."""
    path = plugins_txt()
    lines = (_read(path) or b'').decode('utf-8', 'replace').splitlines()
    want = {n.lower(): n for n in on}
    out = []
    for ln in lines:
        name = ln.strip().lstrip('*')
        if name.lower() in want:
            out.append('*' + name)
            want.pop(name.lower())
        else:
            out.append(ln)
    for n in on:
        if n.lower() in want:
            out.append('*' + n)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    home.write_text(path, '\n'.join(out) + '\n', newline='\r\n')


def play_plugin(gd, data_dir, cell=None, p=None, give=None, unsaved=None):
    """Skyforge Play.esp: the unsaved edits (a copy of them), the arrival marker at p ([x, y, z, turn]) in the cell (a
    form, or the '+C' key of an unsaved new interior), the item to give lying ahead of it. Returns the editor ID `coc`
    goes to (None with no cell: Open in game)."""
    ed = edits.Edits.from_json(copy.deepcopy(unsaved.to_json())) if unsaved else edits.Edits()
    edid = None
    if cell is not None:
        spot = [float(p[0]), float(p[1]), float(p[2]), 0.0, 0.0, float(p[3]) if len(p) > 3 else 0.0]
        ckey = cell if isinstance(cell, str) else gd.key(cell)
        if isinstance(cell, str):
            place = ed.places.get(cell)
            if '|' in cell or not place:
                raise CantPlay('Save first to play in a new worldspace: its cells need their names in Data.')
            edid = place['edid']
            markers = []
        else:
            coc = gd.from_key(COC_MARKER)
            markers = [r for r in gd.refs(cell) if r['base'] == coc and
                       not (ed.refs.get(gd.key(r['ref'])) or {}).get('removed')]
            info = ed.cellinfo.get('@' + ckey) or {}
            edid = info.get('edid') or gd.edid(cell)
        for r in markers:
            k = gd.key(r['ref'])
            ed.refs[k] = dict(ed.refs.get(k) or {'s': 1.0}, p=spot, removed=False)
        mine = [k for k, n in ed.new.items() if n['base'] == COC_MARKER and n['cell'] == ckey]
        for k in mine:
            ed.new[k] = dict(ed.new[k], p=spot)
        if not markers and not mine:
            ed.new[ed.new_key()] = {'base': COC_MARKER, 'cell': ckey, 'p': spot, 's': 1.0}
        if give:
            import math
            turn = spot[5]
            ahead = [spot[0] + math.sin(turn) * 90, spot[1] + math.cos(turn) * 90, spot[2] + 30, 0, 0, 0]
            for _ in range(max(1, min(int(give.get('count', 1)), 20))):
                ed.new[ed.new_key()] = {'base': give['key'], 'cell': ckey, 'p': ahead, 's': 1.0}
    path = os.path.join(data_dir, PLAY_PLUGIN)
    if os.path.exists(path):
        os.remove(path)                             # (last time's, left behind: always ours)
    # (a regular plugin, not a light one: inside Whiterun the game ignored everything a light test plugin put there,
    # ground and placed things alike, 28 Nov 2026, while Whiterun Expansion, a regular .esp, works)
    w = espwrite.Writer(gd, ed, PLAY_PLUGIN, data_dir, light=False, author='Skyforge',
                        description='Play here: made by Skyforge for one start, removed when the game closes.')
    w.facegen_play = True                           # (its faces are taken away with it, what they covered put back)
    if cell is not None and not edid:
        edid = 'SkyforgePlayHere'
        w.rename_cells[cell] = edid
    try:
        w.write()
    except espwrite.CantSave as e:
        raise CantPlay(str(e))
    FACEGEN_MADE.extend(getattr(w, 'facegen_files', []))
    PLAY_MADE.update({k: f & 0xFFFFFF for k, f in (getattr(w, 'made', None) or {}).items()})
    return edid


FACEGEN_MADE = []       # [(path, its old copy or None)]: the play plugin's FaceGen, for start() to take away after
PLAY_MADE = {}          # {'+' thing key: its form ID in the play plugin, without the load-order byte}: the live link
                        # finds the things placed before Play by these


# ---------- through a Mod Organizer 2 profile's layers, MO2 not needed (vfsplay.py) ----------

def vfs_folder():
    return os.path.join(home.HOME, 'cache', 'play-vfs')


def root_record():
    return os.path.join(home.HOME, 'cache', 'play-root.json')


def root_links_place(linked):
    """Root Builder's programs and libraries put in the game folder for one run, as Root Builder does: a hard link
    (a copy across drives), only where the game folder has no file of that name; each written down first
    (play-root.json) and taken away by root_links_remove when the game has closed (or at the next start)."""
    import shutil
    made = []
    rec = root_record()
    os.makedirs(os.path.dirname(rec), exist_ok=True)
    for dst, src in sorted(linked.items()):
        if os.path.lexists(dst):
            continue
        new_dirs, d = [], os.path.dirname(dst)
        while d and not os.path.isdir(d):
            new_dirs.append(d)
            d = os.path.dirname(d)
        made.append({'path': dst, 'src': src, 'dirs': new_dirs})
        home.write_json(rec, {'made': made})              # (written down before it exists: never left unknown)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
        st = os.stat(dst)
        made[-1].update(size=st.st_size, mtime=st.st_mtime)
        home.write_json(rec, {'made': made})
    return made


def root_links_remove():
    """Takes away what root_links_place put in the game folder: only files still as they were made (same size and
    time), so nothing anyone changed or replaced since is touched; folders it made, once empty."""
    rec = root_record()
    try:
        with open(rec, encoding='utf-8') as f:
            made = json.load(f).get('made') or []
    except (OSError, ValueError):
        return []
    left, dirs = [], []
    for m in made:
        p = m.get('path')
        dirs += m.get('dirs') or []
        try:
            st = os.stat(p)
        except OSError:
            continue
        if 'size' in m:
            ours = st.st_size == m['size'] and abs(st.st_mtime - m.get('mtime', 0)) < 2
        else:                               # (stopped while making it: ours if it is still its Root file's copy)
            try:
                ours = os.path.samefile(p, m['src']) or os.path.getsize(m['src']) == st.st_size
            except OSError:
                ours = False
        if not ours:
            continue                        # (changed or replaced since: someone else's now, left alone)
        try:
            os.remove(p)
        except OSError:
            left.append(m)                  # (held open: tried again next time)
    for d in sorted(set(dirs), key=len, reverse=True):
        try:
            os.rmdir(d)                     # (only an empty folder it made: anything put in it since keeps it)
        except OSError:
            pass
    if left:
        home.write_json(rec, {'made': left})
    else:
        try:
            os.remove(rec)
        except OSError:
            pass
    return left


def start_vfs(gd, data_dir, lo, exe, active=None, active_path=None, mode='here', cell=None, p=None, give=None,
              options=None, unsaved=None):
    """Start Skyrim with a MO2 profile's mods (lo, a mo2.Loadout) laid over Data by usvfs, as MO2 would, without MO2:
    exe = one of the instance's configured executables ({title, binary, arguments, cwd}: SKSE, the game…). What
    Play here adds (the play plugin and what comes with it, the profile's plugins.txt with it switched on, the start
    settings in a copy of SkyrimCustom.ini) is laid on from a folder of Skyforge's own: nothing of the user's,
    the game's or MO2's is written, and nothing needs putting back. Returns {via, console, saved, unsaved}."""
    import shutil
    import subprocess
    import sys
    import vfsplay
    if STATE['running'] or game_running():
        raise CantPlay('Skyrim is running already: close it first.')
    need_steam(data_dir)
    usvfs = vfsplay.find_usvfs(lo.instance)
    if not usvfs:
        raise CantPlay('Mod Organizer 2\'s usvfs_x64.dll wasn\'t found beside it: Skyforge uses it to lay the '
                       'profile\'s mods over the game.')
    no_game_check(exe.get('binary') if exe else None, game_dir(data_dir))
    root_links_remove()                     # (an earlier run's, if Skyforge closed before the game did)
    _lay_root, root_linked, _roots = vfsplay.root_plan(lo, game_dir(data_dir))
    have = {os.path.normcase(d) for d in root_linked}
    if not exe or not (os.path.isfile(exe.get('binary', '')) or os.path.normcase(exe.get('binary', '')) in have):
        raise CantPlay('The program to start (%s) isn\'t there.' % ((exe or {}).get('binary') or 'none chosen'))
    options = options or {}
    base = vfs_folder()
    for old in (os.listdir(base) if os.path.isdir(base) else ()):      # (earlier starts' leftovers)
        shutil.rmtree(os.path.join(base, old), ignore_errors=True)
    work = os.path.join(base, time.strftime('%Y%m%d-%H%M%S'))
    mine = os.path.join(work, 'Data')
    os.makedirs(mine, exist_ok=True)
    on, console, keys = [], [], {}
    extra = []
    if active and active_path and os.path.isfile(active_path):
        extra.append((active_path, os.path.join(data_dir, active)))     # (wherever it's saved: Data or a mod)
        on.append(active)
    del FACEGEN_MADE[:]
    PLAY_MADE.clear()
    if mode == 'here':
        edid = play_plugin(gd, mine, cell, p, give, unsaved)
        on.append(PLAY_PLUGIN)
        keys, console = start_settings(edid, options)
    elif unsaved:
        play_plugin(gd, mine, unsaved=unsaved)
        on.append(PLAY_PLUGIN)
    _live(mine, [])                              # (the live link, when on: gone with this run's folder)
    # (the profile's plugins.txt with these switched on WHERE THEY ARE, added at the end only when missing, as MO2 has
    # it: a tester, 6 Dec 2026, saw distant trees only when MO2 started the game. Moving the active file to the end
    # had changed its load-order slot, so tree LOD (runtime form IDs) and which plugin wins differed from MO2's)
    prof = os.path.join(lo.folder, 'plugins.txt')
    lines = (_read(prof) or b'').decode('utf-8', 'replace').splitlines()
    want = {n.lower(): n for n in on}
    kept = []
    for ln in lines:
        name = ln.strip().lstrip('*')
        if name.lower() in want:
            kept.append('*' + name)
            want.pop(name.lower())
        else:
            kept.append(ln)
    lines = kept + ['*' + n for n in on if n.lower() in want]
    ptxt = os.path.join(work, 'plugins.txt')
    with open(ptxt, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    my_games = hostos.my_games(data_dir)
    custom = None
    if keys:
        import mo2
        local = str(mo2.read_ini(os.path.join(lo.folder, 'settings.ini')).get('General', {}).get('LocalSettings', 'false')).lower() == 'true'
        # (a copy of the Skyrim.ini the profile hands the game, with the start cell: the game takes sStartingCell
        # only from Skyrim.ini; from SkyrimCustom.ini it sat on the title screen, 1 Dec 2026)
        src = hostos.ci_join(lo.folder, 'skyrim.ini') if local else os.path.join(my_games, 'Skyrim.ini')
        custom = os.path.join(work, 'Skyrim.ini')
        if os.path.isfile(src):
            shutil.copy2(src, custom)
        _set_ini(keys, custom)
    links = vfsplay.links(lo, data_dir, hostos.local_appdata(data_dir), my_games, extra, ptxt, custom)
    links.append((mine, data_dir, vfsplay.LINKFLAG_RECURSIVE, True))      # (what Play here made: on top of all)
    job = {'usvfs': usvfs, 'name': 'skyforge-play-%d' % os.getpid(), 'links': links, 'exe': exe['binary'],
           'args': exe.get('arguments') or '', 'cwd': exe.get('cwd') or os.path.dirname(exe['binary']),
           'status': os.path.join(work, 'status.json')}
    jp = os.path.join(work, 'job.json')
    home.write_json(jp, job)
    root_links_place(root_linked)
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'DETACHED_PROCESS', 0)
    try:
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vfsplay.py'), jp],
                         creationflags=flags, cwd=work)
    except OSError:
        root_links_remove()
        raise
    got = {}
    t0 = time.time()
    while time.time() - t0 < 30:
        try:
            with open(job['status'], encoding='utf-8') as f:
                got = json.load(f)
        except (OSError, ValueError):
            got = {}
        if got.get('state') in ('running', 'done', 'error'):
            break
        time.sleep(0.2)
    if got.get('state') == 'error':
        root_links_remove()
        raise CantPlay('Skyrim didn\'t start: ' + got.get('error', ''))
    if got.get('state') not in ('running', 'done'):
        root_links_remove()
        raise CantPlay('Skyrim didn\'t start within 30 seconds (the helper that lays the mods said nothing).')
    STATE.update(running=True, phase='starting', started=time.time())

    def watch():                            # (running until the helper says the game and its children are gone)
        while True:
            try:
                with open(job['status'], encoding='utf-8') as f:
                    if json.load(f).get('state') in ('done', 'error'):
                        break
            except (OSError, ValueError):
                pass
            time.sleep(2)
        for _i in range(10):                # (the game's last process may hold a library a moment longer)
            if not root_links_remove():
                break
            time.sleep(1)
        STATE.update(running=False, phase='')
    threading.Thread(target=watch, daemon=True).start()
    return {'via': '%s with %s (its mods laid over the game, as MO2 does%s)'
                   % (exe['title'], lo.title, ', Root Builder\'s Root folders too' if _roots else ''),
            'saved': bool(options.get('save')) and mode == 'here', 'unsaved': bool(unsaved), 'console': console,
            'laid': None}


# ---------- Play through an MO2 profile: MO2's own start ----------
# (the owner, 1 Dec 2026: "just make it work. work CORRECTLY". Skyforge's own imitation of MO2's layers (start_vfs)
# had never been run with Skyrim and hung on the title screen; MO2 2.5's command line starts a program of an instance
# and profile itself: `ModOrganizer.exe -i <instance> -p <profile> run -e <executable>`, the same start as MO2's Run
# button, so Steam, SKSE and the layers are MO2's own. What Play here adds goes where MO2 lays it: the play plugin
# (and its SEQ, voices, FaceGen) into the instance's overwrite folder, which is always on top; the profile's plugins.txt
# and loadorder.txt with the active file and the play plugin switched on; the start cell in the INI MO2 hands the game
# (the profile's own with local INIs, else My Games). Each file is written down and backed up before anything
# changes (play-restore.json), and put back once both the game and MO2 have closed (MO2 writes its lists as it closes).

def mo2_program(instance):
    """ModOrganizer.exe of the user's MO2 (the folder its usvfs library is in), or None."""
    import vfsplay
    d = vfsplay.find_usvfs(instance)
    p = os.path.join(d, 'ModOrganizer.exe') if d else None
    return p if p and os.path.isfile(p) else None


def mo2_command(prog, lo, exe):
    """The command line that has MO2 start exe of profile lo: a portable instance (its ModOrganizer.ini beside the
    program) is MO2's own, so it isn't named; another one is named by its folder's name, as MO2 names them."""
    cmd = [prog]
    if os.path.normcase(os.path.normpath(lo.instance.folder)) != os.path.normcase(os.path.normpath(os.path.dirname(prog))):
        cmd += ['-i', lo.instance.name]
    return cmd + ['-p', lo.profile, 'run', '-e', exe['title']]


def _profile_ini(lo):
    """The Skyrim.ini MO2 hands the game for this profile: the profile's own when it keeps its INIs, else My Games'."""
    import mo2
    local = str(mo2.read_ini(os.path.join(lo.folder, 'settings.ini')).get('General', {}).get('LocalSettings', 'false')).lower() == 'true'
    return hostos.ci_join(lo.folder, 'Skyrim.ini') if local else ini_path()


def _list_on(path, on, star):
    """A plugins.txt (star) or loadorder.txt with these plugins switched on / listed, added at the end when missing."""
    lines = (_read(path) or b'').decode('utf-8', 'replace').splitlines()
    want = {n.lower(): n for n in on}
    out = []
    for ln in lines:
        name = ln.strip().lstrip('*')
        if name.lower() in want:
            out.append(('*' if star else '') + name)
            want.pop(name.lower())
        else:
            out.append(ln)
    out += [('*' if star else '') + n for n in on if n.lower() in want]
    home.write_text(path, '\n'.join(out) + '\n', newline='\r\n')


def start_mo2(gd, data_dir, lo, exe, active=None, active_path=None, mode='here', cell=None, p=None, give=None,
              options=None, unsaved=None):
    """Start Skyrim through MO2 itself with profile lo (a mo2.Loadout) and its executable exe ({title, binary…}),
    Play here's additions laid where MO2 lays them and put back afterwards. Returns {via, console, saved, unsaved}."""
    import tempfile
    import mo2
    if STATE['running'] or game_running():
        raise CantPlay('Skyrim is running already: close it first.')
    if mo2.mo2_running():
        raise CantPlay('Mod Organizer 2 is open: close it, then press Play again. Skyforge starts the game through MO2 '
                       'itself, and an MO2 already open wouldn\'t see the test plugin (and would write its lists over '
                       'the ones put back).')
    if not exe:
        raise CantPlay('Choose the program to start in Play options (%s has none set up).' % lo.title)
    no_game_check(exe.get('binary'), game_dir(data_dir))
    need_steam(data_dir)
    prog = mo2_program(lo.instance)
    if not prog:
        raise CantPlay('Mod Organizer 2\'s program (ModOrganizer.exe) wasn\'t found: Skyforge starts the game through it.')
    if os.path.exists(RESTORE):
        restore()
    options = options or {}
    stage = tempfile.mkdtemp(prefix='skyforge-play-')
    try:
        on, keys, console = [], {}, []
        if active and active_path and os.path.isfile(active_path):
            # (MO2 shows the game a plugin only from Data or a mod switched on in the profile: else the game would
            # start without the one being worked on)
            where = os.path.normcase(os.path.dirname(os.path.abspath(active_path)))
            seen = [os.path.normcase(os.path.abspath(data_dir)), os.path.normcase(os.path.abspath(lo.instance.overwrite_dir))]
            seen += [os.path.normcase(os.path.join(lo.instance.mods_dir, m['name'])) for m in lo.modlist if m['on']]
            if where not in seen:
                raise CantPlay('%s is in a mod that isn\'t switched on in %s (%s): switch it on in MO2, then press Play '
                               'again.' % (active, lo.title, os.path.basename(os.path.dirname(active_path))))
            on.append(active)
        del FACEGEN_MADE[:]
        PLAY_MADE.clear()
        if mode == 'here':
            edid = play_plugin(gd, stage, cell, p, give, unsaved)
            on.append(PLAY_PLUGIN)
            keys, console = start_settings(edid, options)
        elif unsaved:
            play_plugin(gd, stage, unsaved=unsaved)
            on.append(PLAY_PLUGIN)
        _live(stage, [])                         # (the live link, when on: copied into overwrite with the rest)
        # (what will change, written down before any of it does)
        files = [os.path.join(lo.folder, 'plugins.txt'), os.path.join(lo.folder, 'loadorder.txt')]
        if keys:
            files.append(_profile_ini(lo))
        folder = os.path.join(home.BACKUPS, 'play', 'mo2')
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder, exist_ok=True)
        keep = {'mo2': True, 'when': time.time(), 'files': [], 'made': [], 'putback': [], 'root': lo.instance.overwrite_dir}
        for n, path in enumerate(files):
            b = _read(path)
            bk = os.path.join(folder, 'file%d' % n)
            if b is not None:
                with open(bk, 'wb') as f:
                    f.write(b)
            keep['files'].append({'path': path, 'had': b is not None, 'backup': bk})
        moves = []
        for root, _d, names in os.walk(stage):
            for nm in names:
                src = os.path.join(root, nm)
                dest = os.path.join(lo.instance.overwrite_dir, os.path.relpath(src, stage))
                if os.path.exists(dest):
                    bk = os.path.join(folder, 'over%d' % len(keep['putback']))
                    shutil.copy2(dest, bk)
                    keep['putback'].append([dest, bk])
                else:
                    keep['made'].append(dest)
                moves.append((src, dest))
        home.write_json(RESTORE, keep, None)
        # (now the changes)
        for src, dest in moves:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(src, dest)
        if on:
            _list_on(files[0], on, True)
            _list_on(files[1], on, False)
        if keys:
            _set_ini(keys, files[2])
        cmd = mo2_command(prog, lo, exe)
        subprocess.Popen(cmd, cwd=os.path.dirname(prog), creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
    except Exception:
        restore()
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    STATE.update(running=True, phase='starting', started=time.time(), mo2_started=True)
    threading.Thread(target=_watch_mo2, daemon=True).start()
    return {'via': '%s, started by Mod Organizer 2 (%s)' % (exe['title'], lo.title),
            'saved': bool(options.get('save')) and mode == 'here', 'unsaved': bool(unsaved), 'console': console,
            'laid': None}


def _watch_mo2():
    """Wait for the game to start and close, then for MO2 to close too (it writes its lists as it closes), then put
    everything back. MO2 not seen to start the game within three minutes: put back at once."""
    import mo2
    t0 = time.time()
    STATE['phase'] = 'starting'
    while time.time() - t0 < 180 and not game_running():
        time.sleep(2)
    if game_running():
        STATE['phase'] = 'running'
        while game_running():
            time.sleep(3)
    STATE['phase'] = 'closing'
    # (MO2 started for Play may stay open after the game closes (a tester, 5 Dec 2026: "when I close the game,
    # Skyforge still detects that MO2 still running"), holding the plugin so Save couldn't replace it, and nothing was
    # put back. Given 20 s to close by itself, then asked to close as its window's X does (no force: it writes its
    # lists as it closes). Only this MO2: Play refuses to start while MO2 is already open.)
    t1 = time.time()
    while mo2.mo2_running() and time.time() - t1 < 20:
        time.sleep(2)
    if mo2.mo2_running():
        close_play_mo2()
    while mo2.mo2_running():
        time.sleep(2)
    restore()


def close_play_mo2(wait=30):
    """Ask the Mod Organizer that Play started to close (its windows' close, as a click on X: MO2 saves its lists),
    once the game has closed. True when it's gone."""
    import mo2
    if game_running() or not STATE.get('mo2_started') or not mo2.mo2_running():
        return not mo2.mo2_running()
    try:
        subprocess.run(['taskkill', '/IM', 'ModOrganizer.exe'], capture_output=True, timeout=15,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return False
    t0 = time.time()
    while mo2.mo2_running() and time.time() - t0 < wait:
        time.sleep(1)
    return not mo2.mo2_running()

def _watch():
    """Wait for the game to start and then to close; then put everything back."""
    t0 = time.time()
    STATE['phase'] = 'starting'
    while time.time() - t0 < 180 and not game_running():
        time.sleep(2)
    if game_running():
        STATE['phase'] = 'running'
        while game_running():
            time.sleep(3)
    restore()


LIVE_LAY = None      # (liveserve.lay, set when the server binds it: the live link's DLL + key file for this run)


def _live(folder, made, dirs=None):
    """The live link's files into a Data folder (or a staging folder that becomes one) when it's switched on; what's
    made is added to `made` (taken away after). A file of that name that isn't Skyforge's leaves the link off for this
    run (said in STATE['live']), never refuses the game."""
    STATE['live'] = None
    if LIVE_LAY is None:
        return
    try:
        made.extend(LIVE_LAY(folder, dirs))
    except (ValueError, OSError) as e:
        STATE['live'] = str(e)


def start_settings(edid, options):
    """What Play here tells the game: (SkyrimCustom.ini [General] keys, console lines for the player to type). A new
    character: the game's own developer setting starts a new game in that cell, past the title screen and the opening
    (sStartingCell, at the cell's arrival marker the play plugin put at the spot). A saved one, the toggles and the
    hour: Skyrim has no start-up command that runs (SkyrimSE.exe 1.7.104 reads sStartingConsoleCommand only while
    shutting down: docs/exe-research.md), so they are lines to type in the game's console."""
    lines = []
    keys = {}
    if options.get('save'):
        lines.append('coc ' + edid)
    else:
        keys['sStartingCell'] = edid
    lines += [TOGGLES[k] for k in ('god', 'unseen', 'noclip', 'noai', 'map') if options.get(k)]
    if options.get('hour') not in (None, ''):
        lines.append('set gamehour to %s' % float(options['hour']))
    return keys, lines


def facegen_made(data_dir, made):
    """The play plugin's FaceGen into made (its own forms' folders whole, files it put in other plugins' folders one
    by one); returns [(path, old copy)] for files it wrote over, to put back."""
    import facegen
    putback = []
    for path, old in FACEGEN_MADE:
        if old:
            putback.append([path, old])
        else:
            made.append(path)
    for rel in (facegen.FACEGEOM, facegen.FACETINT):
        folder = os.path.join(data_dir, os.path.dirname(rel % (PLAY_PLUGIN, 0)))
        if os.path.isdir(folder):
            made.append(folder)
    return putback


def _note_laid(record):
    """Write down the extra folders' files about to be laid into Data (before any is), to take away after."""
    with open(RESTORE, encoding='utf-8') as f:
        keep = json.load(f)
    keep['laid'] = record
    home.write_json(RESTORE, keep, None)


def start(gd, data_dir, active, mode, cell=None, p=None, give=None, options=None, unsaved=None, lay=None):
    """mode: 'here' (Play here, maybe giving), or 'open' (Open in game). unsaved: the edits not saved yet, played from
    the play plugin. lay: extra data folders (a datafolders.Folders) to lay into Data for this game. Returns {via,
    saved, unsaved, laid}."""
    if STATE['running'] or game_running():
        raise CantPlay('Skyrim is running already: close it first.')
    if os.path.exists(RESTORE):
        restore()
    gdir = game_dir(data_dir)
    if launch_plan(gdir, data_dir)[0] == 'skse':
        need_steam(data_dir)
    options = options or {}
    made = []
    _keep(made, gdir, data_dir)                  # (nothing's changed yet: what's there now is what goes back)
    del FACEGEN_MADE[:]
    PLAY_MADE.clear()
    laid = None
    try:
        if lay is not None:
            import datafolders
            STATE['phase'] = 'laying'
            try:
                laid = datafolders.lay(lay, _note_laid)
            except ValueError as e:
                raise CantPlay(str(e))
        on = [active] if active and os.path.exists(os.path.join(data_dir, active)) else []
        if on:
            # (its own masters that aren't the game's switched on first: a mod's data master such as MyMod_Data.esm
            # from an extra data folder, off or missing in plugins.txt, left the game without it; 6 Dec 2026)
            on = [m for m in _masters_of(gd, active) if os.path.exists(os.path.join(data_dir, m))] + on
        command = ''
        console = []
        seq = hostos.ci_join(data_dir, os.path.join('SEQ', gamedata.seq_name(PLAY_PLUGIN)))
        if mode != 'here' and unsaved:
            play_plugin(gd, data_dir, unsaved=unsaved)
            made.append(os.path.join(data_dir, PLAY_PLUGIN))
            on.append(PLAY_PLUGIN)
        if mode == 'here':
            edid = play_plugin(gd, data_dir, cell, p, give, unsaved)
            made.append(os.path.join(data_dir, PLAY_PLUGIN))
            on.append(PLAY_PLUGIN)
            # (no start-up command and no batch file any more: the game runs sStartingConsoleCommand only as it shuts
            # down, so a `coc` there fired into the exit; what can't be set before the game starts is for the player
            # to type in the console)
            keys, console = start_settings(edid, options)
            command = keys
        # (made with the play plugin, taken away with it: its quests' SEQ file, its lines' silent voice files. These
        # checks once sat above the start lines and swallowed them: no voice folder, no start cell; 28 Nov 2026)
        if os.path.exists(seq):
            made.append(seq)
        voice = hostos.ci_join(data_dir, os.path.join('Sound', 'Voice', PLAY_PLUGIN))
        if os.path.isdir(voice):
            made.append(voice)
        dirs = []
        _live(data_dir, made, dirs)              # (the live link, when on: docs/live-link.md)
        putback = facegen_made(data_dir, made)
        with open(RESTORE, encoding='utf-8') as f:
            keep = json.load(f)                     # (as _note_laid left it)
        keep['made'] = made
        keep['dirs'] = dirs                      # (folders made for them: taken away once empty)
        keep['putback'] = putback
        home.write_json(RESTORE, keep, None)
        _set_plugins(on)
        if command:
            _set_ini(command)
        via = launch(gdir, data_dir)
    except Exception:
        restore()
        raise
    STATE.update(running=True, phase='starting', started=time.time())
    threading.Thread(target=_watch, daemon=True).start()
    return {'via': via, 'saved': bool(options.get('save')) and mode == 'here', 'unsaved': bool(unsaved),
            'console': console,
            'laid': {'files': len(laid['laid']), 'copied': laid['copied']} if laid else None}

"""Play here, Open in game, Give it to me: starting Skyrim where you're working.

No scripts, and no start-up command: SkyrimSE.exe 1.7.104 reads sStartingConsoleCommand only in its shutdown routine
(docs/exe-research.md, 30 Nov 2026), so a `coc` there fired as the game closed. Play here writes:
- Skyforge Play.esp (a regular plugin), beside your plugin in Data: the edits you haven't saved yet (a test copy: your plugin
  isn't touched until you Save), the open cell's arrival marker (COCMarkerHeading) moved to the spot you chose, or one
  added there; an outside cell without an editor ID gets one, so `coc` can find it; for Give it to me, the item lying
  where you arrive.
- SkyrimCustom.ini [General] (read after Skyrim.ini, its keys win; Skyrim.ini itself is never touched): a new
  character: sStartingCell=<cell> (the game's developer setting: a new game starts in that cell, at its arrival
  marker, past the title screen and the opening; works, 28 Nov 2026). The file is put back as it was, or taken away
  if there was none.
- A saved character, the toggles (tgm, tdetect, tcl, tai, tmm 1) and the hour: console lines handed back to the page
  for the player to type (start()'s 'console').
- plugins.txt with your plugin and the play plugin on.
- With extra data folders (File › Data › Folders…): their files laid into Data for this one game, as junctions
  and hard links (datafolders.lay), whatever of Data's own they cover set aside; taken away again after (datafolders.take_back).
Then it starts the game: through skse64_loader.exe when the SKSE there matches the game's version, else Steam.
When the game closes, SkyrimCustom.ini and plugins.txt are put back exactly as they were and the files above removed.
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
    # (SkyrimCustom.ini is what Play here changes now; Skyrim.ini is no longer touched, so not put back either: a
    # change the player makes in the game's own settings meanwhile stays)
    keep = {'custom': custom_ini_path(), 'plugins': plugins_txt(), 'made': paths_made}
    folder = os.path.join(home.BACKUPS, 'play')
    os.makedirs(folder, exist_ok=True)
    for k in ('custom', 'plugins'):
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
        elif k == 'custom' and not keep.get(k + '_had') and os.path.exists(keep[k]):
            try:
                os.remove(keep[k])                  # (there was none before: the one Play here made goes)
            except OSError:
                pass
    for p in keep.get('made', []):
        try:
            if os.path.isdir(p):
                shutil.rmtree(p)                    # (only ever a folder of the play plugin's own)
            else:
                os.remove(p)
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
    if os.path.exists(RESTORE) and not game_running():
        restore()


# ---------- writing the start ----------

def _set_ini(keys, path=None):
    """[General] keys set (added when missing) in SkyrimCustom.ini, which the game reads after Skyrim.ini and lets
    win over it, so the owner's own Skyrim.ini is never touched: {'sStartingCell': 'WhiterunBanneredMare', ...}."""
    path = path or custom_ini_path()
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
    return edid


FACEGEN_MADE = []       # [(path, its old copy or None)]: the play plugin's FaceGen, for start() to take away after


# ---------- through a Mod Organizer 2 profile's layers, MO2 not needed (vfsplay.py) ----------

def vfs_folder():
    return os.path.join(home.HOME, 'cache', 'play-vfs')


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
    if not exe or not os.path.isfile(exe.get('binary', '')):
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
    if mode == 'here':
        edid = play_plugin(gd, mine, cell, p, give, unsaved)
        on.append(PLAY_PLUGIN)
        keys, console = start_settings(edid, options)
    elif unsaved:
        play_plugin(gd, mine, unsaved=unsaved)
        on.append(PLAY_PLUGIN)
    # (the profile's plugins.txt with these switched on at the end)
    prof = os.path.join(lo.folder, 'plugins.txt')
    lines = (_read(prof) or b'').decode('utf-8', 'replace').splitlines()
    lines = [ln for ln in lines if ln.strip().lstrip('*').lower() not in {n.lower() for n in on}]
    lines += ['*' + n for n in on]
    ptxt = os.path.join(work, 'plugins.txt')
    with open(ptxt, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    my_games = hostos.my_games(data_dir)
    custom = None
    if keys:
        import mo2
        local = str(mo2.read_ini(os.path.join(lo.folder, 'settings.ini')).get('General', {}).get('LocalSettings', 'false')).lower() == 'true'
        src = os.path.join(lo.folder, 'skyrimcustom.ini') if local else os.path.join(my_games, 'SkyrimCustom.ini')
        custom = os.path.join(work, 'SkyrimCustom.ini')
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
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'DETACHED_PROCESS', 0)
    subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vfsplay.py'), jp],
                     creationflags=flags, cwd=work)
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
        raise CantPlay('Skyrim didn\'t start: ' + got.get('error', ''))
    if got.get('state') not in ('running', 'done'):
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
        STATE.update(running=False, phase='')
    threading.Thread(target=watch, daemon=True).start()
    return {'via': '%s with %s (its mods laid over the game, as MO2 does)' % (exe['title'], lo.title),
            'saved': bool(options.get('save')) and mode == 'here', 'unsaved': bool(unsaved), 'console': console,
            'laid': None}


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
        putback = facegen_made(data_dir, made)
        with open(RESTORE, encoding='utf-8') as f:
            keep = json.load(f)                     # (as _note_laid left it)
        keep['made'] = made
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

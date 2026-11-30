"""Skyforge's server: the game's data over HTTP for the page in web/ (http://127.0.0.1:8781/).

Laid out the way the Creation Kit works: File > Data chooses which plugins load and which one is the
active file; the Cell View lists places, the Object Window lists the game's records by kind, the Render Window
draws a place in 3D. This first draft reads and shows; editing and Save come next.

Python standard library only. Run: py -3 app/server.py [--port N] [--no-browser]"""
import json
import math
import os
import re
import subprocess
import shutil
import struct
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import actors
import bsa
import dds
import edits
import espwrite
import gamedata
import schema
import condfuncs
import scripts
import release
import health
import clean
import fragments
import copy
import vmad
import refprops
import markers
import fidmap
import gamesettings
import loadorder
import storymanager
import esl
import mo2
import datafolders
import navmesh
import navgen
import navgame
import mcpserver
import views
import voice
import sound
import survey
import dungeon
import dunlearn
import dunshell
import dunprove
import furnish
import usage
import useinfo
import pngio
import home
import hostos
import land
import localize
import prefabs          # (prefabs, static collections, merged meshes: prefabs.py, madeforms.py)
import madeforms
import takeapart         # (Take apart: a static collection or merged mesh back into its pieces)
import nif
import lodserve
import outside
import playtest
import refinfo
import cellprops
import rooms
import tes4
import updatemod
from version import VERSION

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
PORT = 8781

GD = None                   # gamedata.GameData of what's loaded
ACTIVE = None               # the active file's name (the plugin edits go into), or None
ED = edits.Edits()          # what's changed since the last Save
STATE = {'loading': False, 'error': '', 'progress': ''}
_lock = threading.RLock()
_meshes = {}
_actors = {}

ACTORS = {'NPC_'}
views.bind(sys.modules[__name__])          # (views.py: dialogue views, region objects, previews)
import landserve  # noqa: E402
landserve.bind(sys.modules[__name__])      # (landserve.py: land generation and shaping)
import patchserve  # noqa: E402  (File › Make patch, File › Merge another plugin in: bound before main)
import checkmod  # noqa: E402
checkmod.bind(sys.modules[__name__])       # (checkmod.py: Check my mod, Overridden by)
import townserve  # noqa: E402
townserve.bind(sys.modules[__name__])      # (townserve.py: New town and Populate, on landserve's routes)
import houseserve  # noqa: E402
houseserve.bind(sys.modules[__name__])     # (houseserve.py: New house, on landserve's routes)
import merchants  # noqa: E402  (right-click a person › Merchant…: bound before main)
import faceserve  # noqa: E402
faceserve.bind(sys.modules[__name__])      # (faceserve.py: the Face window, sculpting, face presets)
import gameplay  # noqa: E402
gameplay.bind(sys.modules[__name__])       # (gameplay.py: Tools › Gameplay: skills, magic, arms and armour)
# The Object Window's tree, as the Creation Kit groups records (a subset to start with)
OBJECT_TREE = [
    ('Actors', [('Actor', 'NPC_'), ('Class', 'CLAS'), ('Faction', 'FACT'), ('Race', 'RACE'), ('Package', 'PACK'),
                ('Perk', 'PERK'), ('Body Part Data', 'BPTD'), ('Leveled Character', 'LVLN'),
                ('Idle Animation', 'IDLE'), ('Combat Style', 'CSTY'), ('Eyes', 'EYES'), ('Movement Type', 'MOVT')]),
    ('Audio', [('Sound Descriptor', 'SNDR'), ('Sound Marker', 'SOUN'), ('Music Type', 'MUSC'),
               ('Music Track', 'MUST'), ('Sound Category', 'SNCT'), ('Sound Output Model', 'SOPM'),
               ('Acoustic Space', 'ASPC'), ('Reverb Parameters', 'REVB')]),
    ('Character', [('Quest', 'QUST'), ('Dialogue Branch', 'DLBR'), ('Scene', 'SCEN'), ('Topic', 'DIAL'),
                   ('Relationship', 'RELA'), ('Association Type', 'ASTP'), ('Actor Value', 'AVIF'),
                   ('Voice Type', 'VTYP'),
                   ('SM Event Node', 'SMEN'), ('SM Branch Node', 'SMBN'), ('SM Quest Node', 'SMQN')]),
    ('Items', [('Ammo', 'AMMO'), ('Armor', 'ARMO'), ('Armor Addon', 'ARMA'), ('Book', 'BOOK'),
               ('Constructible Object', 'COBJ'), ('Ingredient', 'INGR'), ('Key', 'KEYM'),
               ('Leveled Item', 'LVLI'), ('Misc. Item', 'MISC'), ('Potion', 'ALCH'), ('Scroll', 'SCRL'),
               ('Soul Gem', 'SLGM'), ('Weapon', 'WEAP')]),
    ('Magic', [('Magic Effect', 'MGEF'), ('Spell', 'SPEL'), ('Shout', 'SHOU'), ('Word of Power', 'WOOP'),
               ('Object Effect', 'ENCH'), ('Leveled Spell', 'LVSP')]),
    ('Miscellaneous', [('Global', 'GLOB'), ('Keyword', 'KYWD'), ('Message', 'MESG'), ('Form List', 'FLST'),
                       ('Game Setting', 'GMST'), ('Load Screen', 'LSCR'), ('Outfit', 'OTFT'), ('Color', 'CLFM'),
                       ('Location Ref Type', 'LCRT'), ('Action', 'AACT'), ('Animation Object', 'ANIO'),
                       ('Collision Layer', 'COLL'), ('Material Type', 'MATT'), ('Footstep', 'FSTP'),
                       ('Footstep Set', 'FSTS')]),
    ('Special Effect', [('Art Object', 'ARTO'), ('Explosion', 'EXPL'), ('Hazard', 'HAZD'),
                        ('Image Space', 'IMGS'), ('Projectile', 'PROJ'), ('Visual Effect', 'RFCT'),
                        ('Effect Shader', 'EFSH'), ('Imagespace Modifier', 'IMAD'), ('Addon Node', 'ADDN'),
                        ('Debris', 'DEBR'), ('Dual Cast Data', 'DUAL'), ('Impact', 'IPCT'), ('Impact Data Set', 'IPDS'),
                        ('Camera Shot', 'CAMS'), ('Camera Path', 'CPTH'), ('Shader Particle Geometry', 'SPGD'),
                        ('Volumetric Lighting', 'VOLI'), ('Material Object', 'MATO')]),
    ('World Data', [('Climate', 'CLMT'), ('Encounter Zone', 'ECZN'), ('Lighting Template', 'LGTM'),
                    ('Location', 'LCTN'), ('Region', 'REGN'), ('Weather', 'WTHR'), ('Worldspace', 'WRLD'),
                    ('Landscape Texture', 'LTEX'), ('Water', 'WATR')]),
    ('WorldObjects', [('Activator', 'ACTI'), ('Container', 'CONT'), ('Door', 'DOOR'), ('Flora', 'FLOR'),
                      ('Furniture', 'FURN'), ('Grass', 'GRAS'), ('Light', 'LIGH'), ('Movable Static', 'MSTT'),
                      ('Static', 'STAT'), ('Static Collection', 'SCOL'), ('Talking Activator', 'TACT'),
                      ('Tree', 'TREE'), ('Texture Set', 'TXST'), ('Idle Marker', 'IDLM')]),
]


# ---------- File > Data ----------

def plugins_txt_path():
    return playtest.plugins_txt()           # (Linux: inside the game's Proton prefix)


def plugins_txt():
    """The game's own list of plugins: [(name, switched on)], in its order (a '*' marks one that's on)."""
    out = []
    try:
        with open(plugins_txt_path(), encoding='utf-8', errors='replace') as f:
            for ln in f:
                ln = ln.strip()
                if not ln or ln.startswith('#'):
                    continue
                out.append((ln.lstrip('*'), ln.startswith('*')))
    except OSError:
        pass
    return out


# ---------- where plugins come from: Skyrim's Data folder, or a Mod Organizer 2 profile (mo2.py) ----------
# (File > Data's "Load from". Started from MO2, its virtual folder is in this process and Data already shows the mods:
# then the plain Data folder is right and the choice isn't offered.)
LOADOUT = None          # the mo2.Loadout being worked in, made again at each load (a Save adds files), or None
LOADED_SOURCE = None    # File > Data's source when what's loaded was loaded (source_choice()): kept in recovery copies


def _settings():
    try:
        with open(home.SETTINGS, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _saved_folders():
    """File › Data's extra folders as last listed (kept while another source is chosen): {list, write, on}."""
    f = _settings().get('folders')
    if not isinstance(f, dict):
        return {'list': [], 'write': None, 'on': False}
    return {'list': [x for x in f.get('list') or [] if isinstance(x, str)],
            'write': f.get('write') if isinstance(f.get('write'), str) else None, 'on': bool(f.get('on'))}


def source_choice():
    """What File > Data loads from: {'folder', 'profile'} of an MO2 profile, {'folders': [...], 'write'} for Data
    with extra folders over it (datafolders.py), or None for Skyrim's Data folder alone."""
    if mo2.under_mo2():
        return None
    f = _saved_folders()
    if f['on']:
        return {'folders': f['list'], 'write': f['write']}
    s = _settings().get('mo2')
    return s if isinstance(s, dict) and s.get('folder') and s.get('profile') else None


def set_source(choice, folders=None):
    """choice: an MO2 profile {folder, profile}, or None for Data. folders: {list, write} instead, for Data with extra
    folders: each new one checked (datafolders.check: laid out as Data, not inside another), refused with why; an
    empty list: Data alone."""
    s = _settings()
    kept = _saved_folders()
    if folders is not None:
        data_dir = gamedata.find_data_dir()
        old = {os.path.normcase(os.path.normpath(x)) for x in kept['list']}
        lst = []
        for p in folders.get('list') or []:
            if not isinstance(p, str):
                continue
            if os.path.normcase(os.path.normpath(p.strip().strip('"'))) in old:
                lst.append(os.path.normpath(p.strip().strip('"')))       # (listed before: kept even if it's gone now)
                continue
            got = datafolders.check(p, data_dir, lst)
            if not got['ok']:
                raise ValueError('%s: %s' % (got['path'], got['why']))
            lst.append(got['path'])
        write = folders.get('write') or None
        if write and os.path.normcase(os.path.normpath(write)) not in \
                {os.path.normcase(x) for x in lst + ([data_dir] if data_dir else [])}:
            write = None
        # (File › Data › Data folders: a list emptied there is Skyrim's Data folder alone, nothing kept)
        if lst:
            s['folders'] = {'list': lst, 'write': os.path.normpath(write) if write else None, 'on': True}
        else:
            s.pop('folders', None)
        s.pop('mo2', None)
    else:
        if choice:
            mo2.open_loadout(choice['folder'], choice['profile'])        # (refused here if it can't be read)
            s['mo2'] = {'folder': choice['folder'], 'profile': choice['profile']}
        else:
            s.pop('mo2', None)
        if kept['list'] or kept['write']:
            s['folders'] = dict(kept, on=False)
        else:
            s.pop('folders', None)
    home.write_json(home.SETTINGS, s)


def _folders_state():
    """For the page: with extra folders, where a new plugin goes ({n, write}); else None."""
    lo = LOADOUT
    if not lo or lo.kind != 'folders':
        return None
    return {'n': len(lo.folders), 'write': lo.label(lo.write) if lo.write else 'Data folder'}


def _last():
    """(plugins, active file) loaded last time, for the next start; ([], None) the first time: the game and DLC."""
    s = _settings().get('last') or {}
    plugins = [p for p in s.get('plugins', []) if isinstance(p, str)]
    return plugins, s.get('active') if isinstance(s.get('active'), str) else None


def current_loadout():
    """The chosen MO2 profile or extra folders read afresh (a Save may have added a file), or None for Data alone."""
    c = source_choice()
    if not c:
        return None
    if 'folders' in c:
        return datafolders.Folders(gamedata.find_data_dir(), c['folders'], c['write'], plugins_txt())
    try:
        return mo2.open_loadout(c['folder'], c['profile'])
    except (OSError, ValueError) as e:
        print('MO2 profile not read, Data folder used: %s' % e, flush=True)
        return None


def plugin_path(name, lo='current'):
    """Where a plugin's file is (its mod folder through MO2, else Data), or None when there's none."""
    lo = LOADOUT if lo == 'current' else lo
    if lo:
        return lo.plugin_path(name)
    p = os.path.join(gamedata.find_data_dir(), name)
    return p if os.path.isfile(p) else None


def script_place():
    """Where a plugin's scripts go through MO2 (scripts.PLACE), or None for the Data folder: the active plugin's own
    folder (its mod, or Data when it's there), a new plugin's mods\\<stem> (made, with its meta.ini, when a script is
    first written), MO2's overwrite while no plugin is named, as MO2 itself keeps what a program it ran wrote. Read
    under it: the profile's layers, highest priority first."""
    lo = LOADOUT or current_loadout()
    if not lo:
        return None
    name = (ACTIVE or NEW_NAME) if LOADOUT else None
    layers = [(n, f) for n, f in reversed(lo.layers())]
    place = {'data': lo.data_dir, 'layers': layers, 'make': None}
    p = lo.plugin_path(name) if name else None
    if lo.kind == 'folders':
        # (extra folders: the plugin's own folder, else the one new plugins go into: Data, or the folder marked; a
        # marked one that's gone: refused when a script is written)
        if p:
            root = os.path.dirname(p)
        else:
            try:
                root = lo.new_home()
            except ValueError as e:
                root, why = lo.data_dir, str(e)

                def refuse():
                    raise ValueError(why)
                place['make'] = refuse
        place.update(root=root, label=lo.label(root))
        return place
    if p:
        root = os.path.dirname(p)
        label = 'Data' if os.path.normcase(root) == os.path.normcase(lo.data_dir) else 'mods\\' + os.path.basename(root)
    elif name:
        stem = os.path.splitext(name)[0].strip().rstrip('.')
        root, label = os.path.join(lo.instance.mods_dir, stem), 'mods\\' + stem
        place['make'] = lambda: mo2.new_mod_folder(lo, name, lists=False)
    else:
        root, label = lo.instance.overwrite_dir, 'overwrite'
    place.update(root=root, label=label)
    return place


scripts.PLACE = script_place


def source_summary(lo='current'):
    lo = (LOADOUT or current_loadout()) if lo == 'current' else lo
    kind = lo.kind if lo else None
    saved = _saved_folders()
    return {'mo2': lo.summary() if kind == 'mo2' else None, 'folders': lo.summary() if kind == 'folders' else None,
            'saved_folders': {'list': saved['list'], 'write': saved['write']}, 'data': gamedata.find_data_dir(),
            'choices': mo2.choices(), 'under_mo2': mo2.under_mo2(), 'chosen': source_choice(), 'note': mo2.unavailable()}


def data_files(data_dir, lo='current'):
    """Every plugin the game could load, as the Data dialog lists it: masters first in the game's order, then the
    rest as the load order has them (plugins.txt, or the MO2 profile's), then any it doesn't mention."""
    lo = (LOADOUT or current_loadout()) if lo == 'current' else lo
    # (the game and its DLC are always loaded, as nearly every mod needs them; the Creation Club plugins the game
    # also loads by itself are listed first but chosen like any other: ticked, a mod gets them as masters, and the
    # people without them couldn't use it. A tester, 28 Nov 2026: "all the creation club ... cant be unchecked")
    official = [n.lower() for n in gamedata.official_plugins(data_dir)]
    locked = {n.lower() for n in gamedata.OFFICIAL}
    if lo:
        names = dict(lo.plugin_files())
        listed = lo.listed()
    else:
        names = {n.lower(): n for n in os.listdir(data_dir) if n.lower().endswith(('.esm', '.esp', '.esl'))}
        listed = plugins_txt()
    on = {n.lower(): o for n, o in listed}
    order = official + [n.lower() for n, _o in listed] + sorted(names)
    out = []
    loaded = set(GD.names) if GD else set()
    for low in dict.fromkeys(order):
        if low not in names:
            continue
        name = names[low]
        path = lo.plugin_path(name) if lo else os.path.join(data_dir, name)
        try:
            p = tes4.PluginFile(path)
            h, light, master, localized = p.header, p.light, p.master, p.localized
            # (the size of the file as opened: started from Mod Organizer 2, a plugin that lives only in a mod folder
            # opens through MO2's virtual Data but os.path.getsize looked for it in the real Data and stopped the
            # whole load (a tester's log, 30 Nov 2026: FileNotFoundError for Unofficial Skyrim Special Edition Patch))
            size = len(p.mm)
            p.close()
        except (OSError, ValueError, struct.error) as e:
            out.append({'name': name, 'error': str(e)})
            continue
        out.append({'name': name, 'official': low in locked, 'cc': low in official and low not in locked,
                    'on': low in official or on.get(low, False),
                    'master': master, 'light': light, 'localized': localized, 'masters': h['masters'],
                    'author': h['author'], 'description': h['description'], 'version': h['version'],
                    'loaded': low in loaded, 'active': bool(ACTIVE and ACTIVE.lower() == low),
                    'size': size, 'path': path, 'mod': lo.who(low) if lo else None})
    # masters before plugins, as the game loads them
    return [x for x in out if x.get('master')] + [x for x in out if not x.get('master')]


def load(names, active=None):
    """Load these plugins (their masters added, in Data dialog order) with one as the active file. In the
    background: STATE says how it goes."""
    global GD, ACTIVE, ED, LOADOUT, LOADED_SOURCE
    data_dir = gamedata.find_data_dir()
    src = source_choice()
    lo = current_loadout()
    if lo:
        data_dir = lo.data_dir or data_dir
    want = {n.lower() for n in names}
    if active:
        want.add(active.lower())
    files = data_files(data_dir, lo)
    by = {f['name'].lower(): f for f in files}
    if active and active.lower() not in by and active.lower() not in (NEW_NAME or '').lower():
        active = None                   # (a remembered active file that's gone: nothing active)
    stack = list(want)
    while stack:                    # (a plugin's masters come along with it)
        f = by.get(stack.pop())
        for m in (f or {}).get('masters', []):
            if m.lower() not in want:
                want.add(m.lower())
                stack.append(m.lower())
    chosen = [f for f in files if f['name'].lower() in want or f.get('official')]
    order = [f['path'] if lo else f['name'] for f in chosen if 'error' not in f]
    STATE.update(loading=True, error='', progress='Loading %d files' % len(order) + (' from MO2 (%s)' % lo.title if lo and lo.kind == 'mo2' else ' with extra folders' if lo else ''))
    try:
        t = time.time()
        gd = gamedata.GameData(data_dir, order)
        gd.view = lo                    # (loose files and archives through the profile's mods, or the extra folders, too)
        with _lock:
            GD, ACTIVE, LOADOUT, LOADED_SOURCE = gd, active, lo, (json.loads(json.dumps(src)) if src else None)
            ED = edits.Edits()
            _meshes.clear()
            _actors.clear()
            _landtex.clear()
        STATE.update(progress='Loaded %d files, %d forms in %.0fs' % (len(order), len(gd.forms), time.time() - t))
        # (what's loaded and the active file, loaded again at the next start, as MWWS reopens the last mod)
        try:
            s = _settings()
            s['last'] = {'plugins': [f['name'] for f in chosen if not f.get('official')], 'active': active}
            if active:                  # (File › Open recent: the last ten active files, each with what was loaded)
                rec = [r for r in s.get('recent', []) if isinstance(r, dict) and (r.get('active') or '').lower() != active.lower()]
                s['recent'] = ([dict(s['last'], when=time.time())] + rec)[:10]
            home.write_json(home.SETTINGS, s)
        except OSError:
            pass
    except Exception as e:
        traceback.print_exc()
        STATE.update(error=str(e))
    finally:
        STATE['loading'] = False
    # (the editor IDs and type counts gathered now, not on the first Duplicate: a few seconds over a million forms)
    if GD is not None:
        _edid_taken('')
        object_tree()
        _said_index()                       # (who says what: the Dialogue card's lines)
        globals()['DOOR_DATA'] = None
        _door_data()                        # (which doors suit which rooms, for Door to…)
        _types()                            # (records by type, for lists and search boxes)
        perk_entry_points()                 # (the perk sheet's entry points, learned from the game's perks)
        usage.start(GD)                     # (Use info: who points at what, gathered in a thread of its own)


# ---------- Learn from the game: the interiors' survey (survey.py) as its own low-priority process ----------
_SURVEY = {'proc': None, 'data': None, 'name': None}


def _survey_skip():
    """The plugin being made: left out of what's learnt."""
    return ACTIVE or NEW_NAME


def _survey_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'survey-job.json'), os.path.join(folder, 'survey-status.json')


def survey_status():
    """{state: none | running | ready | error, done, total, what}: learnt already for this load order, or how far."""
    folder, _job, status = _survey_files()
    if os.path.isfile(os.path.join(folder, survey.cache_name(GD, _survey_skip()))):
        return {'state': 'ready'}
    p = _SURVEY['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write: the last one read)
        st = dict(_SURVEY.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _SURVEY['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'The survey stopped (code %s).' % p.returncode}
    return st


def survey_start():
    """Start learning (once a load order; nothing happens if it's learnt or learning already)."""
    st = survey_status()
    if st['state'] == 'ready' or (st['state'] == 'running' and _SURVEY['proc'] is not None and _SURVEY['proc'].poll() is None):
        return st
    folder, job, status = _survey_files()
    os.makedirs(folder, exist_ok=True)
    lo = LOADOUT
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'data': GD.data_dir, 'plugins': [x.path for x in GD.plugins], 'skip': _survey_skip(),
                   'mo2': lo.spec() if lo else None, 'out': folder, 'status': status}, fh)
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _SURVEY['last'] = None
    _SURVEY['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'survey.py'), job],
                                       creationflags=flags, stdout=subprocess.DEVNULL,
                                       stderr=open(os.path.join(folder, 'survey-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'}


def survey_data():
    """What was learnt, for the generators (read once, kept), or None while it isn't learnt yet."""
    folder = _survey_files()[0]
    name = survey.cache_name(GD, _survey_skip())
    if _SURVEY['name'] != name:
        _SURVEY['data'] = survey.cached(GD, folder, _survey_skip())
        _SURVEY['name'] = name if _SURVEY['data'] is not None else None
    return _SURVEY['data']


# ---------- Update an old mod (updatemod.py): its own low-priority process, like the survey; no game needed ----------
_OLDMOD = {'proc': None, 'last': None}


def _oldmod_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'oldmod-job.json'), os.path.join(folder, 'oldmod-status.json')


def _oldmod_out():
    return os.path.join(home.HOME, 'updated')


def oldmod_status():
    """{state: none | running | done | error, done, total, what, report}: the last update asked for in this run."""
    p = _OLDMOD['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(_oldmod_files()[2], encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write, or not started yet: the last one read)
        st = dict(_OLDMOD.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _OLDMOD['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'It stopped (code %s): the log is cache/oldmod-log.txt.' % p.returncode}
        if _OLDMOD.get('stopped'):
            st = {'state': 'stopped'}
    return st


def oldmod_start(body):
    path = str(body.get('path') or '').strip().strip('"')
    if not path:
        raise ValueError('Paste the old mod\'s folder or .zip first.')
    st = oldmod_status()
    if st['state'] == 'running':
        raise ValueError('An update is running already: wait for it, or stop it.')
    updatemod.Source(path).close()            # (refused here, in a sentence, when it can't be read)
    folder, job, status = _oldmod_files()
    os.makedirs(folder, exist_ok=True)
    with open(job, 'w', encoding='utf-8') as fh:
        json.dump({'path': path, 'out': _oldmod_out(), 'zip': body.get('zip', True) is not False,
                   'game_data': gamedata.find_data_dir(), 'status': status}, fh)
    if os.path.isfile(status):
        os.remove(status)
    s = _settings()
    s['oldmods'] = [path] + [x for x in s.get('oldmods', []) if isinstance(x, str) and x.lower() != path.lower()][:5]
    home.write_json(home.SETTINGS, s)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _OLDMOD.update(last=None, stopped=False)
    _OLDMOD['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'updatemod.py'), job],
                                       creationflags=flags, stdout=subprocess.DEVNULL,
                                       stderr=open(os.path.join(folder, 'oldmod-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Reading the mod'}


def _stop_helpers():
    """Skyforge's own background helpers (survey, dungeon learner and provers, land and town learners) stopped, each
    with whatever it started (the survey runs shares of its own): Save's last resort when the plugin is still held.
    They start again when next needed. Returns how many were running."""
    procs = [_SURVEY.get('proc'), _DUN.get('proc')] + list(_DUN.get('prover') or [])
    for mod in ('landserve', 'townserve', 'houseserve'):
        m = sys.modules.get(mod)
        if m is not None and getattr(m, '_LEARN', None):
            procs.append(m._LEARN.get('proc'))
    n = 0
    for p in procs:
        if p is None or p.poll() is not None:
            continue
        n += 1
        try:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, timeout=15,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            else:
                p.terminate()
            p.wait(10)
        except (OSError, subprocess.SubprocessError):
            pass
    _DUN['prover'] = None
    if n:
        print('Save: stopped %d background helper%s holding the plugin' % (n, '' if n == 1 else 's'), flush=True)
    return n


def _finish(w):
    """A Writer's finish(); if the plugin is held open, Skyforge's own helpers stopped (they once were the holders:
    testers, 30 Nov 2026) and once more. Else the message stands: another program has it."""
    try:
        return w.finish()
    except espwrite.CantSave as e:
        if 'held open' not in str(e) or not _stop_helpers():
            raise
        return w.finish()


def oldmod_stop():
    p = _OLDMOD['proc']
    if p is not None and p.poll() is None:
        _OLDMOD['stopped'] = True
        p.terminate()
        p.wait(10)
    return oldmod_status()


def oldmod_found():
    """The old mods asked for before (the paths typed or pasted into the dialog), to pick again."""
    recent = [x for x in _settings().get('oldmods', []) if isinstance(x, str) and os.path.exists(x)]
    return {'recent': [{'name': updatemod.mod_name(x), 'path': x} for x in recent], 'out': _oldmod_out()}


def oldmod_show(body):
    """The result in File Explorer: the report or the zip selected in its folder (only Skyforge's updated folder)."""
    path = os.path.normpath(str(body.get('path') or ''))
    if not path or not updatemod._inside(path, _oldmod_out()) or not os.path.exists(path):
        raise ValueError('That isn\'t one of Skyforge\'s updated mods.')
    if os.name == 'nt':
        subprocess.Popen(['explorer', '/select,', path] if os.path.isfile(path) else ['explorer', path])
    else:
        hostos.detached(['xdg-open', os.path.dirname(path) if os.path.isfile(path) else path])
    return {'shown': path}


# ---------- Furnish this room (furnish.py, from what the survey learnt) ----------
_FURN = {'geo': None, 'kinds': None}


def _obnd(bkey):
    """A base's footprint box (OBND: x1 y1 z1 x2 y2 z2), or None."""
    try:
        f = GD.fields(_base_fid(bkey))
    except (KeyError, ValueError):
        return None
    b = f.get('OBND')
    return struct.unpack('<6h', b) if b and len(b) == 12 else None


def _cell_kind(cell_key, sv):
    """The kind of place a cell is (its location's LocType keywords), else the kind most built from its kit."""
    things = cell(cell_key)['things'] if cell_key.startswith('+C') else cell_things(GD.from_key(cell_key))
    if not cell_key.startswith('+C'):
        own = sv['places'].get(cell_key)
        if own and own['kind'] != 'none':
            return own['kind']
    kit = {}
    for t in things:
        m = survey._norm(t.get('model'))
        if t.get('type') in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS):
            f = m.rsplit('\\', 1)[0]
            kit[f] = kit.get(f, 0) + 1
    best, score = None, 0
    for kind, cn in sv['contents'].items():
        if kind == 'none':
            continue
        sc = sum(n * cn['kits'].get(f, 0) / float(cn['cells']) for f, n in kit.items())
        if sc > score:
            best, score = kind, sc
    return best


def _furnish_cell_owner(cell_key):
    """The cell's owner ({key, name}) from its properties, or None."""
    try:
        o = cellprops.current(GD, ED, cell_key).get('owner')
    except (KeyError, ValueError):
        return None
    return {'key': o, 'name': _label(o)} if o else None


def furnish_kinds(cell_key, at=None):
    """{ready, kinds: [{kind, label, cells, owned, rented}], suggested, owner, navmesh}: the kinds of place learnt,
    commonest first (owned: the game's places of the kind own things; rented: an innkeeper rents a bed out); the
    cell's owner (what Furnish offers to own things); whether the cell has a navmesh now ('game', 'yours' or None)."""
    sv = survey_data()
    if sv is None:
        return {'ready': False, 'kinds': [], 'suggested': None}
    kinds = sorted(((k, cn) for k, cn in sv['contents'].items() if cn['cells'] >= 2), key=lambda kv: -kv[1]['cells'])
    out = [{'kind': k, 'label': furnish.kind_label(k), 'cells': cn['cells'],
            'owned': cn.get('owner_cells', 0) >= 0.5 * cn['cells'],
            'rented': (cn.get('rented') or {}).get('n', 0) >= max(2, 0.3 * cn['cells'])} for k, cn in kinds]
    nav = None
    if cell_key:
        nav = 'yours' if ('~' + cell_key) in ED.nav else \
            'game' if not cell_key.startswith('+C') and _nav_game(cell_key) else None
    suggested = _cell_kind(cell_key, sv) if cell_key else None
    room = dungeon_room_at(cell_key, at) if cell_key and at else None
    if room and room.get('cell') and _known_cell(room['cell']):
        # (a New dungeon's room: the kind of place its section came from in the game)
        suggested = _cell_kind(room['cell'], sv) or suggested
    return {'ready': True, 'kinds': out, 'suggested': suggested, 'room': room and {'id': room['id'], 'label': room['label']},
            'owner': _furnish_cell_owner(cell_key) if cell_key else None, 'navmesh': nav}


def furnish_room(body):
    """{cell, point: [x, y, z], kind, fullness: sparse | normal | full, seed, owner, navmesh}: the room round the point
    furnished as that kind of place is in the game, with its lights; what the game's places of the kind own owned by
    owner (a faction or a person's key; none: public), an inn's rented bed too; with navmesh, the cell's navmesh made
    again round what's placed (the game's own replaced). All one Undo. {keys, counts, area, covered, owned, rented
    (the rented bed's key), navmesh (stats, or why not), edits}."""
    sv = survey_data()
    if sv is None:
        raise ValueError('Skyforge hasn\'t learnt from the game yet (Tools \u203a Learn from the game).')
    ck = body['cell']
    if not ck.startswith('+C') and GD.from_key(ck) not in GD.interiors:
        raise ValueError('Furnish works inside: open an interior.')
    things = cell(ck)['things'] if ck.startswith('+C') else cell_things(GD.from_key(ck))
    if _FURN['geo'] is None or _FURN['geo'].gd is not GD:
        _FURN['geo'] = survey.Geometry(GD)

    def type_of(b):
        try:
            return GD.describe(_base_fid(b))[0]
        except (KeyError, ValueError):
            return ''

    def model_of(b):
        try:
            return GD.describe(_base_fid(b))[3]
        except (KeyError, ValueError):
            return ''
    def edid_of(b):
        try:
            return GD.edid(_base_fid(b))
        except (KeyError, ValueError):
            return ''
    owner = body.get('owner') or None
    if owner and _rec_type(owner) not in ('FACT', 'NPC_'):
        raise ValueError('An owner is a faction or a person.')
    got = furnish.plan(things, body['point'], body['kind'], sv, _FURN['geo'], _obnd, type_of, model_of,
                       body.get('fullness', 'normal'), int(body.get('seed', 0)), edid_of)
    if not got['items']:
        raise ValueError('Nothing fitted in that room.')
    # (as the game does it: a cell with an owner owns what's in it, so when the owner picked is the cell's own, only
    # the exceptions get an owner of their own: the inn's rented bed. Another owner (or a cell without one): each
    # thing the game's places own gets it.)
    co = _furnish_cell_owner(ck)
    by_cell = bool(owner and co and co['key'] == owner)
    items = []
    for it in got['items']:
        it = dict(it)
        if owner and it.get('owned') and (not by_cell or it.get('rented')):
            it['props'] = {'owner': {'owner': owner, 'rank': None}}
        items.append(it)
    label = 'Furnish (%s, %d things)' % (furnish.kind_label(body['kind']), len(items))
    placed = place({'cell': ck, 'items': items, 'label': label})
    out = dict(placed, counts=got['counts'], area=got['area'], covered=got['covered'],
               owned=got['owned'] if owner else 0, by_cell=by_cell,
               rented=placed['keys'][got['rented']] if owner and got['rented'] is not None else None)
    if body.get('navmesh'):
        # (the navmesh made again round what's now there, in the same Undo as the things)
        try:
            nav = navmesh_generate({'cell': ck, 'replace': True})
            if nav.get('edits'):
                ED.merge_last(2, label)
                out['navmesh'] = nav['stats']
                out['edits'] = ED.summary()
            else:
                out['navmesh'] = {'why': nav.get('why') or 'Only previewed.'}
        except (ValueError, KeyError) as e:
            out['navmesh'] = {'why': str(e)}
    return out


# ---------- New dungeon (dunlearn.py learns the game's dungeons as sections; dungeon.py joins them) ----------
# Learning runs as its own low-priority process like the survey (a few minutes, once a load order); a layout is
# made in a thread (GET /api/dungeon/plan says how far, then what it made: the rooms for the preview); Make puts
# the one previewed into a new interior as one Undo.
_DUN = {'proc': None, 'last': None, 'name': None, 'data': None, 'job': None, 'shapes': None, 'prover': None,
        'prover_name': None}


def _dun_files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'dunsec-job.json'), os.path.join(folder, 'dunsec-status.json')


def _dun_data():
    """What was learnt (read once a load order, kept), or None."""
    folder = _dun_files()[0]
    name = dunlearn.cache_name(GD, _survey_skip())
    if _DUN['name'] != name:
        _DUN['data'] = dunlearn.cached(GD, folder, _survey_skip())
        _DUN['name'] = name if _DUN['data'] is not None else None
    return _DUN['data']


def dungeon_status():
    """{state: none | learning | ready | error, done, total, what, kits, sizes}: what New dungeon can build from."""
    folder, _job, status = _dun_files()
    if os.path.isfile(os.path.join(folder, dunlearn.cache_name(GD, _survey_skip()))) and _dun_data() is not None:
        return {'state': 'ready', 'kits': dungeon.kits(_DUN['data']), 'sizes': list(dungeon.SIZES),
                'proving': _dun_prover()}
    p = _DUN['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):             # (caught mid-write: the last one read)
        st = dict(_DUN.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _DUN['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'Learning stopped (code %s).' % p.returncode}
    if st.get('state') == 'running':
        st['state'] = 'learning'
    return st


def dungeon_learn():
    """Start learning the game's dungeons (nothing happens if learnt or learning already)."""
    st = dungeon_status()
    if st['state'] in ('ready', 'learning'):
        return st
    folder, job, status = _dun_files()
    os.makedirs(folder, exist_ok=True)
    lo = LOADOUT
    home.write_json(job, {'data': GD.data_dir, 'plugins': [x.path for x in GD.plugins], 'skip': _survey_skip(),
                          'mo2': [lo.instance.folder, lo.profile] if lo else None, 'out': folder, 'status': status})
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _DUN['last'] = None
    _DUN['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dunlearn.py'), job],
                                    creationflags=flags, stdout=subprocess.DEVNULL,
                                    stderr=open(os.path.join(folder, 'dunsec-log.txt'), 'w'))
    return {'state': 'learning', 'done': 0, 'total': 0, 'what': 'Starting'}


PROVERS = 3                 # (background processes walking the learnt joints, at most: each about 1.5 GB)


def _dun_prover():
    """The background walk of the learnt joints (dunprove.py): started once the dungeons are learnt, below normal
    priority, a few processes sharing the pairs, once a load order (each saves as it goes and carries on from there
    next time; each stops when this Skyforge does). {state, done, total} over them all."""
    folder = _dun_files()[0]
    name = dunprove.prove_name(GD, _survey_skip())
    # (as many as there's room for: a core each to spare, and 2 GB free each; never fewer than one)
    free = survey._free_mb()
    n = max(1, min(PROVERS, (os.cpu_count() or 2) // 4, (free // 2048) if free else 1))
    status = [os.path.join(folder, 'dunprove-status-%d.json' % i) for i in range(n)]
    procs = _DUN['prover'] or []
    if _DUN['prover_name'] != name and all(p.poll() is not None for p in procs):
        lo = LOADOUT
        flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
        procs = []
        for i in range(n):
            job = os.path.join(folder, 'dunprove-job-%d.json' % i)
            home.write_json(job, {'data': GD.data_dir, 'plugins': [x.path for x in GD.plugins],
                                  'skip': _survey_skip(), 'mo2': [lo.instance.folder, lo.profile] if lo else None,
                                  'out': folder, 'status': status[i], 'parent': os.getpid(), 'share': i, 'shares': n})
            if os.path.isfile(status[i]):
                os.remove(status[i])
            procs.append(subprocess.Popen(
                [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dunprove.py'), job],
                creationflags=flags, stdout=subprocess.DEVNULL,
                stderr=open(os.path.join(folder, 'dunprove-log-%d.txt' % i), 'w')))
        _DUN['prover'], _DUN['prover_name'] = procs, name
    done = total = 0
    states = []
    for s in status:
        try:
            with open(s, encoding='utf-8') as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            st = {'state': 'running', 'done': 0, 'total': 0}
        states.append(st.get('state'))
        done += st.get('done') or 0
        total += st.get('total') or 0
    state = 'running' if 'running' in states else 'error' if 'error' in states else 'ready'
    return {'state': state, 'done': done, 'total': total}


DUN_OPTS = ('size', 'seed', 'sprawl', 'complexity', 'climb', 'loot', 'danger', 'water', 'contents')


def dungeon_plan(body):
    """Make a layout in a thread: {style, size, seed, sprawl, complexity, climb, loot, danger, water, contents}. Every
    joint is walked for gaps (dungeon.sealed), pairs seen before are remembered. GET dungeon_job() for how far."""
    data = _dun_data()
    if data is None:
        raise ValueError("Skyforge hasn't learnt the game's dungeons yet.")
    style = body.get('style')
    if style not in data['styles']:
        raise ValueError('Skyforge has not learnt that style of dungeon.')
    old = _DUN['job']
    if old and old['state'] == 'working':
        raise ValueError('A layout is being made already.')
    opts = {k: body[k] for k in DUN_OPTS if k in body}
    opts['seed'] = int(opts.get('seed', 0))
    job = {'id': (old['id'] + 1) if old else 1, 'state': 'working', 'done': 0, 'total': 0, 'what': 'Laying it out',
           'style': style, 'opts': opts, 'got': None, 'error': ''}
    _DUN['job'] = job
    gd = GD
    if _DUN['shapes'] is None or _DUN['shapes'].gd is not gd:
        _DUN['shapes'] = dunshell.Shapes(gd)
    shapes = _DUN['shapes']
    verdicts = os.path.join(home.HOME, 'cache', dunlearn.cache_name(gd, _survey_skip()).replace('dunsec-', 'dunjoint-'))
    proven = os.path.join(home.HOME, 'cache', dunprove.prove_name(gd, _survey_skip()))

    def progress(done, total, what):
        job.update(done=done, total=total, what=what)

    def run():
        try:
            job['got'] = dungeon.sealed(gd, data, style, verdicts, progress, shapes, prove_path=proven, **opts)
            job['state'] = 'ready'
        except Exception as e:          # (no layout closed up; a file closed under it by Save)
            job.update(state='error', error=str(e) or type(e).__name__)
    threading.Thread(target=run, name='dungeon-plan', daemon=True).start()
    return dungeon_job()


def dungeon_job():
    """How the layout being made is getting on; when ready, its preview: rooms (outlines, kinds), joints, entrance."""
    job = _DUN['job']
    if not job:
        return {'state': 'none'}
    out = {k: job[k] for k in ('id', 'state', 'done', 'total', 'what', 'error', 'style', 'opts')}
    got = job['got']
    if job['state'] == 'ready' and got:
        out['preview'] = {'rooms': got['rooms'], 'joints': [j['at'] for j in got['joints']], 'entrance': got['entrance'],
                          'water': got['water'], 'counts': got['counts'], 'rooms_n': got['rooms_n'],
                          'checked': got.get('checked', 0)}
    return out


def dungeon_make(body):
    """The previewed layout (job id) into a new interior: the place (its look from the style's commonest cell),
    everything placed, the water height, the rooms kept with the place (so Furnish this room knows them), and with
    contents 'furnish' each room furnished as the kind of place its game cell is. All one Undo. {key, entrance,
    rooms, counts, furnished}."""
    job = _DUN['job']
    if not job or job['state'] != 'ready' or int(body.get('job', 0)) != job['id']:
        raise ValueError('That layout is gone: make it again.')
    got, data = job['got'], _dun_data()
    style = job['style']
    like = next((c for c in dungeon.style_cell(data, style) if _known_cell(c)), None)
    label = data['styles'][style].get('label', 'Dungeon')
    name = (body.get('name') or '').strip() or label
    key = ED.new_place_key()
    rooms_kept = [{k: r[k] for k in ('id', 'kind', 'label', 'kinds', 'rects', 'bounds', 'z', 'mid', 'from', 'cell', 'floor', 'passage')}
                  for r in got['rooms']]
    changes = {key: {'kind': 'interior', 'edid': edid_from(body.get('edid') or name), 'name': name, 'like': like,
                     'dungeon': {'style': style, 'opts': job['opts']}, 'rooms': rooms_kept}}
    n = 0
    for it in got['items']:
        if _base_fid(it['base']) not in GD.forms:
            continue
        changes[ED.new_key()] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']],
                                 's': float(it.get('s', 1.0))}
        n += 1
    title = 'New dungeon: %s (%d rooms)' % (name, got['rooms_n'])
    n0 = len(ED.undo)
    ED.apply(title, changes)
    if got['water'] is not None:
        cell_props_set({'id': key, 'props': {'has_water': True, 'water': got['water']}})
    furnished = []
    if job['opts'].get('contents') == 'furnish' and survey_data() is not None:
        sv = survey_data()
        for r in got['rooms']:
            if r['passage']:
                continue
            kind = (sv['places'].get(r['cell']) or {}).get('kind') if r.get('cell') else None
            kind = kind if kind and kind != 'none' else _cell_kind(r['cell'], sv) if r.get('cell') else None
            if not kind:
                continue
            try:
                furnish_room({'cell': key, 'point': r['floor'], 'kind': kind, 'fullness': 'normal',
                              'seed': job['opts']['seed']})
                furnished.append(r['id'])
            except (ValueError, KeyError):
                pass
    ED.merge_last(len(ED.undo) - n0, title)
    _DUN['job'] = dict(job, state='used')
    return {'key': key, 'entrance': got['entrance'], 'look': got.get('look', 0.0), 'rooms': rooms_kept, 'counts': got['counts'], 'placed': n,
            'furnished': len(furnished), 'edits': ED.summary()}


def dungeon_room_at(cell_key, point):
    """The room of a New dungeon place a point is in ({id, kind, label, from}), or None."""
    pl = ED.places.get(cell_key) or {}
    x, y = point[0], point[1]
    for r in pl.get('rooms') or ():
        if any(a <= x <= c and b <= y <= d for a, b, c, d in r['rects']) and abs(point[2] - r['z']) < 600:
            return r
    return None


def _known_cell(k):
    try:
        return GD.from_key(k) in GD.interiors
    except (KeyError, ValueError):
        return False


# ---------- File menu: Open recent, Close, Earlier versions, Show in folder (after MWWS's File menu) ----------
def file_recent():
    """The active files loaded lately, newest first, that are still there: [{active, plugins, when}]."""
    out = []
    for r in _settings().get('recent', []):
        if isinstance(r, dict) and r.get('active') and plugin_path(r['active']):
            out.append({'active': r['active'], 'plugins': [x for x in r.get('plugins', []) if isinstance(x, str)],
                        'when': r.get('when')})
    return out


_BACKUP = re.compile(r'^(?P<stem>.+) (?P<when>\d{4}-\d\d-\d\d \d{6})(?P<ext>\.es[plm])$', re.I)


def file_versions():
    """The active file's earlier copies kept in backups/ (by Save, Clean, Light, Put back…): [{name, when, size}]."""
    if not ACTIVE:
        return []
    stem, ext = os.path.splitext(ACTIVE)
    out = []
    for folder, _dirs, names in os.walk(home.BACKUPS):
        for n in names:
            m = _BACKUP.match(n)
            if m and m.group('stem').lower() == stem.lower() and m.group('ext').lower() == ext.lower():
                path = os.path.join(folder, n)
                out.append({'name': os.path.relpath(path, home.BACKUPS), 'when': m.group('when'),
                            'size': os.path.getsize(path)})
    out.sort(key=lambda v: v['when'], reverse=True)
    return out


def file_restore(body):
    """Put the active file back to an earlier copy: the file as it is now is kept in backups/ first, then the game
    loads again with it. Refused with unsaved edits (they'd be thrown away) or while Skyrim runs."""
    if not ACTIVE:
        raise ValueError('No active file.')
    if ED:
        raise ValueError('There are unsaved changes: Save or throw them away first.')
    if playtest.game_running():
        raise ValueError('Skyrim is running and holds the plugin open: close it first.')
    want = os.path.normpath(os.path.join(home.BACKUPS, body['name']))
    if not want.startswith(os.path.normpath(home.BACKUPS) + os.sep) or not os.path.isfile(want) \
            or not any(v['name'] == body['name'] for v in file_versions()):
        raise ValueError('That copy isn\'t one of this plugin\'s backups.')
    path = plugin_path(ACTIVE) or os.path.join(GD.data_dir, ACTIVE)
    stem, ext = os.path.splitext(ACTIVE)
    keep = os.path.join(home.BACKUPS, '%s %s%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    low = ACTIVE.lower()
    if low in GD.names:                 # (Windows won't replace a file that's open: let go of it first)
        GD.plugins[GD.names.index(low)].close()
    if os.path.isfile(path):
        shutil.copy2(path, keep)
    shutil.copy2(want, path + '.skyforge-new')
    home.replace(path + '.skyforge-new', path)
    STATE['loading'] = True
    threading.Thread(target=load, args=_last(), daemon=True).start()
    return {'restored': body['name'], 'kept': os.path.basename(keep)}


def file_show():
    """The active file in its folder, in Windows' File Explorer (the user's click)."""
    path = plugin_path(ACTIVE) if ACTIVE else None
    if not path or not os.path.isfile(path):
        raise ValueError('The plugin isn\'t saved yet.')
    if os.name == 'nt':
        subprocess.Popen(['explorer', '/select,', os.path.normpath(path)])
    else:
        hostos.detached(['xdg-open', os.path.dirname(path)])
    return {'shown': path}


# ---------- what the page asks for ----------

def fname(i):
    """Plugin i's file name as it's spelt on disk (GameData.names are lower case, for matching)."""
    return os.path.basename(GD.plugins[i].path)


def state():
    d = gamedata.find_data_dir()
    return {'version': VERSION, 'python': '%d.%d.%d' % sys.version_info[:3],
            'no_game': None if d else {'looked': gamedata.looked_in()},
            'home': home.HOME, 'home_moved': home.MOVED_FROM,
            'edition': hostos.EDITION_NAME.get(hostos.edition(d), 'Steam') if d else None,
            'licensed': any(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(WEB)), n)) for n in ('LICENSE', 'LICENSE.txt')),
            'data': d, 'editable': list(schema.SHOW), 'marker_kinds': markers.KINDS,
            'loaded': [fname(i) for i in range(len(GD.plugins))] if GD else [],
            'active': ACTIVE, 'new_name': None if ACTIVE else NEW_NAME, 'new_light': NEW_LIGHT, 'forms': len(GD.forms) if GD else 0, 'edits': ED.summary(),
            'recovery': recovery_found() if GD and not STATE['loading'] else None,
            'recoveries': recoveries() if GD and not STATE['loading'] else [],
            'mo2': LOADOUT.title if LOADOUT and LOADOUT.kind == 'mo2' else None,     # (through MO2 a plugin is saved as a mod, not into Data)
            'folders': _folders_state(),     # (with extra folders: where a new plugin goes)
            'play': dict(playtest.STATE), **STATE}


def is_marker(btype, edid, model):
    """Editor-only things the game never draws (as the Creation Kit shows with markers switched on): statics named as
    markers, and anything whose mesh is a marker's (furniture markers to sit or lean at, spawn and impact markers)."""
    path = model.lower().replace('/', '\\')
    name = path.rsplit('\\', 1)[-1]
    if btype == 'NPC_':
        return False
    return ('marker' in name or path.startswith('markers\\') or '\\markers\\' in path
            or (btype in ('STAT', 'IDLM', 'TXST') and 'marker' in edid.lower()))


def light_of(fid, rkey=None):
    """A light's radius, colour and flags as the Render Window draws it, with the unsaved changes to its record (or
    to the new record rkey made from it) laid over: a changed light shows at once, not only after Save."""
    data = GD.fields(fid).get('DATA', b'')
    if len(data) < 32:
        return None
    _t, radius, r, g, b, _x, flags = struct.unpack_from('<iIBBBBI', data)
    for ch in (ED.records.get('%' + GD.key(fid)) if ED else None, ED.records.get('%' + rkey) if ED and rkey else None):
        if ch:
            radius, r, g, b, flags = (ch.get('DATA.radius', radius), ch.get('DATA.r', r), ch.get('DATA.g', g),
                                      ch.get('DATA.b', b), ch.get('DATA.flags', flags))
    flags = int(flags or 0)
    return {'radius': radius, 'color': [r, g, b], 'off': bool(flags & 0x20), 'negative': bool(flags & 0x4)}


def thing(key, base, p, s, state='', leads=False, cell=None):
    """A placed thing as the Render Window draws it."""
    btype, edid, name, model = GD.describe(base)
    t = {'key': key, 'bkey': GD.key(base), 'base': edid, 'type': btype, 'name': name,
         'model': GD.model_path(btype, model) if model else '', 'p': [float(v) for v in p], 's': s,
         'marker': is_marker(btype, edid, model), 'state': state}
    if cell:
        t['cell'] = cell
    if model.lower().replace('/', '\\').lstrip('\\').startswith('effects\\'):
        t['fx'] = True                      # (a mesh from the game's effects: birds, smoke, sparks: an Effects thing)
    if btype in ACTORS:
        t['actor'] = True
    if btype == 'LIGH':
        t['light'] = light_of(base)
        if not model:
            t['marker'] = True              # (a light with no lamp: its bulb shows with the markers, as in the Creation Kit)
    if leads:
        t['door'] = True
    if edid in rooms.BASES:
        rooms.annotate(t, GD, ED)       # (room bounds, portals, occlusion planes: drawn as see-through boxes)
    elif not model and btype != 'LIGH' and btype not in ACTORS:
        _meshless_marker(t, key, btype)
    if t['marker'] and 'prim' not in t:
        t['mk'] = markers.kind(btype, edid, model)     # (View › Markers shows or hides each kind on its own)
    return t


def _meshless_marker(t, key, btype):
    """A marker with no mesh of its own, drawn as the Creation Kit does: an idle marker or a sound with its editor
    mesh, a trigger, collision box or sound volume as its primitive box (XPRM; a small box when it has none)."""
    t['marker'] = True
    b = None
    if btype in markers.BOXED and not key.startswith('+'):
        try:
            b = markers.box(GD.fields(GD.from_key(key)))
        except (KeyError, ValueError):
            b = None
    if btype == 'IDLM':
        t['model'] = markers.IDLE_MESH
    elif b:
        t['box'] = b
    elif btype == 'SOUN':
        t['model'] = markers.SOUND_MESH
    else:
        t['box'] = {'b': [32.0, 32.0, 32.0], 'shape': 1, 'color': [0.8, 0.3, 0.2]}


def new_thing(key, e, cell):
    """A reference placed since Save as the Render Window draws it. Its base may be a new record (drawn as the
    record it copies, named as itself); None when that record is gone."""
    b = e['base']
    if not b.startswith('+R'):
        return thing(key, GD.from_key(b), e['p'], e['s'], 'new', bool(e.get('tel')), cell)
    rec = ED.records.get('%' + b)
    if rec is None:
        return None
    t = thing(key, GD.from_key(rec['_from']), e['p'], e['s'], 'new', bool(e.get('tel')), cell)
    t.update(bkey=b, base=rec['EDID'], name=_rec_name(_rfid(b)))
    if rec.get('_model'):                   # (a static collection or merged static: its own made mesh)
        t['model'] = 'meshes\\' + rec['_model']
    return t


def _base_fid(key):
    """The load order's record a base key draws as: itself, or the one a new record copies."""
    return GD.from_key(_new_rec(key)['_from']) if key.startswith('+R') else GD.from_key(key)


def drawable(base):
    btype, _e, _n, model = GD.describe(base)
    return (bool(model) or btype in ACTORS or btype == 'LIGH' or _e in rooms.BASES or btype in ('IDLM', 'SOUN', 'ASPC')
            or btype in ('ACTI', 'STAT'))      # (no mesh: an idle or sound marker's editor mesh, or its primitive box)


def cell_things(fid):
    """The cell's references with the unsaved edits laid over them, and the ones placed since."""
    out = []
    ckey = GD.key(fid)
    for r in GD.refs(fid):
        if r['base'] not in GD.forms or not r['pos'] or not drawable(r['base']):
            continue
        key = GD.key(r['ref'])
        e = ED.refs.get(key)
        if e:
            leads = bool(e['tel']) if 'tel' in e else r['leads']
            t = thing(key, _base_fid(e['base']) if e.get('base') else r['base'], e['p'], e['s'], 'removed' if e.get('removed') else 'moved', leads, ckey)
            if e.get('base', '').startswith('+R'):       # (replaced by a new record: named as itself)
                t.update(bkey=e['base'], base=ED.records['%' + e['base']]['EDID'], name=_rec_name(_rfid(e['base'])))
                if t.get('light'):
                    t['light'] = light_of(_base_fid(e['base']), e['base'])
            out.append(t)
        else:
            out.append(thing(key, r['base'], list(r['pos']) + list(r['rot']), r['scale'], '', r['leads'], ckey))
    for key, e in ED.new.items():
        if e['cell'] == ckey:
            t = new_thing(key, e, ckey)
            if t:
                out.append(t)
    return out


def cell_block(fid):
    """The cells the Render Window shows for a cell: itself, and outside the eight round it."""
    world = GD.ext_cells.get(fid)
    if world is None:
        return [fid]
    x, y = GD.cell_grid(fid)
    grid = GD.grid(world)
    return [fid] + [grid[(x + dx, y + dy)] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    if (dx or dy) and (x + dx, y + dy) in grid]


def cell(key):
    if key.startswith('+C'):
        info = place_info(key)
        things = [t for t in (new_thing(k, e, key) for k, e in ED.new.items() if e['cell'] == key) if t]
        return dict(info, things=things)
    fid = GD.from_key(key)
    things = []
    for c in cell_block(fid):
        things += cell_things(c)
    world = GD.ext_cells.get(fid)
    return {'id': key, 'edid': GD.edid(fid), 'name': GD.name(fid), 'interior': fid in GD.interiors,
            'world': GD.key(world) if world is not None else None, 'things': things}


# ---------- editing (edits.py) and Save (espwrite.py) ----------

def _game_state(key):
    """A reference as the load order has it: its full edit state."""
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    f = GD.plugins[i].fields(rec)
    v = struct.unpack_from('<6f', f['DATA'])
    s = struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0
    return {'p': list(v), 's': s, 'removed': False}


def edit(body):
    """Moves, turns, rescales and removals from the Render Window: [{key, p?, s?, removed?}], one undo step."""
    changes = {}
    for c in body['changes']:
        key = c['key']
        cur = ED.get(key)
        if key.startswith('+'):
            if cur is None:
                continue
            changes[key] = None if c.get('removed') else dict(cur, p=c.get('p', cur['p']), s=c.get('s', cur['s']))
        else:
            if GD.from_key(key) not in GD.ref_cell:
                raise ValueError('%s is not a placed reference' % key)
            cur = cur or _game_state(key)
            changes[key] = dict(cur, p=c.get('p', cur['p']), s=c.get('s', cur['s']),
                                removed=c.get('removed', cur.get('removed', False)))
    ED.apply(body.get('label', 'Edit'), changes)
    return {'edits': ED.summary()}


def place(body):
    """New references of a base, in the open cell (outside: the grid cell each lands in)."""
    own = body['cell'].startswith('+C')
    own_w = own and '|' in body['cell']
    if own and body['cell'].split('|')[0] not in ED.places:
        raise ValueError('That place is gone (undone or deleted).')
    opened = body['cell'] if own else GD.from_key(body['cell'])
    world = None if own else GD.ext_cells.get(opened)
    changes, keys = {}, []
    for it in body['items']:
        base = _base_fid(it['base'])       # (a new record places as the record it copies is drawn)
        if base not in GD.forms or GD.forms[base][1].tag not in gamedata.MODEL_TYPES | ACTORS:
            raise ValueError('%s can\'t be placed in the world' % it['base'])
        c = opened
        if own_w:
            wk = body['cell'].split('|')[0]
            x0, y0, x1, y1 = own_world_info(wk)['bounds']
            x, y = int(it['p'][0] // GD.CELL_SIZE), int(it['p'][1] // GD.CELL_SIZE)
            if not (x0 <= x <= x1 and y0 <= y <= y1):
                raise ValueError('That\'s past the edge of %s.' % ED.places[wk]['name'])
            c = '%s|%d,%d' % (wk, x, y)
        elif world is not None:
            x, y = int(it['p'][0] // GD.CELL_SIZE), int(it['p'][1] // GD.CELL_SIZE)
            c = GD.grid(world).get((x, y))
            if c is None:
                raise ValueError('There\'s no cell at %d, %d to put it in.' % (x, y))
        k = ED.new_key()
        changes[k] = {'base': it['base'], 'cell': c if own else GD.key(c), 'p': [float(v) for v in it['p']],
                      's': float(it.get('s', 1.0))}
        if it.get('props'):                 # (properties as the Reference card sets them: Furnish's owner)
            changes[k]['props'] = {n: _check_prop(n, v, [k]) for n, v in it['props'].items()}
        keys.append(k)
    ED.apply(body.get('label', 'Place'), changes)
    return {'keys': keys, 'edits': ED.summary()}


def undo_redo(which):
    got = ED.do_undo() if which == 'undo' else ED.do_redo()
    return {'did': got[0] if got else None, 'edits': ED.summary()}


def revert(body):
    """Put references back as the load order has them (and take away new ones): one Undo step."""
    changes = {k: None for k in body['keys'] if ED.get(k) is not None}
    if changes:
        ED.apply(body.get('label', 'Revert'), changes)
    return {'edits': ED.summary(), 'reverted': len(changes)}


# ---------- the Cell properties card (cellprops.py) and room bounds / portals / occlusion planes (rooms.py) ----------

def _label(k):
    try:
        return _rec_name(_rfid(k))
    except (KeyError, ValueError):
        return k


def cell_props(key):
    return cellprops.view(GD, ED, key, _label)


def cell_props_set(body):
    def edid_ok(edid, key):
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', edid):
            raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
        low = edid.lower()
        if not key.startswith('+C') and GD.edid(GD.from_key(key)).lower() == low:
            return                          # (its own editor ID back)
        if _edid_taken(edid) or any(pl.get('edid', '').lower() == low for k, pl in ED.places.items() if k != key) or \
                any((ci.get('edid') or '').lower() == low for k, ci in ED.cellinfo.items() if k != '@' + key):
            raise ValueError('%s is taken.' % edid)
    cellprops.set_props(GD, ED, body, edid_ok)
    return {'edits': ED.summary(), 'cell': cell_props(body['id'])}


def _prim_kind(key):
    e = ED.get(key)
    if key.startswith('+'):
        return rooms.kind_of_base(GD.edid(_base_fid(e['base']))) if e else None
    g = GD.from_key(key)
    if g not in GD.ref_cell:
        return None
    return rooms.kind_of_base(GD.edid(_base_of(key)))


def room_set(body):
    rooms.room_set(GD, ED, body, _game_state, _prim_kind)
    return {'edits': ED.summary()}


# ---------- the recovery copy: unsaved edits kept on disk after every change ----------

RECOVERY = os.path.join(home.HOME, 'recovery.json')


_recovery_waiting = [os.path.exists(RECOVERY)]     # last time's copy, not yet brought back or thrown away


def keep_recovery():
    """After every change: the unsaved edits written beside Skyforge, so a crash or a closed window loses nothing.
    Last time's copy, while the page hasn't answered for it yet, is never written over: it's put in backups/ first."""
    try:
        if _recovery_waiting[0] and os.path.exists(RECOVERY):
            shutil.copy2(RECOVERY, _aside_name())      # (listed on the start card: Unsaved work)
        _recovery_waiting[0] = False
        ed = prefabs.main_edits(ED)        # (an open prefab workspace is never kept: the plugin's edits are)
        if not ed:
            if os.path.exists(RECOVERY):
                os.remove(RECOVERY)
            return
        tmp = RECOVERY + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'active': ACTIVE, 'when': time.time(), 'load': _recovery_load(), 'edits': ed.to_json()}, f)
        home.replace(tmp, RECOVERY)
    except OSError as e:
        print('recovery copy not kept: %s' % e, flush=True)


def drop_recovery(why='thrown'):
    """The recovery copy taken away (edits thrown away on purpose): moved into backups/, never deleted, since a click
    can be a mistake."""
    if os.path.exists(RECOVERY):
        os.makedirs(home.BACKUPS, exist_ok=True)
        home.replace(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-' + why + '.json')))


def recovery_found():
    """Unsaved edits left from last time, while nothing's been changed since: what the page offers to bring back."""
    if ED or not os.path.exists(RECOVERY):
        return None
    try:
        with open(RECOVERY, encoding='utf-8') as f:
            d = json.load(f)
        e = d['edits']
        return {'active': d.get('active'), 'when': d.get('when'),
                'plugin': d.get('active') or (d.get('load') or {}).get('new_name'),
                'changed': len(e.get('refs', {})) + len(e.get('cellinfo', {})) + len(e.get('land', {})) +
                len(e.get('records', {})),
                'new': len(e.get('new', {})) + len(e.get('places', {})) + len(e.get('nav', {}))}
    except (OSError, ValueError, KeyError):
        return None


def recover(body):
    """Bring last time's unsaved edits back (keep) or throw them away. Edits to forms that aren't loaded now are
    left out, and said."""
    global ED
    _recovery_waiting[0] = False
    with open(RECOVERY, encoding='utf-8') as f:
        d = json.load(f)
    # (the copy as it was, kept before anything can write over it: once, things placed in a new interior were left
    # out here and the copy written over, and they were gone; 28 Nov 2026)
    os.makedirs(home.BACKUPS, exist_ok=True)
    shutil.copy2(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-found.json')))
    if not body.get('keep'):
        # (thrown away, but kept in backups/ all the same: a click can be a mistake)
        os.makedirs(home.BACKUPS, exist_ok=True)
        home.replace(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-thrown.json')))
        return {'edits': ED.summary()}
    lost = _bring_back(d, 'Recovered edits')
    keep_recovery()
    return {'edits': ED.summary(), 'lost': lost, 'active': d.get('active')}


def _bring_back(d, label):
    """A kept copy's edits ({edits: …}) made the work in hand, as one Undo named label; what's for forms that aren't
    loaded now is left out. The number left out."""
    global ED
    got = edits.Edits.from_json(d['edits'])
    lost = 0
    for k in list(got.refs):
        try:
            if GD.from_key(k) not in GD.ref_cell:
                raise KeyError(k)
        except (KeyError, ValueError):
            del got.refs[k]
            lost += 1
    for k, e in list(got.new.items()):
        try:
            c = e['cell']
            if c.startswith('+C'):          # (a place of the edits' own: there when it came back with them)
                if c.split('|')[0] not in got.places:
                    raise KeyError(c)
            else:
                GD.from_key(c)
            if not (e['base'].startswith('+R') and '%' + e['base'] in got.records):
                GD.from_key(e['base'])
        except (KeyError, ValueError):
            del got.new[k]
            lost += 1
    got.undo.append((label, {k: None for k in list(got.refs) + list(got.new)}))
    ED = got
    return lost


# ---------- Unsaved work on the start card (after MWWS 3.1.5, 29 Nov 2026: a tester lost an hour's work there) ----------
# Every copy of unsaved work Skyforge holds: last time's (left by a crash, or a close with no answer) and the ones set
# aside in backups/ so a new session's copy wouldn't write over them (recovery-<date>-<time>.json; '-found' ones were
# brought back, '-thrown' ones thrown away: neither is listed). Each remembers what was loaded, so Get it back opens
# that first (the plugins, the active file, or a new plugin not saved yet), then puts the work back as one Undo.
_SET_ASIDE = re.compile(r'^recovery-\d{8}-\d{6}(-\d+)?\.json$')
_THROWN = re.compile(r'^recovery-\d{8}-\d{6}(-\d+)?-thrown\.json$')
THROWN_DAYS = 14            # (thrown-away copies still offered back this long: a click can be a mistake)
_REC_SEEN = {}


def _recovery_load():
    """What's loaded, for Get it back to open again."""
    if GD is None:
        return None
    return {'plugins': [fname(i) for i in range(len(GD.plugins))], 'active': ACTIVE,
            'new_name': None if ACTIVE else NEW_NAME, 'new_light': bool(NEW_LIGHT),
            'source': None if mo2.under_mo2() else LOADED_SOURCE}


def _same_source(a, b):
    """Two File > Data sources the same (paths compared as Windows does)."""
    def norm(s):
        if not isinstance(s, dict):
            return None
        if 'folders' in s:
            return ('folders', tuple(os.path.normcase(os.path.normpath(x)) for x in s.get('folders') or []),
                    os.path.normcase(os.path.normpath(s['write'])) if s.get('write') else None)
        return ('mo2', os.path.normcase(os.path.normpath(s.get('folder') or '')), (s.get('profile') or '').lower())
    return norm(a) == norm(b)


def _source_words(s):
    """A source in words: 'Skyrim's Data folder', 'MO2's profile Default', 'Data and 2 extra folders'."""
    if isinstance(s, dict) and 'folders' in s:
        n = len(s.get('folders') or [])
        return 'Data and %d extra folder%s' % (n, '' if n == 1 else 's')
    if isinstance(s, dict) and s.get('profile'):
        return 'MO2\'s profile %s' % s['profile']
    return 'Skyrim\'s Data folder'


def _recovery_summary(path):
    """{when, plugin, load, changed, new} of a kept copy (read once a version of the file), or None."""
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        if key not in _REC_SEEN:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
            e = d['edits']
            load = d.get('load') or {}
            _REC_SEEN[key] = {'when': d.get('when') or st.st_mtime, 'load': d.get('load'),
                              'plugin': d.get('active') or load.get('new_name'),
                              'changed': len(e.get('refs', {})) + len(e.get('cellinfo', {})) + len(e.get('land', {})) +
                              len(e.get('records', {})),
                              'new': len(e.get('new', {})) + len(e.get('places', {})) + len(e.get('nav', {}))}
        return _REC_SEEN[key]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def recoveries(limit=12):
    """Unsaved work kept on disk, newest first: [{id, when, plugin, changed, new, last}]. The session's own live copy
    isn't one (it's the work in hand)."""
    out = []
    if _recovery_waiting[0] and os.path.exists(RECOVERY):
        s = _recovery_summary(RECOVERY)
        if s and s['changed'] + s['new']:
            out.append(dict(s, id='recovery.json', last=True))
    try:
        names = [n for n in os.listdir(home.BACKUPS) if _SET_ASIDE.match(n)]
    except OSError:
        names = []
    for n in names:
        s = _recovery_summary(os.path.join(home.BACKUPS, n))
        if s and s['changed'] + s['new']:
            out.append(dict(s, id=n, last=False, thrown=False))
    out.sort(key=lambda r: -r['when'])
    out = out[:limit]
    # (thrown away lately: still there to get back, listed after, never thrown "further")
    try:
        thrown = [n for n in os.listdir(home.BACKUPS) if _THROWN.match(n)]
    except OSError:
        thrown = []
    old = time.time() - THROWN_DAYS * 86400
    gone = []
    for n in thrown:
        p = os.path.join(home.BACKUPS, n)
        try:
            if os.path.getmtime(p) < old:
                continue
        except OSError:
            continue
        s = _recovery_summary(p)
        if s and s['changed'] + s['new']:
            gone.append(dict(s, id=n, last=False, thrown=True))
    gone.sort(key=lambda r: -r['when'])
    out += gone[:limit]
    for r in out:
        r.setdefault('thrown', False)
    return [{k: r[k] for k in ('id', 'when', 'plugin', 'changed', 'new', 'last', 'thrown')} for r in out]


def _recovery_path(rid):
    if rid == 'recovery.json':
        return RECOVERY
    if not isinstance(rid, str) or not (_SET_ASIDE.match(rid) or _THROWN.match(rid)):
        raise ValueError('That copy of unsaved work isn\'t one of Skyforge\'s.')
    p = os.path.join(home.BACKUPS, rid)
    if not os.path.isfile(p):
        raise ValueError('That copy of unsaved work is gone.')
    return p


def _aside_name(why=''):
    """A free name in backups/ for a copy set aside (or thrown away, brought back: why)."""
    os.makedirs(home.BACKUPS, exist_ok=True)
    stem = time.strftime('recovery-%Y%m%d-%H%M%S')
    for n in range(100):
        p = os.path.join(home.BACKUPS, stem + ('-%d' % n if n else '') + why + '.json')
        if not os.path.exists(p):
            return p
    return os.path.join(home.BACKUPS, stem + '-%d' % int(time.time() * 1000) + why + '.json')


def _recovery_needs(load):
    """What /api/load needs to open the plugin a copy belongs to, or None when that's what is loaded now."""
    if not load or GD is None:
        return None
    loaded = {fname(i).lower() for i in range(len(GD.plugins))}
    same_active = (load.get('active') or '').lower() == (ACTIVE or '').lower()
    same_new = (load.get('new_name') or '').lower() == ((None if ACTIVE else NEW_NAME) or '').lower()
    have = all(p.lower() in loaded for p in load.get('plugins') or [])
    # (a copy that says where it was loaded from is opened there again; older copies don't say: any source does)
    there = 'source' not in load or mo2.under_mo2() or _same_source(load['source'], LOADED_SOURCE)
    if same_active and same_new and have and there:
        return None
    official = {n.lower() for n in gamedata.official_plugins(gamedata.find_data_dir())}
    need = {'plugins': [p for p in load.get('plugins') or [] if p.lower() not in official], 'active': load.get('active'),
            'new_name': load.get('new_name'), 'new_light': load.get('new_light'),
            'title': load.get('active') or load.get('new_name') or 'what was loaded'}
    if not there:
        need['source'] = load['source']
        need['title'] += ' (through %s)' % _source_words(load['source'])
    return need


def recovery_take(body):
    """{id, keep}: Get it back (keep) or Throw it away. Throwing away moves the copy to backups/ as '-thrown' (never
    deleted). Getting it back needs no unsaved edits now ({error: 'unsaved'}); when the copy belongs to another plugin
    than what's loaded, {load: …} says what to open first (the page loads it and asks again)."""
    rid = body.get('id')
    path = _recovery_path(rid)
    if not body.get('keep'):
        if not _THROWN.match(rid or ''):           # (thrown away already: it stays as it is)
            home.replace(path, _aside_name('-thrown'))
        if rid == 'recovery.json':
            _recovery_waiting[0] = False
        return {'edits': ED.summary(), 'recoveries': recoveries()}
    if ED:
        return {'error': 'unsaved', 'edits': ED.summary()}
    s = _recovery_summary(path) or {}
    need = _recovery_needs(s.get('load'))
    if need and not body.get('here'):
        if rid == 'recovery.json':
            # (loading writes a fresh copy of its own: last time's is set aside first, under the name the page then
            # asks for)
            aside = _aside_name()
            home.replace(RECOVERY, aside)
            _recovery_waiting[0] = False
            rid = os.path.basename(aside)
        return {'load': need, 'id': rid}
    if rid != 'recovery.json':
        # (last time's copy, still unanswered, is set aside first: it stays on the list, never written over)
        if _recovery_waiting[0] and os.path.exists(RECOVERY):
            home.replace(RECOVERY, _aside_name())
        home.replace(path, RECOVERY)
        _recovery_waiting[0] = True
    got = recover({'keep': True})
    got['recoveries'] = recoveries()
    return got


# ---------- Work in progress (a tester, 29 Nov 2026: "save your project … instead of keep exporting the plugin") ----------
# File › Save work in progress…: the unsaved changes written to a file of the user's naming in Skyforge's work folder
# (home/work/<name>.skyforge: the recovery copy's format: when, what was loaded, the edits), the plugin left as it is.
# File › Open work in progress…: opens the plugin it belongs to first when something else is loaded, then puts the work
# back as one Undo. The file stays (it's the user's); × moves it to backups. Skyforge still works like the CK: the
# plugin is written only by Save.
WORK = os.path.join(home.HOME, 'work')
_WIP_NAME = re.compile(r'^[^<>:"/\\|?*\x00-\x1f]{1,80}$')


def _wip_path(name):
    name = (name or '').strip()
    if name.lower().endswith('.skyforge'):
        name = name[:-9]
    if not _WIP_NAME.match(name) or name.strip(' .') != name or name in ('.', '..'):
        raise ValueError('A work-in-progress name is letters, digits, spaces and the like, without \\ / : * ? " < > |.')
    return name, os.path.join(WORK, name + '.skyforge')


def wip_save(body):
    """{name, replace}: the unsaved changes kept in work/<name>.skyforge. {name, path} or {error: 'exists'}."""
    ed = prefabs.main_edits(ED)
    if not ed:
        raise ValueError('There are no unsaved changes to keep.')
    name, path = _wip_path(body.get('name'))
    if os.path.exists(path) and not body.get('replace'):
        return {'error': 'exists', 'name': name}
    os.makedirs(WORK, exist_ok=True)
    if os.path.exists(path):                    # (the one it replaces: kept in backups, never lost)
        os.makedirs(home.BACKUPS, exist_ok=True)
        shutil.copy2(path, os.path.join(home.BACKUPS, time.strftime('work-%Y%m%d-%H%M%S-') + name + '.skyforge'))
    home.write_json(path, {'kind': 'skyforge work in progress', 'version': 1, 'active': ACTIVE, 'when': time.time(),
                           'load': _recovery_load(), 'edits': ed.to_json()}, None)
    return {'name': name, 'path': path}


def wip_list():
    """The work-in-progress files, newest first: [{name, when, plugin, changed, new}]."""
    out = []
    try:
        names = [n for n in os.listdir(WORK) if n.lower().endswith('.skyforge')]
    except OSError:
        names = []
    for n in names:
        s = _recovery_summary(os.path.join(WORK, n))
        if s:
            out.append({'name': n[:-9], 'when': s['when'], 'plugin': s['plugin'], 'changed': s['changed'],
                        'new': s['new']})
    out.sort(key=lambda r: -r['when'])
    return out


def wip_open(body):
    """{name, here}: the work in a file put back as one Undo, the plugin it belongs to opened first ({load} when
    something else is loaded: the page loads it and asks again with here). Refused over unsaved changes in hand."""
    name, path = _wip_path(body.get('name'))
    if not os.path.isfile(path):
        raise ValueError('That work-in-progress file is gone.')
    if ED:
        return {'error': 'unsaved', 'edits': ED.summary()}
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    need = _recovery_needs(d.get('load'))
    if need and not body.get('here'):
        return {'load': need, 'name': name}
    lost = _bring_back(d, 'Opened ' + name)
    return {'edits': ED.summary(), 'lost': lost, 'name': name}


def wip_drop(body):
    """{name}: the file moved to backups (never deleted)."""
    name, path = _wip_path(body.get('name'))
    if os.path.isfile(path):
        os.makedirs(home.BACKUPS, exist_ok=True)
        home.replace(path, os.path.join(home.BACKUPS, time.strftime('work-%Y%m%d-%H%M%S-') + name + '.skyforge'))
    return {'list': wip_list()}


def save(body):
    """Write the edits into the active file (a new one named in body when there's none), then load the game again
    with it. The page's edits start empty after.

    Save As (body['as']): the active file as it now is plus the edits, written under a new name; the old file is
    left as it was and the new one takes its place in what's loaded."""
    global ED
    if body.get('as'):
        return save_as(body)
    global NEW_NAME
    name = ACTIVE or (body.get('name') or '').strip() or NEW_NAME
    if not name:
        raise espwrite.CantSave('Name the new plugin to save into.')
    light_new = not ACTIVE and not body.get('name') and NEW_LIGHT
    if not name.lower().endswith(('.esp', '.esl')):
        name += '.esp'
    if os.path.basename(name) != name or any(ch in name for ch in '<>:"/\\|?*'):
        raise espwrite.CantSave('"%s" isn\'t a file name the game can load.' % name)
    low = name.lower()
    if not ACTIVE and plugin_path(name):
        raise espwrite.CantSave('%s is already there. Choose it as the active file in File > Data to add to it, '
                                'or pick another name.' % name)
    if low in (n.lower() for n in gamedata.official_plugins(gamedata.find_data_dir())):
        raise espwrite.CantSave('%s is one of the game\'s own files.' % name)
    data_dir, new_mod = _save_dir(name)
    w = espwrite.Writer(GD, ED, name, data_dir, light=bool(body.get('light')) or light_new or low.endswith('.esl'),
                        author=body.get('author') or 'Skyforge')
    w.build()
    if low in GD.names:                 # (Windows won't replace a file that's open: let go of it first)
        GD.plugins[GD.names.index(low)].close()
    if new_mod:
        mo2.new_mod_folder(LOADOUT, name)
    got = _finish(w)
    got['meshes'], mesh_warn = madeforms.write_meshes(ED.records, data_dir)
    if mesh_warn:
        got['warnings'] = list(got.get('warnings') or []) + mesh_warn
    if new_mod:
        got['mo2'] = {'mod': os.path.basename(new_mod), 'profile': LOADOUT.title, 'lists_backup': mo2.list_mod(LOADOUT, new_mod, name)}
    NEW_NAME = None
    loaded = patchserve.after_save([fname(i) for i in range(len(GD.plugins))], ED)   # (less any plugin merged in)
    if name not in loaded:
        loaded.append(name)
    ED = edits.Edits()
    keep_recovery()
    STATE['loading'] = True
    threading.Thread(target=load, args=(loaded, name), daemon=True).start()
    # (where each new place went: the page opens it again by its lasting key)
    got['places'] = {k: '%s:%06X' % (name, f & 0xFFFFFF) for k, f in w.place_fid.items()}
    return dict(got, active=name)


def strings_info():
    """File › Localize / Delocalize / Translation: the active file's state and the game's languages."""
    path = plugin_path(ACTIVE) if ACTIVE else None
    loc = bool(path) and GD.plugins[GD.names.index(ACTIVE.lower())].localized
    return {'active': ACTIVE, 'localized': loc, 'lang': GD.lang, 'unsaved': bool(ED),
            'languages': [[k, localize.LANGUAGE_NAMES[k]] for k in localize.LANGUAGES],
            'have': localize.loose_languages(os.path.dirname(path), ACTIVE) if path else []}


def strings_post(what, body):
    """POST /api/strings/<what>: localize / delocalize the active file (written at once, as xEdit does: no unsaved
    changes allowed, the game loaded again after), export a translation table, import one as a language's files."""
    path = plugin_path(ACTIVE) if ACTIVE else None
    if not path:
        raise espwrite.CantSave('Save your work into a plugin first (File › Save).')
    lang = (body.get('lang') or GD.lang).lower()
    if lang not in localize.LANGUAGES:
        raise espwrite.CantSave('Pick one of the game\'s languages.')
    try:
        if what == 'export':
            text, n, have = localize.export_table(path, GD.read_file, (body.get('source') or GD.lang).lower(), lang,
                                                  'csv' if body.get('format') == 'csv' else 'xml')
            return {'text': text, 'rows': n, 'translated': have,
                    'file': '%s_%s.%s' % (localize.stem_of(ACTIVE), lang, 'csv' if body.get('format') == 'csv' else 'xml')}
        if what == 'import':
            got = localize.import_table(path, GD.read_file, body.get('text') or '', lang,
                                        (body.get('source') or GD.lang).lower(), home.BACKUPS)
            GD._strings.pop(GD.names.index(ACTIVE.lower()), None)     # (that language's text read again)
            return got
        if what not in ('localize', 'delocalize'):
            raise espwrite.CantSave('unknown ' + what)
        if ED:
            return {'error': 'unsaved', 'edits': ED.summary()}
        GD.plugins[GD.names.index(ACTIVE.lower())].close()            # (Windows won't replace an open file)
        if what == 'localize':
            got = localize.localize_file(path, lang, home.BACKUPS)
        else:
            got = localize.delocalize_file(path, lang, GD.read_file, home.BACKUPS)
    except (ValueError, localize.ET.ParseError) as e:
        if what in ('localize', 'delocalize'):
            STATE['loading'] = True
            threading.Thread(target=load, args=([fname(i) for i in range(len(GD.plugins))], ACTIVE), daemon=True).start()
        raise espwrite.CantSave(str(e))
    STATE['loading'] = True
    threading.Thread(target=load, args=([fname(i) for i in range(len(GD.plugins))], ACTIVE), daemon=True).start()
    return got


# File > New plugin (as MWWS's "Start a mod"): named first, then worked on; the first Save writes it into Data under
# that name (nothing is written before, as in the CK). Whatever is loaded stays loaded, the active file among them
# (a new plugin may build on it); File > Data choosing a file forgets the name.
NEW_NAME = None
NEW_LIGHT = False


def new_plugin(body):
    global NEW_NAME, NEW_LIGHT
    data_dir = gamedata.find_data_dir()
    name = _check_new_name(body.get('name'), data_dir)
    if name.lower() in (n.lower() for n in gamedata.official_plugins(data_dir)):
        raise espwrite.CantSave('%s is one of the game\'s own files.' % name)
    if ED and not body.get('discard'):
        return {'error': 'unsaved', 'edits': ED.summary()}
    if body.get('discard'):
        drop_recovery()
    NEW_NAME, NEW_LIGHT = name, bool(body.get('light')) or name.lower().endswith('.esl')
    if ACTIVE:
        # (the old active file stays loaded, as a file the new one can build on)
        loaded = [fname(i) for i in range(len(GD.plugins))]
        STATE['loading'] = True
        threading.Thread(target=load, args=(loaded, None), daemon=True).start()
    elif ED:
        globals()['ED'] = edits.Edits()
        keep_recovery()
    return {'name': NEW_NAME, 'light': NEW_LIGHT}


def _save_dir(name):
    """(the folder a plugin is written into, the new MO2 mod folder it goes in or None). Through MO2: where the
    plugin already is (its mod folder, or Data), else a mod folder of its own (checked here, made at Save). The SEQ
    and voice files go beside it, as the game finds them there."""
    if LOADOUT:
        p = LOADOUT.plugin_path(name)
        if p:
            return os.path.dirname(p), None
        if LOADOUT.kind == 'folders':       # (extra folders: Data, or the folder marked for new plugins)
            try:
                return LOADOUT.new_home(), None
            except ValueError as e:
                raise espwrite.CantSave(str(e))
        try:
            folder = mo2.new_mod_folder(LOADOUT, name, make=False)
        except ValueError as e:
            raise espwrite.CantSave(str(e))
        return folder, folder
    return gamedata.find_data_dir(), None


def _check_new_name(name, data_dir):
    name = (name or '').strip()
    if not name:
        raise espwrite.CantSave('Name the new plugin.')
    if not name.lower().endswith(('.esp', '.esl')):
        name += '.esp'
    if os.path.basename(name) != name or any(ch in name for ch in '<>:"/\\|?*'):
        raise espwrite.CantSave('"%s" isn\'t a file name the game can load.' % name)
    try:
        tes4.name_bytes(name, 'plugin name')    # (other plugins list it as a master in Western letters)
    except tes4.CantName as e:
        raise espwrite.CantSave(str(e))
    if plugin_path(name) or os.path.exists(os.path.join(data_dir, name)):
        raise espwrite.CantSave('%s is already there: pick another name.' % name)
    return name


def save_as(body):
    """The active file and the edits under a new name (see save). With no active file it's a plain first Save."""
    global ED
    data_dir = gamedata.find_data_dir()
    new = _check_new_name(body.get('name'), data_dir)
    old_path = plugin_path(ACTIVE) if ACTIVE else None
    if not old_path:
        return save({'name': new, 'light': body.get('light')})
    new_dir, new_mod = _save_dir(new)
    new_path = os.path.join(new_dir, new)
    keep = old_path + '.skyforge-keep'
    w = espwrite.Writer(GD, ED, ACTIVE, os.path.dirname(old_path), author=body.get('author') or 'Skyforge')
    w.strings_name, w.strings_dir = new, new_dir     # (a localized file's strings go out under the new name)
    w.build()
    low = ACTIVE.lower()
    GD.plugins[GD.names.index(low)].close()
    if new_mod:
        mo2.new_mod_folder(LOADOUT, new)
    shutil.copy2(old_path, keep)
    try:
        got = w.finish()
        shutil.copy2(old_path, new_path)            # (the new file: the old one with the edits)
    finally:
        home.replace(keep, old_path)                  # (the old one exactly as it was)
    # (into a folder of its own, through MO2: the scripts it names that sat beside the old one go along)
    try:
        got['scripts_copied'] = scripts.carry(release.summary(new_dir, new)['scripts'], os.path.dirname(old_path), new_dir)
    except (OSError, ValueError) as e:
        got['warnings'] = list(got.get('warnings') or []) + ['Its scripts weren\'t copied beside it: %s' % e]
    if new_mod:
        got['mo2'] = {'mod': os.path.basename(new_mod), 'profile': LOADOUT.title, 'lists_backup': mo2.list_mod(LOADOUT, new_mod, new)}
    loaded = patchserve.after_save([new if fname(i).lower() == low else fname(i) for i in range(len(GD.plugins))], ED)
    ED = edits.Edits()
    keep_recovery()
    STATE['loading'] = True
    threading.Thread(target=load, args=(loaded, new), daemon=True).start()
    got.update(active=new, path=new_path, backup=None,
               places={k: '%s:%06X' % (new, f & 0xFFFFFF) for k, f in w.place_fid.items()})
    return got


# ---------- cleaning (clean.py): a plugin's ITMs and deleted references fixed, as xEdit's Quick Auto Clean ----------
def _clean_target(name):
    """(load-order index, file path) of a loaded plugin that may be cleaned (the active one when none is named)."""
    name = (name or ACTIVE or '').strip()
    if not name:
        raise clean.CantClean('Choose a plugin to clean: there is no active file.')
    clean.refuse_official(GD, name)
    low = name.lower()
    if low not in GD.names:
        raise clean.CantClean("%s isn't loaded: tick it in File > Data first (cleaning compares it with its masters)." % name)
    path = plugin_path(fname(GD.names.index(low)))
    if not path:
        raise clean.CantClean("%s isn't saved yet: there is no file to clean." % name)
    return GD.names.index(low), path


def clean_choices():
    """Loaded plugins that may be cleaned (not the game's own files), the active one first."""
    official = {n.lower() for n in gamedata.official_plugins(GD.data_dir)} | {n.lower() for n in gamedata.OFFICIAL}
    names = [fname(i) for i in range(len(GD.plugins)) if GD.names[i] not in official]
    return sorted(names, key=lambda n: (n.lower() != (ACTIVE or '').lower(), 0))


def clean_preview(q):
    i, path = _clean_target(q.get('plugin'))
    got = clean.preview(GD, i, path)
    got.update(choices=clean_choices(), unsaved=bool(ED))
    return got


def clean_fix(body):
    """Clean a plugin (a file step, not an Undo: the old file is in backups/), then load the game again as it was."""
    i, path = _clean_target(body.get('plugin'))
    if ED:
        raise clean.CantClean('There are unsaved changes: Save first, then clean (loading again afterwards would '
                              'lose them).')
    what = [k for k in ('itm', 'udr', 'navm') if body.get(k, k != 'navm')]
    if not what:
        raise clean.CantClean('Tick at least one thing to clean.')
    let_go = []
    try:
        got = clean.fix(GD, i, path, home.BACKUPS, what, release=lambda: (GD.plugins[i].close(), let_go.append(1)))
    finally:
        if let_go:                      # (the file was let go of: load again, with it cleaned or as it was)
            loaded = [fname(k) for k in range(len(GD.plugins))]
            STATE['loading'] = True
            threading.Thread(target=load, args=(loaded, ACTIVE), daemon=True).start()
    return got


def play(body):
    """Play here (at a point of the open cell, maybe giving an item), or Open in game. Edits not saved yet are played
    from a test copy (the play plugin); the active file stays as it was saved."""
    lay = None
    if LOADOUT and LOADOUT.kind == 'folders':
        # (the game sees only Data: the folders are laid into it for this one game, read afresh so a plugin saved
        # into one since File › Data loaded comes too; taken away when the game closes)
        lay = datafolders.reopen(LOADOUT.spec())
    elif LOADOUT:
        # (Skyrim started by Skyforge wouldn't see the profile's mods: only MO2 lays them over Data)
        raise playtest.CantPlay('You\'re working in the MO2 profile %s, whose mods only Skyrim started from MO2 sees. '
                                'Save, then start Skyrim from Mod Organizer 2.' % LOADOUT.title)
    data_dir = gamedata.find_data_dir()
    cell = p = None
    if body.get('mode') == 'here':
        p = [float(v) for v in body['p']]
        if body['cell'].startswith('+C'):
            cell = body['cell']
        else:
            opened = GD.from_key(body['cell'])
            world = GD.ext_cells.get(opened)
            cell = opened
            if world is not None:
                cell = GD.grid(world).get((int(p[0] // GD.CELL_SIZE), int(p[1] // GD.CELL_SIZE)), opened)
    give = body.get('give')
    if give:
        fid = _base_fid(give['key'])
        if fid not in GD.forms:
            raise playtest.CantPlay('%s isn\'t loaded' % give['key'])
    with _lock:
        got = playtest.start(GD, data_dir, ACTIVE, body.get('mode', 'here'), cell, p, give, body.get('options'),
                             ED if ED else None, lay=lay)
    return dict(got, play=dict(playtest.STATE))



# ---------- places of the mod's own, renames and door links (edits.py: places, cellinfo, 'tel') ----------

# what a new interior looks and sounds like at first: the lighting, acoustics and music of one of the game's own
STYLES = [('house', 'A house', 'WhiterunBreezehome'), ('inn', 'An inn', 'RiverwoodSleepingGiantInn'),
          ('hall', 'A great hall', 'WhiterunDragonsreach'), ('palace', 'A palace', 'SolitudeBluePalace'),
          ('cave', 'A cave', 'StonyCreekCave01'), ('mine', 'A mine', 'EmbershardMine01'),
          ('nordic', 'A Nordic ruin', 'BleakFallsBarrow01'), ('dwemer', 'A Dwemer ruin', 'Mzinchaleft01'),
          ('fort', 'A fort', 'FortHraggstad01')]


def styles():
    have = {GD.edid(c).lower(): c for c in GD.interiors}
    return [{'id': k, 'label': lab, 'cell': GD.key(have[e.lower()])} for k, lab, e in STYLES if e.lower() in have]


def edid_from(name):
    """An editor ID from a name: its words run together, letters and digits only, made unique."""
    base = ''.join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', name)) or 'NewPlace'
    if base[0].isdigit():
        base = 'Cell' + base
    taken = {GD.edid(c).lower() for c in GD.interiors} | {GD.edid(c).lower() for c in GD.ext_cells}
    taken |= {pl['edid'].lower() for pl in ED.places.values()}
    taken |= {ci['edid'].lower() for ci in ED.cellinfo.values()}
    e, n = base, 2
    while e.lower() in taken:
        e, n = '%s%d' % (base, n), n + 1
    return e


def place_info(key):
    """{edid, name, interior, world, own} for a cell key, one of the mod's own places included."""
    if key.startswith('+C') and '|' in key:
        wk, xy = key.split('|')
        own_world(wk)
        x, y = (int(n) for n in xy.split(','))
        return {'id': key, 'edid': '', 'name': '', 'interior': False, 'world': wk, 'x': x, 'y': y, 'own': True}
    if key.startswith('+C'):
        pl = ED.places.get(key)
        if pl is None:
            raise KeyError('%s is gone (undone or deleted)' % key)
        return {'id': key, 'edid': pl['edid'], 'name': pl.get('name', ''), 'interior': True, 'world': None, 'own': True}
    fid = GD.from_key(key)
    world = GD.ext_cells.get(fid)
    xy = GD.cell_grid(fid) if world is not None else None
    ci = ED.cellinfo.get('@' + key, {})
    return {'id': key, 'edid': ci.get('edid', GD.edid(fid)), 'name': ci.get('name', GD.name(fid)),
            'interior': fid in GD.interiors, 'world': GD.key(world) if world is not None else None,
            'x': xy[0] if xy else None, 'y': xy[1] if xy else None, 'own': False}


def _ref_state(key):
    """A reference's whole edit state (unsaved edits first, else as the load order has it)."""
    cur = ED.get(key)
    if cur is not None:
        return dict(cur)
    if key.startswith('+'):
        raise KeyError(key)
    return _game_state(key)


def new_place(body):
    """A new interior: empty, looking like a style or like another interior. With `door` (a door in the open
    place, and `arrive` in front of it): a door inside the new place too, the two linked both ways."""
    name = (body.get('name') or 'New Place').strip()
    like = body.get('like')
    if not like and body.get('style'):
        like = next((s['cell'] for s in styles() if s['id'] == body['style']), None)
    key = ED.new_place_key()
    changes = {key: {'kind': 'interior', 'edid': edid_from(body.get('edid') or name), 'name': name, 'like': like}}
    inner = None
    if body.get('door'):
        outer = body['door']
        o = _ref_state(outer)
        base = (ED.new.get(outer) or {}).get('base') or GD.key(_base_of(outer))
        inner = ED.new_key()
        # the door inside stands at the new room's middle, facing in; you arrive a step in front of it
        changes[inner] = {'base': base, 'cell': key, 'p': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 's': 1.0,
                          'tel': {'door': outer, 'p': [float(x) for x in body['arrive']]}}
        changes[outer] = dict(o, tel={'door': inner, 'p': [0.0, 96.0, 0.0, 0.0, 0.0, 0.0]})
    ED.apply('New interior: ' + name, changes)
    return {'key': key, 'door': inner, 'edits': ED.summary()}


def _base_of(key):
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    return GD.to_global(i, struct.unpack_from('<I', GD.plugins[i].fields(rec)['NAME'])[0])


def rename_place(body):
    key, edid, name = body['id'], (body.get('edid') or '').strip(), body.get('name', '')
    if edid and not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', edid):
        raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
    if key.startswith('+C'):
        pl = dict(ED.places[key])
        pl['name'] = name
        if edid and edid != pl['edid']:
            pl['edid'] = edid_from(edid)
        ED.apply('Rename ' + pl['edid'], {key: pl})
    else:
        info = place_info(key)
        ED.apply('Rename ' + (edid or info['edid']), {'@' + key: dict(ED.cellinfo.get('@' + key) or {}, edid=edid or info['edid'], name=name)})
    return {'edits': ED.summary()}


def delete_place(body):
    """A place of the mod's own goes, with what was placed in it; doors elsewhere that led into it lose the link."""
    key = body['id']
    if not key.startswith('+C'):
        raise ValueError('Only places of your own can be deleted: the game\'s are there for its quests and people.')
    inside = {k for k, e in ED.new.items() if e['cell'] == key or e['cell'].startswith(key + '|')}
    changes = {key: None}
    for k in inside:
        changes[k] = None
    for k in ED.nav:                        # (its generated navmeshes: a world's, every cell's)
        if k == '~' + key or k.startswith('~' + key + '|'):
            changes[k] = None
    for k in ED.land:                       # (a world's shaped ground)
        if k.startswith('#' + key + '|'):
            changes[k] = None
    for k, e in list(ED.refs.items()) + list(ED.new.items()):
        if k not in inside and e.get('tel') and e['tel']['door'] in inside:
            # (back to where it led before: the game's own link, or none for a door of the mod's own)
            back = {x: y for x, y in e.items() if x != 'tel'}
            changes[k] = None if not k.startswith('+') and back == _game_state(k) else back
    ED.apply('Delete ' + ED.places[key]['edid'], changes)
    return {'edits': ED.summary()}


def link_doors(body):
    """Two doors leading to each other: a's link goes to b and arrives where b says, and back."""
    a, b = body['a'], body['b']
    if a['key'] == b['key']:
        raise ValueError('Pick a second door: a door can\'t lead to itself.')
    sa, sb = _ref_state(a['key']), _ref_state(b['key'])
    changes = {a['key']: dict(sa, tel={'door': b['key'], 'p': [float(x) for x in b['arrive']]}),
               b['key']: dict(sb, tel={'door': a['key'], 'p': [float(x) for x in a['arrive']]})}
    ED.apply('Link doors', changes)
    return {'edits': ED.summary()}


# ---------- Door to…: a door that suits the room, and its other side placed and linked in one go ----------
DOOR_DATA = None
_DOOR_LOCK = threading.Lock()
_FRONT = {'+y': 0.0, '+x': math.pi / 2, '-y': math.pi, '-x': -math.pi / 2}


def _door_data():
    """Learnt once from the game's interiors (a few seconds): which load doors each kit's cells use (the folders of
    their statics' meshes), and which way each door's mesh faces (where you arrive through it, in its own frame:
    -y for most)."""
    global DOOR_DATA
    with _DOOR_LOCK:
        if DOOR_DATA is not None:
            return DOOR_DATA
        model = {}

        def folder(b):
            if b not in model:
                try:
                    m = (GD.fields(b).get('MODL', b'') or b'').rstrip(b'\0').decode('cp1252', 'replace')
                except Exception:
                    m = ''
                model[b] = m.lower().replace('/', '\\').rsplit('\\', 1)[0] if m else ''
            return model[b]
        kit, cells_with, doors, front = {}, {}, {}, {}
        n = 0
        for c in GD.interiors:
            rs = GD.refs(c)
            loads = [r for r in rs if r['leads'] and r['base'] in GD.forms and GD.forms[r['base']][1].tag == 'DOOR']
            if not loads:
                continue
            n += 1
            fs = {}
            for r in rs:
                if r['base'] in GD.forms and GD.forms[r['base']][1].tag == 'STAT':
                    f = folder(r['base'])
                    if f:
                        fs[f] = fs.get(f, 0) + 1
            for f in fs:
                cells_with[f] = cells_with.get(f, 0) + 1
            for r in loads:
                d = r['base']
                doors[d] = doors.get(d, 0) + 1
                for f in fs:
                    kit.setdefault(f, {})
                    kit[f][d] = kit[f].get(d, 0) + 1
                # which way it faces: where you arrive coming through it (the other door's XTEL), in its own frame
                try:
                    other = _door_partner_arrival(r['ref'])
                except Exception:
                    other = None
                if other and r['pos'] and r['rot']:
                    dx, dy, rz = other[0] - r['pos'][0], other[1] - r['pos'][1], r['rot'][2]
                    lx, ly = dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)
                    k = max((('+x', lx), ('-x', -lx), ('+y', ly), ('-y', -ly)), key=lambda t: t[1])[0]
                    front.setdefault(d, {})
                    front[d][k] = front[d].get(k, 0) + 1
        DOOR_DATA = {'kit': kit, 'cells_with': cells_with, 'cells': n, 'doors': doors,
                     'front': {d: _FRONT[max(v, key=v.get)] for d, v in front.items()}}
        return DOOR_DATA


def _door_partner_arrival(ref):
    """Where you arrive at this door coming from its partner: the partner's XTEL position (x, y), or None."""
    i, f = GD.ref_fields(GD.cell_refs[GD.ref_cell[ref]][ref])
    other = GD.to_global(i, struct.unpack_from('<I', f['XTEL'])[0])
    if other not in GD.ref_cell:
        return None
    j, g = GD.ref_fields(GD.cell_refs[GD.ref_cell[other]][other])
    if 'XTEL' not in g:
        return None
    x, y = struct.unpack_from('<I2f', g['XTEL'])[1:]
    return x, y


def door_front(base_key):
    """Which way a door's mesh faces, as a turn from its own north (radians; the game's: clockwise)."""
    if base_key.startswith('+R'):
        base_key = ED.records['%' + base_key]['_from']
    return _door_data()['front'].get(GD.from_key(base_key), math.pi)


def door_suggest(cell_key):
    """Load doors that suit a place: the game's own choices in cells built from the same kits (scored by how much of
    the place is each kit, rarer kits counting more), then the most used ones. [{key, edid, name, front}]"""
    dd = _door_data()
    things = cell(cell_key)['things'] if cell_key and cell_key.startswith('+C') else \
        (cell_things(GD.from_key(cell_key)) if cell_key else [])
    fs = {}
    for t in things:
        if t.get('type') == 'STAT' and t.get('model'):
            f = t['model'].lower().replace('/', '\\').rsplit('\\', 1)[0]
            if f.startswith('meshes\\'):
                f = f[7:]
            fs[f] = fs.get(f, 0) + 1
    score = {}
    for f, k in fs.items():
        doors = dd['kit'].get(f)
        if not doors:
            continue
        idf = math.log(dd['cells'] / dd['cells_with'][f]) + 0.1
        tot = sum(doors.values())
        for d, m in doors.items():
            score[d] = score.get(d, 0) + k * idf * m / tot
    ranked = sorted(score, key=lambda d: -score[d])
    for d in sorted(dd['doors'], key=lambda d: -dd['doors'][d]):
        if d not in ranked:
            ranked.append(d)
    out = []
    for d in ranked[:8]:
        out.append({'key': GD.key(d), 'edid': GD.edid(d), 'name': GD.name(d), 'front': dd['front'].get(d, math.pi)})
    return out


def door_pair(body):
    """The other side of a door: a door of `base` placed in `cell` at `p`, the two leading to each other (you arrive
    a step in front of each). One Undo."""
    a, cell_key, p = body['a'], body['cell'], [float(x) for x in body['p']]
    base = body.get('base') or (ED.new.get(a) or {}).get('base') or GD.key(_base_of(a))
    f = door_front(base)
    h = p[5] + f                                    # (the way the new door faces, clockwise from north)
    arrive = [p[0] + 100 * math.sin(h), p[1] + 100 * math.cos(h), p[2], 0.0, 0.0, round(h % (2 * math.pi), 4)]
    b = ED.new_key()
    sa = _ref_state(a)
    changes = {b: {'base': base, 'cell': cell_key, 'p': p, 's': 1.0, 'tel': {'door': a, 'p': [float(x) for x in body['arrive']]}},
               a: dict(sa, tel={'door': b, 'p': arrive})}
    ED.apply('Door to ' + (_cell_label(cell_key) or cell_key), changes)
    return {'key': b, 'edits': ED.summary()}


def unlink_door(body):
    key = body['key']
    s = _ref_state(key)
    tel = s.get('tel')
    if tel is None and 'tel' not in s:
        c = refinfo.card(GD, key) if not key.startswith('+') else {}
        tel = c.get('teleport') and {'door': c['teleport']['door']}
    changes = {key: dict(s, tel=None)}
    other = tel and tel.get('door')
    if other:
        try:
            so = _ref_state(other)
            back = so.get('tel') if 'tel' in so else (refinfo.card(GD, other).get('teleport') if not other.startswith('+') else None)
            if back and back.get('door') == key:
                changes[other] = dict(so, tel=None)
        except (KeyError, ValueError):
            pass
    ED.apply('Unlink door', changes)
    return {'edits': ED.summary()}


def _card_props(c, key):
    """A card's owner, lock, enable parent, linked refs… as the unsaved property edits have them."""
    p = ref_props(key)
    v, names = p['props'], p['names']
    form = lambda k: {'key': k, 'edid': '', 'name': names.get(k, k), 'type': ''} if k else None
    c['owner'] = form((v.get('owner') or {}).get('owner'))
    lk = v.get('lock')
    c['lock'] = {'level': refinfo.LOCK_LEVELS.get(lk['level'], str(lk['level'])), 'key': form(lk.get('key'))} if lk else None
    par = v.get('parent')
    c['enable_parent'] = dict(form(par['ref']), opposite=par['opposite']) if par else None
    c['linked'] = [dict(form(x['ref']), keyword=names.get(x['keyword'], '') if x.get('keyword') else '') for x in v.get('linked') or []]
    c['encounter_zone'] = form(v.get('zone'))
    c['count'] = v.get('count')
    c['disabled'], c['persistent'] = v.get('disabled'), v.get('persistent')


def card(key):
    """A thing's card, with the unsaved edits laid over: where an edited or new door now leads."""
    if key.startswith('+'):
        e = ED.new.get(key)
        if e is None:
            raise KeyError(key)
        c = {'type': 'REFR', 'key': key, 'edid': '', 'base': refinfo.base_card(GD, _base_fid(e['base'])),
             'cell': e['cell'], 'linked': [], 'scripts': []}
        if e['base'].startswith('+R'):
            c['base'].update(key=e['base'], edid=_new_rec(e['base'])['EDID'], name=_rec_name(_rfid(e['base'])))
        if e.get('props'):
            _card_props(c, key)
        tel = e.get('tel')
    else:
        c = refinfo.card(GD, key)
        e = ED.refs.get(key)
        if e and e.get('props'):
            _card_props(c, key)
        if not e or 'tel' not in e:
            return c
        tel = e['tel']
    c.pop('teleport', None)
    if tel:
        d = tel['door']
        cell = ED.new[d]['cell'] if d.startswith('+') and d in ED.new else None
        if cell is None and not d.startswith('+'):
            fid = GD.from_key(d)
            cell = GD.key(refinfo.where_to_open(GD, GD.ref_cell[fid], tel['p'])) if fid in GD.ref_cell else None
        info = place_info(cell) if cell else {}
        c['teleport'] = {'door': d, 'p': tel['p'], 'cell': cell, 'cell_name': info.get('name') or info.get('edid', ''),
                         'interior': info.get('interior', True)}
    return c


# ---------- worldspaces of the mod's own: drawn before they're saved from their edit ----------

GROUND_LTEX = ['LFieldGrass01', 'LGrass01', 'LFallForestGrass01NoFern', 'LTundra01NoGrass']


def ground_ltex():
    by = {GD.edid(f).lower(): f for f, (_i, r) in GD.forms.items() if r.tag == 'LTEX'}
    return next((GD.key(by[e.lower()]) for e in GROUND_LTEX if e.lower() in by), None)


def new_world(body):
    """A new worldspace: size x size cells of flat land at a height, water at a level or none, the climate,
    weather and music of `like` (Tamriel unless said)."""
    name = (body.get('name') or 'New Land').strip()
    size = max(1, min(32, int(body.get('size', 8))))
    like = body.get('like') or next((GD.key(w) for w in GD.worlds() if GD.edid(w) == 'Tamriel'), None)
    water = body.get('water')
    key = ED.new_place_key()
    ED.apply('New worldspace: ' + name, {key: {
        'kind': 'world', 'edid': edid_from(body.get('edid') or name), 'name': name, 'size': size,
        'height': float(body.get('height', 0)), 'water': None if water in (None, '') else float(water),
        'like': like, 'ltex': body.get('ltex') or ground_ltex()}})
    return {'key': key, 'cell': key + '|0,0', 'edits': ED.summary()}


def own_world(key):
    pl = ED.places.get(key)
    if not pl or pl['kind'] != 'world':
        raise KeyError('%s is gone (undone or deleted)' % key)
    return pl


def own_world_info(key):
    pl = own_world(key)
    n = pl['size']
    x0 = -(n // 2)
    return {'id': key, 'edid': pl['edid'], 'name': pl.get('name', ''), 'bounds': [x0, x0, x0 + n - 1, x0 + n - 1],
            'water': pl['water'] if pl['water'] is not None else -14000.0, 'markers': [], 'cells': n * n,
            'middle': [(x0 + n / 2) * GD.CELL_SIZE, (x0 + n / 2) * GD.CELL_SIZE], 'own': True}


def own_world_cells(key, xys):
    pl = own_world(key)
    info = own_world_info(key)
    x0, y0, x1, y1 = info['bounds']
    tex = land.texture_of_fid(GD, GD.from_key(pl['ltex']), {}) if pl.get('ltex') else land.DEFAULT_TEXTURE
    out = []
    for x, y in xys:
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            out.append({'x': x, 'y': y, 'cell': None, 'land': None, 'water': None, 'things': []})
            continue
        ck = '%s|%d,%d' % (key, x, y)
        things = [t for t in (new_thing(k, e, ck) for k, e in ED.new.items() if e['cell'] == ck) if t]
        ground = ED.land.get('#' + ck) or {'h': [pl['height']] * 1089, 'c': None,
                                           'q': [{'base': tex, 'bkey': pl.get('ltex'), 'layers': []} for _ in range(4)]}
        out.append({'x': x, 'y': y, 'cell': ck, 'land_cell': ck, 'name': 'cell %d, %d' % (x, y), 'land': ground,
                    'water': pl['water'], 'things': things})
    return out


def world_cells(world, xys, things=True):
    """/api/outside's cells: the game's (or the mod's own world's), with the unsaved ground edits laid over."""
    if world.startswith('+C'):
        return own_world_cells(world, xys)
    got = outside.cells(GD, GD.from_key(world), xys, cell_things if things else (lambda c: []))
    for c in got:
        e = ED.land.get('#' + c['cell']) if c['cell'] else None
        if e:
            # (an edit from before hidden quarters were kept: the cell's own)
            hide = e['hide'] if 'hide' in e else (c['land'] or {}).get('hide', 0)
            c['land'], c['changed_land'] = dict(e, hide=hide), True
    return got


# ---------- height maps: the ground of a square of cells as a 16-bit greyscale PNG, out and back in ----------
HM_PX = 32                  # (pixels a cell: its 33 grid points, the edge one shared with the next cell)


def _hm_area(world, x0, y0, n):
    n = max(1, min(64, n))
    xys = [(x, y) for y in range(y0, y0 + n) for x in range(x0, x0 + n)]
    cells = {}
    for i in range(0, len(xys), 64):
        for c in world_cells(world, xys[i:i + 64], things=False):
            if c.get('cell') and c.get('land'):
                cells[(c['x'], c['y'])] = c
    return n, cells


def heightmap_export(world, x0, y0, n):
    """(PNG bytes, file name): cells x0..x0+n-1, y0.. as one image, north at the top, (n*32+1) pixels a side; the
    height range and where it came from are in its text, so importing it puts it back exactly."""
    n, cells = _hm_area(world, x0, y0, n)
    if not cells:
        raise ValueError('There\'s no ground in those cells.')
    side = n * HM_PX + 1
    grid = [None] * (side * side)
    for (x, y), c in cells.items():
        h = c['land']['h']
        for r in range(33):
            for k in range(33):
                gx, gy = (x - x0) * HM_PX + k, (y - y0) * HM_PX + r
                grid[(side - 1 - gy) * side + gx] = h[r * 33 + k]
    known = [v for v in grid if v is not None]
    lo, hi = min(known), max(known)
    if hi - lo < 1:
        hi = lo + 1
    vals = [0 if v is None else int(round((v - lo) / (hi - lo) * 65535)) for v in grid]
    info = {'world': world, 'x0': x0, 'y0': y0, 'n': n, 'min': lo, 'max': hi}
    name = 'heightmap %s %d,%d x%d.png' % ((GD.edid(GD.from_key(world)) if not world.startswith('+C') else
                                             own_world(world).get('edid', 'world')), x0, y0, n)
    return pngio.write_gray16(side, side, vals, {'skyforge': json.dumps(info)}), name


def heightmap_import(body):
    """A height map onto the ground (one Undo). A map Skyforge made goes back where it came from, with its heights;
    another tool's covers the square of n cells from x0, y0 (the page sends the cells round the camera) between
    body's low and high heights. Things standing on the ground are left where they are."""
    import base64
    w, h, vals, text = pngio.read(base64.b64decode(body['png']))
    info = {}
    try:
        info = json.loads(text.get('skyforge', '{}'))
    except ValueError:
        pass
    world = body['world']
    if info and info.get('world') == world and not body.get('here'):
        x0, y0, n, lo, hi = info['x0'], info['y0'], info['n'], info['min'], info['max']
    else:
        x0, y0, n = int(body['x0']), int(body['y0']), int(body.get('n', 9))
        lo = float(body['min']) if body.get('min') not in (None, '') else info.get('min')
        hi = float(body['max']) if body.get('max') not in (None, '') else info.get('max')
        if lo is None or hi is None:
            raise ValueError('Give the lowest and highest heights the image stands for.')
    n, cells = _hm_area(world, x0, y0, n)
    side = n * HM_PX + 1

    def sample(gx, gy):                 # (the image stretched over the square, north at its top)
        fx = gx / (side - 1) * (w - 1)
        fy = (side - 1 - gy) / (side - 1) * (h - 1)
        c0, r0 = min(w - 2, int(fx)) if w > 1 else 0, min(h - 2, int(fy)) if h > 1 else 0
        tx, ty = fx - c0, fy - r0
        p = lambda r, c: vals[min(h - 1, r) * w + min(w - 1, c)]
        v = (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty
        return lo + v * (hi - lo)
    changes = {}
    for (x, y), c in cells.items():
        L = c['land']
        hs = [round(sample((x - x0) * HM_PX + k, (y - y0) * HM_PX + r), 2) for r in range(33) for k in range(33)]
        changes['#' + c['cell']] = {'h': hs, 'c': L.get('c'), 'q': L['q'], 'hide': int(L.get('hide') or 0)}
    if not changes:
        raise ValueError('There\'s no ground in those cells.')
    ED.apply('Import height map', changes)
    return {'edits': ED.summary(), 'cells': len(changes), 'x0': x0, 'y0': y0, 'n': n}


def own_world_png(key):
    pl = own_world(key)
    n, px, x0 = pl['size'], outside.PX, -(pl['size'] // 2)
    heights = [[None] * (n * px) for _ in range(n * px)]
    water = [[None] * (n * px) for _ in range(n * px)]
    flat = [float(pl['height'])] * 1089
    for x in range(x0, x0 + n):
        for y in range(x0, x0 + n):
            e = ED.land.get('#%s|%d,%d' % (key, x, y))          # (the ground as made or brushed, else level)
            outside.put_cell(heights, water, e['h'] if e and e.get('h') else flat, (x - x0) * px, (x0 + n - 1 - y) * px,
                             pl['water'])
    return outside.relief_png(n * px, n * px, heights, water)


# ---------- the ground: edits to a cell's land ----------

_landtex = []


def land_textures():
    """Every landscape texture (LTEX) the load order has: key, editor ID, picture."""
    if not _landtex:
        cache = {}
        for f, (_i, r) in GD.forms.items():
            if r.tag == 'LTEX':
                tex = land.texture_of_fid(GD, f, cache)
                if tex:
                    _landtex.append({'key': GD.key(f), 'edid': GD.edid(f), 'tex': tex})
        _landtex.sort(key=lambda t: t['edid'].lower())
    return _landtex


def land_edit(body):
    """One stroke of the Ground brush: the cells it touched, as they now are, and the things it moved: one Undo."""
    changes = {}
    for c in body['cells']:
        key = c['cell']
        if not key.startswith('+C'):
            fid = GD.from_key(key)
            if fid not in GD.land:
                # (a city cell that shows its parent world's ground, as most of Whiterun's do: it keeps the edit
                # and gets ground of its own on Save)
                xy, w = GD.cell_grid(fid), GD.ext_cells.get(fid)
                if not xy or w is None or GD.land_cell(w, *xy) is None:
                    raise ValueError('%s has no ground to change.' % key)
        L = c['land']
        if len(L['h']) != 1089 or len(L['q']) != 4:
            raise ValueError('That isn\'t a cell\'s ground.')
        changes['#' + key] = {'h': [round(float(x), 2) for x in L['h']], 'c': L.get('c'), 'q': L['q'],
                              'hide': int(L.get('hide') or 0) & 0xF}
    for m in body.get('moves', []):
        cur = _ref_state(m['key'])
        changes[m['key']] = dict(cur, p=[float(x) for x in m['p']])
    nav_follow_ground(changes)              # (the cells' navmeshes go up and down with the ground: the same Undo)
    ED.apply(body.get('label', 'Ground'), changes)
    return {'edits': ED.summary()}


def cells(world=None):
    """The Cell View: interiors, or one worldspace's cells by grid."""
    out = []
    if world and world.startswith('+C'):
        info = own_world_info(world)
        x0, y0, x1, y1 = info['bounds']
        return [{'id': '%s|%d,%d' % (world, x, y), 'edid': '', 'name': '', 'x': x, 'y': y, 'plugin': 'yours, not saved yet'}
                for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    if world:
        w = GD.from_key(world)
        for (x, y), c in GD.grid(w).items():
            out.append({'id': GD.key(c), 'edid': GD.edid(c), 'name': GD.name(c), 'x': x, 'y': y,
                        'plugin': fname(GD.forms[c][0])})
        out.sort(key=lambda c: (c['x'], c['y']))
    else:
        for c in GD.interiors:
            ci = ED.cellinfo.get('@' + GD.key(c), {})
            out.append({'id': GD.key(c), 'edid': ci.get('edid', GD.edid(c)), 'name': ci.get('name', GD.name(c)),
                        'plugin': fname(GD.forms[c][0]), 'renamed': 'edid' in ci})
        out.sort(key=lambda c: c['edid'].lower())
        own = [{'id': k, 'edid': pl['edid'], 'name': pl.get('name', ''), 'plugin': 'yours, not saved yet', 'own': True}
               for k, pl in ED.places.items() if pl['kind'] == 'interior']
        out = sorted(own, key=lambda c: c['edid'].lower()) + out
    return out


def worlds():
    out = [{'id': k, 'edid': pl['edid'], 'name': pl.get('name', ''), 'cells': pl['size'] ** 2, 'own': True}
           for k, pl in ED.places.items() if pl['kind'] == 'world']
    for w in GD.worlds():
        n = len(GD.grid(w))
        if n:
            out.append({'id': GD.key(w), 'edid': GD.edid(w), 'name': GD.name(w), 'cells': n})
    out.sort(key=lambda w: -w['cells'])
    return out


_counted = {}       # (the load order's records by type, counted once a load: {id(GD): {type: n}})


def object_tree():
    if id(GD) not in _counted:
        _counted.clear()
        c = _counted[id(GD)] = {}
        for _fid, (_i, rec) in GD.forms.items():
            c[rec.tag] = c.get(rec.tag, 0) + 1
    counts = dict(_counted[id(GD)])
    for e in ED.records.values():
        if '_from' in e:
            counts[e['_type']] = counts.get(e['_type'], 0) + 1
    return [{'group': g, 'kinds': [{'label': lab, 'type': t, 'count': counts.get(t, 0)} for lab, t in kinds]}
            for g, kinds in OBJECT_TREE]


TYPE_INDEX = None
_TYPE_LOCK = threading.Lock()
_NOT_RECORDS = {'REFR', 'ACHR', 'NAVM', 'LAND', 'CELL', 'PGRE', 'PHZD', 'INFO', 'NAVI', 'WRLD', 'DIAL', 'PARW', 'PBAR',
                'PBEA', 'PCON', 'PFLA', 'PMIS', 'PHZD'}


def _types():
    """{type: [form IDs]} and [(editor ID lower case, form ID, type)] of every record but placed things: made once a
    load (a second or two), for the Object Window's lists and record search boxes."""
    global TYPE_INDEX
    with _TYPE_LOCK:
        if TYPE_INDEX is None or TYPE_INDEX[0] is not GD:
            by, words = {}, []
            for fid, (i, rec) in GD.forms.items():
                by.setdefault(rec.tag, []).append(fid)
                if rec.tag not in _NOT_RECORDS:
                    words.append((GD.edid(fid).lower(), fid, rec.tag))
            TYPE_INDEX = (GD, by, words)
        return TYPE_INDEX[1], TYPE_INDEX[2]


def records(rtype, q='', limit=3000):
    q = q.lower()
    out = []
    for fid in _types()[0].get(rtype, ()):
        i, rec = GD.forms[fid]
        if rec.tag != rtype:
            continue
        edid = GD.edid(fid)
        name = GD.name(fid) if rtype not in ('GMST', 'KYWD', 'GLOB') else ''
        if q and q not in edid.lower() and q not in name.lower():
            continue
        out.append({'key': GD.key(fid), 'edid': edid, 'name': name, 'plugin': fname(i)})
    out.sort(key=lambda r: r['edid'].lower())
    mine = [{'key': k[1:], 'edid': e['EDID'], 'name': _rec_name(_rfid(k[1:])), 'plugin': 'new'}
            for k, e in ED.records.items() if '_from' in e and e['_type'] == rtype]
    mine = [r for r in mine if not q or q in r['edid'].lower() or q in (r['name'] or '').lower()]
    out = sorted(mine, key=lambda r: r['edid'].lower()) + out
    return {'total': len(out), 'records': out[:limit]}


def find_records(q, types=None, limit=60):
    """Records by words in their editor ID or name, of these types (all but placed things when none): the search
    box of a record field (records.js pickRecord). New records of the edits first, then those starting with the words."""
    q = (q or '').strip().lower()
    out = []
    if types:
        for t in types:
            out += [dict(r, type=t) for r in records(t, q, limit=limit * 3)['records']]
    else:
        for k, e in ED.records.items():
            if '_from' in e and (not q or q in (e.get('EDID') or '').lower()):
                out.append({'key': k[1:], 'edid': e.get('EDID'), 'name': _rec_name(_rfid(k[1:])), 'type': e['_type'], 'plugin': 'new'})
        # (by editor ID only here, best first; names are read for the ones kept)
        hits = sorted((h for h in _types()[1] if q in h[0]), key=lambda h: (h[0] != q, not h[0].startswith(q), len(h[0])))
        for e, fid, tag in hits[:limit]:
            out.append({'key': GD.key(fid), 'edid': GD.edid(fid), 'name': GD.name(fid), 'type': tag,
                        'plugin': fname(GD.forms[fid][0])})
    out.sort(key=lambda r: (r.get('plugin') != 'new', not (r['edid'] or '').lower().startswith(q),
                            not (r['name'] or '').lower().startswith(q), len(r['edid'] or '')))
    return out[:limit]


PERK_POINTS = None


_TAB_BY_FUNCTION = {
    'EPMagic_SpellHasKeyword': 'Spell', 'SpellHasCastingPerk': 'Spell', 'EPMagic_SpellHasSkill': 'Spell',
    'IsWeaponSkillType': 'Weapon', 'GetLockLevel': 'Lock', 'IsPoison': 'Item', 'GetIsReference': 'Target',
    'IsUnlockedDoor': 'Target', 'IsUndead': 'Target', 'GetIsRace': 'Target', 'GetInFaction': 'Target',
    'GetDead': 'Target', 'HasBeenEaten': 'Target', 'GetPlayerTeammate': 'Target', 'IsEssential': 'Target',
    'IsBleedingOut': 'Target', 'GetIsSex': 'Target', 'GetLevel': 'Target', 'GetSleeping': 'Target',
    'IsPowerAttacking': 'Target', 'IsSneaking': 'Target', 'HasMagicEffect': 'Target'}
_TAB_BY_TYPE = {'WEAP': 'Weapon', 'AMMO': 'Weapon', 'ARMO': 'Armor', 'SPEL': 'Spell', 'SCRL': 'Spell', 'ENCH': 'Spell',
                'MGEF': 'Spell', 'ALCH': 'Item', 'INGR': 'Item', 'MISC': 'Item', 'NPC_': 'Target', 'RACE': 'Target',
                'FACT': 'Target', 'ACTI': 'Target', 'CONT': 'Target', 'FLOR': 'Target', 'DOOR': 'Target',
                'FURN': 'Target', 'REFR': 'Target', 'ACHR': 'Target'}
_TAB_BY_KEYWORD = (('weaptype', 'Weapon'), ('weapmaterial', 'Weapon'), ('weap', 'Weapon'), ('armor', 'Armor'),
                   ('clothing', 'Armor'), ('magic', 'Spell'), ('actortype', 'Target'), ('creature', 'Target'),
                   ('vampire', 'Target'), ('vendoritem', 'Item'))


def _tab_kind(i, b):
    """What a condition in a perk effect's tab (other than the first) tests, in a word: Weapon, Armor, Spell, Item,
    Lock, Target; None when it says nothing (the game's files don't name the tabs: this is how they're learned)."""
    fn = struct.unpack_from('<H', b, 8)[0]
    info = condfuncs.functions().get(fn) or {}
    name = info.get('name', '')
    if name in _TAB_BY_FUNCTION:
        return _TAB_BY_FUNCTION[name]
    if name not in ('HasKeyword', 'GetIsID'):
        return None
    v = struct.unpack_from('<I', b, 12)[0]
    g = GD.to_global(i, v) if v else 0
    if g not in GD.forms:
        return None
    tag = GD.forms[g][1].tag
    if tag == 'KYWD':
        e = (GD.edid(g) or '').lower()
        return next((k for p, k in _TAB_BY_KEYWORD if e.startswith(p)), None)
    return _TAB_BY_TYPE.get(tag)


HEAD_PARTS = None


def _head_part_info(fields, i=None):
    """(type, flags, race list) of a head part's fields: PNAM, DATA, RNAM (a form list; made global when i is given)."""
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    u = lambda t: struct.unpack('<I', f[t][:4])[0] if len(f.get(t, b'')) >= 4 else 0
    lst = u('RNAM')
    return u('PNAM'), (f.get('DATA') or b'\0')[0], (GD.to_global(i, lst) if i is not None and lst else lst)


def race_head_parts(race, female, have=()):
    """For a character's Looks: the head parts its race and sex may have, as the Creation Kit lists them (HDPT whose
    valid races (RNAM, a form list) hold the race, made for that sex, not an extra part), by type; the race's own
    (its head data, changes laid over); and the type of each part named in have. {types, defaults, choices, have}.
    Head parts and race lists changed or made in these edits count as they are now."""
    global HEAD_PARTS
    if HEAD_PARTS is None or HEAD_PARTS[0] is not GD:
        parts, lists = {}, {}
        for fid in _types()[0].get('HDPT', ()):
            i, rec = GD.forms[fid]
            parts[fid] = _head_part_info(tes4.iter_subrecords(GD.plugins[i].data(rec)), i)
        HEAD_PARTS = (GD, parts, lists)
    parts, lists, rid = dict(HEAD_PARTS[1]), HEAD_PARTS[2], _rfid(race)
    mine_keys = {}
    for k, e in ED.records.items():
        if not k.startswith('%') or not isinstance(e, dict):
            continue
        key = k[1:]
        if key.startswith('+R'):
            typ = e.get('_type')
        else:
            try:
                f = GD.from_key(key)
            except (KeyError, ValueError):
                continue
            typ = GD.forms[f][1].tag if f in GD.forms else None
        if typ in ('HDPT', 'FLST'):
            mine_keys[_rfid(key)] = (typ, key)
    for fid, (typ, key) in mine_keys.items():
        if typ == 'HDPT':
            fields = _record_fields(key)
            if fields is not None:
                parts[fid] = _head_part_info(fields)

    def races(lst):
        if lst in mine_keys:
            fields = _record_fields(mine_keys[lst][1]) or []
            return {struct.unpack('<I', b)[0] for t, b in fields if t == 'LNAM' and len(b) == 4}
        if lst not in lists:
            got = set()
            if lst in GD.forms and GD.forms[lst][1].tag == 'FLST':
                j, rec = GD.forms[lst]
                got = {GD.to_global(j, struct.unpack('<I', b)[0]) for t, b in tes4.iter_subrecords(GD.plugins[j].data(rec))
                       if t == 'LNAM' and len(b) == 4}
            lists[lst] = got
        return lists[lst]
    sex = 4 if female else 2
    choices = {}
    for fid, (kind, flags, lst) in parts.items():
        # (0x08: an extra part, which comes with another; 0x10 is a solid tint, as the orc horns and war paint have)
        if flags & sex and not flags & 0x08 and rid in races(lst):
            key = _rkey(fid)
            edid = (ED.records.get('%' + key) or {}).get('EDID') if key.startswith('+R') else GD.edid(fid)
            choices.setdefault(kind, []).append({'key': key, 'edid': edid or '', 'name': _rec_name(fid)})
    for rows in choices.values():
        rows.sort(key=lambda x: x['edid'].lower())
    head = next((x['value'] for x in record_plain(race) if x['path'] == 'NAM0'), None) or {}
    mine = head.get('female' if female else 'male') or {}
    kind_of = lambda k: parts.get(_rfid(k), (None,))[0] if k else None     # (parts: as they are now)

    def colour(link):
        # (a colour form's colour as '#rrggbb': the tint presets' and hair colours' swatches)
        k = link[0] if isinstance(link, list) else link
        try:
            fid = _rfid(k) if k else None
        except (KeyError, ValueError):
            fid = None
        if fid not in GD.forms or GD.forms[fid][1].tag != 'CLFM':
            return ''
        cn = dict(_global_fields(fid)).get('CNAM') or b''
        return '#%02x%02x%02x' % tuple(cn[:3]) if len(cn) >= 3 else ''
    tints = [{'index': t['index'], 'kind': schema.TINT_KINDS.get(t.get('kind'), 'Layer') if t.get('kind') is not None else 'Layer',
              'mask': t.get('mask') or '', 'color': colour(t.get('color')),
              'presets': [{'index': pr.get('index'), 'color': colour(pr.get('color')),
                           'name': (pr.get('color') or ['', ''])[1] if isinstance(pr.get('color'), list) else ''}
                          for pr in t.get('presets', [])]}
             for t in mine.get('tints', [])]
    return {'types': {0: 'Other', 1: 'Face', 2: 'Eyes', 3: 'Hair', 4: 'Facial hair', 5: 'Scar', 6: 'Eyebrows'},
            'defaults': [dict(key=p['part'][0], name=p['part'][1], type=kind_of(p['part'][0])) for p in mine.get('parts', []) if p.get('part')],
            'choices': choices, 'have': {k: kind_of(k) for k in have if k}, 'tints': tints}


IDLES = None        # (GameData, [(fid, edid, file, event, parent, {characters its conditions name with GetIsID})])
GET_IS_ID = 72


def _idles():
    global IDLES
    if IDLES is None or IDLES[0] is not GD:
        rows = []
        for fid in _types()[0].get('IDLE', ()):
            f = _global_fields(fid)
            d = {}
            for t, b in f:
                d.setdefault(t, b)
            who = {struct.unpack_from('<I', b, 12)[0] for t, b in f
                   if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == GET_IS_ID}
            an = d.get('ANAM') or b''
            rows.append((fid, GD.edid(fid), tes4.zstr(d.get('DNAM') or b''), tes4.zstr(d.get('ENAM') or b''),
                         struct.unpack_from('<I', an)[0] if len(an) >= 4 else 0, who))
        IDLES = (GD, rows)
    return IDLES[1]


def _race_anims(race):
    """{'skeleton': {sex: path}, 'behaviour': {sex: path}, 'attacks_from': race fid or 0} of a race: the skeleton
    is the ANAM after its first MNAM / FNAM, the behaviour graph the MODL after NAM3's MNAM / FNAM."""
    out = {'skeleton': {}, 'behaviour': {}, 'attacks_from': 0, 'attacks': 0}
    if race not in GD.forms or GD.forms[race][1].tag != 'RACE':
        return out
    section, sex = 'skeleton', None
    for t, b in _global_fields(race):
        if t in ('MNAM', 'FNAM'):
            sex = 'male' if t == 'MNAM' else 'female'
        elif t in ('NAM1', 'NAM0', 'NAM4', 'NAM5', 'NAM7', 'NAM8'):
            section = 'other'
        elif t == 'NAM3':
            section = 'behaviour'
        elif t == 'ANAM' and section == 'skeleton' and sex:
            out['skeleton'][sex] = tes4.zstr(b)
        elif t == 'MODL' and section == 'behaviour' and sex:
            out['behaviour'][sex] = tes4.zstr(b)
        elif t == 'ATKR' and len(b) >= 4:
            out['attacks_from'] = struct.unpack('<I', b[:4])[0]
        elif t == 'ATKE':
            out['attacks'] += 1
    return out


def animations(key):
    """What a character (or a race) moves with, for the sheet's Animations tab: its race's skeleton and behaviour
    graph for its sex (and whether the files are there), the race whose attacks it uses, its AI packages' idles,
    the idles whose conditions name it, and the idle tree of its behaviour graph (IDLE whose file is in the graph's
    folder; the roots as the Creation Kit's Animations window lists them)."""
    fid = GD.from_key(_new_rec(key)['_from']) if key.startswith('+R') else _rfid(key)
    tag = GD.forms[fid][1].tag
    plain = {p['path']: p for p in record_plain(key)}
    val = lambda p, d=None: plain[p]['value'] if p in plain else d
    link = lambda v: {'key': _rkey(v), 'name': _rec_name(v), 'edid': GD.edid(v) if v in GD.forms else ''}
    if tag == 'NPC_':
        race = _rfid(val('RNAM')) if val('RNAM') else 0
        sexes = ['female' if val('ACBS.flags', 0) & 1 else 'male']
    elif tag == 'RACE':
        race, sexes = fid, ['male', 'female']
    else:
        raise ValueError('Only characters and races have animations here.')
    ra = _race_anims(race)
    files = lambda d: [{'sex': s, 'path': d.get(s, ''), 'found': bool(d.get(s)) and bool(GD.find_file('meshes\\' + d[s].lstrip('\\/')))}
                       for s in sexes if d.get(s)]
    out = {'type': tag, 'race': link(race) if race else None, 'skeleton': files(ra['skeleton']),
           'behaviour': files(ra['behaviour']), 'attacks': ra['attacks'],
           'attacks_from': link(ra['attacks_from']) if ra['attacks_from'] else None, 'packages': [], 'own': []}
    idles = _idles()
    by_fid = {r[0]: r for r in idles}
    idle = lambda r: {'key': GD.key(r[0]), 'edid': r[1], 'event': r[3], 'file': r[2]}
    if tag == 'NPC_':
        own_atk = sum(1 for t, _b in (_global_fields(fid) if not key.startswith('+R') else []) if t == 'ATKE')
        out['own_attacks'] = own_atk
        for k, _nm in val('PKID', []):
            try:
                pf = _rfid(k)
            except (KeyError, ValueError):
                continue
            row = {'key': k, 'name': _rec_name(pf), 'idles': []}
            if pf in GD.forms and GD.forms[pf][1].tag == 'PACK':
                for t, b in _global_fields(pf):
                    if t == 'PKCU':
                        break
                    if t == 'IDLA':
                        row['idles'] += [idle(by_fid[v]) for v in struct.unpack('<%dI' % (len(b) // 4), b[:len(b) // 4 * 4]) if v in by_fid]
            out['packages'].append(row)
        out['own'] = [idle(r) for r in idles if fid in r[5]]
    graphs = {p.lower().rsplit('\\', 1)[0] for p in ra['behaviour'].values() if p}
    folder = lambda p: '\\'.join(p.lower().split('\\')[:2])
    want = {folder(g) for g in graphs}
    tree = [r for r in idles if r[2] and folder(r[2]) in want]
    out['graph'] = {'folder': sorted(want), 'count': len(tree),
                    'roots': sorted((idle(r) for r in tree if not r[4]), key=lambda x: x['edid'].lower())}
    return out


def perk_entry_points():
    """The perk entry points the game's perks use, learned from them (their names aren't in the game's files):
    [{entry, tabs (condition tabs it has), epft (the kind of value it takes, most often), functions, like: [perks]}]."""
    global PERK_POINTS
    if PERK_POINTS is not None and PERK_POINTS[0] is GD:
        return PERK_POINTS[1]
    seen, tree = {}, set()
    for fid in _types()[0].get('AVIF', ()):       # (the skill trees: the player's own perks name it best)
        i, rec = GD.forms[fid]
        for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
            if t == 'PNAM' and len(b) == 4:
                tree.add(GD.to_global(i, struct.unpack('<I', b)[0]))
    for fid in _types()[0].get('PERK', ()):
        i, rec = GD.forms[fid]
        sec, playable = None, False
        for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
            if t == 'DATA' and len(b) == 5:
                playable = b[3] == 1 and b[4] == 0
            if t == 'PRKE':
                sec = {'type': b[0] if b else -1}
            elif sec is not None and t == 'DATA' and sec['type'] == 2 and len(b) == 3:
                sec.update(entry=b[0], function=b[1], tabs=b[2])
            elif sec is not None and t == 'EPFT' and b:
                sec['epft'] = b[0]
            elif sec is not None and t == 'PRKC' and b:
                sec['tab'] = b[0]
            elif sec is not None and t == 'CTDA' and len(b) >= 16 and 'tab' in sec:
                sec.setdefault('tested', []).append((sec['tab'], _tab_kind(i, b)))
            elif t == 'PRKF' and sec and 'entry' in sec:
                e = seen.setdefault(sec['entry'], {'entry': sec['entry'], 'tabs': {}, 'epft': {}, 'functions': set(), 'like': [],
                                                   'tested': {}})
                for tab, kind in sec.get('tested', ()):
                    if kind:
                        votes = e['tested'].setdefault(tab, {})
                        votes[kind] = votes.get(kind, 0) + 1
                e['tabs'][sec['tabs']] = e['tabs'].get(sec['tabs'], 0) + 1
                e['epft'][sec.get('epft', 0)] = e['epft'].get(sec.get('epft', 0), 0) + 1
                e['functions'].add(sec['function'])
                name = GD.name(fid) or GD.edid(fid)
                # (the player's own perks name it best: Armsman, Haggling; a later rank shares the first's name)
                e['like'] = [(p or (x == name and fid in tree), x) for p, x in e['like']]
                if name not in [x for _p, x in e['like']]:
                    e['like'].append((fid in tree, name))
                sec = None
    def names(e):
        # (the first tab is always the perk's owner; the others by what the game's conditions in them test)
        n = max(max(e['tabs']), max(e['tested'], default=-1) + 1)
        return ['Perk owner' if t == 0 else max(e['tested'][t], key=e['tested'][t].get) if e['tested'].get(t)
                else 'Tab %d' % (t + 1) for t in range(n)]
    out = [{'entry': e['entry'], 'tabs': max(e['tabs'], key=e['tabs'].get), 'epft': max(e['epft'], key=e['epft'].get),
            'functions': sorted(e['functions']), 'tab_names': names(e),
            # (named after the skill trees' perks first, then names in words without numbers)
            'like': [n for _p, n in sorted(e['like'], key=lambda x: (not x[0], (' ' not in x[1]) + any(c.isdigit() for c in x[1])))][:4]}
           for e in sorted(seen.values(), key=lambda e: e['entry'])]
    PERK_POINTS = (GD, out)
    return out


# ---------- game settings, relationships, skill trees (schema GMST, RELA, AVIF) ----------
_official = {}      # {id(GD): the game's own plugins, lower case}


def _official_set():
    if id(GD) not in _official:
        _official.clear()
        _official[id(GD)] = {n.lower() for n in gamedata.official_plugins(GD.data_dir)}
    return _official[id(GD)]


def _gmst_value(i, rec, fid):
    fields = list(tes4.iter_subrecords(GD.plugins[i].data(rec)))
    kind = schema.gmst_kind(fields)
    b = next((b for t, b in fields if t == 'DATA'), b'')
    if kind == 'text':
        return kind, GD.text(i, 'GMST', 'DATA', b, fid)
    if len(b) != 4:
        return kind, None
    return kind, struct.unpack('<f' if kind == 'float' else '<I' if kind == 'bool' else '<i', b)[0]


def _same_value(kind, a, b):
    if kind == 'float' and a is not None and b is not None:     # (as the file holds it: 32-bit)
        return struct.pack('<f', float(a)) == struct.pack('<f', float(b))
    return a == b


def game_settings():
    """Every game setting of the load order (the CK's Gameplay > Settings): [{key, edid, kind (text, float, int,
    bool: the editor ID's first letter), value (unsaved changes laid in), game (the game's own files' value), plugin
    (the file it comes from), edited (changed since Save), changed (differs from the game's)}]."""
    off = _official_set()
    out = []
    for fid in _types()[0].get('GMST', ()):
        i, rec = GD.forms[fid]
        if rec.tag != 'GMST' or rec.flags & tes4.DELETED:
            continue
        key = GD.key(fid)
        kind, value = _gmst_value(i, rec, fid)
        ch = ED.records.get('%' + key)
        if ch and 'DATA' in ch:
            value = ch['DATA']
        game = next(((j, r) for j, r in reversed(GD.versions.get(fid) or [(i, rec)]) if GD.names[j] in off), None)
        default = _gmst_value(game[0], game[1], fid)[1] if game else None
        out.append({'key': key, 'edid': GD.edid(fid), 'kind': kind, 'value': value, 'game': default,
                    'plugin': fname(i), 'edited': bool(ch),
                    'changed': game is None or not _same_value(kind, value, default)})
    out.sort(key=lambda r: r['edid'].lower())
    return {'settings': out}


def _npc_key(key):
    """A character record's key ('+R…' for a new one), or ValueError."""
    if key.startswith('+R'):
        if _new_rec(key)['_type'] != 'NPC_':
            raise ValueError('Relationships are between characters.')
        return key
    fid = GD.from_key(key)
    if fid not in GD.forms or GD.forms[fid][1].tag != 'NPC_':
        raise ValueError('Relationships are between characters.')
    return key


def _rela_all():
    """Every relationship as it stands with these edits: [{key, edid, parent, child, rank, flags, assoc, new}],
    forms as keys; ones taken away left out."""
    rows = []
    for fid in _types()[0].get('RELA', ()):
        i, rec = GD.forms[fid]
        key = GD.key(fid)
        ch = ED.records.get('%' + key)
        if rec.tag != 'RELA' or rec.flags & tes4.DELETED or (ch and ch.get('_deleted')):
            continue
        if ch:
            d = {p['path'].split('.')[1]: p['value'] for p in record_plain(fid) if p['path'].startswith('DATA.')}
        else:
            b = GD.plugins[i].fields(rec).get('DATA', b'')
            if len(b) != 16:
                continue
            par, chd, rank, _u, fl, ast = struct.unpack('<IIHBBI', b)
            k = lambda v: _rkey(GD.to_global(i, v)) if v else ''
            d = {'parent': k(par), 'child': k(chd), 'rank': rank, 'flags': fl, 'assoc': k(ast)}
        rows.append(dict(d, key=key, edid=GD.edid(fid), new=False))
    for k, e in ED.records.items():
        if e.get('_type') == 'RELA' and '_from' in e:
            d = {p['path'].split('.')[1]: p['value'] for p in record_plain(k[1:]) if p['path'].startswith('DATA.')}
            rows.append(dict(d, key=k[1:], edid=e.get('EDID', ''), new=True))
    return rows


def relationships(npc):
    """Everyone a character is related to, from either side: [{key, edid, new, is ('parent' | 'child': which side
    this character is), other: [key, name], rank, rank_name, assoc: [key, name], secret}]."""
    npc = _npc_key(npc)
    named = lambda k: [k, _rec_name(_rfid(k)) if k else '']
    out = []
    for r in _rela_all():
        if npc not in (r.get('parent'), r.get('child')):
            continue
        side = 'parent' if r.get('parent') == npc else 'child'
        other = r.get('child') if side == 'parent' else r.get('parent')
        out.append({'key': r['key'], 'edid': r['edid'], 'new': r['new'], 'is': side, 'other': named(other or ''),
                    'rank': r.get('rank', 0), 'rank_name': schema.RELA_RANKS.get(r.get('rank'), str(r.get('rank'))),
                    'assoc': named(r.get('assoc') or ''), 'secret': bool((r.get('flags') or 0) & 0x80)})
    out.sort(key=lambda r: (r['rank'], r['other'][1].lower()))
    return {'relationships': out, 'ranks': [[k, v] for k, v in schema.RELA_RANKS.items()]}


def _edid_of(key):
    return (_new_rec(key).get('EDID') or '') if key.startswith('+R') else GD.edid(GD.from_key(key))


def relationship_add(body):
    """A new relationship ({npc, other, is: 'parent' (default) | 'child', rank, assoc, secret}): a new RELA record,
    made as the CK makes one (a game relationship's fields replaced), one Undo."""
    npc, other = _npc_key(body['npc']), _npc_key(body['other'])
    if npc == other:
        raise ValueError('Someone can\'t be related to themselves.')
    parent, child = (other, npc) if body.get('is') == 'child' else (npc, other)
    rank = int(body.get('rank', 3))
    if rank not in schema.RELA_RANKS:
        raise ValueError('No such rank.')
    assoc = body.get('assoc') or ''
    if assoc:
        f = _rfid(assoc)
        if f not in GD.forms or GD.forms[f][1].tag != 'ASTP':
            raise ValueError('An association is an Association Type record.')
    tpl = _template('RELA', lambda f, i, rec: set(GD.plugins[i].fields(rec)) == {'EDID', 'DATA'})
    stem = lambda k: re.sub(r'\W', '', _edid_of(k))[:24] or 'Someone'
    base = stem(parent) + stem(child)
    edid, n = base, 1
    while _edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    key = ED.new_record_key()
    e = {'_from': tpl, '_type': 'RELA', 'EDID': edid, '_only': ['EDID', 'DATA'], 'DATA.parent': parent,
         'DATA.child': child, 'DATA.rank': rank, 'DATA.flags': 0x80 if body.get('secret') else 0, 'DATA.assoc': assoc}
    ED.apply('Relationship: %s and %s' % (_rec_name(_rfid(parent)), _rec_name(_rfid(child))), {'%' + key: e})
    return {'edits': ED.summary(), 'key': key}


# ---------- Player home (right-click in an interior › Make it a player home…) ----------
# As the game's own houses are (measured over Breezehome, Honeyside, Proudspire, Vlindrel Hall, Hjerim, 30 Nov 2026):
# the encounter zone NoResetZone (never resets: what's left there stays); a location of its own with LocTypeDwelling,
# LocTypeHouse and LocTypePlayerHouse (spouses move to such a place; the game's lines about the player's house look for
# it), inside the location the cell had; the cell Public (no trespassing) with no owner; the player's bed owned by
# PlayerBedOwnership (the bed of the player and a spouse), a housecarl's by PlayerHousecarlFaction; the doors leading
# out owned by PlayerFaction (their locks are the player's).
HOME = {'zone': 'Skyrim.esm:0F90B1', 'like': 'Skyrim.esm:01F86F', 'bed': 'PlayerBedOwnership',
        'housecarl': 'PlayerHousecarlFaction', 'doors': 'PlayerFaction',
        'keywords': ('LocTypeDwelling', 'LocTypeHouse', 'LocTypePlayerHouse')}
PUBLIC_AREA = 0x20


def _by_edid(edid, rtype=None):
    for fid in _edid_all().get(edid.lower(), ()):
        if rtype is None or GD.forms[fid][1].tag == rtype:
            return GD.key(fid)
    return None


def _home_things(ck):
    things = cell(ck)['things'] if ck.startswith('+C') else cell_things(GD.from_key(ck))
    return [t for t in things if t.get('state') != 'removed']


def _beds(things):
    """The beds placed here, biggest first (a double before a single, a child's bed last; bedrolls left out)."""
    out = []
    for t in things:
        e = (t.get('base') or '').lower()
        if t.get('type') != 'FURN' or 'bed' not in e or 'bedroll' in e:
            continue
        ob = _obnd(t.get('bkey')) if t.get('bkey') else None
        area = abs((ob[3] - ob[0]) * (ob[4] - ob[1])) if ob else 0
        out.append((('child' in e), -area, t['key'], t))
    return [x[3] for x in sorted(out, key=lambda x: x[:3])]


def home_info(ck):
    """{cell, name, home (it is one already), location, beds: [[key, name]], doors, respawns: [names of containers that
    respawn: what's put in them can go]}."""
    if not (ck.startswith('+C') or GD.from_key(ck) in GD.interiors):
        raise ValueError('A player home is an interior: open one.')
    cp = cellprops.current(GD, ED, ck)
    loc = cp.get('location')
    kws = set()
    if loc:
        try:
            kws = {(k[0] if isinstance(k, list) else k) for k in (_plain_of(loc).get('KWDA') or [])}
        except (KeyError, ValueError):
            pass
    ph = _by_edid('LocTypePlayerHouse', 'KYWD')
    things = _home_things(ck)
    respawns = []
    for t in things:
        if t.get('type') == 'CONT' and t.get('bkey'):
            try:
                i, rec = GD.forms[_base_fid(t['bkey'])]
                d = GD.plugins[i].fields(rec).get('DATA', b'\0')
                if d[0] & 2:
                    respawns.append(t.get('name') or t.get('base'))
            except (KeyError, ValueError):
                pass
    name = ED.places[ck].get('name') if ck.startswith('+C') else (ED.cellinfo.get('@' + ck) or {}).get('name', GD.name(GD.from_key(ck)))
    return {'cell': ck, 'name': name or '', 'home': bool(ph and ph in kws and cp.get('zone') == HOME['zone']),
            'location': [loc, _label(loc)] if loc else None, 'zone': cp.get('zone'),
            'beds': [[t['key'], t.get('name') or t.get('base')] for t in _beds(things)],
            'doors': sum(1 for t in things if t.get('door')), 'respawns': sorted(set(respawns))}


def home_make(body):
    """{cell, housecarl (a second bed for a housecarl), name}: the cell made a player home as the game's are. One Undo."""
    ck = body['cell']
    info = home_info(ck)
    name = (body.get('name') or info['name'] or 'Home').strip()
    label = 'Player home: %s' % name
    start = len(ED.undo)
    cp = cellprops.current(GD, ED, ck)
    # (a location of its own, inside the one the cell had, unless it has a player house location already)
    loc = cp.get('location')
    ph = _by_edid('LocTypePlayerHouse', 'KYWD')
    kws = set()
    if loc:
        try:
            kws = {(k[0] if isinstance(k, list) else k) for k in (_plain_of(loc).get('KWDA') or [])}
        except (KeyError, ValueError):
            pass
    if ph not in kws:
        stem = re.sub(r'[^A-Za-z0-9]', '', name)[:40] or 'Home'
        edid, n = stem + 'Location', 1
        while _edid_taken(edid):
            n += 1
            edid = '%sLocation%d' % (stem, n)
        key = ED.new_record_key()
        e = {'_from': HOME['like'], '_type': 'LCTN', 'EDID': edid, '_only': ['EDID', 'FULL', 'KWDA'] + (['PNAM'] if loc else []),
             'FULL': name, 'KWDA': [k for k in (_by_edid(w, 'KYWD') for w in HOME['keywords']) if k]}
        if loc:
            e['PNAM'] = loc
        ED.apply(label, {'%' + key: e})
        loc = key
    props = {'zone': HOME['zone'], 'location': loc, 'flags': (cp.get('flags') or 0) | PUBLIC_AREA}
    if cp.get('owner'):
        props['owner'] = None
    cellprops.set_props(GD, ED, {'id': ck, 'props': props}, lambda *a: None)
    # (the player's bed; a housecarl's when asked and there's another; the doors out)
    beds = _beds(_home_things(ck))
    own = []
    if beds:
        own.append((beds[0]['key'], _by_edid(HOME['bed'], 'FACT')))
    if body.get('housecarl') and len(beds) > 1:
        own.append((beds[1]['key'], _by_edid(HOME['housecarl'], 'FACT')))
    for t in _home_things(ck):
        if t.get('door'):
            own.append((t['key'], _by_edid(HOME['doors'], 'FACT')))
    for k, fac in own:
        if fac:
            ref_props_set({'key': k, 'set': {'owner': {'owner': fac, 'rank': None}}})
    if len(ED.undo) - start > 1:
        ED.merge_last(len(ED.undo) - start, label)
    return {'edits': ED.summary(), 'home': home_info(ck), 'bed': beds[0]['key'] if beds else None,
            'doors': sum(1 for k, f in own if f and f == _by_edid(HOME['doors'], 'FACT'))}


# ---------- Companions (right-click a person › Companion…): follower, spouse, friend of the player ----------
# As the game's own followers and spouses are made (measured from its records, 30 Nov 2026): the generic "Follow me.
# I need your help." line asks PotentialFollowerFaction (the game's followers rank 0, CurrentFollowerFaction -1),
# not a Hireling, a voice in VoicesFollowerAll and GetRelationshipRank with the player >= 1 (Friend); marriage asks
# PotentialMarriageFaction, a voice in VoicesMarriageAll and the same friendship. The game's followers behave alike:
# aggressive, brave, no crimes, helps allies (Uthgerd, Faendal, Jenassa...).
COMPANION = {'follower': ('Skyrim.esm:05C84D', 0), 'current': ('Skyrim.esm:05C84E', -1),
             'spouse': ('Skyrim.esm:019809', 0), 'voices_follower': 'Skyrim.esm:0C78E7',
             'voices_spouse': 'Skyrim.esm:047A00', 'player': 'Skyrim.esm:000007'}
FOLLOWER_AI = {'AIDT.aggression': 1, 'AIDT.confidence': 3, 'AIDT.morality': 3, 'AIDT.assistance': 1}


def _plain_of(key):
    return {p['path']: p['value'] for p in record_plain(key if key.startswith('+R') else GD.from_key(key))}


def _flst_keys(key):
    """The forms in a form list, as keys."""
    try:
        got = _plain_of(key).get('LNAM') or []
    except (KeyError, ValueError):
        return []
    return [v[0] if isinstance(v, list) else v for v in got]


def companion_get(npc):
    """{follower, spouse, friend: the player's relationship (rank name) or None, voice: [key, name], voice_ok:
    {follower, spouse}, voices: {follower, spouse: [[key, name]] of this person's sex}, behaves (as the game's
    followers), unique}."""
    npc = _npc_key(npc)
    p = _plain_of(npc)
    facs = {r['faction'][0]: r['rank'] for r in p.get('SNAM') or []}
    voice = p.get('VTCK') or ['', '']
    voice = voice[0] if isinstance(voice, list) else voice
    female = bool((p.get('ACBS.flags') or 0) & 1)
    rel = next((r for r in relationships(npc)['relationships'] if r['other'][0] == COMPANION['player']), None)

    def voices(lst):
        out = []
        for k in _flst_keys(COMPANION[lst]):
            e = _edid_of(k)
            if e.lower().startswith('female') == female:
                out.append([k, e])
        return sorted(out, key=lambda v: v[1])
    vf, vs = voices('voices_follower'), voices('voices_spouse')
    return {'npc': npc, 'name': _rec_name(_rfid(npc)), 'follower': COMPANION['follower'][0] in facs,
            'spouse': COMPANION['spouse'][0] in facs,
            'friend': rel['rank_name'] if rel and rel['rank'] <= 3 else None,
            'friend_key': rel['key'] if rel else None,
            'voice': [voice, _edid_of(voice) if voice else ''],
            'voice_ok': {'follower': any(v[0] == voice for v in vf), 'spouse': any(v[0] == voice for v in vs)},
            'voices': {'follower': vf, 'spouse': vs},
            'behaves': all(p.get(k) == v for k, v in FOLLOWER_AI.items()),
            'unique': bool((p.get('ACBS.flags') or 0) & 0x20)}


def companion_set(body):
    """{npc, follower, spouse, voice (a voice type key, or none to keep), behave (the game's followers' behaviour)}:
    the person made (or no longer) a follower / someone to marry, as the game's own are; made the player's friend
    when either is on and they aren't one yet. One Undo."""
    npc = _npc_key(body['npc'])
    now = companion_get(npc)
    p = _plain_of(npc)
    rows = [dict({'faction': r['faction'][0], 'rank': r['rank']}, **({'_n': r['_n']} if '_n' in r else {}))
            for r in p.get('SNAM') or []]
    keep = {COMPANION['follower'][0], COMPANION['current'][0], COMPANION['spouse'][0]}
    rows = [r for r in rows if r['faction'] not in keep or
            (r['faction'] == COMPANION['spouse'][0] and body.get('spouse')) or
            (r['faction'] != COMPANION['spouse'][0] and body.get('follower'))]
    have = {r['faction'] for r in rows}
    if body.get('follower'):
        for k in ('follower', 'current'):
            if COMPANION[k][0] not in have:
                rows.append({'faction': COMPANION[k][0], 'rank': COMPANION[k][1]})
    if body.get('spouse') and COMPANION['spouse'][0] not in have:
        rows.append({'faction': COMPANION['spouse'][0], 'rank': COMPANION['spouse'][1]})
    ch = {'SNAM': rows}
    if body.get('voice'):
        if _rec_type(body['voice']) != 'VTYP':
            raise ValueError('A voice is a Voice Type record.')
        ch['VTCK'] = body['voice']
    if body.get('behave'):
        ch.update(FOLLOWER_AI)
    who = now['name'] or npc
    label = 'Companion: %s' % who
    start = len(ED.undo)
    record_edit({'key': npc, 'set': ch, 'label': label})
    if (body.get('follower') or body.get('spouse')) and not now['friend']:
        if now['friend_key']:           # (an acquaintance or worse already: raised to Friend, not a second one made)
            record_edit({'key': now['friend_key'], 'set': {'DATA.rank': 3}, 'label': label})
        else:
            relationship_add({'npc': npc, 'other': COMPANION['player'], 'rank': 3})     # (Friend: rank 1 in game terms)
    if len(ED.undo) - start > 1:
        ED.merge_last(len(ED.undo) - start, label)
    return {'edits': ED.summary(), 'companion': companion_get(npc)}


def relationship_remove(body):
    """A relationship taken away ({key}), one Undo: a new one is deleted; one of the load order's is written into
    the plugin marked deleted (as the CK deletes a record)."""
    key = body['key']
    if key.startswith('+R'):
        return record_delete(body)
    fid = GD.from_key(key)
    if fid not in GD.forms or GD.forms[fid][1].tag != 'RELA':
        raise ValueError('That isn\'t a relationship.')
    ED.apply('Remove relationship %s' % (GD.edid(fid) or key), {'%' + key: {'_deleted': True}})
    return {'edits': ED.summary()}


def skill_trees_of(key):
    """The skill trees (AVIF) a perk is in, with these edits: [{key, name}]. The game's perk menus show only those."""
    v = _rfid(key)
    out = []
    avifs = [(GD.key(f), f) for f in _types()[0].get('AVIF', ())]
    avifs += [(k[1:], None) for k, e in ED.records.items() if e.get('_type') == 'AVIF' and '_from' in e]
    for k, fid in avifs:
        if fid is None or '%' + k in ED.records:
            tree = next((p['value'] for p in record_plain(k if fid is None else fid) if p['path'] == 'PNAM'), [])
            hit = any((n.get('perk') or [''])[0] == key for n in tree)
        else:
            i, rec = GD.forms[fid]
            perks = (struct.unpack('<I', b)[0] for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec))
                     if t == 'PNAM' and len(b) == 4)
            hit = any(p and GD.to_global(i, p) == v for p in perks)
        if hit:
            out.append({'key': k, 'name': _rec_name(_rfid(k))})
    return {'trees': out}


# ---------- scripts attached to records and references (vmad.py) ----------
SCRIPTABLE = {'ACTI', 'ALCH', 'AMMO', 'ARMO', 'BOOK', 'CONT', 'DOOR', 'FLOR', 'FURN', 'INGR', 'KEYM', 'LIGH', 'MGEF',
              'MISC', 'NPC_', 'SCRL', 'SLGM', 'TREE', 'WEAP', 'MSTT', 'APPA'}


def _vmad_of(fields, rtype=None):
    b = next((b for t, b in fields if t == 'VMAD'), None)
    if b is None:
        return {'version': 5, 'objfmt': 2, 'scripts': []}
    return vmad.decode(b, lambda v: _rkey(v) if v >> 24 == NEW_TOP or v in GD.forms or (v >> 24) < len(GD.plugins) else '',
                       _rec_name, rtype)


def vmad_get(key):
    """The scripts on a record or a reference, with the unsaved edits laid over. editable: False (with why) for
    what can't be changed here."""
    out = {'key': key, 'editable': True}
    if key.startswith('+R'):
        e = _new_rec(key)
        got = e.get('VMAD') or _vmad_of(_global_fields(GD.from_key(e['_from'])), e['_type'])
        if e['_type'] not in SCRIPTABLE:
            out.update(editable=False, why='%s records don\'t take scripts here.' % e['_type'])
    elif key.startswith('+'):
        e = ED.new.get(key)
        if e is None:
            raise KeyError(key)
        got = e.get('vmad') or {'version': 5, 'objfmt': 2, 'scripts': []}
    else:
        fid = GD.from_key(key)
        rec = GD.forms[fid][1]
        if rec.tag in ('REFR', 'ACHR'):
            st = ED.refs.get(key)
            got = st['vmad'] if st and 'vmad' in st else _vmad_of(_global_fields(fid))
        else:
            ch = ED.records.get('%' + key, {})
            got = ch['VMAD'] if 'VMAD' in ch else _vmad_of(_global_fields(fid), rec.tag)
            if rec.tag not in SCRIPTABLE or not schema.editable(rec.tag):
                out.update(editable=False, why='%s records\' scripts can\'t be changed here yet.' % rec.tag)
    if got is None:
        got = {'version': 5, 'objfmt': 2, 'scripts': []}
        out.update(editable=False, why='Its scripts carry quest or dialogue fragments: they can\'t be changed here yet.')
    out['vmad'] = got
    return out


def vmad_set(body):
    """The scripts on a record or a reference ({key, vmad: vmad.py's shape}): one Undo."""
    key, v = body['key'], body['vmad']
    label = body.get('label') or 'Change scripts'
    for k in vmad.keys_in(v):
        if k.startswith('+') and not k.startswith('+R'):
            raise ValueError('A thing placed since the last Save has no form ID yet: Save, then point a script at it.')
    if not vmad_get(key)['editable']:
        raise ValueError(vmad_get(key).get('why') or 'Its scripts can\'t be changed here.')
    vmad.encode(v, lambda k: _rfid(k) if k else 0)          # (checked now, not at Save)
    for s in v['scripts']:
        if not scripts.NAME.match(s['name']):
            raise ValueError('%s isn\'t a script name.' % s['name'])
    if key.startswith('+R') or (not key.startswith('+') and GD.forms[GD.from_key(key)][1].tag not in ('REFR', 'ACHR')):
        return record_edit({'key': key, 'set': {'VMAD': v}, 'label': label})
    for k in vmad.keys_in(v):
        if not k.startswith('+R'):
            f = GD.from_key(k)
            if not (f in GD.forms or (f & 0xFFFFFF) < 0x800):
                raise ValueError('%s isn\'t loaded.' % k)
    if key.startswith('+'):
        ED.apply(label, {key: dict(ED.new[key], vmad=v)})
    else:
        ED.apply(label, {key: dict(_ref_state(key), vmad=v)})
    return {'edits': ED.summary(), 'vmad': vmad_get(key)['vmad']}


# ---------- Auto-fill (the CK's Properties › Auto-Fill All): a property named like a record's editor ID gets it ----------
# Papyrus types to the record types a property of that type holds (a script type of one's own, extending one of
# these, isn't known here: then any record but a placed thing). ObjectReference / Actor take placed things.
PAPYRUS_TYPES = {
    'actor': ('ACHR',), 'objectreference': ('REFR', 'ACHR'), 'actorbase': ('NPC_',), 'quest': ('QUST',),
    'globalvariable': ('GLOB',), 'keyword': ('KYWD',), 'locationreftype': ('LCRT',), 'formlist': ('FLST',),
    'miscobject': ('MISC',), 'weapon': ('WEAP',), 'armor': ('ARMO',), 'ammo': ('AMMO',), 'spell': ('SPEL',),
    'faction': ('FACT',), 'message': ('MESG',), 'book': ('BOOK',), 'key': ('KEYM',), 'potion': ('ALCH',),
    'ingredient': ('INGR',), 'location': ('LCTN',), 'sound': ('SNDR',), 'static': ('STAT',), 'activator': ('ACTI',),
    'container': ('CONT',), 'door': ('DOOR',), 'light': ('LIGH',), 'outfit': ('OTFT',), 'leveleditem': ('LVLI',),
    'leveledactor': ('LVLN',), 'leveledspell': ('LVSP',), 'package': ('PACK',), 'scene': ('SCEN',),
    'topic': ('DIAL',), 'topicinfo': ('INFO',), 'encounterzone': ('ECZN',), 'imagespacemodifier': ('IMAD',),
    'perk': ('PERK',), 'race': ('RACE',), 'class': ('CLAS',), 'shout': ('SHOU',), 'wordofpower': ('WOOP',),
    'visualeffect': ('RFCT',), 'effectshader': ('EFSH',), 'explosion': ('EXPL',), 'projectile': ('PROJ',),
    'hazard': ('HAZD',), 'magiceffect': ('MGEF',), 'enchantment': ('ENCH',), 'scroll': ('SCRL',),
    'soulgem': ('SLGM',), 'furniture': ('FURN',), 'flora': ('FLOR',), 'idle': ('IDLE',), 'musictype': ('MUSC',),
    'worldspace': ('WRLD',), 'cell': ('CELL',), 'camerashot': ('CAMS',), 'impactdataset': ('IPDS',),
    'shaderparticlegeometry': ('SPGD',), 'textureset': ('TXST',), 'voicetype': ('VTYP',),
    'weather': ('WTHR',), 'headpart': ('HDPT',), 'art': ('ARTO',), 'colorform': ('CLFM',), 'constructibleobject': ('COBJ',),
    'apparatus': ('APPA',), 'associationtype': ('ASTP',), 'combatstyle': ('CSTY',), 'equipslot': ('EQUP',),
    'tree': ('TREE',), 'talkingactivator': ('TACT',), 'form': None,
}


def _fits_papyrus(of, rtype):
    """A record of this type can stand in a property declared as `of` (a type of one's own: anything not placed)."""
    want = PAPYRUS_TYPES.get(of.lower(), ())
    return want is None or (rtype in want if want else rtype not in ('REFR', 'ACHR'))
_EDID_ALL = {}


def _edid_all():
    """{editor ID lower case: [form IDs]} of every form loaded, placed things too (made once a load)."""
    if _EDID_ALL.get('gd') is not GD:
        idx = {}
        for fid in GD.forms:
            e = GD.edid(fid)
            if e:
                idx.setdefault(e.lower(), []).append(fid)
        _EDID_ALL.clear()
        _EDID_ALL.update(gd=GD, idx=idx)
    return _EDID_ALL['idx']


def script_autofill(body):
    """{key}: every Object property of the scripts on it that isn't set, filled with the record (or placed thing)
    whose editor ID is the property's name and whose kind its type takes, as the CK's Auto-Fill All: one Undo.
    {filled: [names], left: [names with no match], edits, vmad}."""
    key = body['key']
    got = vmad_get(key)
    if not got['editable']:
        raise ValueError(got.get('why') or 'Its scripts can\'t be changed here.')
    v = json.loads(json.dumps(got['vmad']))
    idx = _edid_all()
    mine = {(e.get('EDID') or '').lower(): k[1:] for k, e in ED.records.items() if '_from' in e and e.get('EDID')}
    filled, left = [], []
    for s in v['scripts']:
        have = {p['name'].lower() for p in s['props']}
        for d in scripts.properties(s['name']):
            if d['type'] != 1 or d['name'].lower() in have:
                continue
            low = d['name'].lower()
            pick = mine[low] if low in mine and _fits_papyrus(d['of'], _rec_type(mine[low])) else None
            for fid in idx.get(low, ()):
                if pick:
                    break
                if _fits_papyrus(d['of'], GD.forms[fid][1].tag):
                    pick = GD.key(fid)
            if pick:
                s['props'].append({'name': d['name'], 'type': 1, 'status': 1, 'value': [pick, _label(pick), -1]})
                filled.append(d['name'])
            else:
                left.append(d['name'])
    if not filled:
        return {'filled': [], 'left': left, 'edits': ED.summary(), 'vmad': got['vmad']}
    r = vmad_set({'key': key, 'vmad': v, 'label': 'Auto-fill %d propert%s' % (len(filled), 'y' if len(filled) == 1 else 'ies')})
    return dict(r, filled=filled, left=left)


# ---------- a placed thing's properties (refprops.py): owner, lock, enable parent, linked refs… ----------
def _ref_type(key):
    """'REFR' / 'ACHR' for a placed reference's key (one the load order has or one placed since Save), else None."""
    if key.startswith('+R') or key.startswith('+C'):
        return None
    if key.startswith('+'):
        e = ED.new.get(key)
        if e is None:
            return None
        bt = _new_rec(e['base'])['_type'] if e['base'].startswith('+R') else GD.forms[GD.from_key(e['base'])][1].tag
        return 'ACHR' if bt == 'NPC_' else 'REFR'
    try:
        fid = GD.from_key(key)
    except (KeyError, ValueError):
        return None
    return GD.forms[fid][1].tag if fid in GD.ref_cell and fid in GD.forms else None


def _rec_type(key):
    """A record key's type (a new record's too), else None."""
    if key.startswith('+R'):
        e = ED.records.get('%' + key)
        return e.get('_type') if e else None
    try:
        fid = GD.from_key(key)
    except (KeyError, ValueError):
        return None
    return GD.forms[fid][1].tag if fid in GD.forms else None


def _ref_base(key):
    """(base key, base type) of a placed reference."""
    if key.startswith('+'):
        b = ED.new[key]['base']
        return b, _rec_type(b)
    b = _base_of(key)
    return GD.key(b), GD.forms[b][1].tag if b in GD.forms else None


def _props_of(key):
    """Every property of a placed reference as the load order has it (none for one placed since Save)."""
    if key.startswith('+'):
        return refprops.decode([], None, 0)
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]

    def key_of(v):
        g = GD.to_global(i, v)
        return GD.key(g) if g in GD.forms or (g & 0xFFFFFF) < 0x800 else None
    return refprops.decode(list(tes4.iter_subrecords(GD.plugins[i].data(rec))), key_of, rec.flags,
                           lambda b: GD.text(i, rec.tag, 'FULL', b, fid))


def ref_props(key):
    """A placed reference's properties with the unsaved edits laid over, and what the page needs to show them: its
    base's type, names for every key, which were changed."""
    if not _ref_type(key):
        raise ValueError('%s isn\'t a placed reference.' % key)
    st = ED.get(key) or {}
    changed = st.get('props') or {}
    props = dict(_props_of(key), **changed)
    if st.get('removed'):
        props['disabled'] = True
    bkey, btype = _ref_base(key)
    names = {}
    for k in refprops.keys_in(props):
        try:
            if _ref_type(k):
                names[k] = _rec_name(GD.from_key(k)) if not k.startswith('+') else \
                    '%s (placed, new)' % _rec_name(_base_fid(ED.new[k]['base']))
            else:
                names[k] = _rec_name(_rfid(k))
        except Exception:
            names[k] = k
    return {'key': key, 'type': _ref_type(key), 'base': bkey, 'base_type': btype, 'map_marker': bkey == refprops.MAP_MARKER,
            'props': props, 'changed': sorted(changed), 'names': names,
            'lists': {'lock': refprops.LOCK_LEVELS, 'levelmod': refprops.LEVEL_MODS, 'marker': refprops.MARKER_TYPES},
            'faction': bool(props.get('owner') and props['owner'].get('owner') and _rec_type(props['owner']['owner']) == 'FACT')}


def _check_prop(name, v, keys):
    """A property's value as the page sent it, checked and tidied (empty = none)."""
    def rec(k, types, what):
        if not k:
            return None
        t = _rec_type(k)
        if t not in types:
            raise ValueError('%s must be %s.' % (what, ' or '.join(types)))
        return k

    def ref(k, what):
        if not k:
            return None
        if not _ref_type(k):
            raise ValueError('%s must be a placed thing.' % what)
        if k in keys:
            raise ValueError('A thing can\'t be its own %s.' % what.lower())
        return k

    def num(x, kind=float):
        if x is None or x == '':
            return None
        return kind(x)
    if name not in refprops.TAGS:
        raise ValueError('No property %s.' % name)
    if name in ('persistent', 'disabled', 'sandbox'):
        return bool(v)
    if v is None or v == '' or v == []:
        return None if name not in ('linked', 'loctypes') else []
    if name == 'owner':
        o = rec(v.get('owner'), ('FACT', 'NPC_'), 'An owner')
        if not o:
            return None
        rank = num(v.get('rank'), int) if _rec_type(o) == 'FACT' else None
        return {'owner': o, 'rank': rank}
    if name == 'lock':
        level = int(v.get('level', 1))
        if level not in (0,) + tuple(n for n, _x in refprops.LOCK_LEVELS):
            raise ValueError('A lock level is one of %s.' % ', '.join(x for _n, x in refprops.LOCK_LEVELS))
        return {'level': level, 'key': rec(v.get('key'), ('KEYM',), 'A key'), 'leveled': bool(v.get('leveled'))}
    if name == 'parent':
        r = ref(v.get('ref'), 'Enable parent')
        return {'ref': r, 'opposite': bool(v.get('opposite')), 'popin': bool(v.get('popin'))} if r else None
    if name == 'linked':
        return [{'keyword': rec(x.get('keyword'), ('KYWD',), 'A linked reference\'s keyword'),
                 'ref': ref(x.get('ref'), 'Linked reference')} for x in v if x.get('ref')]
    if name == 'activate':
        refs = [{'ref': ref(x.get('ref'), 'Activate parent'), 'delay': num(x.get('delay')) or 0.0}
                for x in v.get('refs', []) if x.get('ref')]
        return {'parent_only': bool(v.get('parent_only')), 'refs': refs} if refs else None
    if name == 'loctypes':
        return [rec(x, ('LCRT',), 'A location ref type') for x in v if x]
    if name == 'zone':
        return rec(v, ('ECZN',), 'An encounter zone')
    if name == 'count':
        n = num(v, int)
        if n is not None and not 1 <= n <= 0x7FFFFFFF:
            raise ValueError('A count is 1 or more.')
        return n
    if name == 'levelmod':
        n = num(v, int)
        if n is not None and not 0 <= n < len(refprops.LEVEL_MODS):
            raise ValueError('A level modifier is one of %s.' % ', '.join(refprops.LEVEL_MODS))
        return n
    if name in ('health', 'charge', 'radius'):
        return num(v)
    if name == 'light':
        return {x: num(v.get(x)) or 0.0 for x in ('fov', 'fade', 'cap', 'bias')}
    if name == 'marker':
        t = int(v.get('type', 0))
        if not 0 <= t < 256:
            raise ValueError('No such map marker type.')
        return {'name': str(v.get('name') or ''), 'flags': int(v.get('flags', 0)) & 7, 'type': t}
    raise ValueError(name)


def ref_props_set(body):
    """Properties of one or several placed references ({keys: [...] or key, set: {name: value}}): one Undo."""
    keys = body.get('keys') or [body['key']]
    for k in keys:
        if not _ref_type(k):
            raise ValueError('%s isn\'t a placed reference.' % k)
    sets = {n: _check_prop(n, v, keys) for n, v in body['set'].items()}
    changes = {}
    for k in keys:
        st = _ref_state(k)
        props = dict(st.get('props') or {})
        props.update(sets)
        st = dict(st, props=props)
        if 'disabled' in sets and st.get('removed') and not sets['disabled']:
            pass                                # (a removed thing stays removed: Revert or Undo brings it back)
        changes[k] = st
    first = next(iter(sets), '')
    label = body.get('label') or {'owner': 'Owner', 'lock': 'Lock', 'parent': 'Enable parent', 'linked': 'Linked references',
                                  'activate': 'Activate parents', 'loctypes': 'Location ref type', 'zone': 'Encounter zone',
                                  'persistent': 'Persistent', 'disabled': 'Initially disabled', 'count': 'Count',
                                  'health': 'Health', 'charge': 'Charge', 'levelmod': 'Level modifier', 'radius': 'Light radius',
                                  'light': 'Light fade', 'marker': 'Map marker', 'sandbox': 'Ignored by sandbox'}.get(first, 'Properties')
    if len(keys) > 1:
        label += ' (%d things)' % len(keys)
    ED.apply(label, changes)
    return {'edits': ED.summary(), 'props': ref_props(keys[0])}


# ---------- quest stage fragments (fragments.py): the CK's QF_ script, compiled, and the quest's VMAD ----------
def _quest_shape(key):
    """(the quest's scripts as they are now, with fragments; its editor ID; its form ID's low part or None)."""
    if key.startswith('+R'):
        e = _new_rec(key)
        if e['_type'] != 'QUST':
            raise ValueError('That isn\'t a quest.')
        shape = e.get('VMAD') or _vmad_of(_global_fields(GD.from_key(e['_from'])), 'QUST')
        return shape, e['EDID'], None
    fid = GD.from_key(key)
    if GD.forms[fid][1].tag != 'QUST':
        raise ValueError('That isn\'t a quest.')
    ch = ED.records.get('%' + key, {})
    shape = ch['VMAD'] if 'VMAD' in ch else _vmad_of(_global_fields(fid), 'QUST')
    if shape is None:
        raise ValueError('This quest\'s script data can\'t be read.')
    return shape, GD.edid(fid), fid & 0xFFFFFF


def quest_fragments(key):
    """A quest's stage fragments: its fragment script's name, and per fragment its stage, log entry, function and
    code (read from the script's source; '' when there's no source here)."""
    shape, edid, low = _quest_shape(key)
    q = shape.get('quest') or {}
    name = q.get('file') or fragments.script_name(edid, low)
    try:
        parsed = fragments.parse(scripts.read(name)['text'])
        have = True
    except scripts.ScriptError:
        parsed, have = {'fragments': {}}, False
    return {'script': name, 'source': have, 'fragments': [
        {'stage': f['stage'], 'log': f['log'], 'function': f['function'],
         'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} for f in q.get('fragments', [])]}


def _info_shape(key):
    """(a response's scripts as they are now, with its fragments; its form ID's low part or None)."""
    if key.startswith('+R'):
        e = _new_rec(key)
        if e['_type'] != 'INFO':
            raise ValueError('That isn\'t a response.')
        shape = e.get('VMAD') or _vmad_of(_global_fields(GD.from_key(e['_from'])), 'INFO')
        if not e.get('VMAD') and e.get('_only') is not None and 'VMAD' not in e['_only']:
            shape = {'version': 5, 'objfmt': 2, 'scripts': []}      # (made from a template: its scripts not taken)
        return shape, None
    fid = GD.from_key(key)
    if GD.forms[fid][1].tag != 'INFO':
        raise ValueError('That isn\'t a response.')
    ch = ED.records.get('%' + key, {})
    shape = ch['VMAD'] if 'VMAD' in ch else _vmad_of(_global_fields(fid), 'INFO')
    if shape is None:
        raise ValueError('This response\'s script data can\'t be read.')
    return shape, fid & 0xFFFFFF


def _info_script_name(key, shape, low):
    i = shape.get('info') or {}
    if i.get('file'):
        return i['file']
    if low is not None:
        return 'TIF__%08X' % low
    # (an unsaved new response has no form ID yet: a name of its own that won't come round again)
    return 'TIF__SF%08X' % (int(time.time() * 1000) & 0xFFFFFFFF)


def info_fragments(key):
    """A response's Begin and End fragments: {script, begin: {function, code} | None, end, missing (no source)}."""
    shape, low = _info_shape(key)
    name = _info_script_name(key, shape, low)
    i = shape.get('info') or {}
    try:
        parsed = fragments.parse(scripts.read(name)['text'])
        missing = False
    except scripts.ScriptError:
        parsed, missing = {'fragments': {}}, bool(i.get('begin') or i.get('end'))
    out = {'script': name, 'missing': missing}
    for w in ('begin', 'end'):
        f = i.get(w)
        out[w] = {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} if f else None
    return out


def info_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A response's Begin or End fragment ({key, which, code}; no code takes it away): its TIF__ script written the
    CK's way, saved and compiled; only when it compiles does the response change (one Undo)."""
    key, which, code = body['key'], body['which'], body.get('code', '')
    if which not in ('begin', 'end'):
        raise ValueError('Begin or end?')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, low = _info_shape(key)
    shape = copy.deepcopy(shape)
    name = _info_script_name(key, shape, low)
    i = shape.setdefault('info', {'extra': 2, 'flags': 0, 'file': name})
    try:
        old = fragments.parse(scripts.read(name)['text'])
    except scripts.ScriptError:
        if i.get('begin') or i.get('end'):
            raise ValueError('%s\'s source isn\'t here: unpack the game\'s sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 0, 'tail': ''}
    nxt = old.get('next', 0)
    if code.strip():
        if not i.get(which):
            i[which] = {'unknown': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
    else:
        i.pop(which, None)
    codes = {}
    for w in ('begin', 'end'):
        if i.get(w):
            fn = i[w]['function']
            codes[fn] = code if w == which else (old['fragments'].get(fn) or {}).get('code', '')
    text = fragments.build_info(name, codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    i['file'] = name
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not (i.get('begin') or i.get('end')):
        shape.pop('info', None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = record_edit({'key': key, 'set': {'VMAD': shape}, 'label': 'Response fragment'})
    return dict(out, ok=True, errors=got['errors'], script=name)


def quest_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """One stage's log entry's fragment ({key, stage, log, code}; no code takes it away): the quest's fragment
    script written the CK's way (its aliases' properties, every fragment), saved and compiled; only when it
    compiles does the quest's VMAD change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    key, stage, log, code = body['key'], int(body['stage']), int(body.get('log', 0)), body.get('code', '')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))   # (before writing anything)
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, edid, low = _quest_shape(key)
    shape = copy.deepcopy(shape)
    q = shape.setdefault('quest', {'extra': 2, 'file': '', 'fragments': [], 'aliases': []})
    name = q.get('file') or fragments.script_name(edid, low)
    read_from = name
    if key.startswith('+R') and name.lower() != fragments.script_name(edid).lower():
        # (a copy of another quest still names that quest's script: it gets one of its own, so the other's stays)
        name = fragments.script_name(edid)
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for f in q['fragments']:
            f['script'] = name
    try:
        old = fragments.parse(scripts.read(read_from)['text'])
    except scripts.ScriptError:
        if q['fragments']:
            raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                             'sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 1, 'tail': ''}
    nxt = old.get('next', 1)
    frags = [dict(f) for f in q['fragments']]
    mine = next((f for f in frags if f['stage'] == stage and f['log'] == log), None)
    if code.strip():
        if mine is None:
            fn = 'Fragment_%d' % nxt
            nxt += 1
            mine = {'stage': stage, 'unknown': 0, 'log': log, 'flag': 1, 'script': name, 'function': fn}
            frags.append(mine)
    elif mine is not None:
        frags.remove(mine)
        mine = None
    codes = {}
    for f in frags:
        codes[f['function']] = code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
    aliases = next((p['value'] for p in record_plain(key) if p['kind'] == 'aliases'), [])
    text = fragments.build(name, [(a['name'], a['location']) for a in aliases], codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    q['file'], q['fragments'] = name, frags
    entry = next((s for s in shape['scripts'] if s['name'].lower() == name.lower()), None)
    if entry is None:
        entry = {'name': name, 'status': 0, 'props': []}
        shape['scripts'].insert(0, entry)
    own = [fragments.alias_property(a['name']).lower() for a in aliases]
    entry['props'] = [p for p in entry['props'] if not p['name'].lower().startswith('alias_') or p['name'].lower() in own]
    for a in aliases:
        pn = fragments.alias_property(a['name'])
        p = next((p for p in entry['props'] if p['name'].lower() == pn.lower()), None)
        val = [key, '', int(a['id'])]
        if p is None:
            entry['props'].append({'name': pn, 'type': 1, 'status': 1, 'value': val})
        else:
            p['value'] = val
    out = record_edit({'key': key, 'set': {'VMAD': shape}, 'label': 'Stage %d fragment' % stage})
    return dict(out, ok=True, errors=got['errors'], script=name)


# ---------- perk fragments (fragments.build_perk): an Activate entry point's script, the CK's PRKF_ one ----------
ACTIVATE_CHOICE = 9                         # (schema.PERK_FUNCTIONS: the entry point function that runs a fragment)


def _perk_shape(key):
    """(the perk's scripts as they are now, with its fragments; its effects as rows to send back; its editor ID; its
    form ID's low part or None)."""
    if key.startswith('+R'):
        e = _new_rec(key)
        if e['_type'] != 'PERK':
            raise ValueError('That isn\'t a perk.')
        shape, edid, low = e.get('VMAD') or _vmad_of(_global_fields(GD.from_key(e['_from'])), 'PERK'), e['EDID'], None
    else:
        fid = GD.from_key(key)
        if GD.forms[fid][1].tag != 'PERK':
            raise ValueError('That isn\'t a perk.')
        ch = ED.records.get('%' + key, {})
        shape = ch['VMAD'] if 'VMAD' in ch else _vmad_of(_global_fields(fid), 'PERK')
        edid, low = GD.edid(fid), fid & 0xFFFFFF
    if shape is None:
        raise ValueError('This perk\'s script data can\'t be read.')
    k = lambda v: v[0] if isinstance(v, list) else v
    rows = [dict(r, **{w: k(r[w]) for w in ('quest', 'ability', 'form') if w in r})
            for p in record_plain(key) if p['kind'] == 'perkfx' for r in p['value']]
    return shape, rows, edid, low


def perk_fragments(key):
    """A perk's Activate fragments: {script, missing (no source here), effects: [{n (the effect's place), fragment,
    function, code}]} for each effect that adds an activate choice."""
    shape, rows, edid, low = _perk_shape(key)
    k = shape.get('perk') or {}
    name = k.get('file') or fragments.perk_script_name(edid, low)
    try:
        parsed, missing = fragments.parse(scripts.read(name)['text']), False
    except scripts.ScriptError:
        parsed, missing = {'fragments': {}}, bool(k.get('fragments'))
    by = {f['index']: f for f in k.get('fragments', [])}
    out = []
    for n, r in enumerate(rows):
        if r.get('type') == 2 and r.get('function') == ACTIVATE_CHOICE:
            f = by.get(r.get('fragment')) if 'fragment' in r else None
            out.append({'n': n, 'fragment': r.get('fragment'), 'function': f['function'] if f else None,
                        'code': (parsed['fragments'].get(f['function']) or {}).get('code', '') if f else ''})
    return {'script': name, 'missing': missing, 'effects': out}


def perk_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """An Activate effect's fragment ({key, n: the effect's place, code}; no code takes it away): the perk's PRKF_
    script written the CK's way, saved and compiled; only when it compiles do the perk's VMAD and the effect's
    fragment index (EPF3) change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    key, n, code = body['key'], int(body['n']), body.get('code', '')
    try:
        scripts.ready(extra_imports=([folder] if folder else []) + list(extra_imports))
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    shape, rows, edid, low = _perk_shape(key)
    shape = copy.deepcopy(shape)
    if not (0 <= n < len(rows)) or rows[n].get('type') != 2 or rows[n].get('function') != ACTIVATE_CHOICE:
        raise ValueError('Only an entry point that adds an activate choice runs a fragment.')
    k = shape.setdefault('perk', {'extra': 2, 'file': '', 'fragments': []})
    name = k.get('file') or fragments.perk_script_name(edid, low)
    read_from = name
    if key.startswith('+R') and name.lower() != fragments.perk_script_name(edid).lower():
        name = fragments.perk_script_name(edid)     # (a copy gets a script of its own, so the other perk's stays)
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for f in k['fragments']:
            f['script'] = name
    try:
        old = fragments.parse(scripts.read(read_from)['text'])
    except scripts.ScriptError:
        if k['fragments']:
            raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                             'sources first (Scripts panel).' % name)
        old = {'fragments': {}, 'next': 0, 'tail': ''}
    nxt = old.get('next', 0)
    frags = [dict(f) for f in k['fragments']]
    row = rows[n]
    mine = next((f for f in frags if 'fragment' in row and f['index'] == row['fragment']), None)
    if code.strip():
        if mine is None:
            used = {f['index'] for f in frags} | {r['fragment'] for r in rows if 'fragment' in r and r is not row}
            idx = row['fragment'] if 'fragment' in row and row['fragment'] not in used else max(used, default=-1) + 1
            mine = {'index': idx, 'unknown': 0, 'unknown2': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
            frags.append(mine)
            row['fragment'] = idx
            row.setdefault('flags', 0)
    elif mine is not None:
        frags.remove(mine)
        mine = None
    codes = {f['function']: code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
             for f in frags}
    text = fragments.build_perk(name, codes, nxt, old.get('tail', ''), old)
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=([folder] if folder else []) + list(extra_imports), out_dir=out_dir)
    if not got['ok']:
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    k['file'], k['fragments'] = name, frags
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not frags:
        shape.pop('perk', None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = record_edit({'key': key, 'set': {'VMAD': shape, 'PRKE': rows}, 'label': 'Perk fragment'})
    return dict(out, ok=True, errors=got['errors'], script=name)


# ---------- package and scene fragments (fragments.build_package / build_scene): the CK's PF_ and SF_ scripts ----------
# A package's On Begin / On End / On Change fragments sit in its VMAD as a response's do (vmad 'info', flags 1 / 2 / 4);
# a scene's Begin / End, then its phases' start (1) and end (2) ones by phase number (vmad 'scene'). Skyrim's scene
# actions have none. As the quest's: ready() first, the script rebuilt and compiled, only then the record (one Undo).
FRAG_KINDS = {'PACK': ('package', 'info', fragments.package_script_name, fragments.build_package),
              'SCEN': ('scene', 'scene', fragments.scene_script_name, fragments.build_scene)}


def _frag_shape(key, rtype):
    """(the record's scripts as they are now, the edits laid over, with its fragments; its editor ID; its form ID's
    low part or None for a new record)."""
    if key.startswith('+R'):
        e = _new_rec(key)
        src, t, edid, low = GD.from_key(e['_from']), e['_type'], e.get('EDID') or '', None
    else:
        src = GD.from_key(key)
        t, e, edid, low = GD.forms[src][1].tag, ED.records.get('%' + key, {}), GD.edid(src) or '', src & 0xFFFFFF
    if t != rtype:
        raise ValueError('That isn\'t a%s %s.' % ('n' if rtype == 'PACK' else '', FRAG_KINDS[rtype][0]))
    fields = _global_fields(src)
    if e:
        fields = schema.apply(t, fields, e, lambda k: _rfid(k) if k else 0, lambda s: s.encode('utf-8') + b'\0')
    shape = _vmad_of(fields, rtype)
    if shape is None:
        raise ValueError('This %s\'s script data can\'t be read.' % FRAG_KINDS[rtype][0])
    return shape, edid, low


def _frag_name(key, rtype, shape, edid, low):
    """(the fragment script's name, the one to read the old source from): a Duplicate'd record's copy still names
    the other record's script, so it gets one of its own (the other's stays as it was)."""
    _w, part, named, _b = FRAG_KINDS[rtype]
    have = (shape.get(part) or {}).get('file')
    name = have or named(edid, low)
    if key.startswith('+R') and name.lower() != named(edid).lower():
        return named(edid), name
    return name, name


def _frag_entries(rtype, block):
    """The fragments a scripts block names: [(slot, entry)], slot 'begin' / 'end' / 'change' or ('phase', n, flags)."""
    out = [(w, block[w]) for w in ('begin', 'end', 'change') if block.get(w)]
    if rtype == 'SCEN':
        out += [(('phase', ph['phase'], ph['flags']), ph) for ph in block.get('phases', [])]
    return out


def _frag_read(name, folder=None):
    """(the fragment script's source parsed, missing: no source here). folder: where a test saves its scripts."""
    mine = os.path.join(folder, name + '.psc') if folder else None
    if mine and os.path.isfile(mine):
        return fragments.parse(open(mine, encoding='cp1252', errors='replace').read()), False
    try:
        return fragments.parse(scripts.read(name)['text']), False
    except scripts.ScriptError:
        return {'fragments': {}, 'next': 0, 'tail': ''}, True


def package_fragments(key, folder=None):
    """A package's fragments: {script, missing (no source here), begin / end / change: {function, code} | None}."""
    shape, edid, low = _frag_shape(key, 'PACK')
    name, read_from = _frag_name(key, 'PACK', shape, edid, low)
    i = shape.get('info') or {}
    parsed, missing = _frag_read(read_from, folder)
    out = {'script': name, 'missing': missing and bool(_frag_entries('PACK', i))}
    for w in ('begin', 'end', 'change'):
        f = i.get(w)
        out[w] = {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')} if f else None
    return out


def scene_fragments(key, folder=None):
    """A scene's fragments: {script, missing, begin / end: {function, code} | None, phases: [{name, start, end}] one a
    phase (start / end: {function, code} | None), other: how many name a phase the scene hasn't got (kept)}."""
    shape, edid, low = _frag_shape(key, 'SCEN')
    name, read_from = _frag_name(key, 'SCEN', shape, edid, low)
    sc = shape.get('scene') or {}
    parsed, missing = _frag_read(read_from, folder)
    code = lambda f: {'function': f['function'], 'code': (parsed['fragments'].get(f['function']) or {}).get('code', '')}
    phases = next((p['value']['phases'] for p in record_plain(key) if p['kind'] == 'scene'), [])
    out = {'script': name, 'missing': missing and bool(_frag_entries('SCEN', sc)),
           'begin': code(sc['begin']) if sc.get('begin') else None, 'end': code(sc['end']) if sc.get('end') else None,
           'phases': [{'name': ph.get('name', ''), 'start': None, 'end': None} for ph in phases], 'other': 0}
    for ph in sc.get('phases', []):
        w = {1: 'start', 2: 'end'}.get(ph['flags'])
        if w and ph['phase'] < len(out['phases']):
            out['phases'][ph['phase']][w] = code(ph)
        else:
            out['other'] += 1
    return out


def _frag_set(key, rtype, slot, code, label, folder, extra_imports, out_dir):
    """One fragment of a package or scene changed (no code: taken away): the record's fragment script rebuilt the
    CK's way with every other fragment's code and its own properties and functions kept, saved and compiled; only
    when it compiles does the record's VMAD change (one Undo). folder / extra_imports / out_dir: elsewhere, for tests."""
    imports = ([folder] if folder else []) + list(extra_imports)
    try:
        scripts.ready(extra_imports=imports)                # (before writing anything)
    except scripts.ScriptError as e:
        raise ValueError(str(e))
    _what, part, _named, build = FRAG_KINDS[rtype]
    shape, edid, low = _frag_shape(key, rtype)
    shape = copy.deepcopy(shape)
    name, read_from = _frag_name(key, rtype, shape, edid, low)
    block = shape.setdefault(part, {'extra': 2, 'flags': 0, 'file': name})
    if rtype == 'SCEN':
        block.setdefault('phases', [])
    if name != read_from:
        for s in shape['scripts']:
            if s['name'].lower() == read_from.lower():
                s['name'] = name
        for _s, f in _frag_entries(rtype, block):
            f['script'] = name
    old, missing = _frag_read(read_from, folder)
    if missing and _frag_entries(rtype, block):
        raise ValueError('%s\'s source isn\'t here, so its other fragments would be lost: unpack the game\'s '
                         'sources first (Scripts panel).' % read_from)
    nxt = old.get('next', 0)
    mine = next((f for s, f in _frag_entries(rtype, block) if s == slot), None)
    if code.strip():
        if mine is None:
            mine = {'unknown': 1, 'script': name, 'function': 'Fragment_%d' % nxt}
            nxt += 1
            if isinstance(slot, tuple):
                mine.update(flags=slot[2], phase=slot[1], unknown=0, unknown2=0, unknown3=1)
                block['phases'].append(mine)
            else:
                block[slot] = mine
    elif mine is not None:
        if isinstance(slot, tuple):
            block['phases'] = [f for f in block['phases'] if f is not mine]
        else:
            block.pop(slot)
        mine = None
    codes = {f['function']: code if f is mine else (old['fragments'].get(f['function']) or {}).get('code', '')
             for _s, f in _frag_entries(rtype, block)}
    text = build(name, codes, nxt, old.get('tail', ''), old)
    at = os.path.join(folder or scripts.where()['source'], name + '.psc')
    was = open(at, 'rb').read() if os.path.isfile(at) else None
    scripts.save(name, text, folder=folder)
    got = scripts.compile(name, extra_imports=imports, out_dir=out_dir)
    if not got['ok']:
        # (the source goes back as it was, so the fragment that didn't compile isn't carried into the next change)
        if was is None:
            os.remove(at)
        else:
            with open(at, 'wb') as f:
                f.write(was)
        return {'ok': False, 'errors': got['errors'], 'log': got['log'], 'script': name}
    block['file'] = name
    if not any(s['name'].lower() == name.lower() for s in shape['scripts']):
        shape['scripts'].insert(0, {'name': name, 'status': 0, 'props': []})
    if not _frag_entries(rtype, block):
        shape.pop(part, None)
        shape['scripts'] = [s for s in shape['scripts'] if s['name'].lower() != name.lower()]
    out = record_edit({'key': key, 'set': {'VMAD': shape}, 'label': label})
    return dict(out, ok=True, errors=got['errors'], script=name)


def package_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A package's On Begin / On End / On Change fragment ({key, which: begin | end | change, code})."""
    which = body.get('which')
    if which not in ('begin', 'end', 'change'):
        raise ValueError('Begin, end or change?')
    words = {'begin': 'On Begin', 'end': 'On End', 'change': 'On Change'}[which]
    return _frag_set(body['key'], 'PACK', which, body.get('code', ''), 'Package %s fragment' % words, folder,
                     extra_imports, out_dir)


def scene_fragment_set(body, folder=None, extra_imports=(), out_dir=None):
    """A scene's Begin / End fragment ({key, which: begin | end, code}) or a phase's ({key, which: start | end,
    phase: its place, from 0, code})."""
    key, which = body['key'], body.get('which')
    if body.get('phase') is not None:
        n = int(body['phase'])
        phases = next((p['value']['phases'] for p in record_plain(key) if p['kind'] == 'scene'), [])
        if not 0 <= n < min(len(phases), 256):
            raise ValueError('The scene hasn\'t got that phase.')
        if which not in ('start', 'end'):
            raise ValueError('Start or end?')
        slot, label = ('phase', n, 1 if which == 'start' else 2), 'Phase %d %s fragment' % (n + 1, which)
    else:
        if which not in ('begin', 'end'):
            raise ValueError('Begin or end?')
        slot, label = which, 'Scene %s fragment' % which
    return _frag_set(key, 'SCEN', slot, body.get('code', ''), label, folder, extra_imports, out_dir)


def _scene_follow(key, sets):
    """A scene's phases changed in the Record panel ({phases: rows}, each row's _at where it stood before): its phase
    fragments go with them (a taken-out phase's go), in the same Undo. Rows without _at (another caller) are matched
    by _n, where they stood in the record as the game has it; a new phase has neither."""
    v = sets.get('HNAM')
    if not isinstance(v, dict) or not isinstance(v.get('phases'), list):
        return
    v = sets['HNAM'] = dict(v, phases=[dict(r) for r in v['phases']])
    ats = [r.pop('_at', None) for r in v['phases']]
    if 'VMAD' in sets:
        return
    shape, _e, _l = _frag_shape(key, 'SCEN')
    if not (shape.get('scene') or {}).get('phases'):
        return
    if any(a is not None for a in ats):
        moved = {a: k for k, a in enumerate(ats) if isinstance(a, int)}
    else:
        now = next((p['value']['phases'] for p in record_plain(key) if p['kind'] == 'scene'), [])
        was = {r.get('_n'): k for k, r in enumerate(now) if r.get('_n') is not None}
        moved = {was[r['_n']]: k for k, r in enumerate(v['phases']) if r.get('_n') in was}
    sets['VMAD'] = vmad.scene_phases_moved(shape, moved)


# ---------- a person's dialogue (the Dialogue card): their lines, and adding one as the CK would ----------
# a topic's subtype (DIAL SNAM) in words, for topics the player doesn't start (greetings, chatter, combat…)
SUBTYPES = {b'CUST': 'Topic', b'HELO': 'Hello', b'IDLE': 'Idle chatter', b'GBYE': 'Goodbye', b'ATCK': 'Attack',
            b'HIT_': 'Hit', b'FLEE': 'Flee', b'BLED': 'Bleedout', b'AVTH': 'Avoid threat', b'DETH': 'Death',
            b'LOOT': 'Looting', b'SWMW': 'Spots a weapon', b'TRES': 'Trespass', b'NOTA': 'Notices', b'ASSA': 'Assault',
            b'MURD': 'Murder', b'STEA': 'Steal', b'PICC': 'Pickpocket', b'RCUS': 'Recognises', b'GREE': 'Greeting',
            b'AGRE': 'Agree', b'REFU': 'Refuse', b'SHOW': 'Show', b'FFGP': 'Friendly fire', b'SCEN': 'Scene',
            b'FMFF': 'Follower: make a decision', b'FMTR': 'Follower: trade', b'FMWT': 'Follower: wait',
            b'FMBF': 'Follower: commands', b'BRIB': 'Bribe', b'INTI': 'Intimidate', b'PERS': 'Persuade',
            b'NOTI': 'Noticed', b'LOCT': 'Lost', b'TAUT': 'Taunt', b'POAT': 'Power attack', b'BLOC': 'Block',
            b'ALIL': 'Alert idle', b'NOTA': 'Notices', b'LOIL': 'Lost idle', b'NORM': 'Back to normal', b'ALKL': 'Ally killed'}
_said = {}          # {id(GD): {NPC_ form: [INFO forms]}}: lines conditioned on a person (GetIsID) or spoken by them


def _said_index():
    if id(GD) in _said:
        return _said[id(GD)]
    _said.clear()
    idx = _said[id(GD)] = {}
    for fid, (i, rec) in GD.forms.items():
        if rec.tag != 'INFO':
            continue
        for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
            v = None
            if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == 72 and b[0] >> 5 == 0:
                v = struct.unpack_from('<I', b, 12)[0]               # (GetIsID <someone> ==)
            elif t == 'ANAM' and len(b) == 4:
                v = struct.unpack('<I', b)[0]                        # (the speaker)
            if v:
                idx.setdefault(GD.to_global(i, v), []).append(fid)
    for k in idx:
        idx[k] = list(dict.fromkeys(idx[k]))
    return idx


def _person(key):
    """A person's base form key, from their key or a placed reference's."""
    if key.startswith('+R'):
        return key
    if key.startswith('+'):
        return ED.new[key]['base']
    fid = GD.from_key(key)
    if GD.forms[fid][1].tag in ('ACHR', 'REFR'):
        return GD.key(_base_of(key))
    return key


def _first_line(plain):
    rows = next((p['value'] for p in plain if p['kind'] == 'responses'), [])
    return [r['text'] for r in rows]


def npc_dialogue(key):
    """What a person says: their lines grouped by the topic that starts them (what the player says, or the topic's
    editor ID), the unsaved ones included. {'npc', 'name', 'topics': [{topic, player, quest, lines: [{info, text,
    new, changed}]}]}."""
    npc = _person(key)
    infos = []
    if not npc.startswith('+R'):
        infos = [GD.key(f) for f in _said_index().get(GD.from_key(npc), [])]
    for k, e in ED.records.items():          # (unsaved new lines on this person)
        if e.get('_type') == 'INFO' and k[1:] not in infos and npc in _keys_in(e.get('CTDA') or []) + _keys_in(e.get('ANAM') or ''):
            infos.append(k[1:])
    topics = {}
    vt = _person_voice_type(npc)
    for ik in infos:
        if ik.startswith('+R'):
            e = _new_rec(ik)
            tk = e.get('_topic') or GD.key(GD.info_topic[GD.from_key(e['_from'])])
        else:
            tk = GD.key(GD.info_topic[GD.from_key(ik)]) if GD.from_key(ik) in GD.info_topic else ''
        if not tk:
            continue
        if tk not in topics:
            tp = {p['path']: p for p in record_plain(tk)}
            if tk.startswith('+R'):
                te = _new_rec(tk)
                quest = te.get('QNAM') or ''
                edid = te.get('EDID', '')
            else:
                quest = tp['QNAM']['value']
                edid = GD.edid(GD.from_key(tk))
            sub = GD.fields(GD.from_key(_new_rec(tk)['_from'] if tk.startswith('+R') else tk)).get('SNAM', b'')
            topics[tk] = {'topic': tk, 'player': tp['FULL']['value'], 'edid': edid,
                          'kind': SUBTYPES.get(sub, sub.decode('latin-1', 'replace').strip('\0_')) if sub else 'Topic',
                          'quest': _rec_name(_rfid(quest)) if quest else '', 'lines': []}
        voiced = (ED.records.get('%' + ik) or {}).get('_voice') or {}
        own = _own_line(ik)
        row = {'info': ik, 'text': _first_line(record_plain(ik)), 'new': ik.startswith('+R'), 'own': own,
               'changed': '%' + ik in ED.records and not espwrite.voice_only(ED.records['%' + ik]),
               'voiced': sorted(int(n) for n, v in voiced.items() if v and '|' not in str(n))}
        if not own:             # (a line of the game's: voiced at the game's own path, for this person's voice type)
            row.update(game_voice_state(ik, vt))
        topics[tk]['lines'].append(row)
    name = _rec_name(_rfid(npc))
    return {'npc': npc, 'name': name, 'topics': list(topics.values()), 'female': _is_female(npc),
            'lips': bool(voice.lip_tool(os.path.dirname(GD.data_dir))), 'speech': hostos.speech_label(), 'vt': vt,
            'fuz': bool(voice.xwma_tool(os.path.dirname(GD.data_dir)))}


def _person_voice_type(npc):
    """A person's voice type's editor ID (their VTCK, or their template's), or ''."""
    try:
        if npc.startswith('+R'):
            e = _new_rec(npc)
            if e.get('VTCK'):
                return GD.edid(GD.from_key(e['VTCK'])) or ''
            return voice.npc_voice_type(GD, GD.from_key(e['_from'])) or ''
        e = ED.records.get('%' + npc) or {}
        if e.get('VTCK'):
            return GD.edid(GD.from_key(e['VTCK'])) or ''
        return voice.npc_voice_type(GD, GD.from_key(npc)) or ''
    except (KeyError, ValueError, IndexError, TypeError):
        return ''


def _is_female(npc):
    try:
        e = ED.records.get('%' + npc) or {}
        if 'ACBS.flags' in e:
            return bool(int(e['ACBS.flags']) & 1)
        fid = GD.from_key(_new_rec(npc)['_from']) if npc.startswith('+R') else GD.from_key(npc)
        b = GD.fields(fid).get('ACBS', b'')
        return bool(len(b) >= 4 and struct.unpack_from('<I', b)[0] & 1)
    except Exception:
        return False


def _own_line(ik):
    """A response of the plugin's own (a new one, or one the active file made): only those get voice files."""
    if ik.startswith('+R'):
        return True
    if not ACTIVE:
        return False
    try:
        return GD.names[GD.from_key(ik) >> 24] == ACTIVE.lower()
    except (ValueError, IndexError):
        return False


def _voice_base():
    """The folder the active plugin is saved in (Data, or its mod folder through MO2): voice files go beside it."""
    if not ACTIVE:
        return GD.data_dir
    return os.path.dirname(plugin_path(ACTIVE) or os.path.join(GD.data_dir, ACTIVE))


def _voice_made():
    try:
        return set(json.load(open(os.path.join(home.HOME, 'cache', 'voice-made.json'), encoding='utf-8')))
    except (OSError, ValueError):
        return set()


def _game_line_files(ik):
    """{n: {voice type folder: path under Data without extension}} of a response that isn't the plugin's own."""
    try:
        return voice.game_line_files(GD, GD.from_key(ik))
    except (KeyError, ValueError, IndexError):
        return {}


def _saved_game_voice(stem, made=None):
    """(path, extension) of the voice file Skyforge saved for a game line at stem, beside the active plugin, or None."""
    made = _voice_made() if made is None else made
    at = hostos.ci_join(_voice_base(), stem)
    for ext in ('fuz', 'wav'):
        if (at + '.' + ext).lower() in made and os.path.isfile(at + '.' + ext):
            return at + '.' + ext, ext
    return None


def game_voice_state(ik, vt=None):
    """A game response's voices as the page shows them: {types: {n: [voice types the game says it in]}, voiced:
    [n given a voice here (unsaved, or saved by Skyforge beside the active plugin)]}; vt: only that voice type."""
    files = _game_line_files(ik)
    pending = (ED.records.get('%' + ik) or {}).get('_voice') or {}
    pending = {str(k).lower(): v for k, v in pending.items()}
    made = _voice_made()
    voiced = []
    for n, vts in files.items():
        for t, stem in vts.items():
            if vt and t.lower() != vt.lower():
                continue
            p = pending.get('%d|%s' % (n, t.lower()), pending.get(str(n)))
            if p or (p is None and _saved_game_voice(stem, made)):
                voiced.append(n)
                break
    # (the archives name folders in lower case: shown by the voice type's own editor ID)
    names = getattr(GD, '_vtyp_names', None)
    if names is None:
        names = GD._vtyp_names = {GD.edid(f).lower(): GD.edid(f) for f in _types()[0].get('VTYP', ())}
    return {'types': {str(n): sorted(names.get(t.lower(), t) for t in v) for n, v in files.items()}, 'voiced': sorted(voiced)}


def voice_set(body):
    """A line's voice ({info, n: its response number, from 1; speak: Windows' voice saying its text, female; or wav:
    a recording, base64; or remove}): kept in cache/voice-src until Save, which puts it where the game looks and makes
    its .lip. One Undo. A response of the game's (or another plugin's) can have one too ({vt}: for that voice type
    only, else every voice type the game says it in): the record stays as it is; Save writes the voice file at the
    game's own path for it (Writer._write_game_voices)."""
    import base64
    import uuid
    ik, n = body['info'], int(body.get('n') or 1)
    own = _own_line(ik)
    vt = (body.get('vt') or '').strip() if not own else ''
    if not own:
        files = _game_line_files(ik)
        if not files:
            raise ValueError('No voice type says that line: nobody would be heard saying it.')
        if vt and not any(t.lower() == vt.lower() for t in files.get(n, {})):
            raise ValueError('The game has no %s voice for that line.' % vt)
    slot = '%d|%s' % (n, vt.lower()) if vt else str(n)
    entry = dict(ED.records.get('%' + ik) or {})
    voices = {str(k).lower(): v for k, v in (entry.get('_voice') or {}).items()}
    texts = dict(entry.get('_voice_text') or {})
    if body.get('remove'):
        label = "Take a line's voice away"
        if own:
            voices.pop(slot, None)
        else:
            mine = [k for k in voices if k == slot or (not vt and k.startswith('%d|' % n))]
            for k in mine:
                voices.pop(k)
            stems = [st for t, st in files.get(n, {}).items() if not vt or t.lower() == vt.lower()]
            if any(_saved_game_voice(st) for st in stems):
                voices[slot] = ''               # (Save takes away the file it made: the game's own is heard again)
    else:
        path = os.path.join(voice.source_dir(), uuid.uuid4().hex + '.wav')
        rows = next((p['value'] for p in record_plain(ik) if p['kind'] == 'responses'), [])
        text = rows[n - 1]['text'] if 0 < n <= len(rows) else ''
        if body.get('wav'):
            b = base64.b64decode(body['wav'])
            voice.check_wav(b)
            with open(path, 'wb') as f:
                f.write(b)
            label = 'Voice a line (recording)'
        else:
            if not text.strip():
                raise ValueError('That line has no words to speak yet.')
            voice.speak(text, path, female=bool(body.get('female')))
            label = 'Voice a line (%s)' % (hostos.speech_label() or 'speech')
        voices[slot] = path
        if not own:
            texts[str(n)] = text
    if voices:
        entry['_voice'] = voices
        if texts:
            entry['_voice_text'] = texts
    else:
        entry.pop('_voice', None)
        entry.pop('_voice_text', None)
    ED.apply(label, {'%' + ik: entry or None})
    got = {'edits': ED.summary()}
    if own:
        got['voiced'] = sorted(int(k) for k, v in voices.items() if v and '|' not in k)
    else:
        got.update(game_voice_state(ik, vt or None))
    return got


def _sound_template(rtype, tags, ok=lambda f: True):
    """A record of the game's own (Skyrim.esm) with exactly these fields, to make a new one from."""
    by, _w = _types()
    for f in by.get(rtype, []):
        i, rec = GD.forms[f]
        if i == 0 and [t for t, _b in tes4.iter_subrecords(GD.plugins[i].data(rec))] == tags and ok(f):
            return GD.key(f)
    raise ValueError('No %s of the game\'s to start from.' % rtype)


def sound_import(body):
    """New sound from a file / New music track from a file ({kind: 'sound' | 'music', name: the file's name, data:
    base64, edid, loop, marker: a sound marker too, to place it}). The file is kept in cache/sound-src (made .xwm with
    the CK's xwmaencode when it's there), a new SNDR (and SOUN) or MUST names it under the plugin's own folder, and
    Save copies it there. One Undo."""
    import base64
    import uuid
    kind = 'music' if body.get('kind') == 'music' else 'sound'
    plugin = ACTIVE or NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (File › New plugin…): its sounds go in a folder named after it.')
    b = base64.b64decode(body.get('data') or '')
    info = sound.inspect(b)
    cache = sound.source_dir()
    tag = uuid.uuid4().hex
    src = os.path.join(cache, '%s.%s' % (tag, info['ext']))
    with open(src, 'wb') as f:
        f.write(b)
    game_dir = os.path.dirname(GD.data_dir)
    preview, use, note = (src if info['ext'] == 'wav' else None), src, ''
    try:
        if info['ext'] == 'wav':
            use = sound.convert(game_dir, src, os.path.join(cache, tag + '.xwm'), music=kind == 'music')
        else:
            preview = sound.convert(game_dir, src, os.path.join(cache, tag + '-hear.wav'))
    except sound.SoundError as e:
        note = str(e) if info['ext'] == 'wav' else 'It can\'t be heard here: %s' % e
    ext = os.path.splitext(use)[1][1:]
    name = sound.safe_name(body.get('name'))
    taken = [e['_sound']['file'] for e in ED.records.values() if isinstance(e, dict) and e.get('_sound')]
    rel = sound.free_name(os.path.dirname(plugin_path(plugin) or os.path.join(GD.data_dir, plugin)), kind, plugin,
                          name, ext, taken)
    edid = re.sub(r'[^A-Za-z0-9_]', '_', str(body.get('edid') or '').strip()) or re.sub(r'[^A-Za-z0-9_]', '_', name)
    base, n = edid, 1
    while _edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    keep = {'src': use, 'file': rel, 'hear': preview, 'from': os.path.basename(str(body.get('name') or '')),
            'seconds': info['seconds'], 'kind': kind}
    path = 'Data\\' + rel
    made = {}
    if kind == 'music':
        frm = _sound_template('MUST', ['EDID', 'CNAM', 'ANAM'],
                              lambda f: GD.fields(f)['CNAM'] == struct.pack('<I', 0x6ED7E048))
        main = ED.new_record_key()
        made['%' + main] = {'_from': frm, '_type': 'MUST', 'EDID': edid, 'ANAM': path, '_sound': keep}
    else:
        sfx = next((f for f in _types()[0].get('SNCT', []) if GD.edid(f) == 'AudioCategorySFX'), None)
        frm = _sound_template('SNDR', ['EDID', 'CNAM', 'GNAM', 'ANAM', 'ONAM', 'LNAM', 'BNAM'],
                              lambda f: sfx is None or struct.unpack('<I', GD.fields(f)['GNAM'])[0] & 0xFFFFFF == sfx & 0xFFFFFF)
        main = ED.new_record_key()
        e = {'_from': frm, '_type': 'SNDR', 'EDID': edid, 'ANAM': path, '_sound': keep}
        if body.get('loop'):
            e['LNAM.looping'] = 0x08
        made['%' + main] = e
        if body.get('marker'):
            medid, n = edid + 'Marker', 1
            while _edid_taken(medid):
                n += 1
                medid = '%sMarker%d' % (edid, n)
            mk = ED.new_record_key()
            made['%' + mk] = {'_from': _sound_template('SOUN', ['EDID', 'OBND', 'SDSC']), '_type': 'SOUN', 'EDID': medid,
                              'SDSC': main}
    ED.apply('New %s from %s' % ('music track' if kind == 'music' else 'sound', keep['from'] or name), made)
    return {'edits': ED.summary(), 'key': main, 'keys': [k[1:] for k in made], 'file': rel, 'xwm': ext == 'xwm',
            'note': note, 'hear': bool(preview)}


def sound_hear(key):
    """The bytes of a sound record's file to hear in the page (a .wav), or None: an import's own copy, else the
    first file a descriptor or track of the load order names (an .xwm decoded with the CK's xwmaencode, kept in
    cache/sound-hear)."""
    import hashlib
    e = ED.records.get('%' + key) or {}
    if e.get('_type') == 'SOUN' or (not key.startswith('+R') and GD.forms[GD.from_key(key)][1].tag == 'SOUN'):
        sd = e.get('SDSC') or next((p['value'] for p in record_plain(key) if p['path'] == 'SDSC'), '')
        return sound_hear(sd) if sd else None
    got = e.get('_sound')
    if got:
        return open(got['hear'], 'rb').read() if got.get('hear') and os.path.isfile(got['hear']) else None
    plain = {p['path']: p['value'] for p in record_plain(key)}
    path = (plain.get('ANAM') or '').split('\n')[0].strip().replace('/', '\\')
    if not path:
        return None
    rel = path[5:] if path.lower().startswith('data\\') else path.lstrip('\\')
    for want in (rel, rel[:-4] + '.wav', rel[:-4] + '.xwm'):
        try:
            b = GD.read_file(want)
        except (FileNotFoundError, OSError):
            continue
        if b[8:12] == b'WAVE':
            return b
        folder = os.path.join(home.HOME, 'cache', 'sound-hear')
        out = os.path.join(folder, hashlib.sha1(b).hexdigest()[:16] + '.wav')
        if not os.path.isfile(out):
            os.makedirs(folder, exist_ok=True)
            src = out[:-4] + '.xwm'
            open(src, 'wb').write(b)
            try:
                sound.convert(os.path.dirname(GD.data_dir), src, out)
            except sound.SoundError:
                return None
            finally:
                os.remove(src)
        return open(out, 'rb').read()
    return None


def voice_file(ik, n, vt=None, game=False):
    """A line's voice for the page to play, as wav bytes, or None: the one given here (kept until Save), else what
    Skyforge saved for a game line, else (game) the game's own from its archives (a .fuz decoded with the CK's
    xWMAEncode into cache/voice-play)."""
    n = int(n or 1)
    game_dir = os.path.dirname(GD.data_dir)
    if not game:
        pending = {str(k).lower(): v for k, v in ((ED.records.get('%' + ik) or {}).get('_voice') or {}).items()}
        path = pending.get('%d|%s' % (n, (vt or '').lower())) if vt else None
        path = path or pending.get(str(n))
        if path is None and not vt:
            path = next((v for k, v in pending.items() if k.startswith('%d|' % n) and v), None)
        if path and os.path.isfile(path):
            return open(path, 'rb').read()
        if path == '' or _own_line(ik):
            return None
    vts = _game_line_files(ik).get(n, {})
    stems = [st for t, st in sorted(vts.items()) if not vt or t.lower() == vt.lower()]
    for stem in stems:
        hit = voice.find_voice(GD, stem, archives_only=True) if game else _saved_game_voice(stem)
        if hit and not game:
            hit = open(hit[0], 'rb').read(), hit[1]
        if hit:
            return voice.playable(game_dir, hit[0], hit[1])
    return None


_templates = {}


def _template(rtype, ok):
    """A record of the game's to make a new one from (its fields then mostly replaced: '_only')."""
    k = (id(GD), rtype)
    if k not in _templates:
        _templates[k] = next((GD.key(f) for f, (i, rec) in GD.forms.items() if rec.tag == rtype and i == 0 and ok(f, i, rec)), None)
        if _templates[k] is None:
            raise ValueError('No %s in the game to start from.' % rtype)
    return _templates[k]


def _dialogue_quest():
    """This plugin's dialogue quest (key), made new if there's none: '<plugin>Dialogue', starting with the game."""
    base = re.sub(r'\W', '', os.path.splitext(ACTIVE or 'Skyforge')[0]) or 'Skyforge'
    edid = base + 'Dialogue'
    for k, e in ED.records.items():
        if e.get('_type') == 'QUST' and e.get('EDID') == edid:
            return k[1:], {}
    f = next((f for f in GD.forms if GD.forms[f][1].tag == 'QUST' and GD.edid(f) == edid), None)
    if f is not None:
        return GD.key(f), {}
    tpl = _template('QUST', lambda f, i, rec: set(GD.plugins[i].fields(rec)) <= {'EDID', 'FULL', 'DNAM', 'NEXT', 'ANAM', 'ENAM'})
    key = ED.new_record_key()
    e = {'_from': tpl, '_type': 'QUST', 'EDID': edid, 'FULL': base + ' dialogue', '_only': ['DNAM', 'NEXT', 'ANAM'],
         'DNAM.flags': 0x1, 'DNAM.priority': 50, 'DNAM.type': 0}
    return key, {'%' + key: e}


def dialogue_add(body):
    """A new line for a person ({npc, player, says}; topic: a topic key to add a response to instead): what the CK
    makes, as one Undo: the plugin's dialogue quest (once), a top-level branch, its topic (what the player says),
    and the response (what they answer), only when talking to this person (GetIsID). From a dialogue view (views.py):
    quest (that quest instead), branch (the topic goes into it instead of a new branch), link_from (a response whose
    'then the player can choose' gains the new topic, in the same Undo)."""
    npc = _person(body['npc']) if body.get('npc') else None       # (none: a response for anyone the topic reaches)
    says = (body.get('says') or '').strip()
    if not says:
        raise ValueError('What do they say?')
    changes = dict(body.get('_changes') or {})
    topic = body.get('topic')
    if not topic:
        player = (body.get('player') or '').strip()
        if not player:
            raise ValueError('What does the player say?')
        quest, made = (body['quest'], {}) if body.get('quest') else _dialogue_quest()
        changes.update(made)
        n = len([e for e in ED.records.values() if e.get('_type') == 'DIAL']) + 1
        stem = re.sub(r'\W', '', (_rec_name(_rfid(npc)) if npc else '') or 'Someone')[:20] + 'Topic'
        tedid, k = stem + '%02d' % n, n
        while _edid_taken(tedid):
            k += 1
            tedid = stem + '%02d' % k
        dial_tpl = _template('DIAL', lambda f, i, rec: GD.plugins[i].fields(rec).get('SNAM') == b'CUST'
                             and 'BNAM' in GD.plugins[i].fields(rec) and GD.plugins[i].fields(rec).get('DATA', b'xx')[1:2] == b'\0')
        br_tpl = _template('DLBR', lambda f, i, rec: GD.plugins[i].fields(rec).get('DNAM') == b'\1\0\0\0')
        topic = ED.new_record_key()
        branch = body.get('branch') or ED.new_record_key()
        changes['%' + topic] = {'_from': dial_tpl, '_type': 'DIAL', 'EDID': tedid, 'FULL': player, 'QNAM': quest,
                                'BNAM': branch, 'PNAM.priority': 50.0, '_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']}
        if body.get('link_from'):
            lk = body['link_from']
            now = dict(ED.records.get('%' + lk, {}))
            had = next((x['value'] for x in record_plain(lk) if x['path'] == 'TCLT'), [])
            now['TCLT'] = [k for k, _n in had if k] + [topic]
            changes['%' + lk] = now
        if not body.get('branch'):
            changes['%' + branch] = {'_from': br_tpl, '_type': 'DLBR', 'EDID': tedid + 'Branch', 'QNAM': quest,
                                     'SNAM': topic, 'DNAM.flags': 1, 'TNAM.kind': 0, '_only': ['TNAM', 'DNAM']}
    info_tpl = _template('INFO', lambda f, i, rec: [t for t, _b in tes4.iter_subrecords(GD.plugins[i].data(rec))][:6] ==
                         ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3'])
    info = ED.new_record_key()
    cond = {'fn': 72, 'op': 0, 'value': 1.0, 'run': 0, 'p1': [npc, ''], 'p2': 0, 'ref': 0, 'p3': -1, 'or': False, 'flags': 0}
    changes['%' + info] = {'_from': info_tpl, '_type': 'INFO', 'EDID': '', '_topic': topic,
                           '_only': ['ENAM', 'CNAM', 'TRDT', 'NAM1', 'NAM2', 'NAM3'], 'ENAM.flags': 0,
                           'TRDT': [{'emotion': 0, 'value': 50, 'number': 1, 'flags': 0, 'text': says, 'notes': '', 'edits': ''}],
                           'CTDA': [cond] if npc else []}
    ED.apply('Dialogue: ' + says[:30], changes)
    return {'edits': ED.summary(), 'info': info, 'topic': topic}


# ---------- quests on the world map: where a quest's aliases point ----------
_placed = {}        # {id(GD): {base: [placed references]}} for people (ACHR), built when first asked


def _placed_people():
    if id(GD) not in _placed:
        _placed.clear()
        idx = _placed[id(GD)] = {}
        for ref in GD.ref_cell:
            i, rec = GD.forms[ref]
            if rec.tag == 'ACHR':
                b = GD.plugins[i].fields(rec).get('NAME')
                if b and len(b) == 4:
                    idx.setdefault(GD.to_global(i, struct.unpack('<I', b)[0]), []).append(ref)
    return _placed[id(GD)]


def _where_ref(ref):
    """{world, p: [x, y]} for a reference outside, or {inside: the cell's name} for one in an interior."""
    cell = GD.ref_cell.get(ref)
    if cell is None:
        return None
    world = GD.ext_cells.get(cell)
    if world is None:
        world = next((w for w, c in GD.world_persistent.items() if c == cell), None)
    st = _game_state(GD.key(ref))
    if world is None:
        return {'inside': GD.name(cell) or GD.edid(cell), 'cell': GD.key(cell)}
    return {'world': GD.key(world), 'p': st['p'][:2]}


def story_tree():
    """The Story Manager (storymanager.py) as the load order has it with the unsaved changes laid over, new nodes
    too; and the plugin's own quests (made in it, or new), which a quest node can be given."""
    key_of = lambda v: _rkey(v) if v >> 24 == NEW_TOP or v in GD.forms else ''
    nodes = []
    for f, (_i, rec) in GD.forms.items():
        if rec.tag in storymanager.TYPES:
            k = GD.key(f)
            ch = ED.records.get('%' + k)
            fields = _global_fields(f)
            if ch:
                fields = schema.apply(rec.tag, fields, ch, lambda x: _rfid(x) if x else 0, lambda t: t.encode('utf-8') + b'\0')
            nodes.append(storymanager.node(k, rec.tag, GD.edid(f), fields, key_of, _rec_name))
    for k, e in ED.records.items():
        if '_from' in e and e.get('_type') in storymanager.TYPES:
            fields = schema.apply(e['_type'], _global_fields(GD.from_key(e['_from'])), e, lambda x: _rfid(x) if x else 0,
                                  lambda t: t.encode('utf-8') + b'\0')
            nodes.append(storymanager.node(k[1:], e['_type'], e.get('EDID', ''), fields, key_of, _rec_name))
    return dict(storymanager.tree(nodes), quests=story_quests())


def story_quests():
    """The plugin's own quests (made in it, then new ones): what a quest node can be given from the tree."""
    quests = [[k[1:], e.get('EDID', '')] for k, e in ED.records.items() if '_from' in e and e.get('_type') == 'QUST']
    if ACTIVE:
        own = ACTIVE.lower() + ':'
        quests = sorted([GD.key(f), GD.edid(f) or _rec_name(f)] for f, (_i, rec) in GD.forms.items()
                        if rec.tag == 'QUST' and GD.key(f).lower().startswith(own)) + quests
    return quests


def quest_map(key):
    """Pins for a quest's aliases: a forced reference where it stands, a unique actor where they're placed, a
    location at its map marker; each objective's map markers name the objective. {'pins': [{label, alias, world, p}
    or {label, alias, inside}], 'none': aliases that can't be placed (filled by conditions, events…)}."""
    plain = {p['path']: p for p in record_plain(key)}
    aliases = plain['ALST']['value'] if 'ALST' in plain else []
    objectives = plain['QOBJ']['value'] if 'QOBJ' in plain else []
    marks = {}
    for ob in objectives:
        for tg in ob['targets']:
            marks.setdefault(tg['alias'], []).append(ob['text'] or 'Objective %d' % ob['index'])
    pins, none = [], []
    for a in aliases:
        what = (a.get('f') or {}).get('what')
        refs = []
        if a['fill'] == 'forced' and what:
            refs = [GD.from_key(what[0])]
        elif a['fill'] == 'unique' and what and not what[0].startswith('+'):
            refs = _placed_people().get(GD.from_key(what[0]), [])[:3]
        elif a['fill'] == 'location' and what and not what[0].startswith('+'):
            mn = GD.fields(GD.from_key(what[0])).get('MNAM')
            if mn and len(mn) == 4:
                i = GD.forms[GD.from_key(what[0])][0]
                refs = [GD.to_global(i, struct.unpack('<I', mn)[0])]
        got = [w for w in (_where_ref(r) for r in refs if r in GD.forms) if w]
        if not got:
            none.append({'alias': a['name'] or str(a['id']), 'fill': a['fill']})
        for w in got:
            pins.append(dict(w, alias=a['name'] or str(a['id']), label=(what[1] if what and what[1] else a['name']),
                             objectives=marks.get(a['id'], [])))
    return {'pins': pins, 'none': none}


def scene_outline(key):
    """A scene read as it plays: its quest, the actors (by their alias names), and each phase with what happens in
    it (who says which line, a package, a timer). Read only for now."""
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    fields = list(tes4.iter_subrecords(GD.plugins[i].data(rec)))
    g = lambda b: GD.to_global(i, struct.unpack('<I', b)[0]) if len(b) == 4 and struct.unpack('<I', b)[0] else 0
    quest = next((g(b) for t, b in fields if t == 'PNAM'), 0)
    # (the record's own PNAM, the last one, is its quest; actions' PNAMs, before it, are packages)
    pnams = [g(b) for t, b in fields if t == 'PNAM']
    quest = pnams[-1] if pnams else 0
    alias_names = {}
    if quest and GD.forms.get(quest, (0, None))[1] is not None and GD.forms[quest][1].tag == 'QUST':
        for a in next((p['value'] for p in record_plain(GD.key(quest)) if p['kind'] == 'aliases'), []):
            alias_names[a['id']] = a['name']
    actors, actions, phases = [], [], 0
    cur = None
    in_action = False
    for t, b in fields:
        if t == 'HNAM' and not in_action:
            phases += 0.5                   # (a phase starts and ends with an HNAM)
        elif t == 'ALID' and not in_action:
            actors.append(alias_names.get(struct.unpack('<i', b)[0], 'alias %d' % struct.unpack('<i', b)[0]))
        elif t == 'ANAM':
            if not in_action and len(b) == 2:
                in_action = True
                cur = {'kind': ['says', 'package', 'timer'][struct.unpack('<H', b)[0]] if struct.unpack('<H', b)[0] < 3 else 'action'}
            else:
                in_action = False
                if cur:
                    actions.append(cur)
                cur = None
        elif in_action and cur is not None:
            if t == 'ALID':
                a = struct.unpack('<i', b)[0]
                cur['actor'] = alias_names.get(a, 'alias %d' % a)
            elif t == 'SNAM' and len(b) == 4:
                cur['start'] = struct.unpack('<I', b)[0]
            elif t == 'ENAM' and len(b) == 4:
                cur['end'] = struct.unpack('<I', b)[0]
            elif t == 'DATA' and len(b) == 4 and g(b):
                topic = g(b)
                lines = []
                for info in list(GD.topic_infos.get(topic, {}))[:2]:
                    rows = next((p['value'] for p in record_plain(GD.key(info)) if p['kind'] == 'responses'), [])
                    lines += [r['text'] for r in rows[:1]]
                cur['topic'] = GD.key(topic)
                cur['what'] = ' / '.join(x for x in lines if x) or GD.edid(topic)
            elif t == 'PNAM' and g(b):
                cur['what'] = GD.edid(g(b))
                cur['package'] = GD.key(g(b))
    return {'quest': GD.key(quest) if quest else '', 'quest_name': _rec_name(quest) if quest else '',
            'actors': actors, 'phases': int(phases), 'actions': actions}


# ---------- the Changes panel ("My mod" in MWWS): every unsaved change, by kind ----------
def _cell_label(ck):
    if not ck:
        return ''
    if ck.startswith('+C'):
        pl = ED.places.get(ck.split('|')[0])
        return (pl.get('name') or pl.get('edid') or ck) if pl else ck
    try:
        c = GD.from_key(ck)
        return GD.name(c) or GD.edid(c) or ck
    except (KeyError, ValueError):
        return ck


def changes_list():
    """Every unsaved change, grouped: [{group, rows: [{key, label, sub, go: {kind, key}}]}]. go says how the page
    shows it (a record, a thing in its cell, a place, ground)."""
    groups = {}

    def add(g, row):
        groups.setdefault(g, []).append(row)
    for k, e in ED.records.items():
        key = k[1:]
        if key.startswith('+R'):
            add('New records', {'key': k, 'label': e.get('EDID') or _rec_name(_rfid(key)) or key,
                                'sub': '%s · a copy of %s' % (e.get('_type'), GD.edid(GD.from_key(e['_from'])) or e['_from']),
                                'go': {'kind': 'record', 'key': key}})
        else:
            f = GD.from_key(key)
            add('Changed records', {'key': k, 'label': GD.edid(f) or _rec_name(f) or key,
                                    'sub': '%s · %s' % (GD.forms[f][1].tag, 'voice' if espwrite.voice_only(e) else
                                                        ', '.join(sorted(p for p in e if not p.startswith('_')))[:80]),
                                    'go': {'kind': 'record', 'key': key}})
    for k, e in ED.refs.items():
        f = GD.from_key(k)
        what = 'removed' if e.get('removed') else 'replaced by %s' % _rec_name(_rfid(e['base'])) if e.get('base') else 'moved' if 'p' in e else 'changed'
        add('Things changed', {'key': k, 'label': _rec_name(_base_of(k)) if GD.forms[f][1].tag in ('REFR', 'ACHR') else k,
                               'sub': '%s · %s' % (what, _cell_label(GD.key(GD.ref_cell[f])) if f in GD.ref_cell else ''),
                               'go': {'kind': 'thing', 'key': k, 'cell': GD.key(GD.ref_cell[f]) if f in GD.ref_cell else ''}})
    for k, e in ED.new.items():
        b = e['base']
        add('Things placed', {'key': k, 'label': _rec_name(_rfid(b)) if b.startswith('+R') else (GD.name(GD.from_key(b)) or GD.edid(GD.from_key(b))),
                              'sub': _cell_label(e['cell']), 'go': {'kind': 'thing', 'key': k, 'cell': e['cell']}})
    for k, pl in ED.places.items():
        add('New places', {'key': k, 'label': pl.get('name') or pl.get('edid') or k, 'sub': pl.get('kind', ''),
                           'go': {'kind': 'place', 'key': k}})
    for k, e in ED.cellinfo.items():
        add('Places renamed', {'key': k, 'label': e.get('name') or e.get('edid') or _cell_label(k[1:]),
                               'sub': 'cell properties' if e.get('props') and 'edid' not in e else _cell_label(k[1:]),
                               'go': {'kind': 'place', 'key': k[1:]}})
    for k in ED.land:
        add('Ground', {'key': k, 'label': _cell_label(k[1:]) or k[1:], 'sub': 'ground shaped or painted',
                       'go': {'kind': 'place', 'key': k[1:]}})
    for k, e in ED.nav.items():
        add('Navmesh', {'key': k, 'label': _cell_label(k[1:]) or k[1:],
                        'sub': '%s, %d triangles%s' % (e.get('how', 'generated'), len(e['nvnm']['tris']),
                                                       ", replaces the game's" if e.get('replace') else ''),
                        'go': {'kind': 'place', 'key': k[1:]}})
    order = ['Things placed', 'Things changed', 'New places', 'Places renamed', 'Ground', 'Navmesh', 'New records',
             'Changed records']
    return {'groups': [{'group': g, 'rows': groups[g]} for g in order if g in groups], 'edits': ED.summary()}


def changes_drop(body):
    """Take changes back ({keys}): one Undo. A new record something still uses, or a new place, goes through its own
    delete (which says what's in the way)."""
    keys = body['keys']
    simple = {}
    for k in keys:
        if k.startswith('%+R'):
            if len(keys) == 1:
                return record_delete({'key': k[1:]})
            raise ValueError('Take new records out one at a time (each says what still uses it).')
        if k.startswith('+C'):
            if len(keys) == 1:
                return delete_place({'id': k})
            raise ValueError('Take new places out one at a time.')
        simple[k] = None
    ED.apply('Take back %d change%s' % (len(simple), '' if len(simple) == 1 else 's') if len(simple) > 1 else 'Take back a change', simple)
    return {'edits': ED.summary()}


_KIND_NAMES = dict({t: lab for _g, kinds in OBJECT_TREE for lab, t in kinds},
                   INFO='Dialogue Response', NAVI='Navmesh Info', IDLM='Idle Marker', LSCR='Load Screen')
_contents = [None, None, None]     # [GD, plugin index, plugin_contents()'s answer]: the saved file changes only with a load
_CONTENT_ROWS = 300         # rows a kind shows at most (the rest are counted)
_CELL_GROUPS = (tes4.G_CELL_CHILDREN, tes4.G_CELL_PERSISTENT, tes4.G_CELL_TEMPORARY, tes4.G_CELL_VWD)


def plugin_contents():
    """What the active plugin holds as saved (the Changes panel's "In the plugin"), read from the file through GD,
    not from the edits: its worldspaces, its cells with what each holds (things placed, changed, removed, ground,
    navmesh), then its records kind by kind, new ones and changes to other files'. {name, saved, total, groups:
    [{group, sub, n, more, rows: [{key, label, sub, go}]}]}; go as changes_list's."""
    name = ACTIVE or NEW_NAME or ''
    if not ACTIVE or ACTIVE.lower() not in GD.names:
        return {'name': name, 'saved': False, 'total': 0, 'groups': []}
    ai = GD.names.index(ACTIVE.lower())
    if _contents[0] is GD and _contents[1] == ai:
        return _contents[2]
    p = GD.plugins[ai]
    cells, kinds, total = {}, {}, 0
    for rec, path in p.walk():
        total += 1
        fid = GD.to_global(ai, rec.formid)
        new = fid >> 24 == ai
        tag = rec.tag
        if tag in gamedata.REF_TYPES or tag == 'LAND':
            label = next((lab for gt, lab, _o in reversed(path) if gt in _CELL_GROUPS), None)
            if label is None:
                continue
            c = cells.setdefault(GD.to_global(ai, label), {})
            if tag == 'LAND':
                what = 'ground'
            elif tag == 'NAVM':
                what = 'navmesh'
            elif new:
                what = 'placed'
            elif rec.flags & 0x20:
                what = 'removed'
            else:
                what = 'changed'
                if rec.flags & 0x800:       # (initially disabled and sunk out of sight: how Skyforge removes one)
                    d = p.fields(rec).get('DATA')
                    if d and len(d) >= 12 and struct.unpack_from('<f', d, 8)[0] <= -29999:
                        what = 'removed'
            c[what] = c.get(what, 0) + 1
            continue
        if tag == 'CELL':
            cells.setdefault(fid, {})['_cell'] = 'new' if new else 'changed'
            continue
        kinds.setdefault(tag, []).append((fid, new, rec))

    def owner(fid):
        return GD.plugins[fid >> 24].path.replace('\\', '/').rsplit('/', 1)[-1]

    def label_of(fid, rec):
        f = p.fields(rec)
        e = tes4.zstr(f['EDID']) if f.get('EDID') else ''
        try:
            n = GD.name(fid)
        except Exception:
            n = ''
        return (e + (' · ' + n if n and n != e else '')) if e else (n or GD.key(fid))

    groups = []
    worlds = kinds.pop('WRLD', [])
    if worlds:
        groups.append({'group': 'Worldspaces', 'n': len(worlds), 'more': 0, 'sub': _new_changed(worlds),
                       'rows': [{'key': GD.key(f), 'label': label_of(f, r), 'sub': 'new' if nw else 'changes ' + owner(f),
                                 'go': {'kind': 'record', 'key': GD.key(f)}} for f, nw, r in worlds]})
    if cells:
        order = ('placed', 'changed', 'removed', 'ground', 'navmesh')
        persistent = {cell: world for world, cell in GD.world_persistent.items()}
        rows = []
        for c, what in sorted(cells.items(), key=lambda x: -sum(v for k, v in x[1].items() if k != '_cell')):
            ck = GD.key(c) if c in GD.forms else ''
            bits = ['%d %s' % (what[k], k) if k in ('placed', 'changed', 'removed') else k for k in order if what.get(k)]
            if what.get('_cell') == 'new':
                bits.insert(0, 'new')
            grid = GD.cell_grid(c) if c in GD.ext_cells else None
            label = _cell_label(ck) or ck
            if grid and label == ck:
                label = '%s %d, %d' % (GD.edid(GD.ext_cells[c]) or 'wilderness', grid[0], grid[1])
            elif label == ck and c in persistent:
                label = '%s (persistent)' % (GD.edid(persistent[c]) or ck)
            # (a world's persistent cell isn't a place to stand in: its record is shown instead)
            rows.append({'key': ck, 'label': label, 'sub': ' · '.join(bits) or 'cell changed',
                         'go': {'kind': 'record' if c in persistent else 'place', 'key': ck}})
        shown = rows[:_CONTENT_ROWS]
        sums = {k: sum(w.get(k, 0) for w in cells.values()) for k in ('placed', 'changed', 'removed')}
        groups.append({'group': 'Cells', 'n': len(rows), 'more': len(rows) - len(shown), 'rows': shown,
                       'sub': ' · '.join('%d %s' % (v, k) for k, v in sums.items() if v)})
    known = [t for _g, ks in OBJECT_TREE for _l, t in ks]
    for tag in sorted(kinds, key=lambda t: (known.index(t) if t in known else len(known), _KIND_NAMES.get(t, t))):
        recs = kinds[tag]
        rows = [{'key': GD.key(f), 'label': label_of(f, r), 'sub': ('deleted · ' if r.flags & 0x20 else '') +
                 ('new' if nw else 'changes ' + owner(f)), 'go': {'kind': 'record', 'key': GD.key(f)}}
                for f, nw, r in recs[:_CONTENT_ROWS]]
        groups.append({'group': _KIND_NAMES.get(tag, tag), 'type': tag, 'n': len(recs), 'more': len(recs) - len(rows),
                       'sub': _new_changed(recs), 'rows': rows})
    got = {'name': name, 'saved': True, 'total': total, 'groups': groups}
    _contents[:] = [GD, ai, got]
    return got


def _new_changed(recs):
    new = sum(1 for _f, nw, _r in recs if nw)
    return ' · '.join(s for s in ('%d new' % new if new else '', '%d changed' % (len(recs) - new) if len(recs) > new else '') if s)


def plugin_details(body):
    """The plugin's author and description ({author, description}), written into its header at Save: one Undo."""
    h = {'author': str(body.get('author', ''))[:500], 'description': str(body.get('description', ''))[:2000]}
    ED.apply('Plugin details', {'$header': h})
    return {'edits': ED.summary()}


# ---------- File › Light plugin (ESL): the check, compacting form IDs, the light flag (esl.py) ----------
def _esl_path():
    if not ACTIVE:
        raise esl.CantCompact('Save your work into a plugin first (File › Save).')
    path = plugin_path(ACTIVE)
    if not path:
        raise esl.CantCompact("%s isn't saved yet: Save first." % ACTIVE)
    return path


def esl_info():
    """esl.check for the active plugin, with the plugins in Data (or the MO2 profile) that master on it."""
    path = _esl_path()
    mastered = [f['name'] for f in data_files(GD.data_dir)
                if any(m.lower() == ACTIVE.lower() for m in f.get('masters', []))]
    got = esl.check(path, mastered)
    stem = os.path.splitext(ACTIVE)[0].lower()
    got['archives'] = [n for n in os.listdir(os.path.dirname(path))
                       if n.lower().endswith('.bsa') and n.lower().startswith(stem)]
    got['unsaved'] = bool(ED)
    return got


def _esl_reload():
    loaded = [fname(i) for i in range(len(GD.plugins))]
    STATE['loading'] = True
    threading.Thread(target=load, args=(loaded, ACTIVE), daemon=True).start()


def esl_compact(body):
    """Compact the active plugin's form IDs (one file step, not an Undo; the old file in backups/), then flag it
    light when body['light'], then load again."""
    path = _esl_path()
    if ED:
        raise esl.CantCompact('There are unsaved changes: Save first, then compact.')
    info = esl_info()
    if not info['can_compact']:
        raise esl.CantCompact(' '.join(info['reasons']) or '%s needs no compacting.' % ACTIVE)
    GD.plugins[GD.names.index(ACTIVE.lower())].close()      # (Windows won't replace a file that's open)
    try:
        got = esl.compact_file(path, home.BACKUPS, os.path.join(home.HOME, 'cache'))
        if body.get('light'):
            got['light'] = esl.set_light(path, True, home.BACKUPS)['changed']
    finally:
        _esl_reload()
    return got


def esl_light(body):
    """Set or clear the active plugin's light flag (header 0x200); only set when its own form IDs fit."""
    path = _esl_path()
    if ED:
        raise esl.CantCompact('There are unsaved changes: Save first.')
    on = bool(body.get('on', True))
    if on and not esl.check(path)['fits']:
        raise esl.CantCompact("Its own form IDs don't fit a light plugin yet: compact them first.")
    GD.plugins[GD.names.index(ACTIVE.lower())].close()
    try:
        got = esl.set_light(path, on, home.BACKUPS)
    finally:
        _esl_reload()
    return got


# ---------- navmesh: where people can walk (navmesh.py), drawn over the Render Window ----------
def navmesh_view(cell_key):
    """[{key, plugin, verts: [x, y, z, ...], tris: [[a, b, c, flags, cover], ...], doors, links}] for each navmesh
    of a cell (the winning version of each)."""
    made = ED.nav.get('~' + cell_key)
    if made:                            # (a generated or hand-edited one waiting for Save)
        return [_nav_view(cell_key, made['nvnm'], made)]
    if cell_key.startswith('+C'):
        return []
    cell = GD.from_key(cell_key)
    out = []
    for fid, (i, rec) in sorted(GD.cell_refs.get(cell, {}).items()):     # (form ID order: as navgame.merge numbers them)
        if rec.tag != 'NAVM' or rec.flags & tes4.DELETED:
            continue
        data = GD.plugins[i].data(rec)
        nv = next((b for t, b in tes4.iter_subrecords(data) if t == 'NVNM'), None)
        if nv is None:
            continue
        try:
            d = navmesh.decode(nv)
        except (ValueError, struct.error):
            continue
        out.append({'key': GD.key(fid), 'cell': cell_key, 'plugin': fname(i), 'verts': [c for v in d['verts'] for c in v],
                    'tris': [[t[0], t[1], t[2], t[6], t[7]] for t in d['tris']],
                    'doors': [x[0] for x in d['doors']], 'links': len(d['links']), 'cover': len(d['cover'])})
    return out


NAV_SOLID = {'STAT', 'MSTT', 'FURN', 'CONT', 'ACTI', 'FLOR', 'TREE', 'SCOL', 'TACT'}   # (what people walk on or round;
# loose clutter, doors, people, effects and markers aren't: the Creation Kit leaves them out too)


def _rot(rx, ry, rz):
    """The Render Window's turn (world.js: rotation (-rx, -ry, -rz), order XYZ: R = Rx · Ry · Rz) as a 3x3."""
    a, b, c = -rx, -ry, -rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rxm = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    rym = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rzm = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    mul = lambda m, n: tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(rxm, rym), rzm)


def _nav_water_inside(cell_key):
    """An interior's water level (DATA has water and XCLW a height), or None."""
    if cell_key.startswith('+C'):
        return None
    f = GD.fields(GD.from_key(cell_key))
    data, w = f.get('DATA', b'\0'), f.get('XCLW')
    if not (data and data[0] & 0x2) or not w or len(w) < 4:
        return None
    level = struct.unpack_from('<f', w)[0]
    return level if abs(level) < 1e6 else None


def _nav_input(cell_key):
    """(world triangles of the cell's solid things, [(x, y, z, door key)] its doors that lead somewhere)."""
    things = cell(cell_key)['things'] if cell_key.startswith('+C') else cell_things(GD.from_key(cell_key))
    things = [t for t in things if t.get('state') != 'removed']
    doors = [(t['p'][0], t['p'][1], t['p'][2], t['key']) for t in things if t['type'] == 'DOOR' and t.get('door')]
    return _mesh_tris([t for t in things if t['type'] != 'DOOR']), doors


def _nav_where(cell_key):
    """An exterior cell's (world key, x, y), or None inside."""
    if cell_key.startswith('+C'):
        if '|' not in cell_key:
            return None
        w, xy = cell_key.split('|')[:2]
        if xy == 'persistent':
            return None
        x, y = (int(v) for v in xy.split(','))
        return w, x, y
    fid = GD.from_key(cell_key)
    if fid not in GD.ext_cells:
        return None
    x, y = GD.cell_grid(fid)
    return GD.key(GD.ext_cells[fid]), x, y


def _nav_input_out(world, cx, cy):
    """Outside: (world triangles of the cell's ground and of the solid things standing in it or reaching into it,
    doors that lead somewhere, the water's height or None, the cell's square (x0, y0, size))."""
    size = GD.CELL_SIZE
    x0, y0 = cx * size, cy * size
    got = world_cells(world, [(x, y) for y in (cy - 1, cy, cy + 1) for x in (cx - 1, cx, cx + 1)])
    mid = next((c for c in got if c['x'] == cx and c['y'] == cy), None)
    if not mid or not mid.get('land'):
        raise ValueError('That cell has no ground.')
    h = mid['land']['h']
    tris = []
    step = size / 32.0
    for r in range(32):
        for k in range(32):
            p = lambda kk, rr: (x0 + kk * step, y0 + rr * step, h[rr * 33 + kk])
            tris.append((p(k, r), p(k + 1, r), p(k + 1, r + 1)))
            tris.append((p(k, r), p(k + 1, r + 1), p(k, r + 1)))
    things, doors = [], []
    reach = 1500.0
    for c in got:
        for t in c.get('things', []):
            x, y = t['p'][0], t['p'][1]
            if not (x0 - reach <= x <= x0 + size + reach and y0 - reach <= y <= y0 + size + reach):
                continue
            if t.get('state') == 'removed':
                continue
            if t['type'] == 'DOOR':
                if t.get('door') and x0 <= x < x0 + size and y0 <= y < y0 + size:
                    doors.append((x, y, t['p'][2], t['key']))
                continue
            things.append(t)
    doors += _nav_persistent_doors(world, x0, y0, size, set(d[3] for d in doors))
    tris += _mesh_tris(things)
    water = mid.get('water')
    if water is not None and water < -1e6:
        water = None
    return tris, doors, water, (x0, y0, size)


def _nav_persistent_doors(world, x0, y0, size, have):
    """Load doors standing in a cell's square that live in the world's persistent cell (where the game keeps every
    linked door outside): [(x, y, z, key)], as moved or taken away in the edits."""
    if world.startswith('+C'):
        return []
    pc = GD.world_persistent.get(GD.from_key(world))
    out = []
    for g_, (i, rec) in GD.cell_refs.get(pc, {}).items():
        if rec.tag != 'REFR' or rec.flags & tes4.DELETED:
            continue
        k = GD.key(g_)
        if k in have:
            continue
        f = GD.plugins[i].fields(rec)
        if 'XTEL' not in f or 'DATA' not in f or 'NAME' not in f:
            continue
        base = GD.to_global(i, struct.unpack_from('<I', f['NAME'])[0])
        if base not in GD.forms or GD.forms[base][1].tag != 'DOOR':
            continue
        p = list(struct.unpack_from('<3f', f['DATA']))
        e = ED.refs.get(k)
        if e:
            if e.get('removed') or e.get('state') == 'removed':
                continue
            p = list(e.get('p', p))[:3]
        if x0 <= p[0] < x0 + size and y0 <= p[1] < y0 + size:
            out.append((p[0], p[1], p[2], k))
    return out


def _mesh_tris(things):
    """World triangles of solid things (what people walk on or round)."""
    tris = []
    for t in things:
        if t['type'] not in NAV_SOLID or t.get('marker') or t.get('fx') or t.get('actor') or not t['model']:
            continue
        shapes = mesh(t['model']).get('shapes', [])
        R, s = _rot(*t['p'][3:6]), t.get('s') or 1.0
        px, py, pz = t['p'][:3]
        for sh in shapes:
            if sh.get('alpha') in ('fx', 'blend'):
                continue
            v, idx = sh['p'], sh['i']
            w = []
            for k in range(0, len(v), 3):
                x, y, z = v[k] * s, v[k + 1] * s, v[k + 2] * s
                w.append((R[0][0] * x + R[0][1] * y + R[0][2] * z + px, R[1][0] * x + R[1][1] * y + R[1][2] * z + py,
                          R[2][0] * x + R[2][1] * y + R[2][2] * z + pz))
            for k in range(0, len(idx) - 2, 3):
                tris.append((w[idx[k]], w[idx[k + 1]], w[idx[k + 2]]))
    return tris


def _nav_game(key):
    """The game's navmeshes of a cell: [(form ID, file index, record)] (none for a place of the mod's own)."""
    return [] if key.startswith('+C') else navgame.cell_navmeshes(GD, GD.from_key(key))


def _nav_neighbour(key, dx, dy):
    """The cell next to an exterior cell (a key), or None."""
    where = _nav_where(key)
    if not where:
        return None
    w, x, y = where
    if w.startswith('+C'):
        x0, y0, x1, y1 = own_world_info(w)['bounds']
        return '%s|%d,%d' % (w, x + dx, y + dy) if x0 <= x + dx <= x1 and y0 <= y + dy <= y1 else None
    c = GD.grid(GD.from_key(w)).get((x + dx, y + dy))
    return GD.key(c) if c is not None else None


def _nav_seams(key, batch):
    """Outside: {side: border edges} of the neighbouring cells' navmeshes that aren't being made now (an edited or
    generated one waiting for Save, else the game's), the edges facing this cell that are open or join this cell's
    own game navmeshes: navgen lays this cell's border on their points."""
    where = _nav_where(key)
    if not where:
        return None
    size = GD.CELL_SIZE
    own = set(f for f, _i, _r in _nav_game(key))
    seams = {}
    for side, (dx, dy) in enumerate(navgame.SIDES):
        nk = _nav_neighbour(key, dx, dy)
        if nk is None or nk in batch:
            continue
        w, nx, ny = _nav_where(nk)
        e = ED.nav.get('~' + nk)
        if e:
            lst = [(e['nvnm'], None)]
        else:
            lst = []
            for _f, i, r in _nav_game(nk):
                try:
                    d = navgame.decode_global(GD, i, r)
                except (ValueError, struct.error, KeyError):
                    continue
                lst.append((d, lambda t, k, d=d: d['links'][t[3 + k]][1] in own))
        edges = []
        for d, usable in lst:
            edges += navgame.seam_edges(d, nx * size, ny * size, size, side ^ 1, usable)
        if edges:
            seams[side] = edges
    return seams


def _nav_one(key, batch=()):
    """One cell's generated navmesh: (nm, stats, door keys in its door order, the game's navmeshes it replaces)."""
    t0 = time.time()
    where = _nav_where(key)
    if where:
        tris, doors, water, area = _nav_input_out(*where)
        nm, stats = navgen.generate(tris, [(x, y, z, 0) for x, y, z, _k in doors], area=area, water=water,
                                    seams=_nav_seams(key, set(batch)))
    else:
        tris, doors = _nav_input(key)
        nm, stats = navgen.generate(tris, [(x, y, z, 0) for x, y, z, _k in doors], water=_nav_water_inside(key))
    stats['seconds'] = round(time.time() - t0, 1)
    if nm is None:
        return None, stats, [], []
    # (which door each door triangle is: matched back by position, the order navgen kept)
    order = []
    for tri, _crc, _ref in nm['doors']:
        c = [sum(nm['verts'][v][k] for v in nm['tris'][tri][:3]) / 3 for k in range(2)]
        order.append(min(doors, key=lambda d: math.hypot(d[0] - c[0], d[1] - c[1]))[3])
    return nm, stats, order, [GD.key(f) for f, _i, _r in _nav_game(key)]


def _nav_view(key, nm, entry=None):
    entry = entry or {}
    return {'key': '~' + key, 'cell': key, 'plugin': entry.get('how', 'generated'), 'verts': [c for v in nm['verts'] for c in v],
            'tris': [[t[0], t[1], t[2], t[6], t[7]] for t in nm['tris']], 'doors': [d[0] for d in nm['doors']],
            'links': len(nm.get('links', [])), 'cover': len(nm.get('cover', [])), 'replaces': len(entry.get('replace', []))}


NAV_PREVIEW = {}            # {'token', 'keys', 'made', 'after'}: the last preview of cells with the game's navmesh,
                            # kept for the yes that replaces them (made again when anything changed since); token
                            # before, after once the cells without the game's were kept (the yes takes that step back)


def _ed_token():
    return (len(ED.undo), len(ED.redo), id(ED.undo[-1]) if ED.undo else 0)


def navmesh_generate(body):
    """Generate a navmesh for a cell (navgen.py), outside for the 3 x 3 cells round it ('around'). Cells without one
    keep theirs as edits (one Undo for all, written at Save, joined to each other and to the navmeshes round them).
    A cell with the game's own navmesh is shown as a preview first ('ask'); with {replace: true} it takes the game's
    place (navgame.py: the same form ID, the cell's other navmeshes sunk, the neighbours re-linked at Save)."""
    key = body['cell']
    keys = [key]
    where = _nav_where(key)
    if where and body.get('around'):
        w, cx, cy = where
        keys = []
        for y in (cy - 1, cy, cy + 1):
            for x in (cx - 1, cx, cx + 1):
                if w.startswith('+C'):
                    x0, y0, x1, y1 = own_world_info(w)['bounds']
                    if x0 <= x <= x1 and y0 <= y <= y1:
                        keys.append('%s|%d,%d' % (w, x, y))
                else:
                    c = GD.grid(GD.from_key(w)).get((x, y))
                    if c is not None:
                        keys.append(GD.key(c))
    t0 = time.time()
    views, keep, previews, why = [], {}, 0, ''
    total = {'triangles': 0, 'doors': 0, 'doors_wanted': 0, 'water': 0, 'cover': 0}
    # (the cells getting a new navmesh now: their borders with each other are laid on the shared grid, those with a
    # cell that keeps the game's navmesh on the game's points; a cell only previewed is laid as if replaced)
    fresh = set(keys) if body.get('replace') else set(k for k in keys if not _nav_game(k))
    reuse = {}
    if body.get('replace') and NAV_PREVIEW.get('keys') == keys and NAV_PREVIEW.get('after') == _ed_token():
        # (the preview just shown, nothing changed since but the cells it kept without asking: that step is taken
        # back, this one has them all, laid against the replaced ones now)
        if NAV_PREVIEW['after'] != NAV_PREVIEW['token']:
            ED.do_undo()
        reuse = {m[0]: m for m in NAV_PREVIEW['made'] if m[4]}
    made = []
    for k in keys:
        if k in reuse:
            made.append(reuse[k])
            continue
        nm, stats, order, replace = _nav_one(k, fresh if k in fresh else keys)
        if nm is None:
            why = why or stats.get('why', '')
            continue
        made.append((k, nm, stats, order, replace))
    asks = 0
    for k, nm, stats, order, replace in made:
        views.append(_nav_view(k, nm))
        for f in total:
            total[f] += stats.get(f, 0) or 0
        if body.get('preview') or (replace and not body.get('replace')):
            previews += 1
            asks += bool(replace)
        else:
            keep['~' + k] = {'nvnm': json.loads(json.dumps(nm)), 'doors': order, 'replace': replace,
                             'how': 'generated'}
    if not views:
        raise ValueError(why or 'Nothing walkable was found.')
    # (the time it took to make them, also when the yes reuses the preview)
    total.update(seconds=round(max(time.time() - t0, sum(m[2].get('seconds', 0) for m in made)), 1), cells=len(views),
                 previews=previews)
    out = {'navmeshes': views, 'navmesh': next((v for v in views if v['cell'] == key), views[0]), 'stats': total,
           'preview': not keep}
    if asks and not body.get('preview'):
        NAV_PREVIEW.update(token=_ed_token(), keys=keys, made=made)
        out['ask'] = {'cells': asks, 'navmeshes': sum(len(m[4]) for m in made)}
        out['why'] = ("%d of these cells have the game's own navmesh." % asks if len(views) > 1
                      else "This cell has the game's own navmesh.")
    if keep:
        ED.apply('Generate navmesh' + (' (%d cells)' % len(keep) if len(keep) > 1 else ''), keep)
        out['edits'] = ED.summary()
    if asks and not body.get('preview'):
        NAV_PREVIEW['after'] = _ed_token()
    return out


NAV_FLAGS = {'water': navmesh.TRI_WATER, 'preferred': navmesh.TRI_PREFERRED, 'nolarge': navmesh.TRI_NO_LARGE}


def _nav_take(key):
    """A cell's navmesh as an edit: the one waiting for Save, else the game's (all of the cell's navmeshes as one,
    replacing them at Save). A copy: what's changed goes in through ED.apply."""
    e = ED.nav.get('~' + key)
    if e:
        return json.loads(json.dumps(e))
    game = _nav_game(key)
    if not game:
        raise ValueError('This place has no navmesh yet: Generate navmesh first.')
    navs = [(f, navgame.decode_global(GD, i, r)) for f, i, r in game]
    nm, refs = navgame.merge(navs)
    return json.loads(json.dumps({'nvnm': nm, 'doors': [GD.key(r) if r else None for r in refs],
                                  'replace': [GD.key(f) for f, _i, _r in game], 'how': 'edited'}))


def nav_follow_ground(changes):
    """Ground about to change ({'#' + cell key: new land} among `changes`): each of those cells' navmeshes (the one
    waiting for Save, else the game's, taken over) has its points that stood on the old ground moved up or down with
    it, put into `changes` so they join the ground's Undo. Read before ED.apply (the old ground is the edits' now).
    Returns how many points moved."""
    moved = 0
    for k in [k for k in changes if k.startswith('#') and changes[k]]:
        key = k[1:]
        where = _nav_where(key)
        if not where or '~' + key in changes or ('~' + key not in ED.nav and not _nav_game(key)):
            continue
        w, x, y = where
        try:
            old = (world_cells(w, [(x, y)], things=False)[0].get('land') or {}).get('h')
            e = _nav_take(key)
        except (KeyError, ValueError, struct.error):
            continue
        if not old or len(old) != 1089:
            continue
        n = navgame.follow_ground(e['nvnm'], old, changes[k]['h'], x * GD.CELL_SIZE, y * GD.CELL_SIZE)
        if n:
            changes['~' + key] = e
            moved += n
    return moved


def navmesh_edit(body):
    """A hand edit of a cell's navmesh ({cell, op, ...}), one Undo: op 'delete' {tris}; 'flag' {tris, flag: water |
    preferred | nolarge, on}; 'move' {verts: {index: [x, y, z]}}; 'door' {tris, on}; 'cover' {tris, on}; 'water'
    (every triangle from the cell's water height). A game navmesh edited the first time is taken over whole."""
    key, op = body['cell'], body['op']
    e = _nav_take(key)
    nm = e['nvnm']
    tris = sorted(set(int(t) for t in body.get('tris', []) if 0 <= int(t) < len(nm['tris'])))
    if op in ('delete', 'flag', 'door', 'cover') and not tris:
        raise ValueError('Pick triangles first.')
    n = len(tris)
    what = '%d triangle%s' % (n, '' if n == 1 else 's')
    if op == 'delete':
        if n >= len(nm['tris']):
            raise ValueError('A navmesh needs at least one triangle.')
        e['doors'] = navgame.delete(nm, e['doors'], tris)
        label = 'Navmesh: delete ' + what
    elif op == 'flag':
        bit = NAV_FLAGS[body['flag']]
        navgame.set_flag(nm, tris, bit, bool(body.get('on', True)))
        label = 'Navmesh: %s %s %s' % (what, 'marked' if body.get('on', True) else 'unmarked',
                                       {'water': 'water', 'preferred': 'preferred', 'nolarge': 'no large creatures'}[body['flag']])
    elif op == 'move':
        verts = {int(i): p for i, p in body.get('verts', {}).items() if 0 <= int(i) < len(nm['verts'])}
        if not verts:
            raise ValueError('Pick a point first.')
        navgame.move(nm, verts)
        label = 'Navmesh: move %d point%s' % (len(verts), '' if len(verts) == 1 else 's')
    elif op == 'door':
        where = _nav_where(key)
        doors = _nav_input_out(*where)[1] if where else _nav_input(key)[1]
        e['doors'] = navgame.mark_doors(nm, e['doors'], tris, bool(body.get('on', True)), doors)
        label = 'Navmesh: %s door triangle%s' % (('mark %d' if body.get('on', True) else 'unmark %d') % n, '' if n == 1 else 's')
    elif op == 'cover':
        navgame.mark_cover(nm, tris, bool(body.get('on', True)))
        label = 'Navmesh: cover %s %s' % ('on' if body.get('on', True) else 'off', what)
    elif op == 'water':
        where = _nav_where(key)
        level = (outside.water_of(GD, GD.from_key(where[0]), GD.from_key(key)) if where and not where[0].startswith('+C')
                 else (own_world_info(where[0]).get('water') if where else _nav_water_inside(key)))
        if level is None:
            raise ValueError('This place has no water.')
        n = navgame.water(nm, level)
        label = 'Navmesh: water from the water height (%d triangles)' % n
    else:
        raise ValueError('Unknown navmesh edit: %s' % op)
    ED.apply(label, {'~' + key: e})
    return {'navmesh': _nav_view(key, nm, e), 'edits': ED.summary(), 'label': label}


# ---------- conflicts: every version of a record side by side (xEdit's view, where you work) ----------
def _plain_text(f):
    """A plain field's value as short text, for comparing versions."""
    k, v = f['kind'], f['value']
    if k == 'fid':
        return f.get('name') or v or ''
    if k == 'enum':
        return next((l for c, l in f.get('choices', []) if c == v), str(v))
    if k == 'flags':
        return ', '.join(l for c, l in f.get('choices', []) if v & c) or '—'
    if k == 'fids':
        return ', '.join(n or k_ for k_, n in v)
    if k == 'float':
        return ('%.4f' % v).rstrip('0').rstrip('.')
    if k in ('list', 'responses'):
        cols = [c for c, _l, _k in f.get('columns', [])] if k == 'list' else ['text']
        return '; '.join(' '.join(str(r[c][1] or r[c][0]) if isinstance(r.get(c), list) else str(r.get(c, '')) for c in cols)
                         for r in v)
    if k == 'conds':
        return '; '.join(c['name'] for c in v)
    if k in ('stages', 'objectives', 'aliases', 'pktree'):
        return '%d' % len(v)
    if k == 'pkdata':                       # (a package's data values, the same however they were read)
        one = lambda x: (x[1] or x[0]) if isinstance(x, list) else str(x)
        return '; '.join(' '.join(one(r[x]) for x in ('value', 'how', 'form', 'num', 'radius', 'count', 'topic', 'subtype')
                                  if x in r) for r in v)
    return str(v)


def record_versions(key):
    """Every file's version of a record, field by field: {'plugins': [...], 'rows': [{label, values, differs}]}, the
    last plugin the winner; the unsaved changes as one more column when there are any."""
    fid = GD.from_key(key)
    vers = GD.versions.get(fid) or [GD.forms[fid]]
    cols, names = [], []
    for i, rec in vers:
        names.append(fname(i))
        data = GD.plugins[i].data(rec)
        if schema.editable(rec.tag):
            to = lambda v, i=i: GD.to_global(i, v) if v else 0
            try:
                fields = [(t, fidmap.field(rec.tag, t, b, to, None)) for t, b in tes4.iter_subrecords(data)]
                text_of = lambda tag, b, i=i, rec=rec: GD.text(i, rec.tag, tag, b, fid)
                key_of = lambda v: GD.key(v) if v in GD.forms or (v >> 24) < len(GD.plugins) else ''
                col = {_l: _plain_text(f) for f in schema.decode(rec.tag, fields, _rec_name, key_of, text_of)
                       for _l in [f['label']]}
            except (fidmap.Unknown, ValueError, KeyError, struct.error):
                col = {}
        else:
            col = {}
        # (and every field raw, with the record's flags: a difference anywhere shows, plain or not)
        col['Record flags'] = '%08X' % (rec.flags & ~tes4.COMPRESSED)
        seen = {}
        for t, b in tes4.iter_subrecords(data):
            seen[t] = seen.get(t, 0) + 1
            col['· ' + (t if seen[t] == 1 else '%s %d' % (t, seen[t]))] = _show(t, b, rec.tag, i)
        cols.append(col)
    if '%' + key in ED.records:
        names.append('your changes')
        cols.append({f['label']: _plain_text(f) for f in record_plain(fid)})
    order = []
    for c in cols:
        for k in c:
            if k not in order:
                order.append(k)
    rows = []
    for k in order:
        vals = [c.get(k, '') for c in cols]
        rows.append({'label': k, 'values': vals, 'differs': len(set(vals)) > 1})
    return {'plugins': names, 'rows': rows}


def topic_view(key):
    """A topic's responses, the unsaved ones and changes included: [{info, lines, conds (a short summary), new,
    changed}], in the order the game keeps them."""
    if key.startswith('+R'):
        infos = []
    else:
        infos = [GD.key(f) for f in GD.topic_infos.get(GD.from_key(key), {})]
    infos += [k[1:] for k, e in ED.records.items() if e.get('_type') == 'INFO' and e.get('_topic') == key and k[1:] not in infos]
    out = []
    for ik in infos:
        p = {x['path']: x for x in record_plain(ik)}
        conds = p['CTDA']['value'] if 'CTDA' in p else []
        out.append({'info': ik, 'lines': [r['text'] for r in p['TRDT']['value']] if 'TRDT' in p else [],
                    'conds': ['%s%s' % (c['name'], (' ' + c['p1'][1]) if isinstance(c.get('p1'), list) and c['p1'][1] else '')
                              for c in conds[:3]] + (['…'] if len(conds) > 3 else []),
                    'new': ik.startswith('+R'), 'own': _own_line(ik),
                    'changed': '%' + ik in ED.records and not espwrite.voice_only(ED.records['%' + ik])})
        r = out[-1]
        if r['own']:
            r['voiced'] = sorted(int(n) for n, v in ((ED.records.get('%' + ik) or {}).get('_voice') or {}).items()
                                 if v and '|' not in str(n))
        else:
            r.update(game_voice_state(ik))
    return {'topic': key, 'responses': out, 'speech': hostos.speech_label(),
            'fuz': bool(voice.xwma_tool(os.path.dirname(GD.data_dir)))}


def dialogue_greeting(body):
    """What a person says when you talk to them ({npc, says}): a response in the plugin's own Hello topic (made
    once, in its dialogue quest), only for this person. One Undo."""
    npc = _person(body['npc'])
    says = (body.get('says') or '').strip()
    if not says:
        raise ValueError('What do they say?')
    quest, changes = _dialogue_quest()
    hello = None
    for k, e in list(ED.records.items()) + list(changes.items()):
        if e.get('_type') == 'DIAL' and e.get('_hello'):
            hello = k[1:]
    base = re.sub(r'\W', '', os.path.splitext(ACTIVE or 'Skyforge')[0]) or 'Skyforge'
    if hello is None:                       # (one saved before: the plugin's own Hello topic by its editor ID)
        f = next((f for f in GD.forms if GD.forms[f][1].tag == 'DIAL' and GD.edid(f) == base + 'Hello'), None)
        hello = GD.key(f) if f is not None else None
    if hello is None:
        tpl = _template('DIAL', lambda f, i, rec: GD.plugins[i].fields(rec).get('SNAM') == b'HELO')
        hello = ED.new_record_key()
        base = re.sub(r'\W', '', os.path.splitext(ACTIVE or 'Skyforge')[0]) or 'Skyforge'
        changes['%' + hello] = {'_from': tpl, '_type': 'DIAL', 'EDID': base + 'Hello', 'QNAM': quest, '_hello': True,
                                '_only': ['PNAM', 'DATA', 'SNAM', 'TIFC']}
    got = dialogue_add({'npc': npc, 'topic': hello, 'says': says, '_changes': changes})
    return got


def dialogue_line(body):
    """A line's text changed ({info, text}; n: which spoken line, the first by default): one Undo."""
    ik, n = body['info'], int(body.get('n', 0))
    rows = next(p['value'] for p in record_plain(ik) if p['kind'] == 'responses')
    rows = [dict(r, sound=r['sound']) for r in rows]
    if n >= len(rows):
        raise ValueError('There\'s no line %d.' % (n + 1))
    rows[n]['text'] = body['text']
    return record_edit({'key': ik, 'set': {'TRDT': rows}, 'label': 'Dialogue: ' + body['text'][:30]})


def script_post(path, body):
    """Save a script's source, compile it (saving first when the text comes with it), or unpack the game's sources."""
    if path == '/api/scripts/unpack':
        return dict(scripts.unpack(), status=scripts.status())
    name = body.get('name', '')
    out = {}
    if 'text' in body:
        out['saved'] = scripts.save(name, body['text'])
    if path == '/api/script/compile':
        out.update(scripts.compile(name))
    return out


def conditions():
    """What the page needs to show and edit conditions: the functions (the game's own table), which parameter kinds
    are forms, the comparisons and what a condition can run on."""
    fs = condfuncs.functions()
    return {'functions': sorted(({'i': i, 'name': f['name'], 'params': f['params'], 'pnames': f.get('pnames', []),
                                  'help': f.get('help', '')} for i, f in fs.items()),
                                key=lambda f: f['name'].lower()),
            'form': sorted(condfuncs.FORM), 'ops': schema.OPS, 'run': schema.RUN_ON}


def _show(tag, b, rtype, i):
    """A subrecord as text for the record view: text, a number, a form, or bytes."""
    if tag in ('FULL', 'DESC', 'NAM1', 'RNAM', 'ITXT', 'CNAM') and GD.plugins[i].localized and len(b) == 4:
        return GD.text(i, rtype, tag, b)
    if b and b[-1:] == b'\0' and all(32 <= c < 127 or c in (9, 10, 13) for c in b[:-1]):
        return b[:-1].decode('cp1252')
    if len(b) == 4 and tag not in ('DATA',):
        v = struct.unpack('<I', b)[0]
        fid = GD.to_global(i, v)
        if fid in GD.forms and v >= 0x800:
            return '%s [%s %s]' % (GD.edid(fid), GD.forms[fid][1].tag, GD.key(fid))
    return b[:64].hex(' ') + (' …' if len(b) > 64 else '')


def record(key):
    if key.startswith('+R'):
        e = _new_rec(key)
        return {'key': key, 'type': e['_type'], 'edid': e['EDID'], 'name': e.get('FULL') or GD.name(GD.from_key(e['_from'])),
                'plugin': 'new, not saved yet', 'model': '', 'placed': False, 'flags': 0,
                'placeable': e['_type'] in gamedata.MODEL_TYPES or e['_type'] in ACTORS,
                'fields': [], 'plain': record_plain(key), 'changed': True, 'new': True, 'from': e['_from']}
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    f = []
    for tag, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
        f.append({'tag': tag, 'size': len(b), 'value': _show(tag, b, rec.tag, i)})
    model = GD.describe(fid)[3]
    placeable = rec.tag in gamedata.MODEL_TYPES or rec.tag in ACTORS
    out = {'key': key, 'type': rec.tag, 'edid': GD.edid(fid), 'name': GD.name(fid), 'plugin': fname(i),
           'versions': [fname(j) for j, _r in GD.versions.get(fid, [])],
           'model': GD.model_path(rec.tag, model) if model else '', 'placeable': placeable,
           'placed': fid in GD.ref_cell,
           'flags': rec.flags, 'fields': f}
    if schema.editable(rec.tag):
        out['plain'] = record_plain(fid)
        out['changed'] = '%' + key in ED.records
        if out['changed']:
            name = ED.records['%' + key].get('FULL')
            if name is not None:
                out['name'] = name
    return out


def _global_fields(fid):
    """A record's fields with every form ID made global (the load order's numbering)."""
    i, rec = GD.forms[fid]
    fn = lambda v: GD.to_global(i, v) if v else 0
    return [(t, fidmap.field(rec.tag, t, b, fn, None)) for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec))]


# New records (copies made in these edits, '+R000801') have a stand-in form ID until Save gives them their own: the
# top byte NEW_TOP, which no plugin of a load order reaches.
NEW_TOP = 0xFE


def _rfid(key):
    """A record key as a form ID: the load order's, or a new record's stand-in."""
    return (NEW_TOP << 24) | int(key[2:], 16) if key.startswith('+R') else GD.from_key(key)


def _rkey(v):
    return '+R%06X' % (v & 0xFFFFFF) if v >> 24 == NEW_TOP else GD.key(v)


def _new_rec(key):
    e = ED.records.get('%' + key)
    if e is None or '_from' not in e:
        raise ValueError('That new record is gone (undone or deleted).')
    return e


def _rec_name(v):
    if v >> 24 == NEW_TOP:
        e = ED.records.get('%' + _rkey(v))
        return (e.get('FULL') or GD.name(GD.from_key(e['_from'])) or e.get('EDID')) if e else '?'
    if v not in GD.forms:
        return 'Player' if v == 0x14 else '?'          # (PlayerRef: made by the engine, in no plugin)
    if GD.forms[v][1].tag in ('REFR', 'ACHR'):         # (a reference, as conditions run on: its own ID, else its base)
        return GD.edid(v) or ('%s (placed)' % _rec_name(_base_of(GD.key(v))))
    name = (ED.records.get('%' + GD.key(v)) or {}).get('FULL')
    return name or GD.name(v) or GD.edid(v)


def record_plain(fid):
    """A record's plain fields (schema.py) as the load order has it, the unsaved changes laid over. fid: a form ID
    or a record key (a new record's '+R…' too, whose fields are its source's with its changes)."""
    key = fid if isinstance(fid, str) else GD.key(fid)
    changes = ED.records.get('%' + key, {})
    src = GD.from_key(changes['_from']) if key.startswith('+R') else _rfid(key)
    i, rec = GD.forms[src]
    fields = _global_fields(src)
    if changes:
        fields = schema.apply(rec.tag, fields, changes, lambda k: _rfid(k) if k else 0,
                              lambda t: t.encode('utf-8') + b'\0')

    def text_of(tag, b):
        if tag in changes or not GD.plugins[i].localized:
            return tes4.zstr(b)
        return GD.text(i, rec.tag, tag, b, src)
    key_of = lambda v: _rkey(v) if v >> 24 == NEW_TOP or v in GD.forms or (v >> 24) < len(GD.plugins) else ''
    out = schema.decode(rec.tag, fields, _rec_name, key_of, text_of)
    if rec.tag == 'QUST':                   # (each log entry says which fragment runs with it)
        shape = _vmad_of(fields, 'QUST') or {}
        runs = {(f['stage'], f['log']): f['function'] for f in (shape.get('quest') or {}).get('fragments', [])}
        for p in out:
            if p['kind'] == 'stages':
                for st in p['value']:
                    for k, lg in enumerate(st['logs']):
                        lg['fragment'] = runs.get((st['index'], k), '')
    if rec.tag == 'PACK':
        # (an edit is laid over the record as the game has it, so a branch or value keeps the place it had THERE
        # (_n, or _copy for a copy): read back from the edited record, row k is the change's row k)
        for p in out:
            was = changes.get(p['path'])
            if p['kind'] in ('pktree', 'pkdata') and isinstance(was, list) and len(was) == len(p['value']):
                for row, w in zip(p['value'], was):
                    row.pop('_n', None)
                    row.update({k: w[k] for k in ('_n', '_copy') if k in w and w[k] is not None})
        _pack_words(out, key_of)
    if rec.tag == 'SCEN':
        _scene_plain(out, changes.get('HNAM'), fields)
    if rec.tag == 'DOBJ':
        _dobj_layered(out, src, key_of)
    if key.startswith('+R'):
        out.insert(0, {'path': 'EDID', 'label': 'Editor ID', 'kind': 'text', 'value': changes.get('EDID', '')})
    return out


def _dobj_layered(out, fid, key_of):
    """Default objects: an override holds only the slots it sets (Update.esm's 13 of its 366 pairs, the rest empty) and
    the game lays the versions over each other, so a slot only an earlier file sets is shown too, its value from the
    latest file that sets it (set_in names it); changing it adds it to this record."""
    have = {x.get('code') for x in out}
    for i, rec in reversed((GD.versions.get(fid) or [])[:-1]):
        to = lambda v, i=i: GD.to_global(i, v) if v else 0
        fields = [(t, fidmap.field('DOBJ', t, b, to, None)) for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec))]
        for x in schema.decode('DOBJ', fields, _rec_name, key_of, lambda t, b: ''):
            if x['code'] not in have:
                have.add(x['code'])
                out.append(dict(x, set_in=fname(i)))


def _scene_plain(out, was, fields):
    """A scene in the Record panel: rows keep the place they had in the record as the game has it (_n, as an edit is
    laid over that), actors are named by their quest's aliases, a line says what it says."""
    p = next((x for x in out if x['kind'] == 'scene'), None)
    if p is None:
        return
    sc = p['value']

    def same(rows, olds):
        if isinstance(olds, list) and len(olds) == len(rows):
            for row, w in zip(rows, olds):
                row.pop('_n', None)
                if isinstance(w, dict) and w.get('_n') is not None:
                    row['_n'] = w['_n']
    if isinstance(was, dict):
        for k in ('phases', 'actors', 'actions', 'conds'):
            same(sc[k], was.get(k))
        for ph, w in zip(sc['phases'], was.get('phases') or []):
            for k in ('start', 'done'):
                same(ph[k], w.get(k) if isinstance(w, dict) else None)
    # (where each phase stands now (_at, sent back: its fragments follow it, _scene_follow) and which fragments run)
    shape = _vmad_of(fields, 'SCEN') or {}
    fr = shape.get('scene') or {}
    p['frags'] = {'begin': bool(fr.get('begin')), 'end': bool(fr.get('end')), 'phases': [[] for _ in sc['phases']]}
    for k, ph in enumerate(sc['phases']):
        ph['_at'] = k
    for f in fr.get('phases', []):
        if f['phase'] < len(sc['phases']) and f['flags'] in (1, 2):
            p['frags']['phases'][f['phase']].append('start' if f['flags'] == 1 else 'end')
    quest = 0
    for t, b in schema._scene_parts(fields)['tail']:
        if t == 'PNAM' and len(b) == 4:
            quest = struct.unpack('<I', b)[0]
    p['quest'] = [GD.key(quest), _rec_name(quest)] if quest in GD.forms else ''
    p['aliases'] = []
    if quest in GD.forms and GD.forms[quest][1].tag == 'QUST':
        p['aliases'] = [[a['id'], a['name']] for a in
                        next((x['value'] for x in record_plain(quest) if x['kind'] == 'aliases'), [])]
    for a in sc['actions']:
        if a['type'] == 0 and a.get('topic'):
            try:
                topic = _rfid(a['topic'][0])
            except (KeyError, ValueError):
                continue
            for info in list(GD.topic_infos.get(topic, {}))[:1]:
                rows = next((x['value'] for x in record_plain(GD.key(info)) if x['kind'] == 'responses'), [])
                a['says'] = next((r['text'] for r in rows if r.get('text')), '')


# ---------- AI packages: the procedure tree and its data in words ----------
def _record_fields(key):
    """A record's fields (form IDs global) with the unsaved changes laid over; None if it isn't there."""
    changes = ED.records.get('%' + key, {})
    try:
        src = GD.from_key(changes['_from']) if key.startswith('+R') else _rfid(key)
    except (KeyError, ValueError):
        return None
    if src not in GD.forms:
        return None
    fields = _global_fields(src)
    if changes:
        fields = schema.apply(GD.forms[src][1].tag, fields, changes, lambda k: _rfid(k) if k else 0,
                              lambda t: t.encode('utf-8') + b'\0')
    return fields


def _pack_value_words(row, aliases):
    """A package data value in a few words: 'near Whiterun Bannered Mare (within 300)', 'yes', '2.5'."""
    nm = lambda v: (v[1] or v[0]) if isinstance(v, list) and v and v[0] else 'none'
    alias = lambda i: aliases.get(i) or 'alias %d' % i
    t = row['type']
    if t == 'ObjectList':
        return ''
    if 'value' in row:
        return ('yes' if row['value'] else 'no') if t == 'Bool' else ('%g' % row['value'] if t == 'Float' else str(row['value']))
    if 'how' in row and t == 'Location':
        how, num = row['how'], row.get('num', 0)
        s = {0: lambda: 'near ' + nm(row.get('form')), 1: lambda: 'in ' + nm(row.get('form')),
             4: lambda: 'near ' + nm(row.get('form')), 5: lambda: 'near ' + schema.PACK_OBJECT_TYPES.get(num, 'type %d' % num).lower(),
             6: lambda: 'near the linked reference' + (' (%s)' % nm(row['form']) if row.get('form') else ''),
             8: lambda: alias(num), 9: lambda: alias(num)}.get(how, lambda: schema.PACK_LOCATION.get(how, 'kind %d' % how).lower())()
        return s + (' (within %d)' % row['radius'] if row.get('radius') else '')
    if 'how' in row:
        how, num = row['how'], row.get('num', 0)
        s = {0: lambda: nm(row.get('form')), 1: lambda: nm(row.get('form')),
             2: lambda: schema.PACK_OBJECT_TYPES.get(num, 'type %d' % num).lower(),
             3: lambda: 'the linked reference' + (' (%s)' % nm(row['form']) if row.get('form') else ''),
             4: lambda: alias(num), 6: lambda: 'itself'}.get(how, lambda: schema.PACK_TARGET.get(how, 'kind %d' % how).lower())()
        return s + (' ×%d' % row['count'] if row.get('count') else '')
    if 'topic' in row:
        return nm(row['topic'])
    if 'subtype' in row:
        return row['subtype'].rstrip('\0')
    return ''


def _pack_words(out, key_of):
    """A package's data values named (by its own data inputs, else its template's) and in words; its tree's branches
    in words, or its template's tree (read only here: it's the template's) when it has none of its own."""
    by = {p['path']: p for p in out}
    data, tree = by.get('ANAM'), by.get('PRCB')
    if not data or not tree:
        return
    rows, inputs, tpl = tree['value'], tree.get('inputs') or [], (by.get('PKCU.template') or {}).get('value')
    if not rows and tpl:
        f = _record_fields(tpl)
        if f is not None:
            branches, names, _b, _n = schema._pack_tree(f)
            rows = schema._pktree_decode(branches, key_of, _rec_name)
            inputs = [{'index': i, 'name': n, 'public': bool(fl & 1)} for i, n, fl in names]
            tree['template'] = [tpl, by['PKCU.template'].get('name', '')]
            tree['shown'] = rows
    names = {x['index']: x['name'] for x in inputs}
    aliases = {}
    q = (by.get('QNAM') or {}).get('value')
    if q:
        qf = _record_fields(q)
        aliases = {a['id']: a['name'] for a in schema._aliases(qf or [], key_of, _rec_name)}
    words = {}
    for r in data['value']:
        r['name'] = names.get(r['index'], '')
        r['words'] = words[r['index']] = _pack_value_words(r, aliases)
    tree['outline'] = schema.pack_outline(rows, words, names)
    tree['inputs'] = inputs
    # (the tree on one line: 'Sequence › Travel (in Four Shields Tavern) › UnlockDoors › Sandbox (…)', each procedure
    # with the first place or target it's given)
    types = {r['index']: r['type'] for r in data['value']}
    short = []
    for r in rows:
        if 'proc' not in r:
            short.append(r['type'])
            continue
        w = next((words[i] for i in r.get('inputs', []) if types.get(i) in ('Location', 'SingleRef', 'TargetSelector', 'Topic')
                  and words.get(i)), '')
        short.append(r['proc'] + (' (%s)' % w if w else ''))
    tree['line'] = ' › '.join(short)
    data['kinds'] = {'location': list(schema.PACK_LOCATION.items()), 'target': list(schema.PACK_TARGET.items()),
                     'objects': list(schema.PACK_OBJECT_TYPES.items())}


_edids = {}         # (the load order's editor IDs, lowercased, gathered once a load: {id(GD): set})


def _edid_taken(edid, but=None):
    low = edid.lower()
    if id(GD) not in _edids:
        _edids.clear()
        _edids[id(GD)] = {GD.edid(f).lower() for f in GD.forms}
    if low in _edids[id(GD)]:
        return True
    return any(k != '%' + str(but) and (e.get('EDID') or '').lower() == low for k, e in ED.records.items() if '_from' in e)


def record_new(body):
    """A new record, a copy of {from: key} (a record of the load order or another new one): one Undo. Its editor
    ID is the source's with 'Copy' after it (a number when that's taken); it has a form ID of its own at Save."""
    frm = body['from']
    if frm.startswith('+R'):
        e = dict(_new_rec(frm))
    else:
        fid = GD.from_key(frm)
        rec = GD.forms[fid][1]
        if not schema.editable(rec.tag):
            raise ValueError('%s records can\'t be made here yet.' % rec.tag)
        e = dict(ED.records.get('%' + frm, {}), _from=frm, _type=rec.tag, EDID=GD.edid(fid))
    if body.get('topic'):                   # (a response put under another topic: a key, or a new topic's '+R…')
        e['_topic'] = body['topic']
    if e['_type'] == 'INFO' and not e.get('EDID'):
        e['EDID'] = ''                      # (responses go without an editor ID, as the game's mostly do)
        label = 'New line'
    else:
        base = re.sub(r'(Copy\d*)+$', '', e.get('EDID') or e['_type']) + 'Copy'
        edid, n = base, 1
        while _edid_taken(edid):
            n += 1
            edid = '%s%d' % (base, n)
        e['EDID'] = edid
        label = 'New %s' % edid
    for k, v in (body.get('set') or {}).items():        # (changes made with it, in the same Undo)
        e[k] = v
    if (body.get('set') or {}).get('EDID'):
        label = 'New %s' % e['EDID']
    key = ED.new_record_key()
    ED.apply(label, {'%' + key: e})
    return {'edits': ED.summary(), 'key': key}


def record_delete(body):
    """A new record taken away (one Undo), unless something in these edits points at it."""
    key = body['key']
    e = _new_rec(key)
    users = [_rec_name(_rfid(k[1:])) for k, v in ED.records.items() if k != '%' + key and key in _keys_in(v)]
    placed = sum(1 for v in list(ED.new.values()) + list(ED.refs.values()) if v.get('base') == key)
    if placed:
        users.append('%d placed in the world' % placed)
    if users:
        raise ValueError('%s is still used by %s: take it out there first.' % (
            e['EDID'], ', '.join(users[:3]) + (' and others' if len(users) > 3 else '')))
    ED.apply('Delete %s' % e['EDID'], {'%' + key: None})
    return {'edits': ED.summary()}


def record_edit(body):
    """A record's plain fields changed ({key, set: {path: value}}): one Undo. Checked by laying them over the
    record first, so a value the field can't hold is refused here, not at Save."""
    key = body['key']
    new = key.startswith('+R')
    fid = GD.from_key(_new_rec(key)['_from']) if new else GD.from_key(key)
    rec = GD.forms[fid][1]
    if not schema.editable(rec.tag):
        raise ValueError('%s records can\'t be changed here yet.' % rec.tag)
    for k in _keys_in(body['set']):
        if k.startswith('+R'):
            ok = '%' + k in ED.records
        else:
            # (a record, a placed reference (conditions run on them), or one the engine makes, under 0x800: PlayerRef)
            try:
                f = GD.from_key(k)
            except ValueError:
                f = None
            ok = f is not None and (f in GD.forms or f in GD.ref_cell or (f & 0xFFFFFF) < 0x800)
        if not ok:
            raise ValueError('%s isn\'t loaded.' % k)
    if 'EDID' in body['set']:
        edid = str(body['set']['EDID']).strip()
        if not new:
            raise ValueError('A record of the load order keeps its editor ID: make a copy (New from this) instead.')
        if not re.fullmatch(r'[A-Za-z0-9_]{1,200}', edid):
            raise ValueError('An editor ID is letters, digits and _ only.')
        if _edid_taken(edid, but=key):
            raise ValueError('%s is taken: editor IDs are one a record.' % edid)
        body['set']['EDID'] = edid
    if rec.tag == 'SCEN':
        _scene_follow(key, body['set'])             # (phase fragments follow the phases)
    now = dict(ED.records.get('%' + key, {}))
    now.update(body['set'])
    schema.apply(rec.tag, _global_fields(fid), now, lambda k: _rfid(k) if k else 0, lambda t: t.encode('utf-8') + b'\0')
    label = body.get('label') or 'Change %s' % (now.get('EDID') if new else GD.edid(fid) or key)
    ED.apply(label, {'%' + key: now})
    return {'edits': ED.summary(), 'plain': record_plain(key)}


def record_revert(body):
    """A record's changes taken away (back to the load order's own): one Undo."""
    key = body['key']
    if key.startswith('+R'):
        raise ValueError('A new record has no game\'s own to go back to: delete it instead.')
    ED.apply('Revert %s' % (GD.edid(GD.from_key(key)) or key), {'%' + key: None})
    return {'edits': ED.summary(), 'plain': record_plain(GD.from_key(key))}


_RECORD_KEY = re.compile(r'^(\+R[0-9A-F]{6}|[^:/\\]+\.es[mpl]:[0-9A-F]{6})$', re.I)    # (a record key, not text)


def _keys_in(v):
    """The record keys inside a changed value (a form field, a keyword list, a list's item column)."""
    if isinstance(v, str):
        return [v] if _RECORD_KEY.match(v) else []
    if isinstance(v, list):
        return [k for x in v for k in _keys_in(x)]
    if isinstance(v, dict):
        return [k for x in v.values() for k in _keys_in(x)]
    return []


def mesh(path, gd=None):
    """A mesh's shapes for the view (kept once read). gd: the GameData read from when asked without the lock
    (/api/mesh); what an older load read isn't kept once another load has taken its place."""
    gd = gd or GD
    got = _meshes.get(path)
    if got is None:
        try:
            got = {'shapes': nif.mesh_from_nif(madeforms.staged(path) or gd.read_file(path))}
        except FileNotFoundError:
            got = {'shapes': [], 'error': 'not found'}
        except Exception as e:
            got = {'shapes': [], 'error': str(e)}
        if gd is GD:
            _meshes[path] = got
    return got


def actor_now(got):
    """/api/actor's answer: what actors.parts found, with the hair colour as the character's unsaved HCLF has it
    (the head mesh itself is the game's until Save makes it again) and 'looks' as a key."""
    got = dict(got)
    lk = got.get('looks')
    if isinstance(lk, int):
        key = GD.key(lk)
        ch = ED.records.get('%' + key) or {}
        if 'HCLF' in ch or 'RNAM' in ch:
            try:
                got['hair'] = actors.hair_color(GD, lk, _rfid(ch['HCLF']) if ch.get('HCLF') else (0 if 'HCLF' in ch else None))
            except (KeyError, ValueError):
                pass
        got['looks'] = key
    return got


_asset_lock = threading.Lock()


def asset_answer(route, path, gd):
    """/api/mesh or /api/file read from gd without the editing lock (a Place, an Undo, the cell asked again go on
    meanwhile), but one at a time among themselves: several threads reading meshes at once fought over Python's own
    lock and drew Castle Volkihar's hall in 25 s instead of 13. (body, content type); FileNotFoundError."""
    with _asset_lock:
        if route == '/api/mesh':
            return mesh(path, gd), 'application/json'
        path = bsa.norm(path)
        if path.endswith('.dds') and not path.startswith('textures\\'):
            path = 'textures\\' + path         # (some meshes name their textures without the folder)
        return (texture_file(path, gd) if path.endswith('.dds') else gd.read_file(path)), 'application/octet-stream'


def texture_file(path, gd=None):
    """A texture as the page's DDS loader can read it: DXT1/3/5 as they are; BC7, BC4, BC5 and the rest decoded
    and sent as a plain 32-bit DDS (at most 512 across: the view needs no more)."""
    data = (gd or GD).read_file(path)
    info = dds.info(data)
    if info and info['format'] in ('DXT1', 'DXT3', 'DXT5') and data[84:88] != b'DX10':
        return data
    got = dds.decode(data, 512)
    if not got:
        raise FileNotFoundError(path)
    w, h, px = got
    return dds.encode(w, h, px)


# ---------- HTTP ----------

GONE = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)    # (the page dropped a request)


patchserve.bind(sys.modules[__name__])     # (after changes_list / changes_drop, which it adds to)
merchants.bind(sys.modules[__name__])      # (after _rfid / _rkey / _rec_name, which it adds to)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def send(self, body, ctype='application/json', code=200, cache=False, headers=None):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'max-age=600' if cache else 'no-store')   # (a load order changes: not a day)
        self.end_headers()
        try:
            self.wfile.write(body)
        except GONE:
            pass                # (the page moved on and dropped the request: nothing to tell it)

    def file(self, path):
        types = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css',
                 '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
                 '.md': 'text/markdown; charset=utf-8'}
        with open(path, 'rb') as f:
            self.send(f.read(), types.get(os.path.splitext(path)[1], 'application/octet-stream'))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/mcp':                       # (coding agents: mcpserver.py, off until Edit > Coding agents)
            return mcpserver.http(self, sys.modules[__name__], 'GET')
        try:
            if u.path == '/api/mcp':
                return self.send(mcpserver.status(self.server.server_address[1]))
            if u.path == '/api/agents':             # (what agents did since n: the window follows, web/agents.js)
                return self.send(mcpserver.activity(int(q.get('since') or 0)))
            if u.path in ('/', '/index.html'):
                return self.file(os.path.join(WEB, 'index.html'))
            if u.path.startswith('/web/'):
                p = os.path.normpath(os.path.join(WEB, u.path[5:]))
                if not p.startswith(WEB) or not os.path.isfile(p):
                    return self.send({'error': 'not found'}, code=404)
                return self.file(p)
            if u.path == '/api/state':
                return self.send(state())
            if u.path == '/api/lod/progress':       # (World > Generate LOD: how far it is; lodserve.py)
                return self.send(lodserve.PROGRESS)
            if u.path == '/api/saves':
                return self.send(playtest.saves())
            if u.path == '/api/data':
                return self.send({'files': data_files(gamedata.find_data_dir()), 'plugins_txt': plugins_txt_path(),
                                  'source': source_summary()})
            if u.path == '/api/loadorder' and source_choice() and 'folders' in source_choice():
                # (extra folders: still the game's plugins.txt, with the folders' plugins in it too)
                lo = LOADOUT if LOADOUT and LOADOUT.kind == 'folders' else current_loadout()
                return self.send(loadorder.read(gamedata.find_data_dir(), ACTIVE, lo))
            if u.path == '/api/loadorder' and source_choice():
                # (through MO2 the load order is the profile's, kept by MO2: changed there, not in the game's plugins.txt)
                return self.send({'mo2': (LOADOUT or current_loadout()).title if (LOADOUT or current_loadout()) else 'MO2'})
            if u.path == '/api/loadorder':          # (the game's plugins.txt: loadorder.py; no loaded game needed)
                return self.send(loadorder.read(gamedata.find_data_dir(), ACTIVE))
            # scripts (scripts.py): files in Data, not the loaded game; no lock, so a compile doesn't hold up the page
            if u.path == '/api/scripts':
                return self.send(dict(scripts.listing(q.get('q', '')), status=scripts.status()))
            if u.path == '/api/script/props':
                return self.send({'props': scripts.properties(q['name'])})
            if u.path == '/api/script':
                try:
                    return self.send(scripts.read(q['name']))
                except scripts.ScriptError as e:
                    return self.send({'error': str(e)}, code=400)
            # Update an old mod (updatemod.py): no loaded game needed, nothing locked
            if u.path == '/api/oldmod':
                return self.send(oldmod_status())
            if u.path == '/api/oldmod/found':
                return self.send(oldmod_found())
            if u.path == '/api/oldmod/look':
                try:
                    return self.send(updatemod.look(q.get('path', '')))
                except (updatemod.UpdateError, OSError) as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/changes' and 'since' in q:      # (the launcher's "anything unsaved?": answered at once,
                return self.send({'unsaved': bool(ED)})           # loaded or not, whatever holds the lock)
            if GD is None:
                return self.send({'error': 'Still loading the game.'}, code=503)
            # (meshes and textures are read without the editing lock: they only read the game's archives and loose
            # files, and a cell's hundreds of them once made a Place, an Undo or the cell asked again wait behind the
            # whole cell: 13 s in Dragonsreach. Read from the GameData of the moment; a load in between = ask again)
            if u.path in ('/api/mesh', '/api/file'):
                gd = GD
                try:
                    got, kind = asset_answer(u.path, q['path'], gd)
                except FileNotFoundError:
                    return self.send({'error': 'not found'}, code=404)
                if GD is not gd:
                    return self.send({'error': 'Still loading the game.'}, code=503)
                return self.send(got, kind, cache=True)
            if u.path == '/api/plugin/contents':     # (reads the saved file only: a big plugin takes seconds, so not
                gd = GD                               # under the editing lock; a load in between = ask again)
                got = plugin_contents()
                if GD is not gd:
                    return self.send({'error': 'Still loading the game.'}, code=503)
                return self.send(got)
            if u.path == '/api/checkmod/warm':      # (the load order's editor IDs gathered ahead, in the background)
                return self.send(checkmod.warm())
            with _lock:
                if u.path in views.GET:
                    return self.send(views.GET[u.path](q))
                if u.path in merchants.GET:
                    return self.send(merchants.GET[u.path](q))
                if u.path in gameplay.GET:
                    return self.send(gameplay.GET[u.path](q))
                if u.path in patchserve.GET:
                    return self.send(patchserve.GET[u.path](q))
                if u.path in checkmod.GET:
                    return self.send(checkmod.GET[u.path](q))
                if u.path in faceserve.GET:
                    try:
                        return self.send(faceserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in landserve.GET:
                    try:
                        return self.send(landserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/worlds':
                    return self.send(worlds())
                if u.path == '/api/cells':
                    return self.send(cells(q.get('world')))
                if u.path == '/api/cell':
                    return self.send(cell(q['id']))
                if u.path == '/api/objects':
                    return self.send(object_tree())
                if u.path == '/api/vmad':
                    return self.send(vmad_get(q['key']))
                if u.path == '/api/refprops':
                    return self.send(ref_props(q['key']))
                if u.path == '/api/storymanager':
                    return self.send(story_tree())
                if u.path == '/api/esl':
                    try:
                        return self.send(esl_info())
                    except esl.CantCompact as e:
                        return self.send({'error': str(e)})
                if u.path == '/api/storymanager/quests':
                    return self.send({'quests': story_quests()})
                if u.path == '/api/quest/map':
                    return self.send(quest_map(q['key']))
                if u.path == '/api/scene':
                    return self.send(scene_outline(q['key']))
                if u.path == '/api/release':
                    if not ACTIVE:
                        return self.send({'error': 'Save your work into a plugin first (File > Save).'}, code=400)
                    info = release.summary(os.path.dirname(plugin_path(ACTIVE) or os.path.join(GD.data_dir, ACTIVE)), ACTIVE)
                    info['header'] = ED.meta.get('$header')
                    info['fuz'] = bool(voice.xwma_tool(os.path.dirname(GD.data_dir)))
                    info['voices'] = any(a.lower().startswith('sound/voice/') for _s, a in release.files(
                        os.path.dirname(plugin_path(ACTIVE) or os.path.join(GD.data_dir, ACTIVE)), ACTIVE, ()))
                    return self.send(info)
                if u.path == '/api/strings':
                    return self.send(strings_info())
                if u.path == '/api/health':
                    return self.send({'findings': health.check(GD)})
                if u.path == '/api/clean':
                    try:
                        return self.send(clean_preview(q))
                    except clean.CantClean as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/changes':
                    return self.send(changes_list())
                if u.path == '/api/usage':          # (Use info: useinfo.py over usage.py's index)
                    return self.send(useinfo.usage_info(sys.modules[__name__], q['key']) if q.get('key') else {'status': usage.status(GD)})
                if u.path == '/api/record/versions':
                    return self.send(record_versions(q['key']))
                if u.path == '/api/navmesh':
                    return self.send(navmesh_view(q['cell']))
                if u.path == '/api/doors/suggest':
                    return self.send(door_suggest(q.get('cell', '')))
                if u.path == '/api/topic':
                    return self.send(topic_view(q['key']))
                if u.path == '/api/dialogue':
                    return self.send(npc_dialogue(q['key']))
                if u.path == '/api/info/fragments':
                    return self.send(info_fragments(q['key']))
                if u.path == '/api/quest/fragments':
                    return self.send(quest_fragments(q['key']))
                if u.path == '/api/perk/fragments':
                    return self.send(perk_fragments(q['key']))
                if u.path == '/api/package/fragments':
                    return self.send(package_fragments(q['key']))
                if u.path == '/api/scene/fragments':
                    return self.send(scene_fragments(q['key']))
                if u.path == '/api/conditions':
                    return self.send(conditions())
                if u.path == '/api/sound':
                    b = sound_hear(q.get('key', ''))
                    if not b:
                        return self.send({'error': 'Nothing to hear for that record here.'}, code=404)
                    return self.send(b, 'audio/wav')
                if u.path == '/api/voice':
                    # (game=1: the game's own line from its archives; vt: one voice type)
                    try:
                        v = voice_file(q.get('info', ''), q.get('n'), q.get('vt') or None, q.get('game') == '1')
                    except voice.VoiceError as e:
                        return self.send({'error': str(e)}, code=400)
                    if not v:
                        return self.send({'error': 'No voice for that line yet.'}, code=404)
                    return self.send(v, 'audio/wav')
                if u.path == '/api/gmst':
                    return self.send(game_settings())
                if u.path == '/api/relationships':
                    return self.send(relationships(q['npc']))
                if u.path == '/api/companion':
                    return self.send(companion_get(q['npc']))
                if u.path == '/api/home':
                    return self.send(home_info(q['cell']))
                if u.path == '/api/perk/trees':
                    return self.send(skill_trees_of(q['key']))
                if u.path == '/api/perk/entrypoints':
                    return self.send({'points': perk_entry_points(), 'functions': schema.PERK_FUNCTIONS})
                if u.path == '/api/race/headparts':
                    return self.send(race_head_parts(q['race'], q.get('female') == '1', [k for k in q.get('have', '').split(',') if k]))
                if u.path == '/api/animations':
                    return self.send(animations(q['key']))
                if u.path == '/api/survey':
                    return self.send(survey_status())
                if u.path == '/api/dungeon':
                    return self.send(dungeon_status())
                if u.path == '/api/dungeon/plan':
                    return self.send(dungeon_job())
                if u.path == '/api/wip':
                    return self.send(wip_list())
                if u.path == '/api/furnish/kinds':
                    at = [float(v) for v in q['at'].split(',')] if q.get('at') else None
                    return self.send(furnish_kinds(q.get('cell', ''), at))
                if u.path == '/api/file/recent':
                    return self.send(file_recent())
                if u.path == '/api/file/versions':
                    return self.send(file_versions())
                if u.path == '/api/find':
                    return self.send(find_records(q.get('q', ''), [t for t in q.get('types', '').split(',') if t] or None,
                                                  int(q.get('limit') or 60)))
                if u.path == '/api/records':
                    return self.send(records(q['type'], q.get('q', '')))
                if u.path == '/api/record':
                    return self.send(record(q['key']))
                if u.path == '/api/cell/props':
                    return self.send(cell_props(q['id']))
                if u.path == '/api/cellinfo':
                    return self.send(place_info(q['id']))
                if u.path == '/api/landtex':
                    return self.send(land_textures())
                if u.path == '/api/styles':
                    return self.send(styles())
                if u.path == '/api/outside':
                    xys = [tuple(int(n) for n in s.split(',')) for s in q['xy'].split(';') if s]
                    return self.send(world_cells(q['world'], xys[:16]))
                if u.path == '/api/gamesettings':
                    return self.send(gamesettings.read())
                if u.path == '/api/heightmap':
                    data, name = heightmap_export(q['world'], int(q['x0']), int(q['y0']), int(q.get('n', 9)))
                    return self.send(data, 'image/png', headers={'Content-Disposition': 'attachment; filename="%s"' % name})
                if u.path == '/api/world':
                    return self.send(own_world_info(q['id']) if q['id'].startswith('+C') else outside.world(GD, q['id']))
                if u.path == '/api/worldmap' and q['id'].startswith('+C'):
                    return self.send(own_world_png(q['id']), 'image/png')
                if u.path == '/api/worldmap':
                    stamp = '|'.join(GD.names)
                    return self.send(outside.map_png(GD, q['id'], stamp), 'image/png', cache=True)
                if u.path == '/api/card':
                    return self.send(card(q['key']))
                if u.path == '/api/prefab/picture':
                    try:
                        return self.send(prefabs.picture(q.get('file', '')), 'image/png')
                    except OSError:
                        return self.send({'error': 'no picture'}, code=404)
                got = prefabs.get(sys.modules[__name__], u.path, q)
                if got is not None:
                    return self.send(got)
                got = takeapart.get(sys.modules[__name__], u.path, q)
                if got is not None:
                    return self.send(got)
                if u.path == '/api/actor':
                    if q['key'] not in _actors:
                        try:
                            _actors[q['key']] = actors.parts(GD, GD.from_key(q['key']))
                        except Exception as e:
                            _actors[q['key']] = {'parts': [], 'scale': 1.0, 'error': str(e)}
                    return self.send(actor_now(_actors[q['key']]))
            return self.send({'error': 'unknown ' + u.path}, code=404)
        except GONE:
            return              # (the page dropped the request: no answer, nothing to log)
        except Exception as e:
            traceback.print_exc()
            code, msg = _error_answer(e)
            return self.send({'error': msg}, code=code)

    def do_DELETE(self):
        if urllib.parse.urlparse(self.path).path == '/mcp':
            return mcpserver.http(self, sys.modules[__name__], 'DELETE')
        self.send({'error': 'not found'}, code=404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == '/mcp':
            return mcpserver.http(self, sys.modules[__name__], 'POST')
        try:
            n = int(self.headers.get('Content-Length') or 0)
            body = json.loads(self.rfile.read(n) or b'{}')
        except (ValueError, OSError):
            return self.send({'error': "That request couldn't be read."}, code=400)
        try:
            if prefabs.WS and u.path in prefabs.BLOCKED:
                return self.send({'error': 'The prefab "%s" is open: close it first (Close on its bar).' % prefabs.WS['name']}, code=400)
            # ---- coding agents' switch, key and Claude Code (Edit > Coding agents); refused from other web pages ----
            if u.path in ('/api/mcp', '/api/mcp/newkey', '/api/mcp/claude'):
                origin = self.headers.get('Origin')
                if origin and not re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', origin):
                    return self.send({'error': 'Refused.'}, code=403)
                port = self.server.server_address[1]
                if u.path == '/api/mcp':
                    mcpserver.turn(bool(body.get('on')))
                elif u.path == '/api/mcp/newkey':
                    mcpserver.new_key()
                else:
                    try:
                        mcpserver.connect_claude_code(mcpserver.address(port))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                return self.send(mcpserver.status(port))
            if u.path in ('/api/oldmod/start', '/api/oldmod/stop', '/api/oldmod/show'):     # (no game needed)
                try:
                    if u.path == '/api/oldmod/start':
                        return self.send(oldmod_start(body))
                    if u.path == '/api/oldmod/stop':
                        return self.send(oldmod_stop())
                    return self.send(oldmod_show(body))
                except (ValueError, OSError) as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/clienterror':         # (the page's own errors, into the log: web/ui.js)
                print('[page] %s' % str(body.get('text', ''))[:2000], flush=True)
                return self.send({'ok': True})
            # ---- the launcher's (packaging/launcher.cs) and the first start's ----
            if u.path == '/api/quit' and '1' in (self.headers.get('X-Skyforge-Quit'), self.headers.get('X-Workshop-Quit')):
                # (the launcher's Quit: unsaved edits stay in the recovery copy, unless "Don't save" threw them away.
                # The launcher sends X-Skyforge-*; this read only X-Workshop-* (MWWS's name) until 29 Nov 2026, so
                # every Quit ended in the launcher killing the server after 12 s.)
                discard = '1' in (self.headers.get('X-Skyforge-Discard'), self.headers.get('X-Workshop-Discard'))
                self.send({'ok': True})

                def bye():
                    # (an edit or a Save under way finishes first: the lock is theirs until then)
                    with _lock:
                        try:
                            drop_recovery() if discard else keep_recovery()
                        except Exception:
                            traceback.print_exc()
                        _running_gone()
                        sys.stdout.flush()
                        os._exit(0)
                threading.Thread(target=bye, daemon=True).start()
                return
            if u.path == '/api/gamefolder':
                # (no Skyrim found by itself: the folder the user names, remembered, then the game loads)
                d = gamedata.remember_data_dir(body.get('path') or '')
                if not d:
                    return self.send({'error': 'Skyrim Special Edition isn\'t in that folder (no Data\\Skyrim.esm there).'}, code=400)
                if GD is None and not STATE['loading']:
                    playtest.restore_if_left()
                    STATE['loading'] = True
                    threading.Thread(target=load, args=_last(), daemon=True).start()
                return self.send({'data': d})
            if u.path == '/api/release/pack':
                if not ACTIVE or GD is None:
                    return self.send({'error': 'Save your work into a plugin first (File > Save).'}, code=400)
                if ED:
                    return self.send({'error': 'There are unsaved changes: Save first, so the pack has them.'}, code=400)
                where = os.path.dirname(plugin_path(ACTIVE) or os.path.join(GD.data_dir, ACTIVE))   # (its mod folder, through MO2)
                more = LOADOUT.extra_script_dirs() if LOADOUT else []      # (scripts made before it had a name)
                return self.send(release.pack(where, ACTIVE, str(body.get('version') or '1.0'),
                                              archive=body.get('archive', True) is not False,
                                              voices='fuz' if body.get('voices') == 'fuz' else 'wav',
                                              game_dir=os.path.dirname(GD.data_dir), script_dirs=more))
            if u.path == '/api/folders/check':
                # (File > Data > Data folders: may this folder be added? {path, others}; only folders typed there are read)
                others = [x for x in body.get('others') or [] if isinstance(x, str)]
                return self.send(datafolders.check(body.get('path') or '', gamedata.find_data_dir(), others))
            if u.path == '/api/folders/pick':
                # (Data folders › Append… or Insert above…: the system's own folder dialog, then the same check; {none: true} when there's no
                # dialog to show here, so the path is typed instead)
                start = body.get('start') if isinstance(body.get('start'), str) and os.path.isdir(body.get('start')) else ''
                got = hostos.pick_folder('Add a data folder', start)
                if got is None:
                    return self.send({'none': True})
                if not got:
                    return self.send({'cancelled': True})
                others = [x for x in body.get('others') or [] if isinstance(x, str)]
                return self.send(datafolders.check(got, gamedata.find_data_dir(), others))
            if u.path == '/api/source':
                # (File > Data's "Load from": {'mo2': {folder, profile}}, {'mo2': null} for Skyrim's Data folder, or
                # {'folders': {list, write}} for Data with extra folders over it)
                try:
                    set_source(body.get('mo2'), body.get('folders') if isinstance(body.get('folders'), dict) else None)
                except (OSError, ValueError) as e:
                    return self.send({'error': str(e)}, code=400)
                lo = current_loadout()          # (the new choice, read once now: not what's loaded)
                return self.send({'files': data_files(gamedata.find_data_dir(), lo), 'source': source_summary(lo)})
            if u.path in ('/api/loadorder', '/api/loadorder/putback'):
                if source_choice() and 'folders' not in source_choice():     # (extra folders: the game's plugins.txt)
                    return self.send({'error': 'You\'re working through Mod Organizer 2, which keeps the load order: '
                                      'change it there.'}, code=400)
                try:
                    if u.path == '/api/loadorder/putback':
                        return self.send(loadorder.put_back())
                    return self.send(loadorder.write(body.get('plugins', []), gamedata.find_data_dir()))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path in ('/api/script/save', '/api/script/compile', '/api/scripts/unpack'):
                try:
                    return self.send(script_post(u.path, body))
                except scripts.ScriptError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/load':
                if STATE['loading']:
                    return self.send({'error': 'Already loading.'}, code=409)
                if ED and not body.get('discard'):
                    return self.send({'error': 'unsaved', 'edits': ED.summary()}, code=409)
                if 'source' in body and not mo2.under_mo2():
                    # (unsaved work or work in progress reopened where it was made: Data, an MO2 profile or extra
                    # folders, as File > Data's "Load from" would set it)
                    src = body['source']
                    try:
                        if isinstance(src, dict) and 'folders' in src:
                            set_source(None, {'list': src.get('folders') or [], 'write': src.get('write')})
                        else:
                            set_source(src if isinstance(src, dict) and src.get('folder') and src.get('profile') else None)
                    except (OSError, ValueError) as e:
                        return self.send({'error': 'It was made through %s, which can\'t be opened now: %s'
                                          % (_source_words(src), e)}, code=400)
                if body.get('discard'):
                    drop_recovery()
                # (File > Data's New Plugin: the ticked files load with a new blank plugin as the active file; any
                # other choice there forgets a pending new one)
                new = None
                if body.get('new_name'):
                    try:
                        new = _check_new_name(body['new_name'], gamedata.find_data_dir())
                    except espwrite.CantSave as e:
                        return self.send({'error': str(e)}, code=400)
                    if new.lower() in (n.lower() for n in gamedata.official_plugins(gamedata.find_data_dir())):
                        return self.send({'error': '%s is one of the game\'s own files.' % new}, code=400)
                globals()['NEW_NAME'] = new
                globals()['NEW_LIGHT'] = bool(new) and (bool(body.get('new_light')) or new.lower().endswith('.esl'))
                STATE['loading'] = True
                threading.Thread(target=load, args=(body.get('plugins', []), body.get('active')), daemon=True).start()
                return self.send(state())
            if GD is None or STATE['loading']:
                return self.send({'error': 'Still loading the game.'}, code=503)
            if u.path in landserve.FREE:            # (land generation: worked out outside the lock, laid on inside it)
                try:
                    return self.send(landserve.FREE[u.path](body))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/lod/generate':       # (World > Generate LOD: outside the lock, it takes a while)
                try:
                    got = lodserve.run(sys.modules[__name__], body)
                except (ValueError, OSError) as e:
                    return self.send({'error': str(e)}, code=400)
                return self.send(got, code=400 if got.get('error') else 200)
            with _lock:
                changing = {'/api/edit': edit, '/api/place': place, '/api/revert': revert, '/api/recover': recover,
                            '/api/recovery/take': recovery_take, '/api/wip/open': wip_open,
                            '/api/place/new': new_place, '/api/world/new': new_world, '/api/land': land_edit, '/api/record/edit': record_edit, '/api/record/revert': record_revert, '/api/record/new': record_new, '/api/record/delete': record_delete, '/api/vmad': vmad_set, '/api/script/autofill': script_autofill,'/api/quest/fragment': quest_fragment_set, '/api/info/fragment': info_fragment_set, '/api/perk/fragment': perk_fragment_set, '/api/package/fragment': package_fragment_set, '/api/scene/fragment': scene_fragment_set, '/api/refprops': ref_props_set, '/api/dialogue/add': dialogue_add, '/api/plugin/details': plugin_details, '/api/changes/drop': changes_drop, '/api/dialogue/greeting': dialogue_greeting, '/api/dialogue/line': dialogue_line, '/api/heightmap/import': heightmap_import, '/api/place/rename': rename_place, '/api/place/delete': delete_place,
                            '/api/doors/link': link_doors, '/api/doors/unlink': unlink_door,
                            '/api/doors/pair': door_pair, '/api/voice': voice_set, '/api/sound/import': sound_import,
                            '/api/cell/props': cell_props_set, '/api/room': room_set,
                            '/api/replace': lambda b: useinfo.replace_apply(sys.modules[__name__], b),
                            '/api/replace/text': lambda b: useinfo.text_apply(sys.modules[__name__], b),
                            '/api/relationship/add': relationship_add, '/api/companion': companion_set, '/api/home': home_make, '/api/relationship/remove': relationship_remove,
                            '/api/undo': lambda b: undo_redo('undo'), '/api/redo': lambda b: undo_redo('redo')}
                changing.update(views.POST)
                changing.update(merchants.POST)
                changing.update(patchserve.POST)
                if u.path in faceserve.POST:         # (the Face window: one Undo each)
                    try:
                        got = faceserve.POST[u.path](body)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    keep_recovery()
                    return self.send(got)
                if u.path in checkmod.POST:          # (reads only: nothing changes)
                    return self.send(checkmod.POST[u.path](body))
                if u.path in changing:
                    got = changing[u.path](body)
                    keep_recovery()
                    return self.send(got)
                if u.path in ('/api/replace/preview', '/api/replace/textpreview'):     # (Search and replace: nothing changes)
                    fn = useinfo.replace_preview if u.path == '/api/replace/preview' else useinfo.text_preview
                    return self.send(fn(sys.modules[__name__], body))
                got = prefabs.post(sys.modules[__name__], u.path, body)
                if got is not None:
                    keep_recovery()
                    return self.send(got, code=400 if got.get('error') and got['error'] != 'exists' else 200)
                got = takeapart.post(sys.modules[__name__], u.path, body)
                if got is not None:
                    keep_recovery()
                    return self.send(got)
                if u.path in ('/api/gamesettings', '/api/gamesettings/putback', '/api/gamesettings/open'):
                    try:
                        return self.send(gamesettings.post(u.path, body))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/play':
                    try:
                        return self.send(play(body))
                    except (playtest.CantPlay, espwrite.CantSave) as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/navmesh/edit':
                    try:
                        got = navmesh_edit(body)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    keep_recovery()
                    return self.send(got)
                if u.path == '/api/navmesh/generate':
                    try:
                        got = navmesh_generate(body)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    if not got.get('preview'):
                        keep_recovery()
                    return self.send(got)
                if u.path == '/api/newplugin':
                    try:
                        got = new_plugin(body)
                        return self.send(got, code=409 if got.get('error') == 'unsaved' else 200)
                    except espwrite.CantSave as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in ('/api/esl/compact', '/api/esl/light'):
                    try:
                        return self.send((esl_compact if u.path.endswith('compact') else esl_light)(body))
                    except esl.CantCompact as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/clean':
                    try:
                        return self.send(clean_fix(body))
                    except clean.CantClean as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/survey':
                    return self.send(survey_start())
                if u.path == '/api/furnish':
                    try:
                        with _lock:
                            got = furnish_room(body)
                        keep_recovery()
                        return self.send(got)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon/learn':
                    with _lock:
                        return self.send(dungeon_learn())
                if u.path in ('/api/wip/save', '/api/wip/drop'):
                    try:
                        with _lock:
                            return self.send(wip_save(body) if u.path.endswith('save') else wip_drop(body))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon/plan':
                    try:
                        with _lock:
                            return self.send(dungeon_plan(body))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon':
                    try:
                        with _lock:
                            got = dungeon_make(body)
                        keep_recovery()
                        return self.send(got)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in ('/api/file/restore', '/api/file/show'):
                    try:
                        return self.send(file_restore(body) if u.path.endswith('restore') else file_show())
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path.startswith('/api/strings/'):
                    try:
                        got = strings_post(u.path.rsplit('/', 1)[1], body)
                        return self.send(got, code=409 if got.get('error') == 'unsaved' else 200)
                    except espwrite.CantSave as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/save':
                    try:
                        return self.send(save(body))
                    except espwrite.CantSave as e:
                        return self.send({'error': str(e)}, code=400)
            return self.send({'error': 'unknown ' + u.path}, code=404)
        except GONE:
            return              # (the page dropped the request: no answer, nothing to log)
        except Exception as e:
            traceback.print_exc()
            code, msg = _error_answer(e)
            return self.send({'error': msg}, code=code)


RUNNING = os.path.join(home.HOME, 'skyforge_running.json')


def _error_answer(e):
    """(code, a sentence) for an error a request ran into: while the game (re)loads, 503 'still loading' (the page
    asks again); otherwise what went wrong in words, with its kind, rather than a bare 'key'."""
    text = str(e)
    if STATE.get('loading') or 'closed file' in text or 'mmap closed' in text:
        return 503, 'Still loading the game: try again in a moment.'
    if isinstance(e, KeyError):
        return 500, 'Not found: %s' % (e.args[0] if e.args else '?')
    if isinstance(e, PermissionError):
        where = getattr(e, 'filename', None) or ''
        return 500, ('Windows wouldn\'t let Skyforge write %s. Something may be holding it (the game, xEdit, a mod '
                     'manager), it may be read-only, or Windows Security\'s "Controlled folder access" may be blocking '
                     'it (Windows Security > Virus & threat protection > Ransomware protection: allow Skyforge\'s '
                     'python.exe).' % (('"%s"' % where) if where else 'a file'))
    if isinstance(e, ValueError) and not isinstance(e, UnicodeError) and text:
        return 500, text                    # (Skyforge's own refusals are sentences already)
    return 500, ('%s: %s' % (type(e).__name__, text)) if text else type(e).__name__


class Server(ThreadingHTTPServer):
    # (on Windows SO_REUSEADDR lets a second program bind a port that's already taken, and requests then go to either:
    # a development copy sat on an installed one's 8781, 28 Nov 2026. Without it the bind fails and the next port is
    # tried. Elsewhere it only allows a quick restart, as it should.)
    allow_reuse_address = os.name != 'nt'
    # (the page asks for some 60 scripts at once; with Python's 5 waiting connections, while the game loads in the
    # background and new ones are taken slowly, Windows refused the rest: a page whose ui.js never came showed its
    # ${icon} marks and nothing worked (a tester, 29 Nov 2026, every start with a big load order))
    request_queue_size = 256
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], GONE):
            return              # (a dropped request: not a fault worth a traceback in the log)
        super().handle_error(request, client_address)


def _running_other():
    """Does the running file name another Skyforge that still answers?"""
    try:
        with open(RUNNING, encoding='utf-8') as f:
            got = json.load(f)
        if got.get('pid') == os.getpid() or not got.get('url'):
            return False
        import urllib.request as _u
        _u.urlopen(got['url'].rstrip('/') + '/api/changes?since=0', timeout=1.5).read()
        return True
    except Exception:
        return False


def _running_gone():
    """The running file goes when this server stops, only if it's this one's (another started from the same folder
    may have written its own since)."""
    try:
        with open(RUNNING, encoding='utf-8') as f:
            if json.load(f).get('pid') != os.getpid():
                return
        os.remove(RUNNING)
    except (OSError, ValueError):
        pass


def main():
    port = PORT
    if '--port' in sys.argv:
        port = int(sys.argv[sys.argv.index('--port') + 1])
    if gamedata.find_data_dir():
        playtest.restore_if_left()      # (a Play here left unfinished last time: Skyrim.ini and plugins.txt put back)
        STATE['loading'] = True
        threading.Thread(target=load, args=_last(), daemon=True).start()     # what was loaded last time (first: the game and DLC)
    else:
        # (the page asks where the game is: /api/state 'no_game', answered through /api/gamefolder)
        print('Skyrim Special Edition not found by itself: the page asks where it is.', flush=True)
    # (the port asked for, else the next free one: another program, or a second Skyforge, may hold it; the launcher
    # learns which from the running file)
    for tries in range(20):
        try:
            srv = Server(('127.0.0.1', port), Handler)
            break
        except OSError:
            if '--port' in sys.argv or tries == 19:
                raise
            port += 1
    url = 'http://127.0.0.1:%d/' % port
    print('Skyforge %s at %s' % (VERSION, url), flush=True)
    # (the launcher finds a running Skyforge, and its address, through this file; gone again when it stops. A second
    # Skyforge started on the same folder leaves a live first one's file alone: taking it, then removing it at its
    # own end, left the launcher unable to find the first)
    if not _running_other():
        try:
            home.write_json(RUNNING, {'url': url, 'pid': os.getpid(), 'port': port, 'version': VERSION}, None)
            import atexit
            atexit.register(_running_gone)
        except OSError:
            pass
    if '--no-browser' not in sys.argv:
        open_window(url)
    srv.serve_forever()


def open_window(url):
    """Skyforge in a window of its own, as MWWS opens (Edge's app mode: no tabs or address bar, 1440 x 900), else
    in the browser."""
    if not hostos.windows():                # (Linux: a Chromium-family --app window, else xdg-open)
        hostos.open_window(url)
        return
    for base in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA')):
        edge = os.path.join(base or '', 'Microsoft', 'Edge', 'Application', 'msedge.exe')
        if base and os.path.isfile(edge):
            try:
                import subprocess
                subprocess.Popen([edge, '--app=' + url, '--window-size=1440,900'])
                return
            except OSError:
                break
    webbrowser.open(url)


if __name__ == '__main__':
    sys.exit(main())

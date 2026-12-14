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
import assets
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
import palettes         # (Object Palette: named lists to place from, Skyforge's own files)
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
import savedkeys
edits.START = savedkeys.start   # (stand-in keys never given out twice across Saves: savedkeys.py)
ED = edits.Edits()          # what's changed since the last Save
STATE = {'loading': False, 'error': '', 'progress': '', 'done': 0, 'total': 0, 'after': ''}
_lock = threading.RLock()
_meshes = {}
_collisions = {}          # (Havok collision by mesh path, for Run Havok Sim: viewserve.collision)
_actors = {}

ACTORS = {'NPC_'}                 # (never LVLN: the game's 10,504 placed characters all stand on an NPC_; a leveled list placed
                                  # itself crashed the game loading the cell, 11 Dec 2026: a character whose Template is the list is placed)

# The server in parts (bound modules: each reads the server's own names through `S`, as a bare name here did); their
# names are the server's too, for the page's routes below, the other modules and the tests.
import learnserve  # noqa: E402
learnserve.bind(sys.modules[__name__])
from learnserve import (  # noqa: E402,F401
    _SURVEY, _survey_skip, _survey_files, survey_status, survey_start, survey_data, _OLDMOD, _oldmod_files,
    _oldmod_out, oldmod_status, oldmod_start, oldmod_stop, oldmod_found, oldmod_show)
import furnishserve  # noqa: E402
furnishserve.bind(sys.modules[__name__])
from furnishserve import (  # noqa: E402,F401
    _FURN, _obnd, _cell_kind, _furnish_cell_owner, furnish_kinds, furnish_room)
import dungeonserve  # noqa: E402
dungeonserve.bind(sys.modules[__name__])
from dungeonserve import (  # noqa: E402,F401
    _DUN, _dun_files, _dun_data, dungeon_status, dungeon_learn, PROVERS, _dun_prover, DUN_OPTS, dungeon_plan,
    dungeon_job, dungeon_make, dungeon_room_at, _known_cell, _own_files, _own, _own_data, _own_kits,
    dungeon_style_check, dungeon_holes, dungeon_restyle, against_walls)
import fileserve  # noqa: E402
fileserve.bind(sys.modules[__name__])
from fileserve import (  # noqa: E402,F401
    file_recent, _BACKUP, file_versions, file_restore, file_show, backups_show, _clean_target, clean_choices, clean_preview,
    clean_fix, _cell_label, changes_list, changes_drop, _contents, _CONTENT_ROWS, _CELL_GROUPS, plugin_contents, plugin_cell,
    _new_changed, plugin_details, _esl_path, esl_info, _esl_reload, esl_compact, esl_light, plugin_take_out)
import viewserve  # noqa: E402
viewserve.bind(sys.modules[__name__])
from viewserve import (  # noqa: E402,F401
    is_marker, light_of, thing, _meshless_marker, new_thing, _base_fid, drawable, cell_things, cell_block, cell,
    mesh, collision, model_bytes, _edited_model, mesh_find, model_import, actor_now, _asset_lock, asset_answer, texture_file, sky_here, weather_uses, _sky_edits, view_refresh, grass_of, GEOMETRY, model_shapes, model_graph, ragdoll_of, skeleton_of, pose_of, starts_dead, ragdoll_def, ragdoll_set)
import placeserve  # noqa: E402
placeserve.bind(sys.modules[__name__])
from placeserve import (  # noqa: E402,F401
    _label, cell_props, cell_props_set, cells_region, world_props, world_props_set, _edid_ok, _prim_kind, room_set, STYLES, styles, edid_from, place_info, _ref_state,
    new_place, _base_of, rename_place, delete_place, link_doors, DOOR_DATA, _DOOR_LOCK, _FRONT, _door_data,
    _door_partner_arrival, door_front, door_suggest, door_pair, unlink_door, GROUND_LTEX, ground_ltex, new_world,
    own_world, own_world_info, own_world_cells, world_cells, move_to_cell, duplicate_place, new_entry)
import groundserve  # noqa: E402
groundserve.bind(sys.modules[__name__])
from groundserve import (  # noqa: E402,F401
    HM_PX, _hm_area, heightmap_export, heightmap_import, own_world_png, _landtex, land_textures, land_edit, scatter_feet, scatter_inside,
    ground_overridden, overridden_said, ground_gaps, gaps_said, ground_join, ground_swaps, ground_swap, _ltex_of)
import recordserve  # noqa: E402
recordserve.bind(sys.modules[__name__])
import varyserve  # noqa: E402  (Tools › Vary: families of variants)
varyserve.bind(sys.modules[__name__])
from recordserve import (  # noqa: E402,F401
    _model_typed, DELETE_NOT, _delete_loaded, _VW, KIND_COLUMNS, _kind_specs, _kind_values, _models_used, _default_objects_merged, cells, worlds, _counted, object_tree, TYPE_INDEX, _TYPE_LOCK, _NOT_RECORDS, _types, records, find_records,
    PERK_POINTS, _TAB_BY_FUNCTION, _TAB_BY_TYPE, _TAB_BY_KEYWORD, _tab_kind, HEAD_PARTS, _head_part_info,
    race_head_parts, IDLES, GET_IS_ID, _idles, _race_anims, animations, perk_entry_points, _official, _official_set,
    _gmst_value, _same_value, game_settings, _npc_key, _rela_all, relationships, _edid_of, relationship_add,
    _plain_text, record_versions, conditions, _show, record, _global_fields, NEW_TOP, _rfid, _rkey, _new_rec,
    _rec_name, record_plain, _dobj_layered, _scene_plain, _record_fields, _pack_value_words, _pack_words, _edids,
    _edid_taken, record_new, record_delete, record_edit, record_revert, _RECORD_KEY, _keys_in,
    BLANK_NOT, BLANK_SKIP, _BLANK, blank_template, record_blank)
import personserve  # noqa: E402
personserve.bind(sys.modules[__name__])
from personserve import (  # noqa: E402,F401
    HOME, PUBLIC_AREA, _by_edid, _home_things, _beds, home_info, home_make, COMPANION, FOLLOWER_AI, _plain_of,
    _flst_keys, companion_get, companion_set, relationship_remove, skill_trees_of, SUBTYPES, _said, _said_index,
    _person, _first_line, npc_dialogue, _person_voice_type, _is_female, _own_line, _voice_base, _voice_made,
    _game_line_files, _saved_game_voice, game_voice_state, voice_set, _sound_template, sound_import, sound_hear,
    voice_file, voice_names, _templates, _template, _dialogue_quest, dialogue_add, topic_view, dialogue_greeting, dialogue_line)
import scriptserve  # noqa: E402
scriptserve.bind(sys.modules[__name__])
from scriptserve import (  # noqa: E402,F401
    SCRIPTABLE, _vmad_of, vmad_get, vmad_set, PAPYRUS_TYPES, _fits_papyrus, _EDID_ALL, _edid_all, script_autofill,
    _quest_shape, quest_fragments, _info_shape, _info_script_name, info_fragments, info_fragment_set,
    quest_fragment_set, ACTIVATE_CHOICE, _perk_shape, perk_fragments, perk_fragment_set, FRAG_KINDS, _frag_shape,
    _frag_name, _frag_entries, _frag_read, package_fragments, scene_fragments, _frag_set, package_fragment_set,
    scene_fragment_set, _scene_follow, script_post)
import refserve  # noqa: E402
refserve.bind(sys.modules[__name__])
from refserve import (  # noqa: E402,F401
    _card_props, card, _ref_type, _rec_type, _ref_base, _props_of, ref_props, _check_prop, ref_props_set, _props_raw_has, ref_cell)
import questserve  # noqa: E402
questserve.bind(sys.modules[__name__])
import ckreports  # noqa: E402
ckreports.bind(sys.modules[__name__])
from questserve import (  # noqa: E402,F401
    _placed, _placed_people, _where_ref, story_tree, story_quests, quest_map, scene_outline)
import decalserve  # noqa: E402
decalserve.bind(sys.modules[__name__])     # (decals: drawn, and the Decal brush's list)
from decalserve import decal_of, decals  # noqa: E402,F401
import dressserve  # noqa: E402
dressserve.bind(sys.modules[__name__])     # (Dress it: a table, shelf or counter dressed as the game dresses it)
from dressserve import dress_info, dress  # noqa: E402,F401
import exteriorserve  # noqa: E402
exteriorserve.bind(sys.modules[__name__])  # (a new interior's outside: the game's own building round its door)
import buildingserve  # noqa: E402
buildingserve.bind(sys.modules[__name__])  # (the game's buildings as prefabs: the Prefabs window's Buildings tab)
import layoutserve  # noqa: E402
layoutserve.bind(sys.modules[__name__])  # (a game place's layout copied, pieces swapped for twins)
import templeserve  # noqa: E402
templeserve.bind(sys.modules[__name__])  # (a stepped temple built from a kit's terrace blocks: temple.py)
import packages  # noqa: E402,F401   (numpy fetched on first use goes on sys.path here)
import reliefserve  # noqa: E402
reliefserve.bind(sys.modules[__name__])    # (a worldspace from a height map; a new world's checklist)
import worlddressserve  # noqa: E402
worlddressserve.bind(sys.modules[__name__])    # (World › Dress the whole world…: worlddress.py)
import chatserve  # noqa: E402
chatserve.bind(sys.modules[__name__])     # (Agent chat: a model in Ollama working through the agent tools)
import liveserve  # noqa: E402
liveserve.bind(sys.modules[__name__])     # (Live link: SkyforgeLink.dll in a game started by Play; docs/live-link.md)
import navjob  # noqa: E402
navjob.bind(sys.modules[__name__])         # (navmesh for a whole world of one's own: a background job, kept as it goes)
import shelfserve  # noqa: E402
shelfserve.bind(sys.modules[__name__])     # (shelfserve.py: the shelf, View › Shelf)
import modelserve  # noqa: E402
modelserve.bind(sys.modules[__name__])     # (modelserve.py: Tools › Model Maker)
import modelimport  # noqa: E402
modelimport.bind(sys.modules[__name__])    # (modelimport.py: Model Maker › Import…, a .glb / .gltf / .nif)
import navserve  # noqa: E402
navserve.bind(sys.modules[__name__])
from navserve import (  # noqa: E402,F401
    navmesh_view, navmesh_check, _nav_decoded, NAV_SOLID, _rot, _nav_water_inside, _nav_input, _nav_where, _nav_input_out, _nav_persistent_doors,
    _mesh_tris, _nav_game, _nav_neighbour, _nav_seams, _nav_one, _nav_view, NAV_PREVIEW, _ed_token, navmesh_generate,
    NAV_FLAGS, _nav_take, nav_follow_ground, navmesh_edit, _nav_grid, _nav_remove, _nav_import, _bounds_tris, NAV_FILTER, NAV_BOX, NAV_GROUND, navmesh_finalize, _door_tel, _door_arrival, _nav_doors_out, _nav_views, _nav_piece)
views.bind(sys.modules[__name__])          # (views.py: dialogue views, region objects, previews)
import landserve  # noqa: E402
landserve.bind(sys.modules[__name__])      # (landserve.py: land generation and shaping)
import checkserve  # noqa: E402
checkserve.bind(sys.modules[__name__])     # (checkserve.py: World › Check models, Update bounds)
from checkserve import BOUND_SLACK, _model_records, _model_obnd, models_check, models_bounds  # noqa: E402,F401
import insidecheck  # noqa: E402
insidecheck.bind(sys.modules[__name__])    # (insidecheck.py: World › Check this interior)
import spotserve  # noqa: E402
spotserve.bind(sys.modules[__name__])      # (spotserve.py: Find a spot near here)
import roadease  # noqa: E402
roadease.bind(sys.modules[__name__])       # (roadease.py: Ease steep roads)
import arrivalserve  # noqa: E402
arrivalserve.bind(sys.modules[__name__])   # (arrivalserve.py: door arrivals where a person fits)
import buildremove  # noqa: E402
buildremove.bind(sys.modules[__name__])    # (buildremove.py: Remove a building with what belongs to it)
import waterflow  # noqa: E402
waterflow.bind(sys.modules[__name__])      # (waterflow.py: water flow maps, the CK's Water Flow Mode)
from waterflow import waterflow_get, waterflow_set  # noqa: E402,F401
import patchserve  # noqa: E402  (File › Make patch, File › Merge another plugin in: bound before main)
import checkmod  # noqa: E402
checkmod.bind(sys.modules[__name__])       # (checkmod.py: Check my mod, Overridden by)
import townserve  # noqa: E402
townserve.bind(sys.modules[__name__])      # (townserve.py: New town and Populate, on landserve's routes)
import houseserve  # noqa: E402
houseserve.bind(sys.modules[__name__])     # (houseserve.py: New house, on landserve's routes)
import roadserve  # noqa: E402
roadserve.bind(sys.modules[__name__])      # (roadserve.py: World › Road along a line, POST /api/road)
import slopeserve  # noqa: E402
slopeserve.bind(sys.modules[__name__])     # (slopeserve.py: sloped paths and ramps, POST /api/ground/path, /api/ground/ramp)
import flowserve  # noqa: E402
flowserve.bind(sys.modules[__name__])      # (flowserve.py: the quest flow; its routes below)
import changeserve  # noqa: E402
changeserve.bind(sys.modules[__name__])    # (changeserve.py: Changes over time; its routes below)
import weatherserve  # noqa: E402
weatherserve.bind(sys.modules[__name__])  # (weatherserve.py: weathers of one's own, made from another)
import farserve  # noqa: E402
farserve.bind(sys.modules[__name__])  # (farserve.py: far versions made from a static's own model)
import largerefserve  # noqa: E402
largerefserve.bind(sys.modules[__name__])  # (largerefserve.py: large references; routes below, Save in espwrite)
import blockserve  # noqa: E402
blockserve.bind(sys.modules[__name__])     # (blockserve.py: Blocks, scripts without typing; its routes below)
import textimport  # noqa: E402
import basicserve  # noqa: E402
basicserve.bind(sys.modules[__name__])     # (basicserve.py: editor basics: the Undo history list)
textimport.bind(sys.modules[__name__])     # (textimport.py: Export / Import of text as tables, the CK's round trip)
import worldmapserve  # noqa: E402
worldmapserve.bind(sys.modules[__name__])  # (worldmapserve.py: own worlds' world map data and map markers)
import flyheight  # noqa: E402
flyheight.bind(sys.modules[__name__])      # (flyheight.py: own worlds' max height data, which dragons fly by)
import farland  # noqa: E402
farland.bind(sys.modules[__name__])        # (farland.py: the Render Window's far land beyond the cells drawn round you)
import textserve  # noqa: E402
textserve.bind(sys.modules[__name__])      # (textserve.py: Find Text and the Dialogue library; its routes below)
import merchants  # noqa: E402  (right-click a person › Merchant…: bound before main)
import faceserve  # noqa: E402
faceserve.bind(sys.modules[__name__])      # (faceserve.py: the Face window, sculpting, face presets)
import gameplay  # noqa: E402
gameplay.bind(sys.modules[__name__])
import crashserve  # noqa: E402
crashserve.bind(sys.modules[__name__])     # (crashserve.py: what happened to the games Play started; crash logs read)
import findcrashserve  # noqa: E402
findcrashserve.bind(sys.modules[__name__])  # (findcrashserve.py: Find what crashes, rounds of Play with fewer kinds)       # (gameplay.py: the Gameplay menu: skills, magic, arms and armour)
# The Object Window's tree, as the Creation Kit groups records (a subset to start with)
OBJECT_TREE = [
    ('Actors', [('Actor', 'NPC_'), ('Class', 'CLAS'), ('Faction', 'FACT'), ('Race', 'RACE'), ('Package', 'PACK'),
                ('Perk', 'PERK'), ('Body Part Data', 'BPTD'), ('Leveled Character', 'LVLN'),
                ('Idle Animation', 'IDLE'), ('Combat Style', 'CSTY'), ('Eyes', 'EYES'), ('Head Part', 'HDPT'),
                ('Movement Type', 'MOVT')]),
    ('Audio', [('Sound Descriptor', 'SNDR'), ('Sound Marker', 'SOUN'), ('Music Type', 'MUSC'),
               ('Music Track', 'MUST'), ('Sound Category', 'SNCT'), ('Sound Output Model', 'SOPM'),
               ('Acoustic Space', 'ASPC'), ('Reverb Parameters', 'REVB')]),
    ('Character', [('Quest', 'QUST'), ('Dialogue Branch', 'DLBR'), ('Scene', 'SCEN'), ('Topic', 'DIAL'),
                   ('Relationship', 'RELA'), ('Association Type', 'ASTP'), ('Actor Value', 'AVIF'),
                   ('Voice Type', 'VTYP'),
                   ('SM Event Node', 'SMEN'), ('SM Branch Node', 'SMBN'), ('SM Quest Node', 'SMQN')]),
    ('Items', [('Ammo', 'AMMO'), ('Apparatus', 'APPA'), ('Armor', 'ARMO'), ('Armor Addon', 'ARMA'), ('Book', 'BOOK'),
               ('Constructible Object', 'COBJ'), ('Ingredient', 'INGR'), ('Key', 'KEYM'),
               ('Leveled Item', 'LVLI'), ('Misc. Item', 'MISC'), ('Potion', 'ALCH'), ('Scroll', 'SCRL'),
               ('Soul Gem', 'SLGM'), ('Weapon', 'WEAP')]),
    ('Magic', [('Magic Effect', 'MGEF'), ('Spell', 'SPEL'), ('Shout', 'SHOU'), ('Word of Power', 'WOOP'),
               ('Object Effect', 'ENCH'), ('Leveled Spell', 'LVSP')]),
    ('Miscellaneous', [('Global', 'GLOB'), ('Keyword', 'KYWD'), ('Message', 'MESG'), ('Form List', 'FLST'),
                       ('Game Setting', 'GMST'), ('Load Screen', 'LSCR'), ('Outfit', 'OTFT'), ('Color', 'CLFM'),
                       ('Location Ref Type', 'LCRT'), ('Action', 'AACT'), ('Animation Object', 'ANIO'),
                       ('Collision Layer', 'COLL'), ('Material Type', 'MATT'), ('Footstep', 'FSTP'),
                       ('Footstep Set', 'FSTS'), ('Equip Slot', 'EQUP')]),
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


# ---------- the page's own settings, kept in Skyforge's settings file too ----------
# The page keeps its settings (mouse style, up and down the other way, layout, theme, snapping, panels' places…) in the
# browser, which keeps them per address: a Skyforge on another port (8782 when 8781 was taken, an old one still running
# during an update) came up with none of them, so a tester's camera "felt inverted" after installing test38 (5 Dec
# 2026). The page sends them here as they change and is given them back when it starts without them.
PAGE_PREFIXES = ('skyforge', 'sf-')
PAGE_MAX = 4 * 1024 * 1024


def page_state():
    """GET /api/pagestate: {key: value} of the page's settings as last sent."""
    return _settings().get('page') or {}


def page_state_set(body):
    """POST /api/pagestate {items: {key: value or None}}: the page's settings, kept (None: taken away)."""
    items = body.get('items') or {}
    with _PAGE_LOCK:                    # (the page sends these outside the main lock, two at once now and then: one at a
        return _page_state_set(items)   # time, or one write undid the other's)


_PAGE_LOCK = threading.Lock()


def _page_state_set(items):
    s = _settings()
    page = dict(s.get('page') or {})
    for k, v in items.items():
        if not isinstance(k, str) or not k.startswith(PAGE_PREFIXES):
            continue
        if v is None:
            page.pop(k, None)
        elif isinstance(v, str):
            page[k] = v
    if sum(len(k) + len(v) for k, v in page.items()) > PAGE_MAX:
        raise ValueError('The page\'s settings are too big to keep.')
    s['page'] = page
    home.write_json(home.SETTINGS, s)
    return {'kept': len(page)}


def _hard_exit(code):
    """Ends the process at once. On Windows by TerminateProcess, not ExitProcess (os._exit): a tester running Skyforge
    from Mod Organizer 2 (Linux, 4 Dec 2026) found Quit did nothing until MO2 closed; MO2's usvfs library, loaded into
    every program MO2 starts, can hold up the libraries' tidying-up at exit. Everything worth keeping is written first."""
    if os.name == 'nt':
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k.TerminateProcess(k.GetCurrentProcess(), code)
        except Exception:
            pass
    os._exit(code)


def start_pref_set(body):
    """Preferences › At start: 'last' (what was loaded last time, the default) or 'game' (the game and DLC only); and
    Backups kept: how many earlier copies of each plugin Save keeps (home.prune_backups)."""
    s = _settings()
    out = {}
    if 'backups_keep' in body:
        n = int(body['backups_keep'])
        if not 1 <= n <= 500:
            raise ValueError('Backups kept is a number from 1 to 500.')
        s['backups_keep'] = out['backups_keep'] = n
    if 'start' in body:
        v = body.get('start')
        if v not in ('last', 'game'):
            raise ValueError('At start is "last" or "game".')
        s['start'] = out['start'] = v
    home.write_json(home.SETTINGS, s)
    return out


def settings_reset(body=None):
    """Preferences › Reset all settings (a tester asked how, 1 Dec 2026): skyforge_settings.json (game folder, MO2
    profile, Play options, what was loaded last, recent places) moved into backups as 'settings <date time>.json', never
    deleted, so Skyforge starts with its defaults next time; what's loaded now stays loaded. Plugins, backups, work in
    progress and what was learnt from the game (cache) are kept. {moved: where it went, or None when there was none}."""
    if not os.path.isfile(home.SETTINGS):
        return {'moved': None}
    os.makedirs(home.BACKUPS, exist_ok=True)
    dest = os.path.join(home.BACKUPS, 'settings %s.json' % time.strftime('%Y-%m-%d %H%M%S'))
    home.replace(home.SETTINGS, dest)
    return {'moved': dest}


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
            # (an instance given by hand, from the Data folders tab: offered under Load from from now on)
            known = s.get('mo2_folders') if isinstance(s.get('mo2_folders'), list) else []
            if os.path.normcase(os.path.abspath(choice['folder'])) not in {os.path.normcase(os.path.abspath(x)) for x in known
                                                                            if isinstance(x, str)}:
                s['mo2_folders'] = known + [os.path.abspath(choice['folder'])]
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
    if _settings().get('start') == 'game':  # (Preferences › At start: the game and DLC only, the CK's "don't load the
        return [], None                     # active file"; 4 Dec 2026)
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
    STATE.update(loading=True, error='', done=0, total=0, after='', progress='Loading %d files' % len(order) + (' from MO2 (%s)' % lo.title if lo and lo.kind == 'mo2' else ' with extra folders' if lo else ''))
    try:
        t = time.time()
        def read(done, total, what):        # (the bar: bytes read of all the plugins)
            STATE.update(done=done, total=total, progress=what)
        gd = gamedata.GameData(data_dir, order, progress=read)
        gd.view = lo                    # (loose files and archives through the profile's mods, or the extra folders, too)
        with _lock:
            GD, ACTIVE, LOADOUT, LOADED_SOURCE = gd, active, lo, (json.loads(json.dumps(src)) if src else None)
            ED = edits.Edits()
            _meshes.clear()
            _collisions.clear()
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
        # (each load counted: the page redraws after one even when the same files come back, as after a Save of the
        # active file: its view had stayed on the places and things by their unsaved keys, a tester, 7 Dec 2026)
        STATE['loads'] = STATE.get('loads', 0) + 1
        STATE['loading'] = False
    # (the editor IDs and type counts gathered now, not on the first Duplicate: a few seconds over a million forms;
    # each step said in the status bar, with a bar, so a few quiet seconds after loading aren't taken for a hang)
    if GD is not None:
        _after_load_steps(GD)


def _closed_file(e):
    """An error from reading a plugin file Save had just closed (it closes the active file to replace it, then loads
    again): not a fault, the page asks again once the load is done."""
    text = str(e)
    return 'mmap closed' in text or 'closed file' in text


def _after_load_steps(gd):
    """The lists made once a load (editor IDs, the Object Window, who says what, doors, records by kind, perks), each
    said in the status bar. They stop quietly when the game data changes under them: a Save soon after loading closes
    the active file and loads again (that load makes them anew); before, the step reading the file crashed the thread
    ("mmap closed or invalid" in the log, a tester and the owner, 5 Dec 2026)."""
    steps = [('editor IDs', lambda: _edid_taken('')), ('the Object Window', object_tree),
             ('who says what', _said_index), ('doors', lambda: (globals().__setitem__('DOOR_DATA', None), _door_data())),
             ('records by kind', _types), ('perks', perk_entry_points)]
    try:
        for n, (what, fn) in enumerate(steps):
            if GD is not gd or STATE.get('saving'):
                return
            STATE.update(after='Getting lists ready: %s (%d of %d)' % (what, n + 1, len(steps)), done=n, total=len(steps))
            try:
                fn()
            except Exception as e:
                if _closed_file(e) or GD is not gd:
                    return
                raise
    finally:
        STATE.update(after='', done=0, total=0)
    if GD is gd:
        usage.start(gd)                     # (Use info: who points at what, gathered in a thread of its own)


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


# (Skyforge's own helper scripts: a process running one of these with Skyforge's Python is ours to stop)
HELPER_SCRIPTS = ('survey.py', 'dunlearn.py', 'dunprove.py', 'landlearn.py', 'townlearn.py', 'houselearn.py')
# (Play's own: the layers over the game (vfsplay.py), and the Mod Organizer Play started: theirs once the game is closed)
PLAY_HELPER = 'vfsplay.py'


def _held_by_us(h):
    """Is this holder Skyforge itself or one of its background helpers (this session's or an earlier one's)?"""
    if h['pid'] == os.getpid():
        return 'self'
    if h['exe'] and os.path.normcase(os.path.abspath(h['exe'])) == os.path.normcase(os.path.abspath(sys.executable)):
        cmd = hostos.command_line(h['pid']).lower()
        if any(name in cmd for name in HELPER_SCRIPTS):
            return 'helper'
        if PLAY_HELPER in cmd and not playtest.game_running():
            return 'helper'                 # (Play's layers, left up after the game closed)
    if os.path.basename(h['exe'] or '').lower() == 'modorganizer.exe' and playtest.STATE.get('mo2_started') \
            and not playtest.game_running():
        return 'play-mo2'                   # (the Mod Organizer Play started, still open after the game)
    return None


def _let_go(path):
    """Everything in this process that still has path open, closed (a plugin reader made by any part of Skyforge)."""
    import gc
    n = 0
    want = os.path.normcase(os.path.abspath(path))
    for o in gc.get_objects():
        if isinstance(o, tes4.PluginFile) and os.path.normcase(os.path.abspath(getattr(o, 'path', '') or '')) == want:
            try:
                o.close()
                n += 1
            except Exception:
                pass
    return n


def _finish(w):
    """A Writer's finish(). If the plugin is held open, Windows is asked who has it (hostos.file_holders): Skyforge's
    own helpers (this session's or an earlier one's) are stopped and anything in this process let go, then it's tried
    again; another program is named in the message (Skyrim still running after Play, xEdit, MO2…). Before 5 Dec 2026
    it stopped only this session's helpers and guessed at the rest: testers kept seeing "held open by another program"
    with nothing of theirs open."""
    try:
        return w.finish()
    except espwrite.CantSave as e:
        if 'held open' not in str(e):
            raise
    holders = hostos.file_holders(w.path)
    print('Save: %s is held by %s' % (w.path, ', '.join('%s (%d, %s)' % (h['name'], h['pid'], h['exe']) for h in holders)
                                        or 'nothing Windows names'), flush=True)
    stopped = _stop_helpers()
    for h in holders:
        who = _held_by_us(h)
        if who == 'self':
            _let_go(w.path)
        elif who == 'play-mo2':
            print('Save: closing the Mod Organizer Play started (the game is closed)', flush=True)
            playtest.close_play_mo2()
        elif who == 'helper':
            subprocess.run(['taskkill', '/PID', str(h['pid']), '/T', '/F'], capture_output=True, timeout=15,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            stopped += 1
    # (asked again: what was stopped above has let go, and only what still holds it counts)
    others = [h for h in (hostos.file_holders(w.path) if holders else []) if _held_by_us(h) != 'self']
    if not others:
        try:
            return w.finish()
        except espwrite.CantSave as e:
            if 'held open' not in str(e):
                raise
            others = [h for h in hostos.file_holders(w.path) if _held_by_us(h) != 'self']
    if others:
        names = ', '.join(sorted({(h['name'] or os.path.basename(h['exe']) or 'pid %d' % h['pid']) +
                                  (' (%s)' % os.path.basename(h['exe']) if h['exe'] and h['name'] and
                                   os.path.basename(h['exe']).lower() not in h['name'].lower() else '') for h in others}))
        game = any(os.path.basename(h['exe']).lower() in ('skyrimse.exe', 'skse64_loader.exe') for h in others)
        mo2_open = any(os.path.basename(h['exe']).lower() == 'modorganizer.exe' for h in others)
        raise espwrite.CantSave('%s is open in %s: %s, then Save again. Nothing was changed.' % (
            w.name, names, 'quit the game (it can keep running in the background: look in Task Manager)' if game
            else 'close Mod Organizer (Play may have opened it; it puts back what Play changed as it closes)' if mo2_open
            else 'close it there'))
    raise espwrite.CantSave('%s is held open, and Windows doesn\'t say by what (an antivirus scanning it?): wait a '
                            'moment and Save again. Nothing was changed.' % w.name)


# ---------- what the page asks for ----------

def fname(i):
    """Plugin i's file name as it's spelt on disk (GameData.names are lower case, for matching)."""
    return os.path.basename(GD.plugins[i].path)


def state():
    d = gamedata.find_data_dir()
    return {'version': VERSION, 'python': '%d.%d.%d' % sys.version_info[:3],
            'no_game': None if d else {'looked': gamedata.looked_in()},
            'home': home.HOME, 'home_moved': home.MOVED_FROM, 'start': _settings().get('start') or 'last', 'backups_keep': home.backups_keep(),
            'edition': hostos.EDITION_NAME.get(hostos.edition(d), 'Steam') if d else None,
            'licensed': any(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(WEB)), n)) for n in ('LICENSE', 'LICENSE.txt')),
            'data': d, 'editable': list(schema.SHOW), 'marker_kinds': markers.KINDS,
            'loaded': [fname(i) for i in range(len(GD.plugins))] if GD else [],
            'active': ACTIVE, 'new_name': None if ACTIVE else NEW_NAME, 'new_light': NEW_LIGHT, 'forms': len(GD.forms) if GD else 0, 'edits': ED.summary(),
            'recovery': recovery_found() if GD and not STATE['loading'] else None,
            'recoveries': recoveries() if GD and not STATE['loading'] else [],
            # (loaded plugins another tool rebuilt since they were read, the active file apart: the page offers to load
            # them again. Most aren't kept open (GameData._open), so the rebuild could happen)
            'changed_files': GD.changed_on_disk(ACTIVE) if GD and not STATE['loading'] else [],
            'mo2': LOADOUT.title if LOADOUT and LOADOUT.kind == 'mo2' else None,     # (through MO2 a plugin is saved as a mod, not into Data)
            'folders': _folders_state(),     # (with extra folders: where a new plugin goes)
            'play': dict(playtest.STATE), **STATE}


# ---------- editing (edits.py) and Save (espwrite.py) ----------

def _game_state(key):
    """A reference as the load order has it: its full edit state."""
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    f = GD.plugins[i].fields(rec)
    v = struct.unpack_from('<6f', f['DATA'])
    s = struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0
    return {'p': list(v), 's': s, 'removed': False}


def _edit_base(key, base, was):
    """A placed thing given another base by an edit ('base': a record key): something that stands in the world, and a
    person stays a person (an ACHR's base is a character, a REFR's never is)."""
    try:
        btype = GD.describe(_base_fid(base))[0]
    except (KeyError, ValueError, TypeError):
        raise ValueError('%s: there is no record %s to put there.' % (key, base))
    if btype not in gamedata.MODEL_TYPES | ACTORS:
        raise ValueError('%s is a %s: it can\'t stand in the world.' % (base, btype))
    if was:
        try:
            wtype = GD.describe(_base_fid(was))[0]
        except (KeyError, ValueError, TypeError):
            wtype = None
        if wtype and (wtype in ACTORS) != (btype in ACTORS):
            raise ValueError('%s: a person can only be another person, and a thing another thing.' % key)
    return base


def _unlink_gone_doors(changes):
    """A door taken away takes its link with it: every door leading to one removed in these changes (its partner, and
    any unsaved door whose teleport names it) is unlinked in the same step (11 Dec 2026, Black Marsh: a cave's wrong
    outside door was taken out and its inside door still led to it, so Save refused "Not found: +001527")."""
    gone = {k for k, v in changes.items() if v is None or (isinstance(v, dict) and v.get('removed'))}
    if not gone:
        return
    for k in list(gone):
        try:
            st = ED.get(k) or (_ref_state(k) if not k.startswith('+') else None) or {}
        except (KeyError, ValueError):
            st = {}
        tel = st.get('tel')
        if tel is None and 'tel' not in st and not k.startswith('+'):
            try:
                c = refinfo.card(GD, k)
                tel = c.get('teleport') and {'door': c['teleport']['door']}
            except (KeyError, ValueError):
                tel = None
        other = tel and tel.get('door')
        if other and other not in changes:
            try:
                so = _ref_state(other)
            except (KeyError, ValueError):
                continue
            back = so.get('tel') if 'tel' in so else None
            if back is None and 'tel' not in so and not other.startswith('+'):
                try:
                    back = refinfo.card(GD, other).get('teleport')
                except (KeyError, ValueError):
                    back = None
            if back and back.get('door') == k:
                changes[other] = dict(so, tel=None)
    for store in (ED.new, ED.refs):
        for k2, st in store.items():
            if k2 not in changes and isinstance(st, dict) and isinstance(st.get('tel'), dict) and st['tel'].get('door') in gone:
                changes[k2] = dict(st, tel=None)


def edit(body):
    """Moves, turns, rescales, removals and swaps from the Render Window and scripts: [{key, p?, s?, removed?, base?}],
    one undo step. base: another record in the same spot (as Search and Replace, a thing at a time)."""
    changes = {}
    for c in body['changes']:
        key = c['key']
        cur = ED.get(key)
        if key.startswith('+D'):            # (a thing of a dressed world: the change is kept over its file; deleted = removed)
            try:
                cur = cur or _ref_state(key)
            except KeyError:
                continue
            st = dict(cur, p=_pos6(c['p']) if 'p' in c else cur['p'], s=c.get('s', cur['s']))
            if c.get('removed', cur.get('removed')):
                st['removed'] = True
            else:
                st.pop('removed', None)
            changes[key] = st
            continue
        if key.startswith('+'):
            if cur is None:
                continue
            changes[key] = None if c.get('removed') else dict(cur, p=_pos6(c['p']) if 'p' in c else cur['p'], s=c.get('s', cur['s']))
            if c.get('base') and changes[key] is not None:
                changes[key]['base'] = _edit_base(key, c['base'], cur.get('base'))
        else:
            if GD.from_key(key) not in GD.ref_cell:
                raise ValueError('%s is not a placed reference' % key)
            cur = cur or _game_state(key)
            changes[key] = dict(cur, p=_pos6(c['p']) if 'p' in c else cur['p'], s=c.get('s', cur['s']),
                                removed=c.get('removed', cur.get('removed', False)))
            if c.get('base'):
                # (another kind in the same spot, as Search and Replace does it: back to its own base = no override)
                own = useinfo._ref_base(sys.modules[__name__], GD.from_key(key))
                b = _edit_base(key, c['base'], GD.key(own) if own is not None else None)
                if own is not None and b == GD.key(own):
                    changes[key].pop('base', None)
                else:
                    changes[key]['base'] = b
    # (nothing there any more, e.g. something placed and then undone, still shown in a card: no empty Undo step,
    # which would also have cleared Redo (the audit's M3))
    if not changes:
        raise ValueError('That isn\'t there any more (an Undo took it away).')
    _unlink_gone_doors(changes)
    ED.apply(body.get('label', 'Edit'), changes)
    # (merge_into: the step before this one, by its label, takes this in: Dress it's Havok settling is part of the
    # dressing, one Undo. Only when that step is still the one before, so nothing else is swallowed)
    into = body.get('merge_into')
    if into and len(ED.undo) >= 2 and ED.undo[-2][0] == into:
        ED.merge_last(2, into)
    return {'edits': ED.summary()}


def _not_placeable(key, base):
    """Why a key can't be placed, in words: a placed reference given for its base says which base it has (agents mix
    look_around's ref and base up)."""
    if base in GD.forms and GD.forms[base][1].tag in ('REFR', 'ACHR'):
        try:
            b = GD.forms[base][1]
            i = GD.forms[base][0]
            name = GD.to_global(i, struct.unpack('<I', GD.plugins[i].fields(b)['NAME'][:4])[0])
            return '%s is a placed thing, not a record to place; its base is %s (%s): place that.' % (
                key, GD.key(name), GD.edid(name) or GD.name(name) or '?')
        except (KeyError, ValueError, struct.error):
            return '%s is a placed thing, not a record to place: place its base record.' % key
    if base in GD.forms and GD.forms[base][1].tag == 'LVLN':
        return ('%s is a leveled list: the game can\'t place one itself (it crashes loading the cell). Make a character '
                'whose Template is the list (a copy of LvlBanditMelee1H with Template set) and place that.' % key)
    if base not in GD.forms:
        return '%s isn\'t a record of the load order.' % key
    return '%s can\'t be placed in the world (a %s record has nothing to draw).' % (key, GD.forms[base][1].tag)


# Kinds with no model the game still places (sound markers: 2-3 at every waterfall; acoustic spaces): drawn with
# their editor mesh or box, as the Creation Kit does (viewserve._meshless_marker).
PLACED_MARKERS = {'SOUN', 'ASPC'}


def _pos6(p):
    """A position as Save writes it: x, y, z and three turns. Three numbers (x, y, z) get no turn (12 Dec 2026: 15
    waterfall sound markers placed with three made Save refuse the whole plugin, "pack expected 6 items")."""
    p = [float(v) for v in p]
    if len(p) == 3:
        return p + [0.0, 0.0, 0.0]
    if len(p) != 6:
        raise ValueError('A position is x, y, z and three turns (6 numbers); %d were given.' % len(p))
    return p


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
        if base not in GD.forms or (GD.forms[base][1].tag not in gamedata.MODEL_TYPES | ACTORS | PLACED_MARKERS
                                    and not (GD.forms[base][1].tag == 'TXST' and decal_of(base))):
            raise ValueError(_not_placeable(it['base'], base))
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
        changes[k] = {'base': it['base'], 'cell': c if own else GD.key(c), 'p': _pos6(it['p']),
                      's': float(it.get('s', 1.0))}
        if it.get('props'):                 # (properties as the Reference card sets them: Furnish's owner)
            changes[k]['props'] = {n: _check_prop(n, v, [k]) for n, v in it['props'].items()}
        keys.append(k)
    ED.apply(body.get('label', 'Place'), changes)
    return {'keys': keys, 'edits': ED.summary()}


def undo_redo(which):
    got = ED.do_undo() if which == 'undo' else ED.do_redo()
    # ('records': the records it changed: the page draws characters among them anew, a face or hair put back)
    return {'did': got[0] if got else None, 'edits': ED.summary(),
            'records': [k[1:] for k in (got[1] if got else []) if isinstance(k, str) and k.startswith('%')]}


def edit_group(body):
    """The toolbar's Group: {on: true, name?} opens one, {on: false} closes it (what was done meanwhile = one Undo)."""
    if body.get('on'):
        ED.group_open(body.get('name') or '')
        return {'edits': ED.summary()}
    label = ED.group_close()
    return {'did': label, 'edits': ED.summary()}


def revert(body):
    """Put references back as the load order has them (and take away new ones): one Undo step."""
    changes = {k: None for k in body['keys'] if ED.get(k) is not None}
    if changes:
        ED.apply(body.get('label', 'Revert'), changes)
    return {'edits': ED.summary(), 'reverted': len(changes)}


# ---------- the recovery copy: unsaved edits kept on disk after every change ----------

_rec_auto = {os.path.join(home.HOME, 'recovery.json')}      # (every RECOVERY this module chose itself: those follow
                                                             # home.HOME; one set from outside stays)
# SKYFORGE_RECOVERY: the copy kept somewhere else (tests/run.py: in the run's temp folder, so no test's edits ever land
# at the real home, where they were offered to the owner as unsaved work: 10 Dec 2026, three BorderTest copies)
RECOVERY = os.environ.get('SKYFORGE_RECOVERY') or os.path.join(home.HOME, 'recovery.json')
_REC_HEAD = 256 * 1024


def _rec_follow():
    """RECOVERY kept in step with home.HOME. It was fixed at import, so a test that swapped home.HOME to a temp folder
    still had keep_recovery write recovery.json at the real home, where the owner was then offered it as unsaved work
    (10 Dec 2026: a Model Maker test wrote its copy beside the checkout). A RECOVERY set from outside stays as set."""
    global RECOVERY
    if RECOVERY in _rec_auto:
        RECOVERY = os.path.join(home.HOME, 'recovery.json')
        _rec_auto.add(RECOVERY)


# (a recovery copy is read whole only to bring it back: what it is comes from its first bytes, and how many changes it
# holds from a small file kept beside it (<copy>.info). A world's copy is hundreds of MB: reading it whole for the
# start card took minutes and gigabytes, the Black Marsh showcase, 9 Dec 2026)
def _rec_head(path):
    """The fields a copy starts with (active, when, pid, load), read from its first bytes."""
    with open(path, 'rb') as f:
        head = f.read(_REC_HEAD).decode('utf-8', 'replace')
    at = head.find('"edits":')
    if at < 0:
        raise ValueError('not a recovery copy')
    return json.loads(head[:at].rstrip().rstrip(',') + '}')


def _edits_counts(e):
    return {'changed': len(e.get('refs', {})) + len(e.get('cellinfo', {})) + len(e.get('land', {})) +
            len(e.get('records', {})),
            'new': len(e.get('new', {})) + len(e.get('places', {})) + len(e.get('nav', {}))}


def _rec_counts(path):
    """{changed, new} kept beside a copy, when it's this version of the file; else None."""
    try:
        with open(path + '.info', encoding='utf-8') as f:
            i = json.load(f)
        if i.get('size') == os.path.getsize(path):
            return {'changed': int(i['changed']), 'new': int(i['new'])}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def _rec_counts_keep(path, counts):
    try:
        with open(path + '.info', 'w', encoding='utf-8') as f:
            json.dump(dict(counts, size=os.path.getsize(path)), f)
    except OSError:
        pass


def _rec_copy(src, dst, move=False):
    """A copy put somewhere else (backups/), its counts going with it."""
    (home.replace if move else shutil.copy2)(src, dst)
    if os.path.exists(src + '.info'):
        try:
            (home.replace if move else shutil.copy2)(src + '.info', dst + '.info')
        except OSError:
            pass


def _other_runs_copy():
    """recovery.json is the live edits of another Skyforge running on this home now (a second copy started in the same
    folder, or a restart while the old one hadn't gone yet: 6 Dec 2026, a test copy offered "Unsaved edits from last
    time" for them, and the server rightly refused Throw away): the copy names the process that wrote it, and that's
    the server skyforge_running.json names, still running. A crashed run's copy (its process gone) is still offered."""
    try:
        pid = _rec_head(RECOVERY).get('pid')
        with open(os.path.join(home.HOME, 'skyforge_running.json'), encoding='utf-8') as f:
            live = json.load(f).get('pid')
    except (OSError, ValueError, AttributeError):
        return False
    return bool(pid) and pid == live and pid != os.getpid() and hostos.pid_alive(pid)


_recovery_waiting = [os.path.exists(RECOVERY) and not _other_runs_copy()]     # last time's copy, not yet brought back or thrown away


def _from_earlier_run():
    """recovery.json is a copy from an earlier run (or one put back there from backups/ to be brought back), still
    waiting for its answer: not this run's own copy of the work in hand. Asked for every offer and answer: a second
    page opened on a running Skyforge was offered "Unsaved edits from last time … Throw away" for the first page's
    live edits (4 Dec 2026), because the offer had been made whenever the work in hand looked empty, and the answer
    acted on whatever recovery.json held by then."""
    _rec_follow()
    return bool(_recovery_waiting[0]) and os.path.exists(RECOVERY)


def _not_ours():
    """recovery.json was written by another Skyforge (one not offered at start because it was running then): set aside
    before this run writes its own, never written over."""
    _rec_follow()
    try:
        with open(RECOVERY, 'rb') as f:
            head = f.read(1024)         # (after every change: its pid is near the start, the edits come last)
    except OSError:
        return False
    m = re.search(rb'"pid": (\d+)', head)
    return bool(m) and int(m.group(1)) != os.getpid()


RECOVERY_BIG = 20 * 1024 * 1024        # a copy this size or more is written at most every RECOVERY_EVERY seconds
RECOVERY_EVERY = 600.0              # (the owner: losing a few minutes is fine; waiting on every change isn't)
_recovery_last = [0.0]                 # when the last copy was written
_recovery_timer = [None]


def _recovery_later():
    """The deferred copy: once the edits have stopped for a few seconds, under the lock (a consistent copy)."""
    while True:
        time.sleep(5.0)
        due = time.time() - _recovery_last[0] >= RECOVERY_EVERY
        if due and (time.time() - ED_CHANGED[0] >= 5.0 or time.time() - _recovery_last[0] >= RECOVERY_EVERY * 2):
            break
    with _lock:
        _recovery_timer[0] = None
        keep_recovery(force=True)


ED_CHANGED = [0.0]


def keep_recovery(force=False):
    """After every change: the unsaved edits written beside Skyforge, so a crash or a closed window loses nothing.
    Last time's copy, while the page hasn't answered for it yet, is never written over: it's put in backups/ first.
    A big copy (a whole world's worth of edits: hundreds of MB, a minute or more to write) is written at most every
    RECOVERY_EVERY seconds, by a timer after the edits pause, so a run of changes doesn't wait on it each time
    (8 Dec 2026, the Black Marsh showcase: 668 MB rewritten after every one of thousands of changes)."""
    _rec_follow()
    ED_CHANGED[0] = time.time()
    if not force:
        try:
            big = os.path.getsize(RECOVERY) >= RECOVERY_BIG
        except OSError:
            big = False
        if big and (time.time() - _recovery_last[0] < RECOVERY_EVERY or _recovery_timer[0] is not None):
            if _recovery_timer[0] is None:
                t = threading.Thread(target=_recovery_later, daemon=True)
                _recovery_timer[0] = t
                t.start()
            return
    _recovery_last[0] = time.time()
    try:
        if (_recovery_waiting[0] or _not_ours()) and os.path.exists(RECOVERY):
            _rec_copy(RECOVERY, _aside_name())      # (listed on the start card: Unsaved work)
        _recovery_waiting[0] = False
        ed = prefabs.main_edits(ED)        # (an open prefab workspace is never kept: the plugin's edits are)
        if not ed:
            if os.path.exists(RECOVERY):
                os.remove(RECOVERY)
            return
        tmp = RECOVERY + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            ej = ed.to_json()
            json.dump({'active': ACTIVE, 'when': time.time(), 'pid': os.getpid(), 'load': _recovery_load(),
                       'edits': ej, 'steps': ed.steps_json()}, f)
        home.replace(tmp, RECOVERY)
        _rec_counts_keep(RECOVERY, _edits_counts(ej))
        _recovery_last[0] = time.time()
    except OSError as e:
        print('recovery copy not kept: %s' % e, flush=True)


def drop_recovery(why='thrown'):
    """The recovery copy taken away (edits thrown away on purpose): moved into backups/, never deleted, since a click
    can be a mistake. Only this run's own copy: last time's, still waiting for the page's answer, isn't the work being
    thrown away (File > Data with "throw away" on a fresh start threw it away unasked, and the start-up dialog still
    open for it then had its answer refused, 6 Dec 2026): it stays, offered as before."""
    if _from_earlier_run():
        return
    if os.path.exists(RECOVERY):
        os.makedirs(home.BACKUPS, exist_ok=True)
        _rec_copy(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-' + why + '.json')), move=True)


def recovery_found():
    """Unsaved edits left from last time, while nothing's been changed since: what the page offers to bring back. Only
    a copy from an earlier run: never this run's own (a second page, or the work in hand looking empty while a prefab
    workspace is open)."""
    _rec_follow()
    if prefabs.main_edits(ED) or not _recovery_waiting[0] or not os.path.exists(RECOVERY):
        return None
    r = _recovery_summary(RECOVERY)
    if not r:
        return None
    return {'active': r['plugin'], 'when': r['when'], 'plugin': r['plugin'], 'changed': r['changed'], 'new': r['new'],
            'size': r['size']}


_IN_HAND = 'Those are the edits in hand in this Skyforge (another page may show them), not a copy left from an earlier run.'


def recover(body):
    """Bring last time's unsaved edits back (keep) or throw them away. Edits to forms that aren't loaded now are
    left out, and said."""
    global ED
    if not _from_earlier_run():
        return {'error': _IN_HAND, 'edits': ED.summary()}
    _recovery_waiting[0] = False
    with open(RECOVERY, encoding='utf-8') as f:
        d = json.load(f)
    # (the copy as it was, kept before anything can write over it: once, things placed in a new interior were left
    # out here and the copy written over, and they were gone; 28 Nov 2026)
    os.makedirs(home.BACKUPS, exist_ok=True)
    _rec_copy(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-found.json')))
    if not body.get('keep'):
        # (thrown away, but kept in backups/ all the same: a click can be a mistake)
        os.makedirs(home.BACKUPS, exist_ok=True)
        _rec_copy(RECOVERY, os.path.join(home.BACKUPS, time.strftime('recovery-%Y%m%d-%H%M%S-thrown.json')), move=True)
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
    gone = []
    for k in list(got.refs):
        try:
            if GD.from_key(k) not in GD.ref_cell:
                raise KeyError(k)
        except (KeyError, ValueError):
            del got.refs[k]
            gone.append(k)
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
            gone.append(k)
            lost += 1
    # (the Undo steps kept with it come back as steps on one that takes everything back: each session's Group
    # survives a restart. That first step names every key now, ground and records too: it had named only placed
    # things, so undoing it left records and ground changed)
    got.restore_steps(label, d.get('steps'), gone)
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
    """{when, plugin, load, changed, new, size} of a kept copy, from its first bytes and the counts kept beside it; a
    small copy without them is read whole (once a version of the file), a big one says its size instead (changed -1)."""
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        if key not in _REC_SEEN:
            d = _rec_head(path)
            counts = _rec_counts(path)
            if counts is None and st.st_size < RECOVERY_BIG:
                with open(path, encoding='utf-8') as f:
                    counts = _edits_counts(json.load(f)['edits'])
            load = d.get('load') or {}
            _REC_SEEN[key] = dict(counts or {'changed': -1, 'new': -1}, when=d.get('when') or st.st_mtime,
                                  load=d.get('load'), plugin=d.get('active') or load.get('new_name'),
                                  size=st.st_size)
        return _REC_SEEN[key]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def recoveries(limit=12):
    """Unsaved work kept on disk, newest first: [{id, when, plugin, changed, new, last}]. The session's own live copy
    isn't one (it's the work in hand)."""
    out = []
    if _from_earlier_run():
        s = _recovery_summary(RECOVERY)
        if s and s['changed'] + s['new']:      # (-1 -1: a big copy, its counts not known yet: listed)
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
    return [{k: r[k] for k in ('id', 'when', 'plugin', 'changed', 'new', 'last', 'thrown', 'size')} for r in out]


def _recovery_path(rid):
    _rec_follow()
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
    if body.get('forget'):
        # (a thrown-away copy taken off the list, or all of them: a tester, 3 Dec 2026, "is there no way to clear
        # these". Renamed '-forgotten' in backups/, so it's still there by hand, never deleted)
        rids = [r['id'] for r in recoveries() if r['thrown']] if body.get('id') == '*' else [body.get('id')]
        for r in rids:
            if r and _THROWN.match(r) and os.path.exists(os.path.join(home.BACKUPS, r)):
                _rec_copy(os.path.join(home.BACKUPS, r), os.path.join(home.BACKUPS, r[:-len('-thrown.json')] + '-forgotten.json'), move=True)
        return {'edits': ED.summary(), 'recoveries': recoveries()}
    rid = body.get('id')
    path = _recovery_path(rid)
    if rid == 'recovery.json' and not _from_earlier_run():
        # (this run's own copy: answered already from another page, or the live work's. Never thrown away from here)
        return {'error': _IN_HAND, 'answered': True, 'edits': ED.summary(), 'recoveries': recoveries()}
    if not body.get('keep'):
        if not _THROWN.match(rid or ''):           # (thrown away already: it stays as it is)
            _rec_copy(path, _aside_name('-thrown'), move=True)
        if rid == 'recovery.json':
            _recovery_waiting[0] = False
        return {'edits': ED.summary(), 'recoveries': recoveries()}
    if prefabs.main_edits(ED):
        return {'error': 'unsaved', 'edits': ED.summary()}
    s = _recovery_summary(path) or {}
    need = _recovery_needs(s.get('load'))
    if need and not body.get('here'):
        if rid == 'recovery.json':
            # (loading writes a fresh copy of its own: last time's is set aside first, under the name the page then
            # asks for)
            aside = _aside_name()
            _rec_copy(RECOVERY, aside, move=True)
            _recovery_waiting[0] = False
            rid = os.path.basename(aside)
        return {'load': need, 'id': rid}
    if rid != 'recovery.json':
        # (last time's copy, still unanswered, is set aside first: it stays on the list, never written over)
        if _recovery_waiting[0] and os.path.exists(RECOVERY):
            _rec_copy(RECOVERY, _aside_name(), move=True)
        _rec_copy(path, RECOVERY, move=True)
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
                           'load': _recovery_load(), 'edits': ed.to_json(), 'steps': ed.steps_json()}, None)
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


def _save_failed():
    """A Save that didn't happen (the file held, a check refused it): the file is open again, Skyforge isn't busy any
    more, and the lists made after a load (which stopped when the file was let go) are made again in the background."""
    STATE.update(saving=False, loading=False)
    if GD is not None:
        threading.Thread(target=_after_load_steps, args=(GD,), daemon=True).start()


def save(body):
    """Write the edits into the active file (a new one named in body when there's none), then load the game again
    with it. The page's edits start empty after.

    Save As (body['as']): the active file as it now is plus the edits, written under a new name; the old file is
    left as it was and the new one takes its place in what's loaded."""
    global ED
    if body.get('as'):
        return save_as(body)
    global NEW_NAME
    bad = assets.faults(ED.meta.get('$assets'))         # (a mesh the game would choke on: nothing is written)
    if bad:
        raise espwrite.CantSave('%s: %s. Nothing was saved.' % bad[0])
    try:
        over_list = ground_overridden(unsaved=True)     # (before: the edits are gone after Save)
        over = overridden_said(over_list)
    except Exception:
        over_list, over = [], []
    try:
        gaps = ground_gaps(unsaved=True)
    except Exception:
        gaps = []
    name = ACTIVE or (body.get('name') or '').strip() or NEW_NAME
    if not name:
        raise espwrite.CantSave('Name the new plugin to save into.')
    light_new = not ACTIVE and not body.get('name') and NEW_LIGHT
    if not name.lower().endswith(('.esp', '.esl', '.esm')):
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
    w.largerefs = largerefserve.for_save()
    w.build()
    # (busy from before the file is let go: requests in the meantime are told to wait, not read a closed file, and the
    # lists made after a load stop rather than crash)
    STATE.update(saving=True, loading=True)
    if low in GD.names:                 # (Windows won't replace a file that's open: let go of it first)
        GD.plugins[GD.names.index(low)].close()
    if new_mod:
        mo2.new_mod_folder(LOADOUT, name)
    try:
        got = _finish(w)
    except Exception:
        # (not saved: the file is as it was, so it's opened again. Left closed, every later read failed ("mmap closed
        # or invalid", "Still loading the game: try again") until Skyforge was restarted: a tester, 5 Dec 2026)
        if low in GD.names:
            GD.plugins[GD.names.index(low)].reopen()
        _save_failed()
        raise
    STATE['saving'] = False
    got['meshes'], mesh_warn = madeforms.write_meshes(ED.records, data_dir)
    got['imported'] = assets.write_files(ED.meta.get('$assets'), data_dir, mesh_warn)   # (models and textures imported)
    got['flow'] = waterflow.write_files(ED.meta.get('$flow'), data_dir, name, mesh_warn)   # (water flow maps painted)
    if mesh_warn:
        got['warnings'] = list(got.get('warnings') or []) + mesh_warn
    if over:
        got['warnings'] = list(got.get('warnings') or []) + over
        got['overridden'] = [o['plugin'] for o in over_list]       # (the page offers "Load mine after …")
    if gaps:
        got['warnings'] = list(got.get('warnings') or []) + gaps_said(gaps)
        got['gaps'] = len(gaps)                                     # (the page offers "Join the edges")
    if new_mod:
        got['mo2'] = {'mod': os.path.basename(new_mod), 'profile': LOADOUT.title, 'lists_backup': mo2.list_mod(LOADOUT, new_mod, name)}
    NEW_NAME = None
    loaded = patchserve.after_save([fname(i) for i in range(len(GD.plugins))], ED)   # (less any plugin merged in)
    if name not in loaded:
        loaded.append(name)
    _remember_keys(w, name, ED.next)
    ED = edits.Edits()
    keep_recovery()
    STATE['loading'] = True
    threading.Thread(target=load, args=(loaded, name), daemon=True).start()
    # (where each new place went: the page opens it again by its lasting key)
    got['places'] = {k: '%s:%06X' % (name, f & 0xFFFFFF) for k, f in w.place_fid.items()}
    SAVED_PLACES.update(got['places'])
    # (and each thing placed since the last Save: its '+…' key is gone after it, so the page renames what it keeps
    # by key (groups): a tester's "Not found: +0008F8" after saving)
    got['things'] = {k: '%s:%06X' % (name, f & 0xFFFFFF) for k, f in (getattr(w, 'made', None) or {}).items()
                     if k.startswith('+') and not k.startswith(('+C', '+R'))}
    return dict(got, active=name)


def _remember_keys(w, name, next_used):
    """Every stand-in this Save gave a form ID (things placed, records, places), kept with its saved key, so a
    stand-in still held by an agent or the page is translated later instead of naming nothing, or something else
    (savedkeys.py)."""
    key = lambda f: '%s:%06X' % (name, f & 0xFFFFFF)
    m = {}
    for k, f in (getattr(w, 'made', None) or {}).items():
        if k.startswith('+') and f:
            m[k] = key(f)
    for k, f in (getattr(w, 'new_records', None) or {}).items():
        if f:
            m[k] = key(f)
    for k, f in (getattr(w, 'place_fid', None) or {}).items():
        if f:
            m[k] = key(f)
    try:
        savedkeys.remember(m, next_used)
    except Exception as e:                       # (never a reason for a Save to fail)
        print('saved keys not kept: %s' % e, file=sys.stderr)


def keys_live(k):
    """Whether a stand-in is among the unsaved edits (then it is never translated)."""
    return ED.get(k) is not None or ('%' + k) in ED.records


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
    if not name.lower().endswith(('.esp', '.esl', '.esm')):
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
    w.largerefs = largerefserve.for_save()
    w.build()
    low = ACTIVE.lower()
    STATE.update(saving=True, loading=True)         # (busy before the file is let go: see save)
    GD.plugins[GD.names.index(low)].close()
    if new_mod:
        mo2.new_mod_folder(LOADOUT, new)
    shutil.copy2(old_path, keep)
    try:
        got = _finish(w)
        shutil.copy2(old_path, new_path)            # (the new file: the old one with the edits)
    except Exception:
        if os.path.exists(keep):
            home.replace(keep, old_path)
        GD.plugins[GD.names.index(low)].reopen()      # (not saved: the old file, open again)
        _save_failed()
        raise
    finally:
        if os.path.exists(keep):
            home.replace(keep, old_path)              # (the old one exactly as it was)
    STATE['saving'] = False
    # (into a folder of its own, through MO2: the scripts it names that sat beside the old one go along)
    try:
        got['scripts_copied'] = scripts.carry(release.summary(new_dir, new)['scripts'], os.path.dirname(old_path), new_dir)
    except (OSError, ValueError) as e:
        got['warnings'] = list(got.get('warnings') or []) + ['Its scripts weren\'t copied beside it: %s' % e]
    if new_mod:
        got['mo2'] = {'mod': os.path.basename(new_mod), 'profile': LOADOUT.title, 'lists_backup': mo2.list_mod(LOADOUT, new_mod, new)}
    loaded = patchserve.after_save([new if fname(i).lower() == low else fname(i) for i in range(len(GD.plugins))], ED)
    _remember_keys(w, new, ED.next)
    ED = edits.Edits()
    keep_recovery()
    STATE['loading'] = True
    threading.Thread(target=load, args=(loaded, new), daemon=True).start()
    got.update(active=new, path=new_path, backup=None,
               places={k: '%s:%06X' % (new, f & 0xFFFFFF) for k, f in w.place_fid.items()},
               things={k: '%s:%06X' % (new, f & 0xFFFFFF) for k, f in (getattr(w, 'made', None) or {}).items()
                       if k.startswith('+') and not k.startswith(('+C', '+R'))})
    return got


def play_with_choices():
    """What Play can start with: the game as installed, or each MO2 profile found (its mods laid over the game by
    usvfs, MO2 itself not needed), each with the programs that instance has (SKSE, the game…); and what's chosen.
    Default: the profile being worked in, else the instance's own selected profile, with SKSE when it's there."""
    import vfsplay
    out = [{'id': 'game', 'title': 'The game as installed', 'exes': []}]
    selected = []                           # (each instance's own selected profile, the default after the one in use)
    for inst in mo2.find_instances():
        if not inst.is_skyrim:
            continue
        exes = [e['title'] for e in vfsplay.executables(inst) if e['binary'].lower().endswith('.exe')]
        for prof in inst.profiles():
            cid = 'mo2|%s|%s' % (inst.folder, prof)
            out.append({'id': cid, 'title': 'MO2: %s › %s' % (inst.name, prof), 'exes': exes,
                        'usvfs': bool(vfsplay.find_usvfs(inst))})
            if prof == inst.selected:
                selected.append(cid)
    saved = _settings().get('play_with') or {}
    ids = {c['id'] for c in out}
    chosen = saved.get('id') if saved.get('id') in ids else None
    if chosen is None:
        # (what's worked in: an MO2 profile = that profile; extra data folders = the game with them laid in, as
        # chosen in File › Data; plain Data = the MO2 instance's own selected profile when there is one)
        here = 'mo2|%s|%s' % (LOADOUT.instance.folder, LOADOUT.profile) if LOADOUT and LOADOUT.kind == 'mo2' else None
        if LOADOUT and LOADOUT.kind == 'folders':
            chosen = 'game'
        else:
            chosen = here if here in ids else (selected[0] if selected else 'game')
    c = next(x for x in out if x['id'] == chosen)
    exe = saved.get('exe') if saved.get('id') == chosen and saved.get('exe') in c['exes'] else None
    if exe is None and c['exes']:
        exe = next((t for t in c['exes'] if 'skse' in t.lower()), c['exes'][0])
    # (Screen: where the game's window is put once it shows (gamewindow.py); None = where Skyrim puts it, the main one)
    import gamewindow
    scr = gamewindow.screens()
    m = gamewindow.find_screen(_settings().get('play_screen'))
    return {'choices': out, 'chosen': chosen, 'exe': exe, 'screen': m['name'] if m else '',
            'screens': [{'name': x['name'], 'title': gamewindow.title(x), 'primary': x['primary']} for x in scr]}


def play_with_set(body):
    s = _settings()
    s['play_with'] = {'id': body.get('id') or 'game', 'exe': body.get('exe')}
    if 'screen' in body:
        import gamewindow
        m = next((x for x in gamewindow.screens() if x['name'] == body.get('screen')), None)
        s['play_screen'] = {k: m[k] for k in ('name', 'x', 'y', 'w', 'h')} if m and not m['primary'] else None
    home.write_json(home.SETTINGS, s)
    return play_with_choices()


def _play_mo2():
    """(Loadout, executable) when Play starts through an MO2 profile's layers, else None."""
    import vfsplay
    w = play_with_choices()
    if not w['chosen'].startswith('mo2|'):
        return None
    _m, folder, prof = w['chosen'].split('|', 2)
    lo = mo2.open_loadout(folder, prof)
    exe = next((e for e in vfsplay.executables(lo.instance) if e['title'] == w['exe']), None)
    return lo, exe


def play_how():
    """How Play here would start Skyrim, in a sentence, without starting it (the Play button's tooltip; a tester, 30 Nov
    2026: "is it possible to make it launch with SKSE instead?" then "it doesn't load any of my mods"): SKSE or not
    and why not, and that mods kept in Mod Organizer 2 are only there when MO2 starts the game."""
    try:
        through = _play_mo2()
    except (OSError, ValueError) as e:
        return {'how': None, 'say': str(e)}
    if through is not None:
        lo, exe = through
        if not exe:
            return {'how': None, 'say': 'Choose the program to start in Play options (%s has none set up).' % lo.title}
        import vfsplay
        if vfsplay.find_usvfs(lo.instance):
            roots = len(vfsplay.root_folders(lo))
            rb = (' Root Builder\'s Root folders (%d mod%s) go beside SkyrimSE.exe for the run: programs and libraries '
                  'linked there, taken away again when the game closes.' % (roots, '' if roots == 1 else 's')) if roots else ''
            return {'how': 'mo2', 'say': 'Starts %s with %s: its mods laid over the game as MO2 does, MO2 itself not '
                                         'opened.%s' % (exe['title'], lo.title, rb)}
        return {'how': 'mo2', 'say': 'Starts %s with %s, through Mod Organizer 2 itself (MO2 must be closed first; its '
                                     'small window shows while you play).' % (exe['title'], lo.title)}
    d = gamedata.find_data_dir()
    if not d:
        return {'how': None, 'say': ''}
    try:
        how, _cmd, why = playtest.launch_plan(playtest.game_dir(d), d)
    except playtest.CantPlay as e:
        return {'how': None, 'say': str(e)}
    say = {'skse': 'Starts Skyrim through SKSE.',
           'exe': 'Starts Skyrim directly (%s).' % why}.get(how) or \
        ('Starts Skyrim through Steam, without SKSE: %s.' % why if why else 'Starts Skyrim through Steam.')
    try:
        mo2_here = bool(mo2.choices()) and not mo2.under_mo2()
    except Exception:
        mo2_here = False
    if mo2_here:
        say += ' Your Mod Organizer 2 mods aren\'t loaded this way: choose a profile in Play options › Start with.'
    return {'how': how, 'say': say}


SAVED_PLACES = {}       # {'+C…' key: its key in the plugin}, from every Save this run


def play(body, unsaved=None):
    """Play here (at a point of the open cell, maybe giving an item), or Open in game. Edits not saved yet are played
    from a test copy (the play plugin); the active file stays as it was saved."""
    lay = None
    # (Play's "Start with" (play_with_choices): an MO2 profile's mods laid over the game by usvfs, MO2 not needed,
    # whatever Skyforge has loaded for editing; or the game as installed)
    through = _play_mo2()
    if through is None and LOADOUT and LOADOUT.kind == 'mo2' and not hostos.windows():
        # (Linux, an MO2 profile loaded from its folder: Skyforge can't lay MO2's mods over the game there, and the
        # game as installed would start without them, the plugin's masters among them)
        raise playtest.CantPlay('Play here through a Mod Organizer 2 profile works on Windows only: start the game '
                                'from MO2 to play with its mods.')
    if through is None and LOADOUT and LOADOUT.kind == 'folders':
        # (the game sees only Data: the folders are laid into it for this one game, read afresh so a plugin saved
        # into one since File › Data loaded comes too; taken away when the game closes)
        lay = datafolders.reopen(LOADOUT.spec())
    data_dir = gamedata.find_data_dir()
    cell = p = None
    if body.get('mode') == 'here':
        p = [float(v) for v in body['p']]
        if body['cell'].startswith('+C') and body['cell'].split('|')[0] not in ED.places and body['cell'] in SAVED_PLACES:
            # (a page still on a new place's old key after Save had opened it again: a tester, 7 Dec 2026, got "Save
            # first to play in a new worldspace" for an interior just saved)
            body = dict(body, cell=SAVED_PLACES[body['cell']])
        if body['cell'].startswith('+C'):
            if body['cell'].split('|')[0] not in ED.places:
                raise playtest.CantPlay("That place isn't among your edits any more (Undo or Save took it away): open it "
                                        "again from Cell View, then Play here.")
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
        if through is not None:
            lo, exe = through
            # (the owner's wish from the start, 30 Nov 2026: the profile's mods with MO2 neither opened nor needed:
            # Skyforge lays them over the game itself with MO2's own library (start_vfs). MO2's own start (start_mo2,
            # its small window shows) only when that library isn't there)
            import vfsplay
            starter = playtest.start_vfs if vfsplay.find_usvfs(lo.instance) else playtest.start_mo2
            got = starter(GD, data_dir, lo, exe, ACTIVE, plugin_path(ACTIVE) if ACTIVE else None,
                          body.get('mode', 'here'), cell, p, give, body.get('options'), (unsaved if unsaved is not None else ED) or None)
        else:
            got = playtest.start(GD, data_dir, ACTIVE, body.get('mode', 'here'), cell, p, give, body.get('options'),
                                 (unsaved if unsaved is not None else ED) or None, lay=lay)
        # (every run watched: how long it lived, and a crash log written meanwhile, read for the page: crashserve.py)
        plugin_dirs = [os.path.join(data_dir, 'SKSE', 'Plugins')]
        src = through[0] if through is not None else (lay or LOADOUT)
        try:
            plugin_dirs += [os.path.join(f, 'SKSE', 'Plugins') for _n, f in src.layers()] if src is not None else []
        except Exception:
            pass
        playtest.watch_run(data_dir, plugin_dirs, ACTIVE, got.get('via') or '')
        import gamewindow
        gamewindow.follow(_settings().get('play_screen'))     # (Play options › Screen: the window put there once it shows)
    try:
        over_list = ground_overridden(unsaved=False)         # (unsaved ground loads last: it wins)
        over = overridden_said(over_list, playing=True)
    except Exception:
        over_list, over = [], []
    try:
        gaps = ground_gaps(unsaved=True)
    except Exception:
        gaps = []
    return dict(got, play=dict(playtest.STATE), warnings=list(got.get('warnings') or []) + over + gaps_said(gaps),
                overridden=[o['plugin'] for o in over_list], gaps=len(gaps))


_KIND_NAMES = dict({t: lab for _g, kinds in OBJECT_TREE for lab, t in kinds},
                   INFO='Dialogue Response', NAVI='Navmesh Info', IDLM='Idle Marker', LSCR='Load Screen')


# ---------- HTTP ----------

GONE = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)    # (the page dropped a request)


patchserve.bind(sys.modules[__name__])     # (after changes_list / changes_drop, which it adds to)
merchants.bind(sys.modules[__name__])      # (after _rfid / _rkey / _rec_name, which it adds to)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def send(self, body, ctype='application/json', code=200, cache=False, headers=None):
        moved, self._moved = getattr(self, '_moved', None), None
        if moved and isinstance(body, dict):
            body = dict(body, keys_moved=dict(moved, note='These keys were saved since they were handed out: use the '
                                                         'saved keys from now on.'))
        if not isinstance(body, (bytes, bytearray)):
            try:
                body = json.dumps(body, allow_nan=False).encode()
            except ValueError:
                # (NaN or Infinity somewhere: JSON has no such numbers and the page refuses the whole answer (a mesh
                # with one NaN left a Whiterun building out of the view, 1 Dec 2026); sent as 0 instead)
                body = json.dumps(_finite(body), allow_nan=False).encode()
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
        edits.who_is(urllib.parse.unquote(self.headers.get('X-Skyforge-Agent') or '')[:40] or None)   # (whose steps)
        # (a stand-in key saved since it was handed out is read as its saved key, and the answer says so: savedkeys.py)
        q, self._moved = savedkeys.translate(q, keys_live)
        if u.path == '/mcp':                       # (coding agents: mcpserver.py, off until Edit > Coding agents)
            return mcpserver.http(self, sys.modules[__name__], 'GET')
        try:
            if u.path == '/api/mcp':
                return self.send(mcpserver.status(self.server.server_address[1]))
            if u.path in chatserve.GET:             # (Agent chat: outside the lock, the loop runs in its own thread)
                try:
                    return self.send(chatserve.GET[u.path](q))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path in liveserve.GET:             # (Live link: the game's long poll waits here, so never under the lock)
                try:
                    return self.send(liveserve.GET[u.path](q))
                except PermissionError as e:
                    return self.send({'error': str(e)}, code=403)
            if u.path == '/api/agents':             # (what agents did since n: the window follows, web/agents.js)
                return self.send(mcpserver.activity(int(q.get('since') or 0), int(q['log']) if q.get('log') else None))
            if u.path in ('/', '/index.html'):
                return self.file(os.path.join(WEB, 'index.html'))
            if u.path.startswith('/web/'):
                p = os.path.normpath(os.path.join(WEB, u.path[5:]))
                if not p.startswith(WEB) or not os.path.isfile(p):
                    return self.send({'error': 'not found'}, code=404)
                return self.file(p)
            if u.path == '/api/pagestate':         # (the page's settings, outside the lock: asked as the page starts)
                return self.send(page_state())
            if u.path == '/api/state':
                return self.send(state())
            if u.path == '/api/lod/minsize':        # (World › Generate LOD's smallest sizes drawn far off)
                lodserve.S_SRV[0] = sys.modules[__name__]
                return self.send(lodserve.min_sizes_get(q))
            if u.path == '/api/lod/progress':       # (World > Generate LOD: how far it is; lodserve.py)
                return self.send(lodserve.PROGRESS)
            if u.path == '/api/jobs':               # (long jobs running and their time left, measured: jobs.py)
                import jobs
                return self.send({'jobs': jobs.running()})
            if u.path == '/api/saves':
                return self.send(playtest.saves())
            if u.path == '/api/playhow':           # (how Play here would start Skyrim: read only, never starts it)
                return self.send(play_how())
            if u.path == '/api/playwith':           # (Play options › Start with: the choices and what's chosen)
                return self.send(play_with_choices())
            if u.path == '/api/data':
                return self.send({'files': data_files(gamedata.find_data_dir()), 'plugins_txt': plugins_txt_path(),
                                  'source': source_summary()})
            if u.path == '/api/loadorder' and source_choice() and 'folders' in source_choice():
                # (extra folders: still the game's plugins.txt, with the folders' plugins in it too)
                lo = LOADOUT if LOADOUT and LOADOUT.kind == 'folders' else current_loadout()
                return self.send(loadorder.read(gamedata.find_data_dir(), ACTIVE, lo))
            if u.path == '/api/loadorder' and source_choice():
                # (through MO2 the load order is the profile's: read and written there (loadorder.write_mo2), not the
                # game's plugins.txt, which MO2 writes over when it starts the game)
                lo = LOADOUT if LOADOUT and LOADOUT.kind == 'mo2' else current_loadout()
                if lo is None or getattr(lo, 'kind', '') != 'mo2':
                    return self.send({'error': 'The MO2 profile chosen in File › Data can\'t be read.'}, code=400)
                got = loadorder.read(gamedata.find_data_dir(), ACTIVE, lo)
                got.update(mo2=lo.title, busy=loadorder.mo2_busy(lo), path=lo.folder, backups=len(loadorder.mo2_backups(lo)))
                return self.send(got)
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
            if u.path in ('/api/mesh', '/api/file', '/api/collision', '/api/model/shapes', '/api/model/graph'):
                gd = GD
                try:
                    got, kind = asset_answer(u.path, q['path'], gd, q.get('pose'), q.get('plain') == '1',
                                             int(q['max']) if q.get('max', '').isdigit() else None)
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
            if u.path == '/api/plugin/split/layout':   # (Split and Save a part: every row, with areas; unlocked too)
                import fileserve as _fs
                gd = GD
                got = _fs.split_layout(q)
                if GD is not gd:
                    return self.send({'error': 'Still loading the game.'}, code=503)
                return self.send(got)
            if u.path == '/api/plugin/cell':         # (one cell's own things in the saved plugin: the same, unlocked)
                gd = GD
                got = plugin_cell(q['cell'])
                if GD is not gd:
                    return self.send({'error': 'Still loading the game.'}, code=503)
                return self.send(got)
            if u.path == '/api/thumb':              # (the shelf's pictures, kept on disk: shelfserve.py; no lock)
                got = shelfserve.thumb_get(q)
                return self.send(got, 'image/png', cache=True) if got else self.send({'error': 'not drawn yet'}, code=404)
            if u.path == '/api/checkmod/warm':      # (the load order's editor IDs gathered ahead, in the background)
                return self.send(checkmod.warm())
            with _lock:
                if u.path in views.GET:
                    return self.send(views.GET[u.path](q))
                if u.path in merchants.GET:
                    return self.send(merchants.GET[u.path](q))
                if u.path in gameplay.GET:
                    return self.send(gameplay.GET[u.path](q))
                if u.path in shelfserve.GET:
                    return self.send(shelfserve.GET[u.path](q))
                if u.path in modelserve.GET:
                    return self.send(modelserve.GET[u.path](q))
                if u.path in modelimport.GET:
                    return self.send(modelimport.GET[u.path](q))
                if u.path in patchserve.GET:
                    return self.send(patchserve.GET[u.path](q))
                if u.path in checkmod.GET:
                    return self.send(checkmod.GET[u.path](q))
                if u.path in faceserve.GET:
                    try:
                        return self.send(faceserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in checkserve.GET:
                    return self.send(checkserve.GET[u.path](q))
                if u.path in farserve.GET:
                    return self.send(farserve.GET[u.path](q))
                if u.path in buildremove.GET:
                    try:
                        return self.send(buildremove.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in spotserve.GET:
                    try:
                        return self.send(spotserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in insidecheck.GET:
                    try:
                        return self.send(insidecheck.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in landserve.GET:
                    try:
                        return self.send(landserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in textserve.GET:
                    try:
                        return self.send(textserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path.startswith('/api/ck/'):          # (the CK's Character / Gameplay reports: ckreports.py)
                    sc = q.get('scope', 'active')
                    try:
                        if u.path == '/api/ck/neutral':
                            return self.send(ckreports.neutral_dialogue(sc))
                        if u.path == '/api/ck/voicetotals':
                            return self.send(ckreports.voice_totals(sc))
                        if u.path == '/api/ck/idles':
                            return self.send(ckreports.idle_tree())
                        if u.path == '/api/ck/camerapaths':
                            return self.send(ckreports.camera_tree())
                        if u.path in ('/api/ck/relationships', '/api/ck/scenescripts'):
                            data, fname = (ckreports.relationships_csv(sc) if u.path == '/api/ck/relationships'
                                           else ckreports.scene_scripts(sc, q.get('quest') or None))
                            kind = 'text/csv; charset=utf-8' if fname.endswith('.csv') else 'text/plain; charset=utf-8'
                            return self.send(data, kind, headers={'X-File-Name': fname,
                                             'Content-Disposition': 'attachment; filename="%s"' % fname})
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/findtext/export':
                    try:
                        data, fname = textserve.export_dialogue(q)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    return self.send(data, 'text/tab-separated-values; charset=utf-8', headers={'X-File-Name': fname,
                                     'Content-Disposition': 'attachment; filename="%s"' % fname})
                if u.path == '/api/voice/file':
                    try:
                        got = textserve.voice_export(q)
                    except (KeyError, ValueError) as e:
                        return self.send({'error': str(e) or 'Not loaded.'}, code=400)
                    if not got:
                        return self.send({'error': 'The game has no voice file for that line.'}, code=404)
                    data, fname = got
                    return self.send(data, 'application/octet-stream', headers={'X-File-Name': fname,
                                     'Content-Disposition': 'attachment; filename="%s"' % fname})
                if u.path in flowserve.GET:
                    try:
                        return self.send(flowserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in basicserve.GET:
                    return self.send(basicserve.GET[u.path](q))
                if u.path in lineserve.GET:
                    return self.send(lineserve.GET[u.path](q))
                if u.path in largerefserve.GET:
                    try:
                        return self.send(largerefserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in changeserve.GET:
                    try:
                        return self.send(changeserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/text/export':
                    try:
                        data, fname = textimport.export(q.get('kind', ''), q.get('scope') == 'all')
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    return self.send(data, 'text/tab-separated-values; charset=utf-8', headers={'X-File-Name': fname,
                                     'Content-Disposition': 'attachment; filename="%s"' % fname})
                if u.path in blockserve.GET:
                    try:
                        return self.send(blockserve.GET[u.path](q))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in farland.GET:
                    try:
                        return self.send(farland.GET[u.path](q))
                    except (KeyError, ValueError) as e:
                        return self.send({'error': str(e) or 'Not loaded.'}, code=400)
                if u.path == '/api/worlds':
                    return self.send(worlds())
                if u.path == '/api/places/find':
                    return self.send(recordserve.places_find(q))
                if u.path == '/api/cells':
                    return self.send(cells(q.get('world')))
                if u.path == '/api/cell':
                    return self.send(cell(q['id']))
                if u.path == '/api/objects':
                    return self.send(object_tree())
                if u.path == '/api/quest/variables':
                    return self.send(scriptserve.quest_variables(q['key']))
                if u.path == '/api/vmad':
                    return self.send(vmad_get(q['key']))
                if u.path == '/api/refprops':
                    return self.send(ref_props(q['key']))
                if u.path == '/api/ref/cell':
                    return self.send(ref_cell(q['key']))
                if u.path == '/api/ragdoll':
                    return self.send(ragdoll_def(q['key']))
                if u.path == '/api/waterflow':
                    return self.send(waterflow_get(q["world"], [c for c in q.get("cells", "").split(";") if c]))
                if u.path == '/api/storymanager':
                    return self.send(story_tree())
                if u.path in ('/api/vary/source', '/api/vary/families'):
                    try:
                        return self.send(varyserve.source(q['key']) if u.path.endswith('source') else varyserve.families())
                    except (ValueError, FileNotFoundError, nif.NifError) as e:
                        return self.send({'error': str(e)}, code=400)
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
                if u.path == '/api/navmesh/check':
                    return self.send(navmesh_check(q['cell']))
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
                if u.path == '/api/voice/names':
                    return self.send(voice_names(q.get('info', '')))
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
                if u.path == '/api/dungeon/holes':
                    try:
                        with _lock:
                            return self.send(dungeon_holes(q['cell'], q.get('back', '1') not in ('0', 'false')))
                    except (ValueError, KeyError) as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon/style_check':
                    try:
                        with _lock:
                            return self.send(dungeon_style_check(q['style'], q.get('piece')))
                    except (ValueError, KeyError) as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/wip':
                    return self.send(wip_list())
                if u.path == '/api/scatter/inside':
                    return self.send(scatter_inside(q.get('cell', '')))
                if u.path == '/api/scatter/feet':
                    return self.send(scatter_feet([k for k in q.get('keys', '').split(',') if k]))
                if u.path == '/api/texreport':
                    return self.send(viewserve.texture_report([x for x in q.get('paths', '').split(';') if x]))
                if u.path == '/api/decals':
                    return self.send(decals())
                if u.path == '/api/dress':
                    return self.send(dress_info(q.get('cell', ''), q.get('key', '')))
                if u.path in exteriorserve.GET:
                    return self.send(exteriorserve.GET[u.path](q))
                if u.path in buildingserve.GET:
                    return self.send(buildingserve.GET[u.path](q))
                if u.path in layoutserve.GET:
                    return self.send(layoutserve.GET[u.path](q))
                if u.path in templeserve.GET:
                    return self.send(templeserve.GET[u.path](q))
                if u.path in reliefserve.GET:
                    return self.send(reliefserve.GET[u.path](q))
                if u.path in crashserve.GET:
                    return self.send(crashserve.GET[u.path](q))
                if u.path in findcrashserve.GET:
                    return self.send(findcrashserve.GET[u.path](q))
                if u.path in packages.GET:
                    return self.send(packages.GET[u.path](q))
                if u.path in worlddressserve.GET:
                    return self.send(worlddressserve.GET[u.path](q))
                if u.path in navjob.GET:
                    return self.send(navjob.GET[u.path](q))
                if u.path == '/api/furnish/kinds':
                    at = [float(v) for v in q['at'].split(',')] if q.get('at') else None
                    return self.send(furnish_kinds(q.get('cell', ''), at))
                if u.path == '/api/file/recent':
                    return self.send(file_recent())
                if u.path == '/api/file/versions':
                    return self.send(file_versions())
                if u.path == '/api/meshes':
                    return self.send(mesh_find(q.get('q', '')))
                if u.path == '/api/find':
                    return self.send(find_records(q.get('q', ''), [t for t in q.get('types', '').split(',') if t] or None,
                                                  int(q.get('limit') or 60), q.get('from', '')))
                if u.path == '/api/records':
                    return self.send(records(q['type'], q.get('q', ''), src=q.get('from', '')))
                if u.path == '/api/record':
                    return self.send(record(q['key']))
                if u.path == '/api/cell/props':
                    return self.send(cell_props(q['id']))
                if u.path == '/api/world/props':
                    return self.send(world_props(q['id']))
                if u.path == '/api/grass':
                    return self.send(grass_of([k for k in q.get('ltex', '').split(';') if k]))
                if u.path == '/api/sky':
                    return self.send(sky_here(q['world'], q.get('x', 0), q.get('y', 0), q.get('first') or None))
                if u.path == '/api/weather/uses':
                    return self.send(weather_uses(q['key']))
                if u.path == '/api/cellinfo':
                    return self.send(place_info(q['id']))
                if u.path == '/api/landtex':
                    return self.send(land_textures())
                if u.path == '/api/land/swaps':
                    return self.send(ground_swaps(q['world']))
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
                got = palettes.get(sys.modules[__name__], u.path, q)
                if got is not None:
                    return self.send(got)
                got = takeapart.get(sys.modules[__name__], u.path, q)
                if got is not None:
                    return self.send(got)
                if u.path == '/api/actor':
                    if q['key'] not in _actors:
                        try:
                            _actors[q['key']] = actors.parts(GD, _base_fid(q['key']))     # (a new record: drawn as the one it copies)
                        except Exception as e:
                            _actors[q['key']] = {'parts': [], 'scale': 1.0, 'error': str(e)}
                    return self.send(actor_now(_actors[q['key']]))
            return self.send({'error': 'unknown ' + u.path}, code=404)
        except GONE:
            return              # (the page dropped the request: no answer, nothing to log)
        except Exception as e:
            if _gone_key(e):
                # (something since taken away (Undo, a recovery): the page's panel still showed it; answered "not
                # found" in a line, not a stack of KeyError tracebacks in the log)
                print('GET %s: %s is gone' % (u.path, e.args[0]), flush=True)
                return self.send({'error': 'Not found: %s (taken away since)' % e.args[0], 'gone': True}, code=404)
            if _closed_file(e):         # (read while Save had the file let go: the page asks again; one line, no stack)
                print('GET %s: waited for the reload after Save' % u.path, flush=True)
                return self.send({'error': 'Still loading the game: try again in a moment.'}, code=503)
            if isinstance(e, ValueError) and not isinstance(e, (UnicodeError, KeyError)) and str(e):
                print('%s %s: %s' % (self.command, u.path, e), flush=True)     # (a refusal in words: one line, no stack)
            else:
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
        body, self._moved = savedkeys.translate(body, keys_live)
        edits.who_is(urllib.parse.unquote(self.headers.get('X-Skyforge-Agent') or '')[:40] or None)   # (whose steps)
        try:
            if prefabs.WS and u.path in prefabs.BLOCKED:
                return self.send({'error': 'The prefab "%s" is open: close it first (Close on its bar).' % prefabs.WS['name']}, code=400)
            if u.path == '/api/pagestate':
                return self.send(page_state_set(body))
            if u.path in liveserve.POST:            # (Live link: the game's reports carry its key; the page's switch and
                origin = self.headers.get('Origin')  # sends are refused from other web pages, as /api/mcp)
                if origin and not re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', origin):
                    return self.send({'error': 'Refused.'}, code=403)
                try:
                    return self.send(liveserve.POST[u.path](body))
                except PermissionError as e:
                    return self.send({'error': str(e)}, code=403)
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/voice/files':            # (many lines' voice files as one zip: Find Text's Dialogue tab)
                with _lock:
                    data, fname, files, missing = textserve.voice_export_many(body)
                return self.send(data, 'application/zip', headers={'X-File-Name': fname, 'X-Files': str(files),
                                 'X-Missing': str(missing), 'Content-Disposition': 'attachment; filename="%s"' % fname})
            # ---- coding agents' switch, key and Claude Code (Edit > Coding agents); refused from other web pages ----
            if u.path in ('/api/mcp', '/api/mcp/newkey', '/api/mcp/claude', '/api/mcp/opencode', '/api/mcp/agent',
                          '/api/mcp/rules'):
                origin = self.headers.get('Origin')
                if origin and not re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', origin):
                    return self.send({'error': 'Refused.'}, code=403)
                port = self.server.server_address[1]
                if u.path == '/api/mcp':
                    mcpserver.turn(bool(body.get('on')))
                elif u.path == '/api/mcp/newkey':
                    mcpserver.new_key()
                elif u.path == '/api/mcp/rules':      # (notes for agents, what they may do: Rules…)
                    try:
                        mcpserver.set_rules(body.get('mode'), body.get('notes'))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                elif u.path == '/api/mcp/agent':      # (any agent on this PC, Connect / Disconnect: agentlinks)
                    import agentlinks
                    try:
                        agentlinks.act(str(body.get('id') or ''), str(body.get('do') or ''), mcpserver.address(port))
                    except (ValueError, OSError) as e:
                        return self.send({'error': str(e)}, code=400)
                elif u.path == '/api/mcp/opencode':
                    try:
                        mcpserver.connect_opencode(mcpserver.address(port))
                    except (ValueError, OSError) as e:
                        return self.send({'error': str(e)}, code=400)
                else:
                    try:
                        mcpserver.connect_claude_code(mcpserver.address(port))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                return self.send(mcpserver.status(port))
            if u.path in chatserve.POST:            # (Agent chat; refused from other web pages, as /api/mcp)
                origin = self.headers.get('Origin')
                if origin and not re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', origin):
                    return self.send({'error': 'Refused.'}, code=403)
                # (the tools that go through Skyforge's own routes (build_dungeon, build_house, skyforge_api) call this
                # port; only an MCP request had set it, so from the chat they all failed: 9 Dec 2026)
                mcpserver.agenttools.PORT['port'] = self.server.server_address[1]
                try:
                    return self.send(chatserve.POST[u.path](body))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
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
                            drop_recovery() if discard else keep_recovery(force=True)
                        except Exception:
                            traceback.print_exc()
                        _running_gone()
                        sys.stdout.flush()
                        _hard_exit(0)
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
                try:
                    if source_choice() and 'folders' not in source_choice():     # (an MO2 profile's own lists)
                        lo = LOADOUT if LOADOUT and LOADOUT.kind == 'mo2' else current_loadout()
                        if lo is None or getattr(lo, 'kind', '') != 'mo2':
                            raise ValueError('The MO2 profile chosen in File › Data can\'t be read.')
                        if u.path == '/api/loadorder/putback':
                            return self.send(loadorder.put_back_mo2(lo))
                        return self.send(loadorder.write_mo2(lo, body.get('plugins', []), gamedata.find_data_dir()))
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
            if u.path == '/api/startpref':          # (Preferences › At start: 'last' or 'game')
                return self.send(start_pref_set(body))
            if u.path == '/api/settings/reset':     # (Preferences › Reset all settings: the file moved to backups)
                return self.send(settings_reset(body))
            if u.path == '/api/playwith':           # (Play options › Start with, remembered)
                return self.send(play_with_set(body))
            if u.path == '/api/thumb':              # (a picture the page drew for the shelf, kept: no lock)
                try:
                    return self.send(shelfserve.thumb_put(body))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path in navjob.POST:               # (World navmesh: takes the lock itself; stopping waits for the job)
                try:
                    return self.send(navjob.POST[u.path](body))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path in landserve.FREE:            # (land generation: worked out outside the lock, laid on inside it)
                try:
                    return self.send(landserve.FREE[u.path](body))
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path == '/api/lod/minsize':        # (World › Generate LOD's smallest sizes drawn far off)
                lodserve.S_SRV[0] = sys.modules[__name__]
                try:
                    return self.send(lodserve.min_sizes_set(body))
                except (ValueError, KeyError) as e:
                    return self.send({'error': str(e)}, code=400)
            if u.path in flyheight.POST:            # (max height data: worked out outside the lock, set inside it)
                try:
                    got = flyheight.POST[u.path](body)
                except ValueError as e:
                    return self.send({'error': str(e)}, code=400)
                if not body.get('check'):
                    with _lock:
                        keep_recovery()
                return self.send(got)
            if u.path == '/api/lod/generate':       # (World > Generate LOD: outside the lock, it takes a while)
                try:
                    got = lodserve.run(sys.modules[__name__], body)
                except (ValueError, OSError) as e:
                    return self.send({'error': str(e)}, code=400)
                return self.send(got, code=400 if got.get('error') else 200)
            with _lock:
                changing = {'/api/edit': edit, '/api/place': place, '/api/revert': revert, '/api/recover': recover,
                            '/api/recovery/take': recovery_take, '/api/wip/open': wip_open,
                            '/api/place/new': new_place, '/api/world/new': new_world, '/api/land': land_edit, '/api/land/join': ground_join, '/api/land/swap': ground_swap, '/api/record/edit': record_edit, '/api/record/revert': record_revert, '/api/record/new': record_new, '/api/record/blank': record_blank, '/api/record/delete': record_delete, '/api/vmad': vmad_set, '/api/script/autofill': script_autofill,'/api/quest/fragment': quest_fragment_set, '/api/info/fragment': info_fragment_set, '/api/perk/fragment': perk_fragment_set, '/api/package/fragment': package_fragment_set, '/api/scene/fragment': scene_fragment_set, '/api/refprops': ref_props_set, '/api/navmesh/finalize': navmesh_finalize, '/api/waterflow': waterflow_set, '/api/ragdoll': ragdoll_set, '/api/dialogue/add': dialogue_add, '/api/plugin/details': plugin_details, '/api/changes/drop': changes_drop, '/api/dialogue/greeting': dialogue_greeting, '/api/dialogue/line': dialogue_line, '/api/heightmap/import': heightmap_import, '/api/place/rename': rename_place, '/api/place/delete': delete_place,
                            '/api/doors/link': link_doors, '/api/doors/unlink': unlink_door,
                            '/api/doors/pair': door_pair, '/api/move/cell': move_to_cell, '/api/place/duplicate': duplicate_place, '/api/voice': voice_set, '/api/sound/import': sound_import, '/api/model/import': model_import,
                            '/api/cell/props': cell_props_set, '/api/cells/region': cells_region, '/api/world/props': world_props_set, '/api/room': room_set,
                            '/api/replace': lambda b: useinfo.replace_apply(sys.modules[__name__], b),
                            '/api/replace/text': lambda b: useinfo.text_apply(sys.modules[__name__], b),
                            '/api/relationship/add': relationship_add, '/api/companion': companion_set, '/api/home': home_make, '/api/relationship/remove': relationship_remove,
                            '/api/undo': lambda b: undo_redo('undo'), '/api/redo': lambda b: undo_redo('redo'), '/api/group': edit_group}
                changing.update(views.POST)
                changing.update(merchants.POST)
                changing.update(patchserve.POST)
                changing.update(flowserve.POST)
                changing.update(changeserve.POST)
                changing.update(largerefserve.POST)
                changing.update(farserve.POST)
                changing.update(roadease.POST)
                changing.update(arrivalserve.POST)
                changing.update(buildremove.POST)
                changing.update(weatherserve.POST)
                changing.update(blockserve.POST)
                changing.update(textimport.POST)
                changing.update(worldmapserve.POST)
                changing.update(checkserve.POST)
                changing.update(roadserve.POST)
                changing.update(slopeserve.POST)
                changing.update(lineserve.POST)
                if u.path in faceserve.POST:         # (the Face window: one Undo each)
                    try:
                        got = faceserve.POST[u.path](body)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    keep_recovery()
                    return self.send(got)
                if u.path in modelimport.POST:       # (Import a model: jobs in a thread; Make keeps recovery itself)
                    try:
                        return self.send(modelimport.POST[u.path](body))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in modelserve.POST:        # (Model Maker: a preview changes nothing; Make is one Undo)
                    try:
                        got = modelserve.POST[u.path](body)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                    if u.path != '/api/modelmaker/preview':
                        keep_recovery()
                    return self.send(got)
                if u.path == '/api/view/refresh':     # (View › Refresh: meshes read again; nothing changes)
                    return self.send(view_refresh())
                if u.path in checkmod.POST:          # (reads only: nothing changes)
                    return self.send(checkmod.POST[u.path](body))
                if u.path in changing:
                    got = changing[u.path](body)
                    keep_recovery()
                    return self.send(got)
                if u.path in ('/api/replace/preview', '/api/replace/textpreview'):     # (Search and replace: nothing changes)
                    fn = useinfo.replace_preview if u.path == '/api/replace/preview' else useinfo.text_preview
                    return self.send(fn(sys.modules[__name__], body))
                got = palettes.post(sys.modules[__name__], u.path, body)
                if got is not None:
                    return self.send(got, code=400 if got.get('error') and got['error'] != 'exists' else 200)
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
                if u.path in ('/api/vary/preview', '/api/vary/keep', '/api/vary/remake', '/api/vary/delete'):
                    fn = {'preview': varyserve.preview, 'keep': varyserve.keep, 'remake': varyserve.remake,
                          'delete': varyserve.delete}[u.path.rsplit('/', 1)[1]]
                    try:
                        got = fn(body)
                    except (ValueError, FileNotFoundError, nif.NifError) as e:
                        return self.send({'error': str(e)}, code=400)
                    if not u.path.endswith('preview'):
                        keep_recovery()
                    return self.send(got)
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
                if u.path in ('/api/plugin/split', '/api/plugin/split/show', '/api/plugin/part'):
                    try:
                        import fileserve as _fs
                        if u.path == '/api/plugin/part':
                            return self.send(_fs.plugin_part(body))
                        return self.send(_fs.plugin_split(body) if u.path.endswith('split') else _fs.split_show(body))
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/plugin/takeout':
                    try:
                        return self.send(plugin_take_out(body))
                    except clean.CantClean as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/survey':
                    return self.send(survey_start())
                if u.path in exteriorserve.POST:
                    return self.send(exteriorserve.POST[u.path](body))
                if u.path in buildingserve.POST:
                    return self.send(buildingserve.POST[u.path](body))
                if u.path in layoutserve.POST:
                    return self.send(layoutserve.POST[u.path](body))
                if u.path in templeserve.POST:
                    return self.send(templeserve.POST[u.path](body))
                if u.path in reliefserve.POST:
                    return self.send(reliefserve.POST[u.path](body))
                if u.path in findcrashserve.POST:
                    return self.send(findcrashserve.POST[u.path](body))
                if u.path in packages.POST:
                    return self.send(packages.POST[u.path](body))
                if u.path in worlddressserve.POST:
                    return self.send(worlddressserve.POST[u.path](body))
                if u.path == '/api/dress':
                    try:
                        with _lock:
                            got = dress(body)
                        keep_recovery()
                        return self.send(got)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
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
                if u.path == '/api/dungeon/against_walls':
                    try:
                        with _lock:
                            got = against_walls(body)
                        keep_recovery()
                        return self.send(got)
                    except (ValueError, KeyError) as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon/restyle':
                    try:
                        with _lock:
                            got = dungeon_restyle(body)
                        keep_recovery()
                        return self.send(got)
                    except (ValueError, KeyError) as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path == '/api/dungeon':
                    try:
                        with _lock:
                            got = dungeon_make(body)
                        keep_recovery()
                        return self.send(got)
                    except ValueError as e:
                        return self.send({'error': str(e)}, code=400)
                if u.path in ('/api/file/restore', '/api/file/show', '/api/backups/show'):
                    try:
                        return self.send(file_restore(body) if u.path.endswith('restore') else
                                         backups_show() if u.path == '/api/backups/show' else file_show())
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
            if _closed_file(e):         # (read while Save had the file let go: the page asks again; one line, no stack)
                print('POST %s: waited for the reload after Save' % u.path, flush=True)
                return self.send({'error': 'Still loading the game: try again in a moment.'}, code=503)
            if isinstance(e, ValueError) and not isinstance(e, (UnicodeError, KeyError)) and str(e):
                print('%s %s: %s' % (self.command, u.path, e), flush=True)     # (a refusal in words: one line, no stack)
            else:
                traceback.print_exc()
            code, msg = _error_answer(e)
            return self.send({'error': msg}, code=code)


import lineserve  # noqa: E402
lineserve.bind(sys.modules[__name__])  # (lineserve.py: roads, benches and rivers kept as lines to re-lay; wraps the
                                       # road and bench routes and Save, so it's bound after they're all defined)

RUNNING = os.path.join(home.HOME, 'skyforge_running.json')


def _finite(v):
    """v with every NaN / Infinity float made 0.0, for JSON (which has no such numbers)."""
    if isinstance(v, float):
        return v if math.isfinite(v) else 0.0
    if isinstance(v, dict):
        return {k: _finite(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_finite(x) for x in v]
    return v


_KEYLIKE = re.compile(r'^(\+[RC]?[0-9A-F]{6}|[^:]+\.(esm|esp|esl):[0-9A-F]{6})$', re.I)


def _gone_key(e):
    """A KeyError for a record or thing key: something the page still showed but that's gone (or not loaded)."""
    return isinstance(e, KeyError) and len(e.args) == 1 and isinstance(e.args[0], str) and bool(_KEYLIKE.match(e.args[0]))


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
        # (who has it, when Windows can say: named instead of guessed)
        try:
            held = [h for h in hostos.file_holders(where) if h['pid'] != os.getpid()] if where and os.path.exists(where) else []
        except Exception:
            held = []
        if held:
            return 500, ('Windows wouldn\'t let Skyforge write "%s": %s has it open. Close it there and try again.'
                         % (where, ', '.join(sorted({h['name'] or os.path.basename(h['exe']) for h in held}))))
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


def home_in_use():
    """The running file of another Skyforge on this home that still answers ({url, pid, port}), else None. Two servers
    on one home write one recovery.json, so a restart of either offers the other's edits or throws its own away (the
    showcase build, 7 Dec 2026: 32,082 changed and 17,429 new unsaved in one, a few records in the other, which had
    written the copy last)."""
    if not _running_other():
        return None
    try:
        with open(RUNNING, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main():
    port = PORT
    if '--port' in sys.argv:
        port = int(sys.argv[sys.argv.index('--port') + 1])
    other = home_in_use()
    if other:
        print('Skyforge is running already on %s (%s, process %s). A second one here would write over its unsaved '
              'work (one recovery copy a folder): use that one, or start this one with SKYFORGE_HOME set to another '
              'folder.' % (home.HOME, other.get('url'), other.get('pid')), flush=True)
        if '--no-browser' not in sys.argv and other.get('url'):
            open_window(other['url'])
        sys.exit(3)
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
    liveserve.PORT = port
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


liveserve.follow()          # (Live link: changes followed into a linked game, now keep_recovery exists)


if __name__ == '__main__':
    sys.exit(main())

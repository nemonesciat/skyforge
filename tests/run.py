"""Skyforge's tests: py -3 tests/run.py. They read the game's own files (Skyrim SE must be installed) and never
write anything into the game."""
import os
os.environ['SKYFORGE_NO_GAME'] = '1'      # (nothing in the tests may start the game: playtest.no_game_check)
import random
import struct
import json
import sys
import time
import traceback
import atexit
import shutil
import tempfile

# (every temp folder a test makes goes in one folder of this run's, removed when the run ends: 1,454 'skyforge-test-'
# folders had piled up in Windows' Temp, the owner, 8 Dec 2026: "never treat my C drive like a dumpster")
for _old in os.listdir(tempfile.gettempdir()):        # (a run that was killed left its folder: gone at the next)
    if _old.startswith(('skyforge-tests-run-', 'skyforge-test-')):
        _p = os.path.join(tempfile.gettempdir(), _old)
        if time.time() - os.path.getmtime(_p) > 6 * 3600:
            shutil.rmtree(_p, True)
_RUN_TMP = tempfile.mkdtemp(prefix='skyforge-tests-run-')
tempfile.tempdir = _RUN_TMP
os.environ['TMP'] = os.environ['TEMP'] = _RUN_TMP
atexit.register(shutil.rmtree, _RUN_TMP, True)
# (no test's edits are ever kept at the real home: its recovery.json was offered to the owner as unsaved work, 10 Dec
# 2026, three BorderTest copies from runs in the main checkout; copies set aside go in this run's backups/ too)
os.environ['SKYFORGE_RECOVERY'] = os.path.join(_RUN_TMP, 'recovery.json')
os.environ['SKYFORGE_SAVED_KEYS'] = os.path.join(_RUN_TMP, 'saved-keys.json')      # (and no Save's stand-ins either)

APP =os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
sys.path.insert(0, APP)
import home         # noqa: E402
home.BACKUPS = os.path.join(_RUN_TMP, 'backups')

import bc7          # noqa: E402
import bsa          # noqa: E402
import dds          # noqa: E402
import gamedata     # noqa: E402
import lz4frame     # noqa: E402
import nif          # noqa: E402
import tes4         # noqa: E402
from test_linux import *    # noqa: E402,F401,F403  (Linux path logic on made-up trees: test_linux_*)
from localize_tests import *    # noqa: E402,F401,F403 (localized plugins and translations)
from views_tests import *          # noqa: E402,F401,F403  (dialogue views, region objects, previews)
from land_tests import *           # noqa: E402,F401,F403  (land generation and shaping)
from dress_tests import *          # noqa: E402,F401,F403  (a whole world dressed: worlddress.py)
from people_tests import *         # noqa: E402,F401,F403  (hair tint, faces in plain words, animations)
from face_tests import *           # noqa: E402,F401,F403  (the Face window: preview, sculpt, import kit)
from oldmod_tests import *         # noqa: E402,F401,F403  (Update an old mod: old plugins, archives, meshes)
from folders_tests import *        # noqa: E402,F401,F403  (extra data folders, as OpenMW's data= lines)
from largerefs_tests import *      # noqa: E402,F401,F403  (large references: RNAM in the world record)
from far_tests import *  # noqa: E402,F401,F403  (far versions made from a static's own model)
from groundswap_tests import *  # noqa: E402,F401,F403  (World > Swap ground texture)
from leveled_actor_tests import *  # noqa: E402,F401,F403  (a leveled character list placed as a character)
from savedkeys_tests import *    # noqa: E402,F401,F403  (stand-in keys outlive a Save)
from undoowner_tests import *    # noqa: E402,F401,F403  (Undo steps belong to whoever made them)
from insidecheck_tests import *  # noqa: E402,F401,F403  (World › Check this interior)
from stairramp_tests import *    # noqa: E402,F401,F403  (stairs that climb)
from farmissing_tests import *   # noqa: E402,F401,F403  (World › Far versions for my models)
from findspot_tests import *     # noqa: E402,F401,F403  (find a spot: cliffs and islets)
from roadease_tests import *     # noqa: E402,F401,F403  (ease steep roads)
from buildremove_tests import *  # noqa: E402,F401,F403  (remove a building whole)
from jobs_tests import *         # noqa: E402,F401,F403  (long jobs, time left measured)
from doorgone_tests import *  # noqa: E402,F401,F403  (a door taken away unlinks its partner)
from navwater_tests import *  # noqa: F401,F403
from cellsregion_tests import *  # noqa: F401,F403
from pos6_tests import *  # noqa: F401,F403
from lodnow_tests import *  # noqa: F401,F403
from meshrules_tests import *  # noqa: F401,F403
from weather_tests import *  # noqa: E402,F401,F403  (weathers of one's own)
from viewbasics_tests import *     # noqa: E402,F401,F403  (grid and view settings where people look)
from stretch_tests import *        # noqa: E402,F401,F403  (Vary: stretch a piece, its collision made again)
from recoveryhead_tests import *   # noqa: E402,F401,F403  (unsaved-work copies listed without reading them whole)
from line_tests import *           # noqa: E402,F401,F403  (roads, benches and rivers kept as lines to re-lay)
from takeapart_tests import *      # noqa: E402,F401,F403  (Take apart: static collections and merged meshes)
from snap_tests import *           # noqa: E402,F401,F403  (snapping while moving: vertices, edges, surfaces)
from patch_tests import *          # noqa: E402,F401,F403  (Make patch, Merge another plugin in)
from checkmod_tests import *       # noqa: E402,F401,F403  (Check my mod, Overridden by)
from town_tests import *           # noqa: E402,F401,F403  (New town and Populate)
from merchant_tests import *       # noqa: E402,F401,F403  (right-click a person › Merchant…)
from gameplay_tests import *       # noqa: E402,F401,F403  (Tools › Gameplay: skills, magic, arms and armour)
from chat_tests import *           # noqa: E402,F401,F403  (Agent chat: the loop against a stand-in Ollama)
from lastsix_tests import *        # noqa: E402,F401,F403  (head parts, footstep sets, body parts, debris, default objects, views)
from house_tests import *          # noqa: E402,F401,F403  (New house: the game's houses as tiles, laid out, Make)
from compat_tests import *         # noqa: E402,F401,F403  (other PCs, faked: OneDrive Documents, GOG/Epic, languages, locks)
from shelf_tests import *          # noqa: E402,F401,F403  (the shelf: things to place by group, with pictures)
from vfsplay_tests import *        # noqa: E402,F401,F403  (Play through an MO2 profile's layers, MO2 not needed)
from settings_tests import *       # noqa: E402,F401,F403  (Preferences › Reset all settings)
from editgroup_tests import *      # noqa: E402,F401,F403  (the toolbar's Group: a run of changes as one Undo)
from newrecord_tests import *      # noqa: E402,F401,F403  (New: a record of every kind, saved and read back)
from deleterecord_tests import *    # noqa: E402,F401,F403  (Delete a master's record: marked deleted, saved and read back)
from havok_tests import *         # noqa: E402,F401,F403  (Havok collision from the game's meshes, for Run Havok Sim)
from dunstyle_tests import *      # noqa: E402,F401,F403  (dungeon styles of one's own: twins, the twin check)
from model_tests import *         # noqa: E402,F401,F403  (a record's Model: choose a mesh, import a .nif with textures)
from coed_tests import *          # noqa: E402,F401,F403  (list entries keep their owner and health data when edited)
from fields_tests import *        # noqa: E402,F401,F403  (the new record fields lay back byte for byte)
from blocks_tests import *          # noqa: E402,F401,F403  (Blocks: scripts without typing, three layers)
from mesh_reply_tests import *     # noqa: E402,F401,F403  (mesh replies always valid JSON: no NaN in them)
from decal_tests import *          # noqa: E402,F401,F403  (decals drawn, the Decal brush, saved as the game's)
from effects_view_tests import *   # noqa: E402,F401,F403  (mist and cloud over the ground, no marker box)
from split_tests import *          # noqa: E402,F401,F403  (Split plugin: Core + modules for a FOMOD installer)
from live_tests import *           # noqa: E402,F401,F403  (Live link: Play lays the DLL, the game's side over HTTP)
from gamewindow_tests import *     # noqa: E402,F401,F403  (Play options › Screen: the game's window put there)
from quietpc import quiet_pc       # noqa: E402  (what's running on this PC faked: MO2, Skyrim, Steam)
from flow_tests import *           # noqa: E402,F401,F403  (the quest flow: steps to the CK's records, shipped scripts)
from changes_tests import *        # noqa: E402,F401,F403  (Changes over time)
from refflags_tests import *       # noqa: E402,F401,F403  (the Reference window's flags)
from group2_tests import *         # noqa: E402,F401,F403  (CK parity: record windows)
from view_tests import *           # noqa: E402,F401,F403  (CK parity: the View menu)
from navkeys_tests import *        # noqa: E402,F401,F403  (CK parity: the NavMesh menu and keys)
from navdoor_tests import *        # noqa: E402,F401,F403  (which triangle a door is tied to)
from arrival_tests import *        # noqa: E402,F401,F403  (door arrivals where a person fits)
from ckreports_tests import *      # noqa: E402,F401,F403  (CK parity: Character and Gameplay reports)
from editbase_tests import *       # noqa: E402,F401,F403  (an edit swapping placed things' bases, many as one Undo)
from treeroot_tests import *       # noqa: E402,F401,F403  (the mesh maker writes a tree root)
from furniturespots_tests import *  # noqa: E402,F401,F403  (the mesh maker writes furniture spots and light points)
from modelfit_tests import *  # noqa: E402,F401,F403  (spots, light points and glow on made models)
from treelod_tests import *        # noqa: E402,F401,F403  (distant trees)
from nifmake_tests import *         # noqa: E402,F401,F403  (meshes written from code: SE statics with convex collision)
from modelmaker_tests import *      # noqa: E402,F401,F403  (Model Maker: huts, lily pads, posts, platforms made in Skyforge)
from modelimport_tests import *     # noqa: E402,F401,F403  (Import a model: .glb / .gltf cleaned, reduced, baked, made)
from road_tests import *           # noqa: E402,F401,F403  (roads along a line: the game's road pieces, bedded)
from slope_tests import *          # noqa: E402,F401,F403  (sloped paths, ramps and switchbacks)
from objlod_tests import *         # noqa: E402,F401,F403  (far-off objects)
from picking_tests import *        # noqa: E402,F401,F403  (enable children for the Render Window)
from palette_tests import *        # noqa: E402,F401,F403  (Object Palette files)
from agenttools_tests import *     # noqa: E402,F401,F403  (coding agents making a whole mod)
from bridge_tests import *         # noqa: E402,F401,F403  (Claude Code's bridge to Skyforge)
from findreplace_tests import *    # noqa: E402,F401,F403  (Find Text's Replace over every text field)
from agentfix_tests import *       # noqa: E402,F401,F403  (what an agent ran into making a whole mod)
from worldmap_tests import *       # noqa: E402,F401,F403  (own worlds: world map, map markers, LOD after Save)
from navjob_tests import *         # noqa: E402,F401,F403  (navmesh for a whole world as a background job)
from flyheight_tests import *      # noqa: E402,F401,F403  (max height data: what dragons fly by)
from bmfix_tests import *          # noqa: E402,F401,F403  (what building a height-map world turned up: learnt land keys, files held, recovery, far land)
from routes_tests import *         # noqa: E402,F401,F403  (every address the page asks for has a server route: 1.0.7 shipped half of Open a place)
from agentdoc_tests import *       # noqa: E402,F401,F403  (the agent tools page lists every tool as the code has it)
from backups_tests import *        # noqa: E402,F401,F403  (only the newest few plugin backups kept; no distant-land copies)
from worldpic_tests import *       # noqa: E402,F401,F403  (World › New world from a picture)
from mo2order_tests import *       # noqa: E402,F401,F403  (File › Load order saved into an MO2 profile)
from packages_tests import *       # noqa: E402,F401,F403  (numpy fetched on first use)
from mo2folder_tests import *      # noqa: E402,F401,F403  (an MO2 folder given as a data folder; Wine paths)
from crashlog_tests import *       # noqa: E402,F401,F403  (Play reports its own crashes: crash logs read into words)
from findcrash_tests import *      # noqa: E402,F401,F403  (Find what crashes: rounds of Play with fewer kinds)
from building_tests import *       # noqa: E402,F401,F403  (the game's buildings as prefabs: the Prefabs window's Buildings tab)
from townkit_tests import *        # noqa: E402,F401,F403  (town kits of one's own, the stepped temple)
from agentlinks_tests import *     # noqa: E402,F401,F403  (Edit › Coding agents: any agent on this PC connected with one click)

GD = None


def game():
    global GD
    if GD is None:
        GD = gamedata.GameData(plugins=['Skyrim.esm', 'Update.esm'])
    return GD


def check_cell_tables(p):
    """Every world in plugin p has an OFST that finds each of its grid cells in p (as the game's own files do).
    Returns how many cells it checked."""
    import math
    import struct
    n, world = 0, None
    for r, grp in p.walk():
        if r.tag == 'WRLD':
            f = p.fields(r)
            assert 'OFST' in f, 'a world without its cell table'
            o = struct.unpack_from('<%dI' % (len(f['OFST']) // 4), f['OFST'])
            x0, y0 = [math.floor(v / 4096) for v in struct.unpack_from('<2f', f['NAM0'])]
            x1, _y1 = [math.floor(v / 4096) for v in struct.unpack_from('<2f', f['NAM9'])]
            world = (r.offset, x0, y0, x1 - x0 + 1, o)
        elif r.tag == 'CELL' and world and any(t == tes4.G_EXT_SUBBLOCK for t, _l, _o in grp):
            x, y = struct.unpack_from('<ii', p.fields(r)['XCLC'])
            at, x0, y0, w, o = world
            assert o[(y - y0) * w + (x - x0)] == r.offset - at, 'cell %d, %d not where the table says' % (x, y)
            n += 1
    return n


def test_lz4_pure_python():
    """The standard-library LZ4 decoder agrees with an archive's file as read either way."""
    g = game()
    arch = next(a for a in g.archives() if a.version == 105 and 'meshes0' in a.path.lower())
    path = 'meshes\\clutter\\bucket01.nif'
    want = arch.read(path)
    saved, lz4frame._fast = lz4frame._fast, None
    try:
        assert arch.read(path) == want
    finally:
        lz4frame._fast = saved


def test_skyrim_header():
    p = g = game().plugins[0]
    assert p.header['version'] >= 1.7, p.header
    assert p.localized and p.master and not p.light


def test_localized_names():
    g = game()
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    assert g.name(cell) == 'The Bannered Mare', g.name(cell)
    assert g.describe(g.from_key('Skyrim.esm:01A26F'))[2] == 'Whiterun'


def test_plugin_archives_and_their_text():
    """A plugin's own '<plugin>.bsa' is read (every Creation Club plugin keeps meshes, textures and strings there), and
    a name read through another file's tables never lands on a line of dialogue: with the whole game, Solstheim (won by
    ccBGSSSE025-AdvDSGS.esm, whose strings are in its archive) is 'Solstheim', not a Dragonborn dialogue line."""
    g = gamedata.GameData()
    names = {os.path.basename(a.path).lower() for a in g.archives()}
    cc = [n for n in g.names if n.startswith('cc')]
    if not cc:
        return                                          # (a game without Creation Club content: nothing to check)
    assert any(os.path.splitext(n)[0] + '.bsa' in names for n in cc), sorted(names)[:20]
    sol = next((f for f, (i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'DLC2SolstheimWorld'), None)
    if sol is not None:
        assert g.name(sol) == 'Solstheim', g.name(sol)


def test_cell_refs():
    g = game()
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    refs = g.refs(cell)
    assert len(refs) > 300 and all(r['pos'] for r in refs if r['type'] == 'REFR')


def test_meshes_parse():
    """A sample of the game's meshes reads whole, and a static gives triangles with its texture."""
    g = game()
    shapes = nif.mesh_from_nif(g.read_file('meshes\\clutter\\bucket01.nif'))
    assert shapes and shapes[0]['tex'].lower().endswith('bucket01.dds') and shapes[0]['i']
    arch = next(a for a in g.archives() if 'meshes1' in a.path.lower())
    files = sorted(f for f in arch.files if f.endswith('.nif'))
    random.seed(7)
    for f in random.sample(files, 150):
        nif.mesh_from_nif(arch.read(f))


def test_textures_decode():
    g = game()
    w, h, px = dds.decode(g.read_file('textures\\clutter\\bucket01.dds'), 64)
    assert w >= 64 and len(px) == w * h * 4


def test_fidmap_knows_every_field():
    """Every field of the references, cells and worlds Update.esm has is in fidmap's table."""
    import fidmap
    g = game()
    p = g.plugins[1]
    for rec, _ in p.walk():
        if rec.tag in fidmap.LAYOUTS:
            for tag, b in tes4.iter_subrecords(p.data(rec)):
                assert fidmap.field(rec.tag, tag, b, lambda v: v) is not None, (rec.tag, tag)


def test_save_round_trip():
    """Edits inside and outside saved into a new plugin (in a temporary folder, never Data), read back on top of
    the game, then saved again into the same file."""
    import struct
    import tempfile
    import edits
    import espwrite
    import home
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    refs = [r for r in g.refs(mare) if r['type'] == 'REFR' and r['base'] in g.forms]
    a, b = refs[3], refs[4]
    st = lambda r, **kw: dict({'p': list(r['pos']) + list(r['rot']), 's': r['scale'], 'removed': False}, **kw)
    ed = edits.Edits()
    ed.apply('Move', {g.key(a['ref']): st(a, s=1.25)})
    ed.apply('Delete', {g.key(b['ref']): st(b, removed=True)})
    ed.apply('Place', {ed.new_key(): {'base': g.key(a['base']), 'cell': g.key(mare), 'p': [1, 2, 3, 0, 0, 0], 's': 1}})
    assert ed.do_undo()[0] == 'Place' and ed.do_redo()[0] == 'Place'
    got = espwrite.Writer(g, ed, 'Test.esp', out).write()
    assert got['new'] == 1 and got['changed'] == 2
    path = os.path.join(out, 'Test.esp')
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    me = len(g2.plugins) - 1
    i, r = g2.forms[a['ref']]
    assert i == me and struct.unpack('<f', g2.plugins[i].fields(r)['XSCL'])[0] == 1.25
    i, r = g2.forms[b['ref']]
    assert i == me and r.flags & espwrite.INITIALLY_DISABLED
    assert g2.ref_cell[a['ref']] == mare
    ed2 = edits.Edits()
    ed2.apply('Move', {g2.key(a['ref']): st(a, s=1.0)})
    g2.plugins[me].close()
    assert espwrite.Writer(g2, ed2, 'Test.esp', out).write()['backup']
    g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    i, r = g3.forms[a['ref']]
    assert 'XSCL' not in g3.plugins[i].fields(r)
    assert sum(1 for f, (i, r) in g3.forms.items() if i == me and f >> 24 == me) == 1     # the placed one is kept
    for p in g2.plugins + g3.plugins:
        p.close()


def test_places_and_links_round_trip():
    """A new interior (lit like Breezehome) with a door linked both ways to the Bannered Mare's front door, and the
    Mare renamed: written to a temporary folder, read back on top of the game."""
    import struct
    import tempfile
    import edits
    import espwrite
    import home
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    breeze = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    mdoor = next(r for r in g.refs(mare) if r['leads'])
    ed = edits.Edits()
    pk, dk, mk = ed.new_place_key(), ed.new_key(), g.key(mdoor['ref'])
    st = {'p': list(mdoor['pos']) + list(mdoor['rot']), 's': mdoor['scale'], 'removed': False}
    ed.apply('All', {pk: {'kind': 'interior', 'edid': 'SkyforgeTestHall', 'name': 'Test Hall', 'like': g.key(breeze)},
                     dk: {'base': g.key(mdoor['base']), 'cell': pk, 'p': [0, 0, 0, 0, 0, 0], 's': 1.0,
                          'tel': {'door': mk, 'p': [1, 2, 3, 0, 0, 0]}},
                     mk: dict(st, tel={'door': dk, 'p': [0, 80, 0, 0, 0, 0]}),
                     '@' + g.key(mare): {'edid': 'WhiterunBanneredMareX', 'name': 'The Banner'}})
    espwrite.Writer(g, ed, 'Places.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Places.esp')])
    hall = next(c for c in g2.interiors if g2.edid(c) == 'SkyforgeTestHall')
    assert g2.name(hall) == 'Test Hall' and 'XCLL' in g2.fields(hall)
    (nd,) = [r for r in g2.refs(hall)]
    i, r = g2.forms[nd['ref']]
    assert r.flags & tes4.PERSISTENT
    assert g2.to_global(i, struct.unpack_from('<I', g2.plugins[i].fields(r)['XTEL'])[0]) == mdoor['ref']
    i, r = g2.forms[mdoor['ref']]
    assert g2.to_global(i, struct.unpack_from('<I', g2.plugins[i].fields(r)['XTEL'])[0]) == nd['ref']
    assert g2.edid(mare) == 'WhiterunBanneredMareX' and g2.name(mare) == 'The Banner'
    for p in g2.plugins:
        p.close()


def test_new_worldspace_round_trip():
    """A new 4 x 4 worldspace (flat land, water, Tamriel's climate) with a rock in it, read back on top of the game."""
    import tempfile
    import edits
    import espwrite
    import home
    import outside
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    rock = next(f for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f).startswith('RockCliff'))
    ed = edits.Edits()
    wk = ed.new_place_key()
    ed.apply('World', {wk: {'kind': 'world', 'edid': 'SkyforgeTestLand', 'name': 'Test Land', 'size': 4, 'height': 512.0,
                            'water': 0.0, 'like': g.key(tam), 'ltex': None}})
    ed.apply('Rock', {ed.new_key(): {'base': g.key(rock), 'cell': wk + '|0,0', 'p': [2048, 2048, 512, 0, 0, 0], 's': 1.0}})
    espwrite.Writer(g, ed, 'World.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'World.esp')])
    w = next(x for x in g2.worlds() if g2.edid(x) == 'SkyforgeTestLand')
    assert len(g2.grid(w)) == 16 and w in g2.world_persistent
    (c,) = outside.cells(g2, w, [(0, 0)], lambda cell: g2.refs(cell))
    assert c['water'] == 0.0 and set(c['land']['h']) == {512.0} and len(c['things']) == 1
    assert check_cell_tables(g2.plugins[-1]) == 16
    for p in g2.plugins:
        p.close()


def test_ground_round_trip():
    """Riverwood's ground raised in the middle and given a snow layer: the LAND override reads back as edited."""
    import copy
    import tempfile
    import edits
    import espwrite
    import home
    import outside
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    c = g.grid(tam)[(5, -12)]
    L = copy.deepcopy(outside.land_of(g, tam, 5, -12))
    for i in range(1089):
        r, k = divmod(i, 33)
        d = ((r - 16) ** 2 + (k - 16) ** 2) ** 0.5
        if d < 6:
            L['h'][i] += 300 * (1 - d / 6)
    snow = next(f for f, (i, r) in g.forms.items() if r.tag == 'LTEX' and 'snow' in g.edid(f).lower())
    L['q'][0]['layers'].append({'tex': '', 'key': g.key(snow), 'a': [1.0] * 289})
    ed = edits.Edits()
    ed.apply('Raise', {'#' + g.key(c): L})
    espwrite.Writer(g, ed, 'Ground.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Ground.esp')])
    assert g2.land[c][0] == len(g2.plugins) - 1, 'LAND not overridden'
    L2 = outside.land_of(g2, tam, 5, -12)
    assert abs(L2['h'][16 * 33 + 16] - L['h'][16 * 33 + 16]) <= 8
    assert L2['h'][0] == L['h'][0]
    assert any(l['key'] == g.key(snow) for l in L2['q'][0]['layers'])
    # (no master's OFST in the plugin's worlds: the game would look for the cells where it says, and not find them)
    mine = g2.plugins[-1]
    assert check_cell_tables(mine) >= 1
    # (the ground stored compressed, as all the game's own is)
    assert all(r.flags & tes4.COMPRESSED for r, _grp in mine.walk() if r.tag == 'LAND')
    for p in g2.plugins:
        p.close()


def test_play_plugin_carries_unsaved_edits():
    """Play here's test copy (never the game itself): unsaved edits (a moved ref, a new rock, a new interior) and the
    arrival marker go into the play plugin, and the unsaved edits themselves are left as they were."""
    import tempfile
    import edits
    import home
    import playtest
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    cell = next(c for c in g.interiors if g.edid(c) == 'RiverwoodSleepingGiantInn')
    ref = next(r for r in g.refs(cell) if r['base'] != g.from_key(playtest.COC_MARKER))
    rock = next(f for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f).startswith('RockCliff'))
    ed = edits.Edits()
    ed.apply('Move', {g.key(ref['ref']): {'p': [1, 2, 3, 0, 0, 0], 's': 1.0, 'removed': False}})
    rk = ed.new_key()
    ed.apply('Rock', {rk: {'base': g.key(rock), 'cell': g.key(cell), 'p': [10, 20, 30, 0, 0, 0], 's': 1.0}})
    pk = ed.new_place_key()
    ed.apply('Room', {pk: {'kind': 'interior', 'edid': 'SkyforgeTestRoom', 'name': 'Test Room', 'like': None}})
    before = repr(ed.to_json())
    edid = playtest.play_plugin(g, out, cell, [100, 200, 300, 1.5], unsaved=ed)
    assert edid == 'RiverwoodSleepingGiantInn' and repr(ed.to_json()) == before
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, playtest.PLAY_PLUGIN)])
    me = len(g2.plugins) - 1
    assert not g2.plugins[me].light          # (a regular plugin: see play_plugin)
    refs = {r['ref']: r for r in g2.refs(cell)}
    assert list(refs[ref['ref']]['pos']) == [1, 2, 3]
    assert any(r['base'] == rock and list(r['pos']) == [10, 20, 30] for r in refs.values())
    cocs = [r for r in refs.values() if r['base'] == g.from_key(playtest.COC_MARKER)]
    assert cocs and all(list(r['pos']) == [100, 200, 300] for r in cocs)
    assert any(g2.edid(c) == 'SkyforgeTestRoom' for c in g2.interiors)
    for p in g2.plugins:
        p.close()
    # and into the unsaved new room itself
    edid = playtest.play_plugin(g, out, pk, [0, 0, 0, 0], unsaved=ed)
    assert edid == 'SkyforgeTestRoom'


def test_city_ground_gets_its_own_land():
    """Ground raised in Whiterun's cell 5,-2, which shows Tamriel's ground (no LAND of its own): saved as a new LAND
    under Whiterun's cell (as Whiterun Expansion and the CK do it), compressed, with Tamriel's ground there changed
    the same way; read back, the city cell's ground is the edited one."""
    import copy
    import struct
    import tempfile
    import edits
    import espwrite
    import home
    import outside
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    ww = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
    cell = g.grid(ww)[(5, -2)]
    assert cell not in g.land
    L = copy.deepcopy(outside.land_of(g, ww, 5, -2))
    for i in range(1089):
        r, k = divmod(i, 33)
        d = ((r - 16) ** 2 + (k - 16) ** 2) ** 0.5
        if d < 8:
            L['h'][i] += 900 * (1 - d / 8)
    assert outside.hidden_quarters(g, cell) == 0xF        # (Whiterun hides its ground here: street meshes instead)
    L['hide'] = 0xE                                          # (show the south-west quarter in game)
    ed = edits.Edits()
    ed.apply('Raise', {'#' + g.key(cell): L})
    espwrite.Writer(g, ed, 'City.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'City.esp')])
    me = len(g2.plugins) - 1
    own = g2.land.get(cell)
    assert own and own[0] == me and own[1].flags & tes4.COMPRESSED, 'no ground of its own'
    assert own[1].formid >> 24 == len(g2.plugins[me].header['masters']), 'not a new record of the plugin'
    assert abs(outside.land_of(g2, ww, 5, -2)['h'][16 * 33 + 16] - L['h'][16 * 33 + 16]) <= 8
    under = g2.grid(tam)[(5, -2)]
    assert g2.land[under][0] == me and abs(outside.land_of(g2, tam, 5, -2)['h'][16 * 33 + 16] - L['h'][16 * 33 + 16]) <= 8
    # (city ground carries DATA 0x400, as all the game's own does; Tamriel's doesn't)
    data = lambda e: struct.unpack('<I', dict(tes4.iter_subrecords(g2.plugins[e[0]].data(e[1])))['DATA'])[0]
    assert data(own) & 0x400 and not data(g2.land[under]) & 0x400
    # (the quarter shown, the rest still hidden; Tamriel's cell hides nothing)
    assert outside.hidden_quarters(g2, cell) == 0xE and outside.hidden_quarters(g2, under) == 0
    for p in g2.plugins:
        p.close()


def test_height_map_round_trip():
    """Riverwood's 3 x 3 cells out as a 16-bit PNG and back in: the heights come back (within the image's steps). A
    plain image from another tool, light at the top: the north of the square comes out high."""
    import base64
    import edits
    import pngio
    import server
    server.GD, server.ED = game(), edits.Edits()
    tam = server.GD.key(next(w for w in server.GD.worlds() if server.GD.edid(w) == 'Tamriel'))
    data, name = server.heightmap_export(tam, 4, -13, 3)
    w, h, vals, text = pngio.read(data)
    assert w == h == 3 * 32 + 1 and 'skyforge' in text and name.endswith('.png')
    before = {c['cell']: c['land']['h'] for c in server.world_cells(tam, [(5, -12)], things=False)}
    got = server.heightmap_import({'world': tam, 'png': base64.b64encode(data).decode()})
    assert got['cells'] == 9 and server.ED.undo[-1][0] == 'Import height map'
    info = __import__('json').loads(text['skyforge'])
    step = (info['max'] - info['min']) / 65535
    for k, hs in before.items():
        now = server.ED.land['#' + k]['h']
        assert max(abs(a - b) for a, b in zip(hs, now)) <= step + 0.02
    # another tool's image: a ramp, white at the top (north), black at the bottom
    ramp = pngio.write_gray16(65, 65, [int((64 - y) / 64 * 65535) for y in range(65) for x in range(65)])
    server.ED = edits.Edits()
    server.heightmap_import({'world': tam, 'png': base64.b64encode(ramp).decode(), 'x0': 4, 'y0': -13, 'n': 3,
                             'min': 0, 'max': 3000, 'here': True})
    south = server.ED.land['#' + server.GD.key(server.GD.grid(server.GD.from_key(tam))[(4, -13)])]['h']
    north = server.ED.land['#' + server.GD.key(server.GD.grid(server.GD.from_key(tam))[(4, -11)])]['h']
    assert abs(south[0]) < 5 and abs(north[32 * 33] - 3000) < 5, (south[0], north[32 * 33])


class _GameSettingsCopy:
    """Skyrim's settings pointed at made-up files in a temporary folder (never Documents\\My Games): the three ini
    files, a made-up game folder with its default files, an SKSE\\Plugins folder, backups of their own."""
    def __init__(self, prefs='', main='', custom=None, configs=None):
        import tempfile
        import gamesettings
        import home
        self.g, self.home = gamesettings, home
        self.out = out = tempfile.mkdtemp(prefix='skyforge-test-')
        self.ini, game, self.skse = (os.path.join(out, x) for x in ('ini', 'game', 'skse'))
        for d in (self.ini, os.path.join(game, 'Data'), os.path.join(game, 'Skyrim'), self.skse):
            os.makedirs(d)
        self.put('Skyrim_Default.ini', '[General]\nsLanguage=ENGLISH\nuExterior Cell Buffer=36\n[Display]\n'
                 'bAllowScreenshot=1\n[Papyrus]\nbEnableLogging=0\n', game)
        self.put('SkyrimPrefs.ini', '[Display]\nfShadowDistance=8000.0000\niShadowMapResolution=2048\n'
                 '[Controls]\nbInvertYValues=0\n', os.path.join(game, 'Skyrim'))
        self.put('Low.ini', '[Display]\niShadowMapResolution=1024\n', game)
        self.put('Ultra.ini', '[Display]\niShadowMapResolution=4096\n', game)
        self.put('SkyrimPrefs.ini', prefs)
        self.put('Skyrim.ini', main)
        if custom is not None:
            self.put('SkyrimCustom.ini', custom)
        for name, text in (configs or {}).items():
            self.put(name, text, self.skse)
        self.was = (home.BACKUPS, gamesettings.busy_reason, gamesettings.data_dir,
                    os.environ.get('SKYFORGE_INI_FOLDER'), os.environ.get('SKYFORGE_SKSE_FOLDER'))
        home.BACKUPS = os.path.join(out, 'backups')
        gamesettings.busy_reason = lambda: None
        gamesettings.data_dir = lambda: os.path.join(game, 'Data')
        os.environ['SKYFORGE_INI_FOLDER'], os.environ['SKYFORGE_SKSE_FOLDER'] = self.ini, self.skse
        real = os.path.normcase(os.path.join(os.path.expanduser('~'), 'Documents'))
        assert not os.path.normcase(gamesettings.folder()).startswith(real), gamesettings.folder()

    def put(self, name, text, where=None, enc='utf-8'):
        with open(os.path.join(where or self.ini, name), 'w', encoding=enc, newline='\r\n') as f:
            f.write(text)

    def text(self, name, where=None, enc='utf-8'):
        with open(os.path.join(where or self.ini, name), encoding=enc) as f:
            return f.read()

    def rows(self):
        return {(r['file'], r['key']): r for r in self.g.read()['settings']}

    def close(self):
        self.home.BACKUPS, self.g.busy_reason, self.g.data_dir, ini, skse = self.was
        for k, v in (('SKYFORGE_INI_FOLDER', ini), ('SKYFORGE_SKSE_FOLDER', skse)):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_game_settings_change_in_place():
    """Skyrim's settings changed on made-up copies of the files (never the real ones): only the changed lines move,
    floats keep the game's decimals, spacing and comments stay, a missing key joins its section, the old file is kept
    in backups, the account IDs stay out of sight and can't be written, Put back the last save works."""
    t = _GameSettingsCopy(
        prefs='[Display]\nfShadowDistance=10000.0000\niSize W=3840\n; a comment\n[Controls]\nbInvertYValues = 0\n'
              '[Bethesda.net]\nuPersistentUuidData0=1\n',
        main='[General]\nsLanguage=ENGLISH\n\n[Display]\nbAllowScreenshot=1\n')
    g = t.g
    try:
        got = g.read()
        assert not any(r['section'] == 'Bethesda.net' for r in got['settings'])
        rows = {r['key']: r for r in got['settings']}
        sd = rows['fShadowDistance']
        assert sd['value'] == '10000.0000' and sd['default'] == '8000.0000' and sd['changed'] and sd['help']
        sm = rows['iShadowMapResolution']
        assert sm['presets'] == {'Low': '1024', 'Ultra': '4096'} and sm['default'] == '2048' and sm['missing']
        assert rows['fDefaultWorldFOV']['missing'] and rows['fDefaultWorldFOV']['popular']
        assert rows['bAllowScreenshot']['default_from'] == 'Skyrim_Default.ini' and not rows['bAllowScreenshot']['changed']
        assert rows['uExterior Cell Buffer']['value'] == '36' and rows['uExterior Cell Buffer']['src'] is None
        assert rows['bMouseAcceleration']['default'] == '1' and rows['bMouseAcceleration']['default_from'] == 'built in'
        assert rows['iSize W']['group'] == 'Display' and not rows['iSize W']['changed']    # (no default here: not "changed")
        assert got['groups'][:3] == ['Display', 'Graphics', 'Water'] and got['presets'] == ['Low', 'Ultra']
        g.write({'changes': [
            {'file': 'SkyrimPrefs.ini', 'section': 'Display', 'key': 'fShadowDistance', 'value': '8000'},
            {'file': 'SkyrimPrefs.ini', 'section': 'Controls', 'key': 'bInvertYValues', 'value': '1'},
            {'file': 'Skyrim.ini', 'section': 'Display', 'key': 'fDefaultWorldFOV', 'value': '85'},
            {'file': 'Skyrim.ini', 'section': 'Camera', 'key': 'fOverShoulderPosX', 'value': '30'}]})
        prefs = t.text('SkyrimPrefs.ini')
        assert 'fShadowDistance=8000.0000' in prefs and 'bInvertYValues = 1' in prefs and '; a comment' in prefs
        assert 'iSize W=3840' in prefs and 'uPersistentUuidData0=1' in prefs
        sk = t.text('Skyrim.ini').split('\n')
        assert sk.index('fDefaultWorldFOV=85') == sk.index('bAllowScreenshot=1') + 1
        assert sk[-3:] == ['[Camera]', 'fOverShoulderPosX=30', ''], sk
        assert open(os.path.join(t.ini, 'Skyrim.ini'), 'rb').read().count(b'\r\n') == len(sk) - 1
        assert len(os.listdir(os.path.join(t.out, 'backups', 'ini'))) == 2
        for bad in ({'file': 'SkyrimPrefs.ini', 'section': 'Bethesda.net', 'key': 'uPersistentUuidData0', 'value': '2'},
                    {'file': 'Skyrim.ini', 'section': 'General', 'key': 'sLanguage', 'value': 'A\nB'},
                    {'file': 'Fallout.ini', 'section': 'General', 'key': 'x', 'value': '1'}):
            try:
                g.write({'changes': [bad]})
                raise AssertionError('written: %r' % bad)
            except ValueError:
                pass
        # (refused while Skyrim runs or Play here has the files changed)
        g.busy_reason = lambda: 'Skyrim is running'
        try:
            g.write({'changes': [{'file': 'Skyrim.ini', 'section': 'General', 'key': 'sLanguage', 'value': 'GERMAN'}]})
            raise AssertionError('written while the game runs')
        except ValueError:
            pass
        g.busy_reason = lambda: None
        assert 'sLanguage=ENGLISH' in t.text('Skyrim.ini')
        # (Put back: the files as they were before that save; the ones put back over kept too)
        ls = g.read()['last_saved']
        assert ls and ls['files'] == ['Skyrim.ini', 'SkyrimPrefs.ini'], ls
        g.put_back()
        prefs = t.text('SkyrimPrefs.ini')
        assert 'fShadowDistance=10000.0000' in prefs and 'bInvertYValues = 0' in prefs
        assert 'fDefaultWorldFOV' not in t.text('Skyrim.ini')
        assert sum(1 for n in os.listdir(os.path.join(t.out, 'backups', 'ini')) if 'before put back' in n) == 2
    finally:
        t.close()


def test_game_settings_custom_ini_wins():
    """SkyrimCustom.ini: a line there wins over Skyrim.ini's, is changed there, and going back takes it out (Skyrim.ini's
    value counts again); a Skyrim.ini line with no documented default is taken out to go back to the game's own
    value; a file in the Windows code page stays in it; a file Save made is taken away again by Put back."""
    t = _GameSettingsCopy(prefs='[Display]\nfShadowDistance=8000.0000\n',
                          custom='[Display]\nfDefaultWorldFOV=95\n[Papyrus]\nbEnableLogging=1\n')
    g = t.g
    t.put('Skyrim.ini', '[Display]\nfDefaultWorldFOV=80\n[GeneralWarnings]\nSGeneralMasterMismatchWarning=Fichiers maîtres\n',
          enc='cp1252')
    try:
        rows = t.rows()
        fov = rows[('SkyrimCustom.ini', 'fDefaultWorldFOV')]
        assert fov['value'] == '95' and fov['src'] == 'SkyrimCustom.ini' and fov['home'] == 'Skyrim.ini' and fov['changed']
        assert 'wins over Skyrim.ini (80)' in fov['over'], fov['over']
        assert ('Skyrim.ini', 'fDefaultWorldFOV') not in rows
        log = rows[('SkyrimCustom.ini', 'bEnableLogging')]
        assert log['default'] == '0' and log['changed']
        g.write({'changes': [{'file': 'SkyrimCustom.ini', 'section': 'Display', 'key': 'fDefaultWorldFOV', 'value': '100'}]})
        assert 'fDefaultWorldFOV=100' in t.text('SkyrimCustom.ini') and 'fDefaultWorldFOV=80' in t.text('Skyrim.ini', enc='cp1252')
        g.write({'changes': [{'file': 'SkyrimCustom.ini', 'section': 'Display', 'key': 'fDefaultWorldFOV', 'value': None}]})
        assert 'fDefaultWorldFOV' not in t.text('SkyrimCustom.ini') and '[Papyrus]' in t.text('SkyrimCustom.ini')
        fov = t.rows()[('Skyrim.ini', 'fDefaultWorldFOV')]
        assert fov['value'] == '80' and fov['src'] == 'Skyrim.ini' and not fov['over']
        g.write({'changes': [{'file': 'Skyrim.ini', 'section': 'Display', 'key': 'fDefaultWorldFOV', 'value': None}]})
        sk = t.text('Skyrim.ini', enc='cp1252')
        assert 'fDefaultWorldFOV' not in sk and 'Fichiers maîtres' in sk, sk
        # (a file that wasn't there: made by Save, taken away by Put back and kept in backups)
        os.remove(os.path.join(t.ini, 'SkyrimCustom.ini'))
        time.sleep(1.1)                     # (backups are named by the second)
        g.write({'changes': [{'file': 'SkyrimCustom.ini', 'section': 'Display', 'key': 'fGamma', 'value': '1.1'}]})
        assert t.text('SkyrimCustom.ini').split('\n')[:2] == ['[Display]', 'fGamma=1.1']
        ls = g.read()['last_saved']
        assert ls['files'] == ['SkyrimCustom.ini'] and ls['new'] == ['SkyrimCustom.ini'], ls
        g.put_back()
        assert not os.path.exists(os.path.join(t.ini, 'SkyrimCustom.ini'))
    finally:
        t.close()


def test_game_settings_skse_plugins():
    """SKSE plugins' own settings files (SSE Engine Fixes' EngineFixes.toml, SSE Display Tweaks' SSEDisplayTweaks.ini)
    shown as their own groups, what each does from the comments above it, changed with the same care: inline comments,
    true/false, quotes and decimals kept; a line can't be removed or made up; one not installed isn't shown."""
    toml = ('# SSE Engine Fixes\n[EngineFixes]\nVerboseLogging = false\n\n[Patches]\n# Makes the game wait less\n'
            '# when sleeping.\nSleepWaitTime = false  # off by default\nSleepWaitTimeModifier = 0.3\n'
            'MaxStdio = 8192\n[Fixes]\nArcheryDownwardAiming = true\nLogFile = "EngineFixes.log"\n')
    t = _GameSettingsCopy(prefs='[Display]\nfGamma=1.0000\n', main='[General]\nsLanguage=ENGLISH\n',
                          configs={'EngineFixes.toml': toml})
    g = t.g
    try:
        got = g.read()
        assert 'SSE Engine Fixes' in got['groups'] and 'SSE Display Tweaks' not in got['groups']
        assert [f['name'] for f in got['files'] if f['kind'] == 'plugin'] == ['EngineFixes.toml']
        rows = t.rows()
        sw = rows[('EngineFixes.toml', 'SleepWaitTime')]
        assert sw['kind'] == 'bool' and sw['value'] == 'false' and sw['help'] == 'Makes the game wait less when sleeping.'
        assert sw['group'] == 'SSE Engine Fixes' and sw['section'] == 'Patches' and not rows[('EngineFixes.toml', 'MaxStdio')]['help']
        assert rows[('EngineFixes.toml', 'LogFile')]['value'] == 'EngineFixes.log' and rows[('EngineFixes.toml', 'LogFile')]['kind'] == 'text'
        assert rows[('EngineFixes.toml', 'SleepWaitTimeModifier')]['kind'] == 'float'
        g.write({'changes': [
            {'file': 'EngineFixes.toml', 'section': 'Patches', 'key': 'SleepWaitTime', 'value': '1'},
            {'file': 'EngineFixes.toml', 'section': 'Patches', 'key': 'SleepWaitTimeModifier', 'value': '0.5'},
            {'file': 'EngineFixes.toml', 'section': 'Fixes', 'key': 'LogFile', 'value': 'my "log".txt'}]})
        new = t.text('EngineFixes.toml', t.skse)
        assert 'SleepWaitTime = true  # off by default' in new and 'SleepWaitTimeModifier = 0.5' in new, new
        assert 'LogFile = "my \\"log\\".txt"' in new and new.count('\n') == toml.count('\n'), new
        assert t.rows()[('EngineFixes.toml', 'LogFile')]['value'] == 'my "log".txt'
        for bad in ({'file': 'EngineFixes.toml', 'section': 'Patches', 'key': 'MaxStdio', 'value': None},
                    {'file': 'EngineFixes.toml', 'section': 'Patches', 'key': 'MadeUp', 'value': '1'},
                    {'file': 'SSEDisplayTweaks.ini', 'section': 'Render', 'key': 'FramerateLimit', 'value': '60'}):
            try:
                g.write({'changes': [bad]})
                raise AssertionError('written: %r' % bad)
            except ValueError:
                pass
        assert t.text('EngineFixes.toml', t.skse) == new
        g.put_back()
        assert t.text('EngineFixes.toml', t.skse) == toml
        # (SSE Display Tweaks' ini: ; comments above, a ; after the value kept)
        t.put('SSEDisplayTweaks.ini', '[Render]\n; Frame rate limit (0 = off)\nFramerateLimit=0 ; in frames a second\n'
              'EnableVSync=true\n', t.skse)
        rows = t.rows()
        fr = rows[('SSEDisplayTweaks.ini', 'FramerateLimit')]
        assert fr['value'] == '0' and fr['kind'] == 'int' and fr['help'] == 'Frame rate limit (0 = off)', fr
        g.write({'changes': [{'file': 'SSEDisplayTweaks.ini', 'section': 'Render', 'key': 'FramerateLimit', 'value': '60'},
                             {'file': 'SSEDisplayTweaks.ini', 'section': 'Render', 'key': 'EnableVSync', 'value': '0'}]})
        assert t.text('SSEDisplayTweaks.ini', t.skse) == ('[Render]\n; Frame rate limit (0 = off)\nFramerateLimit=60 ; in '
                                                          'frames a second\nEnableVSync=false\n')
    finally:
        t.close()


def test_record_changes_round_trip():
    """Plain record fields changed and saved: the Iron Sword's name, value, damage and keywords, a leveled list's
    entries, a recipe's components; read back from the saved plugin through a new load, they are what was set."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    sword, lvl, recipe = by('IronSword'), by('LItemWeaponDaggerBlacksmith'), by('RecipeWeaponIronSword')
    plain = {i['path']: i for i in server.record_plain(sword)}
    kw = [k for k, _n in plain['KWDA']['value']] + [g.key(by('VendorItemWeapon'))]
    server.record_edit({'key': g.key(sword), 'set': {'FULL': 'Old Iron Sword', 'DATA.value': 60, 'DATA.damage': 11, 'KWDA': kw}})
    ingot = g.key(by('IngotIron'))
    server.record_edit({'key': g.key(lvl), 'set': {'LVLO': [{'level': 1, 'item': g.key(sword), 'count': 2},
                                                            {'level': 5, 'item': g.key(by('SteelSword')), 'count': 1}]}})
    needs = [{'item': k, 'count': c} for k, c in [(ingot, 3), (g.key(by('LeatherStrips')), 1), (g.key(by('Firewood01')), 2)]]
    server.record_edit({'key': g.key(recipe), 'set': {'CNTO': needs}})
    assert len(server.ED.undo) == 3 and len(server.ED.records) == 3
    espwrite.Writer(g, server.ED, 'Records.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Records.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    for f in (sword, lvl, recipe):
        assert g2.forms[f][0] == me, g.edid(f)
    p2 = {i['path']: i for i in server.record_plain(sword)}
    assert p2['FULL']['value'] == 'Old Iron Sword' and p2['DATA.value']['value'] == 60 and p2['DATA.damage']['value'] == 11
    assert p2['DATA.weight']['value'] == 9.0 and [k for k, _n in p2['KWDA']['value']] == kw
    l2 = {i['path']: i for i in server.record_plain(lvl)}['LVLO']['value']
    assert [(e['level'], e['item'][0], e['count']) for e in l2] == [(1, g.key(sword), 2), (5, g.key(by('SteelSword')), 1)]
    r2 = {i['path']: i for i in server.record_plain(recipe)}
    assert [(e['item'][0], e['count']) for e in r2['CNTO']['value']] == [(n['item'], n['count']) for n in needs]
    assert r2['CNAM']['value'] == g.key(sword)
    for p in g2.plugins:
        p.close()


def test_character_changes_round_trip():
    """A character's plain fields changed and saved: Lydia's name, level, health, a faction, a perk, inventory, and
    a spell for a character who had none (its SPCT/SPLO go where the game's order puts them)."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import schema
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    lydia = by('HousecarlWhiterun')
    plain = {i['path']: i for i in server.record_plain(lydia)}
    assert plain['RNAM']['name'] and plain['ACBS.flags']['value'] & 1      # (a Nord, female)
    facs = [{'faction': k, 'rank': r} for (k, _n), r in ((e['faction'], e['rank']) for e in plain['SNAM']['value'])]
    facs.append({'faction': g.key(by('CompanionsFaction')), 'rank': 2})
    perks = [{'perk': e['perk'][0], 'rank': e['rank']} for e in plain['PRKR']['value']] + [{'perk': g.key(by('Armsman00')), 'rank': 1}]
    inv = [{'item': g.key(by('IronSword')), 'count': 1}, {'item': g.key(by('Gold001')), 'count': 50}]
    server.record_edit({'key': g.key(lydia), 'set': {'FULL': 'Lydia the Bold', 'ACBS.level': 30, 'DNAM.hp': 250,
                                                    'SNAM': facs, 'PRKR': perks, 'CNTO': inv}})
    # someone with no spells at all gets one
    plain_npc = next(f for f in g.forms if g.forms[f][1].tag == 'NPC_' and g.forms[f][0] == 0 and
                     not {i['path']: i for i in server.record_plain(f)}['SPLO']['value'] and g.name(f))
    flames = g.key(by('Flames'))
    server.record_edit({'key': g.key(plain_npc), 'set': {'SPLO': [flames]}})
    espwrite.Writer(g, server.ED, 'People.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'People.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    assert g2.forms[lydia][0] == me and g2.forms[plain_npc][0] == me
    p2 = {i['path']: i for i in server.record_plain(lydia)}
    assert p2['FULL']['value'] == 'Lydia the Bold' and p2['ACBS.level']['value'] == 30 and p2['DNAM.hp']['value'] == 250
    assert [(e['faction'][0], e['rank']) for e in p2['SNAM']['value']] == [(f['faction'], f['rank']) for f in facs]
    assert [(e['perk'][0], e['rank']) for e in p2['PRKR']['value']] == [(p['perk'], p['rank']) for p in perks]
    assert [(e['item'][0], e['count']) for e in p2['CNTO']['value']] == [(i['item'], i['count']) for i in inv]
    assert p2['RNAM']['value'] == plain['RNAM']['value'] and p2['DNAM.skill0']['value'] == plain['DNAM.skill0']['value']
    s2 = {i['path']: i for i in server.record_plain(plain_npc)}
    assert [k for k, _n in s2['SPLO']['value']] == [flames]
    i, rec = g2.forms[plain_npc]
    tags = [t for t, _b in tes4.iter_subrecords(g2.plugins[i].data(rec))]
    pos = [schema.ORDER['NPC_'].index(t) for t in tags if t in schema.ORDER['NPC_']]
    assert pos == sorted(pos), tags
    assert tags.index('SPCT') + 1 == tags.index('SPLO')
    for p in g2.plugins:
        p.close()


def test_effect_changes_round_trip():
    """Potions, spells, enchantments: a potion's value and magnitude, Flames' cost and a second effect, and an
    enchantment whose effects have conditions, its first effect made stronger: the conditions stay with their effect."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    rows = lambda f: {i['path']: i for i in server.record_plain(f)}
    send = lambda f: [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items() if k not in ('_conds', 'conds')} for r in rows(f)['EFID']['value']]
    potion, flames = by('RestoreHealth01'), by('Flames')
    eff = send(potion)
    eff[0]['magnitude'] = 40.0
    server.record_edit({'key': g.key(potion), 'set': {'ENIT.value': 30, 'EFID': eff}})
    fl = send(flames) + [{'effect': g.key(by('FrostDamageConcAimed')), 'magnitude': 3.0, 'area': 0, 'duration': 1}]
    server.record_edit({'key': g.key(flames), 'set': {'SPIT.cost': 20, 'EFID': fl}})
    ench = next(f for f in g.forms if g.forms[f][1].tag == 'ENCH' and g.forms[f][0] == 0 and
                len(rows(f)['EFID']['value']) >= 2 and rows(f)['EFID']['value'][1]['_conds'])
    before = [(r['effect'][0], r['_conds']) for r in rows(ench)['EFID']['value']]
    en = send(ench)
    en[0]['magnitude'] = en[0]['magnitude'] + 5
    server.record_edit({'key': g.key(ench), 'set': {'EFID': en}})
    espwrite.Writer(g, server.ED, 'Magic.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Magic.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    assert all(g2.forms[f][0] == me for f in (potion, flames, ench))
    p2 = rows(potion)
    assert p2['ENIT.value']['value'] == 30 and p2['EFID']['value'][0]['magnitude'] == 40.0
    f2 = rows(flames)
    assert f2['SPIT.cost']['value'] == 20 and [r['effect'][0] for r in f2['EFID']['value']] == [r['effect'] for r in fl]
    assert f2['EFID']['value'][-1]['magnitude'] == 3.0 and f2['EFID']['value'][-1]['duration'] == 1
    e2 = rows(ench)['EFID']['value']
    assert [(r['effect'][0], r['_conds']) for r in e2] == before
    assert abs(e2[0]['magnitude'] - en[0]['magnitude']) < 1e-4
    for p in g2.plugins:
        p.close()


def test_new_records_round_trip():
    """New records: a copy of the Iron Sword renamed and made stronger, a copy of that copy, a leveled list pointing
    at the new sword; deleting a new record something uses is refused; editor IDs are checked. Saved and read back,
    the new ones are the plugin's own forms with what was set, and the list points at the new sword."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    sword, lvl = by('IronSword'), by('LItemWeaponDaggerBlacksmith')
    k1 = server.record_new({'from': g.key(sword)})['key']
    assert server.ED.records['%' + k1]['EDID'] == 'IronSwordCopy'
    server.record_edit({'key': k1, 'set': {'FULL': 'Sword of Tests: the Second', 'DATA.damage': 13, 'EDID': 'SkyforgeTestSword'}})
    for bad in ('IronSword', 'has space'):
        try:
            server.record_edit({'key': k1, 'set': {'EDID': bad}})
            raise AssertionError('editor ID %r was let through' % bad)
        except ValueError:
            pass
    k2 = server.record_new({'from': k1})['key']
    assert server.ED.records['%' + k2]['EDID'] == 'SkyforgeTestSwordCopy'
    p2 = {i['path']: i for i in server.record_plain(k2)}
    assert p2['DATA.damage']['value'] == 13 and p2['FULL']['value'] == 'Sword of Tests: the Second'
    server.record_edit({'key': k2, 'set': {'FULL': 'Sword of Tests III', 'DATA.value': 99}})
    server.record_edit({'key': g.key(lvl), 'set': {'LVLO': [{'level': 1, 'item': k1, 'count': 1}]}})
    assert [e['item'][1] for e in {i['path']: i for i in server.record_plain(lvl)}['LVLO']['value']] == ['Sword of Tests: the Second']
    try:
        server.record_delete({'key': k1})
        raise AssertionError('deleted a record a list uses')
    except ValueError:
        pass
    assert any(r['key'] == k1 for r in server.records('WEAP', 'tests')['records'])
    espwrite.Writer(g, server.ED, 'New.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'New.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    s1, s2 = [next(f for f in g2.forms if g2.edid(f) == e) for e in ('SkyforgeTestSword', 'SkyforgeTestSwordCopy')]
    assert s1 >> 24 == me and s2 >> 24 == me and s1 != s2
    q1, q2 = ({i['path']: i for i in server.record_plain(f)} for f in (s1, s2))
    assert q1['FULL']['value'] == 'Sword of Tests: the Second' and q1['DATA.damage']['value'] == 13 and q1['DATA.weight']['value'] == 9.0
    assert q2['FULL']['value'] == 'Sword of Tests III' and q2['DATA.value']['value'] == 99 and q2['DATA.damage']['value'] == 13
    assert q1['KWDA']['value'] == {i['path']: i for i in server.record_plain(sword)}['KWDA']['value']
    l2 = {i['path']: i for i in server.record_plain(lvl)}['LVLO']['value']
    assert [e['item'][0] for e in l2] == [g2.key(s1)]
    for p in g2.plugins:
        p.close()


def test_place_new_record_before_save():
    """A new record placed before Save: drawn as the record it copies but named as itself, deleting it is refused
    while it's placed, and saved, the reference's base is the plugin's own new form."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    sword = next(f for f in g.forms if g.edid(f) == 'IronSword')
    k = server.record_new({'from': g.key(sword)})['key']
    server.record_edit({'key': k, 'set': {'EDID': 'SkyforgePlacedBlade', 'FULL': 'Placed Blade'}})
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    got = server.place({'cell': room, 'items': [{'base': k, 'p': [10, 20, 30, 0, 0, 0]}]})
    t = next(t for t in server.cell(room)['things'] if t['key'] == got['keys'][0])
    assert t['bkey'] == k and t['name'] == 'Placed Blade' and t['model'] and t['state'] == 'new'
    assert server.card(got['keys'][0])['base']['name'] == 'Placed Blade'
    try:
        server.record_delete({'key': k})
        raise AssertionError('deleted a placed record')
    except ValueError as e:
        assert 'placed' in str(e)
    espwrite.Writer(g, server.ED, 'Placed.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Placed.esp')])
    me = len(g2.plugins) - 1
    blade = next(f for f in g2.forms if g2.edid(f) == 'SkyforgePlacedBlade')
    refs = [r for r in g2.refs(g2.from_key(room)) if r['base'] == blade]
    assert blade >> 24 == me and len(refs) == 1 and refs[0]['ref'] >> 24 == me
    assert [round(v) for v in refs[0]['pos']] == [10, 20, 30]
    for p in g2.plugins:
        p.close()


def test_more_types_round_trip():
    """The second batch of types: a leveled character's entries, an outfit and a form list grown, a global's value,
    a magic effect's cost and flags, a light's radius and colour, a door's sound, a class's weights, a new keyword."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    edid_of = {}
    for f in g.forms:
        edid_of.setdefault(g.edid(f), f)
    by = lambda e: edid_of[e]
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    first = lambda t: next(f for f in g.forms if g.forms[f][1].tag == t and g.forms[f][0] == 0 and g.edid(f))
    lvln, otft, flst, glob, mgef, ligh, door, clas, kywd = [first(t) for t in ('LVLN', 'OTFT', 'FLST', 'GLOB', 'MGEF', 'LIGH', 'DOOR', 'CLAS', 'KYWD')]
    lydia, sword = g.key(by('HousecarlWhiterun')), g.key(by('IronSword'))
    sets = {
        lvln: {'LVLO': [{'level': 3, 'item': lydia, 'count': 1}]},
        otft: {'INAM': [k for k, _n in plain(otft)['INAM']['value']] + [sword]},
        flst: {'LNAM': [k for k, _n in plain(flst)['LNAM']['value']] + [sword]},
        glob: {'FLTV.value': 42.5},
        mgef: {'DATA.cost': 7.25, 'DATA.flags': plain(mgef)['DATA.flags']['value'] | 0x8000},
        ligh: {'DATA.radius': 777, 'DATA.r': 12},
        door: {'SNAM': g.key(next(f for f in g.forms if g.forms[f][1].tag == 'SNDR'))},
        clas: {'DATA.hw': 9, 'DATA.w3': 4},
    }
    for f, s in sets.items():
        server.record_edit({'key': g.key(f), 'set': s})
    kw = server.record_new({'from': g.key(kywd)})['key']
    server.record_edit({'key': kw, 'set': {'EDID': 'SkyforgeTestKeyword'}})
    server.record_edit({'key': g.key(by('IronSword')), 'set': {'KWDA': [k for k, _n in plain(by('IronSword'))['KWDA']['value']] + [kw]}})
    espwrite.Writer(g, server.ED, 'More.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'More.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    for f, s in sets.items():
        assert g2.forms[f][0] == me, g.edid(f)
        p2 = {i['path']: i for i in server.record_plain(f)}
        for path, v in s.items():
            got = p2[path]['value']
            if isinstance(got, list):
                got = [x['item'][0] if isinstance(x, dict) and 'item' in x else x[0] if isinstance(x, list) else x for x in got]
                v = [x['item'] if isinstance(x, dict) else x for x in v]
            assert got == v, (g.edid(f), path, got, v)
    new_kw = next(f for f in g2.forms if g2.edid(f) == 'SkyforgeTestKeyword')
    assert g2.key(new_kw) in [k for k, _n in {i['path']: i for i in server.record_plain(by('IronSword'))}['KWDA']['value']]
    for p in g2.plugins:
        p.close()


def test_condition_changes_round_trip():
    """Conditions: a recipe gets 'HasPerk Steel Smithing == 1' run on the player's reference; one of Ice Storm's
    effects has a condition's comparison and value changed and one taken out; the other effects' conditions stay."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import condfuncs
    assert condfuncs.functions().get(448, {}).get('name') == 'HasPerk'
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    recipe, storm = by('RecipeWeaponIronSword'), g.from_key('Skyrim.esm:10FE20')
    steel = g.key(by('SteelSmithing'))
    cond = {'fn': 448, 'op': 0, 'value': 1, 'run': 2, 'ref': 'Skyrim.esm:000014', 'p1': [steel, ''], 'p2': 0, 'p3': -1,
            'or': False, 'flags': 0}
    server.record_edit({'key': g.key(recipe), 'set': {'CTDA': plain(recipe)['CTDA']['value'] + [cond]}})
    effs = plain(storm)['EFID']['value']
    before = [[(c['fn'], c['op'], c['value']) for c in e['conds']] for e in effs]
    rows = [{'effect': e['effect'][0], 'magnitude': e['magnitude'], 'area': e['area'], 'duration': e['duration'], '_n': e['_n']} for e in effs]
    conds = effs[1]['conds']
    conds[0]['op'], conds[0]['value'] = 3, 0.5
    rows[1]['conds'] = conds[:1] + conds[2:]
    server.record_edit({'key': g.key(storm), 'set': {'EFID': rows}})
    espwrite.Writer(g, server.ED, 'Conds.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Conds.esp')])
    server.GD, server.ED = g2, edits.Edits()
    rc = plain(recipe)['CTDA']['value'][-1]
    assert rc['name'] == 'HasPerk' and rc['p1'][0] == steel and rc['run'] == 2 and rc['ref'][0] == 'Skyrim.esm:000014'
    assert rc['op'] == 0 and rc['value'] == 1.0
    e2 = plain(storm)['EFID']['value']
    after = [[(c['fn'], c['op'], c['value']) for c in e['conds']] for e in e2]
    want = [list(x) for x in before]
    want[1] = [(want[1][0][0], 3, 0.5)] + want[1][2:]
    assert after == want, (after, want)
    for p in g2.plugins:
        p.close()


def test_third_batch_round_trip():
    """Factions, shouts, texture sets, armour addons, encounter zones, locations, projectiles, messages: one change
    each, saved and read back."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    edid_of = {}
    for f in g.forms:
        edid_of.setdefault(g.edid(f), f)
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    first = lambda t, need=None: next(f for f in g.forms if g.forms[f][1].tag == t and g.forms[f][0] == 0 and g.edid(f)
                                      and (need is None or need(plain(f))))
    fact = first('FACT', lambda p: 'CRVA.murder' in p)
    shou = first('SHOU', lambda p: p['SNAM']['value'])
    txst = first('TXST', lambda p: p['TX00']['value'])
    arma = first('ARMA')
    eczn, lctn, proj, mesg = first('ECZN'), first('LCTN'), first('PROJ'), first('MESG')
    other = g.key(edid_of['CompanionsFaction'])
    rel = [{'faction': e['faction'][0], 'mod': e['mod'], 'reaction': e['reaction']} for e in plain(fact)['XNAM']['value']]
    words = [{'word': e['word'][0], 'spell': e['spell'][0], 'recovery': e['recovery']} for e in plain(shou)['SNAM']['value']]
    words[0]['recovery'] = 4.5
    sets = {
        fact: {'CRVA.murder': 1234, 'XNAM': rel + [{'faction': other, 'mod': 10, 'reaction': 3}]},
        shou: {'SNAM': words},
        txst: {'TX00': 'textures\\skyforge\\test_d.dds'},
        arma: {'MODL': [k for k, _n in plain(arma)['MODL']['value']] + [g.key(edid_of['ElderRace'])]},
        eczn: {'DATA.min': 7, 'DATA.max': 33},
        lctn: {'FULL': 'Skyforge Test Place'},
        proj: {'DATA.speed': 5000.0},
        mesg: {'DESC': 'A test message.'},
    }
    for f, s in sets.items():
        server.record_edit({'key': g.key(f), 'set': s})
    espwrite.Writer(g, server.ED, 'Third.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Third.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    for f, s in sets.items():
        assert g2.forms[f][0] == me, g.edid(f)
        p2 = {i['path']: i for i in server.record_plain(f)}
        for path, v in s.items():
            got = p2[path]['value']
            if p2[path]['kind'] == 'list':
                got = [{c: (row[c][0] if mk == 'fid' else row[c]) for c, _l, mk in p2[path]['columns']} for row in got]
            elif p2[path]['kind'] == 'fids':
                got = [k for k, _n in got]
            assert got == v, (g.edid(f), path, got, v)
    for p in g2.plugins:
        p.close()


def test_scripts_compile():
    """Papyrus through the CK's compiler (when it's installed): a good script makes a .pex, a bad one's errors come
    back with their lines. Everything in temporary folders: the game's sources from Scripts.zip, the script, the
    output (Data isn't written)."""
    import tempfile
    import zipfile
    import scripts
    st = scripts.status()
    if not (st['compiler'] and st['zip']):
        print('      (no Creation Kit: skipped)')
        return
    w = scripts.where()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    src, mine, out = (os.path.join(tmp, d) for d in ('src', 'mine', 'out'))
    for d in (mine, out):
        os.makedirs(d)
    with zipfile.ZipFile(w['zip']) as z:
        z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
    vanilla = os.path.join(src, 'Source', 'Scripts')
    open(os.path.join(mine, 'SkyforgeTestGood.psc'), 'w').write(
        'Scriptname SkyforgeTestGood extends ObjectReference\n\nInt Property Count = 3 Auto\n\n'
        'Event OnActivate(ObjectReference akActionRef)\n\tDebug.Notification("Hello " + Count)\nEndEvent\n')
    open(os.path.join(mine, 'SkyforgeTestBad.psc'), 'w').write(
        'Scriptname SkyforgeTestBad extends ObjectReference\n\nEvent OnActivate(ObjectReference akActionRef)\n'
        '\tIntt x = 5\nEndEvent\n')
    good = scripts.compile('SkyforgeTestGood', extra_imports=[mine, vanilla], out_dir=out)
    assert good['ok'] and os.path.isfile(os.path.join(out, 'SkyforgeTestGood.pex')), good['log']
    bad = scripts.compile('SkyforgeTestBad', extra_imports=[mine, vanilla], out_dir=out)
    assert not bad['ok'] and bad['errors'] and bad['errors'][0]['line'] == 4, bad
    assert not os.path.exists(os.path.join(out, 'SkyforgeTestBad.pex'))
    # (the game's own read straight from the zip; a name that isn't one is refused)
    assert scripts.read('DefaultActivateSelf')['text'].lower().startswith('scriptname defaultactivateself')
    try:
        scripts.read('..\\evil')
        raise AssertionError('a path got through')
    except scripts.ScriptError:
        pass


def test_compile_under_mo2_says_why():
    """A tester, 6 Dec 2026: "trying to compile scripts gives USVFS proxy error". Started from MO2, the 32-bit
    compiler needs MO2's usvfs_proxy_x86.exe; when that fails (Windows refuses to start it, or it ends making nothing
    and saying no error) the message says why and the way round it (File > Data with the profile). Not under MO2,
    a refused start is a plain sentence. The compiler itself isn't run."""
    import subprocess
    import tempfile
    import mo2
    import scripts
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = (scripts.where, scripts.ready, subprocess.run, mo2.under_mo2)
    scripts.where = lambda *a, **k: {'compiler': os.path.join(tmp, 'PapyrusCompiler.exe'), 'game': tmp, 'out': tmp,
                                     'data': tmp}
    scripts.ready = lambda *a, **k: [tmp]
    try:
        for under in (True, False):
            mo2.under_mo2 = lambda u=under: u

            def refused(*a, **k):
                raise OSError(740, 'The requested operation requires elevation')
            subprocess.run = refused
            try:
                scripts.compile('Anything')
                raise AssertionError('a refused start passed')
            except scripts.ScriptError as e:
                assert ('usvfs_proxy_x86.exe' in str(e) and 'File › Data' in str(e)) == under, str(e)
                assert 'elevation' in str(e)
        mo2.under_mo2 = lambda: True
        subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 1, 'usvfs proxy failed', '')
        try:
            scripts.compile('Anything')
            raise AssertionError('nothing made, no error, passed')
        except scripts.ScriptError as e:
            assert 'usvfs_proxy_x86.exe' in str(e) and 'usvfs proxy failed' in str(e), str(e)
        mo2.under_mo2 = lambda: False
        got = scripts.compile('Anything')
        assert not got['ok'] and got['log'] == 'usvfs proxy failed', got
    finally:
        scripts.where, scripts.ready, subprocess.run, mo2.under_mo2 = keep


def test_attached_scripts_round_trip():
    """Scripts attached with properties: on the Iron Sword (a script with an int, an object, a string array), on a
    reference that has scripts (one value changed, then the reference moved: the scripts stay), on one that has none,
    and on a thing placed since Save. Saved and read back, each is what was set."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    sword = next(f for f in g.forms if g.edid(f) == 'IronSword')
    lydia = 'Skyrim.esm:0A2C8E'
    shape = lambda: {'version': 5, 'objfmt': 2, 'scripts': [{'name': 'SkyforgeTestScript', 'status': 0, 'props': [
        {'name': 'Count', 'type': 3, 'status': 1, 'value': 7},
        {'name': 'Friend', 'type': 1, 'status': 1, 'value': [lydia, '', -1]},
        {'name': 'Words', 'type': 12, 'status': 1, 'value': ['one', 'two']}]}]}
    server.vmad_set({'key': g.key(sword), 'vmad': shape()})
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = server.cell(room)['things']
    scripted = plain = None
    for t in things:
        if t['key'].startswith('+') or not t['key'].startswith('Skyrim.esm'):
            continue
        got = server.vmad_get(t['key'])
        if got['editable'] and got['vmad']['scripts'] and scripted is None:
            scripted = t['key']
        elif got['editable'] and not got['vmad']['scripts'] and plain is None:
            plain = t['key']
    assert scripted and plain
    v = server.vmad_get(scripted)['vmad']
    v['scripts'][0]['props'].append({'name': 'SkyforgeExtra', 'type': 4, 'status': 1, 'value': 2.5})
    server.vmad_set({'key': scripted, 'vmad': v})
    p0 = server._ref_state(scripted)['p']
    server.edit({'changes': [{'key': scripted, 'p': [p0[0] + 10] + list(p0[1:])}]})
    server.vmad_set({'key': plain, 'vmad': shape()})
    newref = server.place({'cell': room, 'items': [{'base': g.key(sword), 'p': [1, 2, 3, 0, 0, 0]}]})['keys'][0]
    server.vmad_set({'key': newref, 'vmad': shape()})
    try:
        server.vmad_set({'key': plain, 'vmad': {'version': 5, 'objfmt': 2, 'scripts': [{'name': 'X', 'status': 0, 'props': [
            {'name': 'P', 'type': 1, 'status': 1, 'value': [newref, '', -1]}]}]}})
        raise AssertionError('pointed a script at an unsaved thing')
    except ValueError:
        pass
    espwrite.Writer(g, server.ED, 'Attach.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Attach.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    simple = lambda d: [(s['name'], [(p['name'], p['type'], p['value'][:1] + p['value'][2:] if p['type'] == 1 else p['value'])
                                     for p in s['props']]) for s in d['scripts']]
    assert simple(server.vmad_get(g.key(sword))['vmad']) == simple(shape())
    assert simple(server.vmad_get(plain)['vmad']) == simple(shape())
    assert simple(server.vmad_get(scripted)['vmad']) == simple(v)
    assert round(server._ref_state(scripted)['p'][0], 2) == round(p0[0] + 10, 2)
    mine = [r for r in g2.refs(g2.from_key(room)) if r['ref'] >> 24 == me and r['base'] == sword]
    assert len(mine) == 1 and simple(server.vmad_get(g2.key(mine[0]['ref']))['vmad']) == simple(shape())
    for p in g2.plugins:
        p.close()


def test_ref_props_round_trip():
    """Every Reference card property (owner, lock, enable parent, linked refs, activate parents, location ref type,
    encounter zone, persistent, initially disabled, count, health, charge, level modifier, light radius and fade, map
    marker, ignored by sandbox) set on a game reference and on a thing placed since Save, pointing at game things and
    at new ones; a property taken away; two things changed in one Undo. Saved, read back, each is what was set."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    first = lambda t, edid=None: next(g.key(f) for f, (_i, r) in g.forms.items() if r.tag == t and (edid is None or g.edid(f) == edid))
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if t['key'].startswith('Skyrim.esm')]
    door = next(t['key'] for t in things if t['type'] == 'DOOR')
    lamp = next(t['key'] for t in things if t['type'] == 'LIGH')
    others = [t['key'] for t in things if t['key'] not in (door, lamp)][:4]
    with_parent = next((t['key'] for t in things if server._props_of(t['key'])['parent']), None)
    sword = first('WEAP', 'IronSword')
    new1, new2 = server.place({'cell': room, 'items': [{'base': sword, 'p': [1, 2, 3, 0, 0, 0]},
                                                         {'base': sword, 'p': [4, 5, 6, 0, 0, 0]}]})['keys']
    fac, npc, key_, kw, lcrt, zone = first('FACT', 'CrimeFactionWhiterun'), first('NPC_'), first('KEYM'), first('KYWD'), first('LCRT'), first('ECZN')
    every = lambda parent, linked, act: {
        'owner': {'owner': fac, 'rank': 2}, 'lock': {'level': 75, 'key': key_, 'leveled': True},
        'parent': {'ref': parent, 'opposite': True, 'popin': True},
        'linked': [{'keyword': kw, 'ref': linked}, {'keyword': None, 'ref': others[1]}],
        'activate': {'parent_only': True, 'refs': [{'ref': act, 'delay': 0.5}]}, 'loctypes': [lcrt], 'zone': zone,
        'persistent': True, 'disabled': True, 'count': 12, 'health': 0.75, 'charge': 250.0, 'levelmod': 2,
        'radius': 512.0, 'light': {'fov': 1.0, 'fade': 2.5, 'cap': 0.0, 'bias': 1.0},
        'marker': {'name': 'Skyforge Spot', 'flags': 3, 'type': 4}, 'sandbox': True}
    want_game = every(new1, others[0], new2)             # (a game reference pointing at things placed since Save)
    want_new = every(others[2], new2, others[3])         # (a new one pointing at game things and a new one)
    want_new['owner'] = {'owner': npc, 'rank': None}
    undo0 = len(server.ED.undo)
    for k, v in want_game.items():
        server.ref_props_set({'key': door, 'set': {k: v}})
    for k, v in want_new.items():
        server.ref_props_set({'key': new1, 'set': {k: v}})
    assert len(server.ED.undo) == undo0 + len(want_game) + len(want_new)       # (one Undo a change)
    server.ref_props_set({'keys': [lamp, others[0]], 'set': {'radius': 300.0}})   # (two things, one Undo)
    assert len(server.ED.undo) == undo0 + len(want_game) + len(want_new) + 1
    assert server.ED.undo[-1][0] == 'Light radius (2 things)'
    if with_parent:
        server.ref_props_set({'key': with_parent, 'set': {'parent': None}})
    for bad in ({'key': door, 'set': {'owner': {'owner': key_}}}, {'key': door, 'set': {'parent': {'ref': door}}},
                {'key': door, 'set': {'lock': {'level': 7}}}, {'key': door, 'set': {'linked': [{'keyword': fac, 'ref': lamp}]}}):
        try:
            server.ref_props_set(bad)
            raise AssertionError('took %r' % bad)
        except ValueError:
            pass
    server.ref_props_set({'key': door, 'set': {'marker': {'flags': 3}}})   # (flags alone: name and type kept)
    assert server.ref_props(door)['props']['marker'] == want_game['marker'], server.ref_props(door)['props']['marker']
    assert server.ref_props(door)['props']['owner'] == want_game['owner']
    assert server.card(door)['lock']['level'] == 'Expert' and server.card(new1)['owner']['key'] == npc
    espwrite.Writer(g, server.ED, 'Props.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Props.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    mine = sorted([r['ref'] for r in g2.refs(g2.from_key(room)) if r['ref'] >> 24 == me and r['base'] == g2.from_key(sword)])
    assert len(mine) == 2
    saved = {new1: g2.key(mine[0]), new2: g2.key(mine[1])}
    fix = lambda v: saved.get(v, v) if isinstance(v, str) else [fix(x) for x in v] if isinstance(v, list) else \
        {k: fix(x) for k, x in v.items()} if isinstance(v, dict) else v
    for k, want in ((door, want_game), (saved[new1], want_new)):
        got = server.ref_props(k)['props']
        for name, v in fix(want).items():
            assert got[name] == v, (k, name, got[name], v)
    assert server.ref_props(lamp)['props']['radius'] == 300.0 and server.ref_props(others[0])['props']['radius'] == 300.0
    if with_parent:
        assert server.ref_props(with_parent)['props']['parent'] is None
    assert g2.forms[g2.from_key(door)][1].flags & 0xC00 == 0xC00
    for p in g2.plugins:
        p.close()


def test_quest_changes_round_trip():
    """A quest's stages and objectives: one stage's journal text changed, a new last stage that completes the quest,
    an objective's text changed and a new one with a map marker on the quest's first alias. Saved and read back,
    the rest of the quest (other stages' conditions, aliases, scripts and fragments) is as it was."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    q = next(f for f in g.forms if g.forms[f][1].tag == 'QUST' and g.forms[f][0] == 0 and g.edid(f) == 'MS13')
    p = plain(q)
    stages, objs, aliases = p['INDX']['value'], p['QOBJ']['value'], p['ALST']['value']
    assert stages and objs and aliases
    before_vmad = server.vmad_get(g.key(q))['vmad']
    stages[0]['logs'][0]['text'] = 'Skyforge was here.'
    last = max(s['index'] for s in stages) + 10
    stages.append({'index': last, 'flags': 0, 'unk': 0, 'logs': [{'flags': 1, 'text': 'It is done.', 'conds': [], 'next': ''}]})
    server.record_edit({'key': g.key(q), 'set': {'INDX': stages}})
    objs[0]['text'] = 'Find out what Skyforge does'
    objs.append({'index': 999, 'flags': 0, 'text': 'A new objective', 'targets': [{'alias': aliases[0]['id'], 'flags': 0, 'conds': []}]})
    server.record_edit({'key': g.key(q), 'set': {'QOBJ': objs}})
    espwrite.Writer(g, server.ED, 'Quest.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Quest.esp')])
    server.GD, server.ED = g2, edits.Edits()
    assert g2.forms[q][0] == len(g2.plugins) - 1
    p2 = plain(q)
    s2, o2 = p2['INDX']['value'], p2['QOBJ']['value']
    assert s2[0]['logs'][0]['text'] == 'Skyforge was here.'
    assert s2[-1]['index'] == last and s2[-1]['logs'][0]['flags'] == 1 and s2[-1]['logs'][0]['text'] == 'It is done.'
    strip = lambda rows: [[(c['fn'], c['op'], c['value'] if 'value' in c else c['glob'][0]) for lg in s['logs'] for c in lg['conds']] for s in rows]
    assert strip(s2[:-1]) == strip(stages[:-1])
    assert o2[0]['text'] == 'Find out what Skyforge does' and o2[-1]['index'] == 999
    assert o2[-1]['targets'][0]['alias'] == aliases[0]['id']
    assert [a['name'] for a in p2['ALST']['value']] == [a['name'] for a in aliases]
    after_vmad = server.vmad_get(g.key(q))['vmad']
    frag = lambda d: [(f['stage'], f['function']) for f in (d.get('quest') or {}).get('fragments', [])]
    assert frag(after_vmad) == frag(before_vmad) and len(after_vmad['scripts']) == len(before_vmad['scripts'])
    for p_ in g2.plugins:
        p_.close()


def test_quest_aliases_round_trip():
    """A quest's aliases: one renamed and given a keyword, a new reference alias filled with Lydia (a spell, an
    item), a new location alias (Whiterun), an objective's marker on the new alias. Saved and read back; the next
    alias ID (ANAM) covers the new ones; the untouched aliases are as they were."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    edid_of = {}
    for f in g.forms:
        edid_of.setdefault(g.edid(f), f)
    key = lambda e: g.key(edid_of[e])
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    q = edid_of['MS13']
    al = plain(q)['ALST']['value']
    keep = [dict(a) for a in al[2:]]
    al[0]['name'] = 'SkyforgeRenamed'
    al[1]['keywords'] = al[1]['keywords'] + [[key('VendorItemWeapon'), '']]
    nid = max(a['id'] for a in al) + 1
    al.append({'id': nid, 'location': False, 'name': 'SkyforgeLydia', 'flags': 0x2, 'fill': 'unique',
               'f': {'what': [key('HousecarlWhiterun'), '']}, 'conds': [], 'keywords': [], 'items': [{'item': [key('IronSword'), ''], 'count': 2}],
               'spells': [[key('Flames'), '']], 'factions': [], 'packages': [], 'display': ''})
    al.append({'id': nid + 1, 'location': True, 'name': 'SkyforgeTown', 'flags': 0, 'fill': 'location',
               'f': {'what': [key('WhiterunLocation'), '']}, 'conds': [], 'keywords': [], 'items': [], 'spells': [],
               'factions': [], 'packages': [], 'display': ''})
    server.record_edit({'key': g.key(q), 'set': {'ALST': al}})
    objs = plain(q)['QOBJ']['value']
    objs[0]['targets'] = [{'alias': nid, 'flags': 0, 'conds': []}]
    server.record_edit({'key': g.key(q), 'set': {'QOBJ': objs}})
    espwrite.Writer(g, server.ED, 'Aliases.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Aliases.esp')])
    server.GD, server.ED = g2, edits.Edits()
    p2 = plain(q)
    a2 = {a['id']: a for a in p2['ALST']['value']}
    assert a2[al[0]['id']]['name'] == 'SkyforgeRenamed'
    assert [k[0] for k in a2[al[1]['id']]['keywords']][-1] == key('VendorItemWeapon')
    lyd = a2[nid]
    assert lyd['name'] == 'SkyforgeLydia' and lyd['fill'] == 'unique' and lyd['f']['what'][0] == key('HousecarlWhiterun')
    assert lyd['flags'] == 0x2 and [(i['item'][0], i['count']) for i in lyd['items']] == [(key('IronSword'), 2)]
    assert [s[0] for s in lyd['spells']] == [key('Flames')]
    town = a2[nid + 1]
    assert town['location'] and town['fill'] == 'location' and town['f']['what'][0] == key('WhiterunLocation')
    assert p2['QOBJ']['value'][0]['targets'][0]['alias'] == nid
    for a in keep:
        b = a2[a['id']]
        assert (b['name'], b['fill'], b['flags'], len(b['conds'])) == (a['name'], a['fill'], a['flags'], len(a['conds']))
    i2, rec = g2.forms[q]
    anam = next(b for t, b in tes4.iter_subrecords(g2.plugins[i2].data(rec)) if t == 'ANAM')
    assert struct.unpack('<I', anam)[0] >= nid + 2
    for p_ in g2.plugins:
        p_.close()


def test_quest_fragments():
    """Stage fragments the CK's way (when it's installed), in temporary folders only: MS13's stage 10 fragment
    changed (its script rebuilt with every other fragment, compiled against the game's sources), and a copy of
    a quest given a fragment of its own (its own QF_ script, not the original's). Saved and read back, the quests'
    VMAD name the right functions and the copy's alias properties point at the copy."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import scripts
    import server
    import fragments
    if not (scripts.status()['compiler'] and scripts.status()['zip']):
        print('      (no Creation Kit: skipped)')
        return
    g = game()
    server.GD, server.ED = g, edits.Edits()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(tmp, 'backups')
    src, mine, out = (os.path.join(tmp, d) for d in ('src', 'mine', 'out'))
    for d in (mine, out):
        os.makedirs(d)
    with zipfile.ZipFile(scripts.where()['zip']) as z:
        z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
    vanilla = os.path.join(src, 'Source', 'Scripts')
    ms13 = g.key(next(f for f in g.forms if g.edid(f) == 'MS13'))
    before = server.quest_fragments(ms13)
    f10 = next(f for f in before['fragments'] if f['stage'] == 10 and f['log'] == 0)
    code = f10['code'] + '\nDebug.Notification("Skyforge was here")'
    got = server.quest_fragment_set({'key': ms13, 'stage': 10, 'log': 0, 'code': code}, folder=mine,
                                    extra_imports=[vanilla], out_dir=out)
    assert got['ok'], got.get('log')
    assert os.path.isfile(os.path.join(out, before['script'] + '.pex'))
    text = open(os.path.join(mine, before['script'] + '.psc')).read()
    parsed = fragments.parse(text)
    assert parsed['fragments'][f10['function']]['code'].endswith('Debug.Notification("Skyforge was here")')
    assert len(parsed['fragments']) == len(before['fragments'])
    for f in before['fragments']:
        if f['function'] != f10['function']:
            assert parsed['fragments'][f['function']]['code'] == f['code'], f['function']
    # a copy of a quest without fragments of its own gets QF_<its editor ID>
    plainq = next(f for f in g.forms if g.forms[f][1].tag == 'QUST' and g.forms[f][0] == 0 and g.edid(f)
                  and not (server.vmad_get(g.key(f))['vmad'].get('quest') or {}).get('fragments')
                  and {p['path']: p for p in server.record_plain(f)}['INDX']['value']
                  and {p['path']: p for p in server.record_plain(f)}['ALST']['value'])
    k = server.record_new({'from': g.key(plainq)})['key']
    server.record_edit({'key': k, 'set': {'EDID': 'SkyforgeFragTest'}})
    st = {p['path']: p for p in server.record_plain(k)}['INDX']['value'][0]['index']
    got = server.quest_fragment_set({'key': k, 'stage': st, 'log': 0, 'code': 'Debug.Notification("new quest")'},
                                    folder=mine, extra_imports=[vanilla], out_dir=out)
    assert got['ok'] and got['script'] == 'QF_SkyforgeFragTest', got
    assert os.path.isfile(os.path.join(out, 'QF_SkyforgeFragTest.pex'))
    espwrite.Writer(g, server.ED, 'Frags.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Frags.esp')])
    server.GD, server.ED = g2, edits.Edits()
    v1 = server.vmad_get(ms13)['vmad']
    assert [(f['stage'], f['function']) for f in v1['quest']['fragments']] == [(f['stage'], f['function']) for f in before['fragments']]
    nq = next(f for f in g2.forms if g2.edid(f) == 'SkyforgeFragTest')
    v2 = server.vmad_get(g2.key(nq))['vmad']
    assert v2['quest']['file'] == 'QF_SkyforgeFragTest' and v2['quest']['fragments'][0]['stage'] == st
    qf = next(s for s in v2['scripts'] if s['name'] == 'QF_SkyforgeFragTest')
    assert qf['props'] and all(p['value'][0] == g2.key(nq) for p in qf['props'] if p['name'].startswith('Alias_'))
    for p_ in g2.plugins:
        p_.close()


def test_npc_dialogue_round_trip():
    """A person's dialogue: a line for Lydia makes the plugin's dialogue quest (starts with the game), a top-level
    branch, the topic and the response (GetIsID Lydia); a second answer under it; a line's text changed; a game
    response's text changed too (an override in its topic's group, the topic copied along). Saved: the responses sit
    under their topic, TIFC counts them, the SEQ file names the quest; her Dialogue card reads it all back."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    lydia = 'Skyrim.esm:0A2C8E'
    first = server.dialogue_add({'npc': lydia, 'player': 'Do you like Skyforge?', 'says': 'I am sworn to carry your burdens.'})
    server.dialogue_add({'npc': lydia, 'topic': first['topic'], 'says': 'And a second answer.'})
    server.dialogue_line({'info': first['info'], 'text': 'I am sworn to carry your mods.'})
    game_line = server.npc_dialogue(lydia)['topics'][0]['lines'][0]
    assert not game_line['new']
    server.dialogue_line({'info': game_line['info'], 'text': 'Skyforge changed this.'})
    server.dialogue_greeting({'npc': lydia, 'says': 'My Thane.'})
    w = espwrite.Writer(g, server.ED, 'Talk.esp', out)
    res = w.write()
    # (a silent voice file for each of the plugin's own lines, in Lydia's voice type's folder)
    voice = os.path.join(out, 'Sound', 'Voice', 'Talk.esp', 'FemaleEvenToned')
    wavs = sorted(os.listdir(voice))
    assert res['voices'] == 3 and len(wavs) == 3 and all(w_.endswith('_1.wav') for w_ in wavs), wavs
    assert any('_SkyforgeHello_' in w_ for w_ in wavs)
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Talk.esp')])
    server.GD, server.ED = g2, edits.Edits()
    me = len(g2.plugins) - 1
    tags = sorted(g2.forms[f][1].tag for f in g2.forms if f >> 24 == me)
    assert tags == ['DIAL', 'DIAL', 'DLBR', 'INFO', 'INFO', 'INFO', 'QUST'], tags
    # (the greeting's topic is a Hello, not the plain topic made just before it: 11 Dec 2026 a template cache keyed by
    # type alone made greetings plain topics that never played)
    snams = sorted(g2.plugins[me].fields(g2.forms[f][1]).get('SNAM') for f in g2.forms
                   if f >> 24 == me and g2.forms[f][1].tag == 'DIAL')
    assert snams == [b'CUST', b'HELO'], snams
    d = {t['player']: t for t in server.npc_dialogue(lydia)['topics']}
    mine = d['Do you like Skyforge?']
    assert [l['text'][0] for l in mine['lines']] == ['I am sworn to carry your mods.', 'And a second answer.']
    assert any(l['text'][0] == 'Skyforge changed this.' for t in d.values() for l in t['lines'])
    dial = g2.from_key(mine['topic'])
    i, rec = g2.forms[dial]
    assert struct.unpack('<I', g2.plugins[i].fields(rec)['TIFC'])[0] == 2
    q = next(f for f in g2.forms if f >> 24 == me and g2.forms[f][1].tag == 'QUST')
    seq = open(res['seq'], 'rb').read()
    assert struct.unpack('<I', seq) == (q & 0xFFFFFF | (len(w.masters) << 24),), (seq, hex(q))
    for p in g2.plugins:
        p.close()


def test_response_fragments():
    """A response's Begin / End fragments the CK's way (when it's installed), in temporary folders: one of Lydia's
    game lines gets a Begin fragment (TIF__<its form ID>), a new line an End one. Saved and read back, each response's
    VMAD names its script and function, and the script compiled."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import scripts
    import server
    import fragments
    if not (scripts.status()['compiler'] and scripts.status()['zip']):
        print('      (no Creation Kit: skipped)')
        return
    g = game()
    server.GD, server.ED = g, edits.Edits()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(tmp, 'backups')
    src, mine, out = (os.path.join(tmp, d) for d in ('src', 'mine', 'out'))
    for d in (mine, out):
        os.makedirs(d)
    with zipfile.ZipFile(scripts.where()['zip']) as z:
        z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
    vanilla = os.path.join(src, 'Source', 'Scripts')
    lydia = 'Skyrim.esm:0A2C8E'
    game_info = server.npc_dialogue(lydia)['topics'][0]['lines'][0]['info']
    assert not server.info_fragments(game_info)['begin']
    got = server.info_fragment_set({'key': game_info, 'which': 'begin', 'code': 'akSpeaker.SetRelationshipRank(Game.GetPlayer(), 1)'},
                                   folder=mine, extra_imports=[vanilla], out_dir=out)
    assert got['ok'], got.get('log')
    name = got['script']
    assert name == 'TIF__%08X' % (g.from_key(game_info) & 0xFFFFFF) and os.path.isfile(os.path.join(out, name + '.pex'))
    before_end = (server.vmad_get(game_info)['vmad'].get('info') or {}).get('end')
    fn = server._info_shape(game_info)[0]['info']['begin']['function']
    parsed = fragments.parse(open(os.path.join(mine, name + '.psc')).read())['fragments']
    assert 'SetRelationshipRank' in parsed[fn]['code']
    if before_end:                          # (its End fragment, the game's, kept as it was)
        assert before_end['function'] in parsed
    new = server.dialogue_add({'npc': lydia, 'player': 'Fragments?', 'says': 'Indeed.'})
    got2 = server.info_fragment_set({'key': new['info'], 'which': 'end', 'code': 'Debug.Notification("done")'},
                                    folder=mine, extra_imports=[vanilla], out_dir=out)
    assert got2['ok'] and got2['script'].startswith('TIF__SF'), got2
    espwrite.Writer(g, server.ED, 'Frag2.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Frag2.esp')])
    server.GD, server.ED = g2, edits.Edits()
    v = server.vmad_get(game_info)['vmad']
    assert v['info']['file'] == name and v['info']['begin']['function'] == fn
    assert (v['info'].get('end') or {}).get('function') == (before_end or {}).get('function')
    assert any(s['name'] == name for s in v['scripts'])
    me = len(g2.plugins) - 1
    ni = next(f for f in g2.forms if f >> 24 == me and g2.forms[f][1].tag == 'INFO')
    v2 = server.vmad_get(g2.key(ni))['vmad']
    assert v2['info']['file'] == got2['script'] and v2['info']['end']['function'] == 'Fragment_0'
    for p in g2.plugins:
        p.close()


def test_perk_conditions_and_fragments():
    """A perk effect's conditions changed tab by tab (Cannibalism: its target tab gets one more condition, its perk
    owner tab's value changed), saved into a temporary folder and read back, its script fragments copied as they were.
    With the Creation Kit: Cannibalism's Activate fragment rewritten and Armsman given a new Activate effect with a
    fragment of its own (PRKF_Armsman00_…), compiled in temporary folders; after Save each perk's VMAD names them and
    the effect's EPF3 holds its fragment's index."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import scripts
    import server
    import fragments
    g = game()
    server.GD, server.ED = g, edits.Edits()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(tmp, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    can, arms = by('DA11Cannibalism'), by('Armsman00')
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}['PRKE']['value']
    back = lambda rows: [{k: (v[0] if k in ('quest', 'ability', 'form') else v) for k, v in r.items()} for r in rows]
    rows = back(plain(can))
    assert [t['tab'] for t in rows[0]['conds']] == [0, 1] and 'fragment' in rows[0]
    owner, target = rows[0]['conds']
    n0 = len(target['conds'])
    target['conds'].append({'fn': 46, 'op': 0, 'value': 1.0, 'p1': 0, 'p2': 0, 'run': 0})    # (GetDead == 1)
    owner['conds'][0]['value'] = 7.0
    server.record_edit({'key': g.key(can), 'set': {'PRKE': rows}})
    before_vmad = server.vmad_get(g.key(can))['vmad']
    assert before_vmad['perk']['fragments'] and not server.vmad_get(g.key(can))['editable']
    has_ck = scripts.status()['compiler'] and scripts.status()['zip']
    if has_ck:
        src, mine, out = (os.path.join(tmp, d) for d in ('src', 'mine', 'out'))
        for d in (mine, out):
            os.makedirs(d)
        with zipfile.ZipFile(scripts.where()['zip']) as z:
            z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
        vanilla = os.path.join(src, 'Source', 'Scripts')
        fr = server.perk_fragments(g.key(can))
        assert fr['script'] == 'PRKF_DA11Cannibalism_000EE5C3' and fr['effects'][0]['function'] == 'Fragment_0'
        assert 'StartCannibal' in fr['effects'][0]['code']
        got = server.perk_fragment_set({'key': g.key(can), 'n': 0, 'code': 'Game.GetPlayer().StartCannibal(akTargetRef as Actor)'},
                                       folder=mine, extra_imports=[vanilla], out_dir=out)
        assert got['ok'], got.get('log')
        text = open(os.path.join(mine, got['script'] + '.psc')).read()
        assert 'DA11CannibalismAbility02.Cast' not in text and 'Spell Property DA11CannibalismAbility' in text
        ar = back(plain(arms)) + [{'type': 2, 'rank': 0, 'priority': 0, 'entry': 14, 'function': 9, 'tabs': 2, 'epft': 1,
                                   'conds': [{'tab': 1, 'conds': [{'fn': 46, 'op': 0, 'value': 1.0, 'run': 0}]}]}]
        server.record_edit({'key': g.key(arms), 'set': {'PRKE': ar}})
        got2 = server.perk_fragment_set({'key': g.key(arms), 'n': len(ar) - 1, 'code': 'Debug.Notification("searched")'},
                                        folder=mine, extra_imports=[vanilla], out_dir=out)
        assert got2['ok'], got2.get('log')
        assert got2['script'] == fragments.perk_script_name('Armsman00', arms & 0xFFFFFF)
        assert os.path.isfile(os.path.join(out, got2['script'] + '.pex'))
    else:
        print('      (no Creation Kit: fragments not compiled)')
    espwrite.Writer(g, server.ED, 'PerkCond.esp', tmp).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(tmp, 'PerkCond.esp')])
    server.GD, server.ED = g2, edits.Edits()
    r2 = plain(can)
    assert len(r2[0]['conds'][1]['conds']) == n0 + 1 and r2[0]['conds'][1]['conds'][-1]['fn'] == 46
    assert r2[0]['conds'][0]['conds'][0]['value'] == 7.0
    v2 = server.vmad_get(g2.key(can))['vmad']
    assert v2['perk']['file'] == before_vmad['perk']['file']
    assert [f['index'] for f in v2['perk']['fragments']] == [f['index'] for f in before_vmad['perk']['fragments']]
    if has_ck:
        a2 = plain(arms)[-1]
        va = server.vmad_get(g2.key(arms))['vmad']
        assert a2['entry'] == 14 and a2['function'] == 9 and a2['epft'] == 4 and a2['conds'][0]['tab'] == 1
        assert va['perk']['fragments'][0]['index'] == a2['fragment'] and va['perk']['file'] == got2['script']
        assert any(s['name'] == got2['script'] for s in va['scripts'])
    for p in g2.plugins:
        p.close()


def test_every_vmad_lays_back():
    """Every VMAD in the game's own plugins (scripts, quest / response / package / scene / perk fragments, aliases'
    scripts) reads and lays back byte for byte."""
    import vmad
    data = game().data_dir
    n = 0
    kinds = {}
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.flags & tes4.DELETED or rec.tag in ('GRUP',):
                    continue
                for t, b in tes4.iter_subrecords(p.data(rec)):
                    if t != 'VMAD':
                        continue
                    d = vmad.decode(b, lambda v: v, lambda v: '', rec.tag)
                    assert d is not None, (name, rec.tag, hex(rec.formid))
                    assert vmad.encode(d, lambda k: k) == b, (name, rec.tag, hex(rec.formid))
                    n += 1
                    for k in ('quest', 'info', 'scene', 'perk'):
                        if k in d:
                            kinds[rec.tag] = kinds.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert n >= 27000 and kinds.get('PACK', 0) >= 458 and kinds.get('SCEN', 0) >= 700, (n, kinds)
    print('    %d VMADs lay back byte for byte (with fragments: %s)' % (n, ', '.join('%s %d' % kv for kv in sorted(kinds.items()))))


def test_scene_phase_fragments_follow():
    """A scene whose phases have script fragments: a phase taken out (through the Record panel's rows, which say
    where each stood) takes its fragments with it and later ones move up one, in one Undo; a phase added at the end
    keeps every number. Laid over by _n alone (another caller), schema.py renumbers them the same way. Saved and
    read back, the VMAD names the phases as they now are."""
    import tempfile
    import copy
    import edits
    import espwrite
    import home
    import schema
    import server
    import vmad
    g = game()
    server.GD, server.ED = g, edits.Edits()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(tmp, 'backups')
    sc_key = g.key(next(f for f in g.forms if g.edid(f) == 'BardSongsInstrumentalWedding02'))
    before = server.vmad_get(sc_key)['vmad']['scene']['phases']
    was = {f['phase']: f['function'] for f in before}
    assert len(was) == len(before) and 2 in was and 3 in was
    plain = lambda: next(x for x in server.record_plain(sc_key) if x['kind'] == 'scene')
    p = plain()
    assert [ph['_at'] for ph in p['value']['phases']] == list(range(len(p['value']['phases'])))
    assert p['frags']['phases'][2] == ['end']
    v = copy.deepcopy(p['value'])
    v['actions'] = [a for a in v['actions'] if a['start'] != 2]
    for a in v['actions']:
        a['start'] -= a['start'] > 2
        a['end'] = max(a['start'], a['end'] - (a['end'] > 2))
    del v['phases'][2]
    v['phases'].append({'name': 'Added', 'start': [], 'done': []})
    steps = len(server.ED.undo)
    server.record_edit({'key': sc_key, 'set': {'HNAM': v}, 'label': 'Take out phase 3'})
    assert len(server.ED.undo) == steps + 1
    after = {f['phase']: f['function'] for f in server.vmad_get(sc_key)['vmad']['scene']['phases']}
    want = {(k - (k > 2)): fn for k, fn in was.items() if k != 2}
    assert after == want, (after, want)
    assert '_at' not in server.ED.records['%' + sc_key]['HNAM']['phases'][0]
    fr = server.scene_fragments(sc_key)
    assert fr['phases'][2]['end']['function'] == was[3] and fr['other'] == 0
    # (by _n alone, straight through schema.py: the same renumbering)
    i, rec = g.forms[g.from_key(sc_key)]
    fields = list(tes4.iter_subrecords(g.plugins[i].data(rec)))
    raw = next(x for x in schema.decode('SCEN', fields, lambda v_: '', lambda v_: '%08X' % v_, tes4.zstr) if x['path'] == 'HNAM')['value']
    raw['phases'] = raw['phases'][:2] + raw['phases'][3:]
    got = schema.apply('SCEN', fields, {'HNAM': raw}, lambda k: int(k, 16) if k else 0, lambda t: t.encode('cp1252') + b'\0')
    d = vmad.decode(next(b for t, b in got if t == 'VMAD'), lambda v_: v_, lambda v_: '', 'SCEN')
    assert {f['phase']: f['function'] for f in d['scene']['phases']} == want
    espwrite.Writer(g, server.ED, 'ScenePhases.esp', tmp).write()
    g2 = gamedata.GameData(g.data_dir, [p_.path for p_ in g.plugins] + [os.path.join(tmp, 'ScenePhases.esp')])
    server.GD, server.ED = g2, edits.Edits()
    v2 = server.vmad_get(sc_key)['vmad']['scene']['phases']
    assert {f['phase']: f['function'] for f in v2} == want
    assert [ph['name'] for ph in plain()['value']['phases']][-1] == 'Added'
    server.GD, server.ED = g, edits.Edits()
    for p_ in g2.plugins:
        p_.close()


def test_package_and_scene_fragments():
    """Package and scene fragments the CK's way (when it's installed), compiled in temporary folders only: a game
    package's On Begin changed and an On End added (its PF_ script rebuilt with its On Change kept), a copy of it
    given its own PF_<editor ID> script; a game scene's Begin changed and a phase given a start fragment (SF_ script,
    its properties kept), a copy of it forked to SF_<editor ID>; a fragment that doesn't compile changes nothing.
    Saved and read back, each VMAD names its script and functions."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import scripts
    import server
    import fragments
    if not (scripts.status()['compiler'] and scripts.status()['zip']):
        print('      (no Creation Kit: skipped)')
        return
    g = game()
    server.GD, server.ED = g, edits.Edits()
    tmp = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(tmp, 'backups')
    src, mine, out = (os.path.join(tmp, d) for d in ('src', 'mine', 'out'))
    for d in (mine, out):
        os.makedirs(d)
    with zipfile.ZipFile(scripts.where()['zip']) as z:
        z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
    vanilla = os.path.join(src, 'Source', 'Scripts')
    kw = dict(folder=mine, extra_imports=[vanilla], out_dir=out)
    by = lambda e: g.key(next(f for f in g.forms if g.edid(f) == e))
    # (a package: On Begin changed, On End added; On Change kept)
    pk = by('AbeloneCarryFirewood11x2')
    fr = server.package_fragments(pk)
    assert fr['script'] == 'PF_AbeloneCarryFirewood11x2_0010F5D6' and fr['begin'] and fr['change'] and not fr['end']
    got = server.package_fragment_set(dict(key=pk, which='begin', code=fr['begin']['code'] + '\nDebug.Trace("Skyforge")'), **kw)
    assert got['ok'], got.get('log')
    got = server.package_fragment_set(dict(key=pk, which='end', code='akActor.EvaluatePackage()'), **kw)
    assert got['ok'], got.get('log')
    assert os.path.isfile(os.path.join(out, fr['script'] + '.pex'))
    parsed = fragments.parse(open(os.path.join(mine, fr['script'] + '.psc')).read())['fragments']
    v = server.vmad_get(pk)['vmad']['info']
    assert 'Debug.Trace("Skyforge")' in parsed[v['begin']['function']]['code']
    assert parsed[v['change']['function']]['code'] == fr['change']['code'] and v['end']['function'] == 'Fragment_3'
    steps = len(server.ED.undo)
    bad = server.package_fragment_set(dict(key=pk, which='end', code='this isn\'t Papyrus'), **kw)
    assert not bad['ok'] and bad['errors'] and len(server.ED.undo) == steps
    assert 'EvaluatePackage' in open(os.path.join(mine, fr['script'] + '.psc')).read()     # (its source put back)
    # (a copy of a package with fragments gets PF_<its editor ID>; the original's stays as it was)
    cp = server.record_new({'from': pk})['key']
    server.record_edit({'key': cp, 'set': {'EDID': 'SkyforgePackFrag'}})
    assert server.package_fragments(cp)['script'] == 'PF_SkyforgePackFrag'
    got = server.package_fragment_set(dict(key=cp, which='change', code='akActor.StopCombat()'), **kw)
    assert got['ok'] and got['script'] == 'PF_SkyforgePackFrag', got.get('log')
    vc = server.vmad_get(cp)['vmad']
    assert vc['info']['file'] == 'PF_SkyforgePackFrag' and vc['scripts'][0]['name'] == 'PF_SkyforgePackFrag'
    assert all(vc['info'][w]['script'] == 'PF_SkyforgePackFrag' for w in ('begin', 'end', 'change'))
    # (a scene: Begin changed, phase 3 given a start fragment; the script's own properties kept)
    sc = by('BardSongsBallad01Scene')
    fr = server.scene_fragments(sc)
    assert fr['script'] == 'SF_BardSongsBallad01Scene_00083DA2' and fr['begin'] and not fr['phases'][2]['start']
    got = server.scene_fragment_set(dict(key=sc, which='begin', code=fr['begin']['code'] + '\nDebug.Trace("begun")'), **kw)
    assert got['ok'], got.get('log')
    got = server.scene_fragment_set(dict(key=sc, which='start', phase=2, code='BardAudienceQuest.SetStage(15)'), **kw)
    assert got['ok'], got.get('log')
    text = open(os.path.join(mine, fr['script'] + '.psc')).read()
    assert 'Quest Property BardAudienceQuest' in text and 'Function Fragment_5()' in text
    f2 = server.scene_fragments(sc, mine)
    assert f2['phases'][2]['start']['code'] == 'BardAudienceQuest.SetStage(15)'
    assert f2['phases'][1]['end']['code'] == fr['phases'][1]['end']['code']
    vs = server.vmad_get(sc)['vmad']['scene']
    p2 = next(f for f in vs['phases'] if f['phase'] == 2)
    assert p2['flags'] == 1 and p2['function'] == 'Fragment_5' and (p2['unknown'], p2['unknown2'], p2['unknown3']) == (0, 0, 1)
    try:
        server.scene_fragment_set(dict(key=sc, which='start', phase=99, code='x'), **kw)
        raise AssertionError('a fragment on a phase the scene hasn\'t got')
    except ValueError:
        pass
    # (a copy of the scene forks its script)
    cs = server.record_new({'from': sc})['key']
    server.record_edit({'key': cs, 'set': {'EDID': 'SkyforgeSceneFrag'}})
    got = server.scene_fragment_set(dict(key=cs, which='end', phase=0, code='Debug.Trace("copy")'), **kw)
    assert got['ok'] and got['script'] == 'SF_SkyforgeSceneFrag', got.get('log')
    # (a fragment taken away)
    got = server.scene_fragment_set(dict(key=cs, which='begin', code=''), **kw)
    assert got['ok'] and not server.vmad_get(cs)['vmad']['scene'].get('begin')
    espwrite.Writer(g, server.ED, 'PackSceneFrags.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'PackSceneFrags.esp')])
    server.GD, server.ED = g2, edits.Edits()
    v1 = server.vmad_get(pk)['vmad']['info']
    assert v1['file'] == 'PF_AbeloneCarryFirewood11x2_0010F5D6' and v1['end']['function'] == 'Fragment_3'
    v2 = server.vmad_get(sc)['vmad']['scene']
    assert any(f['phase'] == 2 and f['flags'] == 1 and f['function'] == 'Fragment_5' for f in v2['phases'])
    me = len(g2.plugins) - 1
    mine_ = {g2.edid(f): f for f in g2.forms if f >> 24 == me}
    assert server.vmad_get(g2.key(mine_['SkyforgePackFrag']))['vmad']['info']['file'] == 'PF_SkyforgePackFrag'
    v3 = server.vmad_get(g2.key(mine_['SkyforgeSceneFrag']))['vmad']['scene']
    assert v3['file'] == 'SF_SkyforgeSceneFrag' and not v3.get('begin')
    assert any(f['phase'] == 0 and f['flags'] == 2 for f in v3['phases'])
    server.GD, server.ED = g, edits.Edits()
    for p in g2.plugins:
        p.close()


def test_package_changes_round_trip():
    """An AI package's schedule and flags changed, saved and read back; its procedure (locations, targets, data
    inputs) and scripts unchanged."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    pk = next(f for f in g.forms if g.edid(f) == 'HousecarlWhiterunSandboxDragonsreach')
    p = {i['path']: i for i in server.record_plain(pk)}
    before = [(t, b) for t, b in server._global_fields(pk) if t not in ('PSDT', 'PKDT')]
    server.record_edit({'key': g.key(pk), 'set': {'PSDT.hour': 9, 'PSDT.duration': 120, 'PSDT.weekday': 7,
                                                 'PKDT.flags': p['PKDT.flags']['value'] | 0x400}})
    espwrite.Writer(g, server.ED, 'Pack.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p_.path for p_ in g.plugins] + [os.path.join(out, 'Pack.esp')])
    server.GD, server.ED = g2, edits.Edits()
    assert g2.forms[pk][0] == len(g2.plugins) - 1
    p2 = {i['path']: i for i in server.record_plain(pk)}
    assert (p2['PSDT.hour']['value'], p2['PSDT.duration']['value'], p2['PSDT.weekday']['value']) == (9, 120, 7)
    assert p2['PKDT.flags']['value'] & 0x400
    assert [(t, b) for t, b in server._global_fields(pk) if t not in ('PSDT', 'PKDT')] == before
    for p_ in g2.plugins:
        p_.close()


def test_story_manager_lay_back():
    """Every Story Manager node of the game's own plugins (SMBN, SMQN, SMEN) lays back byte for byte: its shown
    values laid over it give the same fields."""
    import schema
    data = game().data_dir
    seen = {}
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in ('SMBN', 'SMQN', 'SMEN'):
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, lambda t, b: tes4.zstr(b))
                back = schema.apply(rec.tag, fields, {s['path']: s['value'] for s in shown},
                                    lambda k: int(k, 16) if k else 0, lambda t: t.encode() + b'\0')
                assert back == fields, (name, rec.tag, hex(rec.formid))
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert seen.get('SMBN') and seen.get('SMQN') and seen.get('SMEN'), seen
    # (quests to run: MNAM comes with its flag and goes with it)
    f = [('EDID', b'X\0'), ('PNAM', bytes(4)), ('SNAM', bytes(4)), ('CITC', bytes(4)), ('DNAM', bytes(4)),
         ('XNAM', bytes(4)), ('QNAM', bytes(4))]
    on = schema.apply('SMQN', f, {'DNAM.qflags': 4, 'MNAM.run': 3}, int, str.encode)
    assert [t for t, _b in on] == ['EDID', 'PNAM', 'SNAM', 'CITC', 'DNAM', 'XNAM', 'MNAM', 'QNAM'] and on[6][1] == struct.pack('<I', 3)
    assert schema.apply('SMQN', on, {'DNAM.qflags': 0}, int, str.encode) == f
    print('    %s' % ', '.join('%d %s' % (n, t) for t, n in sorted(seen.items())))


def test_story_manager_round_trip():
    """A quest node given a quest, made random and its first quest's hours changed: the Story Manager tree shows it
    before Save; saved and read back, the node has them and its place in the tree and conditions are as they were."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    edid_of = {}
    for f in g.forms:
        edid_of.setdefault(g.edid(f), f)
    node, quest = edid_of['WICraftItemNode'], edid_of['MS13']
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    p = plain(node)
    rows = [{'quest': r['quest'][0], 'flags': r['flags'], 'hours': r['hours']} for r in p['NNAM']['value']]
    assert rows and g.key(quest) not in [r['quest'] for r in rows]
    before = [(t, b) for t, b in server._global_fields(node) if t not in ('DNAM', 'QNAM', 'NNAM', 'FNAM', 'RNAM')]
    rows[0]['hours'] = 36.5
    rows.append({'quest': g.key(quest), 'flags': None, 'hours': None})
    server.record_edit({'key': g.key(node), 'set': {'NNAM': rows, 'DNAM.flags': p['DNAM.flags']['value'] | 1}})
    assert len(server.ED.undo) == 1                          # (one Undo)

    def find(ns, k):
        for n in ns:
            if n['key'] == k:
                return n
            got = find(n['children'], k)
            if got:
                return got
    t = server.story_tree()
    shown = find(t['top'], g.key(node))
    assert shown and shown['quests'][-1][0] == g.key(quest) and shown['flags'] & 1
    assert any(n['type'] == 'SMEN' for n in t['top'])
    espwrite.Writer(g, server.ED, 'Story.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p_.path for p_ in g.plugins] + [os.path.join(out, 'Story.esp')])
    server.GD, server.ED = g2, edits.Edits()
    assert g2.forms[node][0] == len(g2.plugins) - 1
    p2 = plain(node)
    got = [(r['quest'][0], r['hours']) for r in p2['NNAM']['value']]
    assert got[-1] == (g.key(quest), None) and got[0][1] == 36.5 and len(got) == len(rows)
    assert p2['DNAM.flags']['value'] & 1
    assert [(t, b) for t, b in server._global_fields(node) if t not in ('DNAM', 'QNAM', 'NNAM', 'FNAM', 'RNAM')] == before
    for p_ in g2.plugins:
        p_.close()


def test_changes_list():
    """The Changes panel: a moved thing, a placed one, a changed record, a new record and a line of dialogue are each
    listed in their group; taking one back is one Undo and it leaves the list."""
    import edits
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if not t['key'].startswith('+')]
    t0 = things[0]
    server.edit({'changes': [{'key': t0['key'], 'p': [t0['p'][0] + 5] + t0['p'][1:]}]})
    sword = g.key(next(f for f in g.forms if g.edid(f) == 'IronSword'))
    server.place({'cell': room, 'items': [{'base': sword, 'p': [0, 0, 0, 0, 0, 0]}]})
    server.record_edit({'key': sword, 'set': {'DATA.value': 99}})
    server.record_new({'from': sword})
    server.dialogue_add({'npc': 'Skyrim.esm:0A2C8E', 'player': 'Changes?', 'says': 'Listed.'})
    d = {gr['group']: gr['rows'] for gr in server.changes_list()['groups']}
    assert set(d) >= {'Things changed', 'Things placed', 'Changed records', 'New records'}, list(d)
    assert d['Things changed'][0]['sub'].startswith('moved') and d['Things placed'][0]['label'] == 'Iron Sword'
    assert any(r['label'] == 'IronSword' and 'DATA.value' in r['sub'] for r in d['Changed records'])
    n = len(server.ED.undo)
    server.changes_drop({'keys': [t0['key']]})
    assert len(server.ED.undo) == n + 1 and t0['key'] not in server.ED.refs
    d2 = {gr['group']: gr['rows'] for gr in server.changes_list()['groups']}
    assert 'Things changed' not in d2


def test_plugin_contents():
    """The Changes panel's "In the plugin" (a tester, 29 Nov 2026: changes from earlier saves too): read from the
    saved file, not the edits: a cell with a thing placed, one moved and one removed, a weapon changed and a new one,
    each under its kind with counts; nothing until the plugin is saved."""
    import tempfile
    import edits
    import espwrite
    import server
    g = game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    assert server.plugin_contents()['saved'] is False
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if not t['key'].startswith('+') and t['type'] == 'STAT' and not t['marker']]
    a, b = things[0], things[1]
    server.edit({'changes': [{'key': a['key'], 'p': [a['p'][0] + 5] + a['p'][1:]}, {'key': b['key'], 'removed': True}]})
    sword = g.key(next(f for f in g.forms if g.edid(f) == 'IronSword'))
    server.place({'cell': room, 'items': [{'base': sword, 'p': [0, 0, 0, 0, 0, 0]}]})
    server.record_edit({'key': sword, 'set': {'DATA.value': 99}})
    server.record_new({'from': sword})
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    espwrite.Writer(g, server.ED, 'Contents.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Contents.esp')])
    try:
        server.GD, server.ED, server.ACTIVE = g2, edits.Edits(), 'Contents.esp'
        d = server.plugin_contents()
        assert d['saved'] and d['name'] == 'Contents.esp', d
        by = {gr['group']: gr for gr in d['groups']}
        cell = next(r for r in by['Cells']['rows'] if r['key'] == room)
        assert cell['label'] == 'Breezehome' and cell['go'] == {'kind': 'place', 'key': room}, cell
        assert '1 placed' in cell['sub'] and '1 changed' in cell['sub'] and '1 removed' in cell['sub'], cell
        w = by['Weapon']
        assert w['n'] == 2 and w['sub'] == '1 new · 1 changed', w
        assert {r['sub'] for r in w['rows']} == {'new', 'changes Skyrim.esm'}, w['rows']
        assert all(r['go']['kind'] == 'record' for r in w['rows'])
        assert server.plugin_contents() is d            # (kept until the next load)
    finally:
        server.GD, server.ACTIVE = g, None
        for p in g2.plugins[len(g.plugins):]:
            p.close()


def test_assets_without_the_lock():
    """Meshes, textures and "In the plugin" answer while an edit holds the server's lock (a tester, 29 Nov 2026:
    things placed while a cell drew showed a minute later; a Place waited behind every mesh of the cell, 10.7 s in
    Castle Volkihar's hall), and the page's own requests aren't queued behind them."""
    import json
    import threading
    import time
    import urllib.parse
    import urllib.request
    import edits
    import server
    g = game()
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    srv = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d' % srv.server_address[1]
    nif = 'meshes\\clutter\\bucket01.nif'
    try:
        with server._lock:              # (an edit, a Save, a cell being read: the editing lock is held)
            t = time.time()
            d = json.loads(urllib.request.urlopen(base + '/api/mesh?v=t&path=' + urllib.parse.quote(nif), timeout=10).read())
            assert d['shapes'] and time.time() - t < 5, d.get('error')
            tex = d['shapes'][0]['tex']
            body = urllib.request.urlopen(base + '/api/file?path=' + urllib.parse.quote(tex), timeout=10).read()
            assert body[:4] == b'DDS ', body[:8]
            got = json.loads(urllib.request.urlopen(base + '/api/plugin/contents', timeout=10).read())
            assert got['saved'] is False
        # (a load in between: what an older GameData read isn't kept for the new one)
        class Older:
            read_file = staticmethod(g.read_file)
        server._meshes.pop(nif, None)
        assert server.mesh(nif, Older())['shapes'] and nif not in server._meshes
        assert server.mesh(nif, g)['shapes'] and nif in server._meshes
    finally:
        srv.shutdown()
        srv.server_close()


def test_health_check():
    """The health check finds what a dirty plugin carries: a record identical to its master (an ITM), a reference
    deleted outright (a UDR), and a master that loads after it; the game's own files are never judged."""
    import tempfile
    import edits
    import espwrite
    import health
    import home
    import plugintree
    import server
    g = game()
    assert not [f for f in health.check(g) if f['level'] != 'info']
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    sword = g.key(next(f for f in g.forms if g.edid(f) == 'IronSword'))
    server.record_edit({'key': sword, 'set': {'DATA.value': 25}})          # (the value it has: an ITM)
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    t0 = next(t for t in server.cell(room)['things'] if not t['key'].startswith('+'))
    server.edit({'changes': [{'key': t0['key'], 'p': [t0['p'][0] + 1] + t0['p'][1:]}]})
    espwrite.Writer(g, server.ED, 'Dirty.esp', out).write()
    path = os.path.join(out, 'Dirty.esp')
    tree = plugintree.Plugin.read(path)
    ref = next(r for r, _h, _p in tree.records() if r.tag in ('REFR', 'ACHR'))
    ref.set_data(ref.data(), ref.flags | 0x20)          # (deleted outright, as dirty mods do)
    with open(path + '.tmp', 'wb') as f:
        for c in tree.chunks():
            f.write(c)
    os.replace(path + '.tmp', path)
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    found = {f['title']: f for f in health.check(g2)}
    assert found['Identical to master']['count'] == 1 and found['Identical to master']['keys'] == [sword]
    assert found['Deleted references']['count'] == 1
    for p in g2.plugins:
        p.close()
    # loaded before its master
    g3 = gamedata.GameData(g.data_dir, [path] + [p.path for p in g.plugins])
    assert any(f['title'] == 'Master loads after' for f in health.check(g3))
    for p in g3.plugins:
        p.close()


def test_health_finds_a_renumbered_master():
    """A plugin whose master was rebuilt under it (its records renumbered, 6 Dec 2026): a placed thing whose base is now
    a landscape texture, one whose base is gone, and a cell's ground painted with a static are each named; the same
    plugin before the damage has none of them."""
    import struct
    import tempfile
    import edits
    import espwrite
    import health
    import home
    import plugintree
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if not t['key'].startswith('+') and t.get('type') == 'STAT'][:2]
    server.edit({'changes': [{'key': t['key'], 'p': [t['p'][0] + 1] + t['p'][1:]} for t in things]})
    tam = next(f for f, (_i, r) in g.forms.items() if r.tag == 'WRLD' and g.edid(f) == 'Tamriel')
    c = next(c for c in server.world_cells(g.key(tam), [(4, -3)]) if c.get('land'))
    h = list(c['land']['h'])
    h[0] += 8
    server.land_edit({'cells': [{'cell': c['cell'], 'land': {'h': h, 'c': c['land'].get('c'), 'q': c['land']['q'],
                                                            'hide': c['land'].get('hide', 0)}}], 'moves': []})
    espwrite.Writer(g, server.ED, 'Renumbered.esp', out).write()
    path = os.path.join(out, 'Renumbered.esp')
    titles = lambda gg: {f['title']: f for f in health.check(gg) if (f.get('plugin') or '').lower() == 'renumbered.esp'}
    g1 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    clean = titles(g1)
    for t in ('Placed things with no base', 'Placed things pointing at the wrong kind',
              "Ground painted with something that isn't a ground texture"):
        assert t not in clean, clean.get(t)
    for p in g1.plugins:
        p.close()
    # (the damage: base and texture numbers pointing elsewhere, as a renumbered master leaves them)
    ltex = next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and (f >> 24) == 0)
    stat = next(f for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and (f >> 24) == 0)
    tree = plugintree.Plugin.read(path)
    refs = [r for r, _h, _p in tree.records() if r.tag == 'REFR']
    lands = [r for r, _h, _p in tree.records() if r.tag == 'LAND']
    assert len(refs) >= 2 and lands, (len(refs), len(lands))

    def repoint(rec, tags, value):
        data = bytearray(rec.data())
        pos = 0
        while pos + 6 <= len(data):
            t, size = bytes(data[pos:pos + 4]).decode('ascii', 'replace'), struct.unpack_from('<H', data, pos + 4)[0]
            if t in tags:
                struct.pack_into('<I', data, pos + 6, value)
                if t == 'NAME' or t == 'BTXT':
                    break
            pos += 6 + size
        rec.set_data(bytes(data), rec.flags)
    repoint(refs[0], ('NAME',), ltex & 0xFFFFFF)            # (master 0, Skyrim.esm: a landscape texture)
    repoint(refs[1], ('NAME',), 0x00FFFFF0)                  # (nothing there)
    repoint(lands[0], ('BTXT',), stat & 0xFFFFFF)            # (the ground's texture: a static)
    with open(path + '.tmp', 'wb') as f:
        for ch in tree.chunks():
            f.write(ch)
    os.replace(path + '.tmp', path)
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    found = titles(g2)
    assert found.get('Placed things with no base', {}).get('count') == 1, sorted(found)
    assert found['Placed things pointing at the wrong kind']['count'] == 1 and 'LTEX' in \
        found['Placed things pointing at the wrong kind']['detail']
    ground = found["Ground painted with something that isn't a ground texture"]
    assert ground['count'] == 1 and 'STAT' in ground['detail'] and ground['level'] == 'fix'
    for p in g2.plugins:
        p.close()


def test_clean_plugin():
    """Cleaning (clean.py) a dirty plugin written into a temp folder: the record identical to its master goes, the
    references deleted outright come back initially disabled at z -30000 (one stripped of its data gets its base and
    place from the master), the old file is in backups/ and the new one reads back clean; the game's files refuse."""
    import tempfile
    import clean
    import edits
    import espwrite
    import health
    import home
    import plugintree
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    backups = os.path.join(out, 'backups')
    sword = g.key(next(f for f in g.forms if g.edid(f) == 'IronSword'))
    server.record_edit({'key': sword, 'set': {'DATA.value': 25}})          # (the value it has: an ITM)
    room = next(c['id'] for c in server.cells(None) if c['edid'] == 'WhiterunBreezehome')
    things = [t for t in server.cell(room)['things'] if not t['key'].startswith('+')][:2]
    server.edit({'changes': [{'key': t['key'], 'p': [t['p'][0] + 1] + t['p'][1:]} for t in things]})
    espwrite.Writer(g, server.ED, 'Dirty.esp', out).write()
    server.ED = edits.Edits()
    path = os.path.join(out, 'Dirty.esp')
    tree = plugintree.Plugin.read(path)
    refs = [r for r, _h, _p in tree.records() if r.tag in ('REFR', 'ACHR')]
    assert len(refs) == 2
    refs[0].set_data(refs[0].data(), refs[0].flags | 0x20)      # (deleted outright, as dirty mods do)
    refs[1].set_data(b'', refs[1].flags | 0x20)                 # (deleted and stripped, as some tools leave them)
    with open(path + '.tmp', 'wb') as f:
        for c in tree.chunks():
            f.write(c)
    os.replace(path + '.tmp', path)
    original = open(path, 'rb').read()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    i = len(g2.plugins) - 1
    try:
        pre = clean.preview(g2, i, path)
        assert [r['key'] for r in pre['itm']] == [sword] and pre['itm'][0]['label'] == 'IronSword', pre['itm']
        assert len(pre['udr']) == 2 and not pre['skipped'] and all(' in ' in r['label'] for r in pre['udr']), pre
        assert pre['records'] - pre['after'] == 1 and open(path, 'rb').read() == original      # (nothing written)
        try:
            clean.fix(g2, 0, g2.plugins[0].path, backups)
            raise AssertionError('Skyrim.esm was cleaned')
        except clean.CantClean:
            pass
        got = clean.fix(g2, i, path, backups, release=g2.plugins[i].close)
        assert len(got['itm']) == 1 and len(got['udr']) == 2
        assert open(got['backup'], 'rb').read() == original and got['backup'].startswith(backups)
    finally:
        for p in g2.plugins:
            p.close()
    # read back: no ITM, no deleted reference, both references disabled and sunk with their base
    fresh = tes4.PluginFile(path)
    try:
        recs = [(r, fresh.fields(r)) for r, _path in fresh.walk()]
    finally:
        fresh.close()
    assert not [r for r, _f in recs if r.tag == 'WEAP']
    placed = [(r, f) for r, f in recs if r.tag in ('REFR', 'ACHR')]
    assert len(placed) == 2
    for r, f in placed:
        assert not r.flags & 0x20 and r.flags & 0x800 and 'XESP' not in f and 'NAME' in f
        assert struct.unpack_from('<6f', f['DATA'])[2] == -30000.0
    back = plugintree.Plugin.read(path)
    assert struct.unpack_from('<fiI', tes4.subrecord_dict(back.header.raw)['HEDR'])[1] == back.count()
    g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    try:
        titles = {f['title'] for f in health.check(g3)}
        assert not titles & {'Identical to master', 'Deleted references'}, titles
        try:
            clean.fix(g3, len(g3.plugins) - 1, path, backups)
            raise AssertionError('cleaned twice')
        except clean.CantClean as e:
            assert 'nothing to clean' in str(e)
    finally:
        for p in g3.plugins:
            p.close()


def test_bsa_write():
    """bsawrite's name hash and table layout match the game's own archives (every folder and file of Skyrim -
    Meshes0.bsa), and an archive written from Footprints.bsa's files, compressed and not, reads back exactly."""
    import mmap
    import tempfile
    import bsa
    import bsawrite
    data = game().data_dir
    with open(os.path.join(data, 'Skyrim - Meshes0.bsa'), 'rb') as fh:
        mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        _m, _v, off, _fl, nf, _nfi, _dl, fl, _t = struct.unpack_from('<4sIIIIIIII', mm, 0)
        pos, hashes = off + 24 * nf, []
        for i in range(nf):
            h, cnt, _z, foff = struct.unpack_from('<QIIQ', mm, off + 24 * i)
            assert foff - fl == pos
            ln = mm[pos]
            assert bsawrite.tes_hash(mm[pos + 1:pos + ln].decode('cp1252'), True) == h
            pos += 1 + ln
            for _ in range(cnt):
                hashes.append(struct.unpack_from('<Q', mm, pos)[0])
                pos += 16
        for h in hashes:
            j = mm.find(b'\0', pos)
            assert bsawrite.tes_hash(mm[pos:j].decode('cp1252')) == h
            pos = j + 1
        mm.close()
    src = bsa.Archive(os.path.join(data, 'Footprints.bsa'))
    files = {k: src.read(k) for k in src.files}
    src.close()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    for comp in (True, False):
        path = os.path.join(out, 'x%d.bsa' % comp)
        bsawrite.write(path, files, compress=comp)
        a = bsa.Archive(path)
        assert set(a.files) == set(files) and all(a.read(k) == files[k] for k in files)
        a.close()
    print('    %d names hashed as the game does' % len(hashes))


def test_plugin_details_and_pack():
    """Plugin details go into the header at Save; Get ready to share packs the plugin with its SEQ and voice files
    (laid out as in Data), a readme saying what it adds, and Nexus text; nothing is written into Data."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import release
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.plugin_details({'author': 'Test Author', 'description': 'A line for Lydia.'})
    server.dialogue_add({'npc': 'Skyrim.esm:0A2C8E', 'player': 'Packed?', 'says': 'Packed.'})
    espwrite.Writer(g, server.ED, 'Share.esp', out, author='Skyforge').write()
    info = release.summary(out, 'Share.esp')
    assert info['author'] == 'Test Author' and info['description'] == 'A line for Lydia.'
    assert info['new'].get('INFO') == 1 and info['masters'] == ['Skyrim.esm']
    rel = os.path.join(out, 'rel')
    loose = release.pack(out, 'Share.esp', '1.2', out_dir=rel, archive=False)
    names = zipfile.ZipFile(loose['zip']).namelist()
    assert 'Share.esp' in names and 'SEQ/Share.seq' in names and any(n.startswith('Sound/Voice/Share.esp/') for n in names), names
    # (as mods ship: the voice files in Share.bsa, which the game loads by its name; the plugin and SEQ beside it)
    import bsa
    got = release.pack(out, 'Share.esp', '1.2', out_dir=rel)
    z = zipfile.ZipFile(got['zip'])
    names = z.namelist()
    assert 'Share.esp' in names and 'SEQ/Share.seq' in names and 'Share.bsa' in names, names
    assert not any(n.startswith('Sound/') for n in names) and got['archived'] and not os.path.exists(os.path.join(rel, 'Share.bsa'))
    arc = os.path.join(out, 'Share-read.bsa')
    open(arc, 'wb').write(z.read('Share.bsa'))
    a = bsa.Archive(arc)
    voice = [p for p in a.files if p.startswith(r'sound\voice\share.esp' + '\\')]
    assert voice and all(a.read(p)[:4] == b'RIFF' for p in voice), list(a.files)[:4]
    a.close()
    readme = open(os.path.join(rel, 'readme.txt'), encoding='utf-8').read()
    assert 'Version 1.2 by Test Author' in readme and '1 line of dialogue' in readme and 'Skyrim.esm' in readme
    assert '[b]Requirements[/b]' in open(os.path.join(rel, 'nexus.txt'), encoding='utf-8').read()


def test_load_order():
    """File > Load order on a made-up Data folder and plugins.txt (never the real ones): problems found (a master
    off, one loading after), Sort by masters puts each after what it needs and moves nothing else, Save keeps the
    old file in backups and writes '*' for the ones on, Put back restores it."""
    import tempfile
    import loadorder
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    data = os.path.join(out, 'Data')
    os.makedirs(data)

    def plugin(name, flags=0, masters=()):
        subs = struct.pack('<4sHfiI', b'HEDR', 12, 1.71, 0, 0x800)
        for m in masters:
            b = m.encode() + b'\0'
            subs += struct.pack('<4sH', b'MAST', len(b)) + b + struct.pack('<4sHQ', b'DATA', 8, 0)
        with open(os.path.join(data, name), 'wb') as f:
            f.write(struct.pack('<4sIIIIHH', b'TES4', len(subs), flags, 0, 0, 44, 0) + subs)
    plugin('Base.esm', 1)
    plugin('Lib.esp', 0, ['Base.esm'])
    plugin('Mod.esp', 0, ['Base.esm', 'Lib.esp'])
    plugin('Tiny.esp', 0x200)
    txt = os.path.join(out, 'Skyrim Special Edition', 'plugins.txt')
    os.makedirs(os.path.dirname(txt))
    with open(txt, 'w', encoding='utf-8') as f:
        f.write('# made by the test\n*Mod.esp\n*Lib.esp\nBase.esm\n*Gone.esp\n')
    keep = os.environ.get('LOCALAPPDATA'), loadorder.BACKUPS, loadorder.busy_reason
    os.environ['LOCALAPPDATA'] = out
    loadorder.BACKUPS = os.path.join(out, 'backups')
    loadorder.busy_reason = lambda: None
    try:
        got = loadorder.read(data)
        rows = got['plugins']
        assert [r['name'] for r in rows] == ['Mod.esp', 'Lib.esp', 'Base.esm', 'Gone.esp', 'Tiny.esp'], rows
        by = {r['name']: r for r in rows}
        assert by['Gone.esp']['missing'] and by['Tiny.esp']['light'] and not by['Tiny.esp']['on']
        assert by['Base.esm']['master'] and by['Mod.esp']['masters'] == ['Base.esm', 'Lib.esp']
        pr = loadorder.problems(rows)['plugins']
        assert any('off' in t for t in pr['Mod.esp']) and any('loads after' in t for t in pr['Mod.esp'])
        by['Base.esm']['on'] = True
        s = loadorder.sort(rows)
        assert [r['name'] for r in s] == ['Base.esm', 'Lib.esp', 'Mod.esp', 'Gone.esp', 'Tiny.esp'], s
        assert not loadorder.problems(s)['plugins']
        w = loadorder.write([r for r in s if not r['missing']], data)
        assert w['written'] == 4 and w['backup']
        lines = open(txt, encoding='utf-8').read().splitlines()
        assert lines == ['# made by the test', '*Base.esm', '*Lib.esp', '*Mod.esp', 'Tiny.esp'], lines
        try:
            loadorder.write([{'name': 'A.esp'}, {'name': 'a.esp'}], data)
            assert False, 'a plugin twice was written'
        except ValueError:
            pass
        loadorder.put_back()
        assert '*Gone.esp' in open(txt, encoding='utf-8').read()
    finally:
        if keep[0] is None:
            os.environ.pop('LOCALAPPDATA', None)
        else:
            os.environ['LOCALAPPDATA'] = keep[0]
        loadorder.BACKUPS, loadorder.busy_reason = keep[1], keep[2]


@quiet_pc
def test_mo2_profile():
    """A made-up Mod Organizer 2 instance (never the real one): its profile read as MO2 lays it over Data (a mod's
    plugin and loose file found in its folder, the profile's order and '*'s), the game loaded through it, and Save of
    a new plugin through it: written into a mod folder of its own, switched on in the profile's lists (old copies
    kept), and nothing written to the real Data folder."""
    import tempfile
    import edits
    import home
    import mo2
    import server
    data = gamedata.find_data_dir()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    inst = os.path.join(out, 'MO2')
    mod = os.path.join(inst, 'mods', 'Test Mod')
    prof = os.path.join(inst, 'profiles', 'Main')
    for d in (mod, prof, os.path.join(inst, 'overwrite'), os.path.join(mod, 'textures', 'skyforgetest')):
        os.makedirs(d, exist_ok=True)
    with open(os.path.join(inst, 'ModOrganizer.ini'), 'w', encoding='utf-8') as f:
        f.write('[General]\ngameName=Skyrim Special Edition\nselected_profile=@ByteArray(Main)\n'
                'gamePath=@ByteArray(%s)\n' % os.path.dirname(data).replace('\\', '\\\\'))
    subs = struct.pack('<4sHfiI', b'HEDR', 12, 1.71, 0, 0x800)
    b = b'Skyrim.esm\0'
    subs += struct.pack('<4sH', b'MAST', len(b)) + b + struct.pack('<4sHQ', b'DATA', 8, 0)
    with open(os.path.join(mod, 'SkyforgeMod.esp'), 'wb') as f:
        f.write(struct.pack('<4sIIIIHH', b'TES4', len(subs), 0, 0, 0, 44, 0) + subs)
    with open(os.path.join(mod, 'textures', 'skyforgetest', 'probe.dds'), 'wb') as f:
        f.write(b'DDS from the mod')
    with open(os.path.join(prof, 'modlist.txt'), 'w', encoding='utf-8') as f:
        f.write('# This file was automatically generated by Mod Organizer.\n+Test Mod\n-Some Off Mod\n')
    with open(os.path.join(prof, 'plugins.txt'), 'w', encoding='utf-8') as f:
        f.write('# This file is used by Skyrim to keep track of your downloaded content.\n*SkyforgeMod.esp\n')
    with open(os.path.join(prof, 'loadorder.txt'), 'w', encoding='utf-8') as f:
        f.write('Skyrim.esm\nUpdate.esm\nSkyforgeMod.esp\n')
    lo = mo2.open_loadout(inst, 'Main')
    assert lo.plugin_path('SkyforgeMod.esp') == os.path.join(mod, 'SkyforgeMod.esp')
    assert lo.who('textures\\skyforgetest\\probe.dds') == 'Test Mod'
    assert ('SkyforgeMod.esp', True) in lo.listed() and lo.listed()[0] == ('Skyrim.esm', True)
    # (the load order through the profile is the profile's, not the game's plugins.txt: Generate LOD numbered a mod's
    # trees by it and called a plugin that was on "not on", 4 Dec 2026)
    import loadorder
    rows = loadorder.read(data, None, lo)['plugins']
    assert next(r for r in rows if r['name'] == 'SkyforgeMod.esp')['on'], 'the profile has it on'
    assert [r['name'] for r in loadorder.loads_as(rows)][-1] == 'SkyforgeMod.esp'
    files = server.data_files(data, lo)
    row = next(f for f in files if f['name'] == 'SkyforgeMod.esp')
    assert row['on'] and row['mod'] == 'Test Mod' and row['path'].startswith(mod)
    # the game through the profile: the mod's plugin from its folder, its loose file found
    gd = gamedata.GameData(data, [os.path.join(data, 'Skyrim.esm'), lo.plugin_path('SkyforgeMod.esp')])
    gd.view = lo
    assert gd.names[-1] == 'skyforgemod.esp'
    assert gd.read_file('textures\\skyforgetest\\probe.dds') == b'DDS from the mod'
    # Save of a new plugin through MO2
    before = set(os.listdir(data))
    keep = home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.load
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED, server.LOADOUT, server.ACTIVE = gd, edits.Edits(), lo, None
    server.load = lambda *a, **k: None                  # (no reload of the whole game afterwards)
    try:
        got = server.save({'name': 'SkyforgeNew.esp'})
        new_mod = os.path.join(inst, 'mods', 'SkyforgeNew')
        assert os.path.isfile(os.path.join(new_mod, 'SkyforgeNew.esp')) and mo2.is_mine(new_mod), got
        assert got['mo2']['mod'] == 'SkyforgeNew'
        modlist = open(os.path.join(prof, 'modlist.txt'), encoding='utf-8').read().splitlines()
        assert modlist[1] == '+SkyforgeNew' and '+Test Mod' in modlist, modlist
        plugins = open(os.path.join(prof, 'plugins.txt'), encoding='utf-8').read().splitlines()
        assert plugins[-1] == '*SkyforgeNew.esp' and '*SkyforgeMod.esp' in plugins, plugins
        assert open(os.path.join(prof, 'loadorder.txt'), encoding='utf-8').read().splitlines()[-1] == 'SkyforgeNew.esp'
        assert os.listdir(os.path.join(out, 'backups', 'mo2'))
        assert set(os.listdir(data)) == before, 'something was written into the real Data folder'
    finally:
        home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.load = keep
        server.STATE['loading'] = False
        gd.plugins[-1].close()


@quiet_pc
def test_mo2_scripts():
    """Scripts through a made-up MO2 profile (never the real one; the real Data only read, for the CK's compiler and
    Scripts.zip): a new plugin's script and a stage fragment saved and compiled into its own mod folder (mods\\<stem>
    with its meta.ini; the profile's lists untouched until Save), importing every mod that's on by priority (a broken
    copy in a lower mod and one in a mod that's off both lose); sources read back through the profile; after Save, Get
    ready to share packs the .pex and .psc from the mod folder. With no plugin named they go to overwrite. Nothing is
    written into Data."""
    import tempfile
    import zipfile
    import bsa
    import edits
    import home
    import mo2
    import release
    import scripts
    import server
    data = gamedata.find_data_dir()
    st = scripts.status(data_dir=data)
    if not (st['compiler'] and st['zip']):
        print('      (no Creation Kit: skipped)')
        return
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    inst = os.path.join(out, 'MO2')
    mods = os.path.join(inst, 'mods')
    prof = os.path.join(inst, 'profiles', 'Main')
    lib, old, off = (os.path.join(mods, m, 'Source', 'Scripts') for m in ('Lib Mod', 'Old Lib', 'Off Mod'))
    for d in (lib, old, off, prof, os.path.join(inst, 'overwrite')):
        os.makedirs(d, exist_ok=True)
    with zipfile.ZipFile(scripts.where(data_dir=data)['zip']) as z:      # (the game's sources, as a mod)
        z.extractall(os.path.join(mods, 'Script Sources'), [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
    open(os.path.join(lib, 'SkyforgeLib.psc'), 'w').write(
        'Scriptname SkyforgeLib Hidden\n\nInt Function Answer() Global\n\treturn 42\nEndFunction\n')
    for d in (old, off):                    # (no Answer(): a compile that picked these would fail)
        open(os.path.join(d, 'SkyforgeLib.psc'), 'w').write('Scriptname SkyforgeLib Hidden\n')
    with open(os.path.join(inst, 'ModOrganizer.ini'), 'w', encoding='utf-8') as f:
        f.write('[General]\ngameName=Skyrim Special Edition\nselected_profile=@ByteArray(Main)\n'
                'gamePath=@ByteArray(%s)\n' % os.path.dirname(data).replace('\\', '\\\\'))
    with open(os.path.join(prof, 'modlist.txt'), 'w', encoding='utf-8') as f:
        f.write('# This file was automatically generated by Mod Organizer.\n-Off Mod\n+Lib Mod\n+Old Lib\n+Script Sources\n')
    with open(os.path.join(prof, 'plugins.txt'), 'w', encoding='utf-8') as f:
        f.write('# This file is used by Skyrim to keep track of your downloaded content.\n')
    with open(os.path.join(prof, 'loadorder.txt'), 'w', encoding='utf-8') as f:
        f.write('Skyrim.esm\nUpdate.esm\n')

    def snap():
        got = {}
        for rel in ('', 'Scripts', os.path.join('Source', 'Scripts'), os.path.join('Scripts', 'Source')):
            p = os.path.join(data, rel)
            got[rel] = sorted(os.listdir(p)) if os.path.isdir(p) else None
        return got
    before = snap()
    lo = mo2.open_loadout(inst, 'Main')
    g = game()
    keep = home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME, server.load
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), lo, None, 'SkyforgeScripted.esp'
    server.load = lambda *a, **k: None                  # (no reload of the whole game afterwards)
    own = os.path.join(mods, 'SkyforgeScripted')
    try:
        w = scripts.where()
        assert w['out'] == os.path.join(own, 'Scripts') and w['label'] == 'mods\\SkyforgeScripted', w
        imp = scripts.imports(w)
        at = [imp.index(d) for d in (lib, old, os.path.join(mods, 'Script Sources', 'Source', 'Scripts'))]
        assert at == sorted(at) and off not in imp, imp
        skse = os.path.join(data, 'Scripts', 'Source')
        gsrc = os.path.join(data, 'Source', 'Scripts')
        if os.path.isdir(skse):                         # (Data's SKSE sources: the lowest layer, after the mods'…)
            assert imp.index(skse) > max(at), imp
        if os.path.isdir(gsrc):                         # (…then the game's own, once the CK has unpacked them)
            assert imp[-1] == gsrc and (not os.path.isdir(skse) or imp.index(skse) < imp.index(gsrc)), imp
        elif os.path.isdir(skse):
            assert imp[-1] == skse, imp
        text = ('Scriptname SkyforgeMO2Test extends ObjectReference\n\nEvent OnActivate(ObjectReference akActionRef)\n'
                '\tDebug.Notification("Answer " + SkyforgeLib.Answer())\nEndEvent\n')
        got = server.script_post('/api/script/compile', {'name': 'SkyforgeMO2Test', 'text': text})
        assert got['ok'], got['log']
        assert got['pex'] == os.path.join(own, 'Scripts', 'SkyforgeMO2Test.pex') and os.path.isfile(got['pex'])
        assert os.path.isfile(os.path.join(own, 'Source', 'Scripts', 'SkyforgeMO2Test.psc')) and mo2.is_mine(own)
        assert 'SkyforgeScripted' not in open(os.path.join(prof, 'modlist.txt')).read()
        # read through the profile: the winning mod's copy; the list says whose
        r = scripts.read('SkyforgeLib')
        assert 'return 42' in r['text'] and r['from'] == 'mod' and r['path'].startswith(lib), r
        rows = {x['name']: x for x in scripts.listing('skyforge')['scripts']}
        assert rows['SkyforgeMO2Test']['from'] == 'own' and rows['SkyforgeMO2Test']['compiled'], rows
        assert rows['SkyforgeLib']['from'] == 'mod' and rows['SkyforgeLib']['mod'] == 'Lib Mod', rows
        assert scripts.status()['unpacked'] and scripts.status()['dest'] == 'mods\\SkyforgeScripted'
        # compiled again: the old .pex to backups first
        got = server.script_post('/api/script/compile', {'name': 'SkyforgeMO2Test', 'text': text + '\n'})
        assert got['ok'] and os.listdir(os.path.join(out, 'backups', 'scripts', 'pex'))
        # a stage fragment on a copy of a quest: its QF_ script goes there too
        plainq = next(f for f in g.forms if g.forms[f][1].tag == 'QUST' and g.forms[f][0] == 0 and g.edid(f)
                      and not (server.vmad_get(g.key(f))['vmad'].get('quest') or {}).get('fragments')
                      and {p['path']: p for p in server.record_plain(f)}['INDX']['value'])
        k = server.record_new({'from': g.key(plainq)})['key']
        server.record_edit({'key': k, 'set': {'EDID': 'SkyforgeMO2Quest'}})
        stage = {p['path']: p for p in server.record_plain(k)}['INDX']['value'][0]['index']
        got = server.quest_fragment_set({'key': k, 'stage': stage, 'log': 0,
                                         'code': 'Debug.Notification("x" + SkyforgeLib.Answer())'})
        assert got['ok'] and got['script'] == 'QF_SkyforgeMO2Quest', got
        assert os.path.isfile(os.path.join(own, 'Scripts', 'QF_SkyforgeMO2Quest.pex'))
        assert os.path.isfile(os.path.join(own, 'Source', 'Scripts', 'QF_SkyforgeMO2Quest.psc'))
        # Save: the plugin into that folder (Skyforge's already), switched on in the profile
        saved = server.save({'name': 'SkyforgeScripted.esp'})
        assert os.path.isfile(os.path.join(own, 'SkyforgeScripted.esp')) and saved['mo2']['mod'] == 'SkyforgeScripted'
        # Get ready to share: the scripts packed from the mod folder
        info = release.summary(own, 'SkyforgeScripted.esp')
        assert 'QF_SkyforgeMO2Quest' in info['scripts'], info['scripts']
        packed = release.pack(own, 'SkyforgeScripted.esp', out_dir=os.path.join(out, 'rel'),
                              script_dirs=[lo.instance.overwrite_dir])
        z = zipfile.ZipFile(packed['zip'])
        assert 'Source/Scripts/QF_SkyforgeMO2Quest.psc' in z.namelist() and 'QF_SkyforgeMO2Quest' not in packed['missing_scripts']
        arc = os.path.join(out, 'read.bsa')
        open(arc, 'wb').write(z.read('SkyforgeScripted.bsa'))
        a = bsa.Archive(arc)
        assert 'scripts\\qf_skyforgemo2quest.pex' in a.files, list(a.files)
        a.close()
        z.close()
        # Save as into a mod of its own: the scripts it names go along (the old mod keeps its copies)
        lo2 = mo2.open_loadout(inst, 'Main')
        g2 = gamedata.GameData(data, [os.path.join(data, 'Skyrim.esm'), os.path.join(data, 'Update.esm'),
                                      lo2.plugin_path('SkyforgeScripted.esp')])
        g2.view = lo2
        server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), lo2, 'SkyforgeScripted.esp', None
        try:
            got = server.save_as({'name': 'SkyforgeScripted2.esp'})
        finally:
            for p_ in g2.plugins:
                p_.close()
        two = os.path.join(mods, 'SkyforgeScripted2')
        want = {os.path.join('Scripts', 'QF_SkyforgeMO2Quest.pex'), os.path.join('Source', 'Scripts', 'QF_SkyforgeMO2Quest.psc')}
        assert want <= set(got['scripts_copied']) and got['mo2']['mod'] == 'SkyforgeScripted2', got
        assert all(os.path.isfile(os.path.join(two, f)) and os.path.isfile(os.path.join(own, f)) for f in want)
        assert os.path.isfile(os.path.join(two, 'SkyforgeScripted2.esp'))
        packed = release.pack(two, 'SkyforgeScripted2.esp', out_dir=os.path.join(out, 'rel2'))
        assert 'QF_SkyforgeMO2Quest' not in packed['missing_scripts'], packed
        assert scripts.carry(['QF_SkyforgeMO2Quest'], own, two) == []          # (again: the same files, nothing to do)
        # no plugin named yet: MO2's overwrite, as MO2 keeps what a program it ran wrote
        server.ACTIVE = server.NEW_NAME = None
        server.LOADOUT = lo
        assert scripts.where()['out'] == os.path.join(inst, 'overwrite', 'Scripts')
        assert snap() == before, 'something was written into the real Data folder'
    finally:
        home.BACKUPS, server.GD, server.ED, server.LOADOUT, server.ACTIVE, server.NEW_NAME, server.load = keep
        server.STATE['loading'] = False


def test_navmesh_lay_back():
    """Every navmesh in Skyrim.esm decodes (navmesh.py) consuming NVNM exactly, and encodes back to the same bytes;
    Breezehome's lies on its floor (vertices within the cell's height)."""
    import navmesh
    g = game()
    p = g.plugins[0]
    n = 0
    for rec, _path in p.walk():
        if rec.tag != 'NAVM' or rec.flags & tes4.DELETED:
            continue
        b = dict(tes4.iter_subrecords(p.data(rec)))['NVNM']
        assert navmesh.encode(navmesh.decode(b)) == b, '%08X' % rec.formid
        n += 1
    assert n > 15000, n
    cell = g.from_key('Skyrim.esm:0165A8')
    i, rec = next(e for e in g.navmeshes(cell) if not e[1].flags & tes4.DELETED)
    d = navmesh.decode(dict(tes4.iter_subrecords(g.plugins[i].data(rec)))['NVNM'])
    assert d['cell'] == 0x0165A8 and len(d['tris']) > 50
    assert all(-500 < z < 1000 for _x, _y, z in d['verts'])


def test_generated_navmesh_saved():
    """A generated navmesh (navgen) for a new interior and for Breezehome is saved as NAVMs in their cells (door
    linked), with a NAVI override listing both; read back, they decode, point at their cells, and NAVI keeps the
    game's preferred pathing."""
    import tempfile
    import edits
    import espwrite
    import home
    import navgen
    import navmesh
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    breeze = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    door = next(r for r in g.refs(breeze) if r['leads'])
    floor = [((0, 0, 0), (600, 0, 0), (600, 600, 0)), ((0, 0, 0), (600, 600, 0), (0, 600, 0))]
    nm, _st = navgen.generate(floor, [(300, 590, 0, 0)])
    assert nm and nm['doors'], _st
    ed = edits.Edits()
    pk = ed.new_place_key()
    ed.apply('Hall', {pk: {'kind': 'interior', 'edid': 'SkyforgeNavHall', 'name': 'Nav Hall', 'like': None}})
    ed.apply('Nav', {'~' + pk: {'nvnm': nm, 'doors': [g.key(door['ref'])]},
                     '~' + g.key(breeze): {'nvnm': nm, 'doors': [g.key(door['ref'])]}})
    espwrite.Writer(g, ed, 'Nav.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Nav.esp')])
    me = len(g2.plugins) - 1
    hall = next(c for c in g2.interiors if g2.edid(c) == 'SkyforgeNavHall')
    for c in (hall, breeze):
        mine = [(i, r) for i, r in g2.navmeshes(c) if i == me]
        assert len(mine) == 1, (g2.key(c), mine)
        i, r = mine[0]
        assert r.flags & tes4.COMPRESSED
        d = navmesh.decode(g2.plugins[i].fields(r)['NVNM'])
        assert g2.to_global(i, d['cell']) == c and len(d['tris']) == len(nm['tris'])
        assert [g2.to_global(i, x[2]) for x in d['doors']] == [door['ref']]
    i, r = g2.forms[espwrite.NAVI_FORM]
    assert i == me
    fs = list(tes4.iter_subrecords(g2.plugins[i].data(r)))
    assert [t for t, _b in fs] == ['NVER', 'NVMI', 'NVMI', 'NVPP']
    assert dict(fs)['NVPP'] == dict(tes4.iter_subrecords(g2.plugins[0].data(g2.versions[espwrite.NAVI_FORM][0][1])))['NVPP']
    for p in g2.plugins:
        p.close()


def test_page_loads_while_the_game_loads():
    """The real server, started in a folder of its own: while it is still reading the game, every script the page
    loads is asked for at once (as the window does) and every one comes back whole. With Python's default of 5
    waiting connections Windows refused some, and a page without ui.js was dead (a tester, test7, 29 Nov 2026)."""
    import re
    import socket
    import subprocess
    import tempfile
    import threading
    import urllib.request
    work = tempfile.mkdtemp(prefix='skyforge-test-')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
    env = dict(os.environ, SKYFORGE_HOME=work)
    p = subprocess.Popen([sys.executable, os.path.join(app, 'server.py'), '--no-browser', '--port', str(port)], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        base = 'http://127.0.0.1:%d' % port
        for _ in range(100):
            try:
                html = urllib.request.urlopen(base + '/', timeout=5).read().decode('utf-8')
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError('the server never answered')
        loading = json.loads(urllib.request.urlopen(base + '/api/state', timeout=10).read()).get('loading')
        urls = re.findall(r'<script src="([^"]+)"', html) + re.findall(r'href="(/web/[^"]+\.css)"', html)
        assert len(urls) > 40, len(urls)
        got, bad = {}, []

        def fetch(u):
            try:
                r = urllib.request.urlopen(base + u, timeout=30)
                got[u] = (r.status, len(r.read()))
            except Exception as e:
                bad.append((u, repr(e)))
        for _round in range(3):
            ts = [threading.Thread(target=fetch, args=(u,)) for u in urls]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
        assert not bad, bad[:5]
        assert all(st == 200 and n > 0 for st, n in got.values())
        assert loading, 'asked while the game was still loading'
    finally:
        p.terminate()
        p.wait()


def test_owner_path():
    """The owner's path, the way the page takes it (server calls, in a folder of its own): a new interior, pieces and
    a door placed in it, its navmesh generated, Skyforge restarted and the edits brought back (all of them: once,
    things in a new interior were dropped here), saved and read back with every piece in it."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    by = lambda e: g.key(next(f for f in g.forms if g.edid(f) == e))
    floor, wall, door = by('NorHallSm1way01'), by('NorHallSm1wayEndCap01'), by('NorDoorSmLoad01')
    place = server.new_place({'name': 'Owner Hall'})['key']
    server.keep_recovery()
    pieces = [{'base': floor, 'p': [0, 0, 0, 0, 0, 0], 's': 1}, {'base': wall, 'p': [0, 256, 0, 0, 0, 0], 's': 1},
              {'base': door, 'p': [0, -200, 0, 0, 0, 0], 's': 1}]
    keys = server.place({'label': 'Place', 'cell': place, 'items': pieces})['keys']
    server.keep_recovery()
    assert len(keys) == 3
    nav = server.navmesh_generate({'cell': place})
    assert not nav.get('preview') and nav['stats']['triangles'] > 0, nav.get('stats')
    server.keep_recovery()
    # (a restart: the edits come back from the recovery copy, every piece in the new place among them)
    server.ED, server._recovery_waiting[0] = edits.Edits(), True
    assert server.recovery_found()['new'] == 4 + 1          # (the place, its 3 things and its navmesh)
    r = server.recover({'keep': True})
    assert r['lost'] == 0 and set(keys) <= set(server.ED.new), r
    assert any(f.endswith('-found.json') for f in os.listdir(home.BACKUPS))
    espwrite.Writer(g, server.ED, 'Owner.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Owner.esp')])
    hall = next(c for c in g2.interiors if g2.name(c) == 'Owner Hall')
    assert len([x for x in g2.refs(hall)]) == 3
    assert [e for e in g2.navmeshes(hall)]
    for p in g2.plugins:
        p.close()


def test_player_home():
    """Make it a player home, as the game's houses are: Alvor's house gets the NoResetZone, a location
    of its own (LocTypeDwelling / House / PlayerHouse, inside the one it had), Public and no owner; its biggest bed
    owned by PlayerBedOwnership, a second by PlayerHousecarlFaction, the doors out by PlayerFaction; one Undo. Saved,
    the CELL points at the new LCTN, which has the keywords."""
    import tempfile
    import cellprops
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    ck = g.key(next(c for c in g.interiors if g.edid(c) == 'RiverwoodAlvorsHouse'))
    was = cellprops.current(g, server.ED, ck)
    info = server.home_info(ck)
    assert not info['home'] and len(info['beds']) >= 2 and info['doors'] >= 1, info
    r = server.home_make({'cell': ck, 'housecarl': True, 'name': 'Riverwood House'})
    h = r['home']
    assert h['home'] and h['zone'] == server.HOME['zone'], h
    cp = cellprops.current(g, server.ED, ck)
    loc = cp['location']
    assert loc.startswith('+R') and cp['flags'] & server.PUBLIC_AREA and not cp.get('owner')
    lp = server._plain_of(loc)
    kws = {server._edid_of(k[0] if isinstance(k, list) else k) for k in lp['KWDA']}
    assert kws == set(server.HOME['keywords']) and lp['FULL'] == 'Riverwood House', lp
    if was.get('location'):
        assert (lp['PNAM'][0] if isinstance(lp['PNAM'], list) else lp['PNAM']) == was['location']
    owners = {}
    for t in server._home_things(ck):
        o = ((server._ref_state(t['key']).get('props') or {}).get('owner') or {}).get('owner')
        if o:
            owners.setdefault(server._edid_of(o), []).append(t)
    assert len(owners.get('PlayerBedOwnership', [])) == 1 and len(owners.get('PlayerHousecarlFaction', [])) == 1, owners.keys()
    assert all(t.get('door') for t in owners.get('PlayerFaction', [])) and owners.get('PlayerFaction')
    assert server.ED.summary()['undo'] == 'Player home: Riverwood House'
    server.ED.do_undo()
    assert not server.home_info(ck)['home'] and not any(k.startswith('%+R') for k in server.ED.records), 'one Undo'
    server.ED.do_redo()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    espwrite.Writer(g, server.ED, 'Home.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Home.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        h2 = server.home_info(ck)
        assert h2['home'] and h2['location'][1] == 'Riverwood House', h2
    finally:
        for p in g2.plugins:
            p.close()
    print('    %s: a home (%d beds, %d doors; %d containers respawn: %s)' % (g.edid(g.from_key(ck)), len(info['beds']),
          info['doors'], len(info['respawns']), ', '.join(info['respawns'][:4])))


def test_companion():
    """Companion… as the game makes its followers and spouses: Belethor isn't one; made a follower he's in
    PotentialFollowerFaction (0) and CurrentFollowerFaction (-1), behaves as the game's followers, his voice is one
    the follower lines take, and he's the player's friend (a new RELA, rank Friend) - all one Undo; made someone to
    marry as well, PotentialMarriageFaction; neither again: the factions go, his other factions stay. Saved, the
    plugin holds the NPC_ with those factions and the relationship."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    bel = g.key(next(f for f in g.forms if g.edid(f) == 'Belethor'))
    c = server.companion_get(bel)
    assert not c['follower'] and not c['spouse'] and not c['friend'] and c['voices']['follower'], c
    others = [r['faction'][0] for r in server._plain_of(bel)['SNAM']]
    voice = c['voice'][0] if c['voice_ok']['follower'] else c['voices']['follower'][0][0]
    r = server.companion_set({'npc': bel, 'follower': True, 'behave': True, 'voice': voice})
    c = r['companion']
    assert c['follower'] and c['friend'] == 'Friend' and c['behaves'] and c['voice_ok']['follower'], c
    facs = {x['faction'][0]: x['rank'] for x in server._plain_of(bel)['SNAM']}
    assert facs['Skyrim.esm:05C84D'] == 0 and facs['Skyrim.esm:05C84E'] == -1 and all(o in facs for o in others)
    assert server.ED.summary()['undo'] == 'Companion: Belethor'
    server.ED.do_undo()
    assert not server.companion_get(bel)['follower'] and not server.companion_get(bel)['friend'], 'one Undo'
    server.ED.do_redo()
    server.companion_set({'npc': bel, 'follower': True, 'spouse': True})
    c = server.companion_get(bel)
    assert c['spouse'] and c['follower'] and c['friend'] == 'Friend'
    assert len([x for x in server.relationships(bel)['relationships'] if x['other'][0] == 'Skyrim.esm:000007']) == 1
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    espwrite.Writer(g, server.ED, 'Companion.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Companion.esp')])
    try:
        server.GD, server.ED = g2, edits.Edits()
        c2 = server.companion_get(bel)
        assert c2['follower'] and c2['spouse'] and c2['friend'] == 'Friend', c2
        server.companion_set({'npc': bel})
        c3 = server.companion_get(bel)
        assert not c3['follower'] and not c3['spouse']
        facs = {x['faction'][0] for x in server._plain_of(bel)['SNAM']}
        assert all(o in facs for o in others)
    finally:
        for p in g2.plugins:
            p.close()
    print('    Belethor: follower and spouse, voice %s, friend of the player; saved and read back' % c['voice'][1])


def test_script_autofill():
    """Auto-fill (the CK's Auto-Fill All): each Object property not set gets the record whose editor ID is its name
    when its type takes that kind (MQ101 as a Quest; Gold001 as a MiscObject, not as a Quest); one set already and
    one with no record stay as they are; one Undo."""
    import edits
    import scripts
    import server
    g = game()
    keep = (server.GD, server.ED, scripts.properties)
    try:
        server.GD, server.ED = g, edits.Edits()
        gold = g.key(next(f for f in g.forms if g.edid(f) == 'Gold001'))
        mq = g.key(next(f for f in g.forms if g.edid(f) == 'MQ101'))
        scripts.properties = lambda name, *a, **k: [
            {'name': 'MQ101', 'type': 1, 'of': 'Quest', 'default': '', 'script': name},
            {'name': 'Gold001', 'type': 1, 'of': 'MiscObject', 'default': '', 'script': name},
            {'name': 'Lever', 'type': 1, 'of': 'Quest', 'default': '', 'script': name},
            {'name': 'Count', 'type': 3, 'of': 'Int', 'default': '', 'script': name},
            {'name': 'NoSuchThing', 'type': 1, 'of': 'Quest', 'default': '', 'script': name}]
        v = {'version': 5, 'objfmt': 2, 'scripts': [{'name': 'TestFill', 'status': 0, 'props': [
            {'name': 'Lever', 'type': 1, 'status': 1, 'value': [mq, 'MQ101', -1]}]}]}
        server.vmad_set({'key': gold, 'vmad': v})
        r = server.script_autofill({'key': gold})
        assert sorted(r['filled']) == ['Gold001', 'MQ101'] and r['left'] == ['NoSuchThing'], r
        props = {p['name']: p for p in server.vmad_get(gold)['vmad']['scripts'][0]['props']}
        assert props['MQ101']['value'][0] == mq and props['Gold001']['value'][0] == gold and props['Lever']['value'][0] == mq
        assert 'Count' not in props and server.ED.summary()['undo'].startswith('Auto-fill 2 ')
        scripts.properties = lambda name, *a, **k: [{'name': 'Gold001', 'type': 1, 'of': 'Quest', 'default': '', 'script': name}]
        server.ED.do_undo()
        assert server.script_autofill({'key': gold})['filled'] == [], 'a MiscObject is no Quest'
    finally:
        server.GD, server.ED, scripts.properties = keep


def test_unsaved_work_source():
    """A recovery copy (or work in progress) remembers where its plugins were loaded from (Data, an MO2 profile, extra
    folders) and is opened through it again: loaded through another source now, what to open says the source too;
    the same source (paths in another case) needs nothing; an older copy that doesn't say opens through any."""
    import edits
    import server
    g = game()
    keep = (server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADED_SOURCE)
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Mine.esp'
        server.LOADED_SOURCE = {'folders': [r'C:\Mods\Town'], 'write': None}
        load = server._recovery_load()
        assert load['source'] == {'folders': [r'C:\Mods\Town'], 'write': None}
        assert server._recovery_needs(load) is None
        server.LOADED_SOURCE = {'folders': [r'c:\mods\town'], 'write': None}
        assert server._recovery_needs(load) is None, 'the same folder, written another way'
        server.LOADED_SOURCE = None                                     # (now: Skyrim's Data folder alone)
        need = server._recovery_needs(load)
        assert need and need['source'] == load['source'] and '1 extra folder' in need['title'], need
        mo = dict(load, source={'folder': r'C:\MO2', 'profile': 'Default'})
        assert "MO2's profile Default" in server._recovery_needs(mo)['title']
        old = {k: v for k, v in load.items() if k != 'source'}
        assert server._recovery_needs(old) is None, 'an older copy opens through any source'
    finally:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADED_SOURCE = keep


def test_unsaved_work():
    """Unsaved work on the start card (after MWWS 3.1.5): a crash leaves last time's copy and an earlier one set aside
    (a new session's change once wrote over it); both are listed, newest first, with what they belong to. Get it back
    is refused over edits in hand; a copy of another plugin says what to open first; brought back it is one Undo and
    off the list, and last time's copy, unanswered, is set aside (still listed), never written over. Throw it away
    moves a copy to backups as -thrown, never deletes it."""
    import tempfile
    import time
    import edits
    import home
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Mine.esp'
    server._recovery_waiting[0] = False
    chair = g.key(next(f for f in g.forms if g.edid(f) == 'CommonChair01'))
    inn = g.key(next(c for c in g.interiors if g.edid(c) == 'RiverwoodSleepingGiantInn'))
    # (an earlier session's work, set aside: one chair; then last time's, unanswered: two chairs)
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [0, 0, 0, 0, 0, 0], 's': 1}]})
    server.keep_recovery()
    with open(server.RECOVERY, encoding='utf-8') as f:
        assert json.load(f)['load']['new_name'] == 'Mine.esp', 'the copy remembers the new plugin'
    os.makedirs(home.BACKUPS)
    older = os.path.join(home.BACKUPS, 'recovery-20261129-100000.json')
    os.replace(server.RECOVERY, older)
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [50, 0, 0, 0, 0, 0], 's': 1}]})
    server.keep_recovery()
    server.ED, server._recovery_waiting[0] = edits.Edits(), True          # (a restart)
    rs = server.recoveries()
    assert [r['id'] for r in rs] == ['recovery.json', 'recovery-20261129-100000.json'], rs
    assert rs[0]['last'] and rs[0]['plugin'] == 'Mine.esp' and rs[0]['new'] == 2 and rs[1]['new'] == 1
    # (edits in hand: refused)
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [90, 0, 0, 0, 0, 0], 's': 1}]})
    assert server.recovery_take({'id': rs[1]['id'], 'keep': True})['error'] == 'unsaved'
    server.ED = edits.Edits()
    server._recovery_waiting[0] = True
    # (another plugin loaded now: says what to open first)
    server.NEW_NAME = 'Other.esp'
    need = server.recovery_take({'id': rs[1]['id'], 'keep': True})['load']
    assert need['new_name'] == 'Mine.esp' and not need['active'], need
    server.NEW_NAME = 'Mine.esp'
    got = server.recovery_take({'id': rs[1]['id'], 'keep': True})
    # (the copy's own Undo steps come back on top of 'Recovered edits', which takes the rest away: 7 Dec 2026)
    assert len(server.ED.new) == 1 and server.ED.undo[0][0] == 'Recovered edits' and server.ED.undo[-1][0] == 'Place', got
    left = [r['id'] for r in got['recoveries']]
    assert 'recovery-20261129-100000.json' not in left and len(left) == 1 and left[0] != 'recovery.json', left
    # (throw it away: into backups as -thrown)
    server.ED = edits.Edits()
    server.recovery_take({'id': left[0], 'keep': False})
    assert not [r for r in server.recoveries() if not r['thrown']] and any(n.endswith('-thrown.json') for n in os.listdir(home.BACKUPS))
    assert not any(n == left[0] for n in os.listdir(home.BACKUPS))
    # (thrown away by mistake: still listed, and got back from there)
    gone = [r for r in server.recoveries() if r['thrown']]
    assert len(gone) == 1, gone
    server.recovery_take({'id': gone[0]['id'], 'keep': True, 'here': True})
    assert len(server.ED.new) == gone[0]['new'] and not [r for r in server.recoveries() if r['thrown']], (len(server.ED.new), gone, server.recoveries())
    server.ED = edits.Edits()
    # (last time's copy of another plugin: set aside before the load (which writes a copy of its own), under the
    # name the page asks for next; once in the page it came back as nothing found)
    server.NEW_NAME = 'Mine.esp'
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [0, 0, 0, 0, 0, 0], 's': 1}]})
    server.keep_recovery()
    server.ED, server._recovery_waiting[0], server.NEW_NAME = edits.Edits(), True, 'Other.esp'
    r = server.recovery_take({'id': 'recovery.json', 'keep': True})
    assert r['load']['new_name'] == 'Mine.esp' and r['id'] != 'recovery.json', r
    assert not os.path.exists(server.RECOVERY) and os.path.exists(os.path.join(home.BACKUPS, r['id']))
    server.NEW_NAME = 'Mine.esp'
    assert len(server.recovery_take({'id': r['id'], 'keep': True, 'here': True})['edits']) and len(server.ED.new) == 1
    try:
        server.recovery_take({'id': '..\\secrets.json', 'keep': False})
        assert False, 'a path not of Skyforge refused'
    except ValueError:
        pass
    server.NEW_NAME = None


def test_recovery_not_the_work_in_hand():
    """A second page opened on a running Skyforge is never offered this run's own recovery copy as "Unsaved edits from
    last time" (4 Dec 2026: it offered Throw away for the first page's live edits): only a copy from an earlier run,
    unanswered, is offered or listed; answering for recovery.json once it's this run's (from a page opened earlier, or
    while the work in hand looks empty: a prefab workspace open) is refused and the copy left as it was."""
    import tempfile
    import edits
    import home
    import prefabs
    import server
    keep = (home.BACKUPS, server.RECOVERY, server.ED, server.GD, server._recovery_waiting[0], prefabs.WS)
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    try:
        home.BACKUPS = os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD = None
        live = edits.Edits()
        live.records['Skyrim.esm:01A26F'] = {'EDID': 'Changed'}
        # (this run's own work, kept as it goes)
        server.ED, server._recovery_waiting[0] = live, False
        server.keep_recovery()
        assert os.path.exists(server.RECOVERY)
        mine = open(server.RECOVERY, encoding='utf-8').read()
        # (the work in hand looking empty: a prefab workspace open, or a copy left behind): still not offered
        prefabs.WS = {'name': 'ws', 'file': 'ws.json', 'cell': '+C1', 'main': live}
        server.ED = edits.Edits()
        assert server.recovery_found() is None, 'the live copy offered while a prefab workspace is open'
        prefabs.WS = None
        assert server.recovery_found() is None, "this run's own copy offered"
        assert not [r for r in server.recoveries() if r['id'] == 'recovery.json']
        for body in ({'id': 'recovery.json', 'keep': False}, {'id': 'recovery.json', 'keep': True}):
            assert 'error' in server.recovery_take(body), body
        assert 'error' in server.recover({'keep': False})
        assert open(server.RECOVERY, encoding='utf-8').read() == mine, 'the live copy was touched'
        assert not os.path.isdir(home.BACKUPS) or not os.listdir(home.BACKUPS)
        # (a copy from an earlier run, found at start: offered, and listed)
        server.ED, server._recovery_waiting[0] = edits.Edits(), True
        found = server.recovery_found()
        assert found and found['changed'] == 1, found
        assert [r['id'] for r in server.recoveries()] == ['recovery.json']
        # (two pages offered it: the first throws it away, the second's answer is refused, not acted on)
        server.recovery_take({'id': 'recovery.json', 'keep': False})
        assert not os.path.exists(server.RECOVERY) and server.recovery_found() is None
        assert 'error' in server.recovery_take({'id': 'recovery.json', 'keep': False})
        # (an earlier run's copy, unanswered, then this run makes a change: the earlier copy is set aside, the new one
        # is the work in hand; a page still showing the old offer can't throw it away)
        server.ED, server._recovery_waiting[0] = edits.Edits(), False
        with open(server.RECOVERY, 'w', encoding='utf-8') as f:
            f.write(mine)
        server._recovery_waiting[0] = True
        assert server.recovery_found()
        server.ED = live
        server.keep_recovery()
        assert server.recovery_found() is None
        now = open(server.RECOVERY, encoding='utf-8').read()
        server.ED = edits.Edits()
        assert 'error' in server.recovery_take({'id': 'recovery.json', 'keep': False})
        assert open(server.RECOVERY, encoding='utf-8').read() == now
        assert [r['id'] != 'recovery.json' for r in server.recoveries() if not r['thrown']] == [True], 'the earlier copy, set aside, is listed'
    finally:
        home.BACKUPS, server.RECOVERY, server.ED, server.GD, server._recovery_waiting[0], prefabs.WS = keep


def test_work_in_progress():
    """File › Save / Open work in progress: the unsaved changes kept in a named file (the plugin not written), listed,
    opened again as one Undo (the plugin it belongs to opened first when another is loaded, refused over changes in
    hand), a replaced or taken-away file kept in backups; names that would leave the work folder refused."""
    import tempfile
    import edits
    import home
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.WORK = os.path.join(out, 'work')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Mine.esp'
    server._recovery_waiting[0] = False
    chair = g.key(next(f for f in g.forms if g.edid(f) == 'CommonChair01'))
    inn = g.key(next(c for c in g.interiors if g.edid(c) == 'RiverwoodSleepingGiantInn'))
    try:
        server.wip_save({'name': 'Empty'})
        assert False, 'nothing unsaved: refused'
    except ValueError:
        pass
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [0, 0, 0, 0, 0, 0], 's': 1}]})
    r = server.wip_save({'name': 'Inn chairs'})
    assert os.path.isfile(r['path']) and r['name'] == 'Inn chairs' and server.ED, 'kept, the work still in hand'
    assert server.wip_save({'name': 'Inn chairs'})['error'] == 'exists'
    server.place({'label': 'Place', 'cell': inn, 'items': [{'base': chair, 'p': [60, 0, 0, 0, 0, 0], 's': 1}]})
    server.wip_save({'name': 'Inn chairs', 'replace': True})
    assert any(n.startswith('work-') for n in os.listdir(home.BACKUPS)), 'the replaced one kept'
    lst = server.wip_list()
    assert [w['name'] for w in lst] == ['Inn chairs'] and lst[0]['new'] == 2 and lst[0]['plugin'] == 'Mine.esp', lst
    assert server.wip_open({'name': 'Inn chairs'})['error'] == 'unsaved'
    server.ED, server.NEW_NAME = edits.Edits(), 'Other.esp'
    assert server.wip_open({'name': 'Inn chairs'})['load']['new_name'] == 'Mine.esp'
    server.NEW_NAME = 'Mine.esp'
    got = server.wip_open({'name': 'Inn chairs'})
    assert len(server.ED.new) == 2 and server.ED.undo[0][0] == 'Opened Inn chairs' and got['lost'] == 0, got
    assert [l for l, _b in server.ED.undo[1:]] and all(l == 'Place' for l, _b in server.ED.undo[1:]), server.ED.undo
    assert os.path.isfile(os.path.join(server.WORK, 'Inn chairs.skyforge')), 'the file stays: it is the user\'s'
    assert server.wip_drop({'name': 'Inn chairs'})['list'] == [] and not os.listdir(server.WORK)
    for bad in ('..\\x', 'a/b', 'con:', ''):
        try:
            server.wip_save({'name': bad})
            assert False, bad
        except ValueError:
            pass
    server.NEW_NAME = None


def test_delete_world_takes_its_cells():
    """Deleting a world of one's own takes what was placed in it, its cells' navmeshes and ground with it (left behind,
    they named a world Save no longer had); Undo puts all of it back."""
    import edits
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    w = server.new_world({'name': 'Gone Land', 'size': 4, 'height': 0, 'water': -100})['key']
    rock = g.key(next(f for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'RockCliff01'))
    server.place({'label': 'Place', 'cell': w + '|0,0', 'items': [{'base': rock, 'p': [2048, 2048, 0, 0, 0, 0], 's': 1}]})
    server.navmesh_generate({'cell': w + '|0,0', 'around': True})
    server.ED.apply('Ground', {'#' + w + '|0,0': {'h': [10.0] * 1089, 'c': None, 'q': None}})
    assert len(server.ED.nav) == 9 and server.ED.new and server.ED.land
    server.delete_place({'id': w})
    assert not server.ED.places and not server.ED.nav and not server.ED.new and not server.ED.land
    server.ED.do_undo()
    assert w in server.ED.places and len(server.ED.nav) == 9 and server.ED.new and server.ED.land


def test_navmesh_outside():
    """Outside: a new 4 x 4 world, a rock standing on it, Generate navmesh round a cell (3 x 3 cells, one Undo), Save.
    Read back: each cell's NAVM has the world and its grid square, the cells are joined across every shared edge (a
    flagged edge names a link, the triangle across links back), and NAVI lists each with the ones it joins."""
    import tempfile
    import edits
    import espwrite
    import home
    import navmesh
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    w = server.new_world({'name': 'Nav Land', 'size': 4, 'height': 0})['key']
    rock = g.key(next(f for f, (i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) == 'RockCliff01'))
    server.place({'label': 'Place', 'cell': w + '|0,0', 'items': [{'base': rock, 'p': [2048, 2048, 0, 0, 0, 0], 's': 1}]})
    r = server.navmesh_generate({'cell': w + '|0,0', 'around': True})
    assert not r['preview'] and r['stats']['cells'] == 9, r['stats']
    assert len(server.ED.nav) == 9 and server.ED.undo[-1][0] == 'Generate navmesh (9 cells)'
    espwrite.Writer(g, server.ED, 'NavOut.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g2_paths(g)] + [os.path.join(out, 'NavOut.esp')]) if False else \
        gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NavOut.esp')])
    me = len(g2.plugins) - 1
    wf = next(f for f in g2.worlds() if g2.edid(f) == 'NavLand')
    navs = {}
    for (x, y), c in g2.grid(wf).items():
        for i, rec in g2.navmeshes(c):
            if i == me:
                d = navmesh.decode(g2.plugins[i].fields(rec)['NVNM'])
                assert g2.to_global(i, d['world']) == wf and tuple(d['grid']) == (y, x), (d['world'], d['grid'], x, y)
                navs[g2.to_global(i, rec.formid)] = (i, d)
    assert len(navs) == 9, len(navs)
    links = 0
    for fid, (i, d) in navs.items():
        for t in d['tris']:
            for k in range(3):
                if t[6] & (1 << k):
                    typ, other, tri = d['links'][t[3 + k]]
                    oi, od = navs[g2.to_global(i, other)]
                    ot = od['tris'][tri]
                    assert any(ot[6] & (1 << kk) and g2.to_global(oi, od['links'][ot[3 + kk]][1]) == fid for kk in range(3))
                    links += 1
    assert links > 9 * 4, links             # (every shared edge joined: 12 shared edges, many triangles along each)
    i, rec = g2.forms[espwrite.NAVI_FORM]
    nvmi = [b for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'NVMI']
    assert len(nvmi) == 9
    joined = [struct.unpack_from('<I', b, 24)[0] for b in nvmi]
    assert sorted(joined) == [2, 2, 2, 2, 3, 3, 3, 3, 4], joined
    for p in g2.plugins:
        p.close()


def test_navmesh_outside_game_density():
    """Outside navmesh about as light as the game's own (Black Marsh, 11 Dec 2026: 3,300 triangles a jungle cell, the
    game's Tamriel cells a median 53, 90% under 500): on a Falkreath forest cell (-6,-14) and one by Whiterun (5,-8)
    the generated navmesh is within 1.5 times the game's own triangles there; it walks the same ground as with every
    outline point and every point on things kept (area within 2%, no more pieces); no triangle steeper than
    MAX_SLOPE."""
    import math
    import tempfile
    import edits
    import home
    import navgame
    import navgen
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    grid = g.grid(0x3C)
    cos = math.cos(math.radians(navgen.MAX_SLOPE))

    def measure(nm):
        V, T = nm['verts'], [t[:3] for t in nm['tris']]
        area = sum(abs((V[b][0] - V[a][0]) * (V[c][1] - V[a][1]) - (V[c][0] - V[a][0]) * (V[b][1] - V[a][1])) / 2
                   for a, b, c in T)
        par = list(range(len(V)))

        def f(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        steep = 0
        for a, b, c in T:
            par[f(a)] = f(b)
            par[f(a)] = f(c)
            u = [V[b][k] - V[a][k] for k in range(3)]
            v = [V[c][k] - V[a][k] for k in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            if abs(n[2]) < cos * math.sqrt(sum(q * q for q in n)) - 1e-6:
                steep += 1
        return len(T), area, len(set(f(t[0]) for t in T)), steep
    keep = (navgen.OUTLINE_TOL, navgen.OBJECTS_SIMPLIFY)
    try:
        for cx, cy in ((-6, -14), (5, -8)):
            game_tris = sum(len(navgame.decode_global(g, i, r)['tris'])
                            for _f, i, r in navgame.cell_navmeshes(g, grid[(cx, cy)]))
            tris, doors, water, area, ground = server._nav_input_out(g.key(0x3C), cx, cy, ground=True)
            dd = [(x, y, z, 0) for x, y, z, _k in doors]
            navgen.OUTLINE_TOL, navgen.OBJECTS_SIMPLIFY = keep
            n, a, pieces, steep = measure(navgen.generate(tris, dd, area=area, water=water, ground=ground)[0])
            navgen.OUTLINE_TOL, navgen.OBJECTS_SIMPLIFY = 0.0, False
            n0, a0, pieces0, _s0 = measure(navgen.generate(tris, dd, area=area, water=water, ground=ground)[0])
            assert n <= 1.5 * game_tris, (cx, cy, n, game_tris)
            assert n < n0 / 2, (n, n0)
            assert abs(a - a0) <= 0.02 * a0, (a, a0)
            assert pieces <= pieces0 and steep == 0, (pieces, pieces0, steep)
    finally:
        navgen.OUTLINE_TOL, navgen.OBJECTS_SIMPLIFY = keep


def test_navmesh_beside_game():
    """New navmeshes beside the game's own: Tamriel 40,30 and 41,30 have none, every cell round them has the game's.
    Generate navmesh round 40,30 asks about the game's cells (previews) and keeps the two new ones (one Undo), each
    laid on the game's border points; Save, read back: every link is mutual, the two new ones are joined to each
    other, and every one of the game's open border edges facing them that the new navmesh reaches (both ends within
    48 of its border) is linked to it; the game's neighbours are overridden with nothing changed but those edges
    (their points, triangles and old links as the game's), and NAVI lists each side in the other's merged list."""
    import tempfile
    import edits
    import espwrite
    import home
    import navgame
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    grid = g.grid(0x3C)
    new = [(40, 30), (41, 30)]
    assert all(not navgame.cell_navmeshes(g, grid[xy]) for xy in new)
    r = server.navmesh_generate({'cell': g.key(grid[(40, 30)]), 'around': True})
    assert r.get('ask') and r['ask']['cells'] == 7, r.get('ask')
    assert sorted(server.ED.nav) == sorted('~' + g.key(grid[xy]) for xy in new) and len(server.ED.undo) == 1
    espwrite.Writer(g, server.ED, 'NavBeside.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NavBeside.esp')])
    me = len(g2.plugins) - 1
    grid2 = g2.grid(0x3C)
    nav = lambda f: navgame.decode_global(g2, *g2.cell_refs[g2.ref_cell[f]][f])
    mine = {}
    for xy in new:
        fs = [f for f, i, _r in navgame.cell_navmeshes(g2, grid2[xy]) if i == me]
        assert len(fs) == 1, fs
        mine[xy] = fs[0]
    written = set(mine.values())

    def mutual(f, d):
        n = 0
        for ti, t in enumerate(d['tris']):
            for k in range(3):
                if t[6] & (1 << k):
                    typ, of, otri = d['links'][t[3 + k]]
                    if of == f:
                        continue
                    od = nav(of)
                    ot = od['tris'][otri]
                    assert any(ot[6] & (1 << kk) and od['links'][ot[3 + kk]][1:] == [f, ti] for kk in range(3)), (hex(f), hex(of))
                    n += 1
        return n
    links = {f: mutual(f, nav(f)) for f in written}
    assert all(links.values()), links
    a, b = nav(mine[new[0]]), nav(mine[new[1]])
    assert any(l[1] == mine[new[1]] for l in a['links']) and any(l[1] == mine[new[0]] for l in b['links'])
    covered = linked = 0
    for xy, f in mine.items():
        d = nav(f)
        x, y = xy
        ours = {side: navgame.border(d, x * 4096, y * 4096, 4096, side, lambda t, k: True) for side in range(4)}
        for side, (dx, dy) in enumerate(navgame.SIDES):
            if (x + dx, y + dy) in mine:
                continue
            for of, i, rec in navgame.cell_navmeshes(g2, grid2[(x + dx, y + dy)]):
                od = nav(of)
                gi, grec = g.cell_refs[g.ref_cell[of]][of]
                old = navgame.decode_global(g, gi, grec)
                if i == me:          # (overridden: the same points and triangles, the game's links kept as they were)
                    written.add(of)
                    assert od['verts'] == old['verts'] and len(od['tris']) == len(old['tris'])
                    assert od['links'][:len(old['links'])] == old['links'] and all(l[1] == f for l in od['links'][len(old['links']):])
                    assert all(t[:3] == o[:3] for t, o in zip(od['tris'], old['tris']))
                    assert all(od[x] == old[x] for x in od if x not in ('tris', 'links')), hex(of)
                    for t, o in zip(od['tris'], old['tris']):     # (only open edges became links)
                        for k in range(3):
                            if t[6] & (1 << k) != o[6] & (1 << k):
                                assert o[3 + k] == -1 and not o[6] & (1 << k) and od['links'][t[3 + k]][1] == f
                            else:
                                assert t[3 + k] == o[3 + k]
                        assert t[6] & ~7 == o[6] & ~7 and t[7] == o[7]
                    mutual(of, od)
                for lo, hi, za, zb, ti, k in navgame.border(old, (x + dx) * 4096, (y + dy) * 4096, 4096, side ^ 1):
                    def z_at(p):
                        for l2, h2, z1, z2, _t, _k in ours[side]:
                            if l2 - 0.5 <= p <= h2 + 0.5:
                                return z1 + (z2 - z1) * (p - l2) / max(h2 - l2, 1e-6)
                    za2, zb2 = z_at(lo), z_at(hi)
                    if za2 is None or zb2 is None or abs(za2 - za) > 48 or abs(zb2 - zb) > 48:
                        continue
                    covered += 1
                    t = od['tris'][ti]
                    assert i == me and t[6] & (1 << k) and od['links'][t[3 + k]][1] == f, (xy, side, hex(of), lo, hi)
                    linked += 1
    assert covered >= 10, covered
    i, rec = g2.forms[espwrite.NAVI_FORM]
    entries = {}
    for t, bb in tes4.iter_subrecords(g2.plugins[i].data(rec)):
        if t == 'NVMI':
            o = navgame.nvmi_decode(bb)
            entries[g2.to_global(i, o['fid'])] = o
    assert sorted(entries) == sorted(written), (len(entries), len(written))
    for f in written:
        listed = set(g2.to_global(i, x) for x in entries[f]['merged'] + entries[f]['pref'])
        assert listed == set(l[1] for l in nav(f)['links']) - {f}, hex(f)
    for p in g2.plugins:
        p.close()
    # (Replace after all: the yes reuses the seven previews, lays the two new ones against them again, one Undo)
    r = server.navmesh_generate({'cell': g.key(grid[(40, 30)]), 'around': True, 'replace': True})
    assert len(server.ED.nav) == 9 and len(server.ED.undo) == 1 and not server.ED.redo, (len(server.ED.nav), len(server.ED.undo))


def test_nvmi_lay_back():
    """Every NVMI in Skyrim.esm's NAVI decodes (navgame.nvmi_decode, island sections kept as bytes) and encodes back
    to the same bytes."""
    import navgame
    g = game()
    i, rec = g.versions[0x12FB4][0] if 0x12FB4 in g.versions else g.forms[0x12FB4]
    n = 0
    for t, b in tes4.iter_subrecords(g.plugins[i].data(rec)):
        if t == 'NVMI':
            assert navgame.nvmi_encode(navgame.nvmi_decode(b)) == b
            n += 1
    assert n > 15000, n


def test_navmesh_replace_game():
    """The game's own navmeshes replaced, the way the page does it: Breezehome (two navmeshes) and Riverwood's
    cell 5,-12 (two, and five load doors kept in the world's persistent cell) generated (asked first: a preview), then replaced; a hand edit on top (one
    Undo each). Saved into a temp folder and read back: the new mesh keeps the first navmesh's form ID, the cell's
    others are sunk (one triangle, 30,000 down), the doors' XNDP name the new mesh and a door triangle of their own,
    the neighbouring cells' navmeshes are overridden with links into Riverwood that are mutual and name no sunk
    navmesh, and NAVI has an entry for each navmesh written whose lists are exactly what its links name."""
    import tempfile
    import edits
    import espwrite
    import home
    import navgame
    import navmesh
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    breeze = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    river = g.grid(0x3C)[(5, -12)]
    old = {c: [f for f, _i, _r in navgame.cell_navmeshes(g, c)] for c in (breeze, river)}
    assert len(old[breeze]) == 2 and len(old[river]) == 2, old
    for c in (breeze, river):
        r = server.navmesh_generate({'cell': g.key(c)})
        assert r['preview'] and r['ask'] and '~' + g.key(c) not in server.ED.nav, r.get('why')
        made_again, server._nav_one = server._nav_one, None      # (the yes reuses the preview: nothing made again)
        try:
            r = server.navmesh_generate({'cell': g.key(c), 'replace': True})
        finally:
            server._nav_one = made_again
        assert not r['preview'] and server.ED.nav['~' + g.key(c)]['replace'] == [g.key(f) for f in old[c]]
    steps = len(server.ED.undo)
    nb = len(server.ED.nav['~' + g.key(breeze)]['nvnm']['tris'])
    r = server.navmesh_edit({'cell': g.key(breeze), 'op': 'flag', 'flag': 'preferred', 'on': True, 'tris': [0, 1]})
    assert len(server.ED.undo) == steps + 1 and r['navmesh']['tris'][0][3] & navmesh.TRI_PREFERRED
    server.navmesh_edit({'cell': g.key(breeze), 'op': 'cover', 'on': True, 'tris': list(range(nb))})
    server.navmesh_edit({'cell': g.key(breeze), 'op': 'delete', 'tris': [nb - 1]})
    assert len(server.ED.nav['~' + g.key(breeze)]['nvnm']['tris']) == nb - 1 and len(server.ED.undo) == steps + 3
    espwrite.Writer(g, server.ED, 'NavGame.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'NavGame.esp')])
    me = len(g2.plugins) - 1
    nav = lambda f: navgame.decode_global(g2, *g2.cell_refs[g2.ref_cell[f]][f])
    for c in (breeze, river):
        first, rest = old[c][0], old[c][1:]
        assert g2.cell_refs[c][first][0] == me
        d = nav(first)
        assert len(d['tris']) > 20 and all(-9000 < z < 9000 for _x, _y, z in d['verts'])
        for f in rest:
            i, rec = g2.cell_refs[c][f]
            s = nav(f)
            assert i == me and len(s['tris']) == 1 and s['verts'][0][2] == navgame.SUNK_Z and not s['links']
        # (doors: their XNDP names the new mesh and one of its door triangles for that door)
        doors = {x[2]: x[0] for x in d['doors']}
        refs = list(g2.cell_refs[c].items())
        if c == river:
            refs += list(g2.cell_refs[g2.world_persistent[0x3C]].items())
        seen = 0
        for g_, (i, rec) in refs:
            b = g2.plugins[i].fields(rec).get('XNDP') if rec.tag == 'REFR' else None
            if b and g2.to_global(i, struct.unpack_from('<I', b)[0]) in old[c]:
                nf, tri = struct.unpack_from('<IH', b)
                assert i == me and g2.to_global(i, nf) == first and tri < len(d['tris'])
                assert doors.get(g_, tri) == tri
                seen += 1
        assert seen >= (5 if c == river else 1), seen
        assert len(doors) >= (4 if c == river else 1), doors
    bd = nav(old[breeze][0])
    assert bd['doors'] and any(t[7] & 0x0FFF for t in bd['tris']) and bd['cover']
    assert any(t[6] & navmesh.TRI_PREFERRED for t in bd['tris'])
    # (across Riverwood's edges: every link out of the new mesh is mutual, and so is every link of the neighbours)
    rf = old[river][0]
    sunk = set(old[river][1:])
    d = nav(rf)
    out_links = 0
    for ti, t in enumerate(d['tris']):
        for k in range(3):
            if t[6] & (1 << k):
                typ, of, otri = d['links'][t[3 + k]]
                if of == rf:
                    continue
                od = nav(of)
                ot = od['tris'][otri]
                assert any(ot[6] & (1 << kk) and od['links'][ot[3 + kk]][1:] == [rf, ti] for kk in range(3)), (hex(of), otri)
                out_links += 1
    # (its edges toward the game's navmeshes round it joined: by length, as simplified ground has fewer, longer pieces)
    joined_len = open_len = 0.0
    for side in range(4):
        for lo, hi, *_x in navgame.border(d, 5 * 4096.0, -12 * 4096.0, 4096.0, side, lambda t, k: True):
            joined_len += hi - lo
        for lo, hi, *_x in navgame.border(d, 5 * 4096.0, -12 * 4096.0, 4096.0, side):
            open_len += hi - lo
    print('    Riverwood 5,-12: %d links out, edge %.0f joined, %.0f open' % (out_links, joined_len - open_len, open_len))
    assert out_links >= 8 and joined_len - open_len >= 0.6 * joined_len, (out_links, joined_len, open_len)
    near = [f for (x, y) in ((4, -12), (6, -12), (5, -13), (5, -11))
            for f, i, r in navgame.cell_navmeshes(g2, g2.grid(0x3C)[(x, y)])]
    overridden = [f for f in near if g2.cell_refs[g2.ref_cell[f]][f][0] == me]
    assert overridden, 'no neighbour re-linked'
    for f in overridden:
        od = nav(f)
        for ti, t in enumerate(od['tris']):
            for k in range(3):
                if t[6] & (1 << k):
                    typ, of, otri = od['links'][t[3 + k]]
                    assert of not in sunk
                    if of == rf:
                        rt = d['tris'][otri]
                        assert any(rt[6] & (1 << kk) and d['links'][rt[3 + kk]][1:] == [f, ti] for kk in range(3))
    i, rec = g2.forms[espwrite.NAVI_FORM]
    assert i == me
    entries = {}
    for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)):
        if t == 'NVMI':
            o = navgame.nvmi_decode(b)
            entries[g2.to_global(i, o['fid'])] = o
    written = [f for c in (breeze, river) for f in old[c]] + overridden
    assert sorted(entries) == sorted(written), (len(entries), len(written))
    for f in written:
        o, dd = entries[f], nav(f)
        listed = set(g2.to_global(i, x) for x in o['merged'] + o['pref'])
        assert listed == set(l[1] for l in dd['links']) - {f}, hex(f)
    for p in g2.plugins:
        p.close()


def test_navmesh_water_cover():
    """Water and cover: a floor running down a ramp into water and a wall along one side (navgen) gives water triangles: those
    wholly under the surface and cover only on open edges at the wall's foot; in a world of the mod's own with water over its
    ground, Generate navmesh flags it as water and the Water level edit (one Undo) agrees."""
    import tempfile
    import edits
    import home
    import navgen
    import navmesh
    import server
    floor = [((0, 0, 0), (1200, 0, 0), (1200, 600, 0)), ((0, 0, 0), (1200, 600, 0), (0, 600, 0)),
             ((1200, 0, 0), (2400, 0, -200), (2400, 600, -200)), ((1200, 0, 0), (2400, 600, -200), (1200, 600, 0))]
    wall = [((0, 600, 0), (2400, 600, 0), (2400, 600, 300)), ((0, 600, 0), (2400, 600, 300), (0, 600, 300))]
    nm, st = navgen.generate(floor + wall, water=-50)
    assert nm and st['water'] and st['cover'], st
    for i, t in enumerate(nm['tris']):
        z = max(nm['verts'][v][2] for v in t[:3])      # (water = wholly under the surface, as the game's)
        assert bool(t[6] & navmesh.TRI_WATER) == (z < -50), (i, z)
        if t[7] & 0x0FFF:
            ks = [k for k in range(2) if t[7] >> (6 * k) & 0x3F]
            assert all(t[3 + k] == -1 for k in ks) and t[7] & 0x4000
            assert any(abs(nm['verts'][t[k]][1] - 600) < 40 and abs(nm['verts'][t[k + 1]][1] - 600) < 40 for k in ks)
    assert nm['cover'] == [i for i, t in enumerate(nm['tris']) if t[7] & 0x0FFF]
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    w = server.new_world({'name': 'Wet Land', 'size': 1, 'height': 0, 'water': 100})['key']
    r = server.navmesh_generate({'cell': w + '|0,0'})
    assert r['stats']['water'] == r['stats']['triangles'] > 0, r['stats']
    steps = len(server.ED.undo)
    r = server.navmesh_edit({'cell': w + '|0,0', 'op': 'water'})
    assert len(server.ED.undo) == steps + 1 and all(t[3] & navmesh.TRI_WATER for t in r['navmesh']['tris'])


def test_agent_tools_steer_small_models():
    """What a local model got wrong (5 Dec 2026), answered by the tools themselves: Riverwood's look_around is counts by
    type and its doors (the whole list had filled the model's working memory); a search for a bed says what each result is
    for, usable furniture (FURN) first, and a search among statics says beds people use are FURN; new_interior says the
    room is empty and names build_house."""
    import json
    import tempfile
    import edits
    import home
    import mcpserver
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                       'params': {'protocolVersion': '2025-06-18', 'clientInfo': {'name': 'tester'}}}, None)

    def call(tool, **a):
        res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': tool, 'arguments': a}}, sid)['result']
        assert not res['isError'], res
        return json.loads(res['content'][0]['text'])
    call('open_place', place='Skyrim.esm:009732')           # (Riverwood)
    look = call('look_around')
    assert 'things' not in look and look['by_type'] and look['doors_that_lead_somewhere'] and 'note' in look, list(look)
    assert len(json.dumps(look)) < 8000, len(json.dumps(look))
    furn = call('look_around', type='FURN', limit=10)
    assert len(furn['things']) <= 10 and all(t['type'] == 'FURN' for t in furn['things'])
    beds = call('search_records', query='bed')['records']
    assert beds and all('use' in b for b in beds)
    assert beds[0]['type'] == 'FURN', beds[:3]
    stat = call('search_records', query='bed', type='STAT')
    assert 'FURN' in stat.get('note', ''), stat
    room = call('new_interior', name='Agent Room')
    assert 'build_house' in room['note']
    # (an interior's door given its other side outside: on the ground, linked both ways; alone in a field, warned)
    inside = call('place_objects', place=room['key'], items=[{'base': 'Skyrim.esm:037E41', 'x': 0, 'y': 0, 'z': 0}])
    assert inside['in']['place'] == room['key']
    out = call('door_outside', door=inside['placed'][0], place='Skyrim.esm:009732', x=21800, y=-47000)
    assert out['door'] and abs(out['at'][2] - (-86)) < 40, out
    assert server.ED.new[out['door']]['tel']['door'] == inside['placed'][0]
    assert server.ED.new[inside['placed'][0]]['tel']['door'] == out['door']
    assert 'stands alone' in out.get('note', ''), out
    stats = server.cell('Skyrim.esm:009732')['things']          # (straight from Skyforge: the agent's answer is cut)
    house = next(t for t in stats if t.get('base') == 'Farmhouse04')
    fence = next(t for t in stats if str(t.get('base')).startswith('Stonewall'))
    house, fence = {'x': house['p'][0], 'y': house['p'][1]}, {'x': fence['p'][0], 'y': fence['p'][1]}
    by_house = call('door_outside', door=inside['placed'][0], place='Skyrim.esm:009732', x=house['x'] + 120, y=house['y'])
    assert by_house.get('building') and ('note' not in by_house or 'inside the walls' in by_house['note']), by_house
    by_fence = call('door_outside', door=inside['placed'][0], place='Skyrim.esm:009732', x=fence['x'] + 100, y=fence['y'])
    assert 'stands alone' in by_fence.get('note', ''), by_fence
    assert by_fence['buildings_near'] and by_fence['buildings_near'][0]['distance'] > 300, by_fence
    # (run 3's spot: a thatched house stands right behind it, its centre far off: measured to its wall now)
    run3 = call('door_outside', door=inside['placed'][0], place='Skyrim.esm:009732', x=21000, y=-47000)
    assert 'building' in run3 and run3['building']['wall_distance'] <= 300, run3
    # (run 4's door: a spot inside Farmhouse02's walls is moved out to its nearest wall, and said)
    fh = next(t for t in stats if t.get('base') == 'Farmhouse02')
    run4 = call('door_outside', door=inside['placed'][0], place='Skyrim.esm:009732', x=fh['p'][0], y=fh['p'][1])
    assert 'inside the walls of Farmhouse' in run4.get('note', ''), run4
    assert abs(run4['at'][0] - fh['p'][0]) + abs(run4['at'][1] - fh['p'][1]) > 100, run4
    # (run 4's chest: placed into a table already there, named)
    mare = next(k for k, pl in [(f, None) for f in [server.GD.key(fid) for fid, (i, rec) in server.GD.forms.items()
                if rec.tag == 'CELL' and server.GD.edid(fid) == 'WhiterunBanneredMare']])
    table = next(t for t in server.cell(mare)['things'] if 'table' in str(t.get('base')).lower() and t.get('type') == 'STAT')
    got = call('place_objects', place=mare, items=[{'base': 'Skyrim.esm:06B30E', 'x': table['p'][0], 'y': table['p'][1],
                                                     'z': table['p'][2]}])
    assert got.get('overlaps') and any(o['ref'] == table['key'] for o in got['overlaps']) and 'note' in got, got
    clear = call('place_objects', place=mare, items=[{'base': 'Skyrim.esm:06B30E', 'x': table['p'][0] + 3000,
                                                       'y': table['p'][1] + 3000, 'z': table['p'][2]}])
    assert not clear.get('overlaps'), clear
    # (ground_at takes a world by editor ID or by one of its cells; anything else is said, not answered "no ground")
    for w in ('Tamriel', 'Skyrim.esm:00003C', 'Skyrim.esm:009732'):
        g = call('ground_at', points=[[21800, -47000]], world=w)
        assert g['world'] == 'Skyrim.esm:00003C' and g['points'][0]['ground'] is not None, (w, g)
    for w, said in (('Skyrim.esm:000007', 'not a worldspace'), ('Nowhere', 'no worldspace called'),
                    (room['key'], 'interior')):
        res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 9, 'method': 'tools/call', 'params': {
            'name': 'ground_at', 'arguments': {'points': [[0, 0]], 'world': w}}}, sid)['result']
        assert res['isError'] and said in res['content'][0]['text'], (w, res)
    desc = {t['name']: t['description'] for t in mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, sid)['result']['tools']}
    assert 'EMPTY' in desc['new_interior'] and 'FURN' in desc['search_records']


def test_agent_answers_help_small_models():
    """Every agent answer within ~24,000 characters (a long list keeps its first items and says how many more); a call
    with a missing or unknown argument is refused before it runs, with a correct call to copy; a script that won't
    compile answers with each error's line and a hint (5 Dec 2026, after a local model's run)."""
    import json
    import mcpserver
    big = {'place': 'x', 'things': [{'ref': '+%06d' % i, 'edid': 'Thing%d' % i, 'x': i, 'y': i, 'z': 0} for i in range(3000)]}
    got = mcpserver.bounded(big, 'look_around')
    assert len(json.dumps(got)) <= mcpserver.ANSWER_MOST + 2000 and got['things'] and 'more not shown' in got['note']
    small = {'a': 1}
    assert mcpserver.bounded(small, 'x') is small
    import server
    r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                       'params': {'protocolVersion': '2025-06-18', 'clientInfo': {'name': 'tester'}}}, None)
    res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                                 'params': {'name': 'place_objects', 'arguments': {'itemz': []}}}, sid)['result']
    text = res['content'][0]['text']
    assert res['isError'] and 'Missing: place, items' in text and 'itemz' in text, text
    assert 'A correct call: place_objects(place: "...", items: [...])' in text, text
    src = chr(10).join(['Scriptname T extends ObjectReference', 'Event OnInit()', '    Debug.Notification("hi")',
                        '    x = 3', 'EndEvent'])
    msg = mcpserver.script_errors('T', src, [{'file': 'T.psc', 'line': 4, 'col': 4, 'text': 'variable x is undefined'}], '')
    assert 'line 4' in msg and 'the line: x = 3' in msg and 'Declare it first' in msg, msg
    # (build_house's styles by a word of their name; a miss lists them)
    import agenttools
    import house
    kits = [{'id': k, 'label': v} for k, v in house.KITS.items()]
    assert agenttools._style(kits, 'nordic', 'house') == chr(92).join(['architecture', 'windhelm', 'interiorkits'])
    try:
        agenttools._style(kits, 'elven', 'house')
        raise AssertionError('an unknown style was taken')
    except ValueError as e:
        assert 'Windhelm (Nordic stone)' in str(e) and 'Shack' in str(e)


def test_mcp_agent():
    """A coding agent through the MCP handler: initialize, the tool list, a new interior, things placed in it (one
    Undo, marked with the agent's name), a refusal said as an error result, and undo_last_change taking back only the
    agent's own step."""
    import json
    import math
    import tempfile
    import edits
    import home
    import mcpserver
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    r, sid = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                       'params': {'protocolVersion': '2025-06-18', 'clientInfo': {'name': 'tester'}}}, None)
    assert r['result']['serverInfo']['name'] == 'skyforge'
    names = {t['name'] for t in mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, sid)['result']['tools']}
    assert {'place_objects', 'generate_navmesh', 'write_script', 'undo_last_change'} <= names

    def call(tool, **a):
        res = mcpserver.handle(server, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': tool, 'arguments': a}}, sid)['result']
        return res['isError'], res['content'][0]['text']
    err, text = call('new_interior', name='Agent Room')
    assert not err, text
    room = json.loads(text)['key']
    err, text = call('place_objects', place=room, items=[{'base': 'Skyrim.esm:0132FD', 'x': 0, 'y': 0, 'z': 0, 'rz': 90}])
    assert not err and json.loads(text)['placed'], text
    assert json.loads(text)['in'] == {'place': room, 'name': 'Agent Room'}, text
    assert server.ED.undo[-1][0] == mcpserver.MARK + 'tester: Place'
    k = json.loads(text)['placed'][0]
    assert abs(server.ED.new[k]['p'][5] - math.pi / 2) < 1e-4
    err, text = call('place_objects', place=room, items=[{'base': 'Skyrim.esm:FFFFFF', 'x': 0, 'y': 0, 'z': 0}])
    assert err                                           # (a refusal: an error result, nothing changed)
    server.ED.apply('The user\'s own', {'@Skyrim.esm:0165A8': {'edid': 'X', 'name': 'X'}})
    err, text = call('undo_last_change')
    assert err and 'user' in text
    server.ED.do_undo()
    err, text = call('undo_last_change')
    assert not err and k not in server.ED.new


def test_races_and_perks_lay_back():
    """Every race and perk of the game's own plugins lays back byte for byte (their shown values laid over them give
    the same fields, a race's head data too: head parts, presets, hair colours, face sets, tint layers), and copies into
    a plugin, none refused; the 18 perks' script fragments (VMAD) read and lay back byte for byte."""
    import fidmap
    import schema
    import vmad
    data = game().data_dir
    seen, refused, frags = {}, 0, 0

    def back(x):
        if x['kind'] == 'fids':
            return [k for k, _n in x['value']]
        if x['kind'] == 'perkfx':
            return [{k: (v[0] if k in ('quest', 'ability', 'form') else v) for k, v in r.items()} for r in x['value']]
        if x['kind'] == 'racehead':
            return _keys(x['value'])
        return x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in ('RACE', 'PERK') or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid))
                vm = next((b for t, b in fields if t == 'VMAD'), None)
                if rec.tag == 'PERK' and vm is not None:
                    d = vmad.decode(vm, lambda v: '%08X' % v, lambda v: '', 'PERK')
                    assert d is not None and vmad.encode(d, lambda k: int(k, 16) if k else 0) == vm, (name, hex(rec.formid))
                    frags += 1 if d.get('perk', {}).get('fragments') else 0
                try:
                    for t, b in fields:
                        fidmap.field(rec.tag, t, b, lambda v: v, None)
                except fidmap.Unknown:
                    refused += 1
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert seen.get('RACE', 0) > 200 and seen.get('PERK', 0) > 500 and refused == 0 and frags >= 18, (seen, refused, frags)
    print('    %s; %d perks with script fragments, all copied' % (', '.join('%d %s' % (n, t) for t, n in sorted(seen.items())), frags))


def test_race_and_perk_round_trip():
    """The Nord race given more health, a new ability and a skill bonus changed, and in its head data a head part and
    a hair colour added, a tint preset changed and one added, a female race preset taken out; Armsman's damage
    raised, its level changed and an ability added: saved, read back as changed, everything else as it was."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    nord, armsman, spell = by('NordRace'), by('Armsman00'), by('PerkMerchant')
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    p = plain(nord)
    head = _keys(p['NAM0']['value'])
    hair = next(f for f in g.forms if g.forms[f][1].tag == 'CLFM' and g.key(f) not in head['male']['hairs'])
    eyes = by('MaleEyesHumanAmber')
    head['male']['parts'].append({'part': g.key(eyes)})
    head['male']['hairs'].append(g.key(hair))
    head['male']['tints'][0]['presets'][0]['value'] = 0.5
    head['male']['tints'][0]['presets'].append({'color': head['male']['tints'][0]['presets'][1]['color'], 'value': 0.25})
    head['female']['presets'].pop()
    server.record_edit({'key': g.key(nord), 'set': {'DATA.health': 75.0, 'DATA.boost0': 15,
                                                    'SPLO': [k for k, _n in p['SPLO']['value']] + [g.key(spell)],
                                                    'NAM0': head}})
    q = plain(armsman)
    fx = [{k: (v[0] if k in ('quest', 'ability', 'form') else v) for k, v in r.items()} for r in q['PRKE']['value']]
    fx[0]['value'] = 1.5
    fx.append({'type': 1, 'rank': 0, 'priority': 0, 'ability': g.key(spell)})
    server.record_edit({'key': g.key(armsman), 'set': {'DATA.level': 5, 'PRKE': fx}})
    espwrite.Writer(g, server.ED, 'RacePerk.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'RacePerk.esp')])
    server.GD, server.ED = g2, edits.Edits()
    p2, q2 = plain(nord), plain(armsman)
    assert p2['DATA.health']['value'] == 75.0 and p2['DATA.boost0']['value'] == 15
    assert g.key(spell) in [k for k, _n in p2['SPLO']['value']] and p2['DATA.mheight']['value'] == p['DATA.mheight']['value']
    h0, h2 = p['NAM0']['value'], p2['NAM0']['value']
    m0, m2 = h0['male'], h2['male']
    assert [x['part'][0] for x in m2['parts']] == [x['part'][0] for x in m0['parts']] + [g.key(eyes)]
    assert m2['parts'][-1]['index'] == max(x['index'] for x in m0['parts']) + 1 and m2['morphs'] == m0['morphs'] > 0
    assert [k for k, _n in m2['hairs']] == [k for k, _n in m0['hairs']] + [g.key(hair)]
    pr0, pr2 = m0['tints'][0]['presets'], m2['tints'][0]['presets']
    assert pr2[0]['value'] == 0.5 and len(pr2) == len(pr0) + 1 and abs(pr2[-1]['value'] - 0.25) < 1e-6
    every = [x['index'] for s in ('male', 'female') for t in h0[s]['tints'] for x in t['presets']]
    assert pr2[-1]['index'] == max(every) + 1 and pr2[1:-1] == pr0[1:]
    assert h2['female']['presets'] == h0['female']['presets'][:-1] and h2['female']['tints'] == h0['female']['tints']
    assert q2['DATA.level']['value'] == 5 and abs(q2['PRKE']['value'][0]['value'] - 1.5) < 1e-6
    assert q2['PRKE']['value'][-1]['type'] == 1 and q2['PRKE']['value'][-1]['ability'][0] == g.key(spell)
    assert q2['PRKE']['value'][0]['conds'] == q['PRKE']['value'][0]['conds'] and len(q2['CTDA']['value']) == len(q['CTDA']['value'])
    for x in g2.plugins:
        x.close()


WORLD_TYPES = ('WTHR', 'CLMT', 'IMGS', 'LGTM', 'REGN', 'WATR', 'MUSC', 'ASPC', 'IDLE')


def test_world_records_lay_back():
    """Every weather, climate, image space, lighting template, region, water, music type, acoustic space and idle of
    the game's own plugins lays back byte for byte (its shown values laid over it give the same fields) and copies."""
    import fidmap
    import schema
    data = game().data_dir
    seen = {}

    def back(x):
        if x['kind'] == 'fids':
            return [k for k, _n in x['value']]
        if x['kind'] == 'list':
            return [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items()} for r in x['value']]
        return x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in WORLD_TYPES or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid), [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                for t, b in fields:
                    fidmap.field(rec.tag, t, b, lambda v: v, None)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert all(seen.get(t) for t in WORLD_TYPES), seen
    print('    %s' % ', '.join('%d %s' % (seen[t], t) for t in WORLD_TYPES))


def test_world_records_round_trip():
    """One field of each world type changed (a weather's fog and a colour, a climate's weathers, a region's weather
    and a new sound section, ...): saved into a temporary folder, read back changed."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    edid = {g.edid(f): f for f in g.forms if g.forms[f][1].tag in WORLD_TYPES}
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    key = lambda e: g.key(edid[e])
    pick = lambda t, ok: next(f for _e, f in sorted(edid.items()) if g.forms[f][1].tag == t and ok(plain(f)))
    wthr = edid['SkyrimClear']
    clmt = pick('CLMT', lambda p: p['WLST']['value'])
    imgs = pick('IMGS', lambda p: 'CNAM.saturation' in p)
    lgtm = pick('LGTM', lambda p: 'DATA.fadeend' in p)
    music = pick('MUSC', lambda p: p['TNAM']['value'])
    regn = pick('REGN', lambda p: p['RDWT']['value'] and not p['RDSA']['value'] and not p['RDMO']['value'])
    watr = pick('WATR', lambda p: 'DNAM.deep' in p)
    aspc = pick('ASPC', lambda p: p['SNAM']['value'] and p['BNAM']['value'])
    idle = pick('IDLE', lambda p: p['CTDA']['value'] and p['ANAM.parent']['value'])
    w = plain(wthr)
    colours = [list(r) for r in w['NAM0']['value']]
    colours[0][1] = '#102030'
    statics = [k for k, _n in w['TNAM']['value']][:-1]
    sets = {
        wthr: {'FNAM.dayfar': 12345.0, 'NAM0': colours, 'DATA.lightning': '#ff8000', 'TNAM': statics},
        clmt: {'WLST': [dict(_n=0, weather=key('SkyrimClear'), chance=40), dict(weather=g.key(wthr), chance=60)], 'TNAM.sunrise0': 30},
        imgs: {'CNAM.saturation': 0.5},
        lgtm: {'DATA.fogfar': 9999.0, 'DATA.ambient': '#405060'},
        regn: {'RDWT': [dict(weather=g.key(wthr), chance=77)], 'RDSA': [dict(sound=plain(aspc)['SNAM']['value'], when=15, chance=0.25)]},
        watr: {'DNAM.deep': '#0a1b2c', 'ANAM.opacity': 42},
        music: {'WNAM.fade': 3.5, 'PNAM.priority': 9},
        aspc: {'BNAM': ''},
        idle: {'DNAM': 'Actors\\Character\\Test.hkx', 'DATA.max': 7},
    }
    for f, s in sets.items():
        server.record_edit({'key': g.key(f), 'set': s})
    espwrite.Writer(g, server.ED, 'WorldData.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'WorldData.esp')])
    server.GD, server.ED = g2, edits.Edits()
    try:
        for f, s in sets.items():
            got = plain(f)
            for path, v in s.items():
                have = got[path]['value'] if path in got else None
                if got.get(path, {}).get('kind') == 'fids':
                    have = [k for k, _n in have]
                elif got.get(path, {}).get('kind') == 'list':
                    have = [{c: (x[0] if isinstance(x, list) else x) for c, x in r.items() if c != '_n'} for r in have]
                    v = [{c: x for c, x in r.items() if c != '_n'} for r in v]
                if isinstance(v, float):
                    assert abs(have - v) < 1e-3, (g.key(f), path, have, v)
                else:
                    assert have == v, (g.key(f), path, have, v)
        assert plain(wthr)['FNAM.daynear']['value'] == w['FNAM.daynear']['value'] and plain(wthr)['NAM0']['value'][1] == w['NAM0']['value'][1]
        i, rec = g2.forms[regn]             # (the region's new sounds are in a sound section of their own)
        fs = list(tes4.iter_subrecords(g2.plugins[i].data(rec)))
        k = [t for t, _b in fs].index('RDSA')
        assert i == len(g2.plugins) - 1 and fs[k - 1][0] == 'RDAT' and struct.unpack_from('<I', fs[k - 1][1])[0] == 7
    finally:
        for x in g2.plugins:
            x.close()


BATCH2_TYPES = ('LSCR', 'CSTY', 'VTYP', 'CLFM', 'LTEX', 'GRAS', 'ARTO', 'EFSH', 'IMAD', 'LCRT', 'EYES', 'TACT', 'IDLM',
                'DEBR', 'DUAL', 'MOVT', 'ADDN', 'ANIO', 'MATO', 'VOLI', 'ASTP', 'SPGD', 'COLL', 'BPTD', 'FSTP', 'FSTS',
                'IPCT', 'IPDS', 'CAMS', 'CPTH', 'RFCT', 'MATT', 'AACT', 'REVB', 'DOBJ')


def test_batch2_records_lay_back():
    """Every record of the second batch's 35 types in the game's own plugins copies (every field's form IDs known),
    and for the 35 shown in plain fields, its shown values laid over it give the same fields byte for byte (DEBR,
    BPTD, FSTS and DOBJ since the last six: their changes are tested in lastsix_tests)."""
    import fidmap
    import schema
    data = game().data_dir
    seen = {}

    def back(x):
        if x['kind'] == 'fids':
            return [k for k, _n in x['value']]
        if x['kind'] == 'list':
            return [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items()} for r in x['value']]
        return x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in BATCH2_TYPES or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                if schema.editable(rec.tag):
                    text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                    shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                    got = schema.apply(rec.tag, fields, {x['path']: back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                       lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                    assert got == fields, (name, rec.tag, hex(rec.formid), [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                for t, b in fields:
                    fidmap.field(rec.tag, t, b, lambda v: v, None)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert all(seen.get(t) for t in BATCH2_TYPES), [t for t in BATCH2_TYPES if not seen.get(t)]
    assert sum(schema.editable(t) for t in BATCH2_TYPES) == 35
    print('    %s' % ', '.join('%d %s' % (seen[t], t) for t in BATCH2_TYPES))


def test_batch2_records_round_trip():
    """One field of each shown second-batch type changed (a colour, a float, flags, a list), saved into a temporary
    folder and read back changed; the counts that follow a list (IMAD's key counts, IDLM IDLC, COLL INTV) say what the
    fields hold, and a field a record lacked goes where the game's have it (LTEX grass, CPTH shots)."""
    import tempfile
    import edits
    import espwrite
    import home
    import schema
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    shown = [t for t in BATCH2_TYPES if schema.editable(t) and t not in ('DEBR', 'BPTD', 'FSTS', 'DOBJ')]
    by_type = {}
    for f in sorted(g.forms):
        t = g.forms[f][1].tag
        if t in shown:
            by_type.setdefault(t, []).append(f)
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    tags = lambda f: [t for t, _b in tes4.iter_subrecords(g.plugins[g.forms[f][0]].data(g.forms[f][1]))]

    def pick(t, ok=lambda p, f: True):
        return next(f for f in by_type[t] if ok(plain(f), f))
    sat = schema.IMAD_MULT[0x11]
    imad = pick('IMAD')
    keys = [dict(r) for r in plain(imad)[sat]['value']]
    keys.append(dict(time=9.0, value=0.25))
    idlm = pick('IDLM', lambda p, f: len(p['IDLA']['value']) == 1)
    coll = pick('COLL', lambda p, f: len(p['CNAM']['value']) > 2)
    ltex = pick('LTEX', lambda p, f: not p['GNAM']['value'] and 'INAM' in tags(f))
    cpth = pick('CPTH', lambda p, f: not p['SNAM']['value'])
    ipds = pick('IPDS', lambda p, f: len(p['PNAM']['value']) > 3)
    grass = [g.key(f) for f in by_type.get('GRAS', [])][:2] or [g.key(f) for f in g.forms if g.forms[f][1].tag == 'GRAS'][:2]
    shots = [g.key(f) for f in g.forms if g.forms[f][1].tag == 'CAMS'][:2]
    efsh = pick('EFSH', lambda p, f: p['ICON']['value'] and 'DATA.fillcolor' in p)
    idles = [g.key(f) for f in g.forms if g.forms[f][1].tag == 'IDLE'][:1]
    tact = pick('TACT')
    voices = [g.key(f) for f in g.forms if g.forms[f][1].tag == 'VTYP']
    impacts = plain(ipds)['PNAM']['value']
    rows = [{c: (v[0] if isinstance(v, list) else v) for c, v in r.items()} for r in impacts][:-1]
    rows[0]['impact'] = rows[1]['impact']
    sets = {
        pick('LSCR'): {'SNAM.scale': 2.5, 'MOD2': 'Test\\Camera.nif'},
        pick('CSTY', lambda p, f: 'CSGD.offense' in p): {'CSGD.offense': 0.75},
        pick('VTYP'): {'DNAM.flags': 3},
        pick('CLFM'): {'CNAM.color': '#123456'},
        ltex: {'GNAM': grass, 'HNAM.friction': 20},
        pick('GRAS'): {'DATA.density': 77, 'DATA.flags': 5},
        pick('ARTO', lambda p, f: 'DNAM.type' in p): {'DNAM.type': 2},
        efsh: {'DATA.fillcolor': '#ff0000', 'DATA.fillin': 0.5, 'ICON': ''},
        imad: {sat: keys, 'DNAM.duration': 4.0},
        pick('LCRT', lambda p, f: 'CNAM.color' in p): {'CNAM.color': '#0a0b0c'},
        pick('EYES'): {'DATA.flags': 1},
        tact: {'VNAM': next(v for v in voices if v != plain(tact)['VNAM']['value'])},
        idlm: {'IDLA': [k for k, _n in plain(idlm)['IDLA']['value']] + idles, 'IDLT.timer': 6.0},
        pick('MOVT'): {'SPED.fwalk': 99.0},
        pick('ADDN'): {'DNAM.cap': 5},
        pick('ANIO', lambda p, f: p['BNAM']['value']): {'BNAM': 'TestUnload'},
        pick('MATO', lambda p, f: 'DATA.falloff' in p): {'DATA.falloff': 0.4},
        pick('VOLI'): {'CNAM.v': 0.33},
        pick('ASTP'): {'MPRT': 'Pater'},
        pick('SPGD'): {'DATA.gravity': 321.0},
        coll: {'CNAM': [k for k, _n in plain(coll)['CNAM']['value']][:-1]},
        pick('FSTP'): {'ANAM': 'TestTag'},
        pick('IPCT', lambda p, f: 'DODT.color' in p): {'DATA.radius': 3.0, 'DODT.color': '#abcdef'},
        ipds: {'PNAM': rows},
        pick('CAMS', lambda p, f: 'DATA.max' in p): {'DATA.max': 4.0},
        cpth: {'SNAM': shots},
        pick('RFCT'): {'DATA.flags': 1},
        pick('MATT'): {'BNAM.buoyancy': 0.5},
        pick('REVB'): {'DATA.decay': 1500},
    }
    # (dual casts and actions' colours are only in the DLC: changed where the load order has one)
    for t, ok, s in (('DUAL', lambda p: True, {'DATA.scale': 3}), ('AACT', lambda p: 'CNAM.color' in p, {'CNAM.color': '#fedcba'})):
        f = next((f for f in by_type.get(t, []) if ok(plain(f))), None)
        if f:
            sets[f] = s
    assert {g.forms[f][1].tag for f in sets} >= set(shown) - {'DUAL', 'AACT'}, set(shown) - {g.forms[f][1].tag for f in sets}
    for f, s in sets.items():
        server.record_edit({'key': g.key(f), 'set': s})
    espwrite.Writer(g, server.ED, 'Batch2.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Batch2.esp')])
    server.GD, server.ED = g2, edits.Edits()
    try:
        for f, s in sets.items():
            assert g2.forms[f][0] == len(g2.plugins) - 1, g.key(f)
            got = plain(f)
            for path, v in s.items():
                have = got[path]['value'] if path in got else None
                if got.get(path, {}).get('kind') == 'fids':
                    have = [k for k, _n in have]
                elif got.get(path, {}).get('kind') == 'list':
                    have = [{c: (x[0] if isinstance(x, list) else x) for c, x in r.items() if c != '_n'} for r in have]
                    v = [{c: x for c, x in r.items() if c != '_n'} for r in v]
                if isinstance(v, float):
                    assert abs(have - v) < 1e-3, (g.key(f), path, have, v)
                else:
                    assert have == v, (g.key(f), path, have, v)
        fs = lambda f: list(tes4.iter_subrecords(g2.plugins[g2.forms[f][0]].data(g2.forms[f][1])))
        d = dict(fs(imad))                  # (the saturation curve's key count in DNAM follows its new key)
        assert struct.unpack_from('<I', d['DNAM'], schema.IMAD_COUNT[sat])[0] == len(keys) == len(d[sat]) // 8
        d = dict(fs(idlm))
        assert d['IDLC'][0] == 2 and len(d['IDLA']) == 8
        d = dict(fs(coll))
        assert struct.unpack('<I', d['INTV'])[0] == len(d['CNAM']) // 4 == len(plain(coll)['CNAM']['value'])
        t = [x for x, _b in fs(ltex)]       # (grass after SNAM, before INAM; one form a field)
        assert t.count('GNAM') == len(grass) and t.index('SNAM') < t.index('GNAM') < t.index('INAM'), t
        t = [x for x, _b in fs(cpth)]
        assert t.count('SNAM') == len(shots) and t.index('DATA') < t.index('SNAM'), t
        assert dict(fs(efsh))['ICON'] == b'\0'      # (an emptied texture stays as an empty field)
    finally:
        for x in g2.plugins:
            x.close()


def test_voiced_line_and_lip():
    """A new line for Lydia voiced with Windows' speech (one Undo, kept in the cache until Save); saved into a temporary
    folder: its .wav is that speech, and with the Creation Kit's LipGenerator installed its .lip is made beside it.
    A recording that isn't a 16-bit .wav is refused."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import voice
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    home.HOME = out
    server.GD, server.ED = g, edits.Edits()
    server.dialogue_add({'npc': 'Skyrim.esm:0A2C8E', 'player': 'Ready?', 'says': 'I am sworn to carry your burdens.'})
    ik = next(k[1:] for k, e in server.ED.records.items() if e.get('_type') == 'INFO')
    got = server.voice_set({'info': ik, 'n': 1, 'female': True})
    assert got['voiced'] == [1] and server.ED.undo[-1][0].startswith('Voice a line')
    try:
        server.voice_set({'info': ik, 'n': 1, 'wav': 'bm90IGEgd2F2'})
        raise AssertionError('a file that is no wav was taken')
    except voice.VoiceError:
        pass
    w = espwrite.Writer(g, server.ED, 'Voiced.esp', out)
    w.write()
    wavs = [os.path.join(r, f) for r, _d, fs in os.walk(os.path.join(out, 'Sound')) for f in fs if f.endswith('.wav')]
    assert wavs, 'no voice file written'
    b = open(wavs[0], 'rb').read()
    src = server.ED.records['%' + ik]['_voice']['1']
    assert voice.check_wav(b)[0] == voice.RATE and b == open(src, 'rb').read() and any(b[44:])   # (the speech, not silence)
    if voice.lip_tool(os.path.dirname(g.data_dir)):
        lip = wavs[0][:-4] + '.lip'
        assert os.path.isfile(lip) and open(lip, 'rb').read()[:4] == bytes([1, 0, 0, 0]), w.warnings
    else:
        print('    (no LipGenerator here: lip files not checked)')
    # (Save again with nothing new: the voice saved before must stay. Save clears the edits, so the line had no voice in
    # hand and the next Save wrote silence over the recording; the owner, 5 Dec 2026: "are they getting lost?")
    import gamedata
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Voiced.esp')])
    try:
        w2 = espwrite.Writer(g2, edits.Edits(), 'Voiced.esp', out)
        assert w2.ai is not None
        w2.build()
        g2.plugins[w2.ai].close()           # (as Save does: let go of the file before it's replaced)
        w2.finish()
    finally:
        for p in g2.plugins:
            p.close()
    assert open(wavs[0], 'rb').read() == b, 'the saved voice was written over by a second Save'
    """The game's .fuz files (Skyrim - Voices_en0.bsa) are 'FUZE', 1, lip size, lip, xWMA: split and put back
    together, every 40th comes out byte for byte. With the CK's xWMAEncode: one of them decoded to a wav and made
    into a .fuz again has the game's own sound format (WMA 2, 44.1 kHz mono, 32 kbps)."""
    import voice
    g = game()
    arch = next(a for a in g.archives() if 'voices_en0' in a.path.lower())
    fuzes = sorted(p for p in arch.files if p.endswith('.fuz'))
    assert len(fuzes) > 70000, len(fuzes)
    with_lip = 0
    for p in fuzes[::40]:
        b = arch.read(p)
        lip, xwm = voice.fuz_unpack(b)
        assert xwm[:4] == b'RIFF' and xwm[8:12] == b'XWMA', p
        assert not lip or lip[:4] == bytes([1, 0, 0, 0]), p
        with_lip += bool(lip)
        assert voice.fuz_pack(lip, xwm) == bytes(b), p
    assert with_lip > len(fuzes[::40]) * 0.9
    game_dir = os.path.dirname(g.data_dir)
    if not voice.xwma_tool(game_dir):
        print('    (no xWMAEncode here: encoding not checked)')
        return
    import tempfile
    import home
    home.HOME = tempfile.mkdtemp(prefix='skyforge-test-')
    b = arch.read(fuzes[123])
    lip, xwm = voice.fuz_unpack(b)
    wav = voice.playable(game_dir, b, 'fuz')
    assert wav[:4] == b'RIFF' and wav[8:12] == b'WAVE' and voice.wav_info(wav) == (44100, 1)
    made = voice.make_fuz(game_dir, wav, lip)
    lip2, xwm2 = voice.fuz_unpack(made)
    assert lip2 == lip and xwm2[12:38] == xwm[12:38], (xwm2[12:38].hex(), xwm[12:38].hex())   # (fmt chunk)


def test_game_line_voice_paths():
    """Where the game looks for a response's voice: for one it voices, the files it ships (every voice type, each
    there in its archive); for one it doesn't, the speakers' voice types under the CK's file name."""
    import voice
    g = game()
    ix = voice.voice_index(g)
    assert len(ix) > 30000, len(ix)
    arch = next(a for a in g.archives() if 'voices_en0' in a.path.lower())
    infos = [f for f, (i, r) in g.forms.items() if r.tag == 'INFO' and i == 0]
    checked = 0
    for f in infos[::300]:
        files = voice.game_line_files(g, f)
        if ('skyrim.esm', f & 0xFFFFFF) in ix:
            for n, vts in files.items():
                for vt, stem in vts.items():
                    if stem.lower().startswith('sound\\voice\\') and (stem + '.fuz').lower() in arch.files:
                        assert stem.lower().endswith('_%08x_%d' % (f & 0xFFFFFF, n)), stem
                        checked += 1
    assert checked > 50, checked
    # (the CK's file names: the game's own say how quest and topic are cut; >99% of them made the same here)
    same = total = 0
    for f in infos[::20]:
        dial = g.info_topic.get(f)
        got = ix.get(('skyrim.esm', f & 0xFFFFFF))
        if dial is None or not got:
            continue
        df = g.fields(dial)
        qn = struct.unpack('<I', df['QNAM'])[0] if len(df.get('QNAM', b'')) == 4 else 0
        quest = g.edid(g.to_global(g.forms[dial][0], qn)) if qn else ''
        for n, vts in got.items():
            total += 1
            same += voice.line_name(quest, g.edid(dial), f, n).lower() == next(iter(vts.values())).rsplit('\\', 1)[1].lower()
    assert total > 1000 and same > total * 0.99, (same, total)
    # (made from the speakers: as Save names a line of the plugin's own)
    name =voice.line_name('MQ101Quest', 'LydiaTopicLongerThanFifteen', 0x0A2C8E, 2)
    assert name == 'MQ101Quest_LydiaTopicLonge_000A2C8E_2' and voice.line_name('VoicePowers', 'Shout03', 0x13E02, 1) == 'VoicePowers_Shout03_00013E02_1', name


def test_voice_a_game_line():
    """A response of the game's given a voice (one voice type): only a voice change (nothing of the record is
    written: the plugin holds no INFO), the file saved at the game's own path beside the plugin (.fuz with the CK's
    xWMAEncode, else .wav), listed for Get ready to share, whose .fuz choice also turns the plugin's own .wav lines
    into .fuz; taking it away and saving removes the file again. The game's own line plays (decoded) in the page."""
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import release
    import server
    import voice
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    home.HOME = out
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    ix = voice.voice_index(g)
    f = next(f for f, (i, r) in sorted(g.forms.items()) if r.tag == 'INFO' and i == 0 and ('skyrim.esm', f & 0xFFFFFF) in ix
             and len(ix[('skyrim.esm', f & 0xFFFFFF)].get(1, {})) > 1)
    ik = g.key(f)
    files = voice.game_line_files(g, f)
    vt = sorted(files[1])[0]
    got = server.voice_set({'info': ik, 'n': 1, 'vt': vt, 'female': vt.lower().startswith('female')})
    assert got['voiced'] == [1] and espwrite.voice_only(server.ED.records['%' + ik]), server.ED.records['%' + ik]
    assert server.ED.records['%' + ik]['_voice_text']['1'], 'the line\'s words kept for its lip file'
    assert server.game_voice_state(ik, sorted(files[1])[1])['voiced'] == [], 'another voice type was voiced too'
    try:
        server.voice_set({'info': ik, 'n': 1, 'vt': 'NoSuchVoiceType'})
        raise AssertionError('a voice type the line has not was taken')
    except ValueError:
        pass
    w = espwrite.Writer(g, server.ED, 'GameVoice.esp', out)
    w.write()
    p = tes4.PluginFile(os.path.join(out, 'GameVoice.esp'))
    try:
        assert not any(r.tag == 'INFO' for r, _ in p.walk()), 'the game\'s response was copied into the plugin'
    finally:
        p.close()
    fuz = bool(voice.xwma_tool(os.path.dirname(g.data_dir)))
    target = os.path.join(out, files[1][vt]) + ('.fuz' if fuz else '.wav')
    assert os.path.isfile(target), (target, w.warnings)
    if fuz:
        lip, xwm = voice.fuz_unpack(open(target, 'rb').read())
        assert xwm[8:12] == b'XWMA'
        assert not voice.lip_tool(os.path.dirname(g.data_dir)) or lip[:4] == bytes([1, 0, 0, 0]), w.warnings
    rel = os.path.relpath(target, out).replace('\\', '/')
    assert release.game_voices('GameVoice.esp') == [rel], release.game_voices('GameVoice.esp')
    # (in a release: packed at its path; with .fuz chosen, a .wav line of the plugin's own goes in as .fuz)
    own = os.path.join(out, 'Sound', 'Voice', 'GameVoice.esp', 'FemaleEvenToned', 'GameVoiceQ_Topic_00000801_1.wav')
    os.makedirs(os.path.dirname(own))
    import shutil
    shutil.copyfile(server.ED.records['%' + ik]['_voice']['1|' + vt.lower()], own)
    r = release.pack(out, 'GameVoice.esp', archive=False, voices='fuz', game_dir=os.path.dirname(g.data_dir))
    names = zipfile.ZipFile(r['zip']).namelist()
    assert rel in names, names
    if fuz:
        assert r['fuz'] == 1 and own_rel(own, out)[:-4] + '.fuz' in names and own_rel(own, out) not in names, names
    else:
        assert r['voice_note'] and own_rel(own, out) in names
    # (heard in the page: the game's own line, decoded, and the one saved here)
    if fuz:
        keep_base, server._voice_base = server._voice_base, lambda: out
        server.ED = edits.Edits()
        heard = server.voice_file(ik, 1, vt, game=True)
        assert heard[:4] == b'RIFF' and heard[8:12] == b'WAVE'
        assert server.game_voice_state(ik, vt)['voiced'] == [1], 'the saved voice isn\'t seen after Save'
        assert server.voice_file(ik, 1, vt)[8:12] == b'WAVE'
        server.voice_set({'info': ik, 'n': 1, 'vt': vt, 'remove': True})
        assert server.ED.records['%' + ik]['_voice'] == {'1|' + vt.lower(): ''}
        espwrite.Writer(g, server.ED, 'GameVoice.esp', out).write()
        server._voice_base = keep_base
        assert not os.path.exists(target) and release.game_voices('GameVoice.esp') == []


def own_rel(p, base):
    return os.path.relpath(p, base).replace('\\', '/')


def test_voice_from_fuz():
    """A line's voice given as a .fuz (a tester, 3 Dec 2026: "the feature to replace the .fuz"): kept as a wav with
    the .fuz's own lip file beside it, and Save puts that lip file in the .fuz it writes (not one made anew). The
    line's voice file names (GET /api/voice/names) are where the game looks. Needs the CK's xWMAEncode; skipped
    without it."""
    import base64
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import voice
    g = game()
    if not voice.xwma_tool(os.path.dirname(g.data_dir)):
        print('    (no xWMAEncode here: skipped)')
        return
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    home.HOME = out
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), None
    ix = voice.voice_index(g)
    f = next(f for f, (i, r) in sorted(g.forms.items()) if r.tag == 'INFO' and i == 0 and ('skyrim.esm', f & 0xFFFFFF) in ix)
    ik = g.key(f)
    files = voice.game_line_files(g, f)
    vt, stem = sorted(files[1].items())[0]
    names = server.voice_names(ik)
    assert any(x['path'] == stem for x in names['lines'][0]['files']), names
    assert server.voice_names('+R000801')['note'], 'an unsaved line has a file name'
    data, ext = voice.find_voice(g, stem, archives_only=True)
    assert ext == 'fuz'
    lip, _x = voice.fuz_unpack(data)
    server.voice_set({'info': ik, 'n': 1, 'vt': vt, 'fuz': base64.b64encode(data).decode()})
    src = server.ED.records['%' + ik]['_voice']['1|' + vt.lower()]
    assert open(src, 'rb').read(12)[8:12] == b'WAVE'
    if lip:
        assert open(src + '.lip', 'rb').read() == lip
    espwrite.Writer(g, server.ED, 'FuzVoice.esp', out).write()
    got_lip, xwm = voice.fuz_unpack(open(os.path.join(out, stem) + '.fuz', 'rb').read())
    assert xwm[8:12] == b'XWMA' and (not lip or got_lip == lip)
    try:
        server.voice_set({'info': ik, 'n': 1, 'vt': vt, 'xwm': base64.b64encode(b'not a sound at all').decode()})
        raise AssertionError('a file that isn\'t xWMA was taken')
    except ValueError:
        pass


def test_save_past_own_helpers():
    """Save replaces a plugin that one of Skyforge's own background helpers holds open (testers, 30 Nov 2026: "held
    open by another program" with nothing else running): the helper is stopped and the Save goes through; the
    helpers' jobs never open the plugin being made; a plugin held by something else still says so and changes
    nothing. All in a temp folder, never Data."""
    import subprocess
    import sys as _sys
    import tempfile
    import time as _time
    import edits
    import espwrite
    import home
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = home.BACKUPS, dict(server._SURVEY)
    home.BACKUPS = os.path.join(out, 'backups')
    holder = None
    try:
        # (a plugin of our own in the temp folder: one thing placed)
        chair = g.key(next(f for f in g.forms if g.edid(f) == 'CommonChair01'))
        inn = g.key(next(c for c in g.interiors if g.edid(c) == 'RiverwoodSleepingGiantInn'))
        ed = edits.Edits()
        ed.apply('Place', {ed.new_key(): {'base': chair, 'cell': inn, 'p': [0, 0, 0, 0, 0, 0], 's': 1.0}})
        espwrite.Writer(g, ed, 'HeldOpen.esp', out).write()
        path = os.path.join(out, 'HeldOpen.esp')
        # (the helpers' list leaves it out)
        assert gamedata.job_plugins([r'C:\x\Skyrim.esm', path], 'heldopen.ESP') == [r'C:\x\Skyrim.esm']
        # (a "helper" holding it open, as survey.py and the provers did)
        code = 'import time,sys; f=open(sys.argv[1],"rb"); time.sleep(120)'
        holder = subprocess.Popen([_sys.executable, '-c', code, path])
        _time.sleep(1.0)
        server._SURVEY['proc'] = holder
        ed2 = edits.Edits()
        ed2.apply('Place', {ed2.new_key(): {'base': chair, 'cell': inn, 'p': [50, 0, 0, 0, 0, 0], 's': 1.0}})
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        w = espwrite.Writer(g2, ed2, 'HeldOpen.esp', out)
        w.build()
        g2.plugins[-1].close()
        t0 = _time.time()
        server._finish(w)
        assert holder.poll() is not None, 'the helper was stopped'
        assert _time.time() - t0 < 30
        for p in g2.plugins:
            p.close()
        g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        mine = [x for x in g3.refs(g3.from_key(inn)) if x['ref'] >> 24 == len(g3.plugins) - 1]
        assert len(mine) == 2, len(mine)
        for p in g3.plugins:
            p.close()
        # (held by something that isn't ours: the message, the file as it was)
        other = subprocess.Popen([_sys.executable, '-c', code, path])
        _time.sleep(1.0)
        server._SURVEY['proc'] = None
        before = open(path, 'rb').read()
        g4 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        w = espwrite.Writer(g4, ed2, 'HeldOpen.esp', out)
        w.build()
        g4.plugins[-1].close()
        try:
            server._finish(w)
            raise AssertionError('saved over a file another program holds')
        except espwrite.CantSave as e:
            # (Windows names the holder now, instead of a guess: 5 Dec 2026)
            import hostos
            if hostos.windows():
                assert 'is open in' in str(e) and 'python' in str(e).lower(), str(e)
            else:
                assert 'held open' in str(e)
        finally:
            other.kill(); other.wait(10)
            for p in g4.plugins:
                p.close()
        assert open(path, 'rb').read() == before and not os.path.exists(path + '.skyforge-tmp')

        # (a helper left over from an earlier session, that this one doesn't know of: found by Windows, stopped, saved)
        stray_dir = tempfile.mkdtemp(prefix='skyforge-test-')
        stray = os.path.join(stray_dir, 'dunprove.py')
        with open(stray, 'w') as fh:
            fh.write('import time,sys\nf=open(sys.argv[1],"rb")\ntime.sleep(120)\n')
        left = subprocess.Popen([_sys.executable, stray, path])
        _time.sleep(1.5)
        server._SURVEY['proc'] = None; server._DUN['prover'] = None
        g5 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        w = espwrite.Writer(g5, ed2, 'HeldOpen.esp', out)
        w.build()
        g5.plugins[-1].close()
        try:
            server._finish(w)
            assert left.poll() is not None, 'the stray helper was stopped'
        finally:
            if left.poll() is None:
                left.kill()
            for p in g5.plugins:
                p.close()
    finally:
        if holder and holder.poll() is None:
            holder.kill()
        home.BACKUPS = keep[0]
        server._SURVEY.clear(); server._SURVEY.update(keep[1])


def test_archives_and_seq_as_the_game():
    """As SkyrimSE.exe does it (docs/exe-research.md): archives are the ini's sResourceArchiveList and List2
    (SkyrimCustom.ini winning over Skyrim.ini, else the built-in list), Update.bsa, then each plugin's '<plugin>.bsa'
    and '<plugin> - Textures.bsa' only ('- Meshes.bsa' isn't loaded); a SEQ file is named by the plugin's name cut
    at its first dot. The real game's archives are the same 92 as before."""
    import tempfile
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = os.environ.get('SKYFORGE_INI_FOLDER')
    try:
        os.environ['SKYFORGE_INI_FOLDER'] = out
        with open(os.path.join(out, 'Skyrim.ini'), 'w') as f:
            f.write('[Archive]\nsResourceArchiveList=A.bsa, B.bsa\nsResourceArchiveList2=C.bsa\n')
        with open(os.path.join(out, 'SkyrimCustom.ini'), 'w') as f:
            f.write('[Archive]\nsResourceArchiveList2=D.bsa, C.bsa\n')
        got = gamedata.archive_names(out, ['Mod.esp', 'Other.esm'])
        assert got == ['A.bsa', 'B.bsa', 'D.bsa', 'C.bsa', 'Update.bsa', 'Mod.bsa', 'Mod - Textures.bsa', 'Other.bsa',
                       'Other - Textures.bsa'], got
        os.remove(os.path.join(out, 'Skyrim.ini'))          # (no Skyrim.ini: the game folder's Skyrim_default.ini)
        assert gamedata.archive_names(os.path.join(out, 'Data'), [])[0] == 'Skyrim - Misc.bsa'
    finally:
        if keep is None:
            os.environ.pop('SKYFORGE_INI_FOLDER', None)
        else:
            os.environ['SKYFORGE_INI_FOLDER'] = keep
    assert gamedata.seq_name('My.Mod.esp') == 'My.seq' and gamedata.seq_name('Plain.esp') == 'Plain.seq'
    g = game()
    assert all(not os.path.basename(a.path).lower().startswith(('skyrim.esm - ', 'update.esm - ')) for a in g.archives())


def test_play_here_custom_ini():
    """Play here's start cell goes in Skyrim.ini, as on 28 Nov 2026 when a new character started at the spot (from
    SkyrimCustom.ini, 30 Nov - 1 Dec, the game stopped at the title screen every time): the owner's Skyrim.ini comes
    back byte for byte (other lines and non-English bytes kept), SkyrimCustom.ini isn't touched. Made-up files in a
    temp folder only."""
    import tempfile
    import home
    import playtest
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = (playtest.ini_path, playtest.plugins_txt, playtest.RESTORE, home.BACKUPS)
    try:
        mg = os.path.join(out, 'My Games')
        os.makedirs(mg)
        playtest.ini_path = lambda: os.path.join(mg, 'Skyrim.ini')
        playtest.plugins_txt = lambda: os.path.join(out, 'plugins.txt')
        playtest.RESTORE = os.path.join(out, 'play-restore.json')
        home.BACKUPS = os.path.join(out, 'backups')
        own = b'[Display]\r\nfGamma=1.1\r\n; caf\xe9\r\n[General]\r\nsLanguage=ENGLISH\r\nsStartingCell=Somewhere\r\nbFoo=1\r\n'
        with open(playtest.ini_path(), 'wb') as f:
            f.write(own)
        custom = playtest.custom_ini_path()
        playtest._keep([], out, out)
        playtest._set_ini({'sStartingCell': 'Riverwood'})
        now = open(playtest.ini_path(), 'rb').read()
        assert b'sStartingCell=Riverwood' in now and b'Somewhere' not in now and b'caf\xe9' in now and b'bFoo=1' in now
        assert not os.path.exists(custom), 'SkyrimCustom.ini not made'
        playtest.restore()
        assert open(playtest.ini_path(), 'rb').read() == own, 'Skyrim.ini back byte for byte'
        # (no Skyrim.ini there at all: made for the game, then taken away)
        os.remove(playtest.ini_path())
        playtest._keep([], out, out)
        playtest._set_ini({'sStartingCell': 'WhiterunBanneredMare'})
        assert b'sStartingCell=WhiterunBanneredMare' in open(playtest.ini_path(), 'rb').read()
        playtest.restore()
        assert not os.path.exists(playtest.ini_path())
    finally:
        playtest.ini_path, playtest.plugins_txt, playtest.RESTORE, home.BACKUPS = keep


def test_play_here_start_settings():
    """Play here always names where to start (a new character: sStartingCell; a saved one: coc), whatever else the
    play plugin holds: once only a plugin with dialogue (a voice folder) got its start lines."""
    import ast
    import inspect
    import playtest
    assert playtest.start_settings('NewShart', {}) == ({'sStartingCell': 'NewShart'}, [])
    keys, lines = playtest.start_settings('NewShart', {'save': 'x', 'god': True})
    assert keys == {} and lines[0] == 'coc NewShart' and 'tgm' in lines       # (console lines for the player, coc first)
    # (no start-up command: the game reads sStartingConsoleCommand only while shutting down, docs/exe-research.md)
    assert "['sStartingConsoleCommand']" not in inspect.getsource(playtest.start)
    # (in start(), the call sits right in the Play here branch, not under some other condition)
    tree = ast.parse(inspect.getsource(playtest.start).lstrip())
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and any(isinstance(c, ast.Call) and getattr(c.func, 'id', '') == 'start_settings'
                                            for b in node.body for c in ast.walk(b)):
            assert "mode == 'here'" in ast.unparse(node.test) or 'mode' in ast.unparse(node.test), ast.unparse(node.test)
            break
    else:
        raise AssertionError('start_settings not called from start()')


def test_cli():
    """app/cli.py in a home of its own (never Data): a job script (a record edited, things placed in a new interior,
    the guide's iron weapons example) saves a plugin into the output folder that reads back; a later one-shot `set`
    adds to that same plugin; --dry-run writes nothing; a missing record is said, not a traceback; and it refuses to
    run while a Skyforge answers on the same home."""
    import json
    import subprocess
    import tempfile
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    g = game()
    work = tempfile.mkdtemp(prefix='skyforge-test-')
    env = dict(os.environ, SKYFORGE_HOME=work, SKYFORGE_DATA=g.data_dir)
    cli = os.path.join(APP, 'cli.py')
    data_before = set(os.listdir(g.data_dir))

    def run(*a):
        r = subprocess.run([sys.executable, cli, '--only', '--load', 'Update.esm', '--quiet'] + list(a), env=env,
                           capture_output=True, text=True, encoding='utf-8', timeout=600)
        return r.returncode, r.stdout, r.stderr
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    sword, dagger = by('IronSword'), by('IronDagger')
    job = os.path.join(work, 'job.py')
    with open(job, 'w', encoding='utf-8') as f:
        f.write('''
sf.set('IronSword', {'FULL': 'Old Iron Sword', 'DATA.value': 61})
for r in sf.find('Iron', type='WEAP'):            # (the guide's example: iron weapons 10% stronger)
    d = sf.get(r['key']).get('DATA.damage')
    if d and r['edid'] == 'IronDagger':
        sf.set(r['key'], {'DATA.damage': round(d * 1.1) + 1})
kw = sf.get('IronSword')['KWDA']
sf.set('IronSword', KWDA=kw + [sf.key('VendorItemWeapon')])
room = sf.new_interior('Cli Hall', style=sf.args['style'])
sf.place_many(room, [dict(base='BarrelEmpty01', x=i * 90, y=0, z=0, rz=90) for i in range(4)])
assert len(sf.things(room)) == 4
''')
    code, out, err = run('--plugin', 'CliJob.esp', '--run', job, '--arg', 'style=house')
    assert code == 0, err
    saved = os.path.join(work, 'output', 'CliJob.esp')
    assert os.path.isfile(saved), os.listdir(work)
    code, out, err = run('--plugin', 'CliJob.esp', 'set', 'IronDagger', 'FULL=Cli Dagger', '--json')
    assert code == 0, err
    assert json.loads(out)['FULL'] == 'Cli Dagger'
    code, out, err = run('--plugin', 'CliJob.esp', '--dry-run', 'set', 'IronSword', 'DATA.value=1')
    assert code == 0, err
    code, out, err = run('get', 'NoSuchEditorIdHere')
    assert code == 1 and 'NoSuchEditorIdHere' in err and 'Traceback' not in err, err
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [saved])
    try:
        me = len(g2.plugins) - 1
        assert g2.forms[sword][0] == me and g2.forms[dagger][0] == me
        import edits
        import server
        server.GD, server.ED = g2, edits.Edits()
        s = {i['path']: i['value'] for i in server.record_plain(sword)}
        d0 = {i['path']: i['value'] for i in server.record_plain(dagger)}
        server.GD = g
        d1 = {i['path']: i['value'] for i in server.record_plain(dagger)}
        assert s['FULL'] == 'Old Iron Sword' and s['DATA.value'] == 61, s      # (61, not the dry run's 1)
        assert g.key(by('VendorItemWeapon')) in [k for k, _n in s['KWDA']]
        assert d0['FULL'] == 'Cli Dagger' and d0['DATA.damage'] == round(d1['DATA.damage'] * 1.1) + 1, (d0, d1)
        hall = next(c for c in g2.interiors if g2.name(c) == 'Cli Hall')
        assert len(list(g2.refs(hall))) == 4
    finally:
        for p in g2.plugins:
            p.close()
    assert set(os.listdir(g.data_dir)) == data_before          # (nothing written into Data)

    # (a Skyforge open on the same home: refused, nothing loaded)
    class Answer(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{}')

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(('127.0.0.1', 0), Answer)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with open(os.path.join(work, 'skyforge_running.json'), 'w') as f:
            json.dump({'url': 'http://127.0.0.1:%d/' % srv.server_address[1]}, f)
        code, out, err = run('find', 'iron')
        assert code == 1 and 'open' in err, (code, err)
    finally:
        srv.shutdown()
        srv.server_close()


def _esl_plugin(folder, name='Spread.esp'):
    """A plugin written to a temp folder with its own forms spread past 0xFFF: a keyword, an item that has it, a
    list of both, a start-game quest with a topic and a line, an interior cell with the item placed in it."""
    import plugintree
    import tes4
    own = 1 << 24
    z = lambda t: t.encode() + b'\0'
    u = lambda *v: struct.pack('<%dI' % len(v), *v)
    enc = lambda fs: b''.join(struct.pack('<4sH', t.encode(), len(b)) + b for t, b in fs)
    KYWD, MISC, FLST, QUST, CELL, REFR, DIAL, INFO = (own | x for x in (0x1234, 0x0900, 0x2001, 0x3003, 0x4567, 0x4568, 0x5001, 0x5002))
    hdr = enc([('HEDR', struct.pack('<fiI', 1.71, 8, 0x5003)), ('CNAM', z('Test')), ('MAST', z('Skyrim.esm')), ('DATA', bytes(8))])
    tree = plugintree.Plugin.empty(hdr)
    rec = lambda tag, fid, fs, flags=0: plugintree.Rec.new(tag, flags, fid, enc(fs))
    top = lambda tag, *kids: tree.tops.append(plugintree.Group(plugintree.type_label(tag), tes4.G_TOP, kids=list(kids)))
    top('KYWD', rec('KYWD', KYWD, [('EDID', z('SpreadKey'))]))
    top('MISC', rec('MISC', MISC, [('EDID', z('SpreadThing')), ('KSIZ', u(1)), ('KWDA', u(KYWD))]))
    top('FLST', rec('FLST', FLST, [('EDID', z('SpreadList')), ('LNAM', u(KYWD)), ('LNAM', u(MISC)), ('LNAM', u(0x00000F))]))
    obj = CELL & 0xFFFFFF
    kids = plugintree.Group(CELL, tes4.G_CELL_CHILDREN, kids=[plugintree.Group(CELL, tes4.G_CELL_TEMPORARY, kids=[
        rec('REFR', REFR, [('NAME', u(MISC)), ('DATA', bytes(24))])])])
    sub = plugintree.Group((obj // 10) % 10, tes4.G_INT_SUBBLOCK, kids=[rec('CELL', CELL, [('EDID', z('SpreadRoom')), ('DATA', b'\x01\x00')]), kids])
    top('CELL', plugintree.Group(obj % 10, tes4.G_INT_BLOCK, kids=[sub]))
    topic = plugintree.Group(DIAL, tes4.G_TOPIC_CHILDREN, kids=[rec('INFO', INFO, [('TRDT', bytes(24)), ('NAM1', z('Hello.'))])])
    top('DIAL', rec('DIAL', DIAL, [('EDID', z('SpreadTopic')), ('QNAM', u(QUST))]), topic)
    top('QUST', rec('QUST', QUST, [('EDID', z('SpreadQuest')), ('DNAM', struct.pack('<HBBi', 1, 0, 0, 0))]))
    path = os.path.join(folder, name)
    open(path, 'wb').write(tree.bytes())
    stem = name[:-4]
    os.makedirs(os.path.join(folder, 'SEQ'))
    open(os.path.join(folder, 'SEQ', stem + '.seq'), 'wb').write(u(QUST))
    voice = os.path.join(folder, 'Sound', 'Voice', name, 'MaleNord')
    os.makedirs(voice)
    for ext in ('wav', 'lip'):
        open(os.path.join(voice, 'SpreadQues_SpreadTopic_%08X_1.%s' % (INFO & 0xFFFFFF, ext)), 'wb').write(ext.encode())
    face = os.path.join(folder, 'Meshes', 'Actors', 'Character', 'FaceGenData', 'FaceGeom', name)
    os.makedirs(face)
    open(os.path.join(face, '%08X.nif' % (MISC & 0xFFFFFF)), 'wb').write(b'face')       # (in range: stays)
    open(os.path.join(face, '%08X.nif' % (KYWD & 0xFFFFFF)), 'wb').write(b'kywd')      # (moved: renamed)
    return path, dict(KYWD=KYWD, MISC=MISC, FLST=FLST, QUST=QUST, CELL=CELL, REFR=REFR, DIAL=DIAL, INFO=INFO)


def test_esl_check_and_compact():
    """A plugin (written to a temp folder only) whose own forms run past 0xFFF: the check says compacting makes it
    fit, warns about its new cell, and refuses when another plugin masters on it. Compacted, every own form is in
    0x800-0xFFF, every link inside it follows (fields, the cell's and topic's groups, the cell's block), its SEQ,
    voice and FaceGen files are renamed to match, the old file is in backups, and it can be flagged light."""
    import tempfile
    import esl
    import tes4
    folder = tempfile.mkdtemp(prefix='skyforge-test-')
    backups = os.path.join(folder, 'backups')
    path, F = _esl_plugin(folder)
    c = esl.check(path)
    assert c['own'] == 8 and c['out_of_range'] == 7 and not c['fits'] and c['can_compact'], c
    assert c['cells'] == 1 and any('cell' in n for n in c['notes'])
    assert not esl.check(path, ['Other.esp'])['can_compact']     # (another plugin masters on it: not offered)
    assert not esl.set_light(path, False, backups)['changed']    # (nothing to clear)
    got = esl.compact_file(path, backups, os.path.join(folder, 'cache'))
    assert got['moved'] == 7 and os.path.isfile(got['backup']) and got['seq'] and got['renamed'] == 3, got
    mp = {int(a, 16): int(b, 16) for a, b in got['map'].items()}
    new = {k: (v & 0xFF000000) | mp.get(v & 0xFFFFFF, v & 0xFFFFFF) for k, v in F.items()}
    assert new['MISC'] == F['MISC']                               # (already in range: kept)
    assert all(0x800 <= (v & 0xFFFFFF) <= 0xFFF for v in new.values())
    p = tes4.PluginFile(path)
    try:
        assert p.header['next_id'] == max(v & 0xFFFFFF for v in new.values()) + 1
        seen = {}
        for rec, groups in p.walk():
            seen[rec.tag] = (rec, groups, dict(tes4.iter_subrecords(p.data(rec))), list(tes4.iter_subrecords(p.data(rec))))
        u = lambda b: struct.unpack('<I', b)[0]
        assert set(r.formid for r, _g, _f, _l in seen.values()) == set(new.values())
        assert u(seen['MISC'][2]['KWDA']) == new['KYWD']
        assert [u(b) for t, b in seen['FLST'][3] if t == 'LNAM'] == [new['KYWD'], new['MISC'], 0x00000F]
        assert u(seen['REFR'][2]['NAME']) == new['MISC']
        assert u(seen['DIAL'][2]['QNAM']) == new['QUST']
        labels = {gt: lb for gt, lb, _o in seen['REFR'][1]}
        obj = new['CELL'] & 0xFFFFFF
        assert labels[tes4.G_CELL_CHILDREN] == labels[tes4.G_CELL_TEMPORARY] == new['CELL']
        assert labels[tes4.G_INT_BLOCK] == obj % 10 and labels[tes4.G_INT_SUBBLOCK] == (obj // 10) % 10
        assert dict((gt, lb) for gt, lb, _o in seen['INFO'][1])[tes4.G_TOPIC_CHILDREN] == new['DIAL']
    finally:
        p.close()
    assert struct.unpack('<I', open(os.path.join(folder, 'SEQ', 'Spread.seq'), 'rb').read())[0] == new['QUST']
    voice = os.path.join(folder, 'Sound', 'Voice', 'Spread.esp', 'MaleNord')
    assert sorted(os.listdir(voice)) == ['SpreadQues_SpreadTopic_%08X_1.%s' % (new['INFO'] & 0xFFFFFF, e) for e in ('lip', 'wav')]
    face = os.path.join(folder, 'Meshes', 'Actors', 'Character', 'FaceGenData', 'FaceGeom', 'Spread.esp')
    assert open(os.path.join(face, '%08X.nif' % (new['KYWD'] & 0xFFFFFF)), 'rb').read() == b'kywd'
    assert open(os.path.join(face, '%08X.nif' % (new['MISC'] & 0xFFFFFF)), 'rb').read() == b'face'
    c = esl.check(path)
    assert c['fits'] and not c['can_compact'] and not c['light']
    assert esl.compact_file(path, backups)['moved'] == 0          # (a second time: nothing to do)
    assert esl.set_light(path, True, backups)['changed']
    assert esl.check(path)['light'] and esl.check(path)['flagged']


SETTING_TYPES = ('GMST', 'RELA', 'AVIF')


def test_settings_relationships_skills_lay_back():
    """Every game setting, relationship and actor value (skill trees too) of the game's own plugins lays back byte for
    byte (its shown values laid over it give the same fields) and copies: 1,650-odd, 674 and 150-odd."""
    import fidmap
    import schema
    data = game().data_dir
    seen = {}

    def back(x):
        if x['kind'] == 'perktree':
            return [{k: (v[0] if k in ('perk', 'skill') else v) for k, v in r.items()} for r in x['value']]
        return x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in SETTING_TYPES or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid), [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                for t, b in fields:
                    fidmap.field(rec.tag, t, b, lambda v: v, None)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert seen.get('GMST', 0) > 1600 and seen.get('RELA', 0) > 600 and seen.get('AVIF', 0) > 140, seen
    print('    %s' % ', '.join('%d %s' % (n, t) for t, n in sorted(seen.items())))


def test_settings_relationships_skills_round_trip():
    """Game settings (a float, an int, a text) changed; a relationship added, one's rank changed, one taken away; the
    Enchanting tree given a perk that was in no tree (linked from a node, then moved), a node taken out, its name and
    abbreviation changed: saved into a temp folder, read back as changed, the rest as it was."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    gs = {s['edid']: s for s in server.game_settings()['settings']}
    assert len(gs) > 1600 and gs['fJumpHeightMin']['kind'] == 'float' and gs['sHealth']['kind'] == 'text'
    assert gs['sHealth']['value'] == 'Health' and not gs['fJumpHeightMin']['changed']
    iname = next(e for e, s in sorted(gs.items()) if s['kind'] == 'int' and s['value'] > 0)
    for e, v in (('fJumpHeightMin', 150.5), (iname, gs[iname]['value'] + 7), ('sHealth', 'Vigour')):
        server.record_edit({'key': gs[e]['key'], 'set': {'DATA': v}})
    gs2 = {s['edid']: s for s in server.game_settings()['settings']}
    assert gs2['fJumpHeightMin']['changed'] and gs2['fJumpHeightMin']['game'] == gs['fJumpHeightMin']['value']
    # (relationships: from either side)
    inge = g.key(by('IngeAtAfAlan'))
    p = {i['path']: i['value'] for i in server.record_plain(by('IngeAtAfAlan'))}
    a, b = p['DATA.parent'], p['DATA.child']
    assert any(r['key'] == inge and r['is'] == 'child' for r in server.relationships(b)['relationships'])
    other = next((r for r in server.relationships(a)['relationships'] if r['key'] != inge), None)
    lydia, balgruuf = g.key(by('HousecarlWhiterun')), g.key(by('BalgruuftheGreater'))
    made = server.relationship_add({'npc': lydia, 'other': balgruuf, 'is': 'child', 'rank': 1})['key']
    server.record_edit({'key': inge, 'set': {'DATA.rank': 8}})
    gone = other['key'] if other else None
    if gone:
        server.relationship_remove({'key': gone})
    rl = server.relationships(lydia)['relationships']
    assert any(r['key'] == made and r['is'] == 'child' and r['other'][0] == balgruuf and r['rank_name'] == 'Ally' for r in rl)
    # (the Enchanting tree)
    ench = by('AVEnchanting')
    tree = {i['path']: i for i in server.record_plain(ench)}
    nodes = [{k: (v[0] if k in ('perk', 'skill') else v) for k, v in n.items()} for n in tree['PNAM']['value']]
    loose = next(f for f in g.forms if g.forms[f][1].tag == 'PERK' and not server.skill_trees_of(g.key(f))['trees'])
    assert not server.skill_trees_of(g.key(loose))['trees']
    nid = max(n['id'] for n in nodes) + 1
    nodes[1]['links'].append(nid)
    nodes.append({'perk': g.key(loose), 'skill': g.key(ench), 'flags': 1, 'x': 5, 'y': 3, 'h': 0.25, 'v': 0.0, 'id': nid, 'links': []})
    cut = nodes[-2]['id']
    nodes = [n for n in nodes if n['id'] != cut]
    for n in nodes:
        n['links'] = [x for x in n['links'] if x != cut]
    server.record_edit({'key': g.key(ench), 'set': {'PNAM': nodes, 'FULL': 'Runecraft', 'ANAM': 'RC'}})
    assert [t['key'] for t in server.skill_trees_of(g.key(loose))['trees']] == [g.key(ench)]
    espwrite.Writer(g, server.ED, 'Settings.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Settings.esp')])
    server.GD, server.ED = g2, edits.Edits()
    try:
        gs3 = {s['edid']: s for s in server.game_settings()['settings']}
        assert abs(gs3['fJumpHeightMin']['value'] - 150.5) < 1e-6 and gs3['fJumpHeightMin']['plugin'] == 'Settings.esp'
        assert gs3[iname]['value'] == gs[iname]['value'] + 7 and gs3['sHealth']['value'] == 'Vigour'
        assert gs3['sHealth']['game'] == 'Health' and gs3['sHealth']['changed']
        same = next(e for e, x in sorted(gs.items()) if x['kind'] == 'float' and e != 'fJumpHeightMin' and not x['changed'])
        assert gs3[same]['value'] == gs[same]['value'] and not gs3[same]['changed']
        rl = server.relationships(lydia)['relationships']
        assert any(r['is'] == 'child' and r['other'][0] == balgruuf and r['rank'] == 1 and not r['new'] for r in rl)
        assert next(r for r in server.relationships(b)['relationships'] if r['key'] == inge)['rank_name'] == 'Archnemesis'
        if gone:
            assert gone not in [r['key'] for r in server.relationships(a)['relationships']]
            assert g2.forms[g2.from_key(gone)][1].flags & tes4.DELETED
        t2 = {i['path']: i for i in server.record_plain(g2.from_key(g.key(ench)))}
        n2 = t2['PNAM']['value']
        assert t2['FULL']['value'] == 'Runecraft' and t2['ANAM']['value'] == 'RC'
        assert len(n2) == len(nodes) and cut not in [n['id'] for n in n2] and all(cut not in n['links'] for n in n2)
        assert n2[-1]['perk'][0] == g.key(loose) and n2[-1]['x'] == 5 and abs(n2[-1]['h'] - 0.25) < 1e-6
        assert nid in n2[1]['links'] and [t['key'] for t in server.skill_trees_of(g.key(loose))['trees']] == [g.key(ench)]
        assert t2['AVSK.usemult']['value'] == tree['AVSK.usemult']['value']
    finally:
        for x in g2.plugins:
            x.close()


def test_bc7_reserved_mode():
    assert bc7.block(bytes(16)) == [(0, 0, 0, 0)] * 16



def test_packages_lay_back():
    """Every AI package of the game's own plugins lays back byte for byte (its shown values, data and tree laid over
    it give the same fields) and copies; its own conditions are the run before PKCU (none has a CITC), every branch's
    follow their CITC; a tree with a branch taken out and one copied reads back as that tree."""
    import fidmap
    import schema
    data = game().data_dir
    n = trees = edited = 0

    def back(x):
        if x['kind'] == 'pkdata':
            return [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items()} for r in x['value']]
        return x['value']
    fid_of = lambda k: int(k, 16) if k else 0
    text_bytes = lambda t: t.encode('cp1252') + b'\0'
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag != 'PACK' or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                shown = schema.decode('PACK', fields, lambda v: '', lambda v: '%08X' % v, tes4.zstr)
                got = schema.apply('PACK', fields, {x['path']: back(x) for x in shown}, fid_of, text_bytes)
                assert got == fields, (name, hex(rec.formid))
                for t, b in fields:
                    fidmap.field('PACK', t, b, lambda v: v, None)
                tags = [t for t, _b in fields]
                own = sum(1 for t in tags[:tags.index('PKCU')] if t == 'CTDA')
                by = {x['path']: x for x in shown}
                assert len(by['CTDA']['value']) == own and 'CITC' not in tags[:tags.index('PKCU')]
                rows = by['PRCB']['value']
                n += 1
                if not rows:
                    continue
                trees += 1
                # (its own conditions changed: no branch's CITC moves)
                more = schema.apply('PACK', fields, {'CTDA': by['CTDA']['value'] + [dict(by['CTDA']['value'][0], _n=None)]}
                                    if own else {}, fid_of, text_bytes)
                assert [b for t, b in more if t == 'CITC'] == [b for t, b in fields if t == 'CITC']
                # (a branch under the top taken out with what's under it, the first one under the top copied after it)
                kids = [k for k, r in enumerate(rows) if r['depth'] == 1]
                if len(kids) < 2:
                    continue
                end = lambda j: next((k for k in range(j + 1, len(rows)) if rows[k]['depth'] <= rows[j]['depth']), len(rows))
                cut, cp = kids[-1], kids[0]
                new = [r for k, r in enumerate(rows) if not cut <= k < end(cut)]
                new += [dict(r, _copy=r['_n'], _n=None) for r in rows[cp:end(cp)]]
                for r in new:
                    if r.get('_n') is None:
                        r.pop('_n', None)
                again = schema.decode('PACK', schema.apply('PACK', fields, {'PRCB': new}, fid_of, text_bytes),
                                      lambda v: '', lambda v: '%08X' % v, tes4.zstr)
                tree2 = next(x for x in again if x['path'] == 'PRCB')['value']
                assert [(r['depth'], r['type'], r.get('proc'), len(r['conds'])) for r in tree2] == \
                    [(r['depth'], r['type'], r.get('proc'), len(r['conds'])) for r in new], (name, hex(rec.formid))
                edited += 1
        finally:
            p.close()
    assert n > 7900 and trees > 240 and edited > 100, (n, trees, edited)
    print('    %d packages, %d with a tree of their own (%d edited and read back)' % (n, trees, edited))


def test_package_round_trip():
    """A package made from the Travel template sent somewhere else (into the Bannered Mare), a condition added and a
    setting changed; a package with a tree of its own given a copied branch: saved into a temporary folder, read back
    as changed, the rest as it was."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}
    trav, mare = by('DB07AstridCiceroSceneStandPackage'), by('WhiterunBanneredMare')
    p = plain(trav)
    assert p['PRCB']['template'] and p['PRCB']['line'].startswith('Sequence › Travel (near '), p['PRCB']['line']
    rows = [{k: (v[0] if isinstance(v, list) else v) for k, v in r.items() if k not in ('words', 'name')} for r in p['ANAM']['value']]
    loc = next(r for r in rows if r['type'] == 'Location')
    loc.update(how=1, form=g.key(mare), radius=0)
    flag = next(r for r in rows if r['type'] == 'Bool')
    flag['value'] = not flag['value']
    cond = {'fn': 72, 'op': 0, 'value': 1.0, 'run': 0, 'p1': 'Skyrim.esm:0A2C8E', 'p2': 0, 'ref': 0, 'p3': -1}
    server.record_edit({'key': g.key(trav), 'set': {'ANAM': rows, 'CTDA': p['CTDA']['value'] + [cond]}})
    assert 'in The Bannered Mare' in plain(trav)['PRCB']['line']
    # (a tree of a composite over procedures: its first procedure copied after it; then, from the tree as read back
    # (as the page does), the last one taken out: each row keeps the branch it came from)
    flat = lambda t: len(t) >= 3 and t[0]['depth'] == 0 and all(r['depth'] == 1 and 'proc' in r for r in t[1:])
    root = next(f for f in sorted(g.forms) if g.forms[f][1].tag == 'PACK' and flat(plain(f)['PRCB']['value']))
    q = plain(root)
    tree = q['PRCB']['value']
    copy = dict(tree[1], _copy=tree[1]['_n'])
    del copy['_n']
    server.record_edit({'key': g.key(root), 'set': {'PRCB': tree[:2] + [copy] + tree[2:]}})
    again = plain(root)['PRCB']['value']
    assert [r.get('proc') for r in again] == [r.get('proc') for r in tree[:2] + [tree[1]] + tree[2:]]
    server.record_edit({'key': g.key(root), 'set': {'PRCB': again[:-1]}})
    want = [(r.get('proc'), r.get('inputs'), len(r['conds'])) for r in tree[:2] + [tree[1]] + tree[2:-1]]
    assert [(r.get('proc'), r.get('inputs'), len(r['conds'])) for r in plain(root)['PRCB']['value']] == want
    espwrite.Writer(g, server.ED, 'Packages.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Packages.esp')])
    server.GD, server.ED = g2, edits.Edits()
    p2, q2 = plain(trav), plain(root)
    loc2 = next(r for r in p2['ANAM']['value'] if r['type'] == 'Location')
    assert loc2['how'] == 1 and loc2['form'][0] == g.key(mare) and loc2['words'] == 'in The Bannered Mare', loc2
    assert next(r for r in p2['ANAM']['value'] if r['type'] == 'Bool')['value'] == flag['value']
    assert len(p2['CTDA']['value']) == len(p['CTDA']['value']) + 1 and p2['CTDA']['value'][-1]['fn'] == 72
    assert p2['PSDT.hour']['value'] == p['PSDT.hour']['value'] and p2['QNAM']['value'] == p['QNAM']['value']
    t2 = q2['PRCB']['value']
    assert [(r.get('proc'), r.get('inputs'), len(r['conds'])) for r in t2] == want and t2[0]['children'] == len(want) - 1
    assert q2['PRCB']['inputs'] == q['PRCB']['inputs'] and q2['ANAM']['value'] == q['ANAM']['value']
    for x in g2.plugins:
        x.close()


def _keys(v):
    """A plain field's value with each [key, name] link as its key alone (as the page sends them back)."""
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v):
        return v[0]
    if isinstance(v, list):
        return [_keys(x) for x in v]
    if isinstance(v, dict):
        return {k: _keys(x) for k, x in v.items()}
    return v


def test_facegen_nif_lays_back():
    """The FaceGen NIF writer on the game's own heads: a sample of FaceGeom files (Skyrim, its DLC, Update) read and
    written back give the same bytes (all 3,159 did when measured, 28 Nov 2026)."""
    import nifwrite
    g = game()
    files = sorted(((a, f) for a in g.archives() for f in a.files if '\\facegeom\\' in f and f.endswith('.nif')),
                   key=lambda af: af[1])
    assert len(files) > 2000, len(files)
    rnd = random.Random(5)
    for a, f in rnd.sample(files, 40) + [(a, f) for a, f in files if f.endswith('skyrim.esm\\000a2c8e.nif')]:
        d = a.read(f)
        assert nifwrite.write(nifwrite.read(d)) == d, f


def test_facegen_written_at_save():
    """FaceGen made at Save, as the CK's Ctrl+F4: Lydia's head made from the record as it stands matches the game's
    baked one (the same shapes, vertices within a few hundredths); turned High Elf and saved into a temp Data folder,
    she gets a head whose shapes are the High Elf woman's parts (her own hair and eyes kept) and a face tint; a new
    character gets its head under the plugin's own folder; a file Skyforge didn't make is never written over; Play
    here's copy keeps what it covers to put back."""
    import json
    import tempfile
    import edits
    import espwrite
    import facegen
    import home
    import nif
    import nifwrite
    import playtest
    import server
    g = game()
    lydia = g.from_key('Skyrim.esm:0A2C8E')
    by = lambda e: next(f for f in g.forms if g.edid(f) == e)
    # her head as the game has it, made again from her record
    src = facegen.Source(g)
    i, rec = g.forms[lydia]
    fields = list(tes4.iter_subrecords(g.plugins[i].data(rec)))
    mesh, tint = facegen.build(src, lydia, fields, lambda v: g.to_global(i, v) if v else 0, 'Skyrim.esm')
    mine = nifwrite.read(mesh)
    baked = nifwrite.read(g.read_file(facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E)))
    shapes = lambda n: {b.f['name']: b for b in n.blocks if b.type == 'BSDynamicTriShape'}
    assert set(shapes(mine)) == set(shapes(baked)), (sorted(shapes(mine)), sorted(shapes(baked)))
    for name, b in shapes(baked).items():
        m = shapes(mine)[name]
        assert max(abs(x - y) for x, y in zip(b.f['dyn'], m.f['dyn'])) < 0.05, name
        assert mine.blocks[m.f['shader']].f['tail'] == baked.blocks[b.f['shader']].f['tail'], name   # (hair colour)
    assert dds.info(tint)['w'] == facegen.TINT_SIZE
    assert nif.mesh_from_nif(mesh)          # (the 3D view's reader takes it too)

    out = tempfile.mkdtemp(prefix='skyforge-test-')
    old_home, old_backups = home.HOME, home.BACKUPS
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    try:
        server.GD, server.ED = g, edits.Edits()
        high_elf = by('HighElfRace')
        server.record_edit({'key': g.key(lydia), 'set': {'RNAM': g.key(high_elf)}})
        k = server.record_new({'from': g.key(lydia)})['key']                # (a new character: a copy of her)
        server.record_edit({'key': k, 'set': {'EDID': 'SkyforgeFaceTest'}})
        res = espwrite.Writer(g, server.ED, 'Faces.esp', out).write()
        assert res['facegen'] == 2, res
        geom = os.path.join(out, facegen.FACEGEOM % ('Skyrim.esm', 0x0A2C8E))
        tint_path = os.path.join(out, facegen.FACETINT % ('Skyrim.esm', 0x0A2C8E))
        assert os.path.isfile(geom) and dds.info(open(tint_path, 'rb').read())['w'] == facegen.TINT_SIZE
        head = nifwrite.read(open(geom, 'rb').read())
        names = [b.f['name'] for b in head.blocks if b.type == 'BSDynamicTriShape']
        # what her head should hold: the High Elf woman's default parts, those of a type she has her own of replaced,
        # each with its extra parts
        parts, _face, _masks = facegen._race_head(src, high_elf, True)
        npc_parts = [g.to_global(i, struct.unpack('<I', b)[0]) for t, b in fields if t == 'PNAM']
        types = lambda f: struct.unpack('<I', dict(src.get(f)[1])['PNAM'])[0]
        chosen = [p for p in parts if types(p) not in {types(q) for q in npc_parts}] + npc_parts
        want = set()
        while chosen:
            p = chosen.pop()
            _t, ps, pfn = src.get(p)
            if dict(ps).get('MODL'):
                want.add(g.edid(p))
            chosen += [pfn(struct.unpack('<I', b)[0]) for t, b in ps if t == 'HNAM']
        assert set(names) == want and 'HairLineFemaleNord02' in want, (names, want)
        assert 'FemaleHeadHighElf' in names and 'FemaleHeadNord' not in names, names
        face = next(b for b in head.blocks if b.type == 'BSDynamicTriShape' and b.f['name'] == 'FemaleHeadHighElf')
        texset = head.blocks[head.blocks[face.f['shader']].f['texset']].f['textures']
        assert texset[6].lower().endswith('facetint\\skyrim.esm\\000a2c8e.dds'), texset
        # the new character: under the plugin's own folder, by its new form ID
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Faces.esp')])
        new = next(f for f in g2.forms if g2.edid(f) == 'SkyforgeFaceTest')
        assert os.path.isfile(os.path.join(out, facegen.FACEGEOM % ('Faces.esp', new & 0xFFFFFF)))
        for p in g2.plugins:
            p.close()
        made_list = os.path.join(out, 'cache', 'facegen-made.json')
        made = set(json.load(open(made_list)))
        assert geom.lower() in made
        # saved again: its own files are written over, the old ones backed up first
        res = espwrite.Writer(g, server.ED, 'Faces2.esp', out).write()
        assert res['facegen'] == 2 and os.path.isdir(os.path.join(out, 'backups', 'facegen')), res
        made = set(json.load(open(made_list)))
        # Play here: what it writes over is kept to put back; its own forms' folders go with it
        del playtest.FACEGEN_MADE[:]
        playtest.play_plugin(g, out, unsaved=server.ED)
        gone = []
        put = playtest.facegen_made(out, gone)
        assert any(p.lower() == geom.lower() and os.path.isfile(old) for p, old in put), put
        assert any(x.endswith(os.path.join('FaceGeom', playtest.PLAY_PLUGIN)) for x in gone), gone
        # someone else's file where her tint goes: neither of her files is written, the plugin is saved all the same
        with open(tint_path, 'wb') as f:
            f.write(b'not ours')
        json.dump(sorted(made - {tint_path.lower()}), open(made_list, 'w'))
        before = open(geom, 'rb').read()
        res = espwrite.Writer(g, server.ED, 'Faces3.esp', out).write()
        assert res['facegen'] == 1 and any('didn\'t make' in x for x in res['warnings']), res
        assert open(tint_path, 'rb').read() == b'not ours' and open(geom, 'rb').read() == before
    finally:
        home.HOME, home.BACKUPS = old_home, old_backups
        server.ED = edits.Edits()


def _lod_srv(g, ed, folder):
    import threading
    import types
    return types.SimpleNamespace(GD=g, ED=ed, ACTIVE='LodTest.esp', NEW_NAME=None, LOADOUT=None, _lock=threading.RLock(),
                                 plugin_path=lambda name: os.path.join(folder, name))


def test_lod_btr_lay_back():
    """The game's terrain LOD meshes (those made of BSTriShapes) rebuild byte for byte from what they hold."""
    import lodgen
    g = game()
    arc = next(a for a in g.archives() if 'meshes\\terrain\\tamriel\\tamriel.4.0.0.btr' in a.files)
    names = [f for f in arc.files if f.startswith('meshes\\terrain\\') and f.endswith('.btr')]
    same = tried = 0
    for f in names[::25] + [f for f in names if 'japhetsfollyworld' in f]:
        d = bytes(arc.read(f))
        n = nif.Nif(d)
        if set(n.types) - {'BSMultiBoundNode', 'BSTriShape', 'BSLightingShaderProperty', 'BSShaderTextureSet',
                           'BSMultiBound', 'BSMultiBoundAABB'}:
            continue
        shapes = [i for i, t in enumerate(n.types) if t == 'BSTriShape']

        def grab(i):
            o = n.offsets[i]
            st = (struct.unpack_from('<Q', d, o + 100)[0] & 15) * 4
            cnt = struct.unpack_from('<H', d, o + 110)[0]
            return n.block(i), [struct.unpack_from('<I', d, o + 116 + k * st + 12)[0] for k in range(cnt)]
        lb, lbt = grab(shapes[0])
        water, wbt = None, None
        if len(shapes) > 1:
            wb, wbt = grab(shapes[1])
            water = (list(wb['verts']), list(wb['tris']))
        lv = int(f.rsplit('\\', 1)[1].split('.')[1])
        out = lodgen.btr(lv, (list(lb['verts']), list(lb['uv']), list(lb['tris'])), water,
                         [t for t in n.block(3)['textures'] if t], {'land': lbt, 'water': wbt}, n.strings[1])
        tried += 1
        same += out == d
    assert tried > 100 and same >= tried - 2, '%d of %d the same' % (same, tried)


def test_lod_own_world():
    """World > Generate LOD for a 4 x 4 world of the plugin's own with a raised cell: every tile at level 4, the
    lodsettings, read back; a file Skyforge didn't make stops it; its own earlier files are backed up."""
    import tempfile
    import edits
    import home
    import lodgen
    import lodserve
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    data = os.path.join(out, 'Data')
    os.makedirs(data)
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    ed = edits.Edits()
    wk = ed.new_place_key()
    ed.apply('World', {wk: {'kind': 'world', 'edid': 'SkyforgeLodLand', 'name': 'Lod Land', 'size': 4, 'height': 512.0,
                            'water': 0.0, 'like': g.key(tam), 'ltex': None}})
    hill = [512.0 + (900.0 if (r - 16) ** 2 + (c - 16) ** 2 < 100 else 0.0) for r in range(33) for c in range(33)]
    ed.apply('Hill', {'#%s|0,0' % wk: {'h': hill, 'c': None, 'q': [{'base': None, 'bkey': None, 'layers': []} for _ in range(4)]}})
    srv = _lod_srv(g, ed, data)
    s = lodserve.run(srv, {'world': wk, 'check': True})
    assert s['cells'] == 16 and s['levels'] == [4] and s['tiles'] == 1, s
    got = lodserve.run(srv, {'world': wk})
    assert got['tiles'] == 1 and got['written'] == 4 and not got['backup'], got
    st = lodgen.read_settings(open(os.path.join(data, 'lodsettings', 'skyforgelodland.lod'), 'rb').read())
    assert st == {'sw': (-2, -2), 'stride': 4, 'levels': [4]}, st
    p = os.path.join(data, 'meshes', 'terrain', 'skyforgelodland', 'skyforgelodland.4.-2.-2.btr')
    n = nif.Nif(open(p, 'rb').read())
    b = n.block(1)
    assert b['s'] == 4.0 and n.block(3)['textures'][0] == 'Data\\Textures\\Terrain\\SkyforgeLodLand\\SkyforgeLodLand.4.-2.-2.DDS'
    # the hill in cell 0, 0 (the tile's north-east quarter), flat 512 elsewhere; the water at 0 lies under all of it,
    # so no distant water (as the game's tiles: only cells with ground under their water get it)
    top = max(b['verts'][2::3]) * 4
    assert abs(top - 1412.0) < 1 and n.strings == ['chunk', 'land'], (top, n.strings)
    corner = [b['verts'][3 * k + 2] * 4 for k in range(len(b['verts']) // 3) if b['verts'][3 * k] == 0 and b['verts'][3 * k + 1] == 0]
    assert corner[0] == 512.0 and min(corner) == 512.0 - lodgen.SKIRT[4], corner
    for kind in ('', '_n'):
        t = open(os.path.join(data, 'textures', 'terrain', 'skyforgelodland', 'skyforgelodland.4.-2.-2%s.dds' % kind), 'rb').read()
        i = dds.info(t)
        # (an own world with numpy: 512 across, 9 mipmaps (lodgen DETAIL); without, the game's 256 and 8)
        try:
            import numpy  # noqa: F401
            px, mips = 512, 9
        except ImportError:
            px, mips = 256, 8
        assert (i['w'], i['h'], i['mips'], i['format']) == (px, px, mips, 'DXT5' if kind else '32-bit'), i
    # saved, Get ready to share takes them with the plugin
    import espwrite
    import release
    espwrite.Writer(g, ed, 'LodTest.esp', data).write()
    packed = sorted(arc for _p, arc in release.files(data, 'LodTest.esp', []))
    assert packed == sorted(['LodTest.esp', 'lodsettings/skyforgelodland.lod'] + ['%s/terrain/skyforgelodland/skyforgelodland.4.-2.-2%s' % x for x in
                            (('meshes', '.btr'), ('textures', '.dds'), ('textures', '_n.dds'))]), packed
    # again: its own files are written over with no copy (they're made again from the plugin; a big world's copies had
    # filled a drive), old copies are cleared; a file it didn't make refuses the whole job
    import home
    old = os.path.join(home.BACKUPS, 'lod', '20261201-000000')
    os.makedirs(old, exist_ok=True)
    got = lodserve.run(srv, {'world': wk})
    assert not got['backup'] and not os.path.exists(os.path.join(home.BACKUPS, 'lod'))
    assert os.path.exists(os.path.join(data, 'lodsettings', 'skyforgelodland.lod'))
    stranger = os.path.join(data, 'textures', 'terrain', 'skyforgelodland', 'skyforgelodland.4.-2.-2.dds')
    os.remove(stranger)
    open(stranger, 'wb').write(b'not ours')
    made = lodserve._made()
    made.pop(lodserve._norm(stranger))
    lodserve._save_made(made)
    try:
        lodserve.run(srv, {'world': wk})
        raise AssertionError('wrote over a file it didn\'t make')
    except ValueError as e:
        assert 'weren\'t made by Skyforge' in str(e)
    assert open(stranger, 'rb').read() == b'not ours'


def test_lod_changed_game_cell():
    """Raising a Tamriel cell remakes the four tiles over it (levels 4-32); their pictures stay the game's own outside
    that cell (the normal map's blocks there byte for byte) and lodsettings is left to the game."""
    import tempfile
    import edits
    import home
    import lodgen
    import lodserve
    import outside
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    data = os.path.join(out, 'Data')
    os.makedirs(data)
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    cx, cy = 10, 10
    cell = g.grid(tam)[(cx, cy)]
    orig = outside.land_of(g, tam, cx, cy)
    raised = dict(orig, h=[v + 2000.0 for v in orig['h']])
    ed = edits.Edits()
    ed.apply('Raise', {'#' + g.key(cell): raised})
    srv = _lod_srv(g, ed, data)
    s = lodserve.run(srv, {'world': g.key(tam), 'check': True})
    assert s['cells'] == 1 and s['tiles'] == 4 and s['levels'] == [4, 8, 16, 32], s
    got = lodserve.run(srv, {'world': g.key(tam)})
    assert got['tiles'] == 4 and got['written'] == 12, got
    assert not os.path.exists(os.path.join(data, 'lodsettings'))
    tx, ty = lodgen.tile_of(cx, cy, (-96, -96), 4)
    rel = lodgen.tex_path('Tamriel', 4, tx, ty)
    mine = dds.decode(open(os.path.join(data, rel), 'rb').read(), 256)[2]
    theirs = dds.decode(g.read_file(rel), 256)[2]
    assert mine == theirs, 'heights alone left the colours as they were'
    nrel = lodgen.tex_path('Tamriel', 4, tx, ty, True)
    mn, tn = open(os.path.join(data, nrel), 'rb').read(), g.read_file(nrel)
    assert len(mn) == len(tn) and mn != tn
    # (the slope changed in the cell and the ring round it: 3 x 3 cells of the tile's 4 x 4 at most; the rest kept)
    same = sum(mn[o:o + 16] == tn[o:o + 16] for o in range(128, 128 + 4096 * 16, 16))
    assert same >= 4096 * 7 // 16 - 64, same
    b = nif.Nif(open(os.path.join(data, lodgen.mesh_path('Tamriel', 4, tx, ty)), 'rb').read()).block(1)
    i, j = (cx - tx) * 8 + 4, (cy - ty) * 8 + 4            # (a vertex in the middle of the raised cell)
    z = b['verts'][3 * (j * 33 + i) + 2] * 4
    assert abs(z - raised['h'][16 * 33 + 16]) < 1, z


def test_lod_counts_saved_ground():
    """Generate LOD over a game world counts the ground the active file has saved, not only unsaved edits (a coding
    agent's island got 0 cells after Save, 4 Dec 2026). Stand-in: a DLC as the active file, its winning Tamriel LAND."""
    import tempfile
    import edits
    import lodserve
    import outside
    g = game()
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    for name in ('Dragonborn.esm', 'Dawnguard.esm', 'Update.esm'):
        i = next((n for n, p in enumerate(g.names) if p.lower() == name.lower()), None)
        mine = [c for c, e in g.land.items() if e[0] == i and g.ext_cells.get(c) == tam]
        if mine:
            break
    assert mine, 'no DLC wins any Tamriel LAND to stand in for a saved plugin'
    got = lodserve.saved_ground(g, name, tam)
    assert len(got) == len(mine)
    c = mine[0]
    xy = tuple(g.cell_grid(c))
    assert got[xy]['h'] == outside.land_of(g, tam, *xy)['h']
    assert lodserve.saved_ground(g, 'NotLoaded.esp', tam) == {}
    srv = _lod_srv(g, edits.Edits(), tempfile.mkdtemp(prefix='skyforge-test-'))
    srv.ACTIVE = name
    p = lodserve.plan(srv, g.key(tam))
    assert xy in p['cells'] and len(p['cells']) == len(mine), len(p['cells'])


def test_land_data_says_layers():
    """LAND's DATA bits follow what's written (as in all the game's LAND): ground painted on a sea-floor cell that had
    no layers gets 0x4 'has layers' (without it the game draws its default dirt: a coding agent's snowy island came
    out grey-brown, 4 Dec 2026); 0x2 only with vertex colours; a textured game cell written back keeps its DATA."""
    import land
    import outside
    g = game()
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    snow = g.key(next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == 'LSnow01'))
    link = lambda k: g.from_key(k) & 0xFFFFFF

    def data_of(subs):
        return struct.unpack_from('<I', dict(subs)['DATA'])[0]

    def original(x, y):
        i, rec = g.land_at(tam, x, y)
        return list(tes4.iter_subrecords(g.plugins[i].data(rec)))
    sea = original(4, 45)                      # (open sea north of Winterhold: no layers, no vertex colours)
    assert not data_of(sea) & 0x4, '%x' % data_of(sea)
    L = json.loads(json.dumps(outside.land_of(g, tam, 4, 45)))
    for q in L['q']:
        q['bkey'] = snow
    got = data_of(land.encode(L, sea, link))
    assert got & 0x4 and got & 0x1 and not got & 0x2, '%x' % got
    town = original(29, 24)                    # (Winterhold: textured, coloured)
    W = outside.land_of(g, tam, 29, 24)
    assert data_of(land.encode(W, town, link)) == data_of(town)


def test_lod_water_segmented_at_level_4():
    """A level-4 tile's water is a BSSubIndexTriShape with the game's 16 segments (column x 4 + row): Skyforge wrote
    it as a plain BSTriShape and the game crashed when the player came into such a tile (a coding agent's island, 4 Dec
    2026). Over sample level-4 tiles of Tamriel that have water: their own water quads written again give the game's
    segments; Skyforge's water quads at level 4 come column by column; levels 8 up stay plain, as all the game's are.
    (Which cells get a quad differs from the game's: Skyforge gives every cell its world's water, buried or not.)"""
    import glob
    import bsa
    import lodgen
    import nifwrite
    g = game()
    tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
    ground = lodgen.game_ground(g, tam)
    arcs = [bsa.Archive(p) for p in sorted(glob.glob(os.path.join(g.data_dir, 'Skyrim - Meshes*.bsa')))]
    names = sorted(f for a in arcs for f in a.files if f.startswith('meshes\\terrain\\tamriel\\tamriel.4.') and f.endswith('.btr'))
    checked = dry_but_ours = cells = 0
    for f in names[::40]:
        theirs = next(nifwrite.read(bytes(a.read(f))) for a in arcs if f in a.files)
        tw = [b for b in theirs.blocks if b.type == 'BSSubIndexTriShape']
        if not tw:
            continue
        tx, ty = (int(v) for v in f.split('\\')[-1].split('.')[2:4])
        tf = tw[0].f
        stride = len(tf['vdata']) // tf['nverts']
        gv = [c for i in range(tf['nverts']) for c in struct.unpack_from('<3f', tf['vdata'], i * stride)]
        land = ([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0], [0.0] * 6, [0, 1, 2])
        mine = nifwrite.read(lodgen.btr(4, land, (gv, list(tf['tris'])), lodgen.texture_names('Tamriel', 4, tx, ty)))
        mw = [b for b in mine.blocks if b.type == 'BSSubIndexTriShape']
        assert len(mw) == 1, (f, [b.type for b in mine.blocks])
        assert [tuple(s) for s in mw[0].f['segments']] == [tuple(s) for s in tf['segments']], f
        # (Skyforge's own quads for the tile: column by column)
        wv, wt = lodgen.water_mesh(ground, 4, tx, ty)
        cols = [(int(wv[3 * wt[6 * q]] // 1024), int(wv[3 * wt[6 * q] + 1] // 1024)) for q in range(len(wt) // 6)]
        assert cols == sorted(cols), f
        # (which cells: water only over ground that dips under it, as the game's; a cell of the map that the game's
        # tile leaves dry gets none here either, but for a few with water just over their lowest point)
        for k in range(16):
            cx, cy = tx + k // 4, ty + k % 4
            if (cx, cy) in g.grid(tam) and not tf['segments'][k][2] and ground.water(cx, cy) is not None:
                dry_but_ours += 1
            cells += (cx, cy) in g.grid(tam)
        checked += 1
    assert checked >= 10, checked
    assert dry_but_ours <= cells * 0.10, (dry_but_ours, cells)     # (2.4% over 2,380 cells; this sample is small)
    # (tiles with water at several heights: a shape a height, lowest first, each with its own segments)
    multi = 0
    for f in names:
        theirs = nifwrite.read(next(bytes(a.read(f)) for a in arcs if f in a.files))
        tws = [b for b in theirs.blocks if b.type == 'BSSubIndexTriShape']
        if len(tws) < 2:
            continue
        av, at = [], []
        for w in tws:
            st = len(w.f['vdata']) // w.f['nverts']
            base = len(av) // 3
            av += [c for i in range(w.f['nverts']) for c in struct.unpack_from('<3f', w.f['vdata'], i * st)]
            at += [base + i for i in w.f['tris']]
        tx, ty = (int(v) for v in f.split('\\')[-1].split('.')[2:4])
        mine = nifwrite.read(lodgen.btr(4, land, (av, at), lodgen.texture_names('Tamriel', 4, tx, ty)))
        mws = [b for b in mine.blocks if b.type == 'BSSubIndexTriShape']
        assert [b.type for b in mine.blocks] == [b.type for b in theirs.blocks], f
        assert [[tuple(s) for s in b.f['segments']] for b in mws] == [[tuple(s) for s in b.f['segments']] for b in tws], f
        multi += 1
        if multi >= 6:
            break
    assert multi >= 6, multi
    eight =nifwrite.read(lodgen.btr(8, land, ([0.0, 0, 0, 512, 0, 0, 0, 512, 0, 512, 512, 0], [0, 1, 2, 1, 3, 2]), lodgen.texture_names('Tamriel', 8, 0, 0)))
    assert 'BSSubIndexTriShape' not in [b.type for b in eight.blocks]


def test_border_let_player_go():
    """Land past Tamriel's border (BorderRegionSkyrim: "You cannot go that way") opened as Dawnguard opened Castle
    Volkihar's sea: a border region of the plugin's own (a copy of Skyrim's, border flag kept) whose one area covers the
    cells and reaches back over the border, listed by every cell there; one Undo; a second rectangle adds an area to
    the same region. Saved and read back: REGN flag 0x40, the area's points, each cell's XCLR naming it."""
    import tempfile
    import edits
    import espwrite
    import home
    import landserve
    import schema
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    keep = home.BACKUPS, server.GD, server.ED, server.ACTIVE
    home.BACKUPS = os.path.join(out, 'backups')
    server.GD, server.ED, server.ACTIVE = g, edits.Edits(), 'BorderTest.esp'
    try:
        tam = g.key(next(w for w in g.worlds() if g.edid(w) == 'Tamriel'))
        rect = {'world': tam, 'x0': -2, 'y0': 42, 'x1': 9, 'y1': 50}
        before = landserve.border_view(rect)['outside']
        assert len(before) > 50, len(before)
        assert landserve.border_view({'world': tam, 'x0': 0, 'y0': 0, 'x1': 1, 'y1': 1})['outside'] == []
        got = landserve.border_open(rect)
        assert got['done'] and got['edid'] == 'BorderTestBorderRegion' and len(server.ED.undo) == 1, got
        assert landserve.border_view(rect)['outside'] == []
        assert landserve.border_open(rect)['done'] is False
        got2 = landserve.border_open({'world': tam, 'x0': 40, 'y0': 44, 'x1': 42, 'y1': 46})
        assert got2['region'] == got['region'] and len(server.ED.records['%' + got['region']]['_areas']) == 2
        espwrite.Writer(g, server.ED, 'BorderTest.esp', out).write()
        p = tes4.PluginFile(os.path.join(out, 'BorderTest.esp'))
        try:
            regn = [(rec, list(tes4.iter_subrecords(p.data(rec)))) for rec, _g in p.walk() if rec.tag == 'REGN']
            assert len(regn) == 1 and regn[0][0].flags & 0x40, regn
            rid = regn[0][0].formid
            areas = schema.regn_areas(regn[0][1])
            assert len(areas) == 2 and len(areas[0]['points']) == 4
            xs = [pt[0] for pt in areas[0]['points']]
            ys = [pt[1] for pt in areas[0]['points']]
            # (two cells of sea round it; north it stops at Tamriel's NAM9, cell 51)
            assert min(xs) == -4 * 4096 and max(xs) == 12 * 4096 and max(ys) == 51 * 4096 and min(ys) < 40 * 4096, areas[0]
            listing = 0
            for rec, _g in p.walk():
                if rec.tag == 'CELL':
                    b = dict(tes4.iter_subrecords(p.data(rec))).get('XCLR', b'')
                    listing += rid in struct.unpack('<%dI' % (len(b) // 4), b)
            assert listing == got['cells_listed'] + got2['cells_listed'], listing
        finally:
            p.close()
    finally:
        home.BACKUPS, server.GD, server.ED, server.ACTIVE = keep


def _keyed():
    """(to_key, to_fid) that turn form IDs into stand-in keys and back, for laying fields back as they were."""
    back = {}

    def to_key(v):
        if not v:
            return None
        k = 'K%08X' % v
        back[k] = v
        return k
    return to_key, lambda k: back[k] if k else 0


def test_cell_props_lay_back():
    """Every CELL record of the game: its properties read and written back (every value, even unchanged) give the
    same bytes; a change of each kind reads back with the rest as it was."""
    import cellprops
    g = game()
    n = changed = 0
    for i, p in enumerate(g.plugins):
        for r, _grp in p.walk():
            if r.tag != 'CELL':
                continue
            fields = list(tes4.iter_subrecords(p.data(r)))
            to_key, to_fid = _keyed()
            d = cellprops.decode(fields, to_key)
            props = {k: v for k, v in d.items() if k != 'interior'}
            assert cellprops.apply(fields, props, to_fid, force=True) == fields, hex(r.formid)
            assert cellprops.apply(fields, props, to_fid) == fields, hex(r.formid)
            n += 1
            if n % 11 == 0:
                c = {'music': to_key(0x1234), 'water': 12.5, 'regions': [to_key(0xAAA)], 'public': not d['public']}
                if d['light']:
                    c.update({'light.fog_far': 1234.5, 'light.ambient': '#102030', 'light.inherit': 5})
                e = cellprops.decode(cellprops.apply(fields, c, to_fid), to_key)
                for k, v in c.items():
                    assert (e['light'][k[6:]] if k.startswith('light.') else e[k]) == v, k
                for k in d:
                    if k not in c and k not in ('flags', 'light'):
                        assert e[k] == d[k], k
                changed += 1
    assert n > 15000 and changed, n


def test_rooms_lay_back():
    """Every room marker, portal and occlusion plane the game places: read and laid back (size, links, rooms a portal
    joins, a room's lighting template and image space, the plane's XOCP) gives the same bytes."""
    import rooms
    g = game()
    kinds = {}
    for i, p in enumerate(g.plugins):
        for r, _grp in p.walk():
            if r.tag != 'REFR':
                continue
            fields = list(tes4.iter_subrecords(p.data(r)))
            f = dict(fields)
            if 'NAME' not in f:
                continue
            base = g.to_global(i, struct.unpack('<I', f['NAME'])[0])
            kind = rooms.kind_of_base(g.edid(base)) if base in g.forms else None
            if not kind:
                continue
            to_key, to_fid = _keyed()
            d = rooms.decode(fields, to_key, kind)
            e = {'p': list(struct.unpack('<6f', f['DATA'])), 'prim': {'b': d['b']}}
            if kind == 'room':
                e.update(rooms=d['rooms'], rlight=d['rlight'], rims=d['rims'])
            if kind == 'portal' and d['pod'] is not None:
                e['pod'] = d['pod']
            assert rooms.apply(fields, e, to_fid, kind) == fields, hex(r.formid)
            kinds[kind] = kinds.get(kind, 0) + 1
    assert kinds.get('room', 0) > 3000 and kinds.get('portal', 0) > 2000 and kinds.get('plane', 0) > 900, kinds


def test_cell_props_and_rooms_round_trip():
    """The Cell properties card's changes (lighting, water, music, regions, flags, owner…) on a game interior and on
    a new one, a room resized and linked, a portal re-joined, a new room placed: saved into a temporary folder, read
    back on top of the game."""
    import tempfile
    import cellprops
    import edits
    import espwrite
    import home
    import rooms
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    breeze = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    kind = lambda c: g.forms[c][1].tag
    music = next(f for f in g.forms if kind(f) == 'MUSC' and (f >> 24) == 0)
    regn = [f for f in g.forms if kind(f) == 'REGN' and (f >> 24) == 0][:2]
    fact = next(f for f in g.forms if kind(f) == 'FACT' and g.edid(f) == 'WhiterunBanneredMareFaction')
    lgtm = next(f for f in g.forms if kind(f) == 'LGTM' and (f >> 24) == 0)
    ed = edits.Edits()
    mk, pk = g.key(mare), ed.new_place_key()
    ed.apply('Place', {pk: {'kind': 'interior', 'edid': 'SkyforgeCellTest', 'name': 'Cell Test', 'like': g.key(breeze)}})
    before = cellprops.current(g, ed, mk)
    cellprops.set_props(g, ed, {'id': mk, 'name': 'The Mare', 'props': {
        'music': g.key(music), 'water': 64.0, 'has_water': True, 'public': not before['public'],
        'regions': [g.key(x) for x in regn], 'owner': g.key(fact), 'rank': 2, 'imagespace': None,
        'light.ambient': '#203040', 'light.fog_far': 4321.0, 'light.inherit': 0x9f, 'template': g.key(lgtm)}},
        lambda e, k: None)
    assert len(ed.undo) == 2
    cellprops.set_props(g, ed, {'id': mk, 'props': {'music': g.key(music)}, 'name': 'The Mare'}, lambda e, k: None)
    assert len(ed.undo) == 2                # (nothing new: no Undo step)
    cellprops.set_props(g, ed, {'id': pk, 'props': {'light.directional': '#ff8000', 'no_travel': True}}, lambda e, k: None)
    assert cellprops.current(g, ed, mk)['music'] == g.key(music)
    ed.do_undo()
    assert 'props' not in ed.places[pk]
    ed.do_redo()
    # rooms: Bleak Falls Barrow's (an interior with rooms, portals and links)
    cell = next(c for c in g.interiors if any(rooms.kind_of_base(g.edid(r['base'])) == 'room' for r in g.refs(c)
                                               if r['base'] in g.forms) and
                any(rooms.kind_of_base(g.edid(r['base'])) == 'portal' for r in g.refs(c) if r['base'] in g.forms))
    refs = [r for r in g.refs(cell) if r['base'] in g.forms]
    rms = [r for r in refs if rooms.kind_of_base(g.edid(r['base'])) == 'room']
    portal = next(r for r in refs if rooms.kind_of_base(g.edid(r['base'])) == 'portal')
    st = lambda r: {'p': list(r['pos']) + list(r['rot']), 's': r['scale'], 'removed': False}
    kind_of = lambda k: rooms.kind_of_base(g.edid(next(r['base'] for r in refs if g.key(r['ref']) == k))) \
        if not k.startswith('+') else 'room'
    a, b = g.key(rms[0]['ref']), g.key(rms[1]['ref'])
    rooms.room_set(g, ed, {'changes': [{'key': a, 'b': [300.0, 200.0, 100.0], 'rooms': [b], 'rlight': g.key(lgtm)},
                                       {'key': g.key(portal['ref']), 'pod': [b, a]}]},
                   lambda k: st(next(r for r in refs if g.key(r['ref']) == k)), kind_of)
    room_base = next(f for f in g.forms if kind(f) == 'STAT' and g.edid(f) == 'RoomMarker')
    nk = ed.new_key()
    ed.apply('Place', {nk: {'base': g.key(room_base), 'cell': g.key(cell), 'p': [1, 2, 3, 0, 0, 0], 's': 1.0}})
    espwrite.Writer(g, ed, 'CellProps.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'CellProps.esp')])
    me = len(g2.plugins) - 1
    assert g2.forms[mare][0] == me and g2.name(mare) == 'The Mare' and g2.edid(mare) == 'WhiterunBanneredMare'
    p2 = cellprops.current(g2, edits.Edits(), mk)
    assert p2['music'] == g.key(music) and p2['water'] == 64.0 and p2['has_water'] and p2['public'] != before['public']
    assert p2['regions'] == [g.key(x) for x in regn] and p2['owner'] == g.key(fact) and p2['rank'] == 2
    assert p2['imagespace'] is None and p2['template'] == g.key(lgtm)
    assert p2['light']['ambient'] == '#203040' and p2['light']['fog_far'] == 4321.0 and p2['light']['inherit'] == 0x9f
    for k in ('directional', 'fog_near', 'clip', 'fade_end'):
        assert p2['light'][k] == before['light'][k], k
    for k in ('acoustic', 'location', 'zone', 'interior', 'show_sky'):
        assert p2[k] == before[k], k
    new = next(c for c in g2.interiors if g2.edid(c) == 'SkyforgeCellTest')
    p3 = cellprops.current(g2, edits.Edits(), g2.key(new))
    assert p3['light']['directional'] == '#ff8000' and p3['no_travel'] and p3['interior']
    ra = rooms.state_of(g2, edits.Edits(), a, 'room')
    assert ra['b'] == [300.0, 200.0, 100.0] and ra['rooms'] == [b] and ra['rlight'] == g.key(lgtm)
    i, r = g2.forms[g2.from_key(a)]
    f = g2.plugins[i].fields(r)
    assert f['XMBO'] == f['XPRM'][:12] and f['XRMR'][0] == 1 and f['XRMR'][1] & 0x80
    assert rooms.state_of(g2, edits.Edits(), g.key(portal['ref']), 'portal')['pod'] == [b, a]
    placed = [x for x in g2.refs(cell) if g2.forms[x['ref']][0] == me and x['ref'] >> 24 == me]
    assert len(placed) == 1
    i, r = g2.forms[placed[0]['ref']]
    assert struct.unpack('<3f3ffI', g2.plugins[i].fields(r)['XPRM'])[7] == 1      # (a box, as the game's rooms)
    for p in g2.plugins:
        p.close()


def _usage_ready(g):
    """usage.py's index for this GameData, built (once a run)."""
    import usage
    idx = usage.current(g)
    if idx is None:
        idx = usage.Index(g)
        idx.build()
        usage._current['index'] = idx
    while not idx.done:
        time.sleep(0.2)
    assert not idx.error, idx.error
    return idx


def test_use_info():
    """Use info finds IronSword's known users: leveled lists, its recipe and temper, a container, placed copies (each
    with the cell to open), and a reference's own users (a door's link from the other side); the unsaved edits count:
    a leveled list given the sword appears, and one that loses it doesn't."""
    import edits
    import server
    import useinfo
    g = game()
    server.GD, server.ED = g, edits.Edits()
    idx = _usage_ready(g)
    assert idx.seconds < 60 and idx.bytes < 200 * 1048576, (idx.seconds, idx.bytes)
    by = {}
    for f in g.forms:
        by.setdefault(g.edid(f), f)
    sword = g.key(by['IronSword'])
    got = useinfo.usage_info(server, sword)
    assert got['status']['state'] == 'ready'
    rows = {u['edid']: u for u in got['users'] if not u.get('placed')}
    assert rows['RecipeWeaponIronSword']['type'] == 'COBJ' and 'made item' in rows['RecipeWeaponIronSword']['how']
    assert 'TemperWeaponIronSword' in rows
    assert rows['LItemWeaponSwordTown']['type'] == 'LVLI' and 'leveled list' in rows['LItemWeaponSwordTown']['how']
    assert any(u['type'] == 'CONT' for u in got['users'])
    placed = [u for u in got['users'] if u.get('placed')]
    assert len(placed) > 50 and all(u['cell'] and u['type'] == 'REFR' for u in placed[:20])
    # a reference's users: the Bannered Mare's front door is the other side's link
    mare = next(c for c in g.interiors if g.edid(c) == 'WhiterunBanneredMare')
    door = next(r for r in g.refs(mare) if r['leads'])
    users = useinfo.usage_info(server, g.key(door['ref']))['users']
    assert any('door link' in u['how'] and u.get('placed') for u in users), users[:3]
    # the unsaved edits: a list losing the sword, another gaining it
    town = g.key(by['LItemWeaponSwordTown'])
    plain = {p['path']: p for p in server.record_plain(by['LItemWeaponSwordTown'])}
    keep = [dict(r, item=r['item'][0]) for r in plain['LVLO']['value'] if r['item'][0] != sword]
    server.record_edit({'key': town, 'set': {'LVLO': keep}})
    other = next(f for e, f in sorted(by.items()) if e.startswith('LItemWeaponDagger') and g.forms[f][1].tag == 'LVLI'
                 and sword not in str(server.record_plain(f)))
    rows = {p['path']: p for p in server.record_plain(other)}
    server.record_edit({'key': g.key(other), 'set': {'LVLO': [dict(r, item=r['item'][0]) for r in rows['LVLO']['value']] +
                                                     [{'level': 1, 'item': sword, 'count': 1}]}})
    keys = {u['key']: u for u in useinfo.usage_info(server, sword)['users']}
    assert town not in keys and keys[g.key(other)]['edit'] == 'changed'


def test_search_and_replace_saved():
    """Replace IronSword with SteelSword everywhere (placed copies' bases as overrides, leveled lists, recipes,
    containers): previewed, applied as one Undo, saved into a temporary folder and read back changed; a text replace
    over names gives overrides too. Undo puts it all back."""
    import struct
    import tempfile
    import edits
    import espwrite
    import home
    import server
    import usage
    import useinfo
    g = game()
    server.GD, server.ED = g, edits.Edits()
    _usage_ready(g)
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    by = {}
    for f in g.forms:
        by.setdefault(g.edid(f), f)
    sword, steel = g.key(by['IronSword']), g.key(by['SteelSword'])
    body = {'old': sword, 'new': steel, 'refs': 'all', 'records': True}
    pv = useinfo.replace_preview(server, body)
    refs = [r for r in pv['rows'] if r['kind'] == 'ref' and r['ok']]
    recs = {r['label']: r for r in pv['rows'] if r['kind'] == 'record'}
    assert len(refs) > 50 and recs['LItemWeaponSwordTown']['ok'] and recs['RecipeWeaponIronSword']['ok']
    # (a weapon's Template (CNAM): since 2 Dec 2026 a field the Record panel edits, so Search and replace changes it too)
    assert recs['EnchIronSwordFire01']['ok']
    skip = refs[0]['id']
    got = useinfo.replace_apply(server, dict(body, only=[r['id'] for r in pv['rows'] if r['ok'] and r['id'] != skip]))
    assert server.ED.undo[-1][0].startswith('Replace IronSword with SteelSword') and len(server.ED.undo) == 1
    assert got['changed'] == sum(1 for r in pv['rows'] if r['ok']) - 1
    # drawn as the new base before Save
    k = refs[1]['key']
    t = next(t for t in server.cell(refs[1]['cell'])['things'] if t['key'] == k)
    assert t['bkey'] == steel
    # names: "Iron Dagger" -> "Rusty Dagger", as an override
    tb = {'find': 'Iron Dagger', 'replace': 'Rusty Dagger', 'case': True, 'fields': ['FULL']}
    tp = useinfo.text_preview(server, tb)
    dagger = g.key(by['IronDagger'])
    assert any(r['key'] == dagger and r['after'] == 'Rusty Dagger' for r in tp['rows'])
    useinfo.text_apply(server, dict(tb, only=['%s|FULL' % dagger]))
    espwrite.Writer(g, server.ED, 'Replace.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Replace.esp')])
    me = len(g2.plugins) - 1
    i, r = g2.forms[g2.from_key(k)]
    assert i == me and g2.to_global(i, struct.unpack('<I', g2.plugins[i].fields(r)['NAME'])[0]) == g2.from_key(steel)
    i, r = g2.forms[g2.from_key(skip[4:])]
    assert i != me                                          # (the unticked one stays the game's)
    for e in ('LItemWeaponSwordTown', 'RecipeWeaponIronSword'):
        f = next(x for x in g2.forms if g2.edid(x) == e)
        i, r = g2.forms[f]
        ids = set()
        usage.naming(r.tag, tes4.iter_subrecords(g2.plugins[i].data(r)), lambda v: ids.add(g2.to_global(i, v)))
        assert i == me and g2.from_key(steel) in ids and g2.from_key(sword) not in ids, e
    assert g2.name(g2.from_key(dagger)) == 'Rusty Dagger'
    for p in g2.plugins:
        p.close()
    server.ED.do_undo()
    server.ED.do_undo()
    assert not server.ED


SOUND_TYPES = ('SNDR', 'MUST', 'SOPM', 'SNCT')


def test_sound_records_lay_back():
    """Every sound descriptor, music track, output model and sound category of the game's own plugins lays back byte
    for byte (its shown values laid over it give the same fields) and copies."""
    import fidmap
    import schema
    data = game().data_dir
    seen = {}

    def back(x):
        return [k for k, _n in x['value']] if x['kind'] == 'fids' else x['value']
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in SOUND_TYPES or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid), [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                for t, b in fields:
                    fidmap.field(rec.tag, t, b, lambda v: v, None)
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert all(seen.get(t) for t in SOUND_TYPES), seen
    print('    %s' % ', '.join('%d %s' % (seen[t], t) for t in SOUND_TYPES))


def _tone_wav(secs=0.5, rate=44100, ch=1):
    import math
    n = int(rate * secs)
    frames = b''.join(struct.pack('<h', int(6000 * math.sin(i * 523.25 * 2 * math.pi / rate))) * ch for i in range(n))
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + len(frames), b'WAVE', b'fmt ', 16, 1, ch, rate, rate * ch * 2,
                       ch * 2, 16, b'data', len(frames)) + frames


def test_sound_import():
    """A sound (with its marker) and a music track brought in from .wav files (one Undo each), heard before Save, saved
    into a temporary folder: the records read back naming their files, the files are in the plugin's own folders
    (.xwm when the Creation Kit's xwmaencode is there), and Get ready to share packs them into the plugin's archive,
    uncompressed. A file Skyforge didn't make is never written over; a file that's no sound is refused."""
    import base64
    import tempfile
    import zipfile
    import edits
    import espwrite
    import home
    import release
    import server
    import sound
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'SoundTest.esp'
    tool = sound.encoder(os.path.dirname(g.data_dir))
    wav = _tone_wav()
    got = server.sound_import({'kind': 'sound', 'name': 'My Bell.wav', 'data': base64.b64encode(wav).decode(),
                               'loop': True, 'marker': True})
    assert len(got['keys']) == 2 and server.ED.undo[-1][0] == 'New sound from My Bell.wav', got
    assert got['xwm'] == bool(tool) and got['file'] == 'Sound\\FX\\SoundTest\\My_Bell.' + ('xwm' if tool else 'wav')
    assert server.sound_hear(got['key']) == wav and server.sound_hear(got['keys'][1]) == wav   # (the marker plays its sound)
    music = server.sound_import({'kind': 'music', 'name': 'Theme.wav', 'data': base64.b64encode(_tone_wav(1.0, ch=2)).decode()})
    assert music['file'].startswith('Music\\SoundTest\\Theme.')
    try:
        server.sound_import({'kind': 'sound', 'name': 'x.wav', 'data': base64.b64encode(b'not a sound at all' * 4).decode()})
        raise AssertionError('a file that is no sound was taken')
    except sound.SoundError:
        pass
    plain = {p['path']: p['value'] for p in server.record_plain(got['key'])}
    assert plain['ANAM'] == 'Data\\' + got['file'] and plain['LNAM.looping'] == 8, plain
    w = espwrite.Writer(g, server.ED, 'SoundTest.esp', out)
    res = w.write()
    assert res['sounds'] == 2, res
    for rel, kind in ((got['file'], 'sound'), (music['file'], 'music')):
        b = open(os.path.join(out, *rel.split('\\')), 'rb').read()
        assert b[8:12] == (b'XWMA' if tool else b'WAVE'), (rel, b[:12])
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'SoundTest.esp')])
    try:
        mine = len(g2.plugins) - 1
        by = {}
        for f, (i, rec) in g2.forms.items():
            if i == mine:
                by[rec.tag] = (f, g2.fields(f))
        sndr, soun, must = by['SNDR'], by['SOUN'], by['MUST']
        assert tes4.zstr(sndr[1]['ANAM']) == 'Data\\' + got['file'] and sndr[1]['LNAM'][1] == 8
        assert struct.unpack('<I', soun[1]['SDSC'])[0] & 0xFFFFFF == sndr[0] & 0xFFFFFF
        assert tes4.zstr(must[1]['ANAM']) == 'Data\\' + music['file']
        assert tes4.zstr(sndr[1]['EDID']) == 'My_Bell' and tes4.zstr(soun[1]['EDID']) == 'My_BellMarker'
        # (save again with nothing new, as the next session would: the sound files stay exactly as they were; the
        # save-twice sweep, 5 Dec 2026)
        before = {rel: open(os.path.join(out, *rel.split('\\')), 'rb').read() for rel in (got['file'], music['file'])}
        w2 = espwrite.Writer(g2, edits.Edits(), 'SoundTest.esp', out)
        w2.build()
        g2.plugins[mine].close()
        w2.finish()
        for rel, b in before.items():
            assert open(os.path.join(out, *rel.split('\\')), 'rb').read() == b, rel + ' changed on the second Save'
    finally:
        for x in g2.plugins:
            if not x.mm.closed:
                x.close()
    # Get ready to share: both files in the plugin's archive, stored as they are (the game plays no compressed sound)
    rel_dir = os.path.join(out, 'rel')
    packed = release.pack(out, 'SoundTest.esp', out_dir=rel_dir)
    assert not packed['missing_sounds'], packed
    want = {got['file'].replace('\\', '/').lower(), music['file'].replace('\\', '/').lower()}
    assert want <= {a.lower() for a in packed['archived']}, packed['archived']
    z = zipfile.ZipFile(packed['zip'])
    bsa_path = os.path.join(out, 'SoundTest.bsa')
    open(bsa_path, 'wb').write(z.read('SoundTest.bsa'))
    z.close()
    a = bsa.Archive(bsa_path)
    try:
        for name in want:
            n = name.replace('/', '\\')
            assert n in a.files and not a.files[n][2], (n, a.files.get(n))
            assert a.read(n) == open(os.path.join(out, *name.split('/')), 'rb').read()
    finally:
        a.close()
    # a file that's there but isn't Skyforge's is left alone
    foreign = os.path.join(out, 'Sound', 'FX', 'SoundTest', 'Theirs.wav')
    open(foreign, 'wb').write(b'theirs')
    warn = []
    assert sound.write_files(out, [{'src': os.path.join(out, *got['file'].split('\\')), 'file': 'Sound\\FX\\SoundTest\\Theirs.wav'}], warn) == 0
    assert open(foreign, 'rb').read() == b'theirs' and warn
    assert sound.free_name(out, 'sound', 'SoundTest.esp', 'Theirs', 'wav') == 'Sound\\FX\\SoundTest\\Theirs_2.wav'
    if not tool:
        print('    (no xwmaencode here: .xwm not checked)')
from test_prefabs import *     # noqa: E402,F401,F403  (prefabs, static collections, merged meshes)


def test_scenes_lay_back():
    """Every scene of the game's own plugins lays back byte for byte (phases, actors, actions and its own conditions
    laid over it give the same fields) and copies; a scene edited (a phase, an actor, a line, a package and a timer
    added, an action taken out, conditions on a phase) reads back as edited, the rest as it was; a scene with scripts
    has its first phase taken out: its phase fragments follow (renumbered; the taken-out phase's go)."""
    import fidmap
    import schema
    import vmad
    data = game().data_dir
    fid_of = lambda k: int(k, 16) if k else 0
    text_bytes = lambda t: t.encode('cp1252') + b'\0'
    n = edited = refused = 0
    shapes = set()
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag != 'SCEN' or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                shown = schema.decode('SCEN', fields, lambda v: '', lambda v: '%08X' % v, tes4.zstr)
                by = {x['path']: x for x in shown}
                sc = by['HNAM']['value']
                got = schema.apply('SCEN', fields, {x['path']: x['value'] for x in shown}, fid_of, text_bytes)
                assert got == fields, (name, hex(rec.formid))
                for t, b in fields:
                    fidmap.field('SCEN', t, b, lambda v: v, None)
                n += 1
                acts = sc['actions']
                kinds = {a['type'] for a in acts}
                if sc['fragments']:
                    if refused < 200 and len(sc['phases']) > 1:
                        # (the first phase taken out, one added at the end: phase fragments follow by number)
                        vm = lambda fs: vmad.decode(next(b for t, b in fs if t == 'VMAD'), lambda v: v, lambda v: '', 'SCEN')
                        d0 = vm(fields)
                        out = schema.apply('SCEN', fields, {'HNAM': dict(sc, phases=sc['phases'][1:] + [{'name': 'x', 'start': [], 'done': []}])},
                                           fid_of, text_bytes)
                        d1 = vm(out)
                        if d0.get('scene'):
                            want = [(f['phase'] - 1, f['flags'], f['function']) for f in d0['scene']['phases'] if f['phase'] != 0]
                            assert [(f['phase'], f['flags'], f['function']) for f in d1['scene']['phases']] == want, (name, hex(rec.formid))
                            assert {k: v for k, v in d1['scene'].items() if k != 'phases'} == {k: v for k, v in d0['scene'].items() if k != 'phases'}
                        refused += 1
                    continue
                if edited >= 300 or not acts or not sc['actors']:
                    continue
                # (an edit: a phase added, a line, a package and a timer added at the end, the first action taken
                # out, a condition copied onto the first phase, an actor added)
                a0 = sc['actors'][0]['alias']
                np = len(sc['phases'])
                new = dict(sc)
                cond = sc['conds'][:1] or [c for ph in sc['phases'] for c in ph['start'] + ph['done']][:1]
                new['phases'] = [dict(sc['phases'][0], start=sc['phases'][0]['start'] + [dict(c, _n=None) for c in cond])] + \
                    sc['phases'][1:] + [{'name': 'Added', 'start': [], 'done': []}]
                new['actors'] = sc['actors'] + [{'alias': 99}]
                top = max(a['index'] for a in acts)
                new['actions'] = acts[1:] + [
                    {'type': 0, 'name': '', 'actor': a0, 'index': top + 1, 'start': np, 'end': np, 'topic': ['00013EB3', ''],
                     'emotion': 5, 'strength': 50},
                    {'type': 1, 'name': '', 'actor': a0, 'index': top + 2, 'start': np, 'end': np, 'packages': [['000E8D6F', '']]},
                    {'type': 2, 'name': 'Wait', 'actor': -1, 'index': top + 3, 'start': np, 'end': np, 'seconds': 2.5}]
                out = schema.apply('SCEN', fields, {'HNAM': new}, fid_of, text_bytes)
                back = next(x for x in schema.decode('SCEN', out, lambda v: '', lambda v: '%08X' % v, tes4.zstr)
                            if x['path'] == 'HNAM')['value']
                strip = lambda rows: [{k: v for k, v in r.items() if k != '_n'} for r in rows]
                assert len(back['phases']) == np + 1 and back['phases'][-1]['name'] == 'Added'
                assert len(back['phases'][0]['start']) == len(sc['phases'][0]['start']) + len(cond)
                assert strip(back['phases'][1:np]) == strip(sc['phases'][1:np])
                assert [a['alias'] for a in back['actors']] == [a['alias'] for a in sc['actors']] + [99]
                assert back['actors'][-1]['behaviour'] == 0x1A and back['actors'][-1]['flags'] == 0
                assert strip(back['actions'][:len(acts) - 1]) == strip(acts[1:]), (name, hex(rec.formid))
                t, pk, tm = back['actions'][-3:]
                assert t['topic'][0] == '00013EB3' and t['emotion'] == 5 and t['strength'] == 50 and t['loop_max'] == 10.0
                assert pk['packages'][0][0] == '000E8D6F' and tm['seconds'] == 2.5 and tm['name'] == 'Wait'
                assert back['conds'] == sc['conds']
                # (the tail: quest, INAM, VNAM untouched)
                tail = lambda fs: [f for f in fs if f[0] in ('PNAM', 'INAM', 'VNAM')][-3:]
                assert tail(out) == tail(fields)
                shapes.add(tuple(sorted(kinds)))
                edited += 1
        finally:
            p.close()
    assert n == 2161 and edited >= 300 and refused >= 200, (n, edited, refused)
    print('    %d scenes lay back; %d edited and read back; %d with scripts had a phase taken out, their fragments '
          'following' % (n, edited, refused))


def test_scene_round_trip():
    """A scene edited through the server as the page does it (from the plain fields read back after each edit): a
    line taken out, then the line now first renamed and given a mood, a phase added with a timer in it, an actor
    added: each row keeps the action it came from; saved into a temporary folder and read back as edited."""
    import tempfile
    import edits
    import espwrite
    import home
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    plain = lambda f: {i['path']: i for i in server.record_plain(f)}['HNAM']
    # (a scene with no scripts, three or more lines, in a quest with named aliases)
    sc = next(f for f in sorted(g.forms) if g.forms[f][1].tag == 'SCEN' and g.forms[f][0] == 0
              and (lambda p: not p['value']['fragments'] and sum(a['type'] == 0 for a in p['value']['actions']) >= 3
                   and p['aliases'] and p['value']['actors'])(plain(f)))
    p = plain(sc)
    v = p['value']
    assert p['quest'] and any(a.get('says') for a in v['actions']), p['quest']
    names = dict((a, n) for a, n in p['aliases'])
    assert all(a['alias'] in names for a in v['actors'])
    acts = v['actions']
    server.record_edit({'key': g.key(sc), 'set': {'HNAM': _keys(dict(v, actions=acts[1:]))}})
    v2 = plain(sc)['value']
    assert [a['_n'] for a in v2['actions']] == [a['_n'] for a in acts[1:]]
    first = dict(v2['actions'][0], name='Hello there', emotion=5, strength=60)
    np = len(v2['phases'])
    top = max(a['index'] for a in acts)
    timer = {'type': 2, 'name': 'Pause', 'actor': -1, 'index': top + 1, 'start': np, 'end': np, 'seconds': 3.0}
    edit = dict(v2, actions=[first] + v2['actions'][1:] + [timer], phases=v2['phases'] + [{'name': 'Last', 'start': [], 'done': []}],
                actors=v2['actors'] + [{'alias': v['actors'][0]['alias']}])
    server.record_edit({'key': g.key(sc), 'set': {'HNAM': _keys(edit)}})
    v3 = plain(sc)['value']
    strip = lambda r: {k: x for k, x in r.items() if k not in ('_n', 'says')}
    assert strip(v3['actions'][0]) == strip(dict(acts[1], name='Hello there', emotion=5, strength=60)), v3['actions'][0]
    assert [strip(a) for a in v3['actions'][1:-1]] == [strip(a) for a in acts[2:]]
    assert v3['actions'][-1]['seconds'] == 3.0 and '_n' not in v3['actions'][-1]
    assert len(v3['phases']) == np + 1 and len(v3['actors']) == len(v['actors']) + 1
    espwrite.Writer(g, server.ED, 'Scenes.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(out, 'Scenes.esp')])
    server.GD, server.ED = g2, edits.Edits()
    try:
        v4 = plain(sc)['value']
        assert [strip(a) for a in v4['actions']] == [strip(a) for a in v3['actions']]
        assert [ph['name'] for ph in v4['phases']] == [ph['name'] for ph in v3['phases']]
        assert [a['alias'] for a in v4['actors']] == [a['alias'] for a in v3['actors']]
        print('    %s: a line out, one renamed with a mood, a phase, a timer and an actor added; saved and read back'
              % g.edid(sc))
    finally:
        for x in g2.plugins:
            x.close()
        server.GD = g


def test_survey_learns_the_interiors():
    """Learn from the game (survey.py) on the first 30 of the game's interiors: places get their kind from their
    location and their kit from their architecture; a tankard and bread rest on tables and shelves more than on the
    floor, a wall candle is against a wall, a shelf holds food and drink, a table has things round it; two shares
    of the work put together count the same as one process; the cache is named by the load order and what's left
    out."""
    import survey
    g = game()
    keep = g.interiors
    try:
        one = survey.run(g, limit=30)
        parts = survey.merge([survey.run(g, part=(0, 2), limit=30), survey.run(g, part=(1, 2), limit=30)])
    finally:
        g.interiors = keep
    edid = lambda k: g.edid(g.from_key(k))
    by = {edid(k): v for k, v in one['placement'].items()}
    kinds = {p['kind'] for p in one['places'].values()}
    assert one['cells'] == 30 and any('Inn' in k for k in kinds) and any('House' in k for k in kinds), kinds
    assert any(p['kit'].startswith('architecture\\') for p in one['places'].values())
    for name in ('BasicTankard01', 'FoodBread01A'):
        p = by[name]
        assert sum(v for k, v in p['on'].items() if k not in ('floor', 'none')) > p['on'].get('floor', 0), (name, p['on'])
    wc = by['CandleHornWall01']
    assert wc['wall'] >= 0.8 * wc['n'], wc
    shelves = {edid(k): v for k, v in one['surfaces'].items()}
    shelf = shelves['CommonShelf01']
    assert any(edid(k).startswith('Food') for k in shelf['items']) and all(len(x) == 5 for x in shelf['at'])
    tables = {edid(k): v for k, v in one['together'].items()}
    assert any(v['near'] for k, v in tables.items() if 'Table' in k)
    # (shares: the same counts)
    assert parts['cells'] == one['cells'] and parts['places'] == one['places']
    for k, p in one['placement'].items():
        q = parts['placement'][k]
        assert (p['n'], p['on'], p['wall'], p['corner'], p['face'], p['kinds']) == \
            (q['n'], q['on'], q['wall'], q['corner'], q['face'], q['kinds']), edid(k)
    assert {k: v['bases'] for k, v in one['contents'].items()} == {k: v['bases'] for k, v in parts['contents'].items()}
    assert {k: {q: e['n'] for q, e in v['near'].items()} for k, v in one['together'].items()} == \
        {k: {q: e['n'] for q, e in v['near'].items()} for k, v in parts['together'].items()}
    assert survey.cache_name(g) != survey.cache_name(g, 'Update.esm')
    # (lights: kept only for things that give light, lit in enough of their places; the shares count them the same)
    assert one['lights'] and all(v['glow'] and v['n'] >= survey.LIT_KEEP * one['placement'][k]['n'] and
                                 all(len(a) == 4 for a in v['at']) for k, v in one['lights'].items())
    assert any(edid(k).startswith(('Candle', 'Torch', 'Fireplace')) for k in one['lights'])
    assert not any(edid(k).startswith(('Basic', 'Food')) for k in one['lights'])
    assert {k: (v['n'], v['near']) for k, v in one['lights'].items()} == \
        {k: (v['n'], v['near']) for k, v in parts['lights'].items()}
    for kind, cn in one['contents'].items():
        q = parts['contents'][kind]
        assert (cn['owned'], cn['rented'], cn['lamps'], cn['things'], cn.get('fill', {}).get('n')) == \
            (q['owned'], q['rented'], q['lamps'], q['things'], q.get('fill', {}).get('n')), kind
    inns = [cn for k, cn in one['contents'].items() if 'Inn' in k]
    assert any(cn['owned'] for cn in inns) and sum(cn['rented']['n'] for cn in inns) >= 1
    print('    30 interiors: %d kinds, %d things placed, %d surfaces, %d things with neighbours, %d lit; shares agree'
          % (len(one['contents']), len(one['placement']), len(one['surfaces']), len(one['together']), len(one['lights'])))


def test_new_dungeon():
    """New dungeon from the game's own sections: the styles learnt (Nordic tomb, Imperial fort, Dwemer ruin among
    them, rooms named by kind); a layout joins sections only where the game had the same two pieces at the same place,
    no section cuts into another, it has an entrance door; made sealed (every joint walked), a fresh walk finds no gap
    the game doesn't have; through the server (a thread, then Make) it is one Undo with the rooms kept on the place,
    Furnish knows the room under a point, and Save writes the cell with everything in it."""
    import json
    import tempfile
    import time
    import dungeon
    import dunlearn
    import dunshell
    import edits
    import espwrite
    import home
    import server
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    folder = os.path.join(home.HOME, 'cache')
    data = dunlearn.cached(g, folder)            # (learnt already on this machine: minutes otherwise)
    if data is None:
        data = dunlearn.learn(g)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, dunlearn.cache_name(g)), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, separators=(',', ':'))
    ids = [k['id'] for k in dungeon.kits(data)]
    for st in ('nordic', 'imperial', 'dwemer'):
        assert st in ids, ids
    st = dungeon._style(data['styles']['nordic'])
    for seed in range(3):
        got = dungeon.plan(data, 'nordic', 'medium', seed)
        assert got['rooms_n'] >= 4 and any(i['entrance'] for i in got['items']), (got['rooms_n'], got['counts'])
        assert all(r['label'] for r in got['rooms'])
        for j in got['joints']:
            a, b = got['placed'][j['a']], got['placed'][j['b']]
            si = next(i for i, s in enumerate(st.sections) if s['id'] == a['from'])
            sj = next(i for i, s in enumerate(st.sections) if s['id'] == b['from'])
            assert (sj, j['bsocket']) in st.fits(si, j['socket']), 'a joint the game has'
        B = dungeon.Build(st, None, {'seconds': 10})
        for i, P in got['placed'].items():
            boxes = B._boxes(next(k for k, s in enumerate(st.sections) if s['id'] == P['from']), P['theta'], P['t'])
            for i2, P2 in got['placed'].items():
                if i2 <= i or any(j['a'] in (i, i2) and j['b'] in (i, i2) for j in got['joints']):
                    continue
                other = B._boxes(next(k for k, s in enumerate(st.sections) if s['id'] == P2['from']), P2['theta'], P2['t'])
                assert not any(dunlearn.touch(x, y, dungeon.OVERLAP) for x in boxes for y in other), 'sections apart'
    shapes = dunshell.Shapes(g)
    got = dungeon.sealed(g, data, 'nordic', os.path.join(out, 'joints.json'), shapes=shapes, size='small', seed=2)
    assert got['sealed'] and got['checked'] > 0
    assert not any(r['new'] for r in dungeon.check_joints(g, data, 'nordic', got, shapes)), 'no new gap'
    # (pairs walked once are remembered: a second layout walks only pairs the first didn't meet. It needn't be the
    # same layout: the first one's leaking pairs are left out up front the second time, so the picks differ)
    known = set(dungeon.read_verdicts(os.path.join(out, 'joints.json'))[0])
    assert all(j['pair'] in known for j in got['joints'])
    again = dungeon.sealed(g, data, 'nordic', os.path.join(out, 'joints.json'), shapes=shapes, size='small', seed=2)
    now = set(dungeon.read_verdicts(os.path.join(out, 'joints.json'))[0])
    assert known <= now and len(now - known) == again['checked'], (len(known), len(now), again['checked'])
    # (through the server)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    server._DUN.update(name=dunlearn.cache_name(g, server._survey_skip()), data=data, job=None, shapes=shapes)
    home_was = home.HOME
    r = server.dungeon_plan({'style': 'nordic', 'size': 'small', 'seed': 2, 'contents': 'game', 'water': 1})
    # (on a new PC no pair is proven yet: the plan walks up to NEW_WALKS joints itself, over a minute: the page shows
    # its progress. Waited for as long as that takes, at most 10 minutes)
    t_plan = time.time()
    for _ in range(6000):
        r = server.dungeon_job()
        if r['state'] != 'working':
            break
        time.sleep(0.1)
    assert r['state'] == 'ready', r
    print('    planned in %.0f s' % (time.time() - t_plan))
    assert r['preview']['rooms'] and r['preview']['joints'] is not None
    made = server.dungeon_make({'job': r['id'], 'name': 'Test Tomb'})
    assert len(server.ED.undo) == 1 and server.ED.undo[0][0].startswith('New dungeon: Test Tomb'), server.ED.undo
    place = server.ED.places[made['key']]
    assert place['rooms'] and place['dungeon']['style'] == 'nordic'
    import cellprops
    now = cellprops.current(g, server.ED, made['key'])
    assert now['has_water'] and abs(now['water'] - r['preview']['water']) < 0.5, (now.get('water'), r['preview']['water'])
    room = next(m for m in place['rooms'] if not m['passage'])
    assert server.dungeon_room_at(made['key'], room['floor'])['id'] in [m['id'] for m in place['rooms']]
    n = made['placed']
    assert any(e['base'] == 'Skyrim.esm:000032' for e in server.ED.new.values()), 'an arrival marker for coc'
    assert len(server.ED.new) == n
    espwrite.Writer(g, server.ED, 'TestTomb.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'TestTomb.esp')])
    cell = next(c for c in g2.interiors if g2.edid(c) == 'TestTomb')
    assert len(g2.refs(cell)) == n, (len(g2.refs(cell)), n)
    server.ED.do_undo()
    assert not server.ED.new and not server.ED.places
    assert home.HOME == home_was


def test_new_dungeon_small_styles():
    """The DLC's styles of few cells build full size: the vampire castle and Apocrypha cut across seams (their kits touch
    all round, so no one joint is a bridge), Solstheim's Dwemer ruins with the mainland's Dwemer pieces the game builds
    them with; a medium layout reaches most of its 8 rooms in most seeds, every joint one the game has, the other kit
    leading on between the Solstheim rooms; made sealed, a fresh walk finds no gap the game doesn't have."""
    import collections
    import json
    import statistics
    import tempfile
    import dungeon
    import dunlearn
    import dunshell
    import home
    g = gamedata.GameData()
    if 'dragonborn.esm' not in g.names or 'dawnguard.esm' not in g.names:
        print('    (no Dawnguard / Dragonborn: skipped)')
        return
    folder = os.path.join(home.HOME, 'cache')
    data = dunlearn.cached(g, folder)
    if data is None:
        data = dunlearn.learn(g)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, dunlearn.cache_name(g)), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, separators=(',', ':'))
    small = ('dlc01\\castle', 'dlc02\\apocrypha', 'dlc02\\dwemer')
    for s in small:
        assert s in data['styles'] and data['styles'][s]['cells'] < dunlearn.FEW_CELLS, s
    assert data['styles']['dlc02\\dwemer']['with'] == ['dwemer']
    assert not data['styles']['dlc01\\castle']['with'] and not data['styles']['nordic']['with']
    # (the castle's rooms come apart: many sections lead on, not one clump a cell)
    assert sum(1 for s in data['styles']['dlc01\\castle']['sections'] if len(s['sockets']) >= 2) >= 15
    S = dungeon.style_data(data, 'dlc02\\dwemer')
    assert S is dungeon.style_data(data, 'dlc02\\dwemer') and any(s.get('kit') == 'dwemer' for s in S['sections'])
    assert dungeon.style_data(data, 'nordic') is data['styles']['nordic']
    sizes = {}
    for style in small:
        st = dungeon._style(dungeon.style_data(data, style))
        idx = {s['id']: i for i, s in enumerate(st.sections)}
        got_n = []
        for seed in range(6):
            got = dungeon.plan(data, style, 'medium', seed, seconds=6)
            got_n.append(got['rooms_n'])
            for j in got['joints']:
                si, sj = idx[got['placed'][j['a']]['from']], idx[got['placed'][j['b']]['from']]
                assert (sj, j['bsocket']) in st.fits(si, j['socket']), 'a joint the game has'
            assert not st.sections[idx[got['placed'][0]['from']]].get('kit'), 'the way in is the style\'s own'
            kit = sum(1 for r in got['rooms'] if not r['passage'] and st.sections[idx[r['from']]].get('kit'))
            if style != 'dlc02\\dwemer':
                assert kit == 0, (style, kit)
            # (Solstheim's own sections seldom lead on: the mainland's carry most of the rooms, its own begin it)
            assert kit < got['rooms_n'] or got['rooms_n'] <= 1, (style, kit)
        sizes[style] = got_n
        assert statistics.median(got_n) >= 6, (style, got_n)
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    shapes = dunshell.Shapes(g)
    # (measured, 30 Nov 2026: 20 of 20 Apocrypha and castle medium layouts re-check clean, 19 of 20 castle small)
    got = dungeon.sealed(g, data, 'dlc02\\apocrypha', os.path.join(out, 'joints.json'), shapes=shapes, size='medium',
                         seed=0)
    assert got['sealed'] and got['rooms_n'] >= 6
    assert not any(r['new'] for r in dungeon.check_joints(g, data, 'dlc02\\apocrypha', got, shapes)), 'no new gap'
    print('    medium layouts, rooms: %s' % '; '.join('%s %s' % (data['styles'][s]['label'], v) for s, v in sizes.items()))


def test_new_dungeon_seeds_give_new_layouts():
    """Once only joints already proven may join (the walks for new ones spent), seeds used to fall on the same few
    layouts (12 and 31 gave one dungeon): plan(made=) remembers what each seed gave, and a build another seed gave is
    taken only when nothing else closes up; the same seed still gives its own layout back."""
    import json
    import dungeon
    import dunlearn
    import home
    g = game()
    folder = os.path.join(home.HOME, 'cache')
    data = dunlearn.cached(g, folder)
    if data is None:
        data = dunlearn.learn(g)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, dunlearn.cache_name(g)), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, separators=(',', ':'))
    st = dungeon._style(data['styles']['nordic'])
    idx = {s['id']: i for i, s in enumerate(st.sections)}
    proven = set()
    for seed in range(100, 106):                 # (a small set of proven joints: what six free layouts used)
        got = dungeon.plan(data, 'nordic', 'medium', seed, seconds=3)
        for j in got['joints']:
            a, b = idx[got['placed'][j['a']]['from']], idx[got['placed'][j['b']]['from']]
            proven.add(dungeon.pair_key(st, a, j['socket'], b, j['bsocket']))

    def judge(st, A, pk, B, k):
        return dungeon.pair_key(st, A.si, pk, B.si, k) in proven

    def run(made):
        prints = []
        for seed in range(12):
            try:
                got = dungeon.plan(data, 'nordic', 'medium', seed, judge=judge, proven=lambda key: key in proven,
                                   seconds=3, made=made)
            except ValueError:                   # (none closes up from so few joints: that seed has no layout)
                prints.append(None)
                continue
            prints.append(got['print'])
        return prints
    old = run(None)
    made = {}
    new = run(made)
    seed = next(i for i, p in enumerate(new) if p)
    old, got_new = [p for p in old if p], [p for p in new if p]
    assert len(got_new) >= 6 and len(set(got_new)) > len(set(old)), (len(set(old)), len(set(got_new)), len(got_new))
    again = dungeon.plan(data, 'nordic', 'medium', seed, judge=judge, proven=lambda key: key in proven, seconds=3,
                         made=made)
    assert again['print'] == new[seed], 'the same seed gives its own layout'
    print('    %d seeds over %d proven joints: %d layouts before, %d now' % (len(got_new), len(proven), len(set(old)),
                                                                        len(set(got_new))))


def test_dress_it():
    """Dress it (the owner, 6 Dec 2026, after MWWS's Dress this): a placed table dressed with one of the game's own
    dressings of the same model, whole: every item where it lay on the game's table, turned with this one, above its
    top and inside its bounds; Dress again replaces it in one step; Undo puts the first back; a piece the game never
    dresses, and one already holding things, are refused in sentences. Shelves and counters have dressings too."""
    import math
    import dressserve
    import edits
    import server
    g = game()
    server.GD, server.ED = g, edits.Edits()
    by = {g.edid(f): f for f in g.forms if g.edid(f) in ('CommonTableTwoBenches', 'UpperShelf01', 'CounterStraight01',
                                                         'Dresser01', 'WRStreet01')}
    for ed in ('UpperShelf01', 'CounterStraight01', 'Dresser01'):
        assert dressserve.examples(by[ed]), ed
    cell = next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome')
    ck = g.key(cell)
    tab = by['CommonTableTwoBenches']
    rz = 0.7
    k = server.place({'cell': ck, 'items': [{'base': g.key(tab), 'p': [5000, 5000, -3000, 0, 0, rz], 's': 1.0}]})['keys'][0]
    a = dressserve.dress({'cell': ck, 'key': k, 'seed': 3})
    assert a['count'] >= 1 and server.ED.undo[-1][0].startswith('Dress'), a
    ex = next(e for e in dressserve.examples(tab) if e['cell'] == a['example'])
    box = dressserve._box(tab)
    for kk, (bkey, lx, ly, dz, rot, sc) in zip(a['keys'], ex['items']):
        e = server.ED.new[kk]
        assert e['base'] == bkey and e['dress'] == k
        x, y = dressserve._local(e['p'][0] - 5000, e['p'][1] - 5000, rz)
        assert abs(x - lx) < 0.05 and abs(y - ly) < 0.05 and abs(e['p'][2] + 3000 - dz) < 0.05, (e, lx, ly, dz)
        assert box[0] - 3 <= x <= box[3] + 3 and box[1] - 3 <= y <= box[4] + 3 and box[2] < dz <= box[5] + 30
        if abs(rot[0]) < 1e-6 and abs(rot[1]) < 1e-6:
            assert abs(math.remainder(e['p'][5] - rot[2] - rz, 2 * math.pi)) < 1e-4
    # (a tilted item keeps its tilt: turning by d and back is where it started)
    r = [0.3, -0.2, 1.1]
    back = dressserve.turned(dressserve.turned(r, 0.9), -0.9)
    assert all(abs(math.remainder(u - v, 2 * math.pi)) < 1e-6 for u, v in zip(back, r)), back
    assert dressserve.dress_info(ck, k)['dressed']
    b = dressserve.dress({'cell': ck, 'key': k, 'seed': 4, 'was': a['example']})
    assert b['removed'] == a['count'] and not any(x in server.ED.new for x in a['keys'])
    assert sum(1 for e in server.ED.new.values() if e.get('dress') == k) == b['count']
    server.undo_redo('undo')
    assert sorted(server.ED.new) == sorted([k] + a['keys'])
    # (refusals: the game's own dressed table; a model the game never dresses)
    things = server.cell_things(cell)
    k2 = server.place({'cell': ck, 'items': [{'base': g.key(tab), 'p': [5000, 5000, -3000, 0, 0, rz], 's': 1.0}]})['keys'][0]
    try:
        dressserve.dress({'cell': ck, 'key': k2, 'seed': 1})
        raise AssertionError('dressed through what stands there')
    except ValueError as e:
        assert 'already holds' in str(e), e
    door = next(t for t in things if t['type'] == 'DOOR')
    try:
        dressserve.dress({'cell': ck, 'key': door['key']})
        raise AssertionError('a door dressed')
    except ValueError as e:
        assert 'no example to copy' in str(e) and 'NobleShelf01' in str(e), e


def test_furnish_a_room():
    """Furnish this room on one of the game's inns with its furnishings taken out (learnt from the first 30 interiors):
    furniture, what goes round it, on it and hung; no two footprints overlap, each stands on the room's floor; a door's
    way stays clear; what's on a surface rests on it; the same pick makes the same room, another pick another; through
    the server it is one Undo, and Undo takes it all back."""
    import math
    import edits
    import furnish
    import server
    import survey
    g = game()
    server.GD, server.ED = g, edits.Edits()
    sv = survey.run(g, limit=30)
    inn = next(k for k, p in sv['places'].items() if p['kind'] == 'Dwelling+Inn')
    things = server.cell_things(g.from_key(inn))

    def keep(t):
        m = survey._norm(t.get('model'))
        return (t['type'] in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS)) or t['type'] == 'DOOR' or \
            ((t.get('marker') or not m) and t['type'] != 'LIGH')       # (its lights go too)
    bare = [t for t in things if keep(t)]
    tab = next(t for t in things if (t.get('base') or '').lower().startswith(('farmtable', 'commontable')))
    point = [tab['p'][0], tab['p'][1], tab['p'][2] + 40]
    geo = survey.Geometry(g)
    type_of = lambda b: g.describe(server._base_fid(b))[0]
    model_of = lambda b: g.describe(server._base_fid(b))[3]
    P = furnish.Plan(bare, server._obnd, type_of, sv, geo, 'Dwelling+Inn', 'normal', 7)
    P.models_of = model_of
    got = P.make(point)
    c = got['counts']
    assert len(got['items']) > 30 and c.get('furniture', 0) >= 5 and c.get('on surfaces', 0) >= 5, c
    idx = [n for n, o in enumerate(P.out) if o['what'] in ('furniture', 'round furniture')]
    big = [P.out[n] for n in idx]
    boxes = [furnish._box(server._obnd(o['base']), o['p'], 1.0, 4) for o in big]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if big[j]['parent'] == idx[i] or big[i]['parent'] == idx[j] or P.flat(big[i]['base']) or P.flat(big[j]['base']):
                continue            # (a chair at its table may touch it, as in the game; rugs lie under things)
            assert not furnish._overlap(boxes[i], boxes[j]), (g.edid(g.from_key(big[i]['base'])), g.edid(g.from_key(big[j]['base'])))
        for x, y in boxes[i]:
            k = (round((x - P.origin[0]) / furnish.STEP), round((y - P.origin[1]) / furnish.STEP))
            assert k in P.floor and abs(P.floor[k] - big[i]['p'][2]) <= 20
    doors = [t['p'] for t in bare if t['type'] == 'DOOR']
    for o in big:
        assert all(math.hypot(o['p'][0] - d[0], o['p'][1] - d[1]) > furnish.DOOR_CLEAR - 40 or abs(o['p'][2] - d[2]) > 150
                   for d in doors)
    for n, o in enumerate(P.out):
        if o['what'] == 'on surfaces':
            under = P.room.below(o['p'][0], o['p'][1], o['p'][2] + 2)
            assert under and under[1] and under[1][0] == 'new' and -8 <= o['p'][2] - under[0] <= 12, (n, o['p'][2], under)
    # (nothing stands in or on furniture: what comes round a piece is a seat if it tucks under it at all, and at most
    # TUCK of it; what's on a surface is no furniture and small beside it)
    for n, o in enumerate(P.out):
        if o['what'] == 'round furniture':
            pb, ob_ = boxes[idx.index(o['parent'])], boxes[idx.index(n)]
            share = furnish._common(ob_, pb)
            assert share <= 1.0 or (type_of(o['base']) == 'FURN' and type_of(P.out[o['parent']]['base']) != 'CONT'
                                    and share <= furnish.TUCK * furnish._area(furnish._box(server._obnd(o['base']), o['p'], 1.0, 4))), \
                (g.edid(g.from_key(o['base'])), g.edid(g.from_key(P.out[o['parent']]['base'])))
        if o['what'] == 'on surfaces':
            assert type_of(o['base']) != 'FURN'
    again = furnish.plan(bare, point, 'Dwelling+Inn', sv, geo, server._obnd, type_of, model_of, 'normal', 7)
    other = furnish.plan(bare, point, 'Dwelling+Inn', sv, geo, server._obnd, type_of, model_of, 'normal', 8)
    assert again['items'] == got['items'] and other['items'] != got['items']
    sparse = furnish.plan(bare, point, 'Dwelling+Inn', sv, geo, server._obnd, type_of, model_of, 'sparse', 7)
    assert sparse['covered'] < got['covered']
    # (lights: each by the thing the game lights, within the survey's reach of it, of the lights the game puts by
    # it; none on top of another; fill lights in the room, under its ceiling)
    lights = [o for o in P.out if o['what'] == 'light']
    assert lights and all(type_of(o['base']) == 'LIGH' for o in lights), c
    for o in lights:
        if o['parent'] is not None:
            src = P.out[o['parent']]
            assert src['base'] in sv['lights'] and o['base'] in sv['lights'][src['base']]['near']
            assert math.dist(o['p'][:3], src['p'][:3]) <= survey.LIT_NEAR + 1
        else:
            k = (round((o['p'][0] - P.origin[0]) / furnish.STEP), round((o['p'][1] - P.origin[1]) / furnish.STEP))
            assert k in P.floor and P.floor[k] + 50 < o['p'][2]
    for i, a in enumerate(lights):
        for b in lights[i + 1:]:
            assert math.hypot(a['p'][0] - b['p'][0], a['p'][1] - b['p'][1]) >= furnish.LIGHT_APART or abs(a['p'][2] - b['p'][2]) >= 150
    assert got['owned'] > 0 and not any(o['owned'] for o in got['items'] if type_of(o['base']) == 'LIGH')
    # (through the server, on the inn as it is with its things marked taken away: one Undo)
    gone = [t['key'] for t in things if not keep(t)]
    server.ED.apply('Clear', {k: dict(server._ref_state(k), removed=True) for k in gone})
    keep_sd = server.survey_data
    server.survey_data = lambda: sv
    try:
        r = server.furnish_room({'cell': inn, 'point': point, 'kind': 'Dwelling+Inn', 'fullness': 'normal', 'seed': 3})
    finally:
        server.survey_data = keep_sd
    assert r['keys'] and server.ED.summary()['undo'].startswith('Furnish (Inn, ')
    server.ED.do_undo()
    assert all(server.ED.get(k) is None for k in r['keys'])
    # (owned by the inn's owner, the navmesh made again round it: still one Undo; Save writes the owners and the navmesh)
    import tempfile
    import espwrite
    import home
    owner = server._furnish_cell_owner(inn)
    assert owner and server._rec_type(owner['key']) == 'FACT'
    server.survey_data = lambda: sv
    try:
        kinds = server.furnish_kinds(inn)
        assert kinds['owner']['key'] == owner['key'] and kinds['navmesh'] == 'game'
        r = server.furnish_room({'cell': inn, 'point': point, 'kind': 'Dwelling+Inn', 'fullness': 'normal', 'seed': 3,
                                 'owner': owner['key'], 'navmesh': True})
    finally:
        server.survey_data = keep_sd
    assert r['owned'] > 0 and r['navmesh'].get('triangles'), r.get('navmesh')
    assert ('~' + inn) in server.ED.nav and server.ED.summary()['undo'].startswith('Furnish (Inn, ')
    # (the cell's own owner: the cell owns what's in it, as in the game; only the rented bed gets an owner of its own)
    owned = {k for k in r['keys'] if (server.ED.get(k).get('props') or {}).get('owner')}
    assert r['by_cell'] and owned == ({r['rented']} if r['rented'] else set()), (len(owned), r['rented'])
    assert all(server.ED.get(k)['props']['owner']['owner'] == owner['key'] for k in owned)
    tagged = len(owned)
    server.ED.do_undo()
    assert all(server.ED.get(k) is None for k in r['keys']) and ('~' + inn) not in server.ED.nav
    server.ED.do_redo()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    espwrite.Writer(g, server.ED, 'Furnished.esp', out).write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'Furnished.esp')])
    me, want = len(g2.plugins) - 1, g.from_key(owner['key'])
    mine = [x for x in g2.refs(g2.from_key(inn)) if x['ref'] >> 24 == me]
    assert len(mine) == len(r['keys'])
    xown = 0
    for x in mine:
        _i, f = g2.ref_fields(g2.cell_refs[g2.from_key(inn)][x['ref']])
        if 'XOWN' in f:
            xown += 1
            assert g2.to_global(me, struct.unpack('<I', f['XOWN'])[0]) == want
    assert xown == tagged
    assert any(rec.tag == 'NAVM' for rec, _grp in g2.plugins[me].walk())
    lit = sum(1 for x in mine if x['type'] == 'REFR' and g2.forms[x['base']][1].tag == 'LIGH')
    for p in g2.plugins:
        p.close()
    print('    %s: %s over %s m2 (%d%% covered); one Undo; saved: %d owned, %d lights, a navmesh of %d triangles'
          % (g.edid(g.from_key(inn)), c, got['area'], 100 * got['covered'], xown, lit, r['navmesh']['triangles']))


def test_marker_kinds():
    """Markers by kind (View › Markers): the rules put the game's own marker bases where a modder expects them, every
    kind is used by the game, few are left in 'other', and markers without a mesh (idle markers, trigger and collision
    boxes) are drawn and kinded too."""
    import collections
    import edits
    import markers
    import server
    server.GD, server.ED = game(), edits.Edits()
    gd = server.GD
    k = markers.kind
    for (bt, e, m), want in {
            ('LIGH', 'DefaultCandleLight01NS', ''): 'lights', ('IDLM', 'BrowseIdleMarker', ''): 'idles',
            ('IDLM', 'PatrolIdleMarker', ''): 'patrols', ('STAT', 'DragonMarker', 'Markers/Marker_DragonLanding.nif'): 'dragons',
            ('FURN', 'DragonPerchTower', 'Furniture/DragonFurniture/MarkerTowerIdle.nif'): 'dragons',
            ('FURN', 'DragonPriestCoffinMarker', 'Furniture/CreatureExit/DragonPriestCoffinMarker.nif'): 'furniture',
            ('STAT', 'XMarkerHeading', 'MarkerXHeading.nif'): 'xmarkers', ('STAT', 'COCMarkerHeading', 'MarkerCOCHeading.nif'): 'coc',
            ('STAT', 'MapMarker', 'Marker_Map.NIF'): 'map', ('DOOR', 'AutoLoadDoor01', 'AutoLoadMarker01.nif'): 'doors',
            ('ACTI', 'critterSpawnPond_Shallow', 'Markers/CritterMarkers/CritterPondMarker256x64.nif'): 'critters',
            ('STAT', 'CW1SpawnAttacker', 'Markers/CivilWarMarkers/CWAttSpawn01.nif'): 'civilwar',
            ('SOUN', 'AMBRumbleALP', ''): 'sound', ('ACTI', 'defaultBeginPatrolTRIG', ''): 'triggers',
            ('STAT', 'CollisionMarker', ''): 'collision', ('STAT', 'CellWaterCurrentMarker', 'marker_current01.nif'): 'water',
            ('ACTI', 'TrapLinker', 'Markers/Marker_LinkMarker.nif'): 'activators',
            ('FURN', 'WallLeanMarker', 'Furniture/WallLeanMarker.nif'): 'furniture'}.items():
        assert k(bt, e, m) == want, (e, k(bt, e, m), want)
    # over the game's interiors, as the Render Window gets them
    n, ids = collections.Counter(), {i for i, _l in markers.KINDS}
    boxed = idles = 0
    for c in sorted(gd.interiors):
        for t in server.cell_things(c):
            if t['marker'] and 'prim' not in t:
                assert t.get('mk') in ids, t
                n[t['mk']] += 1
                boxed += 'box' in t
                idles += t.get('model') == markers.IDLE_MESH
    total = sum(n.values())
    assert total > 30000 and boxed > 3000 and idles > 3000, (total, boxed, idles)
    assert n['other'] < total * 0.05, n
    assert all(n[i] for i in ids if i not in ('map', 'civilwar', 'dragons')), n   # (those are outside)
    # Helgen's keep: its kinds, and its idle markers drawn with the editor's mesh
    keep = next(c for c in gd.interiors if gd.edid(c) == 'HelgenKeep01')
    here = collections.Counter(t.get('mk') for t in server.cell_things(keep) if t.get('mk'))
    assert here['lights'] and here['xmarkers'] and here['idles'] + here['patrols'], here


def main():
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    failed = 0
    # (every folder a test makes in Temp is taken away at the end: they once added up to gigabytes)
    import shutil
    import tempfile
    made = []
    _mkdtemp = tempfile.mkdtemp

    def mkdtemp(*a, **k):
        d = _mkdtemp(*a, **k)
        made.append(d)
        return d
    tempfile.mkdtemp = mkdtemp
    for name, fn in tests:
        t = time.time()
        try:
            fn()
            print('ok    %-28s %.1fs' % (name, time.time() - t))
        except Exception:
            failed += 1
            print('FAIL  %s' % name)
            traceback.print_exc()
    print('%d of %d passed' % (len(tests) - failed, len(tests)))
    import gc
    gc.collect()                        # (files a test's GameData still holds open)
    for d in made:
        shutil.rmtree(d, ignore_errors=True)
    left = [d for d in made if os.path.exists(d)]
    if left:
        print('%d temporary folders left (in use): %s' % (len(left), ', '.join(left[:3])))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

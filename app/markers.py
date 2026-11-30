"""Markers by kind, so the Render Window can show or hide each kind on its own (a tester, 29 Nov 2026: "hide light
bulbs, hide dragon markers, hide idle markers…"; the Creation Kit has only M for all of them).

The kinds were worked out from the game's own marker bases (Skyrim + DLC, ~75,000 placed markers, measured by
record type, mesh folder and mesh name; tests/run.py test_marker_kinds keeps it honest): a base's kind comes from what
it is (its record type), then its marker mesh (the game's editor meshes: markerx.nif, marker_map.nif,
markercocheading.nif…) or the folder it lives in (markers\\civilwarmarkers, markers\\crittermarkers,
furniture\\dragonfurniture…), and only last from words in its editor ID. Whatever fits none is 'other'.

Some markers have no mesh of their own (idle markers, sounds, trigger and collision boxes): the Creation Kit draws them
with its editor meshes or as their primitive box (XPRM); box() reads that box."""
import struct

# (id, label) in the order the page lists them
KINDS = [
    ('lights', 'Light bulbs'),
    ('idles', 'Idle markers'),
    ('patrols', 'Patrol and travel'),
    ('furniture', 'Furniture markers'),
    ('dragons', 'Dragon markers'),
    ('xmarkers', 'XMarkers'),
    ('coc', 'COC markers'),
    ('map', 'Map markers'),
    ('doors', 'Door markers'),
    ('critters', 'Critter spawns'),
    ('civilwar', 'Civil War markers'),
    ('sound', 'Sound markers'),
    ('triggers', 'Trigger boxes'),
    ('collision', 'Collision boxes'),
    ('water', 'Water currents'),
    ('activators', 'Activator markers'),
    ('planes', 'Black planes'),
    ('other', 'Other markers'),
]

# the editor meshes the Creation Kit draws for markers that have none of their own (they're in the game's archives)
IDLE_MESH = 'meshes\\marker_idle.nif'
SOUND_MESH = 'meshes\\marker_sound.nif'
# base types drawn as their primitive box when they have no mesh (trigger volumes, collision, sound and acoustic spaces)
BOXED = ('ACTI', 'STAT', 'SOUN', 'ASPC')


def kind(btype, edid, model):
    """The marker kind of a base already known to be a marker: one of KINDS' ids."""
    e = (edid or '').lower()
    m = (model or '').lower().replace('/', '\\').lstrip('\\')
    name = m.rsplit('\\', 1)[-1]
    if btype == 'LIGH':
        return 'lights'
    if btype in ('SOUN', 'ASPC') or name == 'marker_sound.nif' or 'audio' in e:
        return 'sound'
    if btype == 'ACTI' and not m:
        return 'triggers'                   # (a volume with no mesh, whatever its name says: …PatrolTRIG, …TeleportTrigger)
    if btype == 'IDLM':
        return 'patrols' if 'patrol' in e else 'idles'
    if 'dragonfurniture' in m or name.startswith('marker_dragon') or m.startswith('actors\\dragon\\'):
        return 'dragons'
    if name in ('markerx.nif', 'markerxheading.nif'):
        return 'xmarkers'
    if name == 'markercocheading.nif':
        return 'coc'
    if name == 'marker_map.nif':
        return 'map'
    if btype == 'DOOR' or name in ('markerteleport.nif', 'marker_prison.nif', 'autoloadmarker01.nif') or 'teleport' in e:
        return 'doors'
    if 'crittermarkers' in m or m.startswith('critters\\') or e.startswith('critter'):
        return 'critters'
    if 'civilwarmarkers' in m:
        return 'civilwar'
    if name in ('markerroad01.nif', 'marker_travel.nif') or 'patrol' in e:
        return 'patrols'
    if name.startswith('marker_current') or 'watercurrent' in e:
        return 'water'
    if e.startswith('collision') or (btype == 'STAT' and '\\collision\\' in m):
        return 'collision'
    if btype == 'FURN' or m.startswith('furniture\\') or '\\furniture\\' in m:
        return 'furniture'
    if btype in ('ACTI', 'TACT'):
        return 'activators'
    if 'blackplane' in name:
        return 'planes'                     # (7,273 in the game: hide the void past a door or window)
    return 'other'


def box(fields):
    """A reference's primitive (XPRM) as {b: half sizes, shape: 1 box / 2 sphere / 3 plane / 4 line, color: [r, g, b]},
    or None."""
    x = fields.get('XPRM')
    if not x or len(x) < 32:
        return None
    b = struct.unpack_from('<3f', x)
    c = struct.unpack_from('<3f', x, 12)
    return {'b': [float(v) for v in b], 'shape': struct.unpack_from('<I', x, 28)[0],
            'color': [max(0.0, min(1.0, float(v))) for v in c]}

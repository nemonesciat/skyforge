"""Skyforge's server: the game's data over HTTP for the page in web/ (http://127.0.0.1:8781/).

Laid out the way the Creation Kit works (CLAUDE.md): File > Data chooses which plugins load and which one is the
active file; the Cell View lists places, the Object Window lists the game's records by kind, the Render Window
draws a place in 3D. This first draft reads and shows; editing and Save come next.

Python standard library only. Run: py -3 app/server.py [--port N] [--no-browser]"""
import json
import os
import struct
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import bsa
import dds
import gamedata
import nif
import tes4
from version import VERSION

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
PORT = 8781

GD = None                   # gamedata.GameData of what's loaded
ACTIVE = None               # the active file's name (the plugin edits go into), or None
STATE = {'loading': False, 'error': '', 'progress': ''}
_lock = threading.RLock()
_meshes = {}

ACTORS = {'NPC_'}
# The Object Window's tree, as the Creation Kit groups records (a subset to start with)
OBJECT_TREE = [
    ('Actors', [('Actor', 'NPC_'), ('Class', 'CLAS'), ('Faction', 'FACT'), ('Race', 'RACE'), ('Package', 'PACK'),
                ('Perk', 'PERK'), ('Body Part Data', 'BPTD'), ('Leveled Character', 'LVLN')]),
    ('Audio', [('Sound Descriptor', 'SNDR'), ('Sound Marker', 'SOUN'), ('Music Type', 'MUSC')]),
    ('Character', [('Quest', 'QUST'), ('Dialogue Branch', 'DLBR'), ('Scene', 'SCEN'), ('Topic', 'DIAL'),
                   ('Relationship', 'RELA'), ('Association Type', 'ASTP'), ('Voice Type', 'VTYP')]),
    ('Items', [('Ammo', 'AMMO'), ('Armor', 'ARMO'), ('Armor Addon', 'ARMA'), ('Book', 'BOOK'),
               ('Constructible Object', 'COBJ'), ('Ingredient', 'INGR'), ('Key', 'KEYM'),
               ('Leveled Item', 'LVLI'), ('Misc. Item', 'MISC'), ('Potion', 'ALCH'), ('Scroll', 'SCRL'),
               ('Soul Gem', 'SLGM'), ('Weapon', 'WEAP')]),
    ('Magic', [('Magic Effect', 'MGEF'), ('Spell', 'SPEL'), ('Shout', 'SHOU'), ('Word of Power', 'WOOP'),
               ('Object Effect', 'ENCH'), ('Leveled Spell', 'LVSP')]),
    ('Miscellaneous', [('Global', 'GLOB'), ('Keyword', 'KYWD'), ('Message', 'MESG'), ('Form List', 'FLST'),
                       ('Game Setting', 'GMST'), ('Load Screen', 'LSCR'), ('Outfit', 'OTFT')]),
    ('Special Effect', [('Art Object', 'ARTO'), ('Explosion', 'EXPL'), ('Hazard', 'HAZD'),
                        ('Image Space', 'IMGS'), ('Projectile', 'PROJ'), ('Visual Effect', 'RFCT')]),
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
    return os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Skyrim Special Edition', 'plugins.txt')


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


def data_files(data_dir):
    """Every plugin in Data as the Data dialog lists it: masters first in the game's order, then the rest as
    plugins.txt orders them, then any it doesn't mention."""
    names = {n.lower(): n for n in os.listdir(data_dir) if n.lower().endswith(('.esm', '.esp', '.esl'))}
    official = [n.lower() for n in gamedata.official_plugins(data_dir)]
    listed = plugins_txt()
    on = {n.lower(): o for n, o in listed}
    order = official + [n.lower() for n, _o in listed] + sorted(names)
    out = []
    loaded = set(GD.names) if GD else set()
    for low in dict.fromkeys(order):
        if low not in names:
            continue
        name = names[low]
        try:
            p = tes4.PluginFile(os.path.join(data_dir, name))
            h, light, master, localized = p.header, p.light, p.master, p.localized
            p.close()
        except (OSError, ValueError, struct.error) as e:
            out.append({'name': name, 'error': str(e)})
            continue
        out.append({'name': name, 'official': low in official, 'on': low in official or on.get(low, False),
                    'master': master, 'light': light, 'localized': localized, 'masters': h['masters'],
                    'author': h['author'], 'description': h['description'], 'version': h['version'],
                    'loaded': low in loaded, 'active': bool(ACTIVE and ACTIVE.lower() == low),
                    'size': os.path.getsize(os.path.join(data_dir, name))})
    # masters before plugins, as the game loads them
    return [x for x in out if x.get('master')] + [x for x in out if not x.get('master')]


def load(names, active=None):
    """Load these plugins (their masters added, in Data dialog order) with one as the active file. In the
    background: STATE says how it goes."""
    global GD, ACTIVE
    data_dir = gamedata.find_data_dir()
    want = {n.lower() for n in names}
    if active:
        want.add(active.lower())
    files = data_files(data_dir)
    by = {f['name'].lower(): f for f in files}
    stack = list(want)
    while stack:                    # (a plugin's masters come along with it)
        f = by.get(stack.pop())
        for m in (f or {}).get('masters', []):
            if m.lower() not in want:
                want.add(m.lower())
                stack.append(m.lower())
    order = [f['name'] for f in files if f['name'].lower() in want or f.get('official')]
    STATE.update(loading=True, error='', progress='Loading %d files' % len(order))
    try:
        t = time.time()
        gd = gamedata.GameData(data_dir, order)
        with _lock:
            GD, ACTIVE = gd, active
            _meshes.clear()
        STATE.update(progress='Loaded %d files, %d forms in %.0fs' % (len(order), len(gd.forms), time.time() - t))
    except Exception as e:
        traceback.print_exc()
        STATE.update(error=str(e))
    finally:
        STATE['loading'] = False


# ---------- what the page asks for ----------

def fname(i):
    """Plugin i's file name as it's spelt on disk (GameData.names are lower case, for matching)."""
    return os.path.basename(GD.plugins[i].path)


def state():
    d = gamedata.find_data_dir()
    return {'version': VERSION, 'data': d, 'loaded': [fname(i) for i in range(len(GD.plugins))] if GD else [], 'active': ACTIVE,
            'forms': len(GD.forms) if GD else 0, **STATE}


def is_marker(btype, edid, model):
    """Editor-only things the game never draws (as the Creation Kit shows with markers switched on)."""
    m = model.lower().replace('/', '\\').rsplit('\\', 1)[-1]
    return btype in ('STAT', 'IDLM', 'TXST') and ('marker' in edid.lower() or m.startswith(('marker', 'xmarker')))


def light_of(fid):
    data = GD.fields(fid).get('DATA', b'')
    if len(data) < 32:
        return None
    _t, radius, r, g, b, _x, flags = struct.unpack_from('<iIBBBBI', data)
    return {'radius': radius, 'color': [r, g, b], 'off': bool(flags & 0x20), 'negative': bool(flags & 0x4)}


def thing(r):
    btype, edid, name, model = GD.describe(r['base'])
    t = {'key': GD.key(r['ref']), 'bkey': GD.key(r['base']), 'base': edid, 'type': btype, 'name': name,
         'model': GD.model_path(btype, model) if model else '', 'p': list(r['pos']) + list(r['rot']),
         's': r['scale'], 'marker': is_marker(btype, edid, model), 'state': ''}
    if btype in ACTORS:
        t['actor'] = True
    if btype == 'LIGH':
        t['light'] = light_of(r['base'])
    if r['leads']:
        t['door'] = True
    return t


def cell_things(fid):
    out = []
    for r in GD.refs(fid):
        if r['base'] not in GD.forms or not r['pos']:
            continue
        btype, _e, _n, model = GD.describe(r['base'])
        if not model and btype not in ACTORS and btype != 'LIGH':
            continue
        out.append(thing(r))
    return out


def cell(key):
    fid = GD.from_key(key)
    things = cell_things(fid)
    world = GD.ext_cells.get(fid)
    if world is not None:               # an exterior: its neighbours too, as the Render Window loads a block
        x, y = GD.cell_grid(fid)
        grid = GD.grid(world)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                c = grid.get((x + dx, y + dy))
                if c is not None and c != fid:
                    things += cell_things(c)
    return {'id': key, 'edid': GD.edid(fid), 'name': GD.name(fid), 'interior': fid in GD.interiors,
            'world': GD.key(world) if world is not None else None, 'things': things}


def cells(world=None):
    """The Cell View: interiors, or one worldspace's cells by grid."""
    out = []
    if world:
        w = GD.from_key(world)
        for (x, y), c in GD.grid(w).items():
            out.append({'id': GD.key(c), 'edid': GD.edid(c), 'name': GD.name(c), 'x': x, 'y': y,
                        'plugin': fname(GD.forms[c][0])})
        out.sort(key=lambda c: (c['x'], c['y']))
    else:
        for c in GD.interiors:
            out.append({'id': GD.key(c), 'edid': GD.edid(c), 'name': GD.name(c), 'plugin': fname(GD.forms[c][0])})
        out.sort(key=lambda c: c['edid'].lower())
    return out


def worlds():
    out = []
    for w in GD.worlds():
        n = len(GD.grid(w))
        if n:
            out.append({'id': GD.key(w), 'edid': GD.edid(w), 'name': GD.name(w), 'cells': n})
    out.sort(key=lambda w: -w['cells'])
    return out


def object_tree():
    counts = {}
    for _fid, (_i, rec) in GD.forms.items():
        counts[rec.tag] = counts.get(rec.tag, 0) + 1
    return [{'group': g, 'kinds': [{'label': lab, 'type': t, 'count': counts.get(t, 0)} for lab, t in kinds]}
            for g, kinds in OBJECT_TREE]


def records(rtype, q='', limit=3000):
    q = q.lower()
    out = []
    for fid, (i, rec) in GD.forms.items():
        if rec.tag != rtype:
            continue
        edid = GD.edid(fid)
        name = GD.name(fid) if rtype not in ('GMST', 'KYWD', 'GLOB') else ''
        if q and q not in edid.lower() and q not in name.lower():
            continue
        out.append({'key': GD.key(fid), 'edid': edid, 'name': name, 'plugin': fname(i)})
    out.sort(key=lambda r: r['edid'].lower())
    return {'total': len(out), 'records': out[:limit]}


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
    fid = GD.from_key(key)
    i, rec = GD.forms[fid]
    f = []
    for tag, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
        f.append({'tag': tag, 'size': len(b), 'value': _show(tag, b, rec.tag, i)})
    return {'key': key, 'type': rec.tag, 'edid': GD.edid(fid), 'name': GD.name(fid), 'plugin': fname(i),
            'flags': rec.flags, 'fields': f}


def mesh(path):
    if path not in _meshes:
        try:
            _meshes[path] = {'shapes': nif.mesh_from_nif(GD.read_file(path))}
        except FileNotFoundError:
            _meshes[path] = {'shapes': [], 'error': 'not found'}
        except Exception as e:
            _meshes[path] = {'shapes': [], 'error': str(e)}
    return _meshes[path]


def texture_file(path):
    """A texture as the page's DDS loader can read it: DXT1/3/5 as they are; BC7, BC4, BC5 and the rest decoded
    and sent as a plain 32-bit DDS (at most 512 across: the view needs no more)."""
    data = GD.read_file(path)
    info = dds.info(data)
    if info and info['format'] in ('DXT1', 'DXT3', 'DXT5') and data[84:88] != b'DX10':
        return data
    got = dds.decode(data, 512)
    if not got:
        raise FileNotFoundError(path)
    w, h, px = got
    return dds.encode(w, h, px)


# ---------- HTTP ----------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def send(self, body, ctype='application/json', code=200, cache=False):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'max-age=86400' if cache else 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def file(self, path):
        types = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css',
                 '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.ttf': 'font/ttf'}
        with open(path, 'rb') as f:
            self.send(f.read(), types.get(os.path.splitext(path)[1], 'application/octet-stream'))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path in ('/', '/index.html'):
                return self.file(os.path.join(WEB, 'index.html'))
            if u.path.startswith('/web/'):
                p = os.path.normpath(os.path.join(WEB, u.path[5:]))
                if not p.startswith(WEB) or not os.path.isfile(p):
                    return self.send({'error': 'not found'}, code=404)
                return self.file(p)
            if u.path == '/api/state':
                return self.send(state())
            if u.path == '/api/data':
                return self.send({'files': data_files(gamedata.find_data_dir()), 'plugins_txt': plugins_txt_path()})
            if GD is None:
                return self.send({'error': 'Still loading the game.'}, code=503)
            with _lock:
                if u.path == '/api/worlds':
                    return self.send(worlds())
                if u.path == '/api/cells':
                    return self.send(cells(q.get('world')))
                if u.path == '/api/cell':
                    return self.send(cell(q['id']))
                if u.path == '/api/objects':
                    return self.send(object_tree())
                if u.path == '/api/records':
                    return self.send(records(q['type'], q.get('q', '')))
                if u.path == '/api/record':
                    return self.send(record(q['key']))
                if u.path == '/api/mesh':
                    return self.send(mesh(q['path']), cache=True)
                if u.path == '/api/actor':
                    return self.send({'parts': [], 'scale': 1.0})      # (people: stand-ins until faces and bodies come)
                if u.path == '/api/file':
                    path = bsa.norm(q['path'])
                    if path.endswith('.dds') and not path.startswith('textures\\'):
                        path = 'textures\\' + path          # (some meshes name their textures without the folder)
                    try:
                        body = texture_file(path) if path.endswith('.dds') else GD.read_file(path)
                    except FileNotFoundError:
                        return self.send({'error': 'not found'}, code=404)
                    return self.send(body, 'application/octet-stream', cache=True)
            return self.send({'error': 'unknown ' + u.path}, code=404)
        except Exception as e:
            traceback.print_exc()
            return self.send({'error': str(e)}, code=500)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        n = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(n) or b'{}')
        try:
            if u.path == '/api/load':
                if STATE['loading']:
                    return self.send({'error': 'Already loading.'}, code=409)
                STATE['loading'] = True
                threading.Thread(target=load, args=(body.get('plugins', []), body.get('active')), daemon=True).start()
                return self.send(state())
            return self.send({'error': 'unknown ' + u.path}, code=404)
        except Exception as e:
            traceback.print_exc()
            return self.send({'error': str(e)}, code=500)


def main():
    port = PORT
    if '--port' in sys.argv:
        port = int(sys.argv[sys.argv.index('--port') + 1])
    if not gamedata.find_data_dir():
        print('Skyrim Special Edition not found: set SKYFORGE_DATA to its Data folder.')
        return 1
    STATE['loading'] = True
    threading.Thread(target=load, args=([],), daemon=True).start()     # the game, its DLC and Creation Club
    srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    url = 'http://127.0.0.1:%d/' % port
    print('Skyforge %s at %s' % (VERSION, url), flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    srv.serve_forever()


if __name__ == '__main__':
    sys.exit(main())

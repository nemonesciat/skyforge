"""More tools for coding agents (mcpserver.py), so an agent can make a whole mod from prompts (the owner, 4 Dec 2026:
"I want a user with a coding agent to be able to do this easily with Skyforge", as FOLab's mods were made: custom
assets, scripted quests, voiced dialogue).

Three kinds:
- skyforge_api_routes / skyforge_api: every route the page uses, with the docstring (and on request the source) of the
  function behind it, and a way to call it as the page does (through Skyforge's own HTTP server, so the same checks,
  the same Undo, the same window updates). Routes that save, start the game, change the user's settings or files
  outside the plugin, or take back the user's own work are refused (DENY).
- File tools: what the page does with a file the user picks (models, textures, sounds, voices), from a path on this PC
  instead; a .png becomes the game's .dds; a game mesh can be copied with textures of one's own (retexture).
- Shortcuts for the main parts of a mod: quest flow, a person's dialogue, a placed thing's properties, houses,
  dungeons, furnishing, checking, and asking the user to save.

Each tool is fn(agent, **args). Those in NOLOCK run outside server._lock (they wait on threads or call the HTTP server,
whose routes take the lock themselves); mcpserver marks their Undo steps afterwards."""
import base64
import json
import math
import os
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
import zlib

S = {'type': 'string'}
N = {'type': 'number'}
I = {'type': 'integer'}
B = {'type': 'boolean'}
O = {'type': 'object'}
READ = {'readOnlyHint': True, 'openWorldHint': False}
WRITE = {'readOnlyHint': False, 'destructiveHint': False, 'openWorldHint': False}
PORT = {'port': None}            # (Skyforge's own port: set by mcpserver.http from the request it answers)

# (routes an agent may not call: Save, the game, the user's settings and files outside the plugin, other people's work,
# windows on the user's screen. Prefixes end with '/'.)
DENY = ('/api/save', '/api/play', '/api/play/', '/api/playwith', '/api/quit', '/api/gamefolder', '/api/source',
        '/api/load', '/api/newplugin', '/api/loadorder', '/api/loadorder/', '/api/settings/', '/api/startpref',
        '/api/mcp', '/api/mcp/', '/api/agents', '/api/recover', '/api/recovery/', '/api/wip/', '/api/gamesettings',
        '/api/gamesettings/', '/api/scripts/unpack', '/api/folders/', '/api/file/', '/api/esl/', '/api/clean',
        '/api/oldmod/', '/api/undo', '/api/redo', '/api/changes/drop', '/api/clienterror',
        '/api/plugin/takeout', '/api/thumb', '/api/view/refresh', '/api/group', '/api/packages/fetch')
DENY_POST_ONLY = ('/api/clean', '/api/esl', '/api/loadorder')


def _denied(method, route):
    for d in DENY:
        if route == d or (d.endswith('/') and route.startswith(d)):
            if method == 'GET' and d in ('/api/file/', '/api/esl/', '/api/agents', '/api/clean') and route not in ('/api/file/show',):
                return False         # (reading these is harmless)
            return True
    if method == 'POST' and route in DENY_POST_ONLY:
        return True
    return False


# ------------------------------------------------------------------ the page's routes, with their documentation
_ROUTES = {}


def _route_index(srv):
    """{route: [(method or '', module, function name)]}, read once from Skyforge's own source."""
    if _ROUTES:
        return _ROUTES
    here = os.path.dirname(os.path.abspath(__file__))
    found = {}
    for fn in sorted(os.listdir(here)):
        if not fn.endswith('.py'):
            continue
        try:
            with open(os.path.join(here, fn), encoding='utf-8') as f:
                src = f.read()
        except OSError:
            continue
        mod = fn[:-3]
        # (route tables: GET = {...}, POST = {...}, FREE = {...}, the do_POST 'changing' table)
        for m in re.finditer(r"""'(/api/[\w/.-]+)':\s*(lambda\b|[A-Za-z_][\w.]*)""", src):
            route, name = m.group(1), m.group(2)
            line_start = src.rfind('\n', 0, m.start())
            before = src[max(0, line_start - 400):m.start()]
            method = 'GET' if re.search(r'\bGET\s*=\s*\{[^}]*$', before) else 'POST'
            found.setdefault(route, []).append((method, mod, None if name == 'lambda' else name))
        # (if u.path == '/api/x': ... return self.send(fn(...)))
        for m in re.finditer(r"u\.path == '(/api/[\w/.-]+)':\s*\n(?:[^\n]*\n){0,3}?\s*return self\.send\(([A-Za-z_][\w.]*)\(", src):
            route, name = m.group(1), m.group(2)
            head = src[:m.start()]
            method = 'POST' if head.rfind('def do_POST') > head.rfind('def do_GET') else 'GET'
            found.setdefault(route, []).append((method, mod, name))
        for m in re.finditer(r"u\.path == '(/api/[\w/.-]+)'", src):
            found.setdefault(m.group(1), [])
    for route, rows in found.items():
        seen, keep = set(), []
        for r in rows:
            if (r[0], r[2]) not in seen:
                seen.add((r[0], r[2]))
                keep.append(r)
        _ROUTES[route] = keep
    return _ROUTES


_SNIPS = {}


def _snippet(route):
    """The request handler's own lines for a route (server.py and the bound modules' handlers): what it reads from the
    query or body and what it calls, for routes whose function says little."""
    if not _SNIPS:
        here = os.path.dirname(os.path.abspath(__file__))
        for fn in sorted(os.listdir(here)):
            if not fn.endswith('.py'):
                continue
            try:
                with open(os.path.join(here, fn), encoding='utf-8') as f:
                    lines = f.read().split('\n')
            except OSError:
                continue
            for i, ln in enumerate(lines):
                if not re.search(r"u\.path (==|in) \(?'/api/", ln):
                    continue
                ind = len(ln) - len(ln.lstrip())
                body = [ln]
                for nx in lines[i + 1:i + 30]:
                    if nx.strip() and len(nx) - len(nx.lstrip()) <= ind:
                        break
                    body.append(nx)
                for r2 in re.findall(r"'(/api/[\w/.-]+)'", ln):
                    _SNIPS.setdefault(r2, []).append('%s:%d\n' % (fn, i + 1) + '\n'.join(body))
    return _SNIPS.get(route, [])


def _comment(route):
    for sn in _snippet(route):
        for ln in sn.split('\n')[1:4]:
            m = re.search(r'#\s*\(?(.+?)\)?\s*$', ln)
            if m:
                return m.group(1)[:220]
    return ''


def _function(srv, mod, name):
    import sys
    if not name:
        return None
    parts = name.split('.')
    for start in (sys.modules.get(mod), srv):
        obj = start
        for p in parts:
            obj = getattr(obj, p, None) if obj is not None else None
        if callable(obj):
            return obj
    return None


def x_skyforge_api_routes(agent, route=None, query=None, source=False):
    import inspect
    idx = _route_index(agent.srv)
    if not route:
        q = (query or '').lower()
        rows = []
        for r in sorted(idx):
            fns = [f for f in (_function(agent.srv, m, n) for _meth, m, n in idx[r]) if f]
            for sn in _snippet(r):          # (a handler that only calls a function: that function's own words)
                for nm in re.findall(r'(?:self\.send\(|got = |return )([A-Za-z_][\w.]*)\(', sn):
                    f = _function(agent.srv, sn.split('.py')[0], nm)
                    if f and f not in fns and nm not in ('self.send', 'dict', 'str', 'int', 'float', 'list'):
                        fns.append(f)
            doc = next((inspect.getdoc(f) for f in fns if inspect.getdoc(f)), '') or ''
            first = doc.split('\n\n')[0].replace('\n', ' ')[:220] or _comment(r)
            if not first:
                calls = [ln.strip() for sn in _snippet(r) for ln in sn.split('\n') if 'self.send(' in ln or ' = ' in ln]
                first = ('code: ' + calls[0])[:220] if calls else ''
            hay = (r.replace('/', ' ') + ' ' + r.replace('/', '') + ' ' + doc).lower()
            if q and not all(w in hay for w in q.split()):
                continue
            methods = sorted({meth for meth, _m, _n in idx[r]}) or ['?']
            rows.append({'route': r, 'methods': methods, 'denied': _denied('POST', r) and _denied('GET', r), 'about': first})
        return {'routes': rows, 'count': len(rows),
                'how': 'skyforge_api_routes {route} for one route\'s whole description (source: true for the code); '
                       'skyforge_api {method, route, query | body} calls it as Skyforge\'s window does.'}
    out = {'route': route, 'handlers': []}
    for meth, m, n in idx.get(route, []):
        f = _function(agent.srv, m, n)
        h = {'method': meth, 'module': m, 'function': n, 'doc': inspect.getdoc(f) if f else None}
        if f:
            try:
                h['signature'] = str(inspect.signature(f))
                if source:
                    h['source'] = inspect.getsource(f)[:20000]
            except (TypeError, ValueError, OSError):
                pass
        out['handlers'].append(h)
    out['handler_code'] = [sn[:3000] for sn in _snippet(route)][:4]
    out['denied'] = {'GET': _denied('GET', route), 'POST': _denied('POST', route)}
    if not out['handlers']:
        out['note'] = 'Handled inside server.py\'s request handler: ask with source: true on a nearby route, or read app\\server.py.'
    return out


def _http(method, route, query=None, body=None, timeout=900):
    if not PORT['port']:
        raise ValueError('Skyforge\'s port isn\'t known yet: connect over HTTP (Edit > Coding agents).')
    url = 'http://127.0.0.1:%d%s' % (PORT['port'], route)
    if query:
        url += '?' + urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in query.items()})
    data = json.dumps(body or {}).encode('utf-8') if method == 'POST' else None
    hd = {'Content-Type': 'application/json'}
    import edits
    if edits.who():                        # (the steps this call makes are the calling agent's: edits.who_is)
        hd['X-Skyforge-Agent'] = urllib.parse.quote(edits.who())
    req = urllib.request.Request(url, data=data, method=method, headers=hd)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype, raw = r.headers.get('Content-Type') or '', r.read()
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            msg = json.loads(raw.decode('utf-8')).get('error')
        except (ValueError, AttributeError):
            msg = None
        raise ValueError(msg or 'Skyforge answered %d for %s.' % (e.code, route))
    if 'json' in ctype:
        return json.loads(raw.decode('utf-8'))
    return {'content_type': ctype, 'bytes': len(raw), 'note': 'Not text: Skyforge\'s window uses this to draw or play.'}


# (a route that has a tool of its own: the tool knows the arguments; run 5 went round /api/room and /api/furnish for 20
# steps, 5 Dec 2026, with furnish_room right there)
ROUTE_TOOLS = {'/api/furnish': 'furnish_room', '/api/house': 'build_house', '/api/house/plan': 'build_house',
               '/api/dungeon': 'build_dungeon', '/api/dungeon/plan': 'build_dungeon', '/api/dungeon/holes': 'find_holes', '/api/doors/pair': 'door_outside', '/api/exterior': 'build_outside', '/api/layout': 'copy_layout', '/api/world/heightmap': 'new_world_from_heightmap',
               '/api/navmesh/world': 'navmesh_world', '/api/navmesh/world/stop': 'navmesh_world',
               '/api/doors/link': 'link_doors', '/api/place': 'place_objects', '/api/edit': 'move_objects',
               '/api/newplace': 'new_interior', '/api/navmesh/generate': 'generate_navmesh', '/api/record/edit': 'edit_record',
               '/api/flow': 'set_quest_flow', '/api/voice': 'voice_line', '/api/model/import': 'import_model', '/api/modelmaker/make': 'make_model', '/api/modelmaker/preview': 'make_model',
               '/api/refprops': 'set_thing_properties', '/api/vmad': 'set_attached_scripts', '/api/mapmarker': 'place_map_marker'}


def _route_fields(agent, route):
    """The body fields a route's code reads: (needed, optional), from body['x'] and body.get('x')."""
    import inspect
    srcs = []
    for _meth, m, n in _route_index(agent.srv).get(route, []):
        f = _function(agent.srv, m, n)
        if f:
            try:
                srcs.append(inspect.getsource(f))
            except (TypeError, OSError):
                pass
    srcs += _snippet(route)
    # (a handler that hands the body on, rooms.room_set(..., body, ...): that function's code too, one call deep)
    import importlib
    for src in list(srcs):
        for mod, fn in re.findall(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\([^)]*\bbody\b", src):
            try:
                owner = agent.srv if mod == 'S' else importlib.import_module(mod)
                srcs.append(inspect.getsource(getattr(owner, fn)))
            except (ImportError, AttributeError, TypeError, OSError):
                pass
    text = chr(10).join(srcs)
    need = set(re.findall(r"body\[['\"](\w+)['\"]\]", text))
    opt = set(re.findall(r"body\.get\(['\"](\w+)['\"]", text))
    # (and the {field, other?: ...} a docstring gives, as Skyforge's functions write their bodies: ? = optional)
    for doc in re.findall(r'"""([\s\S]*?)"""', text):
        m = re.search(r'\{([^{}]*)\}', doc)
        if not m:
            continue
        for part in re.sub(r'\[[^\]]*\]|\([^)]*\)', '', m.group(1)).split(','):
            w = re.match(r'\s*([A-Za-z_]\w*)(\?)?', part)
            if w:
                (opt if w.group(2) else need).add(w.group(1))
    return sorted(need), sorted(opt - need)


def x_skyforge_api(agent, route, method='GET', query=None, body=None):
    method = (method or 'GET').upper()
    route = '/' + route.lstrip('/') if not route.startswith('/api/') else route
    route = route.split('?')[0]
    if method not in ('GET', 'POST'):
        raise ValueError('method is GET or POST.')
    if not route.startswith('/api/'):
        raise ValueError('Routes start with /api/ (skyforge_api_routes lists them).')
    if _denied(method, route):
        raise ValueError('%s %s isn\'t for agents: it saves, starts the game, changes the user\'s settings or files outside '
                         'the plugin, or takes back their own work. Ask the user to do it (ask_user_to_save for Save).'
                         % (method, route))
    tool = ROUTE_TOOLS.get(route)
    try:
        got = _http(method, route, query, body)
    except ValueError as e:
        msg = str(e)
        m = re.match(r"^Not found: '?([A-Za-z_]\w*)'?$", msg)
        if m:                               # (a field the route reads wasn't given: say so, with the fields it reads)
            need, opt = _route_fields(agent, route)
            msg = ('%s needs "%s" in its %s, which was not given.%s%s' % (
                route, m.group(1), 'body' if method == 'POST' else 'query',
                (' Needed: %s.' % ', '.join(need)) if need else '', (' Optional: %s.' % ', '.join(opt)) if opt else ''))
        if tool:
            msg += ' This route has a tool of its own: use %s instead.' % tool
        raise ValueError(msg)
    got = _fit(got, route)
    if tool and isinstance(got, dict):
        got.setdefault('note', 'Next time use the %s tool: it does this with plain arguments.' % tool)
    return got


REPLY_MOST = 24000          # (characters of JSON an answer may be: a land preview's ~12 MB dropped the agent's link;
PART_MOST = 6000            #  200,000 was still ~50k tokens, past a local model's whole working memory, 5 Dec 2026)


def _fit(got, route):
    """An answer the agent can take: whole when small; else its small parts whole and each big one a note of its size
    (a land preview keeps its report, the cells' ground is left out), with a sentence on how to ask for less."""
    try:
        size = len(json.dumps(got))
    except (TypeError, ValueError):
        return got
    if size <= REPLY_MOST or not isinstance(got, dict):
        return got
    out = {}
    for k, v in got.items():
        n = len(json.dumps(v))
        if n <= PART_MOST:
            out[k] = v
        else:
            out[k] = {'left_out': '%d characters' % n, 'items': len(v) if isinstance(v, (list, dict)) else None}
    out['note'] = ('%s answered %d characters, too many to send: the big parts are left out. Ask for less (a smaller '
                   'area or radius, a limit, preview off) or read what you need with a narrower route.' % (route, size))
    return out


# ------------------------------------------------------------------ files from this PC
def _read(path, what):
    if not path or not os.path.isfile(path):
        raise ValueError('%s: no such file (%s).' % (what, path))
    with open(path, 'rb') as f:
        return f.read()


def png_rgba(data):
    """(width, height, RGBA bytes rows from the top) of an 8- or 16-bit PNG that isn't interlaced (grey, RGB, palette,
    grey + alpha, RGBA)."""
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('That isn\'t a PNG image.')
    p, idat, plte, trns, head = 8, bytearray(), None, None, None
    while p + 8 <= len(data):
        n, tag = struct.unpack_from('>I4s', data, p)
        body = data[p + 8:p + 8 + n]
        p += 12 + n
        if tag == b'IHDR':
            head = struct.unpack('>IIBBBBB', body)
        elif tag == b'PLTE':
            plte = body
        elif tag == b'tRNS':
            trns = body
        elif tag == b'IDAT':
            idat += body
        elif tag == b'IEND':
            break
    if not head:
        raise ValueError('That PNG has no header.')
    w, h, depth, ctype, _c, _f, inter = head
    if inter:
        raise ValueError('Interlaced PNGs aren\'t read: save it again without interlacing.')
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if chans is None or depth not in (8, 16) or (ctype == 3 and depth != 8):
        raise ValueError('That PNG\'s kind isn\'t read (8 or 16 bits a channel, not interlaced).')
    bpp = chans * depth // 8
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    out, prev, at = bytearray(), bytearray(stride), 0
    for _y in range(h):
        ft = raw[at]
        line = bytearray(raw[at + 1:at + 1 + stride])
        at += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                line[i] = (line[i] + a) & 255
            elif ft == 2:
                line[i] = (line[i] + b) & 255
            elif ft == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line
        prev = line
    rgba = bytearray(w * h * 4)
    step = depth // 8
    for k in range(w * h):
        px = out[k * bpp:(k + 1) * bpp:step]
        if ctype == 0:
            r = g = bl = px[0]; al = 255
        elif ctype == 2:
            r, g, bl = px; al = 255
        elif ctype == 3:
            r, g, bl = plte[px[0] * 3:px[0] * 3 + 3]
            al = trns[px[0]] if trns and px[0] < len(trns) else 255
        elif ctype == 4:
            r = g = bl = px[0]; al = px[1]
        else:
            r, g, bl, al = px
        rgba[k * 4:k * 4 + 4] = bytes((r, g, bl, al))
    return w, h, bytes(rgba)


def to_dds(data, name):
    """A texture's bytes for the game: a .dds as it is; a .png made DXT1 (DXT5 with see-through pixels) with mipmaps."""
    import dds
    if data[:4] == b'DDS ':
        return data
    if data.startswith(b'\x89PNG'):
        w, h, rgba = png_rgba(data)
        if w > 4096 or h > 4096:
            raise ValueError('%s is %d x %d: at most 4096 across.' % (name, w, h))
        return dds.compress(dds.encode(w, h, rgba))
    raise ValueError('%s isn\'t a .png or .dds.' % name)


def _tex_norm(p):
    p = (p or '').replace('/', '\\').strip().lstrip('\\').lower()
    i = p.find('textures\\')
    return p[i:] if i >= 0 else 'textures\\' + p


def _mesh_textures(n):
    """The first (colour) texture of each texture set in a parsed mesh."""
    return [n.block(i)['textures'][0] for i, t in enumerate(n.types)
            if t == 'BSShaderTextureSet' and n.block(i) and n.block(i)['textures']]


SLSF1_OWN_EMIT = 1 << 22              # (BSLightingShaderProperty flags 1: the shape gives off its emissive colour)
GLOW_SHADER = 2                         # (shader type Glow: the emissive colour is shaped by the glow map, slot 3)


def _lighting_at(n, i):
    """Where a BSLightingShaderProperty's fields lie: (offset of its shader type or None, of flags 1, of its texture set
    reference, of its emissive colour). Skyrim LE and SE keep the shader type first; Fallout 4's layout isn't read."""
    import nif
    if n.bsver >= 130:
        raise ValueError('Only Skyrim meshes (LE or SE) are retextured with a glow.')
    r = nif.Reader(n.data, n.offsets[i])
    st = r.p
    r.u32()                                     # shader type
    r.i32()                                     # name
    r.many('i', r.u32())                        # extra data
    r.i32()                                     # controller
    flags = r.p
    r.u32(); r.u32(); r.many('f', 4)            # flags 1, 2, UV offset, scale
    ts = r.p
    r.i32()
    return st, flags, ts, r.p


def _effect_at(n, i):
    """Where a BSEffectShaderProperty's fields lie (Skyrim LE and SE): (offset of its source texture's length, of its
    colour (r, g, b, a and strength, 5 floats) counted from the end of that texture's name)."""
    import nif
    r = nif.Reader(n.data, n.offsets[i])
    r.i32()                                     # name
    r.many('i', r.u32())                        # extra data
    r.i32()                                     # controller
    r.u32(); r.u32(); r.many('f', 4)            # flags 1, 2, UV offset, scale
    return r.p, 4 + 16                          # (then clamp and three bytes, the four falloff numbers, the colour)


def retexture(data, mapping, glow=None, fx_colour=None):
    """A mesh's bytes with texture paths in its texture sets changed (mapping {old path: new path}, either with or
    without 'textures\\'; any slot: colour, normal map (_n), glow...), and in its effect shaders (the source picture of
    a glow, mist or sparkle); every other byte kept. glow {base colour texture
    path (as the mesh has it): (glow map path, (r, g, b) 0-1, strength)}: the shapes drawn with that picture give off
    light where the glow map is bright (shader type Glow, Own Emit and Glow Map flags, emissive colour and strength;
    the glow map in the texture set's third slot), as the game's glowing mushrooms and Dwemer lights do. fx_colour
    {effect source texture (as the mesh has it): ((r, g, b) 0-1, strength)}: those effects drawn in that colour
    (Blackreach's mushrooms' cyan sparkle, a mist's grey). Returns (bytes, how many paths changed)."""
    import nif
    n = nif.Nif(data)
    glow = {_tex_norm(k): v for k, v in (glow or {}).items()}
    lit = {}                    # texture set block -> its shader blocks, for the glow
    if glow:
        for i, t in enumerate(n.types):
            if t == 'BSLightingShaderProperty':
                ts = struct.unpack_from('<i', data, _lighting_at(n, i)[2])[0]
                lit.setdefault(ts, []).append(i)
    out0 = bytearray(data)
    glowed = set()
    for ts, shaders in lit.items():
        b = n.block(ts) if 0 <= ts < len(n.types) and n.types[ts] == 'BSShaderTextureSet' else None
        base = _tex_norm(b['textures'][0]) if b and b['textures'] else None
        if base not in glow:
            continue
        _gpath, rgb, strength = glow[base]
        for i in shaders:
            st, fl, _t, em = _lighting_at(n, i)
            kind = struct.unpack_from('<I', data, st)[0]
            if kind not in (0, GLOW_SHADER):
                raise ValueError('%s is drawn with shader type %d, which keeps fields of its own: a glow is given only '
                                 'to plain shapes (type 0).' % (b['textures'][0], kind))
            f1, f2 = struct.unpack_from('<II', data, fl)
            struct.pack_into('<I', out0, st, GLOW_SHADER)
            struct.pack_into('<II', out0, fl, f1 | SLSF1_OWN_EMIT, f2 | nif.SLSF2_GLOW_MAP)
            struct.pack_into('<4f', out0, em, float(rgb[0]), float(rgb[1]), float(rgb[2]), float(strength))
        glowed.add(ts)
    missing = set(glow) - {_tex_norm(n.block(ts)['textures'][0]) for ts in glowed}
    if missing:
        raise ValueError('No shape of the mesh is drawn with %s (its textures: %s).' % (
            ', '.join(sorted(missing)), ', '.join(_tex_norm(x) for x in _mesh_textures(n))))
    data = bytes(out0)
    r = nif.Reader(data, data.find(b'\n') + 1)
    r.u32(); r.u8(); r.u32(); count = r.u32(); bsver = r.u32()
    r.short()
    if bsver > 130:
        r.u32()
    r.short(); r.short()
    if bsver == 130:
        r.short()
    for _ in range(r.u16()):
        r.sized()
    r.many('H', count)
    sizes_at = r.p
    want = {_tex_norm(k): v for k, v in mapping.items()}
    out, changed = bytearray(data), 0
    fx = {_tex_norm(k): v for k, v in (fx_colour or {}).items()}
    fx_seen = set()
    for i in reversed(range(len(n.types))):
        if n.types[i] == 'BSEffectShaderProperty':
            if n.bsver >= 130:
                continue
            at, colour_after = _effect_at(n, i)
            m = struct.unpack_from('<I', data, at)[0]
            src = data[at + 4:at + 4 + m].decode('cp1252', 'replace')
            key = _tex_norm(src) if src.strip() else None
            new = want.get(key) if key else None
            tail = bytearray(data[at + 4 + m:n.offsets[i] + n.sizes[i]])
            if key in fx:
                rgb, strength = fx[key]
                struct.pack_into('<3f', tail, colour_after, float(rgb[0]), float(rgb[1]), float(rgb[2]))
                struct.pack_into('<f', tail, colour_after + 16, float(strength))
                fx_seen.add(key)
            if new is None and key not in fx:
                continue
            name = (new if new is not None else src).encode('cp1252')
            changed += new is not None
            body = data[n.offsets[i]:at] + struct.pack('<I', len(name)) + name + bytes(tail)
            out[n.offsets[i]:n.offsets[i] + n.sizes[i]] = body
            struct.pack_into('<I', out, sizes_at + 4 * i, len(body))
            continue
        if n.types[i] != 'BSShaderTextureSet':
            continue
        o, size = n.offsets[i], n.sizes[i]
        k = struct.unpack_from('<i', data, o)[0]
        p, paths = o + 4, []
        for _ in range(k):
            m = struct.unpack_from('<I', data, p)[0]
            paths.append(data[p + 4:p + 4 + m].decode('cp1252', 'replace'))
            p += 4 + m
        new = []
        for s in paths:
            got = want.get(_tex_norm(s)) if s.strip() else None
            if got is not None:
                changed += 1
                s = got
            new.append(s)
        if i in glowed:
            new += [''] * (3 - len(new))
            new[2] = glow[_tex_norm(paths[0])][0]
            changed += 1
            k = len(new)
        body = struct.pack('<i', k) + b''.join(struct.pack('<I', len(s.encode('cp1252'))) + s.encode('cp1252') for s in new)
        out[o:o + size] = body
        struct.pack_into('<I', out, sizes_at + 4 * i, len(body))
    if set(fx) - fx_seen:
        raise ValueError('No effect of the mesh is drawn with %s.' % ', '.join(sorted(set(fx) - fx_seen)))
    return bytes(out), changed


def stretch_mesh(data, scale):
    """A mesh's bytes made bigger or smaller: every shape's vertices, bounding spheres and bounds box, and where the
    shapes sit, scaled by scale (one number, or [x, y, z]: [1, 1, 1.6] makes reeds taller, not wider); every other
    byte kept. Skyrim SE shapes (BSTriShape) only. Refused for a mesh with collision (the game's Havok shapes would
    stay the old size), skinned or face-moved shapes, and for an uneven stretch of a turned shape or node (its own
    up isn't the world's)."""
    import nif
    s = [float(x) for x in (scale if isinstance(scale, (list, tuple)) else (scale, scale, scale))]
    if len(s) != 3 or not all(0.05 <= x <= 20 for x in s):
        raise ValueError('stretch is one number or [x, y, z], each 0.05 to 20.')
    n = nif.Nif(data)
    if n.bsver >= 130 or n.bsver < 83:
        raise ValueError('Only Skyrim SE meshes are stretched.')
    if any(t.startswith('bhk') for t in n.types):
        raise ValueError('The mesh has collision, which would stay its old size: scale the placed thing instead.')
    even = max(s) - min(s) < 1e-6
    out = bytearray(data)
    for i, t in enumerate(n.types):
        if t == 'BSBound':
            r = nif.Reader(data, n.offsets[i])
            r.i32()
            c = struct.unpack_from('<6f', data, r.p)
            struct.pack_into('<6f', out, r.p, *[c[k] * s[k % 3] for k in range(6)])
            continue
        b = n.block(i)
        if not b or 't' not in b:
            continue
        if t in ('NiTriShape', 'NiTriStrips', 'BSDynamicTriShape') or (t.endswith('TriShape') and b.get('skin', -1) >= 0):
            raise ValueError('%s is a %s (old, skinned or face-moved shapes are not stretched).' % (b.get('name') or t, t))
        if not even and any(abs(b['R'][a][c] - (a == c)) > 1e-4 for a in range(3) for c in range(3)):
            raise ValueError('%s is turned: only an even stretch (one number) keeps it whole.' % (b.get('name') or t))
        r = nif.Reader(data, n.offsets[i])
        r.i32(); r.many('i', r.u32()); r.i32(); r.u32()     # name, extra data, controller, flags
        if i:                                               # (the root stays where the game puts it)
            struct.pack_into('<3f', out, r.p, *[b['t'][k] * s[k] for k in range(3)])
        r.many('f', 13); r.i32()                            # translation, rotation, scale, collision
        if not t.endswith('TriShape'):
            continue
        sph = r.p
        cx, cy, cz, rad = r.many('f', 4)
        struct.pack_into('<4f', out, sph, cx * s[0], cy * s[1], cz * s[2], rad * max(s))
        r.i32(); r.i32(); r.i32()                           # skin, shader, alpha
        desc = r.u64()
        r.u16(); nv = r.u16(); size = r.u32()               # triangles, vertices, data size
        if not size or not (desc >> 44) & nif.VF_VERTEX:
            continue
        stride = (desc & 0xF) * 4
        for k in range(nv):
            p = r.p + k * stride
            x, y, z = struct.unpack_from('<3f', data, p)
            struct.pack_into('<3f', out, p, x * s[0], y * s[1], z * s[2])
    return bytes(out)


def vary_mesh(data, v):
    """A mesh's bytes varied (vary.py) by {seed, bend, twist, wave, taper, lean, noise}; (bytes, what the seed chose)."""
    import vary as _vary
    if not isinstance(v, dict):
        raise ValueError('vary is {seed, bend, twist, wave, taper, lean, noise}.')
    v = dict(v)
    seed = v.pop('seed', 1)
    bad = sorted(set(v) - set(_vary.LIMITS))
    if bad:
        raise ValueError('vary has no %s (it takes seed, %s).' % (', '.join(bad), ', '.join(_vary.LIMITS)))
    try:
        return _vary.vary(data, int(seed), **v)
    except (TypeError, ValueError) as e:
        raise ValueError(str(e))


def x_vary_model(agent, game_model=None, nif=None, count=4, seed=1, name=None, bend=None, twist=None, wave=None,
                 taper=None, lean=None, noise=None, retexture_map=None, key=None):
    """(see TOOLS)"""
    count = int(count or 1)
    if not 1 <= count <= 16:
        raise ValueError('count is 1 to 16.')
    amounts = {k: v for k, v in dict(bend=bend, twist=twist, wave=wave, taper=taper, lean=lean, noise=noise).items()
               if v is not None}
    if key:                         # (a record: a family as Tools > Vary keeps one, records and recipe, one Undo)
        import varyserve
        srv = agent.srv
        with srv._lock:
            src = varyserve.source(key)
            got = varyserve.keep({'key': key, 'family': name or re.sub(r'\d+$', '', src.get('edid') or 'Variant'),
                                  'members': [{'seed': int(seed) + k, 'amounts': amounts or src['preset']}
                                              for k in range(count)]})
            srv.keep_recovery()
        return {'family': got['family'], 'made': got['made'], 'recipe': got['recipe'],
                'use': 'Records made (key, edid): place them mixed, turned and scaled; Tools > Vary > Families shows '
                       'the family to the user.'}
    base = name or os.path.splitext(os.path.basename((game_model or nif or 'Model').replace('\\', '/')))[0]
    made = []
    for k in range(count):
        got = x_import_model(agent, nif=nif, game_model=game_model, name='%s%02d' % (base, k + 1),
                             retexture_map=retexture_map, vary=dict(amounts, seed=int(seed) + k))
        made.append({'model': got['model'], 'varied': got.get('varied')})
    return {'models': made, 'use': 'Each is a model path for a record\'s MODL: new_record from the mesh\'s own record '
            'with set {"MODL": path}, one record a variant; place them mixed, turned and scaled.'}


def _plugin_folder(srv):
    import assets
    plugin = srv.ACTIVE or srv.NEW_NAME
    if not plugin:
        raise ValueError('Start a plugin first (the user: File > New plugin...).')
    return assets.safe_stem(os.path.splitext(plugin)[0])


def _stage_textures(srv, files):
    """[(path under Data, bytes)] kept like imported textures (one Undo when apply)."""
    import assets
    for rel, b in files:
        assets._stage(rel, b)
    have = dict(srv.ED.meta.get('$assets') or {})
    have.update({assets.norm(rel): True for rel, _b in files})
    return have


def x_import_texture(agent, file, name=None, seamless=False, normal_map=False):
    srv = agent.srv
    import assets
    data = _read(file, 'file')
    stem = assets.safe_stem(name or os.path.basename(file))
    if seamless or normal_map:
        import modelimport
        with srv._lock:
            folder = _plugin_folder(srv)
        got = modelimport.keep_texture(data, folder, stem, bool(seamless), bool(normal_map))
        got.pop('edits', None)
        got['use'] = 'Give this path to a texture set (TXST), to retexture in import_model, or to import_model\'s texture.'
        return got
    b = to_dds(data, os.path.basename(file))            # (outside the lock: a big picture takes a while)
    with srv._lock:
        folder = _plugin_folder(srv)
        rel = 'textures\\%s\\%s.dds' % (folder, stem)
        have = _stage_textures(srv, [(rel, b)])
        srv.ED.apply('Import ' + stem + '.dds', {'$assets': have})
        srv.keep_recovery()
    return {'texture': rel, 'bytes': len(b),
            'use': 'Give this path to a texture set (TXST) or to retexture in import_model.'}


def png_bytes(w, h, rgba):
    """An RGBA picture (rows from the top) as PNG bytes (8 bits a channel, rows unfiltered)."""
    raw = bytearray()
    row = w * 4
    for y in range(h):
        raw.append(0)
        raw += rgba[y * row:(y + 1) * row]

    def chunk(tag, d):
        return struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b''))


def x_game_texture(agent, path, size=1024):
    """(see TOOLS)"""
    import dds
    import home
    srv = agent.srv
    rel = _tex_norm(path)
    if not rel.endswith('.dds'):
        rel += '.dds'
    with srv._lock:
        try:
            data = srv.GD.read_file(rel)
        except (FileNotFoundError, OSError, KeyError):
            raise ValueError('The game has no %s.' % rel)
    size = max(16, min(4096, int(size or 1024)))
    h0, w0 = struct.unpack_from('<II', data, 12) if data[:4] == b'DDS ' and len(data) >= 20 else (0, 0)
    got = dds.decode(data, min(size, max(w0, h0)) if w0 else size)
    if not got:
        raise ValueError('%s is a kind of texture Skyforge can\'t read.' % rel)
    w, h, px = got
    folder = os.path.join(home.HOME, 'pictures', 'textures')
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, os.path.splitext(os.path.basename(rel))[0] + '.png')
    with open(out, 'wb') as f:
        f.write(png_bytes(w, h, px))
    small = dds.decode(data, 256) or got
    return {'file': out, 'texture': rel, 'width': w, 'height': h, 'game_size': [w0, h0],
            'see_through': any(a < 255 for a in px[3::4]),
            'use': 'Repaint it (keep its size and layout: the mesh\'s corners point into it), then import_model '
                   'retexture_map {"%s": "<your .png>"}.' % rel,
            '_image': base64.b64encode(png_bytes(*small)).decode('ascii')}


def x_import_model(agent, nif=None, game_model=None, textures=None, retexture_map=None, name=None, glow_map=None,
                   glow_colour=None, glow_strength=None, fx_colour=None, stretch=None, vary=None, glb=None, height=None,
                   triangles=None, stray=None, texture=None, picture=None, seamless=None, repeat=None,
                   picture_size=None, solids=None, material=None, turn=None, record=True, try_only=False,
                   crevices=None, texture_strength=None, fit=None, record_kind=None):
    """(see TOOLS)"""
    srv = agent.srv
    import assets
    if glb:
        return _import_glb(srv, glb, name, height, triangles, stray, texture, picture, seamless, repeat, picture_size,
                           solids, material, turn, record, try_only, crevices, texture_strength, fit, record_kind)
    if fit or record_kind:
        raise ValueError('fit and record_kind go with glb (a model made game-ready here) or make_model.')
    if bool(nif) == bool(game_model):
        raise ValueError('Give either nif (a .nif file on this PC) or game_model (a mesh the game has, e.g. '
                         'meshes\\clutter\\goblet01.nif).')
    if nif:
        data, nm = _read(nif, 'nif'), os.path.basename(nif)
    else:
        gm = game_model.replace('/', '\\').lstrip('\\')
        if not gm.lower().startswith('meshes\\'):
            gm = 'meshes\\' + gm
        with srv._lock:
            try:
                data = srv.GD.read_file(gm)
            except (FileNotFoundError, OSError, KeyError):
                raise ValueError('The game has no %s (search with skyforge_api GET /api/meshes?q=...).' % gm)
        nm = os.path.basename(gm)
    extra, new_tex, changed = [], {}, 0
    folder = None
    if retexture_map or glow_map or fx_colour:
        with srv._lock:
            folder = _plugin_folder(srv)

        def stage(src):
            b = to_dds(_read(src, 'texture'), os.path.basename(src))
            rel = 'textures\\%s\\%s.dds' % (folder, assets.safe_stem(os.path.basename(src)))
            if rel in new_tex and new_tex[rel] != b:
                raise ValueError('Two different pictures are both named %s: name them apart.' % os.path.basename(src))
            new_tex[rel] = b
            return rel
        mapping = {old: stage(src) for old, src in (retexture_map or {}).items()}
        rgb = [float(x) for x in (glow_colour or (1.0, 1.0, 1.0))][:3]
        if len(rgb) != 3 or not all(0 <= x <= 1 for x in rgb):
            raise ValueError('glow_colour is [red, green, blue], each 0 to 1.')
        glow = {old: (stage(src), rgb, float(glow_strength if glow_strength is not None else 1.0))
                for old, src in (glow_map or {}).items()}
        fx = {}
        for old, v in (fx_colour or {}).items():
            v = [float(x) for x in (v or [])]
            if len(v) not in (3, 4) or not all(0 <= x <= 1 for x in v[:3]):
                raise ValueError('fx_colour is {effect texture: [red, green, blue] each 0 to 1, optionally a strength}.')
            fx[old] = (v[:3], v[3] if len(v) == 4 else 1.0)
        data, changed = retexture(data, mapping, glow, fx)
        if not changed and not fx:
            raise ValueError('None of those textures is in the mesh. Its textures: %s' % assets.textures_named(data))
    if stretch is not None:
        data = stretch_mesh(data, stretch)
    varied = None
    if vary:
        data, varied = vary_mesh(data, vary)
    for t in textures or []:
        extra.append({'name': os.path.basename(t), 'data': base64.b64encode(to_dds(_read(t, 'texture'), t)).decode('ascii')})
    nm = (name or os.path.splitext(nm)[0]) + '.nif'
    with srv._lock:
        if new_tex:
            have = _stage_textures(srv, list(new_tex.items()))
            srv.ED.meta['$assets'] = have          # (laid in with the model's own Undo below)
        got = srv.model_import({'name': nm, 'data': base64.b64encode(data).decode('ascii'), 'textures': extra})
        srv.keep_recovery()
    got.pop('edits', None)
    got['retextured'] = changed
    if varied:
        got['varied'] = varied
    got['use'] = ('Set it as a record\'s model: edit_record {key, set: {"MODL": "%s"}} (get_record shows the model '
                  'field\'s path), or new_record from a similar record with that set.' % got['model'])
    return got


def _import_glb(srv, path, name, height, triangles, stray, texture, picture, seamless, repeat, picture_size, solids,
                material, turn, record, try_only, crevices=None, texture_strength=None, fit=None, record_kind=None):
    """import_model glb=...: a .glb / .gltf (an AI tool's picture-to-3D model, Blender's) or a .nif made game-ready
    as Model Maker › Import does (modelimport.py), outside the server's lock but for the change itself."""
    import modelimport
    if not os.path.isfile(path):
        raise ValueError('glb: no such file (%s).' % path)
    with srv._lock:
        got = modelimport.open_model({'path': path})
    sug = got['suggest']
    body = {'height': height if height is not None else sug['height'], 'budget': triangles or sug['budget'],
            'thin': stray if stray is not None else sug['thin'], 'turn': turn or 0,
            'texture': texture if texture else ('own' if got['own_look'] else ''),
            'seamless': seamless if seamless is not None else True, 'tex_units': repeat or sug['tex_units'],
            'size': picture_size or sug['size'], 'hulls': solids if solids is not None else sug['hulls'],
            'material': material or sug['material'], 'record': record, 'name': name,
            'crevices': crevices if crevices is not None else sug['crevices'],
            'tex_strength': texture_strength if texture_strength is not None else sug['tex_strength'],
            'fit': fit, 'record_kind': record_kind}
    if picture:
        body['picture'] = _read(picture, 'picture')
    src = modelimport._source(got['token'])
    info = {k: got[k] for k in ('tris', 'points', 'pieces', 'uv', 'own_look', 'pictures', 'size', 'generator')}
    if try_only:
        r = modelimport.run(src, modelimport._opts(body), preview=True)
        return {'source': info, 'triangles': [r['before'], r['cleaned'], r['after']], 'solids': len(r['solids']),
                'look': r['look'], 'normal_map': r['normal'], 'dropped': r['note'], 'times': r['times'],
                'use': 'Call again without try_only and with name to keep it.'}
    if not name:
        raise ValueError('Give name (letters and digits, e.g. MarshTotem01): the mesh is meshes\\<plugin>\\<name>.nif.')
    r = modelimport.make_now(src, body)
    r.pop('edits', None)
    r['source'] = info
    r['use'] = ('Place it with place_objects (base %s); imported again under the same name, the mesh is replaced and '
                'what is placed shows the new one.' % r['key'] if r.get('key') else
                'Set it as a record\'s model: edit_record {key, set: {"MODL": "%s"}}.' % r['model'])
    return r


def x_make_model(agent, kind=None, params=None, textures=None, name=None, record=True, try_only=False, parts=None,
                 dirt=None, sculpt=None, uv=None, fit=None, record_kind=None):
    """(see TOOLS)"""
    import modelkinds
    import modelserve
    srv = agent.srv
    if not kind and not parts:
        return {'kinds': [{'kind': k['id'], 'for': k['for'],
                           'params': {p['id']: '%s (%s to %s%s)' % (p['value'], p['min'], p['max'], ', ' + p['unit'] if p['unit'] else '')
                                      for p in k['params']},
                           'textures': {t['id']: t['value'] for t in k['textures']}} for k in modelkinds.kinds()],
                'brushes': list(modelkinds.BRUSHES),
                'use': 'Call again with kind, params (only the ones to change), name; or parts for several together.'}
    recipe = {'parts': parts or [{'kind': kind, 'params': params, 'textures': textures, 'uv': uv}],
              'dirt': dirt or {}, 'steps': sculpt or [], 'fit': fit}
    with srv._lock:
        if try_only:
            got = modelserve.preview(recipe)
            return {k: got[k] for k in ('tris', 'parts', 'solids', 'bytes', 'bounds', 'boxes', 'check', 'missing', 'recipe')}
        if not name:
            raise ValueError('Give name (letters and digits, e.g. MarshHut01): the mesh is meshes\\<plugin>\\<name>.nif.')
        got = modelserve.make(dict(recipe, name=name, record=record, record_kind=record_kind))
        srv.keep_recovery()
    got.pop('edits', None)
    got['use'] = ('Place it with place_objects (base %s); made again under the same name, the mesh is replaced and '
                  'what is placed shows the new one.' % got['key'] if got.get('key') else
                  'Set it as a record\'s model: edit_record {key, set: {"MODL": "%s"}}.' % got['model'])
    return got


def x_import_sound(agent, file, edid=None, kind='sound', loop=False, marker=False):
    srv = agent.srv
    data = _read(file, 'file')
    with srv._lock:
        got = srv.sound_import({'kind': kind, 'name': os.path.basename(file), 'data': base64.b64encode(data).decode('ascii'),
                                'edid': edid, 'loop': bool(loop), 'marker': bool(marker)})
        srv.keep_recovery()
    got.pop('edits', None)
    return got


def x_voice_line(agent, info, n=1, speak=False, file=None, remove=False, vt=None):
    srv = agent.srv
    body = {'info': info, 'n': int(n or 1)}
    if vt:
        body['vt'] = vt
    if remove:
        body['remove'] = True
    elif file:
        ext = os.path.splitext(file)[1].lower().lstrip('.')
        if ext not in ('wav', 'fuz', 'xwm'):
            raise ValueError('A voice file is a .wav (16-bit PCM), .fuz or .xwm.')
        body[ext] = base64.b64encode(_read(file, 'file')).decode('ascii')
    elif speak:
        body['speak'] = True
    else:
        raise ValueError('Say how: speak (Windows\' own voice), file (a recording on this PC) or remove.')
    with srv._lock:
        got = srv.voice_set(body)
        srv.keep_recovery()
    got.pop('edits', None)
    return dict(got, note='Save writes the voice where the game looks, with its lip file when the Creation Kit\'s '
                          'tools are installed.')


# ------------------------------------------------------------------ the parts of a mod
def x_quest_flow(agent, quest=None, new_title=None, edid=None):
    srv = agent.srv
    with srv._lock:
        if new_title:
            got = srv.flowserve.flow_new({'title': new_title, 'edid': edid or ''})
            got.pop('edits', None)
            got['note'] = 'A new quest that starts with the game. Change it with set_quest_flow.'
            return got
        if quest:
            return srv.flowserve.flow_get({'key': quest})
        return {'quests': srv.flowserve.flow_list({})}


def x_set_quest_flow(agent, quest, flow, label=None):
    srv = agent.srv
    with srv._lock:
        got = srv.flowserve.flow_set({'key': quest, 'flow': flow, 'label': label or 'Quest flow'})
        srv.keep_recovery()
        now = srv.flowserve.flow_get({'key': quest})
    return {'flow': now['flow'], 'problems': now['problems']}


def x_person_dialogue(agent, npc):
    with agent.srv._lock:
        return agent.srv.npc_dialogue(npc)


def x_add_dialogue(agent, npc, says, player=None, greeting=False, topic=None):
    srv = agent.srv
    with srv._lock:
        if greeting:
            got = srv.dialogue_greeting({'npc': npc, 'says': says})
        else:
            if not player and not topic:
                raise ValueError('Say what the player says (player), or give a topic to answer in.')
            body = {'npc': npc, 'says': says}
            if player:
                body['player'] = player
            if topic:
                body['topic'] = topic
            got = srv.dialogue_add(body)
        srv.keep_recovery()
    got = dict(got)
    got.pop('edits', None)
    got['next'] = 'person_dialogue lists the line with its info key; voice_line gives it a voice.'
    return got


def x_edit_dialogue_line(agent, info, text, n=1):
    srv = agent.srv
    with srv._lock:
        got = srv.dialogue_line({'info': info, 'text': text, 'n': int(n or 1)})
        srv.keep_recovery()
    got = dict(got)
    got.pop('edits', None)
    return got


def x_thing_properties(agent, ref):
    srv = agent.srv
    with srv._lock:
        return {'properties': srv.ref_props(ref), 'card': srv.card(ref)}


def x_set_thing_properties(agent, refs, set):
    srv = agent.srv
    with srv._lock:
        got = srv.ref_props_set({'keys': list(refs), 'set': set})
        srv.keep_recovery()
    agent.shown = list(refs)
    got = dict(got)
    got.pop('edits', None)
    return got


def x_furnish_room(agent, x, y, z, place=None, kind=None, fullness='normal', seed=0, owner=None, navmesh=False):
    srv = agent.srv
    _survey_ready()
    with srv._lock:
        cell = agent._place(place)
        if not kind:
            kind = srv.furnish_kinds(cell, [float(x), float(y), float(z)]).get('suggested')
        body = {'cell': cell, 'point': [float(x), float(y), float(z)], 'fullness': fullness, 'seed': int(seed or 0),
                'navmesh': bool(navmesh)}
        if kind:
            body['kind'] = kind
        if owner:
            body['owner'] = owner
        got = srv.furnish_room(body)
        srv.keep_recovery()
    agent.shown = list(got.get('keys') or [])[:60]
    got = dict(got)
    got.pop('edits', None)
    got['keys'] = len(got.get('keys') or [])
    return got


def x_dress_thing(agent, key, place=None, seed=0):
    srv = agent.srv
    with srv._lock:
        cell = agent._place(place)
        got = srv.dress({'cell': cell, 'key': key, 'seed': int(seed or 0)})
        srv.keep_recovery()
    agent.shown = list(got.get('keys') or [])[:60]
    got = dict(got)
    got.pop('edits', None)
    got['keys'] = len(got.get('keys') or [])
    return got


def _door_near(agent, cell, at):
    """The door placed in a new place nearest a point (build_house / build_dungeon give the way in as a point; an agent
    wants the door's key for link_doors)."""
    srv = getattr(agent, 'srv', None)
    if srv is None or not cell:
        return None
    best = None
    with srv._lock:
        for k, st in srv.ED.new.items():
            if not st or st.get('cell') != cell or not isinstance(st.get('base'), str) or st['base'].startswith('+'):
                continue
            try:
                tag = srv.GD.forms[srv.GD.from_key(st['base'])][1].tag
            except (KeyError, ValueError):
                continue
            if tag != 'DOOR':
                continue
            d = sum((a - b) ** 2 for a, b in zip(st['p'][:3], at[:3])) if at else 0
            if best is None or d < best[0]:
                best = (d, k, st['base'])
    return {'key': best[1], 'base': best[2]} if best else None


SURVEY_WAIT = 120          # (seconds a tool waits for Learn from the game before answering with how long is left)


def _mins(secs):
    return '~%d min left' % max(1, round(secs / 60)) if secs else 'working out how long'


def _survey_says(st):
    return 'Learn from the game %s/%s · %s' % (st.get('done') or 0, st.get('total') or '?', _mins(st.get('left')))


def _survey_ready(what='Furnishing'):
    """Skyforge's learning of the game's rooms (World › Learn from the game), started and waited for: furnishing
    needs it. Once a load order (tens of minutes on a big one), then kept. Waited for SURVEY_WAIT at most: past that
    the tool answers with how far it is (the owner, 9 Dec 2026: an agent's build_dungeon sat 'working 489 s' with
    nothing saying why), so the agent can tell the user and build without furnishing meanwhile. Raises before
    anything is made."""
    st = _http('GET', '/api/survey')
    if st.get('state') == 'ready':
        return
    if st.get('state') != 'running':
        _http('POST', '/api/survey', body={})
    try:
        st = _wait('/api/survey', lambda x: x.get('state') == 'ready', 'Learning how the game furnishes rooms',
                   limit=SURVEY_WAIT, says=_survey_says, give_up=True)
    finally:
        _note_wait(None)
    if st.get('state') != 'ready':
        raise ValueError('%s waits for Learn from the game, which is measuring the game\'s interiors: %s (once per '
                         'load order, then kept). Nothing was made. Tell the user, and either build it now without '
                         'furnishing (build_dungeon contents "empty"; furnish_room its rooms later) or call again when '
                         'it is done.' % (what, _survey_says(st)))


def _note_wait(text):
    import mcpserver
    mcpserver.note_wait(text)


def _name_seed(seed, name):
    """The seed asked for, else one from the name: agents never pass one, and seed 0 built the same game house
    (Ysolda's) for every small home: the owner, 9 Dec 2026, "do all cottages end up looking the same?". The same name
    keeps the same pick, so building again is repeatable."""
    if seed:
        return int(seed)
    return zlib.crc32(str(name or '').strip().lower().encode('utf-8')) % 997 if name else 0


# (words agents use for a house's look that are no style's name: both models asked for "Farmhouse", 9 Dec 2026)
HOUSE_WORDS = {'farmhouse': 'whiterun', 'farm': 'whiterun', 'cottage': 'whiterun', 'shack': 'whiterun', 'cabin': 'whiterun',
               'wood': 'whiterun', 'timber': 'whiterun', 'riverwood': 'whiterun', 'nordic': 'windhelm', 'stone': 'windhelm',
               'imperial': 'solitude', 'dwemer': 'markarth', 'dwarven': 'markarth', 'orc': 'orc', 'swamp': 'riften'}


def _style(kits, style, what='dungeon'):
    """A style by its id or its label, any case, or a word of it ('Nordic tomb', 'nordic'; for houses 'windhelm' or
    'Nordic stone'). None: the first."""
    if style is None:
        return kits[0]['id'] if kits else None
    want = str(style).strip().lower()
    if what == 'house' and not any(want in (str(k.get('id', '')) + ' ' + str(k.get('label', ''))).lower() for k in kits):
        want = HOUSE_WORDS.get(want, want)
    for k in kits:
        if want in (str(k.get('id', '')).lower(), str(k.get('label', '')).lower()):
            return k['id']
    for k in kits:
        if want in str(k.get('label', '')).lower() or want in str(k.get('id', '')).lower():
            return k['id']
    raise ValueError('No %s style "%s". The styles: %s. Give one of these names (a word of it is enough).' % (
        what, style, ', '.join(str(k.get('label')) for k in kits)))


def _wait(route, ready, what, limit=600, says=None, give_up=False):
    """Ask route until ready; says(status) -> the line the Agent activity row and Agent chat show meanwhile
    ('waiting for …'); give_up: past limit, the last status is returned instead of a refusal."""
    t0 = time.time()
    try:
        while True:
            st = _http('GET', route)
            if ready(st):
                return st
            if st.get('state') == 'error':
                raise ValueError(st.get('error') or st.get('what') or what + ' failed.')
            _note_wait('waiting for ' + (says(st) if says else '%s%s' % (what, ' · ' + st['what'] if st.get('what') else '')))
            if time.time() - t0 > limit:
                if give_up:
                    return st
                raise ValueError('%s is taking too long (%s): try again in a minute.' % (what, st.get('what') or st.get('state')))
            time.sleep(1.5)
    finally:
        _note_wait(None)


def x_check_dungeon_style(agent, style, piece=None):
    st = _http('GET', '/api/dungeon')
    if st.get('state') != 'ready':
        _http('POST', '/api/dungeon/learn', body={})
        st = _wait('/api/dungeon', lambda s: s.get('state') == 'ready', 'Learning the game\'s dungeons', limit=900)
    own = [k for k in st.get('kits') or [] if k.get('own')]
    if not own:
        raise ValueError('No dungeon style of your own is there: a style file goes in Data\\Skyforge\\DungeonStyles\\ '
                         '(or dungeon-styles in Skyforge\'s home folder). Help > Making a dungeon style of your own.')
    q = {'style': _style(own, style, 'dungeon style of your own')}
    if piece:
        q['piece'] = piece
    got = _http('GET', '/api/dungeon/style_check', query=q)
    for t in got.get('twins') or ():
        m = t.pop('measured', None) or {}
        if not t['ok']:
            t['openings'] = m.get('openings')
    return got


def _water_note(agent, got):
    """A new interior copies its look from a game cell, its water level too (Black Marsh's Xi-Tsei Shrine, 11 Dec
    2026: copied from a flooded cave, its lower room would have been under water). Says so when the copy has water."""
    key = got.get('key')
    if not key:
        return
    try:
        import cellprops
        p = cellprops.current(agent.srv.GD, agent.srv.ED, key)
    except Exception:
        return
    if p.get('has_water') and p.get('water') is not None:
        got['water'] = round(p['water'], 1)
        got['water_note'] = ('This interior has water at height %.0f, copied with its look. If its floors are below that '
                             'they are under water: before generate_navmesh, switch it off with skyforge_api POST /api/cell/props '
                             '{"id": "<key>", "props": {"has_water": false}} (or set "water" to a height under the floors).' % p['water'])


def x_build_house(agent, name, kit=None, size='medium', kind='home', seed=0, furnish=True, home=False, navmesh=True,
                  edid=None):
    st = _http('GET', '/api/house')
    if st.get('state') != 'ready':
        _http('POST', '/api/house/learn', body={})
        st = _wait('/api/house', lambda s: s.get('state') == 'ready', 'Listing the game\'s houses')
    kits = st.get('kits') or []
    # (a local model asked for kit "nordic" and was told only that no houses were built from it; it built a Whiterun
    # house, then a second one, 5 Dec 2026: a word of a style's name finds it, and a miss lists them)
    kit = _style(kits, kit, 'house')
    plan = _http('POST', '/api/house/plan', body={'kit': kit, 'size': size, 'kind': kind, 'seed': _name_seed(seed, name)})
    if plan.get('state') != 'ready':
        plan = _wait('/api/house/plan', lambda s: s.get('state') == 'ready', 'Choosing a house')
    got = _http('POST', '/api/house', body={'job': plan['id'], 'name': name, 'furnish': bool(furnish), 'home': bool(home),
                                            'navmesh': bool(navmesh), 'edid': edid or ''})
    agent.cell = got.get('key') or agent.cell
    got.pop('edits', None)
    got['from'] = (plan.get('preview') or {}).get('name')
    got['styles'] = kits
    got['door'] = _door_near(agent, got.get('key'), got.get('entrance'))
    _water_note(agent, got)
    if got.get('navmesh'):
        got['navmesh_note'] = 'After link_doors, generate_navmesh again (or NavMesh › Finalize) so the door is on it.'
    return got


def x_check_interior(agent, place=None, holes=True):
    cell = place or agent.cell
    if not cell:
        raise ValueError("Name the place (an interior's key): open_place or find_places gives it.")
    return _http('GET', '/api/inside/check', query={'cell': cell, 'holes': '1' if holes else '0'})


def x_ease_road(agent, line=None, points=None, world=None, max_deg=None, width=None, preview=False):
    import roadease
    srv = agent.srv
    with srv._lock:
        w = _world_of(agent, world) if (world or not line) else None
        return roadease.ease({'line': line, 'points': points, 'world': w, 'max_deg': max_deg, 'width': width,
                              'preview': bool(preview)})


def x_remove_building(agent, key, world=None, ground=True, preview=False):
    import buildremove
    srv = agent.srv
    with srv._lock:
        if preview:
            return buildremove.building_whole({'key': key, 'world': world})
        got = buildremove.building_remove({'key': key, 'world': world, 'ground': ground})
        got.pop('edits', None)
        return got


def x_find_holes(agent, place=None):
    cell = place or agent.cell
    if not cell:
        raise ValueError("Name the place (an interior's key): open_place or find_places gives it.")
    got = _http('GET', '/api/dungeon/holes', query={'cell': cell})
    hs = got.get('holes') or []
    # (a few to look at, not hundreds of looks: the first 40, and how many in all)
    got['holes'] = hs[:40]
    got['found'] = len(hs)
    return got


def x_build_dungeon(agent, name, style=None, size='medium', seed=0, contents='furnish', options=None, edid=None,
                    into=None):
    st = _http('GET', '/api/dungeon')
    if st.get('state') != 'ready':
        _http('POST', '/api/dungeon/learn', body={})
        st = _wait('/api/dungeon', lambda s: s.get('state') == 'ready', 'Learning the game\'s dungeons', limit=900)
    kits = st.get('kits') or []
    style = _style(kits, style)
    if contents == 'furnish':
        _survey_ready('Furnishing the dungeon')   # (without it every room came back unfurnished, "furnished": 0)
    body = dict(options or {}, style=style, size=size, seed=_name_seed(seed, name), contents=contents)
    plan = _http('POST', '/api/dungeon/plan', body=body)
    # (wait for THIS layout: right after the POST the status can still be the last one's 'ready', and its layout
    # was built again whatever seed or options were asked: a coding agent's ice cave came out the same twice)
    want = plan.get('id')
    plan = _wait('/api/dungeon/plan', lambda s: s.get('state') == 'ready' and (want is None or s.get('id') == want),
                 'Laying out the dungeon', limit=900)
    got = _http('POST', '/api/dungeon', body={'job': plan.get('id'), 'name': name, 'contents': contents,
                                              'edid': edid or '', 'into': into or None})
    agent.cell = got.get('key') or agent.cell
    got.pop('edits', None)
    got['styles'] = kits
    got['door'] = _door_near(agent, got.get('key'), got.get('entrance'))
    _water_note(agent, got)
    return got


def _world_of(agent, world):
    """The worldspace key: as given, else the open outdoor place's."""
    srv = agent.srv
    if world:
        return _world_key(srv, world)
    cell = agent.cell
    if cell and cell.startswith('+C') and '|' in cell:
        return cell.split('|')[0]
    if cell and not cell.startswith('+'):
        fid = srv.GD.from_key(cell)
        w = srv.GD.ext_cells.get(fid)
        if w:
            return srv.GD.key(w)
    if getattr(agent, 'last_world', None):      # (the world find_spot just looked at: ground_at was refused after it)
        return agent.last_world
    raise ValueError('Give world (e.g. "Skyrim.esm:00003C" for Skyrim), or open an outdoor place first.')


def _world_key(srv, world):
    """A worldspace as given: its key, its editor ID ('Tamriel'), or the key of one of its cells; anything else said
    plainly (a local model passed a cell's key, then 'Tamriel', then a key that isn't a world, was answered "no ground"
    or a Python error, and gave up on ground heights, 5 Dec 2026)."""
    w = str(world).strip()
    if w.startswith('+C'):                  # (a place of the plugin's own: a world, a cell of it, or an interior)
        base = w.split('|')[0]
        if (srv.ED.places.get(base) or {}).get('kind') == 'world':
            return base
        raise ValueError('%s is an interior: it has no ground. Give an outdoor cell or a worldspace.' % w)
    gd = srv.GD
    if ':' not in w:
        low = w.lower()
        for fid, (_i, rec) in gd.forms.items():
            if rec.tag == 'WRLD' and (gd.edid(fid) or '').lower() == low:
                return gd.key(fid)
        raise ValueError('There is no worldspace called %s. Give its editor ID (Tamriel, Solstheim...), its key '
                         '(Skyrim.esm:00003C is Tamriel) or the key of one of its cells.' % w)
    try:
        fid = gd.from_key(w)
        tag = gd.forms[fid][1].tag
    except (KeyError, ValueError, IndexError):
        raise ValueError('%s is not a record of the load order. A world is its editor ID (Tamriel), its key '
                         '(Skyrim.esm:00003C) or the key of one of its cells.' % w)
    if tag == 'WRLD':
        return w
    if tag == 'CELL':
        owner = gd.ext_cells.get(fid)
        if owner:
            return gd.key(owner)
        raise ValueError('%s is an interior: it has no ground. Give an outdoor cell or a worldspace.' % w)
    raise ValueError('%s is a %s, not a worldspace. A world is its editor ID (Tamriel), its key (Skyrim.esm:00003C) or '
                     'the key of one of its cells.' % (w, tag))


ROADISH = ('road', 'path', 'bridge', 'trigger', 'marker')


def x_ground_at(agent, points, world=None, things=False):
    """The ground's height (unsaved ground edits counted) and the water's at each [x, y]; things: what stands within
    400 (roads, triggers and markers first), so a hill or a house doesn't land on a road."""
    import navgame
    srv = agent.srv
    pts = [(float(p[0]), float(p[1])) for p in (points or [])][:200]
    if not pts:
        raise ValueError('Give points: [[x, y], ...].')
    with srv._lock:
        world = _world_of(agent, world)
        size = srv.GD.CELL_SIZE
        want = sorted({(int(x // size), int(y // size)) for x, y in pts})
        cells = {}
        for i in range(0, len(want), 64):
            for c in srv.world_cells(world, want[i:i + 64], things=bool(things)):
                cells[(c['x'], c['y'])] = c
        out = []
        for x, y in pts:
            cx, cy = int(x // size), int(y // size)
            c = cells.get((cx, cy)) or {}
            row = {'x': x, 'y': y, 'cell': [cx, cy]}
            land = c.get('land')
            row['ground'] = round(navgame.ground_at(land['h'], cx * size, cy * size, x, y, size), 1) if land else None
            row['water'] = c.get('water')
            if things:
                near = []
                for t in c.get('things') or []:
                    tp = t.get('p') or [0, 0, 0]
                    d = ((tp[0] - x) ** 2 + (tp[1] - y) ** 2) ** 0.5
                    if d <= 400:
                        label = t.get('base') or t.get('name') or t.get('bkey') or ''
                        near.append({'ref': t.get('key'), 'base': t.get('bkey'), 'what': label, 'd': round(d),
                                     'z': round(tp[2], 1)})
                near.sort(key=lambda r: (not any(w in str(r['what']).lower() for w in ROADISH), r['d']))
                row['near'] = near[:12]
            out.append(row)
    return {'world': world, 'points': out}


DIRS8 = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']


def x_where_is(agent, name, world=None):
    """A named place outside in plain geography (the agent bench, 10 Dec 2026: "across the river east of Riverwood"
    cost a local model 25 minutes of look_around and ground_at, never building): its map marker, the doors into its
    buildings by what they lead to, and round its middle, each of eight directions: where water starts and the first
    dry ground beyond it."""
    import outside
    import refinfo
    srv = agent.srv
    want = str(name or '').strip().lower()
    if not want:
        raise ValueError('Give a place\'s name, e.g. "Riverwood".')
    with srv._lock:
        gd = srv.GD
        worlds = [_world_of(agent, world)] if world else (
            ['Skyrim.esm:00003C'] + [gd.key(w) for w in gd.worlds() if gd.key(w) != 'Skyrim.esm:00003C']
            if hasattr(gd, 'worlds') else ['Skyrim.esm:00003C'])
        hit = None
        for wk in worlds[:12]:
            try:
                ms = outside.markers(gd, gd.from_key(wk))
            except Exception:
                continue
            exact = [m for m in ms if m['name'].lower() == want]
            part = [m for m in ms if want in m['name'].lower()]
            if exact or part:
                hit, world = (exact or part)[0], wk
                break
        if not hit:
            raise ValueError('No map marker is named like %r. find_places finds cells by name.' % name)
        cs = gd.CELL_SIZE
        mx, my = float(hit['p'][0]), float(hit['p'][1])
        cx, cy = int(mx // cs), int(my // cs)
        cells = srv.world_cells(world, [(cx + i, cy + j) for i in (-1, 0, 1) for j in (-1, 0, 1)], things=True)
        doors = []
        for c in cells:
            for t in c.get('things') or []:
                if t.get('type') != 'DOOR' or str(t.get('key', '')).startswith('+'):
                    continue
                tp = t.get('p') or [0, 0, 0]
                if math.hypot(tp[0] - mx, tp[1] - my) > 4000:
                    continue
                try:
                    card = refinfo.ref_card(gd, gd.from_key(t['key']))
                except Exception:
                    continue
                tel = card.get('teleport')
                if tel and tel.get('interior'):
                    doors.append({'leads_to': tel.get('cell_name'), 'door': t['key'],
                                  'x': round(tp[0]), 'y': round(tp[1]), 'z': round(tp[2])})
    mid = (sum(d['x'] for d in doors) / len(doors), sum(d['y'] for d in doors) / len(doors)) if doors else (mx, my)
    reach = max([math.hypot(d['x'] - mid[0], d['y'] - mid[1]) for d in doors] or [0])
    steps = [256 * k for k in range(1, 25)]
    pts = []
    for k in range(8):
        a = math.radians(45 * k)
        pts += [[mid[0] + math.sin(a) * d, mid[1] + math.cos(a) * d] for d in steps]
    got = x_ground_at(agent, pts, world)['points']
    sides = {}
    for k, dname in enumerate(DIRS8):
        row = got[k * len(steps):(k + 1) * len(steps)]
        wet = [p for p in row if p['ground'] is not None and p.get('water') is not None and p['water'] > p['ground'] + 8]
        side = {}
        if wet:
            first = row.index(wet[0])
            side['water_from'] = steps[first]
            after = next((p for p in row[first:] if p['ground'] is not None and
                          (p.get('water') is None or p['water'] <= p['ground'])), None)
            if after:
                side['across'] = {'x': round(after['x']), 'y': round(after['y']), 'ground': after['ground'],
                                  'away': steps[row.index(after)]}
        else:
            side['water_from'] = None
        hi = [p['ground'] for p in row if p['ground'] is not None]
        if hi:
            side['rises'] = round(hi[-1] - hi[0])
        sides[dname] = side
    doors.sort(key=lambda d: d['leads_to'] or '')
    return {'name': hit['name'], 'world': world, 'map_marker': {'x': hit['p'][0], 'y': hit['p'][1], 'z': hit['p'][2]},
            'middle': {'x': round(mid[0]), 'y': round(mid[1])}, 'reaches': round(reach),
            'buildings': doors[:30],
            'round_it': sides,
            'how_to_read': ('round_it: from the middle out to 6,000 in each direction: water_from = how far until water, '
                            'across = the first dry ground beyond it (x, y), rises = how much higher the ground is 6,000 '
                            'out (a slope up = hills or mountains). For a spot there, find_spot round across\'s x, y.')}


def x_find_spot(agent, place=None, x=None, y=None, radius=None, near=None, size=500, world=None):
    """Flat, dry, clear spots for a building outside, ranked: in an outdoor cell (place) or round x, y. near 'water':
    by a river, lake or sea shore (not in it); 'road': by a road. (The agent bench, 9 Dec 2026: "put its door by the
    river" cost a local model 20 minutes of ground_at grids and it never placed the door.)"""
    import math
    import navgame
    srv = agent.srv
    with srv._lock:
        gd = srv.GD
        cs = gd.CELL_SIZE
        if place or (x is None or y is None):
            place = place or agent.cell
            try:
                fid = gd.from_key(place)
                xy = gd.cell_grid(fid) if fid in gd.ext_cells else None
            except Exception:
                xy = None
            if not xy:
                raise ValueError('Give an outdoor cell (find_places, then its key) or x and y in the world.')
            world = world or gd.key(gd.ext_cells[fid])
            x0, y0, x1, y1 = xy[0] * cs, xy[1] * cs, xy[0] * cs + cs, xy[1] * cs + cs
            if near == 'water':                 # (and the cells round it: Riverwood's bank is all road in its own cell)
                x0, y0, x1, y1 = x0 - cs, y0 - cs, x1 + cs, y1 + cs
        else:
            # (never smaller than the building and a step round it: a small radius left no candidate at all and
            # the tool refused three times running, 9 Dec 2026; at most 16 cells round: a whole map is too much
            # for one call)
            r = min(max(float(radius or 2048), float(size) + 384), 16 * cs)
            x0, y0, x1, y1 = float(x) - r, float(y) - r, float(x) + r, float(y) + r
        world = _world_of(agent, world)
        agent.last_world = world                # (what ground_at / plan_picture use next when given no world)
        if place:
            agent.last_place = place
        want = [(cx, cy) for cx in range(int(x0 // cs) - 1, int(x1 // cs) + 1) for cy in range(int(y0 // cs) - 1, int(y1 // cs) + 1)]
        cells = {(c['x'], c['y']): c for c in srv.world_cells(world, want, things=True)}

        def ground(px, py):
            c = cells.get((int(px // cs), int(py // cs))) or {}
            land = c.get('land')
            return (navgame.ground_at(land['h'], (px // cs) * cs, (py // cs) * cs, px, py, cs) if land else None,
                    c.get('water'))
        step = 128
        wet_pts, roads, solid = [], [], []
        gx = x0 - 1024
        while gx <= x1 + 1024:
            gy = y0 - 1024
            while gy <= y1 + 1024:
                g, w = ground(gx, gy)
                if g is not None and w is not None and w > -1e6 and g < w:
                    wet_pts.append((gx, gy))
                gy += step
            gx += step
        for c in cells.values():
            for t in c.get('things') or []:
                tp = t.get('p') or [0, 0, 0]
                what = str(t.get('base') or '').lower()
                if any(k in what for k in ('road', 'path', 'bridge')):
                    roads.append((tp[0], tp[1]))
                elif t.get('type') in ('STAT', 'TREE', 'MSTT', 'DOOR', 'FURN', 'CONT', 'ACTI') and 'marker' not in what:
                    solid.append((tp[0], tp[1]))
        # (other places: map markers, so a new place doesn't crowd an old one (Black Marsh's whole-map search for
        # cliff entrances picked spots far from other places, 11 Dec 2026))
        marks = []
        if near in ('cliff', 'islet'):
            try:
                import outside
                if not str(world).startswith('+C'):
                    marks = [(m['p'][0], m['p'][1], m['name']) for m in outside.markers(gd, gd.from_key(world))
                             if x0 - 4096 <= m['p'][0] <= x1 + 4096 and y0 - 4096 <= m['p'][1] <= y1 + 4096]
            except Exception:
                marks = []
        # (the water's points by 1,024 square: the nearest found from the squares round a spot, not all of them (a
        # 12,000 search had measured every spot against every wet point: 85 s))
        wet_grid = {}
        for px, py in wet_pts:
            wet_grid.setdefault((int(px // 1024), int(py // 1024)), []).append((px, py))

        def _nearest(grid, px, py):
            if not grid:
                return None
            bx, by = int(px // 1024), int(py // 1024)
            for r in range(0, 12):
                found = [(math.hypot(qx - px, qy - py), qx, qy) for i in range(bx - r, bx + r + 1)
                         for j in range(by - r, by + r + 1) if max(abs(i - bx), abs(j - by)) == r
                         for qx, qy in grid.get((i, j), ())]
                if found:
                    # (one ring further can still hold a nearer point: look there too)
                    more = [(math.hypot(qx - px, qy - py), qx, qy) for i in range(bx - r - 1, bx + r + 2)
                            for j in range(by - r - 1, by + r + 2) if max(abs(i - bx), abs(j - by)) == r + 1
                            for qx, qy in grid.get((i, j), ())]
                    return min(found + more)
            return None
        dirs8 = [(math.sin(math.radians(a)), math.cos(math.radians(a))) for a in range(0, 360, 45)]
        dirs16 = [(math.sin(math.radians(a)), math.cos(math.radians(a))) for a in range(0, 360, 22)]
        out = []
        half = float(size)
        # (at least a typical house's reach: Qwen4 asked with a smaller size, and build_outside, which measures the
        # real building, refused the tool's own top pick, 9 Dec 2026)
        road_reach = (max(half, 500.0) + 96) * 1.35 + 24
        n = 5                                   # (a 5 x 5 grid over the footprint: 9 points had read a slope as flat)
        offs = [(-half + 2 * half * i / (n - 1), -half + 2 * half * j / (n - 1)) for i in range(n) for j in range(n)]
        sx = x0 + half
        while sx <= x1 - half + 1:
            sy = y0 + half
            while sy <= y1 - half + 1:
                ring = [ground(sx + dx, sy + dy) for dx, dy in offs]
                hs = [g for g, _w in ring if g is not None]
                if len(hs) >= len(offs) * 0.8:
                    water = ring[len(offs) // 2][1]
                    wet = water is not None and water > -1e6 and min(hs) < water + 24
                    rise = max(hs) - min(hs)
                    busy = sum(1 for px, py in solid if (px - sx) ** 2 + (py - sy) ** 2 < half * half)
                    dw = _nearest(wet_grid, sx, sy)
                    dr = min((math.hypot(px - sx, py - sy), px, py) for px, py in roads) if roads else None
                    # (build_outside levels the ground, so near the water closeness counts more than flatness;
                    # a road inside the levelled area is moved with it: kept well off roads, 9 Dec 2026)
                    score = rise * (0.7 if near == 'water' else 1) + busy * 60 + (4000 if wet else 0)
                    # (the same reach build_outside levels and checks for roads: (radius + 96) x 1.35)
                    if dr and dr[0] < road_reach:
                        score += 600
                    goal = dw if near == 'water' else dr if near == 'road' else None
                    if near in ('water', 'road'):
                        score += 5000 if goal is None else max(0, goal[0] - half - 150)
                    extra = {}
                    if near == 'cliff':
                        # (a cliff rising behind level ground: the way the ground climbs most within 1,024, at least 300
                        # high; the entrance at its foot, facing away from it (Black Marsh's cliff entrances))
                        z0 = sorted(hs)[len(hs) // 2]
                        best_c = None
                        for dx, dy in dirs8:
                            gs = [ground(sx + dx * d, sy + dy * d)[0] for d in (half + 256, half + 512, half + 768)]
                            if any(g is None for g in gs):
                                continue
                            hgt = min(gs[1], gs[2]) - z0
                            if best_c is None or hgt > best_c[0]:
                                best_c = (hgt, dx, dy)
                        if not best_c or best_c[0] < 300:
                            score += 5000
                        else:
                            score -= min(best_c[0], 1500) * 1.5
                            foot = half
                            while foot < half + 1024:
                                g = ground(sx + best_c[1] * foot, sy + best_c[2] * foot)[0]
                                if g is not None and g - z0 > 96:
                                    break
                                foot += 64
                            extra = {'cliff_height': round(best_c[0]),
                                     'entrance_at': {'x': round(sx + best_c[1] * (foot - 32)), 'y': round(sy + best_c[2] * (foot - 32))},
                                     'facing': int(round(math.degrees(math.atan2(-best_c[1], -best_c[2])))) % 360}
                    elif near == 'islet':
                        # (dry ground with water all round: the share of a ring beyond the spot that's under water)
                        ring_w = [ground(sx + dx * (half + 800), sy + dy * (half + 800)) for dx, dy in dirs16]
                        wetn = sum(1 for g, w in ring_w if g is not None and w is not None and w > -1e6 and g < w)
                        share = wetn / len(dirs16)
                        score += (5000 if share < 0.75 else 0) - 2000 * share
                        extra = {'water_round': round(share, 2)}
                        if dw:
                            extra['facing'] = round(math.degrees(math.atan2(dw[1] - sx, dw[2] - sy)) % 360)
                    if marks:
                        mk = min((math.hypot(mx - sx, my - sy), nm) for mx, my, nm in marks)
                        if mk[0] < 2500:
                            score += 800
                            extra['near_place'] = mk[1]
                    row = {'x': round(sx), 'y': round(sy), 'z': round(sorted(hs)[len(hs) // 2], 1),
                           'level_difference': round(rise), 'things_in_the_way': busy}
                    if wet:
                        row['wet'] = True
                    if dw:
                        row['to_water'] = round(dw[0])
                    if dr:
                        row['to_road'] = round(dr[0])
                        if dr[0] < road_reach:
                            row['road_too_close'] = True
                    if goal:
                        # (the side facing the water or road, as build_outside's facing: 0 north, 90 east)
                        row['facing'] = round(math.degrees(math.atan2(goal[1] - sx, goal[2] - sy)) % 360)
                    row.update(extra)
                    out.append((score, row))
                sy += 256
            sx += 256
        out.sort(key=lambda r: r[0])
        best = []
        for _s, row in out:
            if row.get('road_too_close') and near != 'road':
                continue                        # (left out: build_outside refuses to level a road)
            if near in ('cliff', 'islet') and (row.get('wet') or (near == 'islet' and row.get('water_round', 0) < 0.75)
                                               or (near == 'cliff' and not row.get('entrance_at'))):
                continue                        # (in the water, not water all round, no cliff: not what was asked)
            if all(math.hypot(row['x'] - b['x'], row['y'] - b['y']) > size for b in best):
                best.append(row)
            if len(best) >= 5:
                break
    if not best:
        # (an answer, never a refusal: a spot that isn't ideal still says how far from ideal it is)
        return {'world': world, 'spots': [], 'note': 'No ground at all was found here (outside the world?): try another cell.'}
    return {'world': world, 'spots': best,
            'note': 'Best first, already weighed (flatness, things in the way, roads, %s): take the first unless it says '
                    'road_too_close or wet. build_outside levels the ground and clears rocks and plants, so a small '
                    'level_difference is fine. z is the ground; facing (degrees, 0 north, 90 east) points at the %s: give '
                    'it to build_outside as facing and x, y as its middle.' % (near or 'distance', near or 'nearest road')}


# (buildings by their editor IDs, measured on Riverwood: Farmhouse02, FarmInn01, FarmLumbermill01, FarmhouseSmith01;
# not fences, walls, walkways or tables that share a word: StonewallEndR01Ivy, Farmhouse02Walkway, ExteriorWoodenTable01)
BUILDINGISH = ('house', 'hall', 'shack', 'tower', 'inn0', 'inn1', 'store', 'shop', 'barn', 'mill', 'smith', 'cabin',
               'hut0', 'stable', 'temple', 'keep', 'castle', 'tent', 'longhouse', 'manor', 'tavern', 'cottage')
NOT_BUILDING = ('walkway', 'table', 'fence', 'stonewall', 'rail', 'sign', 'stairs', 'step', 'debris', 'rubble')


def _buildings(srv, place, x, y):
    """The buildings in an outdoor cell nearest to (x, y), measured to their outline (the base's bounds, scaled and
    turned as placed), not their centre: a house's centre can be 400 from its wall (run 3's door stood by a house and
    was told it stood alone, 5 Dec 2026). [(distance, edid, nearest wall point (x, y), centre p)]."""
    import math
    import struct
    gd = srv.GD
    out = []
    for t in srv.cell(place)['things']:
        what = str(t.get('base') or '')
        low = what.lower()
        if t.get('type') != 'STAT' or not any(w in low for w in BUILDINGISH) or any(w in low for w in NOT_BUILDING):
            continue
        try:
            ob = gd.fields(gd.from_key(t['bkey'])).get('OBND', b'')
        except (KeyError, ValueError, TypeError):
            ob = b''
        sc = float(t.get('s') or 1)
        x1, y1, _z1, x2, y2, _z2 = (v * sc for v in struct.unpack('<6h', ob)) if len(ob) == 12 else (0, 0, 0, 0, 0, 0)
        px, py, rot = t['p'][0], t['p'][1], t['p'][5]
        c, s_ = math.cos(rot), math.sin(rot)
        dx, dy = float(x) - px, float(y) - py
        lx, ly = dx * c - dy * s_, dx * s_ + dy * c                 # (world -> the building's own frame)
        inside = x1 < lx < x2 and y1 < ly < y2
        if inside:                  # (within its outline: the nearest side, a step outside it; run 4's door stood
            sides = [(lx - x1, x1 - 24, ly), (x2 - lx, x2 + 24, ly), (ly - y1, lx, y1 - 24), (y2 - ly, lx, y2 + 24)]
            _d, ex, ey = min(sides)  # inside Farmhouse02, 5 Dec 2026)
            qx, qy = min(max(ex, x1), x2), min(max(ey, y1), y2)
            exit_w = (px + ex * c + ey * s_, py - ex * s_ + ey * c)
        else:
            qx, qy = min(max(lx, x1), x2), min(max(ly, y1), y2)     # (the nearest point of its outline)
            exit_w = None
        wx, wy = px + qx * c + qy * s_, py - qx * s_ + qy * c        # (back to the world)
        out.append((0.0 if inside else math.hypot(float(x) - wx, float(y) - wy), what, (wx, wy), t['p'], exit_w))
    out.sort(key=lambda r: r[0])
    return out


FURNISHING = ('table', 'chair', 'bench', 'stool', 'bed', 'chest', 'barrel', 'crate', 'wardrobe', 'dresser', 'cupboard',
              'shelf', 'shelves', 'desk', 'throne', 'sack', 'basket', 'cabinet', 'drawer', 'counter', 'workbench', 'anvil',
              'forge', 'grindstone', 'tanning', 'enchant', 'alchemy', 'cooking', 'spit')


def _box(gd, bkey, p, s):
    """A placed thing's box in the world (its base's bounds, scaled and turned): (x0, y0, z0, x1, y1, z1), or None."""
    import math
    import struct
    try:
        ob = gd.fields(gd.from_key(bkey)).get('OBND', b'')
    except (KeyError, ValueError, TypeError):
        return None
    if len(ob) != 12:
        return None
    x1, y1, z1, x2, y2, z2 = (v * float(s or 1) for v in struct.unpack('<6h', ob))
    c, s_ = math.cos(p[5]), math.sin(p[5])
    xs, ys = [], []
    for lx in (x1, x2):
        for ly in (y1, y2):
            xs.append(p[0] + lx * c + ly * s_)
            ys.append(p[1] - lx * s_ + ly * c)
    return (min(xs), min(ys), p[2] + z1, max(xs), max(ys), p[2] + z2)


def overlaps(srv, place, keys):
    """New things that stand inside furniture already there (run 4 put a chest into the house's own table, 5 Dec
    2026): [{placed, edid, overlaps, ref, by}] where the boxes share over 10 units on every axis."""
    gd = srv.GD
    things = srv.cell(place)['things']
    mine = set(keys)
    boxes = []
    for t in things:
        low = str(t.get('base') or '').lower()
        if t['key'] in mine or t.get('state') == 'removed':
            continue
        if t.get('type') in ('FURN', 'CONT') or (t.get('type') == 'STAT' and any(w in low for w in FURNISHING)):
            b = _box(gd, t.get('bkey'), t['p'], t.get('s'))
            if b:
                boxes.append((t['key'], t.get('base'), b))
    # (outside, trees and rocks whose foot stands inside what was placed: an agent's watchtower went up with three
    # pines through it, 10 Dec 2026; a tree's box is its crown, so its trunk (its origin) is what counts)
    stems = [t for t in things if t['key'] not in mine and t.get('state') != 'removed' and
             (t.get('type') == 'TREE' or (t.get('type') == 'STAT' and 'rock' in str(t.get('base') or '').lower()))]
    out = []
    for t in things:
        if t['key'] not in mine:
            continue
        a = _box(gd, t.get('bkey'), t['p'], t.get('s'))
        if not a:
            continue
        for k, what, b in boxes:
            share = [min(a[i + 3], b[i + 3]) - max(a[i], b[i]) for i in range(3)]
            if min(share) > 10:
                out.append({'placed': t['key'], 'edid': t.get('base'), 'overlaps': what, 'ref': k,
                            'by': round(min(share))})
        for o in stems:
            p = o.get('p') or [0, 0, 0]
            if a[0] + 20 < p[0] < a[3] - 20 and a[1] + 20 < p[1] < a[4] - 20 and a[2] - 300 < p[2] < a[5]:
                out.append({'placed': t['key'], 'edid': t.get('base'), 'overlaps': o.get('base'), 'ref': o['key'],
                            'by': 'stands inside it'})
    return out


def x_door_outside(agent, door, place, x, y, rz=None, base=None):
    """An interior's door given its other side outside: a door placed on the ground at (x, y) in the outdoor cell, the
    two leading to each other (a local model needed three tries through the raw route, 5 Dec 2026). With no rz, a
    door by a building turns its back to the building's wall; one with no building near is warned about, with the
    nearest buildings to move it to."""
    import math
    srv = agent.srv
    with srv._lock:
        was = agent.cell
        agent.cell = place
        try:
            g = x_ground_at(agent, [[x, y]], things=True)['points'][0]
        finally:
            agent.cell = was
        if g.get('ground') is None:
            raise ValueError('There is no ground at %s, %s in %s: give an outdoor cell (find_places) and a point in it.'
                             % (x, y, place))
        st = srv.ED.get(door) or (srv._game_state(door) if not door.startswith('+') else None)
        if st is None:
            raise ValueError('%s is not a placed door: look_around with type DOOR in the interior finds it.' % door)
        dbase = st.get('base') if door.startswith('+') else srv.GD.key(srv._base_of(door))
        nbase = base or dbase
        p = st['p']
        h = p[5] + srv.door_front(dbase)
        arrive_in = [p[0] + 100 * math.sin(h), p[1] + 100 * math.cos(h), p[2], 0.0, 0.0, round(h % (2 * math.pi), 4)]
        near_b = _buildings(srv, place, x, y)
        by = near_b[0] if near_b and near_b[0][0] <= 300 else None
        moved_out = None
        if by and by[4]:            # (the spot was inside the building: put at its nearest wall, outside)
            moved_out = (float(x), float(y))
            x, y = by[4]
            was = agent.cell
            agent.cell = place
            try:
                g = x_ground_at(agent, [[x, y]], things=True)['points'][0]
            finally:
                agent.cell = was
            if g.get('ground') is None:
                raise ValueError('That spot is inside %s and there is no ground beside it: choose another.' % by[1])
        if rz is not None:
            turn = math.radians(float(rz))
        elif by:
            wx, wy = by[2]
            away = math.atan2(float(x) - wx, float(y) - wy) if (float(x), float(y)) != (wx, wy) else 0.0
            turn = away - srv.door_front(nbase)            # (its front facing out from the wall)
        else:
            turn = 0.0
        got = srv.door_pair({'a': door, 'cell': place, 'base': nbase, 'arrive': arrive_in,
                             'p': [float(x), float(y), g['ground'], 0.0, 0.0, turn]})
    out = {'door': got['key'], 'in': place, 'at': [x, y, g['ground']], 'linked_to': door,
           'turned': round(math.degrees(turn) % 360), 'near': [n['what'] for n in (g.get('near') or [])[:6]]}
    if by and moved_out:
        out['building'] = {'what': by[1], 'wall_distance': 24}
        out['at'] = [round(x), round(y), g['ground']]
        out['note'] = ('%s, %s is inside the walls of %s: the door was put just outside its nearest wall, at %d, %d, '
                       'facing out.' % (round(moved_out[0]), round(moved_out[1]), by[1], round(x), round(y)))
    elif by:
        out['building'] = {'what': by[1], 'wall_distance': round(by[0])}
        if by[0] > 80:
            out['note'] = ('The door is %d from the wall of %s: move it closer (move_objects) so it sits against the '
                           'wall.' % (by[0], by[1]))
    else:
        out['buildings_near'] = [{'what': w, 'wall_at': [round(q[0]), round(q[1])], 'distance': round(d)}
                                 for d, w, q, _p, _e in near_b[:4]]
        out['note'] = ('No building stands within 300 of this door, so it stands alone in the open. '
                       + ('Move it (move_objects, with the door key) to a wall_at point of one of buildings_near, at '
                          'the ground height there (ground_at); with no rz it turns its back to that wall.' if near_b else
                          'There are no buildings in this cell: place a house exterior by it, or choose a spot in a town.'))
    agent.shown = [got['key']]
    return out


def x_list_buildings(agent, style=None, size=None, door=True, query=None, limit=40):
    """The game's buildings outside by style (the Prefabs window's Buildings tab), so a house's outside isn't always the
    same one: two runs named 'Practice Cottage' both got Olava the Feeble's house (10 Dec 2026)."""
    import buildingserve
    got = buildingserve.listing({'wait': 1})
    if got.get('state') != 'ready':
        raise ValueError(got.get('error') or "The game's buildings are still being listed: ask again in a few seconds.")
    want = str(style or '').strip().lower()
    st = [x for x in got['styles'] if not want or want in (x['id'], x['label'].lower())
          or want in x['label'].lower()]
    if want and not st:
        raise ValueError('No style called %s. The styles: %s.' % (style, ', '.join(x['label'] for x in got['styles'])))
    ids = {x['id'] for x in st}
    q = str(query or '').lower()
    rows = [b for b in got['buildings'] if b['style'] in ids and (not door or b['door']) and (not size or b['cls'] == size)
            and (not q or q in b['edid'].lower() or q in (b['name'] or '').lower())]
    return {'styles': [{'style': x['label'], 'buildings': x['n'], 'with_a_door': x['doors']} for x in got['styles']],
            'found': len(rows),
            'buildings': [{'key': b['key'], 'edid': b['edid'], 'style': b['label'], 'size': b['size'], 'class': b['cls'],
                           'door': b['door'], 'placed_in_game': b['placed'],
                           'inside': [i['edid'] for i in b['inside']]} for b in rows[:max(1, min(int(limit or 40), 200))]],
            'hint': 'build_outside with building = a key gives that building to your interior.'}


def x_build_outside(agent, interior, place, x, y, facing=180, door=None, like=None, flatten=True, clear=True,
                    entrance=None, allow_road=False, building=None):
    """The outside of a new interior: the game's own building round the door of the house (or tomb, fort, cave) the
    interior was built from, put at (x, y) with its door facing `facing`, the ground levelled under it and its door
    leading in. Five local-model runs put such doors alone in fields or inside other houses (5 Dec 2026)."""
    import exteriorserve
    srv = agent.srv
    got = exteriorserve.place({'interior': interior, 'place': place, 'x': x, 'y': y, 'facing': facing,
                               'door': door, 'from': like, 'flatten': flatten, 'clear': clear, 'entrance': entrance,
                               'allow_road': bool(allow_road), 'building': building})
    got.pop('edits', None)
    agent.shown = [got['door']] + list(got.get('pieces') or [])
    agent.cell = place
    got['pieces'] = len(got.get('pieces') or [])
    if srv is not None and hasattr(srv, 'keep_recovery'):
        srv.keep_recovery()
    return got


def x_copy_layout(agent, x, y, world=None, place=None, from_place=None, from_world=None, from_x=None, from_y=None,
                  r=None, turn=0, swap=None, swap_only=False, keep_types=None, skip=None, ground='copy', level=None,
                  clear=True, preview=False, near=None, match_water=True):
    """A game place's layout (a town, a temple, a fort) copied to x, y: pieces swapped for twins, the ground shaped as
    the game's there, load doors locked. One Undo (layoutserve)."""
    import layoutserve
    srv = agent.srv
    body = {'from': from_place, 'from_world': from_world, 'from_x': from_x, 'from_y': from_y, 'r': r, 'swap': swap,
            'swap_only': swap_only, 'keep_types': keep_types, 'skip': skip}
    body = {k: v for k, v in body.items() if v is not None}
    if preview:
        with srv._lock:
            got = layoutserve._summary(layoutserve._plan(body))
        return got
    body.update(x=x, y=y, turn=turn, ground=ground, clear=clear, world=world, place=place, near=near,
                match_water=match_water)
    if level is not None:
        body['level'] = level
    got = layoutserve.copy(body)
    got.pop('edits', None)
    agent.shown = list(got.get('keys') or [])[:60]
    got['keys'] = len(got.get('keys') or [])
    return got


def x_plan_picture(agent, place=None, x=None, y=None, radius=None, size=480, below=None):
    """A plan of a place from above as a picture (an agent that can see images looks at what it built; the file is
    kept for the user too)."""
    import planpic
    srv = agent.srv
    place = place or getattr(agent, 'last_place', None) or agent.cell
    if not place:
        raise ValueError('Give place (an interior or outdoor cell key, find_places).')
    with srv._lock:
        got = planpic.picture(srv, place, x, y, radius, size, below)
    out = planpic.as_image(got)
    # (in words too: OpenCode doesn't give a tool's pictures to the model, and a model said "I can't view pictures"
    # and checked by hand instead, 9 Dec 2026; the picture is kept for the user)
    if isinstance(out, dict):
        out['in_words'] = 'Counts of what stands in the picture: %s. The picture is saved for the user; for details use '                           'look_around (inside) or ground_at with things (outside).' % ', '.join(
                              '%s %s' % (v, k) for k, v in (out.get('counts') or {}).items())
    return out


WATER_OK = ('reed', 'lily', 'lilies', 'kelp', 'seaweed', 'coral', 'pier', 'dock', 'post', 'pile', 'stilt', 'boat', 'raft',
            'wreck', 'ship', 'rock', 'boulder', 'cliff', 'mountain', 'water', 'fx', 'mud', 'cattail', 'algae', 'driftwood',
            'log', 'root', 'stump', 'clam', 'fish', 'shell', 'bridge', 'causeway', 'mangrove')


def x_check_placed(agent, place=None, x=None, y=None, radius=None):
    """Things the plugin placed or moved outside that float over the ground or are buried in it, by their bounds:
    the same check FOLab ran dozens of times on Waikiki (a tomb door floated in the owner's screenshot, 4 Dec 2026)."""
    import navgame
    import planpic
    srv = agent.srv
    place = place or agent.cell
    if not place:
        raise ValueError('Give place: an outdoor cell key (find_places).')
    out = {'floating': [], 'buried': [], 'sunk': [], 'awash': [], 'checked': 0}
    with srv._lock:
        world = _world_of(agent, None) if place == agent.cell else None
        if world is None:
            was = agent.cell
            agent.cell = place
            try:
                world = _world_of(agent, None)
            finally:
                agent.cell = was
        cs = srv.GD.CELL_SIZE
        if x is None or y is None:
            if str(place).startswith('+C'):
                gx, gy = (int(v) for v in str(place).split('|')[1].split(','))
            else:
                gx, gy = srv.GD.cell_grid(srv.GD.from_key(place))
            x, y = (gx + 0.5) * cs, (gy + 0.5) * cs
        radius = float(radius or cs * 1.5)
        xs = range(int(math.floor((x - radius) / cs)), int(math.floor((x + radius) / cs)) + 1)
        ys = range(int(math.floor((y - radius) / cs)), int(math.floor((y + radius) / cs)) + 1)
        cells = srv.world_cells(world, [(a, b) for b in ys for a in xs], things=True)
        lands = {(c['x'], c['y']): c['land']['h'] for c in cells if c.get('land')}
        waters = {(c['x'], c['y']): c.get('water') for c in cells}
        for c in cells:
            for t in c.get('things') or []:
                p = t.get('p')
                if not p or t.get('state') == 'removed' or t.get('marker') or t.get('actor'):
                    continue
                if not (str(t.get('key', '')).startswith('+') or t.get('state')):
                    continue                                # (the game's own, untouched: not the plugin's doing)
                if math.hypot(p[0] - x, p[1] - y) > radius:
                    continue
                box = planpic._obnd(srv, t)
                if not box:
                    continue
                sc = float(t.get('s') or 1)
                gx_, gy_ = int(math.floor(p[0] / cs)), int(math.floor(p[1] / cs))
                h = lands.get((gx_, gy_))
                if h is None:
                    continue
                corners = planpic._corners(box, p, sc) + [(p[0], p[1])]
                grounds = [navgame.ground_at(h, gx_ * cs, gy_ * cs, a, b, cs) if (int(math.floor(a / cs)), int(math.floor(b / cs))) == (gx_, gy_)
                           else navgame.ground_at(lands.get((int(math.floor(a / cs)), int(math.floor(b / cs))), h),
                                                  int(math.floor(a / cs)) * cs, int(math.floor(b / cs)) * cs, a, b, cs)
                           for a, b in corners]
                out['checked'] += 1
                foot, top = p[2] + box[2] * sc, p[2] + box[5] * sc
                low_ground = min(grounds)
                row = {'ref': t['key'], 'what': t.get('base') or t.get('name'), 'at': [round(p[0]), round(p[1]), round(p[2])]}
                # (water (Black Marsh, 11 Dec 2026: a yard's things on a sea bed, houses half in a lake): the cell's
                # water over the ground here. A thing meant for water (reeds, lilies, piers, posts, boats, wrecks,
                # rocks) isn't said; a door, a chest, a bed or a house under it or standing in it is)
                water = waters.get((gx_, gy_))
                wet = water is not None and water > -1e6 and low_ground < water
                lab = str(row['what'] or '').lower() + ' ' + str(t.get('model') or '').lower()
                meant = any(w_ in lab for w_ in WATER_OK)
                if wet and not meant:
                    if top < water - 8:
                        row['under_water_by'] = round(water - top)
                        out['sunk'].append(row)
                        continue
                    if foot < water - 16 and t.get('type') in ('DOOR', 'CONT', 'FURN', 'ACTI', 'LIGH', 'MISC', 'BOOK'):
                        row['in_water'] = round(water - foot)
                        out['awash'].append(row)
                        continue
                if wet and foot > water - 64 and foot - water <= 24:
                    continue                                # (resting on the water: a boat, a raft)
                if wet and foot - water > 24 and foot - low_ground > 24 and abs(p[3]) < 0.3 and abs(p[4]) < 0.3:
                    row['gap'] = round(foot - water)
                    row['over_water'] = True
                    row['fix_z'] = round(p[2] - (foot - water), 1)
                    out['floating'].append(row)
                    continue
                if foot - low_ground > 24 and abs(p[3]) < 0.3 and abs(p[4]) < 0.3:
                    row['gap'] = round(foot - low_ground)
                    row['fix_z'] = round(p[2] - (foot - low_ground), 1)
                    out['floating'].append(row)
                elif top < max(grounds) - 8:
                    row['under_by'] = round(max(grounds) - top)
                    out['buried'].append(row)
    out['note'] = ('By bounds, outside only: floating = its foot over the ground at every corner, or over the water '
                   '(over_water; fix_z sets it down with move_objects); buried = its top under the ground; sunk = under '
                   'the cell\'s water whole; awash = a door, chest, bed or light standing in water. Reeds, lilies, piers, '
                   'posts, boats, wrecks and rocks are meant for water and not said. Things on other things (a cup on a table, '
                   'a house on a platform) count as floating here: look at plan_picture before moving them.')
    return out


def x_new_world_from_heightmap(agent, file, name, px_per_cell=32, crop=None, turn=0, sea=0, vscale=1, sea_z=0,
                               edid=None, like=None, ltex=None, preview=False, curve=None, detail=None, seed=0,
                               paint=None, swap=None):
    """A whole landmass as a worldspace of the plugin's own, from a greyscale height picture."""
    import reliefserve
    got = reliefserve.heightmap_world({'file': file, 'name': name, 'px_per_cell': px_per_cell, 'crop': crop,
                                       'turn': turn, 'sea': sea, 'vscale': vscale, 'sea_z': sea_z, 'edid': edid,
                                       'like': like, 'ltex': ltex, 'preview': preview, 'curve': curve,
                                       'detail': detail, 'seed': seed, 'paint': paint, 'swap': swap})
    got.pop('edits', None)
    if got.get('key'):
        agent.cell = got['middle_cell']
        got['next'] = ('plan_picture {place: "%s", radius: 20000} to see it; world_checklist {world: "%s"} for what '
                       'it still needs.' % (got['middle_cell'], got['key']))
    return got


def x_navmesh_world(agent, world, action='status', rect=None, workers=1, wait=0):
    """Navmesh for a whole world of the plugin's own, as a background job (navjob.py)."""
    import navjob
    if action == 'start':
        got = navjob.start({'world': world, 'rect': rect, 'workers': workers})
    elif action == 'stop':
        got = navjob.stop_job({'world': world})
    elif action == 'status':
        got = navjob.status({'world': world})
    else:
        raise ValueError('action: start, status or stop.')
    if wait and got.get('state') in ('running', 'stopping'):
        got = navjob.wait(min(float(wait), 600.0))
        if got.get('world') != world:
            got = navjob.status({'world': world})
    got = {k: v for k, v in got.items() if k not in ('started',)}
    if got.get('state') == 'running':
        got['next'] = 'navmesh_world {world, action: "status"} now and then (it keeps going on its own; "stop" stops it).'
    return got


def x_world_checklist(agent, world):
    import reliefserve
    return reliefserve.checklist({'world': world})


def x_dress_world(agent, world, bands, keep_out=None, seed=0, preview=False, sample=None):
    """A whole height map world dressed with trees, plants and rocks by bands of height (worlddressserve): the preview
    at once, the dressing as a job waited for here (minutes for a large world)."""
    import worlddressserve
    body = {'world': world, 'bands': bands, 'keep_out': keep_out, 'seed': seed, 'preview': preview, 'sample': sample}
    got = worlddressserve.dress_world(body)
    if preview:
        return got
    got = worlddressserve.wait()
    got.pop('edits', None)
    got['next'] = ('plan_picture {place: a cell of the world, radius: 6000} to look; check_placed for floating '
                   'things; generate_navmesh after, so people walk round the trees.')
    return got


def x_flatten_ground(agent, x, y, r, level=None, edge=0.4, world=None):
    """The ground made level round a point outside (a yard, a house's footing, a terrace), the rim blended back into
    the ground round it; things standing on the ground there go up and down with it. One Undo."""
    import math
    import navgame
    srv = agent.srv
    x, y, r = float(x), float(y), float(r)
    if not 64 <= r <= 4096:
        raise ValueError('r is the radius in game units: 64 to 4096 (a cell is 4096 across).')
    edge = min(0.9, max(0.05, float(edge)))
    inner = r * (1 - edge)
    with srv._lock:
        world = _world_of(agent, world)
        size = srv.GD.CELL_SIZE
        xs = range(int(math.floor((x - r) / size)), int(math.floor((x + r) / size)) + 1)
        ys = range(int(math.floor((y - r) / size)), int(math.floor((y + r) / size)) + 1)
        got = srv.world_cells(world, [(cx, cy) for cy in ys for cx in xs], things=True)
        mid = next((c for c in got if c.get('land') and c['x'] == int(x // size) and c['y'] == int(y // size)), None)
        if mid is None:
            raise ValueError('There is no ground at that point.')
        if level is None:
            level = navgame.ground_at(mid['land']['h'], mid['x'] * size, mid['y'] * size, x, y, size)
        level = float(level)
        step = size / 32
        cells, moves, roads, skipped = [], [], [], []
        for c in got:
            if not c.get('land'):
                continue
            if not c.get('cell'):
                skipped.append([c['x'], c['y']])
                continue
            old = c['land']['h']
            ox, oy = c['x'] * size, c['y'] * size
            h = list(old)
            changed = False
            for rr in range(33):
                for kk in range(33):
                    d = math.hypot(ox + kk * step - x, oy + rr * step - y)
                    if d >= r:
                        continue
                    t = 1.0 if d <= inner else 1 - (d - inner) / (r - inner)
                    t = t * t * (3 - 2 * t)                   # (smooth into the ground round it)
                    v = old[rr * 33 + kk] + (level - old[rr * 33 + kk]) * t
                    if abs(v - h[rr * 33 + kk]) > 0.01:
                        h[rr * 33 + kk] = round(v, 2)
                        changed = True
            if not changed:
                continue
            land = dict(c['land'], h=h)
            cells.append({'cell': c['cell'], 'land': {'h': h, 'c': land.get('c'), 'q': land['q'],
                                                      'hide': land.get('hide', 0)}})
            for t in c.get('things') or []:
                tp = t.get('p') or [0, 0, 0]
                if not (ox <= tp[0] < ox + size and oy <= tp[1] < oy + size):
                    continue
                was = navgame.ground_at(old, ox, oy, tp[0], tp[1], size)
                if abs(tp[2] - was) > 160:                     # (only what stands on the ground: not roofs, bridges)
                    continue
                dz = navgame.ground_at(h, ox, oy, tp[0], tp[1], size) - was
                if abs(dz) < 0.5:
                    continue
                moves.append({'key': t['key'], 'p': [tp[0], tp[1], tp[2] + dz] + list(tp[3:6])})
                what = str(t.get('base') or '')
                if any(w in what.lower() for w in ('road', 'path', 'bridge')):
                    roads.append({'ref': t['key'], 'what': what, 'dz': round(dz)})
        if not cells:
            return {'changed': 0, 'note': 'The ground there is level at %.0f already.' % level}
        srv.land_edit({'cells': cells, 'moves': moves, 'label': 'Level the ground (%d across)' % round(2 * r)})
        srv.keep_recovery()
    out = {'level': round(level, 1), 'cells': len(cells), 'moved': len(moves)}
    if roads:
        out['warning'] = ('%d road or path pieces moved with the ground: a road through here now goes up and down. '
                          'undo_last_change, then choose a spot off the road (ground_at with things: true).' % len(roads))
        out['roads'] = roads[:12]
    if skipped:
        out['not_changed'] = skipped
    return out


def _slope(agent, fn, body, preview):
    srv = agent.srv
    with srv._lock:
        body['world'] = _world_of(agent, body.get('world'))
        got = fn({k: v for k, v in body.items() if v is not None})
        if not preview:
            srv.keep_recovery()
    plan = got.pop('plan', None)
    keys = got.pop('keys', None) or []
    got.pop('edits', None)
    got.pop('changed_cells', None)
    if preview:
        got['rock'] = (plan or [])[:20]
    else:
        agent.shown = keys[:60]
        got['rock_placed'] = len(keys)
    return got


def x_shape_path(agent, points, world=None, width=None, grade=None, from_z=None, to_z=None, walls=True, wall=None,
                 preview=False):
    """The ground cut and banked into a bench along a line (slopeserve.shape): one Undo."""
    import slopeserve
    return _slope(agent, slopeserve.shape, {'world': world, 'points': points, 'width': width, 'grade': grade,
                                            'from_z': from_z, 'to_z': to_z, 'walls': walls, 'wall': wall,
                                            'preview': bool(preview)}, preview)


def x_ramp_ground(agent, start, end, world=None, width=None, walls=False, preview=False):
    """The Ground card's Ramp: an even slope between two points (slopeserve.ramp): one Undo."""
    import slopeserve
    return _slope(agent, slopeserve.ramp, {'world': world, 'from': start, 'to': end, 'width': width, 'walls': walls,
                                           'preview': bool(preview)}, preview)


# (size words -> radius and height, the Land card's own scale: a small hill is a knoll a few houses across, a large
# one a landmark seen from a town; lakes and valleys by their own measures)
LAND_SIZES = {'hill': {'small': (1200, 300), 'medium': (2000, 600), 'large': (3500, 1200)},
              'mountain': {'small': (2500, 1500), 'medium': (4000, 3000), 'large': (6000, 5000)},
              'plateau': {'small': (1200, 300), 'medium': (2000, 500), 'large': (3500, 800)},
              'lake': {'small': (700, 0), 'medium': (1200, 0), 'large': (2000, 0)},
              'valley': {'small': (1200, 300), 'medium': (2048, 600), 'large': (3000, 1000)},
              'river': {'small': (0, 0), 'medium': (0, 0), 'large': (0, 0)}}


def x_shape_land(agent, kind, x, y, size='medium', to=None, r=None, height=None, world=None, scatter=False,
                 preview=False):
    """One land shape outside in one call (the Land card's Shapes mode, landserve.make): the cells round it worked out
    here, so a model needn't know cell numbers (local models had read the raw route's x0..y1 as world units)."""
    import landserve
    srv = agent.srv
    kind = str(kind or '').strip().lower()
    if kind not in LAND_SIZES:
        raise ValueError('kind is one of: %s. Example: {"kind": "hill", "x": 24000, "y": -46000, "size": "small"}.'
                         % ', '.join(LAND_SIZES))
    size = str(size or 'medium').lower()
    if size not in LAND_SIZES[kind]:
        raise ValueError('size is small, medium or large.')
    x, y = float(x), float(y)
    rr, hh = LAND_SIZES[kind][size]
    rr = float(r) if r else rr
    hh = float(height) if height is not None else hh
    if kind in ('valley', 'river'):
        if not (isinstance(to, (list, tuple)) and len(to) >= 2):
            raise ValueError('A %s runs from x, y to `to`: [x, y] (its other end), e.g. "to": [%d, %d].'
                             % (kind, x + 4000, y))
        pts = [[x, y], [float(to[0]), float(to[1])]]
    else:
        pts = [[x, y]]
    with srv._lock:
        world = _world_of(agent, world)
        cs = srv.GD.CELL_SIZE
    reach = max(rr, 1024) + 1024 if kind != 'river' else 2048

    def body_at(pts, look):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = int(math.floor((min(xs) - reach) / cs)) - 1, int(math.floor((max(xs) + reach) / cs)) + 1
        y0, y1 = int(math.floor((min(ys) - reach) / cs)) - 1, int(math.floor((max(ys) + reach) / cs)) + 1
        if (x1 - x0 + 1) > 12 or (y1 - y0 + 1) > 12:
            raise ValueError('That shape needs more than 12 x 12 cells: make it smaller (size, r) or shorter (to).')
        shape = {'kind': kind}
        if kind in ('valley', 'river'):
            shape['pts'] = pts
            if kind == 'valley':
                shape.update(width=rr, depth=hh)
        else:
            shape.update(at=pts[0], r=rr)
            if kind != 'lake':
                shape['height'] = hh
        return {'world': world, 'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 'mode': 'shapes', 'shapes': [shape],
                'scatter': bool(scatter), 'preview': look}

    def share(got):                             # (how much of what was asked came out: 1.0 = all)
        if (got.get('report') or {}).get('floods'):
            return 0.0                          # (its water would flood other ground in its cell: no good here)
        sh = (got.get('report') or {}).get('shapes') or [{}]
        asked, made = sh[0].get('asked'), sh[0].get('made')
        if not asked or made is None:
            return 1.0
        return max(0.0, float(made) / float(asked))

    body = body_at(pts, True)
    got = landserve.make(body)
    ok = share(got)
    out = {'shape': body['shapes'][0], 'cells': [body['x0'], body['y0'], body['x1'], body['y1']],
           'report': got.get('report')}
    floods = (got.get('report') or {}).get('floods')
    if ok < 0.6 and (kind in ('hill', 'mountain', 'plateau', 'valley') or floods):
        # (the ground under and round roads, bridges and buildings is kept as it is, so a hill beside them hardly
        # rises: a local model asked for 300 by Riverwood's bridge, got 25, and spent 20 minutes finding out why,
        # 10 Dec 2026. Nothing is made: spots round it where the whole shape comes out are offered instead)
        tries = []
        for d in (rr * 1.2, rr * 2.2) + ((3000.0, 5000.0) if floods else ()):
            for k in range(8):
                a = math.radians(45 * k)
                dx, dy = math.sin(a) * d, math.cos(a) * d
                q = [[p[0] + dx, p[1] + dy] for p in pts]
                try:
                    g = landserve.make(body_at(q, True))
                except ValueError:
                    continue
                tries.append({'x': round(q[0][0]), 'y': round(q[0][1]), 'comes_out': round(share(g), 2),
                              'away': round(d), 'toward': ['north', 'north-east', 'east', 'south-east', 'south',
                                                           'south-west', 'west', 'north-west'][k]})
        tries.sort(key=lambda t: (-min(t['comes_out'], 1.0), t['away']))
        why = ('Only %d%% of it would come out here: the ground under and round roads, bridges and buildings nearby '
               'is kept as it is. Nothing was changed.' % round(ok * 100))
        if floods:
            why = ('Its water would flood other ground: a cell holds one water height, and lower ground in the same '
                   'cell (%s) would go under it too. Nothing was changed.'
                   % '; '.join('cell %s: %d points, %d things' % (c, f['ground_under'], f['things_under'])
                               for c, f in list(floods.items())[:3]))
        out.update(made=False, comes_out=round(ok, 2), why=why,
                   try_instead=[t for t in tries if t['comes_out'] >= 0.8][:4] or tries[:3],
                   next='Call shape_land again at one of try_instead\'s x, y (or give height bigger).')
        return out
    if preview:
        out['note'] = 'Nothing changed (preview). Call again without preview to make it.'
        return out
    body['preview'] = False
    got = landserve.make(body)
    out['report'] = got.get('report')
    out['label'] = got.get('label')
    out['made'] = True
    if kind in ('hill', 'mountain', 'plateau'):
        top = x_ground_at(agent, [[x, y]], world)['points'][0]
        with srv._lock:
            here = srv.world_cells(world, [(int(x // cs), int(y // cs))])
        out['top'] = {'x': round(x), 'y': round(y), 'z': top.get('ground'),
                      'place': (here[0].get('cell') if here else None)}
        out['next'] = ('Place things on top with place_objects {place: top.place, items: [{base, x, y, z: top.z}]}. '
                       'plan_picture to look; undo_last_change takes it back.')
    else:
        out['next'] = 'plan_picture {place: a cell there, radius: 6000} to look; undo_last_change takes it back.'
    return out


def x_place_map_marker(agent, name, x, y, z=None, type=None, visible=False, travel=False, world=None):
    """A map marker outside (worldmapserve.map_marker): on the ground at x, y unless z is given."""
    srv = agent.srv
    if z is None:
        got = x_ground_at(agent, [[x, y]], world)
        world = got['world']
        pt = got['points'][0]
        z = pt['ground'] if pt['ground'] is not None else 0.0
        if pt.get('water') is not None and pt['water'] > z:
            z = pt['water']
    with srv._lock:
        world = _world_of(agent, world)
        got = srv.worldmapserve.map_marker({'world': world, 'p': [float(x), float(y), float(z)], 'name': name,
                                            'type': type, 'visible': visible, 'travel': travel})
        srv.keep_recovery()
    agent.shown = [got['key']]
    got = dict(got)
    got.pop('edits', None)
    return got


def x_lay_road(agent, points, world=None, kind='road', look='auto', follow=True, max_grade=None, wade=None, width=None,
               clear=True, preview=False, switchbacks=True, turn_radius=None, walls=None, wall=None, kit=None,
               float_roll=None, float_bob=None, verge=None, seed=None):
    """The game's road pieces along a line, bedded in the ground (roadserve.lay): one Undo."""
    import roadserve
    srv = agent.srv
    with srv._lock:
        world = _world_of(agent, world)
        body = {'world': world, 'points': points, 'kind': kind, 'look': look, 'follow': follow, 'clear': clear,
                'preview': bool(preview), 'max_grade': max_grade, 'wade': wade, 'width': width,
                'switchbacks': switchbacks, 'turn_radius': turn_radius, 'walls': walls, 'wall': wall, 'kit': kit,
                'float_roll': float_roll, 'float_bob': float_bob, 'verge': verge, 'seed': seed}
        got = roadserve.lay({k: v for k, v in body.items() if v is not None})
        if not preview:
            srv.keep_recovery()
    plan = got.pop('plan', None)
    keys = got.pop('keys', None) or []
    got.pop('edits', None)
    if preview:
        got['plan'] = (plan or [])[:30]
        if plan and len(plan) > 30:
            got['plan_more'] = len(plan) - 30
    else:
        agent.shown = keys[:60]
        got['placed'] = len(keys)
        got['first_keys'] = keys[:6]
    notes = []
    if got.get('in_the_way_count'):
        notes.append('in_the_way stands on the road (rocks, walls, buildings): move it, or undo_last_change and give '
                     'points that go round it.')
    if got.get('crosses_road_pieces'):
        notes.append('It crosses road pieces already there: a crossing is fine; a road laid over itself is not.')
    if got.get('wet'):
        notes.append('Boardwalks cross the water at wet (x0, y0, x1, y1, deepest).')
    if not preview:
        notes.append('Look at it with plan_picture; people walk it once the cells have a navmesh (generate_navmesh).')
    got['note'] = ' '.join(notes)
    return got


RACE_WORDS = {'nord': 'NordRace', 'imperial': 'ImperialRace', 'breton': 'BretonRace', 'redguard': 'RedguardRace',
              'dark elf': 'DarkElfRace', 'dunmer': 'DarkElfRace', 'high elf': 'HighElfRace', 'altmer': 'HighElfRace',
              'wood elf': 'WoodElfRace', 'bosmer': 'WoodElfRace', 'orc': 'OrcRace', 'orsimer': 'OrcRace',
              'khajiit': 'KhajiitRace', 'argonian': 'ArgonianRace'}
# (a job in words -> words in the game's class editor IDs: VendorBlacksmith, Farmer…; matched over the game's own
# characters, so the class and outfit are the ones the game gives that job)
JOB_WORDS = {'smith': 'blacksmith', 'blacksmith': 'blacksmith', 'merchant': 'vendor', 'trader': 'vendor',
             'innkeeper': 'innkeeper', 'farmer': 'farmer', 'guard': 'guard', 'hunter': 'hunter', 'miner': 'miner',
             'lumberjack': 'lumberjack', 'priest': 'priest', 'bard': 'bard', 'alchemist': 'apothecary',
             'mage': 'mage', 'wizard': 'mage', 'warrior': 'warrior', 'thief': 'thief', 'beggar': 'beggar'}


def x_new_character(agent, name, race='Nord', sex='female', job=None, edid=None):
    """A new character in one call: the game character nearest the asked race, sex and job copied, named, given the
    job's class and outfit as the game gives them. (The agent bench, 9 Dec 2026: a local model spent 9-12 searches
    hunting a female Nord smith to copy, and read the same records three times to tell their sex.)"""
    import actors
    import collections
    srv = agent.srv
    with srv._lock:
        gd = srv.GD
        want_race = RACE_WORDS.get(str(race or '').strip().lower(), str(race or ''))
        female = 1 if str(sex or '').lower().startswith('f') else 0
        jw = JOB_WORDS.get(str(job or '').strip().lower(), str(job or '').strip().lower()) if job else None
        cands, jobs = [], collections.Counter()
        for fid in srv._types()[0].get('NPC_', []):
            try:
                r = actors._R(gd, fid)
            except Exception:
                continue
            acbs = r.first('ACBS') or b''
            if len(acbs) < 4 or r.first('TPLT'):         # (templated characters take their looks from a list)
                continue
            flags = struct.unpack_from('<I', acbs)[0]
            if flags & 0x2 or not flags & 0x20:          # (not essential; unique, so a real person, not a level list)
                continue
            rc, cl, of = r.fid('RNAM'), r.fid('CNAM'), r.fid('DOFT')
            cls = gd.edid(cl).lower() if cl in gd.forms else ''
            if jw and jw in cls:
                jobs[(cl, of)] += 1
            if gd.edid(rc) == want_race and (flags & 1) == female:
                cands.append((fid, cl, cls))
        if not cands:
            raise ValueError('No game character is a %s %s to start from: race is one of %s.' % (
                'woman' if female else 'man', race, ', '.join(sorted({v[:-4] for v in RACE_WORDS.values()}))))
        pick = [c for c in cands if jw and jw in c[2]] or cands
        src = pick[zlib.crc32(name.lower().encode('utf-8')) % len(pick)]
        edid = edid or re.sub(r'[^A-Za-z0-9_]', '', name.title()) or 'NewCharacter'
        sets = {'EDID': edid, 'FULL': name}
        cls_of = None
        if jw and jobs:
            # (the job's commonest class, and the commonest outfit worn with it that is an outfit at all)
            cl = collections.Counter({c: n for (c, _o), n in jobs.items()}).most_common(1)[0][0]
            outfits = collections.Counter({o: n for (c, o), n in jobs.items() if c == cl and o})
            if jw not in src[2]:
                sets['CNAM'] = gd.key(cl)
                cls_of = gd.edid(cl)
            if outfits:
                sets['DOFT'] = gd.key(outfits.most_common(1)[0][0])
        if srv._edid_taken(edid):
            raise ValueError('%s is taken: give edid, one with your plugin\'s prefix.' % edid)
        got = srv.record_new({'from': gd.key(src[0]), 'set': sets})
        srv.keep_recovery()
    return {'key': got['key'], 'edid': edid, 'name': name, 'copied_from': gd.edid(src[0]),
            'race': want_race, 'sex': 'female' if female else 'male',
            'class': cls_of or gd.edid(src[1]) if src[1] else cls_of,
            'next': 'place_objects with base %s in the place; add_dialogue for their lines.' % got['key']}


def x_check_plugin(agent):
    out = {'health': _http('GET', '/api/health').get('findings')}
    try:
        out['check_my_mod'] = _http('GET', '/api/checkmod')
    except ValueError as e:
        out['check_my_mod'] = str(e)
    # (the plugin's own models too: a missing mesh or texture, collision not as the game builds it (the 6 Dec crash),
    # a model the game can't see yet. World › Check models in the window)
    try:
        m = _http('GET', '/api/check/models')
        rows = [r for r in (m.get('rows') or []) if r.get('problems')]
        out['models'] = {'checked': m.get('checked'), 'with_problems': len(rows), 'rows': rows[:30]}
    except ValueError as e:
        out['models'] = str(e)
    return out


def x_tell_user(agent, text):
    """(the sentence goes into the Agent activity panel through mcpserver's log; nothing else happens)"""
    if not (text or '').strip():
        raise ValueError('Say something.')
    return {'shown': True}


def x_ask_user_to_save(agent, why=''):
    import mcpserver
    mcpserver._note({'agent': agent.name, 'tool': 'ask_user_to_save', 'title': 'Save', 'kind': 'save',
                     'text': why or 'asks you to save', 'cell': None, 'refs': [], 'changed': False})
    return {'asked': True, 'note': 'Skyforge\'s window asks the user to save. Wait for them: skyforge_status says '
                                   'whether there are unsaved edits.'}


FLOW_HELP = ('A flow: {title, type (8 side quest, 6 miscellaneous, 7 Daedric), journal (false: off the journal), steps: '
             '[{id, stage (10, 20...), name, when, then, ends ("" | "done" | "failed")}]}. when: {kind: start | talk | give '
             '| pickup | kill | read | use, who: [NPC_ record key, name] (talk, give: the character\'s RECORD, not a placed '
             'person; kill: the placed person), item: [record key, name] (give, pickup), thing: [placed ref key, name] '
             '(use, read: the placed book or note, pickup of a placed thing), count, player: what the player says, says: '
             'the answer, choices: [{id, player, says, end: "next" | "back" | "stop", choices}] (a dialogue tree)}. then: '
             '[{kind: journal | objective | give | take | gold | enable | disable | friendship, text, item, count, thing, '
             'rank}] (friendship, enable, disable: thing = the placed person or thing). No "reach a place" kind: use a '
             'placed door or marker with use. Things placed since the last Save have no form ID yet: once they are '
             'placed, ask_user_to_save before naming them in a flow (Save keeps the flow\'s keys right). Ids are never '
             'reused (flow.next_id / next_cid). quest_flow returns the lists of kinds and the problems that stop it '
             'working; fix every problem.')

TOOLS = [
    ('skyforge_api_routes', 'Skyforge routes', READ,
     'Every route Skyforge\'s own window uses (what it reads and changes), with what each does. Give route for one '
     'route\'s whole description and its function\'s parameters; source: true adds its code. query filters the list by '
     'words. Use it to find anything the other tools don\'t cover (ground, land shapes, water flow, cells, worlds, '
     'scenes, packages, perks, companions, merchants, changes over time, room bounds, navmesh tools, LOD...).',
     {'route': S, 'query': S, 'source': B}, []),
    ('skyforge_api', 'Call Skyforge', WRITE,
     'Call one of Skyforge\'s routes as its window does: GET with query {name: value}, POST with body {...} (the '
     'shapes skyforge_api_routes describes). Changes are the user\'s unsaved edits, one Undo each, marked as yours. '
     'Saving, starting the game, the user\'s settings and files outside the plugin are refused.',
     {'route': S, 'method': S, 'query': O, 'body': O}, ['route']),
    ('make_model', 'Make a model', WRITE,
     'A new model made in Skyforge (Tools > Model Maker): a kind and its numbers, written as a Skyrim SE mesh with '
     'collision, checked, kept with the plugin (Save copies it beside it), and a Static record using it (record: false '
     'for the mesh only). Kinds: round_hut (a round thatched hut with a framed doorway), lily_pads (floating pads and '
     'flowers, set on the water surface), post (a wooden post or pole), platform (a plank deck on posts: jetty, '
     'porch, walkway; rise makes it a ramp), longhouse (a long reed house, a door in one end or both), stall (a market '
     'stall: awning and counter, facing -y), drying_rack (poles with fish and a net hung on them), counter (a shop counter, a shelf rack behind), hatchery (glowing sap pools with eggs in a ring of roots and stones). Without kind: the numbers of each kind, ranges and texture slots. params: only the numbers to '
     'change (held to their ranges); textures {slot: a texture path the game or plugin has}; seed: another of the same. '
     'uv {slot: k}: that texture drawn k times bigger. parts: several kinds in one model instead of kind '
     '([{kind, params, textures, uv, at: [x, y, z], rz: degrees, scale}]: a hut on a platform, posts round it). dirt '
     '{height, strength 0-1}: its foot shaded with dirt and damp up to height. sculpt: steps done on the finished shape '
     '([{brush: push|pull|smooth|noise|droop|flatten, points: [[x, y, z]...], radius, strength} or {brush: grab, points: '
     '[[x, y, z]], radius, move: [dx, dy, dz]}]). try_only: the counts, size, each part\'s box and check without keeping '
     'anything. name: letters and digits (MarshHut01).'
     ' fit: spots, a light point and glow spots in the made model\'s own units (x east, y north, z up; ground 0): {spots: [{p: [x, y, z], kind: sit|sleep|lean, facing: degrees clockwise from +y, sides: [front, behind, left, right]}], lights: [{p, colour: [r, g, b] 0-255, radius}] (one: the mesh\'s AttachLight), glows: [{p, size: units round the point that shine, colour, bright 0.5-10}] (painted into a glow map: eyes, runes, embers)}; with spots the record is Furniture (copied from the game\'s chair, bed or lean marker), with a light point a Light (its light there), unless record_kind STAT|FURN|LIGH says otherwise.',
     {'kind': S, 'params': O, 'textures': O, 'name': S, 'record': {'type': 'boolean'}, 'try_only': {'type': 'boolean'},
      'parts': {'type': 'array', 'items': O}, 'dirt': O, 'sculpt': {'type': 'array', 'items': O}, 'uv': O, 'fit': O,
      'record_kind': S}, []),
    ('import_model', 'Import a model', WRITE,
     'glb = a .glb or .gltf on this PC (an AI picture-to-3D tool\'s such as Hunyuan3D, Meshy, Tripo; or Blender\'s; a '
     '.nif works too) made game-ready as Model Maker > Import does: stray bits off (stray: % of its size, default 2 for '
     'AI models, 0 keeps everything), stood on the ground height units tall (a person is 128; default 150 for an AI '
     'model), reduced to triangles (1500 small prop, 4000 prop, 10000 big piece), turned turn degrees; its own pictures '
     'kept when it has them, else texture (a game texture path) or picture (a .png/.jpg on this PC, seamless default '
     'true) laid on round it every repeat units into a picture of its own (picture_size 512/1024/2048) with the full '
     'model\'s carving baked into a normal map and its grooves painted darker (crevices 0-1, default 0.8; a busy '
     'texture such as bricks hides carving: a plainer one shows it, or texture_strength 0-1, default 1, tones its '
     'pattern down toward its average colour); solids convex collision solids (0 none) of '
     'material (stone, wood, ...); '
     'a Static record unless record is false. name: letters and digits. try_only: counts and timings without keeping '
     'anything. Returns the model, the Static\'s key, triangles before/after, what the look and normal map are. '
     'Otherwise: nif = a .nif on this PC (Skyrim SE), textures = the .dds/.png files it uses '
     '(found by file name); or game_model = a mesh the game has (meshes\\...) copied, with retexture_map {texture path in '
     'the mesh: a .png or .dds on this PC} giving it pictures of your own (a .png becomes the game\'s .dds; any of its '
     'textures: the colour picture, its normal map (_n), ...; game_texture gives you the game\'s own to repaint). '
     'glow_map {colour texture path in the mesh: a .png or .dds}: the shapes drawn with that picture glow where the '
     'glow map is bright (black = no glow), in glow_colour [r, g, b] 0-1 (default white) at glow_strength (default 1), '
     'as the game\'s glowing mushrooms do. An effect\'s picture (a mist, a sparkle) is retextured the same way, and '
     'fx_colour {effect texture in the mesh: [r, g, b] 0-1, strength optional} draws it in that colour. stretch (one number, or [x, y, z]: [1, 1, 1.6] = taller, not wider) scales the mesh (no collision). Drawn at once; Save copies it into the plugin\'s folder. Returns the model '
     'path for a record\'s MODL. A weapon has a '
     'second, first-person model: its WNAM static\'s MODL (often a separate _1st mesh): import that too and give the '
     'weapon a copied static (new_record) with it, or the player sees the old look in first person. With glb:'
     ' fit: spots, a light point and glow spots in the made model\'s own units (x east, y north, z up; ground 0): {spots: [{p: [x, y, z], kind: sit|sleep|lean, facing: degrees clockwise from +y, sides: [front, behind, left, right]}], lights: [{p, colour: [r, g, b] 0-255, radius}] (one: the mesh\'s AttachLight), glows: [{p, size: units round the point that shine, colour, bright 0.5-10}] (painted into a glow map: eyes, runes, embers)}; with spots the record is Furniture (copied from the game\'s chair, bed or lean marker), with a light point a Light (its light there), unless record_kind STAT|FURN|LIGH says otherwise.',
     {'nif': S, 'game_model': S, 'textures': {'type': 'array', 'items': S}, 'retexture_map': O, 'name': S,
      'glow_map': O, 'glow_colour': {'type': 'array', 'items': N}, 'glow_strength': N, 'fx_colour': O, 'stretch': {},
      'vary': O, 'glb': S, 'height': N, 'triangles': I, 'stray': N, 'texture': S, 'picture': S, 'seamless': B,
      'repeat': N, 'picture_size': I, 'solids': I, 'material': S, 'turn': N, 'record': B, 'try_only': B,
      'crevices': N, 'texture_strength': N, 'fit': O, 'record_kind': S}, []),
    ('vary_model', 'Variants of a model', WRITE,
     'Variants of one model, alike and none the same, for natural scenery: each a copy (game_model = a mesh the game '
     'has, or nif = a .nif on this PC) reshaped from its own seed (seed, seed + 1, ...: count of them, 1-16), named '
     'name01, name02... Amounts (each the most; a seed picks half to all of it, and which way): bend (the top moves '
     'sideways this share of the height, 0-1: a lean of the stem), twist (degrees the top turns round the upright), '
     'wave (a sine sway up it, share of the height, 0-0.5), taper (the top this much wider + or narrower -), lean '
     '(degrees it tips over), noise (smooth lumps, share of its size, 0-0.3: rocks, gnarled trunks). The foot stays '
     'put; normals bend with the surface; a mesh with collision keeps it (its lowest third then holds still). Plants: '
     'bend 0.15, twist 40, wave 0.05; trees bend 0.12, twist 30, lean 4. Rocks: their collision is Havok\'s '
     'compressed mesh, which can\'t be reshaped (the parts touching it hold still): vary rocks by turn and scale where '
     'placed. key = a record (instead of game_model / nif): a family as Tools > Vary keeps it (a copy of the record a '
     'variant, its recipe kept, one Undo; amounts left out: the kind\'s preset), shown in its Families tab. Without '
     'key: retexture_map as import_model; import_model\'s vary {seed, bend, ...} makes one; returns the model paths, '
     'for records\' MODL.',
     {'game_model': S, 'nif': S, 'count': N, 'seed': N, 'name': S, 'bend': N, 'twist': N, 'wave': N, 'taper': N,
      'lean': N, 'noise': N, 'retexture_map': O, 'key': S}, []),
    ('game_texture', 'A game texture as a picture', READ,
     'One of the game\'s textures (a path as get_record or import_model\'s error lists them, textures\\...) written '
     'as a .png on this PC (file), to repaint and give back through import_model\'s retexture_map or import_texture: '
     'a retexture that starts from the game\'s own picture keeps its shading and fits the mesh. size: at most this '
     'wide (default 1024; the game\'s own picture when smaller). Also shown to you as an image.',
     {'path': S, 'size': I}, ['path']),
    ('import_texture', 'Import a texture', WRITE,
     'A .png (made the game\'s .dds, with mipmaps) or .dds on this PC kept as textures\\<plugin>\\<name>.dds for the '
     'plugin (texture sets, retextures). Save copies it beside the plugin. seamless: its edges blended so it repeats '
     'with no visible join (a .png/.jpg); normal_map: also <name>_n.dds made from it (its brightness as height).',
     {'file': S, 'name': S, 'seamless': B, 'normal_map': B}, ['file']),
    ('import_sound', 'Import a sound', WRITE,
     'A sound (.wav) or music track from this PC as a new sound record (kind sound | music; loop; marker: also a sound '
     'marker to place). Returns its keys.', {'file': S, 'edid': S, 'kind': S, 'loop': B, 'marker': B}, ['file']),
    ('voice_line', 'Voice a line', WRITE,
     'Give a dialogue response (info key from person_dialogue) a voice: speak = Windows\' own voice reading its text; '
     'file = a recording on this PC (.wav 16-bit PCM, or .fuz / .xwm), e.g. one you made with a speech tool; remove '
     'takes it away. n = which spoken line of the response (from 1). Save makes the lip file.',
     {'info': S, 'n': I, 'speak': B, 'file': S, 'remove': B, 'vt': S}, ['info']),
    ('quest_flow', 'Quest flow', READ,
     'Quests without scripts, as Skyforge\'s quest flow makes them (steps: when this happens, then that; journal, '
     'objectives, dialogue trees). No arguments: the plugin\'s flow quests. quest: one quest\'s flow and its problems. '
     'new_title: a new quest (a change; edid: its editor ID, e.g. your plugin\'s prefix + a word). ' + FLOW_HELP,
     {'quest': S, 'new_title': S, 'edid': S}, []),
    ('set_quest_flow', 'Change a quest flow', WRITE,
     'Make a quest again from its whole flow (as quest_flow returns it, changed): stages, journal, objectives, '
     'aliases, dialogue and the shipped scripts. One Undo. Returns the flow and its problems. ' + FLOW_HELP,
     {'quest': S, 'flow': O, 'label': S}, ['quest', 'flow']),
    ('person_dialogue', 'A person\'s dialogue', READ,
     'What a character (NPC_ key) says: their lines by topic, with each response\'s info key (for voice_line, '
     'edit_dialogue_line).', {'npc': S}, ['npc']),
    ('add_dialogue', 'Add a line', WRITE,
     'A new line for a character, as the Creation Kit makes it: player = what the player says (a new topic), says = '
     'the answer, only when talking to them; greeting: true = what they say when you talk to them (their Hello); '
     'topic = a topic key to answer in instead. For quest dialogue with choices, use the quest flow.',
     {'npc': S, 'says': S, 'player': S, 'greeting': B, 'topic': S}, ['npc', 'says']),
    ('edit_dialogue_line', 'Change a line', WRITE, 'A response\'s text (info key; n: which spoken line).',
     {'info': S, 'text': S, 'n': I}, ['info', 'text']),
    ('thing_properties', 'A placed thing\'s properties', READ,
     'A placed thing\'s properties (flags, owner, lock, enable parent, linked refs, light, editor ID, count, '
     'teleport...) with the names set_thing_properties takes, and its card.', {'ref': S}, ['ref']),
    ('set_thing_properties', 'Set placed things\' properties', WRITE,
     'Set properties on placed things ({name: value}, the names thing_properties shows; e.g. owner, lock, parent '
     '(enable parent), rflag {bit, on}). One Undo.', {'refs': {'type': 'array', 'items': S}, 'set': O}, ['refs', 'set']),
    ('furnish_room', 'Furnish a room', WRITE,
     'Furnish the room round a point of the open place (or place) as that kind of place is in the game (kind: inn, '
     'house, castle, store... default: the place\'s own), with lights; fullness sparse | normal | full; owner = a '
     'faction or person key; navmesh: made again round what\'s placed. One Undo.',
     {'x': N, 'y': N, 'z': N, 'place': S, 'kind': S, 'fullness': S, 'seed': I, 'owner': S, 'navmesh': B}, ['x', 'y', 'z']),
    ('dress_thing', 'Dress a table or shelf', WRITE,
     'Dress one placed table, shelf, counter, desk or dresser (key from place_objects or look_around) with a whole set '
     'of things the game put on the same model in one of its own places: food, tankards, candles, books, wares, as they '
     'lay there. Calling it again on the same piece replaces its earlier dressing (another seed, another example). '
     'Refused when the piece already holds things of its own, or when the game never dresses that model. One Undo.',
     {'key': S, 'place': S, 'seed': I}, ['key']),
    ('build_house', 'Build a house', WRITE,
     'A furnished house interior rebuilt from one of the game\'s own houses, with a navmesh. For a PLAYER HOME pass '
     'home: true (owned bed, contents kept, a location of its own: nothing else needed). size small | medium | large | '
     'huge; kind home | noble...; kit: Whiterun (plains wood, also for farmhouses, cottages, shacks), Riften (wood), '
     'Windhelm (Nordic stone), Solitude (Imperial), Markarth (Dwemer stone), Orc longhouse, Raven Rock (the answer '
     'lists those this load order has; a word of a name is enough; seed picks another house). Takes up to a minute the '
     'first time. Returns the place key, its entrance point and door ({key, base}), for build_outside next. edid: the '
     'cell\'s editor ID (default from the name; give one with your plugin\'s prefix).',
     {'name': S, 'kit': S, 'size': S, 'kind': S, 'seed': I, 'furnish': B, 'home': B, 'navmesh': B, 'edid': S}, ['name']),
    ('build_dungeon', 'Build a dungeon', WRITE,
     'A new dungeon interior from the game\'s own pieces (style: a label or id from the styles returned, e.g. Nordic '
     'tomb / nordic, Imperial fort, a cave, or a style of your own (own:<file>: your pieces twinned to the game\'s, '
     'check_dungeon_style first); size small | medium | large; contents furnish | empty; options: sprawl, '
     'complexity, climb, loot, danger, water). The first time Skyforge learns the game\'s dungeons (a minute or two), '
     'and furnishing learns the game\'s rooms (several minutes, once). into: an interior there already, made again '
     'inside it (everything in it taken out; link_doors its door to the one outside again). A style of your own also '
     'puts back the game pieces it left out wherever leaving them out showed the void (put_back; holes: still found) '
     'and scatters its "dress" decor (dressed). Returns the place, its rooms, entrance point and door ({key, base}).',
     {'name': S, 'style': S, 'size': S, 'seed': I, 'contents': S, 'options': O, 'edid': S, 'into': S}, ['name']),
    ('check_interior', 'Check an interior', READ,
     'Everything a visitor would find wrong in an interior, in one call (run it after building or changing one): floor '
     'the navmesh doesn\'t reach from the doors (people stand still there; generate_navmesh again), doors that can\'t be '
     'walked to from the way in or put you where there is no floor, floor under the cell\'s water (a copied look brings '
     'its water: switch it off with POST /api/cell/props), and openings into the void (as find_holes). findings: '
     '[{kind, level fix | look, text, at, keys}]; navmesh_share: how much of the floor the navmesh reaches. place: an '
     'interior\'s key (default the place open); holes: false skips the slow void look (a minute or two in a big place).',
     {'place': S, 'holes': B}, []),
    ('ease_road', 'Ease a steep road', WRITE,
     'Where a road climbs steeper than max_deg (default 28) - typically where it meets ground levelled for a town, a '
     'temple or a fort - lay an even ramp from the good ground before to the good ground after, the road\'s width '
     '(default 700), eased into the land either side; things on moved ground move with it. A steep run longer than 1,600 '
     'along the road is a cliff: listed in cliffs, not forced. line: a kept road\'s id (GET /api/lines), or points '
     '[[x, y], ...] along the road; world. One Undo for the road; preview: true says what it would do. Then lay the '
     'road\'s pieces again over it (re-lay the line).',
     {'line': S, 'points': {'type': 'array'}, 'world': S, 'max_deg': N, 'width': N, 'preview': B}, []),
    ('remove_building', 'Remove a building whole', WRITE,
     'A building outside taken away with what belongs to it: pieces standing over and round its outline (porches, '
     'stairs, chimneys, walkways to the door) and walkways, piers, docks and boats joined on to them; ground the unsaved '
     'edits changed there put back to the load order\'s (ground: false keeps it). key: the building\'s placed thing. '
     'preview: true lists what would go and changes nothing. One Undo. (Black Marsh: houses taken out of copied towns '
     'had left their walkways, stairs, boats and dug ground behind.)',
     {'key': S, 'world': S, 'ground': B, 'preview': B}, ['key']),
    ('find_holes', 'Find holes into the void', READ,
     'Where an interior shows the void to someone walking it: its floor walked from its doors; from spots over it, '
     'looks all round and up at eye height; a look that meets nothing, or meets a wall from behind (drawn one-sided, '
     'the void behind it shows), went out. Each: at (where it went out), from (where it was seen), why (open | back '
     'face), near (the things nearest it). place: an interior\'s key (default the place open). A minute or two for a '
     'big dungeon.',
     {'place': S}, []),
    ('check_dungeon_style', 'Check a dungeon style of your own', READ,
     'A dungeon style of your own (a style file twinning your pieces to a game style\'s: Help > Making a dungeon '
     'style of your own) checked: each twin against its game piece (footprint, floor height, the openings in each '
     'side, collision) with what is off and where; names not found; how many of the game style\'s sections the twins '
     'make whole; and coverage.next, the game pieces whose twins would make the most more whole. piece: only that '
     'game piece\'s (or your piece\'s) twin. Build with it: build_dungeon with its style.',
     {'style': S, 'piece': S}, ['style']),
    ('ground_at', 'Ground height', READ,
     'The ground\'s height at points outside (unsaved ground edits counted) and the water level there: use it to set z '
     'when placing on the ground (a house\'s or door\'s z; the game sinks a house\'s foot a little into the ground). '
     'things: true also lists what stands within 400 of each point (roads, triggers and markers first), so land shapes '
     'and houses keep off roads. points: [[x, y], ...] (up to 200); world: a worldspace by editor ID (Tamriel), key or '
     'the key of one of its cells; default the open one.',
     {'points': {'type': 'array', 'items': {'type': 'array', 'items': N}}, 'world': S, 'things': B}, ['points']),
    ('where_is', 'Where is a place', READ,
     'A named place outside (a town, village, fort, camp: anything with a map marker) in plain geography: its middle, '
     'the doors into its buildings and what each leads to (the inn, the shops, houses), and round it in eight directions '
     'where water starts and the first dry ground beyond it (across), and whether the ground rises there. Use it '
     'first for "across the river from X", "north of X", "by X\'s inn". Example: {"name": "Riverwood"}.',
     {'name': S, 'world': S}, ['name']),
    ('find_spot', 'Find a spot to build', READ,
     'Where a house, dungeon entrance or camp can stand outside: flat, dry, clear spots ranked best first, each with '
     'its x, y, ground z and the facing toward what it should face. near: "water" (a river, lake or sea shore, not in '
     'it), "road", "cliff" (level ground with a cliff at least 300 high rising behind: entrance_at is where a cave or '
     'tomb door goes at its foot, facing away from it) or "islet" (dry ground with water all round). cliff and islet '
     'keep away from map markers (near_place names one that is close). radius up to 16 cells (65,536). In an outdoor cell (place, a key from find_places; default the open one) or round x, y within '
     'radius. size: half the building\'s width (default 500). Use its x, y and facing for build_outside.',
     {'place': S, 'x': N, 'y': N, 'radius': N, 'near': {'type': 'string', 'enum': ['water', 'road', 'cliff', 'islet']}, 'size': N,
      'world': S}, []),
    ('door_outside', 'Door to outside', WRITE,
     'Give an interior\'s door its other side outside: a door (the same kind, or base) placed on the ground at x, y in an '
     'outdoor cell (place: a key from find_places), the two leading to each other. Best against a building\'s wall: '
     'with no rz the door turns its back to the nearest wall; the answer says how far that wall is, and when no '
     'building is near it lists the nearest buildings\' walls to move it to. Returns the new door\'s key.',
     {'door': S, 'place': S, 'x': N, 'y': N, 'rz': N, 'base': S}, ['door', 'place', 'x', 'y']),
    ('build_outside', 'Build the outside', WRITE,
     'The outside of a new interior, as the game has it: the building that stands round the front door of the game\'s '
     'house (or tomb, fort, cave) the interior was built from (build_house / build_dungeon / new_interior remember it; '
     'like = another game interior, by key or editor ID, to copy that one\'s outside instead), put with its middle at '
     'x, y in an outdoor cell (place: a key from find_places), its door facing `facing` degrees (0 north, 90 east, 180 '
     'south), the ground levelled under it (flatten), trees, rocks and plants inside it taken away (clear), and its door '
     'leading into the interior\'s door (door: its key; found when the interior has one free door). Use this, not '
     'door_outside, for a house or dungeon of your own. A dungeon built with a dungeon style of your own whose style '
     'file names its own entrances gets one of those instead (entrance: its name, default the first). One Undo. '
     'GET /api/exterior?interior= says first what would be built and how wide it is.',
     {'interior': S, 'place': S, 'x': N, 'y': N, 'facing': N, 'door': S, 'like': S, 'flatten': B, 'clear': B, 'entrance': S,
      'allow_road': dict(B, description='Build even where levelling would move a road (refused otherwise).'),
      'building': dict(S, description='One of the game\'s buildings to use instead (its key from list_buildings): a '
                       'different house each time.')},
     ['interior', 'place', 'x', 'y']),
    ('list_buildings', 'List the game\'s buildings', READ,
     'The game\'s buildings outside, by style (Whiterun, Riften, Solitude, Windhelm, Markarth, Farmhouse, Winterhold, Orc '
     'longhouse, Raven Rock, Skaal village, Telvanni, Dawnguard castle...): key, size in game units (width, depth, '
     'height), class (small / medium / large), whether it has a door, how often the game places it, and the interiors '
     'its door leads to. style: one style; size: small, medium or large; door: only those with a door (default); '
     'query: words of the editor ID. Pick one and give its key to build_outside (building) for variety.',
     {'style': S, 'size': S, 'door': B, 'query': S, 'limit': N}, []),
    ('copy_layout', 'Copy a game place\'s layout', WRITE,
     'A whole game place laid out again in your world, the way Bethesda placed it: a town, a temple, a fort (from_place: '
     'a location\'s editor ID such as MorthalLocation, RagnvaldLocation; or from_x, from_y, r in from_world, default '
     'Tamriel). Its placed pieces go with their middle at x, y (world: the world to build in, or place: an outdoor cell), '
     'turned `turn` degrees clockwise; swap {game model path or editor ID: your record (editor ID or key)} puts your '
     'own twin of a piece in its place (a repainted kit); swap_only leaves out pieces without a twin (keep_types: kinds '
     'kept anyway, e.g. ["CONT", "FURN", "LIGH"]). ground: copy (the ground made the shape the game\'s is there, the '
     'middle at `level`, default the ground there or just above the water), flatten, or keep. Trees, rocks and plants '
     'inside are taken away (clear). People, markers, snow and landscape are left out; load doors come locked '
     '(Requires key) until you build what\'s behind them. near: look this far round x, y for the spot where it stands '
     'on the most dry, even ground (a town by a lake). preview: what would come, nothing changed. One Undo.',
     {'x': N, 'y': N, 'world': S, 'place': S, 'from_place': S, 'from_world': S, 'from_x': N, 'from_y': N, 'r': N,
      'turn': N, 'swap': O, 'swap_only': B, 'keep_types': {'type': 'array', 'items': S}, 'skip': {'type': 'array', 'items': S},
      'ground': S, 'level': N, 'clear': B, 'preview': B, 'near': N, 'match_water': B}, ['x', 'y']),
    ('plan_picture', 'Picture from above', READ,
     'A plan of a place seen from above as a picture (north up): outside the ground shaded by height with water blue; '
     'things as their outlines by kind (buildings, trees, rocks, roads, furniture, containers, doors with a tick the way '
     'they face, people as dots), what the plugin added or changed outlined in cyan. Look at it after building to check '
     'a door faces open ground, a house isn\'t on a road, a room is furnished. Inside, things above `below` (ceilings) '
     'are left out. place: an interior or outdoor cell key; x, y, radius: the area (outside default the cell). The '
     'picture is also saved for the user (file).',
     {'place': S, 'x': N, 'y': N, 'radius': N, 'size': I, 'below': N}, []),
    ('check_placed', 'Check what was placed', READ,
     'Outside: things the plugin placed or moved that float over the ground or the water, are buried in the ground, '
     'are sunk under the cell\'s water, or (doors, chests, beds, lights) stand in water (by their bounds), with the z '
     'that sets a floating one down. Things meant for water (reeds, lilies, piers, posts, boats, wrecks, rocks) aren\'t '
     'said. place: an outdoor cell key; x, y, radius (default 1.5 cells round the cell).',
     {'place': S, 'x': N, 'y': N, 'radius': N}, []),
    ('new_world_from_heightmap', 'New world from a height map', WRITE,
     'A whole landmass as a worldspace of the plugin\'s own, from a greyscale height picture on this PC (16-bit PNG '
     'best): crop [left, top, right, bottom] in its pixels, px_per_cell = its pixels a game cell (Skyrim\'s own land has '
     '32 height points a cell), turn = degrees clockwise, sea = the picture\'s value at sea level, vscale = game units '
     'per picture unit, sea_z = the sea\'s game height. At most 128 x 128 cells. preview: true says how many cells it '
     'would make, making nothing. The heights are kept in a file of their own (not in the edits), so even a big world '
     'keeps Undo and recovery small. Shaping as the game\'s regions are: curve [[in, out], ...] (heights over the sea '
     'in game units) presses or lifts bands of height, e.g. a swamp [[0, 30], [600, 110], [3000, 260], [7000, 800], '
     '[13000, 3000]]: wide flats just above the water, hills kept; detail [{region: "Marsh", upto: 1024, from: -200, '
     'to: 300, fade: 900}, ...] adds a game region\'s own small-scale roughness to a band of height (the picture keeps '
     'the large shapes). paint [{region: "Marsh", from: -2000, to: 500, fade: 500, drop: ["snow", "ice"]}, ...] paints the '
     'ground as those regions of the game do, by height bands (drop leaves out textures whose editor IDs hold a word; a '
     'band\'s own swap {"LSnow01": "LRocks01"} changes one in that band only: snowy mountains made rock); '
     'swap {"LFrozenMarshGrass01": "LReachGrass01"} replaces one everywhere. Measure the result against the region '
     'before building. One Undo. Returns the world key and '
     'its middle cell. Before building on it, look '
     'at it with plan_picture (a large radius) and check it lies as the picture does: north up, coasts where they '
     'should be (a picture whose land is turned from the game\'s needs turn; measure it on land the game also has).',
     {'file': S, 'name': S, 'px_per_cell': N, 'crop': {'type': 'array', 'items': N}, 'turn': N, 'sea': N,
      'vscale': N, 'sea_z': N, 'edid': S, 'like': S, 'ltex': S, 'preview': B,
      'curve': {'type': 'array', 'items': {'type': 'array', 'items': N}}, 'detail': {'type': 'array', 'items': O},
      'seed': I, 'paint': {'type': 'array', 'items': O}, 'swap': O}, ['file', 'name']),
    ('navmesh_world', 'Navmesh a whole world', WRITE,
     'Navmesh for every land cell of a worldspace of the plugin\'s own, as a job that runs in the background (2-7 s a '
     'cell; a 100 x 120 cell world takes hours): action "start" (rect [x0, y0, x1, y1] in cells for part of it; workers '
     '1-3 processes, default 1), "status" (cells done of the total, the cell it is on, seconds left), "stop". Each cell is '
     'kept as soon as it is made and joined to the cells round it; start again carries on, making again only cells whose '
     'ground or things changed. Cells all under water get none; a cell whose navmesh the edits hold (generate_navmesh, '
     'edited by hand) keeps that one. The first start is one Undo step for the whole job. wait: seconds to wait for it to '
     'end before answering (at most 600).',
     {'world': S, 'action': {'type': 'string', 'enum': ['start', 'status', 'stop']}, 'rect': {'type': 'array', 'items': I},
      'workers': I, 'wait': N}, ['world']),
    ('world_checklist', 'What a world still needs', READ,
     'For a worldspace of the plugin\'s own: what it still lacks before it\'s ready to play (things placed, navmesh by '
     'cell, map markers, distant land, border, a way in, checks), each with the tool or route that makes it. Run it after '
     'each part of building a world, and before ask_user_to_save.', {'world': S}, ['world']),
    ('dress_world', 'Dress a whole world', WRITE,
     'Trees, plants and rocks over every cell of a world made from a height map, as regions of the game have theirs '
     '(Skyrim\'s hold 25-45 things a cell), by bands of height over the sea: bands [{region: "Marsh", from: -500, to: '
     '600, fade: 400, density: 1 (the game\'s), wade: 0 (how deep in water things may stand), palette: {"MyMod_TreeBig01": '
     '2, "MyMod_PlantReed01": 5} (base keys or editor IDs, or a family as a range of editor IDs, "MyMod_Cypress01-12": '
     'one choice, its share split among its members, each placed one of them at random; ranges work as targets too; replaces that family of the region\'s things, weights are '
     'shares; a value may be {weight, scale: [lo, hi], family: tree | rock | plant}: giants at [2.5, 3.2]; or {with: '
     '"MyMod_TreeGiant01", scale}: one placed at the foot of each of those, not by share; {hang: tree(s), count: [1, 3], '
     'scale}: hung in the crown of each, the model origin its top (Spanish moss); {span: tree(s), chance: 0.3, '
     'scale: [0.6, 1.5]}: from a share of those to the nearest other, the model drawn from its origin along +x, turned '
     'and scaled to reach (lianas); {place: "water", weight, depth: [20, 300], scale}: on the face of the water where it is '
     'that deep (lily pads; weight = a share of the number a cell of the region with palette_mode all, else things a cell of '
     'water)), '
     'palette_mode: "replace" | "all" (the whole palette instead of all the region\'s things, weights = shares of '
     'everything placed) | "add" (weights = things a cell)}, ...]. Each band scatters as its region does '
     '(slope preferences, spacing, groves, scale; seated by the model\'s foot), off road textures, off what the plugin '
     'already placed (buildings, road pieces: their footprints) and out of keep_out [[x0, y0, x1, y1], ...] (game units: '
     'where towns will go). preview: true works out a sample (sample pieces of 4 x 4 cells, 12) and says what the whole '
     'world would get by band and kind, how long it takes and how big the file and plugin grow; nothing made. Without '
     'preview it waits for the whole world (minutes) and is one Undo. The things live in a file of their own, not the '
     'edits; each can still be moved or deleted like any placed thing. Dressing again replaces the earlier dressing. '
     'The result says how many stand in water (within what their band wades; floating and hung things are not '
     'standing) and too_deep (should be 0); GET '
     '/api/world/dress/check?world= checks again after hand changes.',
     {'world': S, 'bands': {'type': 'array', 'items': O}, 'keep_out': {'type': 'array', 'items': {'type': 'array', 'items': N}},
      'seed': I, 'preview': B, 'sample': I}, ['world', 'bands']),
    ('flatten_ground', 'Level the ground', WRITE,
     'Level the ground outside round a point (x, y) for a yard, a house\'s footing or a terrace: inside the radius r '
     'it becomes level (default: the height at the point), the outer edge share (0.4) blends into the ground round '
     'it. Things standing on the ground there move with it; road pieces moved are warned about. One Undo.',
     {'x': N, 'y': N, 'r': N, 'level': N, 'edge': N, 'world': S}, ['x', 'y', 'r']),
    ('place_map_marker', 'Place a map marker', WRITE,
     "A map marker outside, as the game's own (MapMarker, persistent): name (what the map shows), type (a name such as "
     'City, Town, Settlement, Cave, Camp, Fort, Nordic ruin, Dwemer ruin, Shipwreck, Grove, Landmark, Farm, Mine, '
     'Shrine, Docks, or its number), at x, y (z: the ground there, or the water over it, unless given). visible: on the '
     'map from the start; travel: fast travel from the start; neither = found by the player coming near, as most of '
     "the game's. world: the worldspace (default the open outdoor place's). One Undo. A world of your own also wants "
     'its world map fitted (skyforge_api POST /api/world/mapfit {id: world}) and its distant land (POST '
     "/api/lod/generate {world}), or the game's map shows it black; and where dragons fly, its max height data (POST "
     '/api/world/flyheight {id: world}), or they fly through its mountains.',
     {'name': S, 'x': N, 'y': N, 'z': N, 'type': S, 'visible': B, 'travel': B, 'world': S}, ['name', 'x', 'y']),
    ('lay_road', 'Lay a road', WRITE,
     'A road outside along a line of points: the game\'s own road pieces (RoadStraight01, long ones where it runs '
     'straight, an end piece at each end) turned and pitched along it as the game lays them, the ground bedded under '
     'them (cut and fill eased back), plants under the stone taken up, things on moved ground moved with it, level '
     'boardwalks over water no deeper than wade (deeper is gone round). points: [x, y] pairs, or keys of placed things '
     'or outdoor cells (two places: a road between them). follow (true): find a way over the ground between the points, '
     'round steep slopes, deep water and buildings, a province apart if need be (a road over ~30 cells is refused with the '
     'way found, in stretches to lay one by one); false: exactly along them. kind path: a painted dirt path with '
     'stones along it instead. kind stones: an old paved road of single worn stones made for this road (no pieces, no '
     'kerbs, no repeating pattern: uneven flagstones packed close with mud joints, sunk, cracked and missing more '
     'towards the edges), one Static a cell made with it (mesh, far versions, Has distant LOD), dirt painted under it; '
     'stones: {keep (0.85: 1 as near a town, lower for a road gone to ruin), texture, normal (another stone), name (the '
     'records\' editor-ID start)}; up a cliff it zigzags on a narrow shelf, its faces steep with rock on them. look: auto (as the game\'s roads near it), stone, snow, reach, rift, or the start of a '
     'road set of a plugin\'s own (MyMod_Road: its MyMod_RoadStraight01, StraightLong01/02, Straight01End, the Chunk pieces, '
     'and MyMod_WalkwayFull03). kit: pieces named one by one by record key {straight, long: [..], end, walk, chunks: '
     '[..]}; kit.float: a causeway that floats, [{key, length (its +Y run, 256), turn (degrees to the right over it, 0)}] '
     '(each piece\'s middle at its origin, entered at its -Y end), laid end to end over water at any depth instead of '
     'boardwalks, each on the water\'s level rolled and pitched up to float_roll degrees (1.5) and bobbing float_bob (1.5); '
     'kit.float_end: its ramp onto land (key or {key, length}; its high end at -Y). kit.chain: short pieces laid end to '
     'end on the ground instead of the game\'s road shape (a log or stone causeway): [{key, length (256), half_width '
     '(128), sink (0)}] or their editor IDs\' start (MyMod_Logs: lengths and widths from the bounds, ...End01 the end '
     'piece), each along the line over its own length, pitched with the ground and bedded; kit.chain_end: the piece at '
     'each end, its +Y out of the road ({key, flip: true} for one facing in, such as steps up). verge (true): the ground '
     'beside a road painted as the game\'s are (measured over Tamriel): its dirt full under it, fading out unevenly '
     'past its sides, gravel in patches; false for none, or {texture, patch: landscape texture keys, width: a ground '
     'kit\'s dirt width}. seed: another pattern. max_grade: rise '
     'over run (0.2). A way steeper than max_grade even when gone round zigzags up in switchbacks (switchbacks: true): '
     'legs at the grade joined by level landings turn_radius round (640), cut into the slope, the game\'s cliff rocks '
     'on faces steeper than ~35 degrees (walls: true for them along the whole road, false for none; wall: a rock '
     'piece). preview: true changes nothing and returns the plan. Works in the game\'s worlds and the plugin\'s '
     'own. One Undo. Then plan_picture to look, and generate_navmesh for the cells so people walk it.',
     {'points': {'type': 'array', 'items': {'anyOf': [{'type': 'array', 'items': N}, S]}}, 'world': S, 'kind': S,
      'look': S, 'follow': B, 'max_grade': N, 'wade': N, 'width': N, 'clear': B, 'preview': B, 'switchbacks': B,
      'turn_radius': N, 'walls': B, 'wall': S, 'kit': {'type': 'object'}, 'float_roll': N, 'float_bob': N,
      'verge': {'anyOf': [B, {'type': 'object'}]}, 'seed': N, 'stones': {'type': 'object'}}, ['points']),
    ('shape_path', 'Shape a sloped path', WRITE,
     'Cut and bank the ground outside into a bench along a line of points: level across, at an even grade from the '
     'first point\'s height to the last\'s (or at grade, rise over run from the first point: + up, - down; or from_z / '
     'to_z), cut into the uphill side, banked up on the downhill side, the rims eased back into the ground. Where a '
     'face comes out steeper than the game leaves bare ground (~35 degrees) and 160 or more high, the game\'s cliff '
     'rocks go on it as on its road banks (the RockCliff pieces placed nearby, else RockCliff03 / 06; wall: a rock '
     'piece\'s key or editor ID; walls: false for none). Things on moved ground move with it; road pieces on it are '
     'warned about. width: 972 (a road piece\'s). For a road up a mountainside: shape_path, then lay_road along it '
     'with follow: false. preview: true changes nothing. One Undo.',
     {'points': {'type': 'array', 'items': {'type': 'array', 'items': N}}, 'world': S, 'width': N, 'grade': N,
      'from_z': N, 'to_z': N, 'walls': B, 'wall': S, 'preview': B}, ['points']),
    ('ramp_ground', 'Make a ramp', WRITE,
     'The Ground card\'s Ramp: an even slope between start and end ([x, y], or [x, y, z] to set its height there; '
     'else the ground\'s), width wide (512), eased into the ground either side. Things on moved ground move with it. '
     'walls: true puts the game\'s cliff rocks on faces steeper than ~35 degrees. preview: true changes nothing. One Undo.',
     {'start': {'type': 'array', 'items': N}, 'end': {'type': 'array', 'items': N}, 'world': S, 'width': N,
      'walls': B, 'preview': B}, ['start', 'end']),
    ('shape_land', 'Shape the land', WRITE,
     'One land shape outside in one call: kind hill, mountain, plateau, lake, valley or river, its middle at x, y '
     '(world units), size small / medium / large (or r: radius and height in game units). A valley or river runs '
     'from x, y to `to` [x, y]. Things on the ground there move with it; roads moved are warned about. scatter: true '
     'grows trees and rocks on it as the region has them. world: default the open outdoor place\'s. preview: true '
     'changes nothing. One Undo. Example: {"kind": "hill", "x": 24000, "y": -46000, "size": "small"}.',
     {'kind': S, 'x': N, 'y': N, 'size': S, 'to': {'type': 'array', 'items': N}, 'r': N, 'height': N, 'world': S,
      'scatter': B, 'preview': B}, ['kind', 'x', 'y']),
    ('new_character', 'Make a new character', WRITE,
     'A new character (NPC) in one call: name, race (Nord, Imperial, Breton, Redguard, Dark Elf, High Elf, Wood Elf, '
     'Orc, Khajiit, Argonian), sex (female / male) and job (blacksmith, merchant, innkeeper, farmer, guard, hunter, '
     'miner, priest, bard, alchemist, mage, warrior...). Skyforge copies the game character nearest that and gives it '
     'the class and outfit the game gives that job. Returns its key: then place_objects it, and add_dialogue its lines.',
     {'name': S, 'race': S, 'sex': S, 'job': S, 'edid': S}, ['name']),
    ('check_plugin', 'Check the plugin', READ,
     'Skyforge\'s checks over the plugin and the load order (missing masters, ITMs, deleted references, light plugin '
     'limits, characters placed on a leveled list, Check my mod\'s warnings) and over the plugin\'s own models (missing '
     'meshes or textures, collision not as the game builds it, models the game can\'t see before Save). Run it before '
     'asking the user to save, and fix every "fix" finding.', {}, []),
    ('tell_user', 'Tell the user', READ,
     'One or two plain sentences for the user, shown in Skyforge\'s Agent activity panel beside every call you make: '
     'say what you\'re about to build before each part, and what you found when something didn\'t work.',
     {'text': S}, ['text']),
    ('ask_user_to_save', 'Ask the user to save', READ,
     'Ask the user, in Skyforge\'s window, to save the plugin (you never save yourself). Say why in a few words.',
     {'why': S}, []),
]

NOLOCK = {'skyforge_api', 'skyforge_api_routes', 'import_model', 'vary_model', 'make_model', 'import_texture', 'game_texture', 'import_sound', 'voice_line',
          'quest_flow', 'set_quest_flow', 'person_dialogue', 'add_dialogue', 'edit_dialogue_line', 'thing_properties',
          'set_thing_properties', 'furnish_room', 'dress_thing', 'build_house', 'build_dungeon', 'check_dungeon_style', 'find_holes', 'check_interior', 'check_plugin', 'ask_user_to_save',
          'tell_user', 'ground_at', 'flatten_ground', 'build_outside', 'list_buildings', 'copy_layout', 'plan_picture', 'check_placed', 'new_world_from_heightmap', 'world_checklist',
          'place_map_marker', 'lay_road', 'dress_world', 'navmesh_world', 'shape_path', 'ramp_ground', 'shape_land', 'where_is'}
FUNCS = {t[0]: globals()['x_' + t[0]] for t in TOOLS}

# (new buildings and homesteads: buildtools.py, building builder part 4)
import buildtools                                       # noqa: E402
TOOLS += buildtools.TOOLS
NOLOCK |= buildtools.NOLOCK
FUNCS.update(buildtools.FUNCS)

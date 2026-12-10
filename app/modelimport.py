"""Model Maker › Import… (and the agents' import_model with a .glb): a model made elsewhere (an AI tool's picture-to-3D
output, Blender's, Meshy's, Tripo's: .glb or .gltf; or a .nif) becomes a game-ready Skyrim SE mesh the way Model
Maker's own are: cleaned, stood up at a chosen size, reduced to a triangle budget, given its look and collision,
written by nifmake, checked, and kept with the plugin's imported files until Save, with a Static record.

Steps (each kept while its inputs stay the same, so moving the Size slider doesn't reduce again):
  read      gltf.read (glTF is Y-up: turned Z-up, its front to -Y) or nif.mesh_from_nif
  clean     loose crumbs and thin stray bits off (meshtidy.drop_loose, drop_thin), when Stray bits is above 0
  reduce    meshtidy.reduce to the triangle budget (the model's own scale: sized afterwards)
  place     turned, middle over the origin, foot on the ground, scaled to the height in game units
  look      its own texture coordinates and pictures when every part has them (a normal map: its own, else made
            from its picture); otherwise a picture of its own (meshlook.atlas) painted from the chosen texture laid on
            in the world (or its corner colours), with the full model's carving baked into a normal map
  collision meshlook.hulls: convex solids, static layer, the chosen Havok material; read back by havok.py
  make      meshes\\<plugin>\\<name>.nif + textures\\<plugin>\\<name>.dds and _n.dds, one Undo, a Static record (a
            second Undo, as Model Maker's), the recipe in cache\\modelmaker\\<plugin>\\<name>.json and the source file
            beside it (_sources\\), so it opens again to change

Preview and Make run as a job in a thread (the reduce of an AI model's 150,000 triangles takes about ten seconds);
the page asks GET /api/modelimport/job how far it is. Part of the server (bound like the others)."""
import base64
import hashlib
import json
import os
import threading
import time

import assets
import dds
import gltf
import home
import meshlook
import meshtidy
import modelfit
import modelserve
import nif
import nifmake

S = None
PREVIEW = modelserve.PREVIEW + 'import\\'
BUDGETS = [('Small prop', 1500), ('Prop', 4000), ('Big piece', 10000)]
MOST_TRIS = 20000
AI_WORDS = ('comfyui', 'hunyuan', 'trellis', 'meshy', 'tripo', 'rodin', 'triposr', 'instantmesh', 'stable fast 3d')
_SRC = {}                  # token -> a model read (the last few)
_STEP = {}                 # (token, step inputs) -> what the step gave (the last few)
_JOB = {'state': 'idle', 'seq': 0}
_JLOCK = threading.RLock()                 # (re-entered: _start answers with job() while holding it)


class ModelImportError(ValueError):
    pass


def bind(server):
    global S
    S = server


# ---------- reading ----------

def _remember(cache, key, value, most):
    if key not in cache and len(cache) >= most:
        cache.pop(next(iter(cache)))
    cache[key] = value


def load(name, data, sidecars=None):
    """A model file's bytes -> its token and what it holds. sidecars: {file name: bytes} (a .gltf's .bin and pictures).
    Kept in memory (the last four)."""
    low = (name or '').lower()
    side = {os.path.basename(k).lower(): v for k, v in (sidecars or {}).items()}
    if low.endswith('.nif') or data[:20] == b'Gamebryo File Format':
        try:
            shapes = nif.mesh_from_nif(data)
        except (nif.NifError, ValueError, IndexError, KeyError) as e:
            raise ModelImportError('%s can\'t be read as a Skyrim mesh: %s' % (name, e))
        if not shapes:
            raise ModelImportError('%s has no shapes to draw.' % name)
        src = {'kind': 'nif', 'shapes': [{'p': list(s['p']), 'i': list(s['i']), 'uv': list(s.get('uv') or []) or None}
                                         for s in shapes],
               'parts': [{'tex': s.get('tex'), 'normal': s.get('nm'), 'alpha': bool(s.get('alpha')),
                          'double': bool(s.get('double'))} for s in shapes],
               'images': [], 'generator': 'nif'}
    else:
        try:
            got = gltf.read(data, lambda uri: side.get(os.path.basename(uri.replace('%20', ' ')).lower()))
        except gltf.GltfError:
            raise
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise ModelImportError('%s can\'t be read as a glTF model: %s' % (name, e))
        shapes, parts = [], []
        for s in got['shapes']:
            m = got['materials'][s['material']] if s.get('material') is not None and s['material'] < len(got['materials']) else {}
            shapes.append({'p': gltf.to_skyrim(s['p']), 'i': s['i'], 'uv': s.get('uv'), 'c': s.get('c'),
                           'n': gltf.to_skyrim(s['n']) if s.get('n') else None})
            parts.append({'image': m.get('image'), 'normal_image': m.get('normal'), 'colour': m.get('colour'),
                          'alpha': m.get('alpha') in ('MASK', 'BLEND'), 'double': bool(m.get('double')) and
                          m.get('alpha') in ('MASK', 'BLEND'), 'name': m.get('name', '')})
        src = {'kind': 'gltf', 'shapes': shapes, 'parts': parts, 'images': got['images'],
               'generator': got.get('generator', '')}
    token = hashlib.sha1(data).hexdigest()[:16]
    src.update(name=os.path.basename(name or 'model'), token=token, data=data, sidecars=sidecars or {})
    _remember(_SRC, token, src, 4)
    return src


def _source(token):
    src = _SRC.get(token or '')
    if not src:
        raise ModelImportError('That model isn\'t open any more: choose its file again.')
    return src


def _own_look(src):
    """True when every part has texture coordinates and a picture of its own (kept as it is)."""
    if src['kind'] == 'nif':
        return all(s.get('uv') for s in src['shapes']) and all(p.get('tex') for p in src['parts'])
    return all(s.get('uv') for s in src['shapes']) and all(p.get('image') is not None for p in src['parts'])


def info(src):
    """What the page and agents are told about a model just read, and the settings suggested for it."""
    m = meshtidy.join(src['shapes'])
    b = meshtidy.bounds(m['p'])
    w, d, h = b[3] - b[0], b[4] - b[1], b[5] - b[2]
    tris = meshtidy.triangles(m)
    ai = any(x in (src.get('generator') or '').lower() for x in AI_WORDS)
    if src['kind'] == 'nif':
        height = round(h)
    elif ai or max(w, d, h) < 4:
        height = 150                    # (a model scaled to a box of about one unit: no real size to go by)
    else:
        height = round(h * 70)          # (metres: the game's 70 units a metre or so)
    pieces = len(meshtidy.pieces(m)) if tris <= 400000 else None
    return {'token': src['token'], 'name': src['name'], 'kind': src['kind'], 'tris': tris, 'points': len(m['p']) // 3,
            'pieces': pieces, 'shapes': len(src['shapes']), 'uv': all(bool(s.get('uv')) for s in src['shapes']),
            'own_look': _own_look(src), 'pictures': len(src.get('images') or []),
            'colours': any(s.get('c') for s in src['shapes']), 'size': [round(x, 3) for x in (w, d, h)],
            'generator': src.get('generator') or '', 'ai': ai,
            'suggest': {'height': max(8, min(4096, height)), 'budget': min(tris, 4000), 'thin': 2.0 if ai else 0.0,
                        'hulls': 1, 'material': 'stone', 'size': 1024, 'tex_units': 128, 'crevices': 0.8, 'tex_strength': 1.0}}


# ---------- the steps ----------

def _clean(src, thin):
    key = (src['token'], 'clean', round(float(thin), 3))
    if key in _STEP:
        return _STEP[key]
    m = meshtidy.join(src['shapes'])
    note = {}
    if thin > 0:
        m, note['loose'] = meshtidy.drop_loose(m)
        b = meshtidy.bounds(m['p'])
        span = max(b[3] - b[0], b[4] - b[1], b[5] - b[2])
        m, note['thin'] = meshtidy.drop_thin(m, span * thin / 100.0)
        m, more = meshtidy.drop_loose(m)
        note['loose'] += more
    if not m['i']:
        raise ModelImportError('Nothing was left once the stray bits were taken off: lower Stray bits.')
    got = (m, note)
    _remember(_STEP, key, got, 6)
    return got


def _reduced(src, thin, budget, progress):
    key = (src['token'], 'reduce', round(float(thin), 3), int(budget))
    if key in _STEP:
        return _STEP[key]
    high, _note = _clean(src, thin)
    m = {k: (list(v) if isinstance(v, list) else v) for k, v in high.items()}
    low = meshtidy.reduce(m, int(budget), deadline=time.time() + 300, progress=progress)
    _remember(_STEP, key, low, 6)
    return low


def _placement(p, height, turn):
    """(scale, middle x, middle y, foot z, turn) that puts the mesh at `height` tall, middle over the origin."""
    b = meshtidy.bounds(p)
    return (height / max(b[5] - b[2], 1e-9), (b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2], float(turn or 0))


def _placed(m, tr):
    import math
    k, cx, cy, z0, turn = tr
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    p = m['p']
    out = dict(m)
    P = [0.0] * len(p)
    for i in range(0, len(p), 3):
        x, y = (p[i] - cx) * k, (p[i + 1] - cy) * k
        P[i], P[i + 1], P[i + 2] = x * c - y * s, x * s + y * c, (p[i + 2] - z0) * k
    out['p'] = P
    if m.get('n'):
        n = m['n']
        N = [0.0] * len(n)
        for i in range(0, len(n), 3):
            N[i], N[i + 1], N[i + 2] = n[i] * c - n[i + 1] * s, n[i] * s + n[i + 1] * c, n[i + 2]
        out['n'] = N
    return out


def _picture(src, opts, size_most):
    """The texture laid on a baked model, as (w, h, RGBA): a game texture or the plugin's (path), or a picture given
    (png/jpeg bytes), made seamless when asked."""
    pic = opts.get('picture')
    if pic:
        w, h, px = _rgba(pic, 'the picture')
        if max(w, h) > size_most:
            nw, nh = meshlook.game_size(w * size_most // max(w, h), h * size_most // max(w, h), size_most)
            px, w, h = meshlook.resize(w, h, px, nw, nh), nw, nh
        if opts.get('seamless'):
            px = meshlook.seamless(w, h, px)
        return w, h, px
    tex = opts.get('texture')
    if tex and tex != 'own':
        path = assets.norm(nifmake.tex_path(tex))
        try:
            data = assets.staged(path) or S.GD.read_file(path)
        except (FileNotFoundError, OSError, KeyError):
            raise ModelImportError('There\'s no texture %s in the game or the plugin.' % tex)
        got = dds.decode(data, size_most)
        if not got:
            raise ModelImportError('%s can\'t be read.' % tex)
        return got
    return None


def _rgba(data, what):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        import agenttools
        return agenttools.png_rgba(data)
    if data[:4] == b'DDS ':
        got = dds.decode(data, 4096)
        if got:
            return got
    return gltf.picture_rgba({'name': what, 'kind': 'jpeg' if data[:2] == b'\xff\xd8' else 'other', 'data': data})


def run(src, opts, preview=False, names=None, progress=None):
    """Every step for the settings in opts: {height, budget, thin, turn, texture ('own' | a texture path | none),
    picture (bytes), seamless, tex_units, size, hulls, material, strength}. names(slot, k) -> the path a texture is
    kept at. Returns {shapes, solids, textures {path: dds bytes}, before, after, look, normal, note, timings}."""
    t0 = time.time()
    say = progress or (lambda what, share=None: None)
    names = names or (lambda slot, k: '%s%s_%s%s.dds' % (PREVIEW, src['token'], slot, k or ''))
    thin = max(0.0, min(10.0, float(opts.get('thin') or 0)))
    budget = max(100, min(MOST_TRIS, int(opts.get('budget') or 4000)))
    height = max(4.0, min(8192.0, float(opts.get('height') or 150)))
    size = int(opts.get('size') or 1024)
    size = 512 if preview else (size if size in (512, 1024, 2048) else 1024)
    times = {}
    say('Cleaning it up')
    high, note = _clean(src, thin)
    times['clean'] = round(time.time() - t0, 1)
    say('Reducing %s triangles to %s' % (format(meshtidy.triangles(high), ','), format(budget, ',')), 0)
    t = time.time()
    low = _reduced(src, thin, budget, lambda share: say(None, share))
    times['reduce'] = round(time.time() - t, 1)
    tr = _placement(high['p'], height, opts.get('turn'))
    high_p = _placed(high, tr)
    low_p = _placed(low, tr)
    textures = {}
    own = opts.get('texture', 'own') == 'own' and _own_look(src) and not opts.get('picture')
    strength = float(opts.get('strength') or 2.0)
    t = time.time()
    if own:
        say('Its own pictures')
        shapes, look, normal = _own_shapes(src, low_p, names, textures, preview, strength)
    else:
        say('Painting its picture (%d x %d)' % (size, size), 0)
        shapes, look, normal = _baked_shape(src, low_p, high_p, opts, size, names, textures, preview, say)
    times['look'] = round(time.time() - t, 1)
    fit = modelfit.clean(opts.get('fit'))
    if fit.get('glows'):
        say('Painting its glow')
        textures.update(modelfit.apply_glow(shapes, fit, lambda k: names('g', k)))
    count = int(opts.get('hulls') if opts.get('hulls') is not None else 1)
    solids = meshlook.hulls(low_p['p'], count, opts.get('material') or 'stone') if count > 0 else []
    for s in solids:
        nifmake._material(s['material'])        # (a material that isn't one is said now)
    times['all'] = round(time.time() - t0, 1)
    return {'shapes': shapes, 'solids': solids, 'textures': textures, 'before': meshtidy.triangles(
        meshtidy.join(src['shapes'])), 'cleaned': meshtidy.triangles(high), 'after': sum(len(s['i']) // 3 for s in shapes),
        'look': look, 'normal': normal, 'note': note, 'times': times, 'fit': fit}


def _dds_of(w, h, px, preview):
    raw = dds.encode(w, h, px)
    return raw if preview else dds.compress(raw)


def _own_shapes(src, low, names, textures, preview, strength):
    """Shapes keeping the model's own texture coordinates and pictures; normal maps its own (glTF's are OpenGL's:
    green flipped) or made from its picture."""
    most = 512 if preview else 2048
    parts = low.get('part') or [0] * meshtidy.triangles(low)
    place, _n = meshtidy.weld(low)
    nm = meshlook.smooth_normals(low['p'], low['i'], place)
    by_part = {}
    for t, k in enumerate(parts):
        by_part.setdefault(k, []).append(t)
    shapes, made, normals = [], {}, set()
    for k in sorted(by_part):
        keep = [False] * len(parts)
        for t in by_part[k]:
            keep[t] = True
        sub = meshtidy.compact(dict(low, n=nm), keep)
        info_ = src['parts'][k]
        if src['kind'] == 'nif':
            tex, nrm = info_['tex'], info_.get('normal') or nifmake.DEFAULT_NORMAL
            normals.add('its own' if info_.get('normal') else 'the game\'s flat one')
        else:
            img = info_['image']
            if img not in made:
                n = len(made)
                w, h, px = gltf.picture_rgba(src['images'][img])
                nw, nh = meshlook.game_size(w, h, most)
                px = meshlook.resize(w, h, px, nw, nh)
                tex = names('d', n)
                textures[tex] = _dds_of(nw, nh, px, preview)
                nimg = info_.get('normal_image')
                if nimg is not None:
                    ww, hh, npx = gltf.picture_rgba(src['images'][nimg])
                    npx = meshlook.flip_green(meshlook.resize(ww, hh, npx, nw, nh))
                    normals.add('its own')
                else:
                    npx = meshlook.normal_from_picture(nw, nh, px, strength)
                    normals.add('made from its picture')
                nrm = names('n', n)
                textures[nrm] = _dds_of(nw, nh, npx, preview)
                made[img] = (tex, nrm)
            tex, nrm = made[img]
        shapes.append({'p': sub['p'], 'i': sub['i'], 'uv': sub['uv'], 'n': sub['n'], 'tex': tex, 'normal': nrm,
                       'alpha': info_.get('alpha'), 'double': info_.get('double')})
    return shapes, 'its own pictures', ', '.join(sorted(normals))


def _baked_shape(src, low, high, opts, size, names, textures, preview, say):
    at = meshlook.atlas(low, size)
    pic = _picture(src, opts, 512 if preview else 1024)
    colours = any(s.get('c') for s in src['shapes'])
    # (an AI tool's shape-only model carries a placeholder grey (Hunyuan3D's 0.22): a light stone grey instead)
    ai = any(x in (src.get('generator') or '').lower() for x in AI_WORDS)
    base = (None if ai else next((p['colour'] for p in src['parts'] if p.get('colour')), None)) or (0.55, 0.53, 0.5, 1)
    col, nrm = meshlook.bake(at, high, size, texture=pic, tex_units=float(opts.get('tex_units') or 128),
                             colour=base[:3], progress=lambda share: say(None, share),
                             crevices=max(0.0, min(1.0, float(opts.get('crevices', 0.8)))),
                             strength=max(0.0, min(1.0, float(opts.get('tex_strength', 1.0)))))
    tex, nrm_path = names('d', 0), names('n', 0)
    say('Writing its pictures')
    textures[tex] = _dds_of(size, size, bytes(col), preview)
    textures[nrm_path] = _dds_of(size, size, bytes(nrm), preview)
    look = ('the chosen picture, laid on round it' if pic else 'its corner colours' if colours else 'its plain colour')
    shape = {'p': at['p'], 'i': at['i'], 'uv': at['uv'], 'n': at['n'], 'tex': tex, 'normal': nrm_path}
    return [shape], look + ' (a picture of its own, %d charts)' % at['charts'], 'baked from the full model'


# ---------- preview and make, as a job ----------

def _start(what, fn):
    with _JLOCK:
        if _JOB.get('state') == 'working':
            _JOB['again'] = (what, fn)          # (the newest ask runs once this one ends: sliders don't queue up)
            return job()
        seq = _JOB.get('seq', 0) + 1
        _JOB.clear()
        _JOB.update(state='working', what=what, share=None, seq=seq, kind=what, started=time.time())

    def progress(what=None, share=None):
        if what:
            _JOB['what'] = what
            _JOB['share'] = share
        elif share is not None:
            _JOB['share'] = round(share, 3)

    def go():
        try:
            got = fn(progress)
            with _JLOCK:
                _JOB.update(state='ready', got=got, share=1)
        except (ValueError, KeyError, TypeError, nifmake.MakeError) as e:
            with _JLOCK:
                _JOB.update(state='error', error=str(e) or type(e).__name__)
        except Exception as e:                  # noqa: BLE001  (said on the page; the server goes on)
            with _JLOCK:
                _JOB.update(state='error', error='%s: %s' % (type(e).__name__, e))
        with _JLOCK:
            nxt = _JOB.pop('again', None)
        if nxt:
            _start(*nxt)
    threading.Thread(target=go, daemon=True, name='model import').start()
    return job()


def job(q=None):
    """GET /api/modelimport/job: {state: idle | working | ready | error, what, share, seq, got | error}."""
    with _JLOCK:
        out = {k: v for k, v in _JOB.items() if k not in ('again', 'started')}
        out['queued'] = 'again' in _JOB
        if _JOB.get('started') and _JOB.get('state') == 'working':
            out['secs'] = round(time.time() - _JOB['started'], 1)
        return out


def open_model(body):
    """POST /api/modelimport/open {name, data: base64, files: [{name, data}]} (or {path} on this PC): read; returns
    info (token, counts, suggested settings)."""
    if body.get('path'):
        path = body['path']
        if not os.path.isfile(path):
            raise ModelImportError('No such file: %s' % path)
        with open(path, 'rb') as f:
            data = f.read()
        side = {}
        if path.lower().endswith('.gltf'):
            folder = os.path.dirname(path)
            for fn in os.listdir(folder):
                if fn.lower().endswith(('.bin', '.png', '.jpg', '.jpeg')):
                    with open(os.path.join(folder, fn), 'rb') as f:
                        side[fn] = f.read()
        src = load(os.path.basename(path), data, side)
    else:
        data = base64.b64decode(body.get('data') or '')
        side = {f['name']: base64.b64decode(f['data']) for f in body.get('files') or []}
        src = load(body.get('name') or 'model.glb', data, side)
    return info(src)


def _drawn(got):
    """The preview: built and read back as the Render Window reads it, its hulls, counts and the check."""
    fit = got.get('fit') or {}
    data = nifmake.build('Model', got['shapes'], got['solids'], markers=modelfit.markers(fit), nodes=modelfit.nodes(fit))
    wrong = nifmake.check(data, got['shapes'], got['solids'])
    drawn = nif.mesh_from_nif(data)
    box = [min(min(s['p'][a::3]) for s in drawn) for a in range(3)] + [max(max(s['p'][a::3]) for s in drawn) for a in range(3)]
    return data, {'shapes': drawn, 'hulls': [modelserve.hull_faces(nifmake.solid_points(x), x['material']) for x in got['solids']], 'tris': got['after'],
                  'before': got['before'], 'cleaned': got['cleaned'], 'solids': len(got['solids']), 'bytes': len(data),
                  'bounds': [round(x, 1) for x in box], 'check': wrong, 'missing': [], 'look': got['look'],
                  'normal': got['normal'], 'note': got['note'], 'times': got['times']}


_PREV_FILES = []


def preview(body):
    """POST /api/modelimport/preview {token, ...settings}: starts the preview job (pictures at 512 for speed)."""
    src = _source(body.get('token'))
    opts = _opts(body)

    def work(progress):
        got = run(src, opts, preview=True, progress=progress,
                  names=lambda slot, k: '%s%s_%d_%s%s.dds' % (PREVIEW, src['token'], _JOB['seq'], slot, k or ''))
        # (this preview's pictures kept for the view; the ones before them taken away: no pile in the cache)
        for p in _PREV_FILES:
            if p not in got['textures']:
                f = os.path.join(assets.STAGE, *assets.norm(p).split('\\'))
                if os.path.isfile(f):
                    os.remove(f)
        _PREV_FILES[:] = list(got['textures'])
        for p, b in got['textures'].items():
            assets._stage(p, b)
        _data, out = _drawn(got)
        return out
    return _start('preview', work)


def _opts(body):
    out = {k: body.get(k) for k in ('height', 'budget', 'thin', 'turn', 'texture', 'seamless', 'tex_units', 'size',
                                    'hulls', 'material', 'strength', 'crevices', 'tex_strength', 'fit')
           if body.get(k) is not None}
    if body.get('picture'):
        out['picture'] = base64.b64decode(body['picture']) if isinstance(body['picture'], str) else body['picture']
    return out


def _recipe_dir(plugin):
    return os.path.dirname(modelserve._recipe_path(plugin, 'x'))


def make_now(src, body, progress=None):
    """Everything Make does, run in the caller's thread (the job's, or an agent's): the work outside the server's
    lock, the change inside it. Returns {model, key, edid, tris, before, solids, textures, look, normal, check}."""
    name = (body.get('name') or '').strip()
    if not modelserve._NAME.match(name):
        raise ModelImportError('Name it with letters and digits (and _), starting with a letter: MarshTotem01.')
    with S._lock:
        plugin, folder = modelserve._folder()
    opts = _opts(body)
    got = run(src, opts, preview=False, progress=progress,
              names=lambda slot, k: 'textures\\%s\\%s%s%s.dds' % (folder, name, k + 1 if k else '',
                                                                       {'n': '_n', 'g': '_g'}.get(slot, '')))
    if progress:
        progress('Checking it')
    data, out = _drawn(got)
    if out['check']:
        raise ModelImportError('The model didn\'t pass its check, so it isn\'t kept: ' + '; '.join(out['check'][:3]))
    havok_back = None
    if got['solids']:
        import havok
        hv = havok.collision(data)
        havok_back = sum(len(b['shapes']) for b in hv.get('bodies', []))
    rel = 'meshes\\%s\\%s.nif' % (folder, name)
    with S._lock:
        have = dict(S.ED.meta.get('$assets') or {})
        for at, b in got['textures'].items():
            assets._stage(at, b)
            have[assets.norm(at)] = True
        assets._stage(rel, data)
        have[assets.norm(rel)] = True
        S.ED.apply('Import model: ' + name, {'$assets': have})
        assets._MESHES.clear()
        S._meshes.pop(rel, None)
        S._collisions.pop(rel, None)
        model = rel[len('meshes\\'):]
        # (the recipe and the source beside it, so it opens again to change)
        rdir = _recipe_dir(plugin)
        sdir = os.path.join(rdir, '_sources', name)
        os.makedirs(sdir, exist_ok=True)
        for f in os.listdir(sdir):
            os.remove(os.path.join(sdir, f))
        with open(os.path.join(sdir, src['name']), 'wb') as f:
            f.write(src['data'])
        for fn, b in (src.get('sidecars') or {}).items():
            with open(os.path.join(sdir, os.path.basename(fn)), 'wb') as f:
                f.write(b)
        recipe = {'kind': 'import', 'name': name, 'model': model, 'source': src['name'],
                  'settings': {k: v for k, v in opts.items() if k != 'picture'}}
        if opts.get('picture'):
            with open(os.path.join(sdir, '_picture' + ('.png' if opts['picture'][:4] == b'\x89PNG' else '.jpg')), 'wb') as f:
                f.write(opts['picture'])
            recipe['settings']['picture'] = True
        home.write_json(os.path.join(rdir, name + '.json'), recipe)
        res = {'model': model, 'tris': got['after'], 'before': got['before'], 'cleaned': got['cleaned'],
               'solids': len(got['solids']), 'collision_read_back': havok_back, 'bytes': len(data),
               'textures': sorted(got['textures']), 'look': got['look'], 'normal': got['normal'],
               'bounds': out['bounds'], 'times': got['times'], 'key': None, 'edid': None}
        if body.get('record', True):
            res.update(modelserve.made_record(model, (body.get('edid') or name).strip(), got.get('fit') or {},
                                              body.get('record_kind')))
        S.keep_recovery()
        res['edits'] = S.ED.summary()
    return res


def make(body):
    """POST /api/modelimport/make {token, name, record, ...settings}: starts the Make job."""
    src = _source(body.get('token'))
    return _start('make', lambda progress: make_now(src, body, progress))


def reopen(body):
    """POST /api/modelimport/reopen {name}: a model imported before, read again from its kept source; returns its
    info and the settings it was made with."""
    with S._lock:
        plugin, _folder = modelserve._folder()
    rdir = _recipe_dir(plugin)
    name = body.get('name') or ''
    try:
        with open(os.path.join(rdir, name + '.json'), encoding='utf-8') as f:
            recipe = json.load(f)
    except (OSError, ValueError):
        raise ModelImportError('There\'s no imported model called %s here.' % name)
    sdir = os.path.join(rdir, '_sources', name)
    main = os.path.join(sdir, recipe['source'])
    if not os.path.isfile(main):
        raise ModelImportError('The file %s was made from isn\'t kept any more: import it again.' % name)
    with open(main, 'rb') as f:
        data = f.read()
    side = {}
    for fn in os.listdir(sdir):
        if fn != recipe['source'] and not fn.startswith('_picture'):
            with open(os.path.join(sdir, fn), 'rb') as f:
                side[fn] = f.read()
    out = info(load(recipe['source'], data, side))
    settings = dict(recipe.get('settings') or {})
    if settings.pop('picture', None):
        for fn in os.listdir(sdir):
            if fn.startswith('_picture'):
                with open(os.path.join(sdir, fn), 'rb') as f:
                    settings['picture'] = base64.b64encode(f.read()).decode('ascii')
    out['settings'] = settings
    out['made'] = name
    return out


# ---------- textures: seamless, a normal map from a picture ----------

def texture(body):
    """POST /api/modelimport/texture {name, data: base64 png/jpeg, seamless, normal (default true), strength}: kept as
    textures\\<plugin>\\<name>.dds (and _n.dds), one Undo. Returns {texture, normal}."""
    with S._lock:
        _plugin, folder = modelserve._folder()
    stem = assets.safe_stem(body.get('name') or 'picture')
    return keep_texture(base64.b64decode(body.get('data') or ''), folder, stem, bool(body.get('seamless')),
                        body.get('normal', True) is not False, float(body.get('strength') or 2.0))


def keep_texture(data, folder, stem, seamless=False, normal=True, strength=2.0):
    w, h, px = _rgba(data, stem)
    nw, nh = meshlook.game_size(w, h, 2048)
    if (nw, nh) != (w, h):
        px, w, h = meshlook.resize(w, h, px, nw, nh), nw, nh
    if seamless:
        px = meshlook.seamless(w, h, px)
    files = [('textures\\%s\\%s.dds' % (folder, stem), dds.compress(dds.encode(w, h, px)))]
    if normal:
        files.append(('textures\\%s\\%s_n.dds' % (folder, stem),
                      dds.compress(dds.encode(w, h, meshlook.normal_from_picture(w, h, px, strength)))))
    with S._lock:
        have = dict(S.ED.meta.get('$assets') or {})
        for rel, b in files:
            assets._stage(rel, b)
            have[assets.norm(rel)] = True
        S.ED.apply('Import %s.dds' % stem, {'$assets': have})
        modelserve._TEX.clear()
        S.keep_recovery()
    return {'texture': files[0][0], 'normal': files[1][0] if normal else None, 'size': [w, h],
            'seamless': bool(seamless), 'edits': S.ED.summary()}


def _texture_job(body):
    return _start('texture', lambda progress: (progress('Making the picture\'s textures'), texture(body))[1])


def settings(q=None):
    from nifmake import MATERIALS
    return {'budgets': BUDGETS, 'most': MOST_TRIS, 'materials': sorted(MATERIALS)}


GET = {'/api/modelimport/job': job, '/api/modelimport/settings': settings}
POST = {'/api/modelimport/open': open_model, '/api/modelimport/preview': preview, '/api/modelimport/make': make,
        '/api/modelimport/reopen': reopen, '/api/modelimport/texture': _texture_job}

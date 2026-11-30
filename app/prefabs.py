"""Prefabs (after Morrowind Workshop's groups.py prefabs and its prefab tiles): a few placed things saved as one
piece to place again, kept in Skyforge's own library, not in any plugin.

Library: home.HOME/prefabs/<name>.json {'name', 'items': [{'base': record key, 'edid', 'type', 'model', 'p': [x, y,
z, rx, ry, rz] from the group's middle (x, y the middle of their spread, z their lowest point), 's'}], 'saved', 'from':
the cell it was made in, 'fav'} and <name>.png, a picture taken from the Render Window. Placing goes through
world.js startPlacing (item.items) and /api/place: one Undo.

Suggested prefabs: furniture groups that keep turning up together in the game's own interiors, found by
co-occurrence (a base and what stands within NEAR of it, over every interior of the load order; a partner counts
when it's beside at least half of the anchor's copies and much likelier there than beside furniture at large).
Each is the copy that has most of its partners, turned so the anchor faces the way its base does. Worked out once
a load order (cache/prefab-suggest-*.json).

Workspace (Edit a prefab): the prefab opened in an empty interior that is never saved: the server's edits (ED) are
swapped for a fresh history while it's open (Undo works inside it), the plugin's own put back on closing. Save,
Play, File > Data and recovery see only the plugin's edits meanwhile (refused, or written from the kept copy)."""
import base64
import hashlib
import json
import math
import os
import re
import time

import edits
import home
import madeforms

DIR = os.path.join(home.HOME, 'prefabs')
NEAR = 320.0                        # (units: a few steps round a piece of furniture; a forge's workbench stands 200-300 off)
NEAR_Z = 150.0
PARTNERS, EACH, GROUP = 5, 4, 12
WS = None                           # the open workspace: {'name', 'file', 'cell', 'main': the plugin's Edits}
BLOCKED = {'/api/save', '/api/play', '/api/load', '/api/newplugin', '/api/recover', '/api/esl/compact',
           '/api/esl/light', '/api/release/pack', '/api/place/new', '/api/world/new', '/api/scol/make',
           '/api/merge/make', '/api/navmesh/generate'}


class PrefabError(ValueError):
    pass


def _safe(name):
    return re.sub(r'[^A-Za-z0-9 _\-]+', '', name or '').strip()[:60]


def _path(file, ext='.json'):
    return os.path.join(DIR, _safe(file) + ext)


def _read(file):
    try:
        with open(_path(file), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        raise PrefabError('There\'s no prefab "%s".' % file)


def _write(file, d):
    os.makedirs(DIR, exist_ok=True)
    tmp = _path(file) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    home.replace(tmp, _path(file))


def _item(S, it):
    """A prefab item with its base looked up in the load order (None when the load order hasn't got it)."""
    try:
        fid = S._base_fid(it['base'])
    except (KeyError, ValueError):
        return None
    if fid not in S.GD.forms:
        return None
    btype, edid, _n, model = S.GD.describe(fid)
    return dict(it, edid=edid, type=btype, model=S.GD.model_path(btype, model) if model else '')


def listing(S):
    """Every prefab, newest first within favourites first; items checked against the load order ('missing')."""
    out = []
    if os.path.isdir(DIR):
        for fn in os.listdir(DIR):
            if not fn.endswith('.json'):
                continue
            try:
                with open(os.path.join(DIR, fn), encoding='utf-8') as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            items = [_item(S, it) for it in d.get('items', [])] if S.GD else d.get('items', [])
            out.append({'file': fn[:-5], 'name': d.get('name') or fn[:-5], 'items': [i for i in items if i],
                        'missing': sum(1 for i in items if not i), 'saved': d.get('saved', ''), 'from': d.get('from', ''),
                        'fav': bool(d.get('fav')), 'picture': os.path.isfile(os.path.join(DIR, fn[:-5] + '.png')),
                        'kinds': sorted({i['type'] for i in items if i})})
    out.sort(key=lambda p: (not p['fav'], p['name'].lower()))
    return out


def save(S, body):
    """{name, items: [{base, p, s}], picture: data URL, from, replace: the file it was opened from (Edit a prefab)}."""
    name = (body.get('name') or '').strip()
    file = _safe(name)
    if not file:
        raise PrefabError('Give the prefab a name (letters, digits, spaces).')
    items = []
    for it in body.get('items') or []:
        b = it.get('base') or ''
        if b.startswith('+R'):
            raise PrefabError('%s is a record made since Save: save the plugin first, so the prefab can name it.'
                              % ((S.ED.records.get('%' + b) or {}).get('EDID') or b))
        got = _item(S, {'base': b})
        if not got:
            raise PrefabError('%s isn\'t in the load order.' % b)
        items.append({'base': b, 'edid': got['edid'], 'type': got['type'], 'model': got['model'],
                      'p': [round(float(v), 4) for v in it['p']], 's': round(float(it.get('s', 1.0)), 4)})
    if not items:
        raise PrefabError('Select some things first.')
    old = _safe(body.get('replace') or '')
    exists = os.path.isfile(_path(file))
    if exists and old.lower() != file.lower() and not body.get('overwrite'):
        return {'error': 'exists', 'name': name}
    fav = False
    if old and os.path.isfile(_path(old)):
        fav = bool(_read(old).get('fav'))
    elif exists:
        fav = bool(_read(file).get('fav'))
    _write(file, {'name': name, 'items': items, 'saved': time.strftime('%Y-%m-%d %H:%M'), 'from': body.get('from') or '',
                  'fav': fav})
    pic = body.get('picture') or ''
    if pic.startswith('data:image/png;base64,'):
        with open(_path(file, '.png'), 'wb') as f:
            f.write(base64.b64decode(pic.split(',', 1)[1]))
    elif old and old != file and os.path.isfile(_path(old, '.png')):
        home.replace(_path(old, '.png'), _path(file, '.png'))
    if old and old.lower() != file.lower():
        for ext in ('.json', '.png'):
            if os.path.isfile(_path(old, ext)):
                os.remove(_path(old, ext))
    if WS and old and WS['file'].lower() == old.lower():
        WS.update(name=name, file=file)
    return {'ok': True, 'file': file, 'name': name, 'items': len(items)}


def delete(body):
    file = _safe(body.get('file'))
    for ext in ('.json', '.png'):
        if file and os.path.isfile(_path(file, ext)):
            os.remove(_path(file, ext))
    return {'ok': True}


def rename(body):
    old, name = _safe(body.get('file')), (body.get('name') or '').strip()
    new = _safe(name)
    if not new:
        raise PrefabError('Give it a name (letters, digits, spaces).')
    d = _read(old)
    if new.lower() != old.lower() and os.path.isfile(_path(new)):
        raise PrefabError('There\'s a prefab called "%s" already.' % name)
    d['name'] = name
    _write(new, d)
    if new != old:
        if os.path.isfile(_path(old, '.png')):
            home.replace(_path(old, '.png'), _path(new, '.png'))
        if new.lower() != old.lower():
            os.remove(_path(old))
    return {'ok': True, 'file': new}


def favourite(body):
    file = _safe(body.get('file'))
    d = _read(file)
    d['fav'] = bool(body.get('on', not d.get('fav')))
    _write(file, d)
    return {'ok': True, 'fav': d['fav']}


def picture(file):
    with open(_path(file, '.png'), 'rb') as f:
        return f.read()


# ---------- the workspace: Edit a prefab ----------

def ws_open(S, body):
    global WS
    if WS:
        raise PrefabError('The prefab "%s" is open: close it first.' % WS['name'])
    file = _safe(body.get('file'))
    d = _read(file)
    main = S.ED
    ed = edits.Edits()
    ed.next = main.next + 0x100000          # (keys that can't be mistaken for the plugin's)
    cell = ed.new_place_key()
    style = next(iter(S.styles()), None)
    ed.places[cell] = {'kind': 'interior', 'edid': 'SkyforgePrefabWorkspace', 'name': 'Prefab: ' + d.get('name', file),
                       'like': style['cell'] if style else None}
    keys = []
    for it in d.get('items', []):
        if _item(S, it) is None:
            continue
        k = ed.new_key()
        ed.new[k] = {'base': it['base'], 'cell': cell, 'p': [float(v) for v in it['p']], 's': float(it.get('s', 1.0))}
        keys.append(k)
    WS = {'name': d.get('name', file), 'file': file, 'cell': cell, 'main': main}
    S.ED = ed
    return {'cell': cell, 'name': WS['name'], 'file': file, 'keys': keys, 'edits': ed.summary()}


def ws_close(S, body=None):
    global WS
    if WS:
        S.ED = WS['main']
        WS = None
    return {'ok': True, 'edits': S.ED.summary()}


def ws_state():
    return {'open': bool(WS), 'name': WS and WS['name'], 'file': WS and WS['file'], 'cell': WS and WS['cell']}


def main_edits(ed):
    """The plugin's edits: the kept copy while a workspace is open."""
    return WS['main'] if WS else ed


# ---------- suggested prefabs: what the game's interiors put together ----------

_SKIP_DIRS = ('architecture\\', 'dungeons\\', 'landscape\\', 'effects\\', 'markers\\', 'plants\\', 'sky\\', 'water\\',
              'lod\\', 'interface\\')


def _kind_ok(S, btype, edid, model):
    if btype not in ('FURN', 'CONT', 'STAT', 'ACTI'):
        return False
    m = model.lower().replace('/', '\\').lstrip('\\')
    if not m or S.is_marker(btype, edid, model) or m.startswith(_SKIP_DIRS) or 'trap' in m or edid.lower().startswith('trap'):
        return False
    if btype == 'STAT':
        low = edid.lower()
        return m.startswith(('furniture\\', 'clutter\\')) or 'counter' in low or 'bar' in low
    return True


_TEST_CELL = re.compile(r'test|template|duplicate|warehouse|navmeshgen|qasmoke|aaa', re.I)


def _near(pa, pb):
    return abs(pa[2] - pb[2]) < NEAR_Z and math.hypot(pa[0] - pb[0], pa[1] - pb[1]) < NEAR


def suggestions(S, limit=40):
    """Furniture groups the game's own cells keep putting together (see the module's notes); cached a load order."""
    GD = S.GD
    stamp = hashlib.sha1(('|'.join(GD.names) + '|7').encode()).hexdigest()[:12]
    cache = os.path.join(home.HOME, 'cache', 'prefab-suggest-%s.json' % stamp)
    if os.path.isfile(cache):
        try:
            with open(cache, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    ok, cells = {}, []
    for c in list(GD.interiors) + list(GD.ext_cells):
        if _TEST_CELL.search(GD.edid(c)):
            continue                        # (the CK's own test and template cells aren't how a room is furnished)
        here = []
        for r in GD.refs(c):
            b = r['base']
            if b is None or not r['pos'] or b not in GD.forms:
                continue
            if b not in ok:
                btype, edid, _n, model = GD.describe(b)
                ok[b] = _kind_ok(S, btype, edid, model or '')
            if ok[b]:
                here.append((b, r['pos'], r['rot'], r['scale']))
        if len(here) >= 2:
            cells.append((c, here))
    # how often each base stands beside each other one, and how many of it
    count, beside, near_any, total, many = {}, {}, {}, 0, {}
    for _c, here in cells:
        for i, (a, pa, _ra, _sa) in enumerate(here):
            count[a] = count.get(a, 0) + 1
            total += 1
            got = {}
            for j, (b, pb, _rb, _sb) in enumerate(here):
                if i != j and _near(pa, pb):
                    got[b] = got.get(b, 0) + 1
            for b, k in got.items():
                d = beside.setdefault(a, {})
                d[b] = d.get(b, 0) + 1
                near_any[b] = near_any.get(b, 0) + 1
                many.setdefault((a, b), []).append(k)
    found = []
    for a, n in count.items():
        if n < 5:
            continue
        partners = [b for b, k in beside.get(a, {}).items()
                    if b != a and k >= max(3, 0.4 * n) and count.get(b, 0) >= 3
                    and (k / n) / max(1e-6, near_any[b] / max(1, total)) >= 3.0]
        if partners:
            weight = {'FURN': 4, 'CONT': 2}.get(GD.forms[a][1].tag, 1)       # (furniture first: what people place)
            found.append((weight * n * len(partners), a, n, partners))
    found.sort(key=lambda f: -f[0])
    out, sets = [], []
    for _score, a, n, partners in found:
        # (how many of each partner usually stand round it: the middle of what's seen)
        # (at most PARTNERS kinds, the ones most often beside it, EACH of each, GROUP things in all: a corner of a
        # room, not the room; the Hearthfire houses repeat whole rooms)
        partners = sorted(partners, key=lambda b: -beside[a][b])[:PARTNERS]
        want = {b: min(EACH, max(1, sorted(many[(a, b)])[len(many[(a, b)]) // 2])) for b in partners}
        best = None
        for c, here in cells:
            for (b0, p0, r0, s0) in here:
                if b0 != a:
                    continue
                near = [(b, p, r, s) for (b, p, r, s) in here if b in want and _near(p0, p)]
                have = {}
                for x in near:
                    have[x[0]] = have.get(x[0], 0) + 1
                miss = sum(abs(have.get(b, 0) - k) for b, k in want.items())
                score = (-sum(1 for b in want if b not in have), -miss)
                if best is None or score > best[0]:
                    best = (score, c, (b0, p0, r0, s0), near)
        if best is None:
            continue
        group = [best[2]]
        for b, k in sorted(want.items(), key=lambda bk: -beside[a][bk[0]]):
            mine = sorted((x for x in best[3] if x[0] == b), key=lambda x: math.hypot(x[1][0] - best[2][1][0], x[1][1] - best[2][1][1]))
            group += mine[:max(0, min(k, GROUP - len(group)))]
        if len(group) < 2:
            continue
        sig = {GD.edid(x[0]) for x in group}
        if any(len(sig & s) / len(sig | s) >= 0.6 for s in sets):
            continue                        # (much the same group as one already suggested)
        sets.append(sig)
        out.append(_suggestion(S, a, n, partners, best[1], group))
        if len(out) >= limit:
            break
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, 'w', encoding='utf-8') as f:
        json.dump(out, f)
    return out


def _nice(S, fid):
    return S.GD.name(fid) or S.GD.edid(fid)


def _suggestion(S, a, n, partners, cell, group):
    GD = S.GD
    yaw = group[0][2][2]
    ca, sa = math.cos(yaw), math.sin(yaw)
    pts = []
    for b, p, r, s in group:
        x, y = p[0] - group[0][1][0], p[1] - group[0][1][1]
        # (the game turns clockwise seen from above: undo the anchor's turn)
        pts.append((b, [x * ca - y * sa, x * sa + y * ca, p[2]], [r[0], r[1], (r[2] - yaw) % (2 * math.pi)], s))
    xs, ys, zs = [q[1][0] for q in pts], [q[1][1] for q in pts], [q[1][2] for q in pts]
    mx, my, mz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    items = []
    for b, p, r, s in pts:
        btype, edid, _n, model = GD.describe(b)
        items.append({'base': GD.key(b), 'edid': edid, 'type': btype, 'model': GD.model_path(btype, model),
                      'p': [round(p[0] - mx, 3), round(p[1] - my, 3), round(p[2] - mz, 3)] + [round(v, 5) for v in r],
                      's': round(s, 4)})
    names = []
    for b in partners:
        nm = _nice(S, b)
        if nm not in names and nm != _nice(S, a):
            names.append(nm)
    title = _nice(S, a) + (' with ' + (', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]) if names else '')
    return {'name': title[:80], 'items': items, 'seen': n, 'cell': GD.key(cell), 'cellname': GD.edid(cell),
            'kinds': sorted({i['type'] for i in items})}


# ---------- the server's routes (S: the server module) ----------

def get(S, path, q):
    if path == '/api/prefabs':
        return {'prefabs': listing(S), 'workspace': ws_state()}
    if path == '/api/prefab/suggest':
        return {'suggestions': suggestions(S)}
    return None


def post(S, path, body):
    """Changing routes, run under the server's lock. None: not ours."""
    try:
        if path == '/api/prefab/save':
            return save(S, body)
        if path == '/api/prefab/delete':
            return delete(body)
        if path == '/api/prefab/rename':
            return rename(body)
        if path == '/api/prefab/fav':
            return favourite(body)
        if path == '/api/prefab/workspace/open':
            return ws_open(S, body)
        if path == '/api/prefab/workspace/close':
            return ws_close(S, body)
        if path == '/api/scol/make':
            return madeforms.make(S, body, 'scol')
        if path == '/api/merge/make':
            return madeforms.make(S, body, 'stat')
    except (PrefabError, ValueError, KeyError) as e:
        return {'error': str(e)}
    except madeforms.meshmerge.MergeError as e:
        return {'error': str(e)}
    return None

"""Three of the Creation Kit's tools on top of server.py's own functions:

- Dialogue views: a quest's branches (DLBR), their topics (DIAL), each topic's responses (INFO) and the links between
  them (an INFO's TCLT: what the player can say next), as boxes and lines. The CK keeps its views as DLVW records (a
  quest, its branches in order, sometimes topics outside branches) and, for where the boxes go, a diagram file a view:
  Scripts.zip's DialogueViews/<DLVW form ID>.xml (1,794 of them readable in the game's zip; measured 28 Nov 2026: a
  ShapeNode a branch, a TableNode a topic with one row a response, Bounds = x, y, width, height; the first word of a
  node's ToolTip is the form ID in the CK's load order Skyrim, Update, Dawnguard, HearthFires, Dragonborn). Where a
  view has no file, or a topic isn't in it, the boxes are laid out here (columns by how far a topic is from its
  branch's starting topic along the links).
- Regions: a region's areas (RPLI edge fall-off + RPLD points, world units), and its objects (RDOT) generated over the
  ground inside them, as the CK's Region Editor does (density a cell, clusters, slopes, heights, sink, size and turn
  variance), placed through server.place as one Undo.
- Previews: what a record draws as (its model, or a person's parts), for the Object Window's small turntable.

bind(server) is called once by server.py (the module that runs, '__main__' or 'server')."""
import collections
import math
import os
import random
import re
import struct
import xml.etree.ElementTree as ET
import zipfile

S = None            # server.py, as it runs
CK_ORDER = ('skyrim.esm', 'update.esm', 'dawnguard.esm', 'hearthfires.esm', 'dragonborn.esm')
MAX_TOPICS = 400    # (a view's boxes at most: DialogueGeneric's thousands would be no use as a picture)
TOPIC_W, ROW_H, HEAD_H, GAP_X, GAP_Y = 260, 20, 24, 60, 18


def bind(server):
    global S
    S = server


# ---------- dialogue: which topics, branches and views each quest has ----------
_index = {}


def _u32(b):
    return struct.unpack('<I', b[:4])[0] if b and len(b) >= 4 else 0


def _quest_index():
    """{quest: {'DIAL': [fid], 'DLBR': [fid], 'DLVW': [fid]}} over the load order (made once a load)."""
    GD = S.GD
    if _index.get('gd') is not GD:
        idx = collections.defaultdict(lambda: {'DIAL': [], 'DLBR': [], 'DLVW': []})
        for f, (i, rec) in GD.forms.items():
            if rec.tag in ('DIAL', 'DLBR', 'DLVW'):
                q = _u32(GD.plugins[i].fields(rec).get('QNAM'))
                if q:
                    idx[GD.to_global(i, q)][rec.tag].append(f)
        _index.clear()
        _index.update(gd=GD, idx=idx)
    return _index['idx']


def _ck_fid(h):
    """A form ID as the CK numbered it (its load order: the game and DLC) -> the load order's here, or None."""
    GD = S.GD
    top = h >> 24
    name = CK_ORDER[top] if top < len(CK_ORDER) else None
    names = [n.lower() for n in GD.names]
    if name in names:
        f = (names.index(name) << 24) | (h & 0xFFFFFF)
        if f in GD.forms:
            return f
    return h if h in GD.forms else None


_diagrams = {}


def _diagram_names():
    """{'0001A2B3': where} for the CK's saved dialogue views: Data\\DialogueViews (the CK writes there) over Scripts.zip."""
    GD = S.GD
    if _diagrams.get('gd') is not GD:
        names = {}
        data = GD.data_dir
        z = os.path.join(data, 'Scripts.zip')
        if os.path.isfile(z):
            try:
                with zipfile.ZipFile(z) as zf:
                    for n in zf.namelist():
                        m = re.fullmatch(r'DialogueViews/([0-9A-Fa-f]{8})\.xml', n)
                        if m:
                            names[m.group(1).upper()] = ('zip', z, n)
            except (OSError, zipfile.BadZipFile):
                pass
        loose = os.path.join(data, 'DialogueViews')
        if os.path.isdir(loose):
            for n in os.listdir(loose):
                m = re.fullmatch(r'([0-9A-Fa-f]{8})\.xml', n, re.I)
                if m:
                    names[m.group(1).upper()] = ('file', os.path.join(loose, n), None)
        if _diagrams.get('zip'):
            _diagrams['zip'][1].close()
        _diagrams.clear()
        _diagrams.update(gd=GD, names=names, read={}, zip=None)
    return _diagrams


def _read_diagram(where):
    kind, path, inner = where
    if kind == 'zip':
        dg = _diagrams
        if dg.get('zip') is None or dg['zip'][0] != path:      # (opened once a load: reading its index is slow)
            dg['zip'] = (path, zipfile.ZipFile(path))
        d = dg['zip'][1].read(inner)
    else:
        with open(path, 'rb') as f:
            d = f.read()
    end = d.rfind(b'</Diagram>')        # (some carry text after the end; one in the game's zip is cut short)
    if end < 0:
        return None
    try:
        return ET.fromstring(d[:end + 10])
    except ET.ParseError:
        return None


def diagram(dlvw):
    """The CK's layout for a view: {fid: [x, y, w, h]} for its branches and topics, or None."""
    GD = S.GD
    dg = _diagram_names()
    i = GD.forms[dlvw][0]
    own = GD.names[i].lower()
    # (the file is named by the view's form ID as the CK numbered it)
    tops = [CK_ORDER.index(own)] if own in CK_ORDER else []
    tops += [i]
    for top in tops:
        name = '%08X' % ((top << 24) | (dlvw & 0xFFFFFF))
        if name in dg['names']:
            break
    else:
        return None
    if name not in dg['read']:
        root = _read_diagram(dg['names'][name])
        boxes = {}
        nodes = root.find('Nodes') if root is not None else None
        for n in (nodes if nodes is not None else []):
            tip = (n.findtext('ToolTip') or '').split()
            try:
                h = int(tip[0], 16) if tip else None
                b = [float(v) for v in (n.findtext('Bounds') or '').split(',')]
            except ValueError:
                continue
            f = _ck_fid(h) if h is not None else None
            if f is not None and len(b) == 4 and GD.forms[f][1].tag in ('DIAL', 'DLBR'):
                boxes[f] = [round(v) for v in b]
        dg['read'][name] = boxes or None
    return dg['read'][name]


def _edid(key):
    return S.GD.edid(S.GD.from_key(key)) if not key.startswith('+') else (S.ED.records.get('%' + key) or {}).get('EDID', '')


def _now(key):
    """A record's plain fields now (unsaved changes laid over), by path."""
    return {p['path']: p for p in S.record_plain(key)}


def _val_key(p, path):
    v = p.get(path, {}).get('value')
    return v[0] if isinstance(v, list) and v else (v or '')


def _quest_records(quest):
    """(branches, topics, views): keys of the quest's records, unsaved ones and changes too."""
    GD, ED = S.GD, S.ED
    got = {'DIAL': [], 'DLBR': [], 'DLVW': []}
    if not quest.startswith('+R'):
        got = {t: [GD.key(f) for f in v] for t, v in _quest_index().get(GD.from_key(quest), got).items()}
    for k, e in ED.records.items():
        t = e.get('_type') if '_from' in e else None
        if t is None and 'QNAM' in e:
            t = GD.forms[GD.from_key(k[1:])][1].tag if not k[1:].startswith('+') else None
        if t in got and 'QNAM' in e:
            here = k[1:] in got[t]
            if e['QNAM'] == quest and not here:
                got[t].append(k[1:])
            elif e['QNAM'] != quest and here:
                got[t].remove(k[1:])
    return got['DLBR'], got['DIAL'], got['DLVW']


def _responses(topic):
    """[{info, lines, links: [topic keys], goodbye, conds, new}] of a topic, the unsaved ones too."""
    GD, ED = S.GD, S.ED
    infos = [] if topic.startswith('+R') else [GD.key(f) for f in GD.topic_infos.get(GD.from_key(topic), {})]
    infos += [k[1:] for k, e in ED.records.items() if e.get('_type') == 'INFO' and e.get('_topic') == topic and k[1:] not in infos]
    out = []
    for ik in infos:
        p = _now(ik)
        lines = [r['text'] for r in p['TRDT']['value']] if 'TRDT' in p else []
        prompt = p.get('RNAM', {}).get('value') or ''
        out.append({'info': ik, 'lines': lines, 'prompt': prompt,
                    'links': [k for k, _n in (p['TCLT']['value'] if 'TCLT' in p else []) if k],
                    'goodbye': bool((p.get('ENAM.flags', {}).get('value') or 0) & 1),
                    'conds': len(p['CTDA']['value']) if 'CTDA' in p else 0,
                    'new': ik.startswith('+R'), 'changed': '%' + ik in ED.records})
    return out


def _known(key, tags):
    """The record type of a key if it's one of tags (a form in the load order, or a new record), else ''."""
    if not isinstance(key, str) or ':' not in key and not key.startswith('+R'):
        return ''
    if key.startswith('+R'):
        e = S.ED.records.get('%' + key) or {}
        t = e.get('_type') or ''
    else:
        try:
            f = S.GD.from_key(key)
        except Exception:
            return ''
        t = S.GD.forms[f][1].tag if f in S.GD.forms else ''
    return t if t in tags else ''


def dialogue_view(quest):
    """A quest's dialogue as boxes and lines, a view at a time: {quest, name, views: [{key, edid, ck, branches:
    [{key, edid, top, start, box, topics: [topic keys]}]}], topics: {key: {edid, text, branch, box, responses}},
    links: [[from info, from topic, to topic]], more}."""
    GD, ED = S.GD, S.ED
    # (a key that isn't a quest is said in words: the page once sent the first letter of one, 'S', and got a
    # ValueError, shown as "The dialogue couldn't be read"; a tester, 4 Dec 2026)
    if not _known(quest, ('QUST',)):
        return {'error': "%s isn't a quest in the plugins loaded now" % quest}
    qp = _now(quest)
    branches, topics, views = _quest_records(quest)
    more = max(0, len(topics) - MAX_TOPICS)
    topics = topics[:MAX_TOPICS]
    T = {}
    for k in topics:
        p = _now(k)
        T[k] = {'key': k, 'edid': (p.get('EDID') or {}).get('value') if k.startswith('+R') else _edid(k),
                'text': p.get('FULL', {}).get('value') or '', 'branch': _val_key(p, 'BNAM'),
                'responses': _responses(k), 'new': k.startswith('+R'), 'box': None}
    B = {}
    for k in branches:
        p = _now(k)
        B[k] = {'key': k, 'edid': (p.get('EDID') or {}).get('value') if k.startswith('+R') else _edid(k),
                'start': _val_key(p, 'SNAM'), 'top': bool((p.get('DNAM.flags', {}).get('value') or 0) & 1),
                'new': k.startswith('+R'), 'topics': [t for t in T if T[t]['branch'] == k], 'box': None}
    # (views: the CK's DLVW records for the quest, in their branch order; branches in none get a view of their own)
    out_views, used = [], set()
    for vk in sorted(views, key=lambda v: _edid(v).lower()):
        if vk.startswith('+R'):
            continue
        f = GD.from_key(vk)
        i, rec = GD.forms[f]
        bl, tl = [], []
        for t, b in S.tes4.iter_subrecords(GD.plugins[i].data(rec)):
            if t in ('BNAM', 'TNAM') and len(b) == 4:
                g = GD.to_global(i, _u32(b))
                if g in GD.forms:
                    (bl if t == 'BNAM' else tl).append(GD.key(g))
        bl = [b for b in bl if b in B]
        tl = [t for t in tl if t in T]
        if not bl and not tl:
            continue
        used.update(bl)
        out_views.append({'key': vk, 'edid': GD.edid(f), 'branches': bl, 'loose': tl, 'ck': diagram(f)})
    rest = [b for b in B if b not in used]
    loose_rest = [t for t in T if not T[t]['branch'] or T[t]['branch'] not in B]
    in_views = {t for v in out_views for t in v['loose']}
    loose_rest = [t for t in loose_rest if t not in in_views]
    if rest or loose_rest or not out_views:
        out_views.append({'key': '', 'edid': 'Other' if out_views else 'All', 'branches': rest, 'loose': loose_rest, 'ck': None})
    for v in out_views:
        _layout(v, B, T)
        ck = v.pop('ck')
        v['from_ck'] = bool(ck)
    links = [[r['info'], t['key'], to] for t in T.values() for r in t['responses'] for to in r['links'] if to in T]
    name = qp.get('FULL', {}).get('value') or ''
    return {'quest': quest, 'name': name, 'edid': _edid(quest) if not quest.startswith('+R') else
            (qp.get('EDID') or {}).get('value', ''), 'views': out_views,
            'branches': {k: B[k] for k in B}, 'topics': T, 'links': links, 'more': more}


def _topic_size(t):
    rows = max(1, len(t['responses']))
    return TOPIC_W, HEAD_H + ROW_H * min(rows, 8) + (ROW_H if rows > 8 else 0)


def _layout(v, B, T):
    """Boxes for a view's branches and topics: the CK's where it has them, the rest laid out after them."""
    ck = v['ck'] or {}
    GD = S.GD
    fid = lambda k: GD.from_key(k) if not k.startswith('+') else None
    y_end = max([b[1] + b[3] for b in ck.values()] or [0]) + 40 if ck else 0
    boxes = {}
    for bk in v['branches']:
        br = B[bk]
        tops = br['topics']
        placed = {t: ck[fid(t)] for t in tops if fid(t) in ck}
        # (the CK's topic boxes keep their place and width; their height follows the responses now)
        for t, b in placed.items():
            w, h = _topic_size(T[t])
            T[t]['box'] = [b[0], b[1], max(b[2], 160), h]
        left = [t for t in tops if t not in placed]
        if left:
            if placed:          # (new ones: a column to the right of what the CK placed)
                x0 = max(T[t]['box'][0] + T[t]['box'][2] for t in placed) + GAP_X
                y0 = min(T[t]['box'][1] for t in placed)
            else:
                x0, y0 = (ck[fid(bk)][0] + 16, ck[fid(bk)][1] + 30) if fid(bk) in ck else (16, y_end + 30)
            _columns(left, br['start'], T, x0, y0)
        if tops:
            xs = [T[t]['box'] for t in tops]
            box = [min(b[0] for b in xs) - 16, min(b[1] for b in xs) - 30,
                   max(b[0] + b[2] for b in xs) - min(b[0] for b in xs) + 32,
                   max(b[1] + b[3] for b in xs) - min(b[1] for b in xs) + 46]
        else:
            box = list(ck[fid(bk)]) if fid(bk) in ck else [0, y_end, TOPIC_W + 32, 70]
        if fid(bk) in ck and tops and all(t in placed for t in tops):
            c = ck[fid(bk)]         # (the CK's own branch box, grown to hold its topics)
            box = [min(c[0], box[0]), min(c[1], box[1]), 0, 0]
            box[2] = max(c[0] + c[2], max(T[t]['box'][0] + T[t]['box'][2] for t in tops) + 16) - box[0]
            box[3] = max(c[1] + c[3], max(T[t]['box'][1] + T[t]['box'][3] for t in tops) + 16) - box[1]
        if not (fid(bk) in ck or placed):
            box[1] = y_end          # (laid out: below everything so far)
            dy = y_end - (min(T[t]['box'][1] for t in tops) - 30) if tops else 0
            for t in tops:
                T[t]['box'][1] += dy
        br['box'] = box
        boxes[bk] = box
        y_end = max(y_end, box[1] + box[3] + 40)
    if v['loose']:
        placed = {t: ck[fid(t)] for t in v['loose'] if fid(t) in ck}
        for t, b in placed.items():
            T[t]['box'] = [b[0], b[1], max(b[2], 160), _topic_size(T[t])[1]]
        left = [t for t in v['loose'] if t not in placed]
        x, y, row_h, n = 16, y_end + 30, 0, 0
        for t in left:
            w, h = _topic_size(T[t])
            T[t]['box'] = [x, y, w, h]
            row_h = max(row_h, h)
            n += 1
            x += w + GAP_X / 2
            if n % 4 == 0:
                x, y, row_h = 16, y + row_h + GAP_Y, 0


def _columns(tops, start, T, x0, y0):
    """Topics in columns by how many links from the starting topic (the unreached after, in the first column)."""
    here = set(tops)
    depth = {}
    if start in here:
        depth[start] = 0
        q = collections.deque([start])
        while q:
            t = q.popleft()
            for r in T[t]['responses']:
                for to in r['links']:
                    if to in here and to not in depth:
                        depth[to] = depth[t] + 1
                        q.append(to)
    for t in tops:
        depth.setdefault(t, 0)
    ys = collections.defaultdict(lambda: y0)
    for t in tops:
        w, h = _topic_size(T[t])
        d = depth[t]
        T[t]['box'] = [x0 + d * (TOPIC_W + GAP_X), ys[d], w, h]
        ys[d] += h + GAP_Y


def views_list():
    """Character › Dialogue views: the quests that have dialogue, with how many topics and saved views."""
    GD, ED = S.GD, S.ED
    out = []
    for q, got in _quest_index().items():
        if q in GD.forms and got['DIAL']:
            out.append({'key': GD.key(q), 'edid': GD.edid(q), 'name': GD.name(q), 'topics': len(got['DIAL']),
                        'views': len(got['DLVW'])})
    for k, e in ED.records.items():
        if e.get('_type') == 'QUST' and '_from' in e:
            n = len([1 for x in ED.records.values() if x.get('_type') == 'DIAL' and x.get('QNAM') == k[1:]])
            out.append({'key': k[1:], 'edid': e.get('EDID', ''), 'name': e.get('FULL', ''), 'topics': n, 'views': 0, 'new': True})
    out.sort(key=lambda r: (not r.get('new'), (r['edid'] or '').lower()))
    return out


def dialogue_topic_add(body):
    """A topic added from a view ({quest, branch (none: a new top-level branch), player, says, link_from: a response
    that leads to it}): server.dialogue_add with the quest and branch given, one Undo."""
    return S.dialogue_add({'quest': body['quest'], 'branch': body.get('branch') or None, 'player': body.get('player', ''),
                           'says': body.get('says', ''), 'link_from': body.get('link_from') or None})


# ---------- regions: areas, objects and grass ----------
OBJ = struct.Struct('<IHHfBBBBHHfffffHHHHI')        # (RDOT: 52 bytes an entry)


def region_data(key):
    """A region as the generator and the map need it: {key, edid, world, colour, areas: [{falloff, points}],
    objects: [{object, density, cluster, minslope, maxslope, flags, radius, minz, maxz, sink, sinkvar, sizevar,
    turn: [x, y, z], parent}], grass: [keys]}."""
    GD, ED = S.GD, S.ED
    changes = ED.records.get('%' + key, {})
    src = GD.from_key(changes['_from']) if key.startswith('+R') else S._rfid(key)
    fields = S._global_fields(src)
    if changes:
        fields = S.schema.apply('REGN', fields, changes, lambda k: S._rfid(k) if k else 0, lambda t: t.encode('utf-8') + b'\0')
    out = {'key': key, 'edid': changes.get('EDID') or GD.edid(src), 'world': '', 'colour': '#808080', 'areas': [],
           'objects': [], 'grass': []}
    falloff = 0
    for t, b in fields:
        if t == 'RCLR' and len(b) >= 3:
            out['colour'] = '#%02x%02x%02x' % tuple(b[:3])
        elif t == 'WNAM' and len(b) == 4 and _u32(b):
            out['world'] = S._rkey(_u32(b))
        elif t == 'RPLI':
            falloff = _u32(b)
        elif t == 'RPLD':
            pts = [list(struct.unpack_from('<ff', b, k * 8)) for k in range(len(b) // 8)]
            out['areas'].append({'falloff': falloff, 'points': [[round(x, 1), round(y, 1)] for x, y in pts]})
        elif t == 'RDOT':
            for k in range(len(b) // 52):
                o = OBJ.unpack_from(b, k * 52)
                if not o[0]:
                    continue
                out['objects'].append({'object': S._rkey(o[0]), 'parent': o[1], 'density': o[3], 'cluster': o[4],
                                       'minslope': o[5], 'maxslope': o[6], 'flags': o[7], 'radius': o[9],
                                       'parent_radius': o[8], 'minz': o[10], 'maxz': o[11], 'sink': o[12],
                                       'sinkvar': o[13], 'sizevar': o[14], 'turn': [o[15], o[16], o[17]]})
        elif t == 'RDGS':
            out['grass'] += [S._rkey(_u32(b[k * 8:])) for k in range(len(b) // 8) if _u32(b[k * 8:])]
    return out


def regions(world):
    """Every region of a worldspace that has an area: for the world map's outlines."""
    GD, ED = S.GD, S.ED
    keys = [GD.key(f) for f, (i, rec) in GD.forms.items() if rec.tag == 'REGN']
    keys += [k[1:] for k, e in ED.records.items() if e.get('_type') == 'REGN' and '_from' in e]
    out = []
    for k in keys:
        try:
            r = region_data(k)
        except (KeyError, ValueError):
            continue
        if r['world'] == world and r['areas']:
            out.append({'key': k, 'edid': r['edid'], 'colour': r['colour'], 'areas': r['areas'],
                        'objects': len(r['objects']), 'grass': len(r['grass'])})
    out.sort(key=lambda r: r['edid'].lower())
    return out


def _inside(x, y, pts):
    hit = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi:
            hit = not hit
        j = i
    return hit


def _edge_dist(x, y, pts):
    best = 1e18
    for i in range(len(pts)):
        (ax, ay), (bx, by) = pts[i - 1], pts[i]
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1e-9)))
        best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


class _Ground:
    """Heights over a worldspace's cells, the unsaved ground edits laid over (33 x 33 points a cell, 128 apart)."""

    def __init__(self, world):
        self.world, self.cache = world, {}

    def cell(self, cx, cy):
        k = (cx, cy)
        if k not in self.cache:
            GD, ED = S.GD, S.ED
            h, water = None, None
            c = GD.grid(self.world).get((cx, cy))
            e = ED.land.get('#' + GD.key(c)) if c is not None else None
            if e and e.get('h'):
                h = e['h']
            else:
                L = S.outside.land_of(GD, self.world, cx, cy)
                h = L.get('h') if L else None
            if c is not None:
                water = S.outside.water_of(GD, self.world, c)
            self.cache[k] = (h, water, c)
        return self.cache[k]

    def at(self, x, y):
        """(height, slope in degrees, water level or None, cell) at a point, or None off the ground."""
        cx, cy = math.floor(x / 4096), math.floor(y / 4096)
        h, water, c = self.cell(cx, cy)
        if not h or c is None:
            return None
        fx, fy = (x - cx * 4096) / 128, (y - cy * 4096) / 128
        c0, r0 = min(31, int(fx)), min(31, int(fy))
        tx, ty = fx - c0, fy - r0
        p = lambda r, k: h[r * 33 + k]
        z = (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty
        gx = ((p(r0, c0 + 1) - p(r0, c0)) + (p(r0 + 1, c0 + 1) - p(r0 + 1, c0))) / 256
        gy = ((p(r0 + 1, c0) - p(r0, c0)) + (p(r0 + 1, c0 + 1) - p(r0, c0 + 1))) / 256
        return z, math.degrees(math.atan(math.hypot(gx, gy))), water, c, (gx, gy)


def region_generate(body):
    """The region's objects placed over the ground inside its areas ({region, cells: ['x,y'…] to keep to (default:
    every cell the areas cover), seed, preview}), as the CK's Region Editor generates them. Density = objects a
    cell (4096 x 4096) on average; clustering n puts them in groups of n within the radius; slopes in degrees; a
    height range of 0 to 0 means any height; nothing goes under water. One Undo ('Region objects: <edid>')."""
    GD = S.GD
    r = region_data(body['region'])
    if not r['world']:
        raise ValueError('%s has no worldspace.' % r['edid'])
    if not r['areas']:
        raise ValueError('%s has no area to fill.' % r['edid'])
    if not r['objects']:
        raise ValueError('%s has no objects to generate: add some under Objects in its Record panel.' % r['edid'])
    world = GD.from_key(r['world'])
    rng = random.Random(body.get('seed', 0))
    keep = {tuple(int(v) for v in c.split(',')) for c in body['cells']} if body.get('cells') else None
    ground = _Ground(world)
    items, per_cell = [], collections.Counter()
    grid = GD.grid(world)
    limit = int(body.get('limit') or 20000)

    def ok(o, x, y, area):
        g = ground.at(x, y)
        if g is None:
            return None
        z, slope, water, c, grad = g
        cx, cy = math.floor(x / 4096), math.floor(y / 4096)
        if keep is not None and (cx, cy) not in keep:
            return None
        if not _inside(x, y, area['points']):
            return None
        if water is not None and z < water:
            return None
        lo, hi = o['minslope'], o['maxslope'] or 90
        if not (lo <= slope <= max(lo, hi)):
            return None
        if (o['minz'] or o['maxz']) and not (o['minz'] <= z <= o['maxz']):
            return None
        if area['falloff'] and _edge_dist(x, y, area['points']) < area['falloff'] and \
                rng.random() > _edge_dist(x, y, area['points']) / area['falloff']:
            return None
        return z, grad, (cx, cy)

    def put(o, x, y, z, grad, cell):
        sv = o['sizevar'] / 100.0
        s = 1 + (rng.uniform(-sv, sv) if o['flags'] & 4 else rng.uniform(0, sv))
        turn = []
        for k, bit in enumerate((8, 16, 32)):
            a = math.radians(o['turn'][k])
            turn.append(rng.uniform(-a, a) if o['flags'] & bit else rng.uniform(0, a))
        if o['flags'] & 1:              # (conform to the slope: leaning with the ground)
            turn[0] += math.atan(grad[1])
            turn[1] -= math.atan(grad[0])
        zr = turn[2] if any(o['turn']) else rng.uniform(0, math.pi * 2)
        sink = o['sink'] + rng.uniform(-o['sinkvar'], o['sinkvar'])
        items.append({'base': o['object'], 'p': [round(x, 2), round(y, 2), round(z - sink, 2), round(turn[0], 4),
                                                round(turn[1], 4), round(zr, 4)], 's': round(max(0.05, s), 3)})
        per_cell[cell] += 1

    placed_by = collections.defaultdict(list)       # (entry index -> where its objects went, for children)
    for n, o in enumerate(r['objects']):
        # (a child of another entry only with a radius from its parent: a new row's parent index is 0)
        parent = o['parent'] if o['parent_radius'] and o['parent'] < len(r['objects']) and o['parent'] != n else None
        for area in r['areas']:
            pts = area['points']
            if len(pts) < 3:
                continue
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            if parent is not None:      # (children: around where their parent's went)
                for (px, py) in placed_by[parent]:
                    for _ in range(max(1, int(round(o['density'])))):
                        a, d = rng.uniform(0, math.pi * 2), math.sqrt(rng.random()) * (o['parent_radius'] or 256)
                        x, y = px + math.cos(a) * d, py + math.sin(a) * d
                        g = ok(o, x, y, area)
                        if g:
                            put(o, x, y, *g)
                            placed_by[n].append((x, y))
                continue
            cells = 0
            for cx in range(math.floor(min(xs) / 4096), math.floor(max(xs) / 4096) + 1):
                for cy in range(math.floor(min(ys) / 4096), math.floor(max(ys) / 4096) + 1):
                    if (cx, cy) in grid and (keep is None or (cx, cy) in keep):
                        cells += 1
            area_cells = abs(sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))) / 2 / 4096 ** 2
            box_cells = (max(xs) - min(xs)) * (max(ys) - min(ys)) / 4096 ** 2 or 1
            # (tries over the bounding box so that, inside the area, density a cell comes out on average)
            want = o['density'] * box_cells
            if keep is not None:
                want *= min(1.0, cells / max(area_cells, 1e-9))
            cl = max(1, o['cluster'])
            groups = int(want / cl) + (1 if rng.random() < (want / cl) % 1 else 0)
            if len(items) + groups * cl > limit * 4:
                raise ValueError('%s would make about %d objects: keep to fewer cells.' % (r['edid'], groups * cl))
            for _ in range(groups):
                gx, gy = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
                for k in range(cl):
                    if k == 0 or not o['radius']:
                        x, y = (gx, gy) if k == 0 else (gx + rng.uniform(-64, 64), gy + rng.uniform(-64, 64))
                    else:
                        a, d = rng.uniform(0, math.pi * 2), math.sqrt(rng.random()) * o['radius']
                        x, y = gx + math.cos(a) * d, gy + math.sin(a) * d
                    g = ok(o, x, y, area)
                    if g:
                        put(o, x, y, *g)
                        placed_by[n].append((x, y))
    if len(items) > limit:
        raise ValueError('%s would place %d objects (at most %d at once): keep to fewer cells.' % (r['edid'], len(items), limit))
    cells_used = sorted('%d,%d' % c for c in per_cell)
    if body.get('preview'):
        return {'count': len(items), 'cells': cells_used, 'items': items[:2000]}
    if not items:
        raise ValueError('Nothing fitted: no ground inside %s matched its slopes and heights.' % r['edid'])
    any_cell = grid[tuple(int(v) for v in cells_used[0].split(','))]
    got = S.place({'label': 'Region objects: %s (%d)' % (r['edid'], len(items)), 'cell': GD.key(any_cell), 'items': items})
    return dict(got, count=len(items), cells=cells_used)


def region_obliterate(body):
    """The Region Editor's Obliterate: the region's objects taken away inside its areas ({region, preview}): the
    plugin's own placed things (unsaved new ones, and its own saved ones) whose base is one of the region's objects.
    The game's and other plugins' references are never touched. One Undo ('Obliterate region objects: <edid>')."""
    GD = S.GD
    r = region_data(body['region'])
    if not r['world'] or not r['areas']:
        raise ValueError('%s has no area here.' % r['edid'])
    bases = {o['object'] for o in r['objects'] if o.get('object')}
    if not bases:
        raise ValueError('%s has no objects: nothing of it to take away.' % r['edid'])
    world = GD.from_key(r['world'])
    grid = GD.grid(world)
    cells = {GD.key(c) for c in grid.values()}
    inside = lambda x, y: any(_inside(x, y, a['points']) for a in r['areas'])
    keys = []
    for k, e in S.ED.new.items():                     # (placed since Save)
        if e.get('removed') or e.get('base') not in bases:
            continue
        p = e.get('p') or [0, 0]
        if (e.get('cell') in cells or str(e.get('cell', '')).startswith('+')) and inside(p[0], p[1]):
            keys.append(k)
    act = (S.ACTIVE or '').lower()
    if act in GD.names:                                # (the plugin's own saved ones, in the area's cells)
        ai = GD.names.index(act)
        xs = [pt[0] for a in r['areas'] for pt in a['points']]
        ys = [pt[1] for a in r['areas'] for pt in a['points']]
        for (cx, cy), cell in grid.items():
            if (cx + 1) * 4096 < min(xs) or cx * 4096 > max(xs) or (cy + 1) * 4096 < min(ys) or cy * 4096 > max(ys):
                continue
            for ref in GD.refs(cell):
                f = ref['ref']
                if GD.forms.get(f, (None,))[0] != ai or f in GD.versions or GD.key(ref['base']) not in bases:
                    continue
                k = GD.key(f)
                st = S.ED.get(k) or {}
                if st.get('removed'):
                    continue
                pos = st.get('p') or ref.get('pos') or [0, 0]
                if inside(pos[0], pos[1]):
                    keys.append(k)
    if body.get('preview'):
        return {'count': len(keys)}
    if not keys:
        raise ValueError('Nothing of %s to take away: none of its objects stand inside it in your plugin.' % r['edid'])
    got = S.edit({'label': 'Obliterate region objects: %s (%d)' % (r['edid'], len(keys)),
                  'changes': [{'key': k, 'removed': True} for k in keys]})
    return dict(got, count=len(keys))


# ---------- previews: what a record draws as ----------
def preview(key):
    """{type, model, actor, tree, name} for the Object Window's turntable: the record's model, or a person's parts
    (the page asks /api/actor), or nothing to draw."""
    GD = S.GD
    base = S._base_fid(key)
    btype, edid, name, model = GD.describe(base)
    out = {'key': key, 'type': btype, 'edid': edid, 'name': name, 'model': GD.model_path(btype, model) if model else '',
           'actor': btype in S.ACTORS, 'bkey': GD.key(base)}
    return out


# The quest window's event topic tabs (CK parity, 3 Dec 2026): the topics a quest holds that the game raises itself
# (Hello, Goodbye, Attack, Noticed…), not ones the player picks or scenes play. Measured over the load order's 20,223
# topics: DIAL DATA byte 1 = category (0 topic, 1 favor, 2 scene, 3 combat, 4 favors, 5 detection, 6 service, 7 misc),
# SNAM = the subtype's four letters.
# (DATA bytes 2-3 = the subtype's number; names as xEdit's wbDefinitionsTES5 dev-4.1.6 has them, words spaced)
SUBTYPE_NAMES = ('Custom ForceGreet Rumors Custom? Intimidate Flatter Bribe AskGift Gift AskFavor Favor ShowRelationships Follow '
                 'Reject Scene Show Agree Refuse ExitFavorState MoralRefusal FlyingMountLand FlyingMountCancelLand '
                 'FlyingMountAcceptTarget FlyingMountRejectTarget FlyingMountNoTarget FlyingMountDestinationReached Attack '
                 'PowerAttack Bash Hit Flee Bleedout AvoidThreat Death GroupStrategy Block Taunt AllyKilled Steal Yield '
                 'AcceptYield PickpocketCombat Assault Murder AssaultNC MurderNC PickpocketNC StealFromNC TrespassAgainstNC '
                 'Trespass WereTransformCrime VoicePowerStartShort VoicePowerStartLong VoicePowerEndShort VoicePowerEndLong '
                 'AlertIdle LostIdle NormalToAlert AlertToCombat NormalToCombat AlertToNormal CombatToNormal CombatToLost '
                 'LostToNormal LostToCombat DetectFriendDie ServiceRefusal Repair Travel Training BarterExit RepairExit '
                 'Recharge RechargeExit TrainingExit ObserveCombat NoticeCorpse TimeToGo GoodBye Hello SwingMeleeWeapon '
                 'ShootBow ZKeyObject Jump KnockOverObject DestroyObject StandonFurniture LockedObject PickpocketTopic '
                 'PursueIdleTopic SharedInfo PlayerCastProjectileSpell PlayerCastSelfSpell PlayerShout Idle EnterSprintBreath '
                 'EnterBowZoomBreath ExitBowZoomBreath ActorCollidewithActor PlayerinIronSights OutofBreath CombatGrunt '
                 'LeaveWaterBreath').split()


# (named by the four-letter code, not DATA's number: the game's topics carry numbers from different CK eras, most old
# ones 6 below xEdit's list (ATCK is 20 on 50 topics, 26 on 13). Each code paired with its newest number in the load
# order, measured 3 Dec 2026; the few seen only with an old number shifted back by the same 6)
SUBTYPE_CODES = {'ACAC': 98, 'ACYI': 40, 'AGRE': 16, 'ALIL': 55, 'ALKL': 37, 'ALTC': 58, 'ALTN': 60, 'ASNC': 44, 'ASSA': 42,
                 'ATCK': 26, 'AVTH': 32, 'BAEX': 70, 'BASH': 28, 'BLED': 31, 'BLOC': 35, 'BREA': 95, 'BRIB': 6, 'COLO': 62,
                 'COTN': 61, 'CUST': 0, 'DEOB': 85, 'DETH': 33, 'DFDA': 65, 'ENBZ': 96, 'EXBZ': 97, 'FEXT': 18, 'FIWE': 81,
                 'FLEE': 30, 'FMAT': 22, 'FMDR': 25, 'FMLX': 20, 'FMNT': 24, 'FMRT': 23, 'FMXL': 21, 'GBYE': 78, 'GRNT': 101,
                 'GRST': 34, 'HELO': 79, 'HIT_': 29, 'IDAT': 90, 'IDLE': 94, 'INTI': 4, 'KNOO': 84, 'LOIL': 56, 'LOOB': 87,
                 'LOTC': 64, 'LOTN': 63, 'LWBS': 102, 'MREF': 19, 'MUNC': 45, 'MURD': 43, 'NOTA': 57, 'NOTC': 59, 'NOTI': 76,
                 'OBCO': 75, 'OUTB': 100, 'PCSH': 93, 'PFGT': 1, 'PICC': 41, 'PICN': 46, 'PICT': 88, 'PIRN': 99, 'POAT': 27,
                 'PURS': 89, 'REFU': 17, 'RUMO': 2, 'SCEN': 14, 'SHOW': 15, 'STEA': 38, 'STFN': 47, 'STOF': 86, 'SWMW': 80,
                 'TAUT': 36, 'TITG': 77, 'TRAN': 48, 'TRES': 49, 'VPEL': 54, 'VPES': 53, 'VPSL': 52, 'VPSS': 51, 'WTCR': 50,
                 'YIEL': 39, 'ZKEY': 82}


def subtype_name(n):
    if not 0 <= n < len(SUBTYPE_NAMES):
        return str(n)
    w = SUBTYPE_NAMES[n]
    w = re.sub(r'NC$', ' (not in combat)', w)
    w = re.sub(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', w)
    return (w[:1] + w[1:].lower().replace('npc', 'NPC').replace('z key', 'Z key')).replace('Good bye', 'Goodbye')


EVENT_TABS = [(7, 'Misc'), (3, 'Combat'), (1, 'Favors'), (4, 'Favors'), (5, 'Detection'), (6, 'Service')]


def quest_event_topics(quest):
    """{tabs: [{tab, topics: [{key, edid, kind, code, responses, new, changed}]}]} of a quest's event topics."""
    GD, ED = S.GD, S.ED
    _b, topics, _v = _quest_records(quest)
    by = {}
    for tk in topics:
        if tk.startswith('+R'):
            e = S._new_rec(tk)
            src = GD.from_key(e['_from'])
        else:
            src = GD.from_key(tk)
        f = GD.fields(src)
        d = f.get('DATA', b'')
        cat = d[1] if len(d) >= 2 else 0
        if cat in (0, 2):
            continue
        code = f.get('SNAM', b'').decode('latin-1', 'replace').strip(chr(0))
        tab = next(n for c, n in EVENT_TABS if c == cat) if any(c == cat for c, _n in EVENT_TABS) else 'Other'
        edid = (S._new_rec(tk).get('EDID') if tk.startswith('+R') else GD.edid(src)) or ''
        by.setdefault(tab, []).append({'key': tk, 'edid': edid, 'kind': subtype_name(SUBTYPE_CODES[code]) if code in SUBTYPE_CODES else code,
                                       'code': code, 'responses': len(_responses(tk)), 'new': tk.startswith('+R'),
                                       'changed': '%' + tk in ED.records})
    order = [n for _c, n in EVENT_TABS] + ['Other']
    return {'tabs': [{'tab': t, 'topics': sorted(by[t], key=lambda x: (x['kind'], x['edid']))}
                     for t in dict.fromkeys(order) if t in by]}


CATEGORIES = {0: 'Topic', 1: 'Favor', 2: 'Scene', 3: 'Combat', 4: 'Favors', 5: 'Detection', 6: 'Service', 7: 'Misc'}


def _topic_kind(tk):
    """(category number, category name, subtype code, subtype name) of a topic (DIAL DATA byte 1, SNAM)."""
    GD = S.GD
    if tk.startswith('+R'):
        e = S.ED.records.get('%' + tk) or {}
        if not e.get('_from'):
            return 0, CATEGORIES[0], 'CUST', 'Custom'
        src = GD.from_key(e['_from'])
    else:
        src = GD.from_key(tk)
    f = GD.fields(src)
    d = f.get('DATA', b'')
    cat = d[1] if len(d) >= 2 else 0
    p = _now(tk)
    if isinstance((p.get('DATA.category') or {}).get('value'), int):
        cat = p['DATA.category']['value']
    code = f.get('SNAM', b'').decode('latin-1', 'replace').strip(chr(0)) or 'CUST'
    name = subtype_name(SUBTYPE_CODES[code]) if code in SUBTYPE_CODES else code
    return cat, CATEGORIES.get(cat, str(cat)), code, name


def dialogue_where(key):
    """Where a line sits: {info, topic, branch, quest} for a response (INFO), a topic (DIAL) or a branch (DLBR), each
    {key, edid, name...} or None. topic has category / subtype (the game's shared topics, Hello, Idle, Misc...: the
    game picks a line of theirs by its conditions, not from a branch), responses (how many) and, for a response, at
    (its place among them, from 1). The Record panel's 'Where it sits' line (a tester, 4 Dec 2026: "i can't track
    the branch of the dialogue of this dialogue")."""
    GD, ED = S.GD, S.ED
    t = _known(key, ('INFO', 'DIAL', 'DLBR'))
    if not t:
        return {'error': "%s isn't a response, topic or branch" % key}
    out = {'info': None, 'topic': None, 'branch': None, 'quest': None, 'type': t}

    def name_of(k):
        p = _now(k)
        return (p.get('FULL') or {}).get('value') or ''
    tk = bk = None
    if t == 'INFO':
        if key.startswith('+R'):
            tk = (ED.records.get('%' + key) or {}).get('_topic')
        else:
            g = GD.info_topic.get(GD.from_key(key))
            tk = GD.key(g) if g else (ED.records.get('%' + key) or {}).get('_topic')
        p = _now(key)
        lines = [r['text'] for r in p['TRDT']['value']] if 'TRDT' in p else []
        out['info'] = {'key': key, 'edid': _edid(key), 'line': (lines[0] if lines else '') or '',
                       'prompt': (p.get('RNAM') or {}).get('value') or ''}
    elif t == 'DIAL':
        tk = key
    else:
        bk = key
    if tk:
        p = _now(tk)
        cat, cname, code, sname = _topic_kind(tk)
        rs = [r['info'] for r in _responses(tk)]
        out['topic'] = {'key': tk, 'edid': _edid(tk), 'name': name_of(tk), 'category': cat, 'category_name': cname,
                        'subtype': code, 'subtype_name': sname, 'responses': len(rs),
                        'shared': cat not in (0, 2),
                        'at': rs.index(key) + 1 if t == 'INFO' and key in rs else 0}
        bk = _val_key(p, 'BNAM') or None
        q = _val_key(p, 'QNAM')
    if bk and not _known(bk, ('DLBR',)):
        # (a topic whose branch isn't in the load order: a plugin with it not loaded, or deleted; a tester, 6 Dec 2026,
        # got a KeyError reading it. Said, not read)
        out['branch'] = {'key': bk, 'edid': '', 'missing': True, 'top': False, 'start': None}
        bk = None
    if bk:
        bp = _now(bk)
        out['branch'] = {'key': bk, 'edid': _edid(bk), 'top': bool((bp.get('DNAM.flags', {}).get('value') or 0) & 1),
                         'start': _val_key(bp, 'SNAM')}
        q = _val_key(bp, 'QNAM') if not tk else q
    if q and _known(q, ('QUST',)):
        out['quest'] = {'key': q, 'edid': _edid(q), 'name': name_of(q)}
    return out


GET = {'/api/views/dialogue': lambda q: dialogue_view(q['quest']),
       '/api/dialogue/where': lambda q: dialogue_where(q['key']),
       '/api/views/quests': lambda q: views_list(),
       '/api/views/region': lambda q: region_data(q['key']),
       '/api/views/regions': lambda q: regions(q['world']),
       '/api/views/preview': lambda q: preview(q['key']),
       '/api/quest/eventtopics': lambda q: quest_event_topics(q['quest'])}
POST = {'/api/views/topic': dialogue_topic_add,
        '/api/views/region/generate': region_generate, '/api/views/region/obliterate': region_obliterate}

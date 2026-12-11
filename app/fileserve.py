"""The plugin as a file: the File menu (Open recent, Earlier versions, Show in folder), cleaning, the light plugin (ESL) check, the Changes panel and the plugin's contents and details.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import os
import re
import shutil
import struct
import subprocess
import threading
import time

import clean
import esl
import espwrite
import gamedata
import home
import hostos
import playtest
import tes4

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- File menu: Open recent, Close, Earlier versions, Show in folder (after MWWS's File menu) ----------
def file_recent():
    """The active files loaded lately, newest first, that are still there: [{active, plugins, when}]."""
    out = []
    for r in S._settings().get('recent', []):
        if isinstance(r, dict) and r.get('active') and S.plugin_path(r['active']):
            out.append({'active': r['active'], 'plugins': [x for x in r.get('plugins', []) if isinstance(x, str)],
                        'when': r.get('when')})
    return out


_BACKUP = re.compile(r'^(?P<stem>.+) (?P<when>\d{4}-\d\d-\d\d \d{6})(?P<ext>\.es[plm])$', re.I)


def file_versions():
    """The active file's earlier copies kept in backups/ (by Save, Clean, Light, Put back…): [{name, when, size}]."""
    if not S.ACTIVE:
        return []
    stem, ext = os.path.splitext(S.ACTIVE)
    out = []
    for folder, _dirs, names in os.walk(home.BACKUPS):
        for n in names:
            m = S._BACKUP.match(n)
            if m and m.group('stem').lower() == stem.lower() and m.group('ext').lower() == ext.lower():
                path = os.path.join(folder, n)
                out.append({'name': os.path.relpath(path, home.BACKUPS), 'when': m.group('when'),
                            'size': os.path.getsize(path)})
    out.sort(key=lambda v: v['when'], reverse=True)
    return out


def file_restore(body):
    """Put the active file back to an earlier copy: the file as it is now is kept in backups/ first, then the game
    loads again with it. Refused with unsaved edits (they'd be thrown away) or while Skyrim runs."""
    if not S.ACTIVE:
        raise ValueError('No active file.')
    if S.ED:
        raise ValueError('There are unsaved changes: Save or throw them away first.')
    if playtest.game_running():
        raise ValueError('Skyrim is running and holds the plugin open: close it first.')
    want = os.path.normpath(os.path.join(home.BACKUPS, body['name']))
    if not want.startswith(os.path.normpath(home.BACKUPS) + os.sep) or not os.path.isfile(want) \
            or not any(v['name'] == body['name'] for v in S.file_versions()):
        raise ValueError('That copy isn\'t one of this plugin\'s backups.')
    path = S.plugin_path(S.ACTIVE) or os.path.join(S.GD.data_dir, S.ACTIVE)
    stem, ext = os.path.splitext(S.ACTIVE)
    keep = os.path.join(home.BACKUPS, '%s %s%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    low = S.ACTIVE.lower()
    if low in S.GD.names:                 # (Windows won't replace a file that's open: let go of it first)
        S.GD.plugins[S.GD.names.index(low)].close()
    if os.path.isfile(path):
        shutil.copy2(path, keep)
        home.prune_backups(S.ACTIVE)
    shutil.copy2(want, path + '.skyforge-new')
    home.replace(path + '.skyforge-new', path)
    S.STATE['loading'] = True
    threading.Thread(target=S.load, args=S._last(), daemon=True).start()
    return {'restored': body['name'], 'kept': os.path.basename(keep)}


def backups_show():
    """Skyforge's backups folder (earlier copies of plugins, settings, load orders...) in File Explorer (the owner,
    5 Dec 2026: "a way to get to the backup folder from the program")."""
    os.makedirs(home.BACKUPS, exist_ok=True)
    if os.name == 'nt':
        subprocess.Popen(['explorer', os.path.normpath(home.BACKUPS)])
    else:
        hostos.detached(['xdg-open', home.BACKUPS])
    return {'shown': home.BACKUPS}


def file_show():
    """The active file in its folder, in Windows' File Explorer (the user's click)."""
    path = S.plugin_path(S.ACTIVE) if S.ACTIVE else None
    if not path or not os.path.isfile(path):
        raise ValueError('The plugin isn\'t saved yet.')
    if os.name == 'nt':
        subprocess.Popen(['explorer', '/select,', os.path.normpath(path)])
    else:
        hostos.detached(['xdg-open', os.path.dirname(path)])
    return {'shown': path}


# ---------- cleaning (clean.py): a plugin's ITMs and deleted references fixed, as xEdit's Quick Auto Clean ----------
def _clean_target(name):
    """(load-order index, file path) of a loaded plugin that may be cleaned (the active one when none is named)."""
    name = (name or S.ACTIVE or '').strip()
    if not name:
        raise clean.CantClean('Choose a plugin to clean: there is no active file.')
    clean.refuse_official(S.GD, name)
    low = name.lower()
    if low not in S.GD.names:
        raise clean.CantClean("%s isn't loaded: tick it in File > Data first (cleaning compares it with its masters)." % name)
    path = S.plugin_path(S.fname(S.GD.names.index(low)))
    if not path:
        raise clean.CantClean("%s isn't saved yet: there is no file to clean." % name)
    return S.GD.names.index(low), path


def clean_choices():
    """Loaded plugins that may be cleaned (not the game's own files), the active one first."""
    official = {n.lower() for n in gamedata.official_plugins(S.GD.data_dir)} | {n.lower() for n in gamedata.OFFICIAL}
    names = [S.fname(i) for i in range(len(S.GD.plugins)) if S.GD.names[i] not in official]
    return sorted(names, key=lambda n: (n.lower() != (S.ACTIVE or '').lower(), 0))


def clean_preview(q):
    i, path = S._clean_target(q.get('plugin'))
    got = clean.preview(S.GD, i, path)
    got.update(choices=S.clean_choices(), unsaved=bool(S.ED))
    return got


def clean_fix(body):
    """Clean a plugin (a file step, not an Undo: the old file is in backups/), then load the game again as it was."""
    i, path = S._clean_target(body.get('plugin'))
    if S.ED:
        raise clean.CantClean('There are unsaved changes: Save first, then clean (loading again afterwards would '
                              'lose them).')
    what = [k for k in ('itm', 'udr', 'navm') if body.get(k, k != 'navm')]
    if not what:
        raise clean.CantClean('Tick at least one thing to clean.')
    let_go = []
    try:
        got = clean.fix(S.GD, i, path, home.BACKUPS, what, release=lambda: (S.GD.plugins[i].close(), let_go.append(1)))
    finally:
        if let_go:                      # (the file was let go of: load again, with it cleaned or as it was)
            loaded = [S.fname(k) for k in range(len(S.GD.plugins))]
            S.STATE['loading'] = True
            threading.Thread(target=S.load, args=(loaded, S.ACTIVE), daemon=True).start()
    return got


# ---------- the Changes panel ("My mod" in MWWS): every unsaved change, by kind ----------
def _is_world_key(k):
    try:
        g = S.GD.from_key(k)
    except (KeyError, ValueError):
        return False
    return g in S.GD.forms and S.GD.forms[g][1].tag == 'WRLD'


def _cell_label(ck):
    if not ck:
        return ''
    if ck.startswith('+C'):
        pl = S.ED.places.get(ck.split('|')[0])
        return (pl.get('name') or pl.get('edid') or ck) if pl else ck
    try:
        c = S.GD.from_key(ck)
        return S.GD.name(c) or S.GD.edid(c) or ck
    except (KeyError, ValueError):
        return ck


def changes_list():
    """Every unsaved change, grouped: [{group, rows: [{key, label, sub, go: {kind, key}}]}]. go says how the page
    shows it (a record, a thing in its cell, a place, ground)."""
    groups = {}

    def add(g, row):
        groups.setdefault(g, []).append(row)
    for k, e in S.ED.records.items():
        key = k[1:]
        if key.startswith('+R'):
            add('New records', {'key': k, 'label': e.get('EDID') or S._rec_name(S._rfid(key)) or key,
                                'sub': '%s · a copy of %s' % (e.get('_type'), S.GD.edid(S.GD.from_key(e['_from'])) or e['_from']),
                                'go': {'kind': 'record', 'key': key}})
        else:
            f = S.GD.from_key(key)
            add('Changed records', {'key': k, 'label': S.GD.edid(f) or S._rec_name(f) or key,
                                    'sub': '%s · %s' % (S.GD.forms[f][1].tag, 'deleted' if e.get('_deleted') else 'voice' if espwrite.voice_only(e) else
                                                        ', '.join(sorted(p for p in e if not p.startswith('_')))[:80]),
                                    'go': {'kind': 'record', 'key': key}})
    for k, e in S.ED.refs.items():
        f = S.GD.from_key(k)
        what = 'removed' if e.get('removed') else 'replaced by %s' % S._rec_name(S._rfid(e['base'])) if e.get('base') else 'moved' if 'p' in e else 'changed'
        add('Things changed', {'key': k, 'label': S._rec_name(S._base_of(k)) if S.GD.forms[f][1].tag in ('REFR', 'ACHR') else k,
                               'sub': '%s · %s' % (what, S._cell_label(S.GD.key(S.GD.ref_cell[f])) if f in S.GD.ref_cell else ''),
                               'go': {'kind': 'thing', 'key': k, 'cell': S.GD.key(S.GD.ref_cell[f]) if f in S.GD.ref_cell else ''}})
    for k, e in S.ED.new.items():
        b = e['base']
        add('Things placed', {'key': k, 'label': S._rec_name(S._rfid(b)) if b.startswith('+R') else (S.GD.name(S.GD.from_key(b)) or S.GD.edid(S.GD.from_key(b))),
                              'sub': S._cell_label(e['cell']), 'go': {'kind': 'thing', 'key': k, 'cell': e['cell']}})
    for k, pl in S.ED.places.items():
        add('New places', {'key': k, 'label': pl.get('name') or pl.get('edid') or k, 'sub': pl.get('kind', ''),
                           'go': {'kind': 'place', 'key': k}})
    for k, e in S.ED.cellinfo.items():
        if _is_world_key(k[1:]):            # (a worldspace: the World properties card)
            add('Places renamed', {'key': k, 'label': e.get('name') or e.get('edid') or S._cell_label(k[1:]),
                                   'sub': 'world properties' if e.get('wprops') else 'worldspace',
                                   'go': {'kind': 'world', 'key': k[1:]}})
            continue
        add('Places renamed', {'key': k, 'label': e.get('name') or e.get('edid') or S._cell_label(k[1:]),
                               'sub': 'cell properties' if e.get('props') and 'edid' not in e else S._cell_label(k[1:]),
                               'go': {'kind': 'place', 'key': k[1:]}})
    for k in S.ED.land:
        add('Ground', {'key': k, 'label': S._cell_label(k[1:]) or k[1:], 'sub': 'ground shaped or painted',
                       'go': {'kind': 'place', 'key': k[1:]}})
    for k, e in S.ED.nav.items():
        add('Navmesh', {'key': k, 'label': S._cell_label(k[1:]) or k[1:],
                        'sub': '%s, %d triangles%s%s' % (e.get('how', 'generated'), len(e['nvnm']['tris']),
                                                         ' + %d separate' % len(e['extra']) if e.get('extra') else '',
                                                         ", replaces the game's" if e.get('replace') else ''),
                        'go': {'kind': 'place', 'key': k[1:]}})
    for k in sorted(S.ED.meta):
        if k.startswith('$nav|') and S.ED.meta[k]:      # (a world navmesh job: its store, one row; Undo takes it all)
            import navjob
            st = navjob.store(S.ED.meta[k]['file'])
            add('Navmesh', {'key': k, 'label': S._cell_label(k[5:]) or k[5:],
                            'sub': 'world navmesh: %d cells, %d triangles' % (
                                len(st.done()), sum(c.get('tris', 0) for c in list(st.index['cells'].values()) if c.get('s') == 'done')),
                            'go': {'kind': 'place', 'key': k[5:]}})
    for k in sorted(S.ED.meta.get('$flow') or {}):
        world_file, xy = k.split('|')
        add('Water flow', {'key': '$flow|' + k, 'label': 'Cell %s' % xy.replace(',', ', '),
                           'sub': 'flow map painted (%s)' % ('your own world' if world_file == '+' else world_file),
                           'go': {'kind': 'flow', 'cell': xy}})
    for w, pairs in sorted((S.ED.meta.get('$ltexswap') or {}).items()):     # (World > Swap ground texture)
        for a, b in sorted(pairs.items()):
            add('Ground', {'key': '$ltexswap|%s|%s' % (w, a), 'label': '%s -> %s' % (S._edid_of(a), S._edid_of(b)),
                           'sub': 'ground texture swapped at Save', 'go': {'kind': 'place', 'key': w}})
    # (the plugin's own details and imported files: kept beside the edits (ED.meta), so they were missing here and
    # couldn't be taken back from the panel; found by the 1.0 walk, 5 Dec 2026)
    h = S.ED.meta.get('$header')
    if h:
        add('Plugin', {'key': '$header', 'label': 'Plugin details',
                       'sub': ' · '.join(x for x in ('author: ' + h['author'] if h.get('author') else '',
                                                     'description' if h.get('description') else '') if x) or 'cleared',
                       'go': {'kind': 'header'}})
    for path in sorted(S.ED.meta.get('$assets') or {}):
        add('Imported files', {'key': '$assets|' + path, 'label': path.split(chr(92))[-1], 'sub': path,
                               'go': {'kind': 'asset', 'path': path}})
    order = ['Things placed', 'Things changed', 'New places', 'Places renamed', 'Ground', 'Water flow', 'Navmesh',
             'New records', 'Changed records', 'Imported files', 'Plugin']
    return {'groups': [{'group': g, 'rows': groups[g]} for g in order if g in groups], 'edits': S.ED.summary()}


def changes_drop(body):
    """Take changes back ({keys}): one Undo. A new record something still uses, or a new place, goes through its own
    delete (which says what's in the way)."""
    keys = body['keys']
    simple = {}
    flow = dict(S.ED.meta.get('$flow') or {})
    have = dict(S.ED.meta.get('$assets') or {})
    for k in keys:
        if k.startswith('$flow|'):              # (a cell's painted water flow: back to the game's)
            flow.pop(k[len('$flow|'):], None)
            simple['$flow'] = flow or None
            continue
        if k.startswith('$ltexswap|'):          # (a ground texture swap: not done at Save)
            _x, w, a = k.split('|', 2)
            sw = simple.get('$ltexswap', {ww: dict(v) for ww, v in (S.ED.meta.get('$ltexswap') or {}).items()}) or {}
            sw.get(w, {}).pop(a, None)
            if w in sw and not sw[w]:
                sw.pop(w)
            simple['$ltexswap'] = sw or None
            continue
        if k == '$header':                      # (the plugin's author and description: as before)
            simple['$header'] = None
            continue
        if k.startswith('$assets|'):            # (an imported model or texture: not copied at Save)
            have.pop(k[len('$assets|'):], None)
            simple['$assets'] = have or None
            continue
        if k.startswith('%+R'):
            if len(keys) == 1:
                return S.record_delete({'key': k[1:]})
            raise ValueError('Take new records out one at a time (each says what still uses it).')
        if k.startswith('+C'):
            if len(keys) == 1:
                return S.delete_place({'id': k})
            raise ValueError('Take new places out one at a time.')
        simple[k] = None
    n = len([k for k in keys if not k.startswith('%+R') and not k.startswith('+C')])
    S.ED.apply('Take back %d change%s' % (n, '' if n == 1 else 's') if n > 1 else 'Take back a change', simple)
    return {'edits': S.ED.summary()}
_contents = [None, None, None]     # [GD, plugin index, plugin_contents()'s answer]: the saved file changes only with a load
_CONTENT_ROWS = 300         # rows a kind shows at most (the rest are counted)
_CELL_GROUPS = (tes4.G_CELL_CHILDREN, tes4.G_CELL_PERSISTENT, tes4.G_CELL_TEMPORARY, tes4.G_CELL_VWD)


def plugin_cell(cell_key, limit=600):
    """The saved active plugin's own things in one cell (Changes › In the plugin, a cell opened: a tester, 30 Nov 2026:
    "how do I see the objects that I added or changed"): [{key, label, sub, go}], placed first."""
    if not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        return {'rows': []}
    ai = S.GD.names.index(S.ACTIVE.lower())
    p = S.GD.plugins[ai]
    cell = S.GD.from_key(cell_key)
    rows = []
    for rec, path in p.walk():
        if rec.tag not in gamedata.REF_TYPES or rec.tag == 'NAVM':
            continue
        label = next((lab for gt, lab, _o in reversed(path) if gt in S._CELL_GROUPS), None)
        if label is None or S.GD.to_global(ai, label) != cell:
            continue
        fid = S.GD.to_global(ai, rec.formid)
        f = p.fields(rec)
        what = 'placed' if fid >> 24 == ai else 'changed'
        if rec.flags & 0x20:
            what = 'removed'
        elif what == 'changed' and rec.flags & 0x800:
            d = f.get('DATA')
            if d and len(d) >= 12 and struct.unpack_from('<f', d, 8)[0] <= -29999:
                what = 'removed'            # (sunk out of sight and disabled: how Skyforge removes one)
        name = edid = ''
        if 'NAME' in f and len(f['NAME']) >= 4:
            base = S.GD.to_global(ai, struct.unpack_from('<I', f['NAME'])[0])
            if base in S.GD.forms:
                _t, edid, name, _m = S.GD.describe(base)
        rows.append({'key': S.GD.key(fid), 'label': name or edid or S.GD.key(fid), 'sub': what + (' · ' + edid if edid and name else ''),
                     'go': {'kind': 'thing', 'key': S.GD.key(fid), 'cell': cell_key}, '_o': ('placed', 'changed', 'removed').index(what)})
    rows.sort(key=lambda r: (r.pop('_o'), r['label'].lower()))
    return {'rows': rows[:limit], 'more': max(0, len(rows) - limit), 'n': len(rows)}


def plugin_contents(every=False):
    """What the active plugin holds as saved (the Changes panel's "In the plugin"), read from the file through GD,
    not from the edits: its worldspaces, its cells with what each holds (things placed, changed, removed, ground,
    navmesh), then its records kind by kind, new ones and changes to other files'. {name, saved, total, groups:
    [{group, sub, n, more, rows: [{key, label, sub, go}]}]}; go as changes_list's."""
    name = S.ACTIVE or S.NEW_NAME or ''
    if not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        return {'name': name, 'saved': False, 'total': 0, 'groups': []}
    ai = S.GD.names.index(S.ACTIVE.lower())
    if not every and S._contents[0] is S.GD and S._contents[1] == ai:
        return S._contents[2]
    lim = None if every else S._CONTENT_ROWS          # (every row: Split and Save a part need them all)
    p = S.GD.plugins[ai]
    cells, kinds, total = {}, {}, 0
    for rec, path in p.walk():
        total += 1
        fid = S.GD.to_global(ai, rec.formid)
        new = fid >> 24 == ai
        tag = rec.tag
        if tag in gamedata.REF_TYPES or tag == 'LAND':
            label = next((lab for gt, lab, _o in reversed(path) if gt in S._CELL_GROUPS), None)
            if label is None:
                continue
            c = cells.setdefault(S.GD.to_global(ai, label), {})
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
        return S.GD.plugins[fid >> 24].path.replace('\\', '/').rsplit('/', 1)[-1]

    def label_of(fid, rec):
        f = p.fields(rec)
        e = tes4.zstr(f['EDID']) if f.get('EDID') else ''
        try:
            n = S.GD.name(fid)
        except Exception:
            n = ''
        return (e + (' · ' + n if n and n != e else '')) if e else (n or S.GD.key(fid))

    groups = []
    worlds = kinds.pop('WRLD', [])
    if worlds:
        groups.append({'group': 'Worldspaces', 'n': len(worlds), 'more': 0, 'sub': S._new_changed(worlds),
                       'rows': [{'key': S.GD.key(f), 'label': label_of(f, r), 'sub': 'new' if nw else 'changes ' + owner(f),
                                 'go': {'kind': 'world', 'key': S.GD.key(f)}} for f, nw, r in worlds]})
    if cells:
        order = ('placed', 'changed', 'removed', 'ground', 'navmesh')
        persistent = {cell: world for world, cell in S.GD.world_persistent.items()}
        rows = []
        for c, what in sorted(cells.items(), key=lambda x: -sum(v for k, v in x[1].items() if k != '_cell')):
            ck = S.GD.key(c) if c in S.GD.forms else ''
            bits = ['%d %s' % (what[k], k) if k in ('placed', 'changed', 'removed') else k for k in order if what.get(k)]
            if what.get('_cell') == 'new':
                bits.insert(0, 'new')
            grid = S.GD.cell_grid(c) if c in S.GD.ext_cells else None
            label = S._cell_label(ck) or ck
            if grid and label == ck:
                label = '%s %d, %d' % (S.GD.edid(S.GD.ext_cells[c]) or 'wilderness', grid[0], grid[1])
            elif label == ck and c in persistent:
                label = '%s (persistent)' % (S.GD.edid(persistent[c]) or ck)
            # (a world's persistent cell isn't a place to stand in: its record is shown instead)
            rows.append({'key': ck, 'label': label, 'sub': ' · '.join(bits) or 'cell changed',
                         'go': {'kind': 'record' if c in persistent else 'place', 'key': ck}})
        shown = rows[:lim]
        sums = {k: sum(w.get(k, 0) for w in cells.values()) for k in ('placed', 'changed', 'removed')}
        groups.append({'group': 'Cells', 'n': len(rows), 'more': len(rows) - len(shown), 'rows': shown,
                       'sub': ' · '.join('%d %s' % (v, k) for k, v in sums.items() if v)})
    known = [t for _g, ks in S.OBJECT_TREE for _l, t in ks]
    for tag in sorted(kinds, key=lambda t: (known.index(t) if t in known else len(known), S._KIND_NAMES.get(t, t))):
        recs = kinds[tag]
        rows = [{'key': S.GD.key(f), 'label': label_of(f, r), 'sub': ('deleted · ' if r.flags & 0x20 else '') +
                 ('new' if nw else 'changes ' + owner(f)), 'go': {'kind': 'record', 'key': S.GD.key(f)}}
                for f, nw, r in recs[:lim]]
        groups.append({'group': S._KIND_NAMES.get(tag, tag), 'type': tag, 'n': len(recs), 'more': len(recs) - len(rows),
                       'sub': S._new_changed(recs), 'rows': rows})
    got = {'name': name, 'saved': True, 'total': total, 'groups': groups}
    if not every:
        S._contents[:] = [S.GD, ai, got]
    return got


def _new_changed(recs):
    new = sum(1 for _f, nw, _r in recs if nw)
    return ' · '.join(s for s in ('%d new' % new if new else '', '%d changed' % (len(recs) - new) if len(recs) > new else '') if s)


def plugin_details(body):
    """The plugin's author and description ({author, description}), written into its header at Save: one Undo."""
    h = {'author': str(body.get('author', ''))[:500], 'description': str(body.get('description', ''))[:2000]}
    S.ED.apply('Plugin details', {'$header': h})
    return {'edits': S.ED.summary()}


# ---------- File › Light plugin (ESL): the check, compacting form IDs, the light flag (esl.py) ----------
def _esl_path():
    if not S.ACTIVE:
        raise esl.CantCompact('Save your work into a plugin first (File › Save).')
    path = S.plugin_path(S.ACTIVE)
    if not path:
        raise esl.CantCompact("%s isn't saved yet: Save first." % S.ACTIVE)
    return path


def esl_info():
    """esl.check for the active plugin, with the plugins in Data (or the MO2 profile) that master on it."""
    path = S._esl_path()
    mastered = [f['name'] for f in S.data_files(S.GD.data_dir)
                if any(m.lower() == S.ACTIVE.lower() for m in f.get('masters', []))]
    got = esl.check(path, mastered)
    stem = os.path.splitext(S.ACTIVE)[0].lower()
    got['archives'] = [n for n in os.listdir(os.path.dirname(path))
                       if n.lower().endswith('.bsa') and n.lower().startswith(stem)]
    got['unsaved'] = bool(S.ED)
    return got


def _esl_reload():
    loaded = [S.fname(i) for i in range(len(S.GD.plugins))]
    S.STATE['loading'] = True
    threading.Thread(target=S.load, args=(loaded, S.ACTIVE), daemon=True).start()


def esl_compact(body):
    """Compact the active plugin's form IDs (one file step, not an Undo; the old file in backups/), then flag it
    light when body['light'], then load again."""
    path = S._esl_path()
    if S.ED:
        raise esl.CantCompact('There are unsaved changes: Save first, then compact.')
    info = S.esl_info()
    if not info['can_compact']:
        raise esl.CantCompact(' '.join(info['reasons']) or '%s needs no compacting.' % S.ACTIVE)
    S.GD.plugins[S.GD.names.index(S.ACTIVE.lower())].close()      # (Windows won't replace a file that's open)
    try:
        got = esl.compact_file(path, home.BACKUPS, os.path.join(home.HOME, 'cache'))
        if body.get('light'):
            got['light'] = esl.set_light(path, True, home.BACKUPS)['changed']
    finally:
        S._esl_reload()
    return got


def esl_light(body):
    """Set or clear the active plugin's light flag (header 0x200); only set when its own form IDs fit."""
    path = S._esl_path()
    if S.ED:
        raise esl.CantCompact('There are unsaved changes: Save first.')
    on = bool(body.get('on', True))
    if on and not esl.check(path)['fits']:
        raise esl.CantCompact("Its own form IDs don't fit a light plugin yet: compact them first.")
    S.GD.plugins[S.GD.names.index(S.ACTIVE.lower())].close()
    try:
        got = esl.set_light(path, on, home.BACKUPS)
    finally:
        S._esl_reload()
    return got


def plugin_take_out(body):
    """POST /api/plugin/takeout {keys}: records taken out of the saved active plugin (the CK's Ignore; clean.take_out:
    a file step, the old file in backups/, then the game loaded again as it was). Refused with unsaved changes, and
    for a record of the plugin's own that anything still points at."""
    import usage
    if S.ED:
        raise clean.CantClean('There are unsaved changes: Save first, then take records out (loading again '
                              'afterwards would lose them).')
    if not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        raise clean.CantClean('The active plugin isn’t saved yet: there is no file to take records out of.')
    i = S.GD.names.index(S.ACTIVE.lower())
    path = S.plugin_path(S.ACTIVE)
    fids = [S.GD.from_key(k) for k in body.get('keys') or []]
    if not fids:
        raise clean.CantClean('Choose records to take out.')
    own = [f for f in fids if f >> 24 == i]
    if own:
        st = usage.status(S.GD)
        if st['state'] == 'none':
            usage.start(S.GD)
        if usage.status(S.GD)['state'] != 'ready':
            raise clean.CantClean('Still gathering what uses what (Use info): try again in a moment.')
        idx, going = usage.current(S.GD), set(fids)
        for f in own:
            users = [u for u in idx.of(f) if u not in going]
            if users:
                names = ', '.join(S.GD.edid(u) or S.GD.key(u) for u in users[:3])
                raise clean.CantClean('%s is still used by %s%s: take that out or change it first.' % (
                    S.GD.edid(f) or S.GD.key(f), names, ' and %d more' % (len(users) - 3) if len(users) > 3 else ''))
    let_go = []
    try:
        got = clean.take_out(S.GD, i, path, home.BACKUPS, fids, release=lambda: (S.GD.plugins[i].close(), let_go.append(1)))
    finally:
        if let_go:
            loaded = [S.fname(k) for k in range(len(S.GD.plugins))]
            S.STATE['loading'] = True
            threading.Thread(target=S.load, args=(loaded, S.ACTIVE), daemon=True).start()
    return {'removed': [S.GD.key(f) for f in got['removed']], 'backup': got['backup']}


# ---------- Split plugin (File menu): Core + modules for a FOMOD installer ----------

def plugin_split(body):
    """POST /api/plugin/split {modules: {name: [keys of cells, worlds, topics, records]}, show}: the saved active plugin
    written as '<stem> - Core.esm' and '<stem> - <module>.esp' in releases/<stem>/split <date time>/ (Skyforge's own
    folder, never Data; the plugin itself untouched). Refused with unsaved changes (Save first: the file is what's
    split). {files, moved (records of a module that moved to Core: another module or Core uses them), folder}."""
    import time
    import splitplugin
    if S.ED:
        raise ValueError('There are unsaved changes: Save first, then split (the saved file is what gets split).')
    if not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        raise ValueError('The active plugin isn\'t saved yet: there is no file to split.')
    i = S.GD.names.index(S.ACTIVE.lower())
    path = S.plugin_path(S.ACTIVE)
    masters = [m.lower() for m in (S.GD.plugins[i].header.get('masters') or [])]
    own = len(masters)

    def local(key):
        name, obj = key.rsplit(':', 1)
        name = name.lower()
        top = own if name == S.ACTIVE.lower() else masters.index(name) if name in masters else None
        if top is None:
            raise ValueError('%s isn\'t in %s or its masters.' % (key, S.ACTIVE))
        return (top << 24) | int(obj, 16)
    picks = {}
    for mod, keys in (body.get('modules') or {}).items():
        mod = (mod or '').strip()
        if not mod or mod.lower() == 'core':
            continue
        picks[mod] = [local(k) for k in keys or []]
    stem = os.path.splitext(S.ACTIVE)[0]
    folder = os.path.join(home.HOME, 'releases', stem, 'split ' + time.strftime('%Y-%m-%d %H%M%S'))
    try:
        got = splitplugin.split(path, picks, folder)
    except splitplugin.CantSplit as e:
        raise ValueError(str(e))
    got['folder'] = folder
    for f in got['files']:
        f.pop('path', None)
    if body.get('show') and os.name == 'nt':
        subprocess.Popen(['explorer', os.path.normpath(folder)])
    return got


def _hold_of(loc, depth=8):
    """The hold a location is in, by name ('Whiterun' for Whiterun Hold), following its parents; or None."""
    GD = S.GD
    kw = _hold_of.kw if getattr(_hold_of, 'gd', None) is GD else None
    if kw is None:
        kw = next((f for f, (_i, r) in GD.forms.items() if r.tag == 'KYWD' and GD.edid(f) == 'LocTypeHold'), 0)
        _hold_of.gd, _hold_of.kw = GD, kw
    while loc and depth > 0 and loc in GD.forms:
        f = GD.fields(loc)
        ks = f.get('KWDA') or b''
        i = GD.forms[loc][0]
        if kw and any(GD.to_global(i, struct.unpack_from('<I', ks, n)[0]) == kw for n in range(0, len(ks) - 3, 4)):
            name = GD.name(loc) or GD.edid(loc) or ''
            return re.sub(r'\s*Hold$', '', name).strip() or name
        p = f.get('PNAM')
        loc = GD.to_global(i, struct.unpack_from('<I', p)[0]) if p and len(p) >= 4 else None
        depth -= 1
    return None


def _cell_loc(c):
    GD = S.GD
    f = GD.fields(c)
    x = f.get('XLCN')
    return GD.to_global(GD.forms[c][0], struct.unpack_from('<I', x)[0]) if x and len(x) >= 4 else None


def _door_out(c, depth=4):
    """The outside cell an interior's load door opens into (through other interiors if need be), or None."""
    GD = S.GD
    seen = set()
    while c is not None and depth > 0 and c not in seen:
        seen.add(c)
        nxt = None
        for r in GD.refs(c):
            if not r.get('leads'):
                continue
            try:
                i, f = GD.ref_fields(GD.cell_refs[GD.ref_cell[r['ref']]][r['ref']])
                v = struct.unpack_from('<I6f', f['XTEL'])
            except Exception:
                continue
            other = GD.to_global(i, v[0])
            oc = GD.ref_cell.get(other)
            if oc is None:
                continue
            world = next((w for w, pc in GD.world_persistent.items() if pc == oc), None)
            if world is not None:                       # (a door in a world's persistent cell: the grid cell at it)
                oc = GD.grid(world).get((int(v[1] // 4096), int(v[2] // 4096)))
            if oc in GD.ext_cells:
                return oc
            if oc is not None and nxt is None:
                nxt = oc
        c = nxt
        depth -= 1
    return None


def split_layout(q=None):
    """GET /api/plugin/split/layout: every cell, world, topic and record of the saved active plugin (plugin_contents,
    every row), each cell with the area it's in (its hold, from its location; else its world) and an interior with
    the outside cell its door opens into ('follows'), so Split and Save a part can sort them for you."""
    c = plugin_contents(every=True)
    GD = S.GD
    for g in c.get('groups') or []:
        if g['group'] != 'Cells':
            continue
        for row in g['rows']:
            try:
                f = GD.from_key(row['key'])
            except (KeyError, ValueError):
                continue
            if f not in GD.forms:
                continue
            ext = f in GD.ext_cells
            row['interior'] = not ext and f not in set(GD.world_persistent.values())
            out = _door_out(f) if row['interior'] else None
            if out is not None:
                row['follows'] = GD.key(out)
            at = out if out is not None else f
            area = _hold_of(_cell_loc(at)) or _hold_of(_cell_loc(f))
            if not area and at in GD.ext_cells:
                w = GD.ext_cells[at]
                area = GD.name(w) or GD.edid(w)
            row['area'] = area or ('Interiors' if row['interior'] else 'Other')
    return c


def _local_fid(key):
    """A key as the active plugin writes its form ID (its own forms after its masters)."""
    i = S.GD.names.index(S.ACTIVE.lower())
    masters = [m.lower() for m in (S.GD.plugins[i].header.get('masters') or [])]
    name, obj = key.rsplit(':', 1)
    name = name.lower()
    top = len(masters) if name == S.ACTIVE.lower() else masters.index(name) if name in masters else None
    if top is None:
        raise ValueError('%s isn\'t in %s or its masters.' % (key, S.ACTIVE))
    return (top << 24) | int(obj, 16)


def plugin_part(body):
    """POST /api/plugin/part {keys: [cells, worlds, topics, records], name, preview}: those (with what each holds) and
    every record of the plugin's own they need, saved as a plugin of their own: the original's masters only, no Core
    (a tester's idea, 6 Dec 2026: a FOMOD option that stands alone). In releases/<stem>/parts/; the plugin itself
    untouched. preview: only what would go in. {name, records, picked, needed: [{edid, tag}], folder}."""
    import time
    import splitplugin
    if S.ED:
        raise ValueError('There are unsaved changes: Save first (the saved file is what a part is taken from).')
    if not S.ACTIVE or S.ACTIVE.lower() not in S.GD.names:
        raise ValueError('The active plugin isn\'t saved yet: there is nothing to take a part from.')
    keys = [k for k in body.get('keys') or [] if k]
    if not keys:
        raise ValueError('Tick what the part should hold first.')
    stem = os.path.splitext(S.ACTIVE)[0]
    name = (body.get('name') or '').strip() or '%s - Part' % stem
    if not name.lower().endswith(('.esp', '.esl')):
        name += '.esp'
    path = S.plugin_path(S.ACTIVE)
    folder = os.path.join(home.HOME, 'releases', stem, 'parts')
    try:
        got = splitplugin.part(path, [_local_fid(k) for k in keys], folder, name, preview=bool(body.get('preview')))
    except splitplugin.CantSplit as e:
        raise ValueError(str(e))
    got['folder'] = folder
    got.pop('path', None)
    return got


def split_show(body):
    """The last split's folder in File Explorer."""
    folder = body.get('folder') or ''
    root = os.path.normcase(os.path.join(home.HOME, 'releases'))
    if not os.path.normcase(os.path.abspath(folder)).startswith(root) or not os.path.isdir(folder):
        raise ValueError('That folder isn\'t there.')
    if os.name == 'nt':
        subprocess.Popen(['explorer', os.path.normpath(folder)])
    else:
        hostos.detached(['xdg-open', folder])
    return {'shown': folder}

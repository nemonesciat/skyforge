"""Make patch: a merged patch over the whole load order, as Wrye Bash's bashed patch (and Synthesis's leveled-list
patchers) make one. Where several plugins change the same list, the game takes only the last one's: every other
plugin's additions and removals are lost. Here each later version of a record is compared with the version it was
made against (the last of ITS masters to have the record, else the record's own first), and what it added, took out
or changed is laid onto the original, plugin after plugin, in load order:

- leveled lists (LVLI, LVLN, LVSP: LVLO entries; Wrye Bash's Relev / Delev),
- containers' contents (CONT CNTO), characters' inventory, factions, spells, perks and outfit (NPC_ CNTO, SNAM, SPLO,
  PRKR, DOFT / SOFT: the last plugin to change an outfit wins),
- keywords (KWDA) on items and armour, a race's spells and keywords, outfits' contents (OTFT INAM), form lists (FLST).

The result is a set of record edits ({'%key': {path: rows}}: schema.py's plain fields), laid into the active plugin as
one Undo; Save writes them like any other record change. A record whose merge comes out the same as the winning
version needs nothing. A record that a plugin loading AFTER the active one changes is left out (that plugin would win
over the patch in the game).

Bash tags (read only): '{{BASH:Delev,Relev}}' in a plugin's description, and LOOT's masterlist / userlist when LOOT
is installed (its 'tag:' lists; a tag with a condition is taken as given: conditions aren't worked out here). They
matter only when removals are taken 'tagged': then a plugin's removals (and changed entries) count only when it
carries the field's tag, as Wrye Bash does; additions always count."""
import collections
import os
import re
import struct

import schema
import tes4

ITEMS = ('WEAP', 'ARMO', 'AMMO', 'BOOK', 'KEYM', 'MISC', 'ALCH', 'INGR', 'SLGM', 'SCRL')
# (what is merged: kind -> (label, {record type: [field tags]}))
KINDS = {
    'lists': ('Leveled lists', {'LVLI': ['LVLO'], 'LVLN': ['LVLO'], 'LVSP': ['LVLO']}),
    'containers': ('Containers', {'CONT': ['CNTO']}),
    'npcs': ('Characters', {'NPC_': ['CNTO', 'SNAM', 'SPLO', 'PRKR', 'DOFT', 'SOFT']}),
    'keywords': ('Keywords on items and armour', {t: ['KWDA'] for t in ITEMS}),
    'races': ('Races', {'RACE': ['SPLO', 'KWDA']}),
    'outfits': ('Outfits', {'OTFT': ['INAM']}),
    'formlists': ('Form lists', {'FLST': ['LNAM']}),
}
# Wrye Bash's tag for taking a plugin's removals (and changed entries) from a field, by (type, field)
REMOVE_TAG = {'LVLO': ('Delev',), 'CNTO': ('Invent.Remove', 'Invent'), 'KWDA': ('Keywords',), 'SNAM': ('Factions',),
              'SPLO': ('Actors.Spells',), 'PRKR': ('Actors.Perks.Remove',), 'INAM': ('Outfits.Remove',),
              'LNAM': ('Deflst',)}
CHANGE_TAG = {'LVLO': ('Relev',), 'CNTO': ('Invent.Change', 'Invent'), 'SNAM': ('Factions',), 'PRKR': ('Actors.Perks.Change',)}
RACE_REMOVE_TAG = {'SPLO': ('R.ChangeSpells',), 'KWDA': ('Keywords',)}
MAX_LEVELED = 255               # (LLCT is one byte: a leveled list holds at most 255 entries)


# ---------- Bash tags ----------

_DESC_TAGS = re.compile(r'\{\{\s*BASH\s*:([^}]*)\}\}', re.I)


def loot_files():
    """LOOT's masterlist and userlist for the game, where LOOT keeps them (newer LOOT: games\\<game>\\), those there.
    SKYFORGE_LOOT names a folder instead (tests)."""
    base = os.environ.get('SKYFORGE_LOOT')
    dirs = [base] if base else [os.path.join(os.environ.get('LOCALAPPDATA', ''), 'LOOT', 'games', 'Skyrim Special Edition'),
                                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'LOOT', 'Skyrim Special Edition')]
    out = []
    for d in dirs:
        for f in ('masterlist.yaml', 'userlist.yaml'):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                out.append(p)
        if any(os.path.dirname(p) == d for p in out):
            break                           # (the newer place wins: the old one is a leftover of an older LOOT)
    return out


def _unquote(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in '\'"':
        s = s[1:-1]
    return s


_REGEX_CHARS = set('[]()*+?|{}^$\\')


def read_masterlist(text):
    """[(name or compiled pattern, {tag: True for added, False for taken away})] from a LOOT masterlist/userlist's
    'plugins:' section, read line by line (only the fields Make patch needs: name and tag)."""
    out = []
    inside = False
    cur = None
    in_tags = False
    for raw in text.splitlines():
        line = raw.split(' #', 1)[0].rstrip() if not raw.lstrip().startswith('#') else ''
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if indent == 0:
            inside = s.startswith('plugins:')
            cur, in_tags = None, False
            continue
        if not inside:
            continue
        m = re.match(r'^-\s+name:\s*(.+)$', s)
        if m and indent <= 2:
            name = _unquote(m.group(1))
            pat = name
            if _REGEX_CHARS & set(name.replace('\\.', '')):
                try:
                    pat = re.compile(name + r'\Z', re.I)
                except re.error:
                    pat = name
            elif '\\.' in name:
                pat = name.replace('\\.', '.')
            cur = [pat, {}]
            out.append(cur)
            in_tags = False
            continue
        if cur is None:
            continue
        if indent <= 4 and not s.startswith('- '):
            in_tags = False
            m = re.match(r'^tag:\s*(.*)$', s)
            if m:
                rest = m.group(1).strip()
                if rest.startswith('['):
                    for t in rest.strip('[]').split(','):
                        _add_tag(cur[1], _unquote(t))
                else:
                    in_tags = True
            continue
        if in_tags and indent >= 6 and s.startswith('- '):
            item = s[2:].strip()
            m = re.match(r'^name:\s*(.+)$', item)
            _add_tag(cur[1], _unquote(m.group(1) if m else item))
    return [(p, t) for p, t in out if t]


def _add_tag(tags, t):
    t = t.strip()
    if not t or t.startswith('*') or t.startswith('&'):
        return
    if t.startswith('-'):
        tags[t[1:].strip()] = False
    else:
        tags[t] = True


def bash_tags(gd):
    """{plugin name lower: {tag}} for the loaded plugins: LOOT's lists (masterlist, then userlist), then the
    plugin's own description; and where they came from ({name lower: ['LOOT', 'description']})."""
    entries = []
    for p in loot_files():
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                entries += read_masterlist(f.read())
        except OSError:
            pass
    exact = collections.defaultdict(list)
    patterns = []
    for pat, tags in entries:
        if isinstance(pat, str):
            exact[pat.lower()].append(tags)
        else:
            patterns.append((pat, tags))
    out, src = {}, {}
    for i, p in enumerate(gd.plugins):
        name = gd.names[i]
        got = {}
        for pat, tags in patterns:
            if pat.match(name):
                got.update(tags)
        for tags in exact.get(name, ()):
            got.update(tags)
        if got:
            src.setdefault(name, []).append('LOOT')
        m = _DESC_TAGS.search(p.header.get('description') or '')
        if m:
            src.setdefault(name, []).append('description')
            for t in m.group(1).split(','):
                _add_tag(got, t)
        have = {t for t, on in got.items() if on}
        if have:
            out[name] = have
    return out, src


# ---------- reading a record's lists ----------

def _spec(rtype, tag):
    return next((s for s in schema.SHOW.get(rtype, []) if s[0] == tag), None)


def _entries(gd, i, rec, rtype, tag):
    """A field of one version as comparable entries: 'list' -> [tuple of its columns (form keys for forms)], 'fids' ->
    [(key,)], 'fid' -> [(key,)] or []. Form IDs made global, then keys (they last whatever the load order)."""
    spec = _spec(rtype, tag)
    kind = spec[2]
    tab = gd._table(i)
    key = lambda v: gd.key(tab[v >> 24] | (v & 0xFFFFFF)) if v else ''
    out = []
    for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
        if t != tag:
            continue
        if rtype == 'RACE' and t == 'NAM1':
            break
        if kind == 'list':
            row = []
            for _n, fmt, off, _l, mk in spec[3]:
                v = struct.unpack_from(fmt, b, off)[0] if off + struct.calcsize(fmt) <= len(b) else 0
                row.append(key(v) if mk == 'fid' else v)
            out.append(tuple(row))
        elif kind == 'fids':
            out += [(key(v),) for v in struct.unpack('<%dI' % (len(b) // 4), b[:len(b) // 4 * 4])]
        elif kind == 'fid':
            v = struct.unpack_from('<I', b)[0] if len(b) >= 4 else 0
            return [(key(v),)] if v else []
    return out


def _rows(rtype, tag, entries):
    """Entries as schema.apply takes them for the field."""
    spec = _spec(rtype, tag)
    if spec[2] == 'list':
        return [{name: v for (name, *_r), v in zip(spec[3], e)} for e in entries]
    if spec[2] == 'fids':
        return [e[0] for e in entries]
    return entries[0][0] if entries else ''


# ---------- merging ----------

def _base_of(gd, versions, k):
    """The version a later one was made against: the last earlier version from one of its own masters, else the
    first."""
    i = versions[k][0]
    masters = {m.lower() for m in gd.plugins[i].header['masters']}
    for j in range(k - 1, -1, -1):
        if gd.names[versions[j][0]] in masters:
            return j
    return 0


def _allowed(tags, plugin, rtype, tag, change=False):
    have = tags.get(plugin, ())
    table = CHANGE_TAG if change else (RACE_REMOVE_TAG if rtype == 'RACE' and tag in RACE_REMOVE_TAG else REMOVE_TAG)
    return any(t in have for t in table.get(tag, ()))


def merge_field(gd, versions, rtype, tag, removals='all', tags=None):
    """(merged entries, {'added': [(entry, plugin)], 'removed': [...], 'changed': [(old, new, plugin)]}) for one field
    over a record's versions [(plugin index, Record)] in load order."""
    tags = tags or {}
    kind = _spec(rtype, tag)[2]
    seen = [_entries(gd, i, rec, rtype, tag) for i, rec in versions]
    result = list(seen[0])
    log = {'added': [], 'removed': [], 'changed': [], 'kept': []}
    for k in range(1, len(versions)):
        plugin = gd.names[versions[k][0]]
        name = os.path.basename(gd.plugins[versions[k][0]].path)
        base, now = seen[_base_of(gd, versions, k)], seen[k]
        if kind == 'fid':                   # (one form: the last plugin to change it wins)
            if now != base:
                if now != result:
                    log['changed'].append((result[0] if result else None, now[0] if now else None, name))
                result = list(now)
            continue
        cb, cn = collections.Counter(base), collections.Counter(now)
        gone, new = cb - cn, cn - cb
        # (an entry whose numbers changed (same form, other level, count or rank) is a change, not one out and one in)
        pairs = []
        if kind == 'list':
            for e in list(gone.elements()):
                f = next((n for n in new.elements() if n[_form_col(rtype, tag)] == e[_form_col(rtype, tag)]), None)
                if f is not None:
                    pairs.append((e, f))
                    gone[e] -= 1
                    new[f] -= 1
            gone, new = +gone, +new
        take_rm = removals == 'all' or _allowed(tags, plugin, rtype, tag)
        take_ch = removals == 'all' or _allowed(tags, plugin, rtype, tag, change=True)
        if result == base and (take_rm or not +gone) and (take_ch or not pairs):
            # (nothing else merged in yet, and all of it taken: this version as it is, in its own order)
            log['changed'] += [(o, n, name) for o, n in pairs]
            log['removed'] += [(e, name) for e in gone.elements()]
            log['added'] += [(e, name) for e in new.elements()]
            result = list(now)
            continue
        for old, nw in pairs:
            if not take_ch:
                log['kept'].append((old, name))
                continue
            if old in result:
                result[result.index(old)] = nw
                log['changed'].append((old, nw, name))
            elif result.count(nw) < cn[nw]:
                result.append(nw)
                log['added'].append((nw, name))
        for e, n in gone.items():
            for _ in range(n):
                if e not in result:
                    continue
                if take_rm:
                    result.remove(e)
                    log['removed'].append((e, name))
                else:               # (taken out by a plugin without the tag: kept, as Wrye Bash keeps it)
                    log['kept'].append((e, name))
        for e in new:
            while result.count(e) < cn[e]:
                result.append(e)
                log['added'].append((e, name))
    if tag == 'LVLO':
        result.sort(key=lambda e: e[0])             # (the CK keeps a leveled list in level order)
    return result, log


def _form_col(rtype, tag):
    spec = _spec(rtype, tag)
    return next(n for n, m in enumerate(spec[3]) if m[4] == 'fid')


def _label(gd, key):
    try:
        g = gd.from_key(key)
    except ValueError:
        return key
    if g not in gd.forms:
        return key + ' (missing)'
    try:
        return gd.name(g) or gd.edid(g) or key
    except Exception:
        return key


def _entry_text(gd, rtype, tag, e, names):
    if e is None:
        return 'none'
    spec = _spec(rtype, tag)
    if spec[2] != 'list':
        return names(e[0])
    parts, form = [], ''
    for (n, _f, _o, _lab, mk), v in zip(spec[3], e):
        if mk == 'fid':
            form = names(v)
        elif n == 'count' and v != 1:
            parts.append('×%d' % v)
        elif n == 'level':
            parts.append('level %d' % v)
        elif n == 'rank':
            parts.append('rank %d' % v)
    return form + (' (' + ', '.join(parts) + ')' if parts else '')


def plan(gd, active=None, kinds=None, removals='all', limit=None):
    """What Make patch would change: {'records': [{key, type, edid, name, winner, fields: [{path, label, rows,
    added: [[text, [plugins]]], removed, changed}]}], 'left': [{key, type, why}], 'tags': {plugin: [tags]},
    'tag_sources': {...}, 'looked': n, 'loot': [files]}.
    active: the active file's load-order index (None: a new plugin, after everything). Nothing is changed."""
    kinds = [k for k in (kinds or KINDS) if k in KINDS]
    fields_of = {}
    for k in kinds:
        for t, tags in KINDS[k][1].items():
            fields_of.setdefault(t, [])
            fields_of[t] += [x for x in tags if x not in fields_of[t]]
    tags, tag_src = bash_tags(gd)
    names_cache = {}

    def names(key):
        if key not in names_cache:
            names_cache[key] = _label(gd, key) if key else 'none'
        return names_cache[key]
    out, left, looked = [], [], 0
    for fid, versions in gd.versions.items():
        rtype = versions[0][1].tag
        if rtype not in fields_of:
            continue
        looked += 1
        vs = versions
        if active is not None:
            later = [v for v in vs if v[0] > active]
            vs = [v for v in vs if v[0] <= active]
            if later:
                left.append({'key': gd.key(fid), 'type': rtype, 'edid': gd.edid(fid),
                             'why': '%s loads after the active file and changes it' % os.path.basename(gd.plugins[later[-1][0]].path)})
                continue
        if len(vs) < 2:
            continue
        winner = vs[-1]
        got = []
        for tag in fields_of[rtype]:
            try:
                merged, log = merge_field(gd, vs, rtype, tag, removals, tags)
                win = _entries(gd, winner[0], winner[1], rtype, tag)
            except (struct.error, ValueError, IndexError):
                left.append({'key': gd.key(fid), 'type': rtype, 'edid': gd.edid(fid), 'why': 'its %s couldn\'t be read' % tag})
                continue
            same = merged == win if tag in ('LNAM', 'DOFT', 'SOFT') else collections.Counter(merged) == collections.Counter(win)
            if same:
                continue
            if tag == 'LVLO' and len(merged) > MAX_LEVELED:
                left.append({'key': gd.key(fid), 'type': rtype, 'edid': gd.edid(fid),
                             'why': 'merged it would hold %d entries; a leveled list holds at most %d' % (len(merged), MAX_LEVELED)})
                continue
            spec = _spec(rtype, tag)

            def group(pairs):
                by = collections.OrderedDict()
                for e, p in pairs:
                    by.setdefault(_entry_text(gd, rtype, tag, e, names), []).append(p)
                return [[t, sorted(set(ps), key=ps.index)] for t, ps in by.items()]
            got.append({'path': tag, 'label': spec[1], 'rows': _rows(rtype, tag, merged),
                        'added': group(log['added']), 'removed': group(log['removed']), 'kept': group(log['kept']),
                        'changed': [[_entry_text(gd, rtype, tag, a, names), _entry_text(gd, rtype, tag, b, names), p]
                                    for a, b, p in log['changed']],
                        'count': len(merged), 'was': len(win)})
        if got:
            out.append({'key': gd.key(fid), 'type': rtype, 'edid': gd.edid(fid), 'name': names(gd.key(fid)) if rtype not in ('LVLI', 'LVLN', 'LVSP', 'FLST', 'OTFT') else '',
                        'winner': os.path.basename(gd.plugins[winner[0]].path),
                        'from': sorted({os.path.basename(gd.plugins[i].path) for i, _r in vs[1:]}, key=lambda n: gd.names.index(n.lower())),
                        'fields': got})
            if limit and len(out) >= limit:
                break
    out.sort(key=lambda r: (r['type'], r['edid'].lower()))
    return {'records': out, 'left': left, 'looked': looked, 'removals': removals, 'kinds': kinds,
            'tags': {k: sorted(v) for k, v in tags.items()}, 'tag_sources': tag_src, 'loot': loot_files()}


def changes(found, edits_records):
    """The record edits for a plan: {'%key': {path: rows}} laid over any changes already there. A field the user has
    changed themselves keeps their change (kept: [key path])."""
    out, kept = {}, []
    for r in found['records']:
        k = '%' + r['key']
        now = dict(edits_records.get(k) or {})
        for f in r['fields']:
            if f['path'] in now:
                kept.append([r['key'], f['path']])
                continue
            now[f['path']] = f['rows']
        out[k] = now
    return out, kept

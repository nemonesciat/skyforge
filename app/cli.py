"""Skyforge from the command line: the game loaded headless (no window, no browser) and worked on through the
server's own functions, for jobs too tedious to do by hand.

    python app\\cli.py [options] find "iron sword" --type WEAP
    python app\\cli.py [options] get IronSword
    python app\\cli.py --plugin MyMod.esp set IronSword DATA.damage=9 "FULL=Old Iron Sword"
    python app\\cli.py --plugin MyMod.esp --run job.py

A job is a Python file run with `sf` (a Job: find records, read and change their plain fields, make copies, new
interiors, place things, navmeshes, save). Whatever it changed is saved into --plugin when it ends without an
error (sf.save() saves sooner); --dry-run saves nothing.

Where it saves: <Skyforge home>\\output unless --out names a folder; into the game's Data folder only with --to-data
(the old plugin kept in backups\\ first, as Save does). A plugin already in Data (or in the output folder) is loaded
as the active file, so the job adds to it.

It refuses to run while a Skyforge window is open on the same home: that window holds unsaved edits and the same
recovery copy. To work with the open window, use its HTTP API (Help > Guides > Scripting and automation) or
Edit > Coding agents.

Python standard library only. Guide: web/docs/scripting.md."""
import argparse
import json
import math
import os
import re
import runpy
import shutil
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class Refused(Exception):
    """Said to the user as it is, without a traceback."""


# ---------- is a Skyforge window open on this home? ----------

def running_skyforge():
    """The address of a Skyforge server running on this home (skyforge_running.json, and it answers), else None."""
    import home
    path = os.path.join(home.HOME, 'skyforge_running.json')
    try:
        with open(path, encoding='utf-8') as f:
            url = json.load(f)['url']
    except (OSError, ValueError, KeyError, TypeError):
        return None
    try:
        with urllib.request.urlopen(url.rstrip('/') + '/api/state', timeout=2) as r:
            r.read(64)
        return url
    except OSError:
        return None             # (a file left by a Skyforge that didn't close cleanly)


# ---------- values on the command line ----------

def parse_value(text):
    """path=value's value: JSON when it reads as JSON (numbers, lists, true/false), else plain text."""
    try:
        return json.loads(text)
    except ValueError:
        return text


def parse_sets(pairs):
    out = {}
    for p in pairs:
        if '=' not in p:
            raise Refused('"%s" isn\'t path=value (for example DATA.damage=12).' % p)
        k, v = p.split('=', 1)
        out[k.strip()] = parse_value(v)
    return out


# ---------- the game, loaded the way File > Data loads it ----------

class Job:
    """What a job script is given as `sf`. Record keys look like 'Skyrim.esm:012EB7'; wherever a key is asked for,
    an editor ID ('IronSword') does too. New records made here have keys like '+R000801' until Save."""

    def __init__(self, plugin=None, load=(), only=False, out=None, to_data=False, light=False, author='Skyforge',
                 quiet=False):
        import server
        self.srv = server
        self.plugin = self._plugin_name(plugin) if plugin else None
        self.load_names = list(load)
        self.only, self.to_data, self.light, self.author, self.quiet = only, to_data, light, author, quiet
        import home
        self.out = os.path.abspath(out or os.path.join(home.HOME, 'output'))
        self.args = {}
        self.saved = []
        self._stale = False
        self._open()

    @staticmethod
    def _plugin_name(name):
        name = name.strip()
        if not name.lower().endswith(('.esp', '.esl', '.esm')):
            name += '.esp'
        if os.path.basename(name) != name or any(ch in name for ch in '<>:"/\\|?*'):
            raise Refused('"%s" isn\'t a file name the game can load.' % name)
        return name

    def say(self, *a):
        if not self.quiet:
            print(*a, file=sys.stderr, flush=True)

    def _open(self):
        import edits
        import gamedata
        import tes4
        s = self.srv
        data_dir = gamedata.find_data_dir()
        if not data_dir:
            raise Refused('Skyrim Special Edition wasn\'t found: name its Data folder with --data.')
        lo = s.current_loadout()            # (File > Data's "Load from": an MO2 profile, else Data)
        if lo:
            data_dir = lo.data_dir or data_dir
        files = s.data_files(data_dir, lo)
        by = {f['name'].lower(): f for f in files if 'error' not in f}
        want = set()
        for n in self.load_names:
            if n.lower() not in by:
                raise Refused('%s isn\'t in %s.' % (n, 'the MO2 profile' if lo else data_dir))
            want.add(n.lower())
        if self.only and not want:
            want.add('skyrim.esm')
        active, extra = None, None
        if self.plugin:
            low = self.plugin.lower()
            if low in (n.lower() for n in gamedata.official_plugins(data_dir)):
                raise Refused('%s is one of the game\'s own files.' % self.plugin)
            own = os.path.join(self.out, self.plugin)
            if low in by:
                want.add(low)
                active = self.plugin
            elif not self.to_data and os.path.isfile(own):
                # (made by an earlier run into the output folder: this run adds to it)
                p = tes4.PluginFile(own)
                masters = p.header['masters']
                p.close()
                for m in masters:
                    if m.lower() not in by:
                        raise Refused('%s needs %s, which isn\'t there.' % (own, m))
                    want.add(m.lower())
                extra, active = own, self.plugin
        stack = list(want)
        while stack:                        # (a plugin's masters come along with it)
            f = by.get(stack.pop())
            for m in (f or {}).get('masters', []):
                if m.lower() not in want:
                    want.add(m.lower())
                    stack.append(m.lower())
        chosen = [f for f in files if 'error' not in f and (f['name'].lower() in want or (f.get('official') and not self.only))]
        order = [f['path'] for f in chosen] + ([extra] if extra else [])
        t = time.time()
        self.say('Loading %d files%s...' % (len(order), ' from MO2 (%s)' % lo.title if lo and lo.kind == 'mo2' else ' with extra folders' if lo else ''))
        gd = gamedata.GameData(data_dir, order)
        gd.view = lo
        s.GD, s.ED, s.ACTIVE, s.LOADOUT = gd, edits.Edits(), active, lo
        s.NEW_NAME = None if active else self.plugin
        self.say('Loaded %d forms in %.1fs' % (len(gd.forms), time.time() - t))
        self._stale = False

    def _fresh(self):
        if self._stale:                     # (after a Save: the game again, the saved plugin the active file)
            self._open()

    @property
    def gd(self):
        """The loaded game (gamedata.GameData), for anything the methods here don't cover."""
        self._fresh()
        return self.srv.GD

    # ---------- records ----------

    def key(self, ref):
        """A record's key from its key or its editor ID (new records' too). Refused when there's no such record."""
        self._fresh()
        s = self.srv
        ref = str(ref).strip()
        if s._RECORD_KEY.match(ref):
            if ref.startswith('+R'):
                if '%' + ref not in s.ED.records:
                    raise Refused('%s isn\'t a new record here.' % ref)
                return ref
            try:
                fid = s.GD.from_key(ref)
            except ValueError:
                fid = None
            if fid is None or fid not in s.GD.forms:
                raise Refused('%s isn\'t loaded.' % ref)
            return ref
        low = ref.lower()
        for k, e in s.ED.records.items():
            if '_from' in e and (e.get('EDID') or '').lower() == low:
                return k[1:]
        for e, fid, _tag in s._types()[1]:
            if e == low:
                return s.GD.key(fid)
        raise Refused('No record has the editor ID %s.' % ref)

    def find(self, text='', type=None, limit=200):
        """Records whose editor ID (or, with a type, name) has these words: [{key, edid, name, type, plugin}].
        With a type and no words: every record of that type (limit=None for all of them)."""
        self._fresh()
        s = self.srv
        if type:
            got = s.records(type.upper(), text or '', limit=limit or 10 ** 9)['records']
            return [dict(r, type=type.upper()) for r in got]
        if not text:
            raise Refused('Give some words to look for, or a type.')
        return s.find_records(text, None, limit or 10 ** 9)

    def record(self, ref):
        """Everything the Record panel has on a record: type, editor ID, name, plugin, versions, raw fields, and
        'plain' (the fields the page edits, each {path, label, kind, value, ...})."""
        return self.srv.record(self.key(ref))

    def get(self, ref):
        """A record's plain fields as {path: value}, ready to change and hand back to set(): form IDs are keys
        (a list of keywords is a list of keys; a list row's item is its key)."""
        k = self.key(ref)
        s = self.srv
        rtype = s.ED.records['%' + k]['_type'] if k.startswith('+R') else s.GD.forms[s.GD.from_key(k)][1].tag
        if not s.schema.editable(rtype):
            raise Refused('%s records have no plain fields yet (record() shows their raw fields).' % rtype)
        return {f['path']: _settable(f.get('value'), f['kind']) for f in s.record_plain(k)}

    def set(self, ref, changes=None, **more):
        """Change plain fields: set('IronSword', {'DATA.damage': 9}) or set('IronSword', FULL='Old Sword'). One
        change; refused (nothing changed) when a value doesn't fit the field."""
        k = self.key(ref)
        ch = dict(changes or {}, **more)
        if not ch:
            return
        try:
            self.srv.record_edit({'key': k, 'set': ch})
        except (ValueError, KeyError, TypeError) as e:
            raise Refused('%s: %s' % (ref, e))

    def copy(self, ref, edid, changes=None):
        """A new record copied from ref with its own editor ID (and changes made with it); its new key."""
        s = self.srv
        frm = self.key(ref)
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,199}', edid or ''):
            raise Refused('An editor ID is letters, digits and _ only, starting with a letter.')
        if s._edid_taken(edid):
            raise Refused('%s is taken: editor IDs are one a record.' % edid)
        try:
            return s.record_new({'from': frm, 'set': dict(changes or {}, EDID=edid)})['key']
        except (ValueError, KeyError) as e:
            raise Refused(str(e))

    def revert(self, ref):
        """Take back this run's changes to a record."""
        self.srv.record_revert({'key': self.key(ref)})

    # ---------- places and things in them ----------

    def places(self, text, limit=50):
        """Interiors and named exterior cells by words: [{key, edid, name, kind, ...}]."""
        self._fresh()
        import mcpserver
        return mcpserver.Agent(self.srv, 'cli').x_find_places(text, limit)['places']

    def cell(self, ref):
        """A cell's key from its key, a new interior's '+C…' key, or its editor ID ('WhiterunBreezehome')."""
        self._fresh()
        s = self.srv
        ref = str(ref).strip()
        if ref.startswith('+C'):
            if ref.split('|')[0] not in s.ED.places:
                raise Refused('%s isn\'t a new place here.' % ref)
            return ref
        if ':' in ref:
            return ref
        low = ref.lower()
        for k, pl in s.ED.places.items():
            if (pl.get('edid') or '').lower() == low:
                return k
        for c in list(s.GD.interiors) + list(s.GD.ext_cells):
            if s.GD.edid(c).lower() == low:
                return s.GD.key(c)
        raise Refused('No cell has the editor ID %s.' % ref)

    def things(self, cell, type=None):
        """What's placed in a cell: [{ref, base, edid, type, name, x, y, z, rx, ry, rz, scale}] (turns in degrees)."""
        import mcpserver
        return mcpserver.Agent(self.srv, 'cli').x_look_around(self.cell(cell), type=type, limit=100000)['things']

    def new_interior(self, name, edid=None, style='house'):
        """A new empty interior looking like a style (house, inn, ... as New place offers, or a cell's key to look
        like): its key, '+C…'."""
        self._fresh()
        body = {'name': name, 'edid': edid}
        if style and ':' in style:
            body['like'] = style
        elif style:
            body['style'] = style
        return self.srv.new_place(body)['key']

    def place(self, cell, base, x=0.0, y=0.0, z=0.0, rz=0.0, scale=1.0, rx=0.0, ry=0.0):
        """Place one thing (a record's key or editor ID) at x, y, z, turned rz degrees: its new reference's key."""
        return self.place_many(cell, [dict(base=base, x=x, y=y, z=z, rx=rx, ry=ry, rz=rz, scale=scale)])[0]

    def place_many(self, cell, items):
        """Place several at once: items are {base, x, y, z, rz?, rx?, ry?, scale?}. Their new keys."""
        c = self.cell(cell)
        out = []
        for it in items:
            out.append({'base': self.key(it['base']),
                        'p': [float(it.get('x', 0)), float(it.get('y', 0)), float(it.get('z', 0)),
                              math.radians(float(it.get('rx') or 0)), math.radians(float(it.get('ry') or 0)),
                              math.radians(float(it.get('rz') or 0))],
                        's': float(it.get('scale') or 1)})
        try:
            return self.srv.place({'label': 'Place', 'cell': c, 'items': out})['keys']
        except (ValueError, KeyError) as e:
            raise Refused(str(e))

    def move(self, ref, x=None, y=None, z=None, rz=None, scale=None):
        """Move, turn (degrees) or rescale a placed thing; what isn't given stays."""
        import mcpserver
        m = {'ref': ref, 'x': x, 'y': y, 'z': z, 'rz': rz, 'scale': scale}
        mcpserver.Agent(self.srv, 'cli').x_move_objects([m])

    def remove(self, *refs):
        """Take placed things away (the game's own are disabled and sunk at Save, as the Render Window's Delete)."""
        self.srv.edit({'label': 'Delete', 'changes': [{'key': k, 'removed': True} for k in refs]})

    def navmesh(self, cell, around=False):
        """Generate a navmesh for an interior (outside: around=True for the 3 x 3 cells round it). Refused where
        the game already has its own navmesh. Returns its numbers (triangles, doors, seconds)."""
        try:
            r = self.srv.navmesh_generate({'cell': self.cell(cell), 'around': bool(around)})
        except ValueError as e:
            raise Refused(str(e))
        if r.get('preview'):
            raise Refused(r.get('why') or 'That cell has the game\'s own navmesh: replacing it can\'t be done yet.')
        return r['stats']

    # ---------- what's changed, and Save ----------

    def changes(self):
        """Every unsaved change, as the Changes panel groups them."""
        return self.srv.changes_list()['groups']

    def undo(self):
        """Take back the last change; what it was, or None."""
        return self.srv.undo_redo('undo')['did']

    def unsaved(self):
        return bool(self.srv.ED)

    def save(self):
        """Write the changes into the plugin (in the output folder, or Data with --to-data). Returns what Save
        returns: {path, masters, new, changed, warnings, ...}. Nothing changed: nothing written, None."""
        import espwrite
        s = self.srv
        if not s.ED:
            return None
        if not self.plugin:
            raise Refused('Name the plugin to save into: --plugin MyMod.esp')
        name, low = self.plugin, self.plugin.lower()
        n = s.ED.summary()
        new_mod = None
        if self.to_data:
            folder, new_mod = s._save_dir(name)
        else:
            folder = self.out
        os.makedirs(folder, exist_ok=True)
        dest = os.path.join(folder, name)
        src = s.GD.plugins[s.GD.names.index(low)].path if low in s.GD.names else None
        copied = False
        if src and os.path.normcase(os.path.abspath(src)) != os.path.normcase(os.path.abspath(dest)):
            shutil.copy2(src, dest)         # (the loaded plugin, copied to where this run writes, then added to)
            copied = True
        try:
            w = espwrite.Writer(s.GD, s.ED, name, folder, light=self.light or low.endswith('.esl') or None,
                                author=self.author)
            w.build()
            if low in s.GD.names:           # (Windows won't replace a file that's open)
                s.GD.plugins[s.GD.names.index(low)].close()
            if new_mod:
                import mo2
                mo2.new_mod_folder(s.LOADOUT, name)
            got = w.finish()
        except espwrite.CantSave as e:
            raise Refused('Not saved: %s' % e)
        if new_mod:
            import mo2
            got['mo2'] = {'mod': os.path.basename(new_mod), 'lists_backup': mo2.list_mod(s.LOADOUT, new_mod, name)}
        if copied and got.get('backup'):    # (the copy just made needs no backup of its own)
            try:
                os.remove(got['backup'])
            except OSError:
                pass
            got['backup'] = None
        self.saved.append(got['path'])
        self.say('Saved %s (%d changed, %d new)' % (got['path'], n['changed'], n['new']))
        for wn in got.get('warnings') or []:
            self.say('  note: %s' % wn)
        import edits
        s.ED = edits.Edits()
        self._stale = True
        return got


def _settable(v, kind):
    """A plain field's value as set() takes it back: [key, name] pairs become their key."""
    if kind == 'fids' and isinstance(v, list):
        return [x[0] if isinstance(x, (list, tuple)) and x else x for x in v]
    if isinstance(v, list):
        return [_settable_row(x) for x in v]
    return v


def _settable_row(x):
    if isinstance(x, dict):
        return {k: (y[0] if isinstance(y, (list, tuple)) and len(y) == 2 and isinstance(y[0], str)
                    and isinstance(y[1], str) and (y[0] == '' or ':' in y[0] or y[0].startswith('+R')) else y)
                for k, y in x.items()}
    return x


# ---------- the command line ----------

def _print(obj, as_json):
    if as_json:
        print(json.dumps(obj, indent=1, ensure_ascii=False, default=str))
    elif isinstance(obj, list):
        for r in obj:
            if isinstance(r, dict):
                print('  '.join(str(r.get(k, '')) for k in ('key', 'ref', 'type', 'edid', 'name', 'plugin', 'kind') if r.get(k) not in (None, '')))
            else:
                print(r)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            print('%-24s %s' % (k, json.dumps(v, ensure_ascii=False, default=str) if not isinstance(v, str) else v))
    elif obj is not None:
        print(obj)


def add_common(p, later=False):
    """The options, which may come before the command or after it (after it, they only count when given)."""
    kw = {'default': argparse.SUPPRESS} if later else {}
    p.add_argument('--plugin', help='the plugin changes are saved into (MyMod.esp); loaded too when it exists', **kw)
    p.add_argument('--out', help='the folder it is saved into (default: <Skyforge home>\\output)', **kw)
    p.add_argument('--to-data', action='store_true', help='save into the game\'s Data folder instead (old copy backed up)', **kw)
    p.add_argument('--load', action='append', metavar='PLUGIN',
                   help='another plugin to load (and its masters); may be given more than once or as A.esp,B.esp', **kw)
    p.add_argument('--only', action='store_true', help='load only --load\'s plugins and their masters, not all the game\'s own', **kw)
    p.add_argument('--data', help='the game\'s Data folder, when Skyforge doesn\'t find it by itself', **kw)
    p.add_argument('--light', action='store_true', help='a new plugin is saved light (ESL-flagged)', **kw)
    p.add_argument('--author', help='author written in a new plugin\'s header (default Skyforge)', **kw)
    p.add_argument('--dry-run', action='store_true', help='change nothing on disk: nothing is saved', **kw)
    p.add_argument('--json', action='store_true', help='print results as JSON', **kw)
    p.add_argument('--quiet', action='store_true', help='no progress lines on stderr', **kw)
    p.add_argument('--run', metavar='JOB.py', help='run a job script, given `sf` (see Help > Guides > Scripting and automation)', **kw)
    p.add_argument('--arg', action='append', metavar='NAME=VALUE', help='a value for the job: sf.args[NAME]', **kw)


def build_parser():
    p = argparse.ArgumentParser(
        prog='cli.py', description='Skyforge without its window: find and change records, place things, save a '
                                   'plugin. Guide: Help > Guides > Scripting and automation.')
    add_common(p)
    sub = p.add_subparsers(dest='cmd', metavar='command')
    c = sub.add_parser('find', help='records by words: find "iron sword" [--type WEAP]')
    add_common(c, True)
    c.add_argument('text', nargs='?', default='')
    c.add_argument('--type')
    c.add_argument('--limit', type=int, default=200)
    c = sub.add_parser('get', help='a record\'s plain fields: get IronSword')
    add_common(c, True)
    c.add_argument('ref')
    c.add_argument('--raw', action='store_true', help='everything the Record panel has, raw fields too')
    c = sub.add_parser('set', help='change fields and save: set IronSword DATA.damage=9 "FULL=Old Sword"')
    add_common(c, True)
    c.add_argument('ref')
    c.add_argument('pairs', nargs='+', metavar='PATH=VALUE')
    c = sub.add_parser('copy', help='a new record from another and save: copy IronSword MyIronSword "FULL=Mine"')
    add_common(c, True)
    c.add_argument('ref')
    c.add_argument('edid')
    c.add_argument('pairs', nargs='*', metavar='PATH=VALUE')
    c = sub.add_parser('places', help='cells by words: places breezehome')
    add_common(c, True)
    c.add_argument('text')
    c = sub.add_parser('things', help='what\'s placed in a cell: things WhiterunBreezehome [--type CONT]')
    add_common(c, True)
    c.add_argument('cell')
    c.add_argument('--type')
    c = sub.add_parser('place', help='place a thing and save: place WhiterunBreezehome Barrel01 100,0,0 [--turn 90]')
    add_common(c, True)
    c.add_argument('cell')
    c.add_argument('base')
    c.add_argument('at', metavar='X,Y,Z')
    c.add_argument('--turn', type=float, default=0.0, help='degrees round the up axis')
    c.add_argument('--scale', type=float, default=1.0)
    c = sub.add_parser('navmesh', help='generate an interior\'s navmesh and save: navmesh MyHouse')
    add_common(c, True)
    c.add_argument('cell')
    return p


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass
    p = build_parser()
    a = p.parse_args(argv)
    a.load, a.arg, a.author = a.load or [], a.arg or [], a.author or 'Skyforge'
    if not a.cmd and not a.run:
        p.print_help()
        return 2
    if a.data:
        os.environ['SKYFORGE_DATA'] = os.path.abspath(a.data)
    try:
        url = running_skyforge()
        if url:
            raise Refused('Skyforge is open on this home (%s): close it first, or drive it through its HTTP API '
                          '(Help > Guides > Scripting and automation).' % url)
        load = [n.strip() for x in a.load for n in x.split(',') if n.strip()]
        changing = a.run or a.cmd in ('set', 'copy', 'place', 'navmesh')
        if changing and not a.plugin and not a.dry_run:
            raise Refused('Name the plugin to save into: --plugin MyMod.esp (or --dry-run to save nothing).')
        if a.to_data and a.dry_run:
            raise Refused('--to-data and --dry-run together make no sense.')
        sf = Job(a.plugin, load, a.only, a.out, a.to_data, a.light, a.author, a.quiet)
        sf.args = dict(x.split('=', 1) if '=' in x else (x, '') for x in a.arg)
        result = None
        if a.run:
            job = os.path.abspath(a.run)
            if not os.path.isfile(job):
                raise Refused('There\'s no job file at %s.' % job)
            real_save = sf.save
            if a.dry_run:
                sf.save = lambda: sf.say('(dry run: not saved)')
            runpy.run_path(job, init_globals={'sf': sf}, run_name='__main__')
            sf.save = real_save
        elif a.cmd == 'find':
            result = sf.find(a.text, a.type, a.limit)
        elif a.cmd == 'get':
            result = sf.record(a.ref) if a.raw else sf.get(a.ref)
        elif a.cmd == 'set':
            sf.set(a.ref, parse_sets(a.pairs))
            result = sf.get(a.ref)
        elif a.cmd == 'copy':
            k = sf.copy(a.ref, a.edid, parse_sets(a.pairs))
            result = {'key': k}
        elif a.cmd == 'places':
            result = sf.places(a.text)
        elif a.cmd == 'things':
            result = sf.things(a.cell, a.type)
        elif a.cmd == 'place':
            try:
                x, y, z = [float(v) for v in a.at.split(',')]
            except ValueError:
                raise Refused('Where is X,Y,Z, for example 100,0,0.')
            result = {'ref': sf.place(a.cell, a.base, x, y, z, rz=a.turn, scale=a.scale)}
        elif a.cmd == 'navmesh':
            result = sf.navmesh(a.cell)
        if changing and not a.dry_run and sf.unsaved():
            got = sf.save()
            if result is None:
                result = {'saved': got['path']}
            elif isinstance(result, dict):
                result = dict(result, saved=got['path'])
        elif changing and a.dry_run and sf.unsaved():
            sf.say('Dry run: %d change(s) not saved.' % sum(len(g['rows']) for g in sf.changes()))
        if result is None and sf.saved:     # (a job that called sf.save() itself)
            result = {'saved': sf.saved[-1]}
        if result is not None:
            _print(result, a.json)
        return 0
    except Refused as e:
        print('Skyforge: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

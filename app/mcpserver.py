"""Skyforge as an MCP server: coding agents (Claude Code, Codex, Cursor... any that speaks the Model Context Protocol)
work in the plugin the user has open, with Skyforge's own functions. After Morrowind Workshop's (its mcpserver.py).

Streamable HTTP at /mcp on Skyforge's own port (127.0.0.1 only): JSON-RPC 2.0, answered as JSON (no event stream).
Off until Edit > Coding agents turns it on; every request carries the key shown there (?key=... in the address, or
Authorization: Bearer ...), and a request from a web page (an Origin that isn't Skyforge's own) is refused.
mcp_stdio.py is the same for agents that only start a command.

Every change goes through the same functions as the page's buttons: the same checks, one Undo each, marked with the
agent's name in the Changes and Undo lists. Agents never Save, never start the game and never touch the screen: the
user's window follows what they do (activity(), polled by web/agents.js) and the user saves."""
import json
import math
import re
import secrets
import threading
import time
import uuid

import home

PROTOCOLS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
SERVER_NAME = 'skyforge'
MARK = '\U0001F916 '          # (an agent's step in the Undo list: "🤖 claude-code: Place 3")
STATE = {'sessions': {}, 'clients': {}, 'lock': threading.Lock(), 'acts': [], 'act_n': 0, 'busy': None}

INSTRUCTIONS = """Skyforge is an editor for Skyrim Special Edition plugins, made to work like the Creation Kit. These \
tools act on the plugin the user has open in Skyforge (skyforge_status says which). Every change you make joins the \
user's unsaved edits as one step they can undo, marked with your name; nothing is written to the game until the user \
saves (you never save, start the game, or control the screen, mouse or keyboard: these tools are the only way in). \
The user watches in Skyforge's window: it opens the place you work in and selects what you place or move.

The user follows you in Skyforge's Agent activity panel, which lists every call you make: before each part of the \
work, tell_user in a sentence what you're about to do, and tell them when something didn't work.

Start with skyforge_status. Places: find_places, then open_place before look_around, move_objects or delete_objects; \
place_objects always names its place (interiors and the outside world have their own coordinates). Positions are game units (a person is about 128 tall); X east, Y north, Z up; an exterior cell is \
4096 square; interiors have their own coordinates. Rotations are in degrees (rz turns clockwise seen from above). \
Records: search_records and get_record to find and read (record keys look like 'Skyrim.esm:01A26F'); new_record \
copies an existing one under a new editor ID (prefix it with something short of the plugin's own); edit_record \
changes fields by the paths get_record shows. A new record's key starts with '+R' until the user saves.

Doors: link_doors makes two placed doors lead to each other. A house or dungeon of your own gets its outside with \
build_outside: the game's own building for it, put where you choose, ground levelled, door linked (door_outside only \
puts a lone door against a wall that's already there). new_interior makes an EMPTY interior (no walls): for a \
house use build_house, for a cave or tomb build_dungeon, then furnish_room (dress_thing dresses one table or shelf). \
generate_navmesh makes a navmesh for a place of the plugin's own (outside: the 3 x 3 cells round a cell).

Papyrus: list_scripts / read_script read sources; write_script saves one and compiles it with the Creation Kit's \
compiler (refused with its errors: fix and write again). get_attached_scripts / set_attached_scripts read and set the \
scripts on a record or a placed thing (vmad shape as get_attached_scripts returns it).

Making a whole mod: quests without scripts with quest_flow / set_quest_flow (steps: talk, give, pick up, kill, read, \
use; journal, objectives, dialogue trees with choices); a character's own lines with add_dialogue and person_dialogue; \
voices with voice_line (Windows' voice, or a .wav you made); models with import_model (a .nif of your own, or a game \
mesh with your own .png pictures: retexture_map) and import_texture / import_sound; places with build_house, \
build_dungeon, new_interior and furnish_room; placed things' properties (owner, lock, enable parent, flags) with \
thing_properties / set_thing_properties. Everything else Skyforge's window can do is a route: skyforge_api_routes lists \
them with what they take (query by words: ground, land, water flow, companion, merchant, package, scene, changes over \
time, perk, cell, world...), skyforge_api calls one. Before you finish, check_plugin, then ask_user_to_save.

Finish with a short summary of what you changed. The user can undo any step; undo_last_change takes back your own \
last one."""


# ------------------------------------------------------------------ settings
def _settings():
    try:
        with open(home.SETTINGS, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write_settings(s):
    home.write_json(home.SETTINGS, s)


def settings():
    s = _settings()
    mode = s.get('mcp_mode') if s.get('mcp_mode') in MODES else 'all'
    return {'on': bool(s.get('mcp_on')), 'key': s.get('mcp_key') or '', 'mode': mode,
            'notes': str(s.get('mcp_notes') or '')[:NOTES_MOST]}


# (Edit > Coding agents > Rules…, the owner's yes, 10 Dec 2026: notes every agent is given, and what agents may do)
MODES = {'look': 'Look only: read, search and look; change nothing.',
         'build': 'Build: add and change; nothing that was there before is deleted, and no raw route that removes.',
         'all': 'Everything the tools allow.'}
NOTES_MOST = 2000


def set_rules(mode=None, notes=None):
    s = _settings()
    if mode is not None:
        if mode not in MODES:
            raise ValueError('mode is look, build or all.')
        s['mcp_mode'] = mode
    if notes is not None:
        s['mcp_notes'] = str(notes).strip()[:NOTES_MOST]
    _write_settings(s)


def rules_text():
    """What the user set, said to the agent with the instructions and in skyforge_status."""
    st = settings()
    out = ''
    if st['mode'] != 'all':
        out += '\n\nThe user allows: ' + MODES[st['mode']]
    if st['notes']:
        out += '\n\nThe user\'s notes for agents (follow them):\n' + st['notes']
    return out


def refused(tool, args):
    """A sentence when the user's rules don't let this call run, else None."""
    mode = settings()['mode']
    if mode == 'all' or tool in READ_TOOLS or tool in ('tell_user', 'ask_user_to_save', 'show_user'):
        return None
    why = ' (Edit > Coding agents > Rules…): tell_user what you would have done, or ask the user to change it.'
    if mode == 'look':
        return 'The user lets agents only look' + why
    if tool == 'delete_objects':
        old = [r for r in (args.get('refs') or []) if not str(r).startswith('+')]
        if old:
            return ('The user lets agents build but not delete what was there before (%s)%s'
                    % (', '.join(map(str, old[:4])), why))
    if tool == 'skyforge_api' and str(args.get('method') or 'GET').upper() != 'GET' and \
            re.search(r'delete|drop|remove|clean|obliterate', str(args.get('route') or ''), re.I):
        return 'The user lets agents build but not remove through a route' + why
    return None


def turn(on):
    """Agents allowed or not; a key is made the first time."""
    s = _settings()
    s['mcp_on'] = bool(on)
    if on and not s.get('mcp_key'):
        s['mcp_key'] = secrets.token_urlsafe(18)
    _write_settings(s)


def new_key():
    s = _settings()
    s['mcp_key'] = secrets.token_urlsafe(18)
    _write_settings(s)


def status(port):
    st = settings()
    now = time.time()
    with STATE['lock']:
        clients = [{'name': n, 'last': round(now - c['last']), 'calls': c['calls'], 'last_tool': c.get('tool'),
                    'last_title': _title(c['tool']) if c.get('tool') else None,
                    'tools': c.get('tools'), 'bridge': bool(c.get('bridge'))}
                   for n, c in sorted(STATE['clients'].items(), key=lambda kv: -kv[1]['last'])]
    import agentlinks
    return {'on': st['on'], 'address': address(port), 'clients': clients[:6], 'claude': claude_code(address(port)),
            'opencode': opencode(), 'agents': agentlinks.found(), 'snippets': agentlinks.snippets(address(port)),
            'mode': st['mode'], 'notes': st['notes'],
            'stdio': stdio_line(), 'tools': len(TOOLS)}


def address(port):
    st = settings()
    return 'http://127.0.0.1:%d/mcp?key=%s' % (port, st['key']) if st['on'] and st['key'] else ''


def stdio_line():
    """The command an agent that starts a program runs (installed: Skyforge's own Python): the same as Claude Code's
    entry, so python.exe even when Skyforge itself runs under pythonw.exe (which has no output to answer through)."""
    e = stdio_entry()
    return ' '.join('"%s"' % p for p in [e['command']] + e['args'])


# ------------------------------------------------------------------ the tools
def _schema(props, required=(), **kw):
    return dict({'type': 'object', 'properties': props, 'required': list(required), 'additionalProperties': False}, **kw)


S = {'type': 'string'}
N = {'type': 'number'}
I = {'type': 'integer'}
B = {'type': 'boolean'}
READ = {'readOnlyHint': True, 'openWorldHint': False}
WRITE = {'readOnlyHint': False, 'destructiveHint': False, 'openWorldHint': False}
DESTROY = {'readOnlyHint': False, 'destructiveHint': True, 'openWorldHint': False}
PLACE = {'type': 'string', 'description': 'A place\'s key (find_places), e.g. \'Skyrim.esm:0165A8\'; a place of the '
                                          'plugin\'s own starts with \'+C\'. Default: the place opened with open_place.'}
SPOT = {'type': 'object', 'properties': {'x': N, 'y': N, 'z': N, 'rx': N, 'ry': N, 'rz': N, 'scale': N},
        'additionalProperties': False}


def _tool(name, title, ann, desc, props=None, req=()):
    return {'name': name, 'title': title, 'description': desc, 'inputSchema': _schema(props or {}, req),
            'annotations': dict(ann, title=title)}


TOOLS = [
    _tool('skyforge_status', 'Skyforge status', READ, 'The plugin open in Skyforge (its name, or the new one not yet '
          'saved), the files loaded, the unsaved edits, and the place you have open. Start here.'),
    _tool('find_places', 'Find places', READ, 'Find interiors and named exterior cells by words in their name or editor '
          'ID (e.g. "Breezehome", "Riverwood"). Returns each place\'s key for open_place.',
          {'query': S, 'limit': dict(I, description='At most this many (default 25).')}, ['query']),
    _tool('open_place', 'Open a place', READ, 'Work in this place from now on: returns what it is and how many things '
          'stand in it. The user\'s window goes there too.', {'place': PLACE}, ['place']),
    _tool('look_around', 'Look around', READ, 'The things placed in the open place (or near a point in it): key, base '
          'record, type, name, position (x, y, z), rotation in degrees, scale; doors say where they lead. A crowded place '
          '(a town) with no filter answers with counts by type and its doors only: then ask for a type, or x, y and radius.',
          {'place': PLACE, 'x': N, 'y': N, 'radius': dict(N, description='Only things this close to x, y (default: all).'),
           'type': dict(S, description='Only bases of this record type (STAT, DOOR, NPC_, CONT, LIGH, FURN...).'),
           'limit': dict(I, description='At most this many (default 60).'),
           'removed': dict(B, description='Also list things taken away (state "removed"); default left out.')}),
    _tool('search_records', 'Search records', READ, 'Find records by words in their editor ID or name, optionally of one '
          'type (WEAP, ARMO, STAT, DOOR, NPC_, QUST, MISC, LVLI, COBJ...). Returns keys for get_record and place_objects, '
          'each with what it is for ("use"). Beds, chairs and benches people can use are FURN; STAT ones are only '
          'scenery. Chests that hold things are CONT.',
          {'query': S, 'type': S, 'limit': dict(I, description='At most this many (default 40).')}, ['query']),
    _tool('get_record', 'Read a record', READ, 'A record\'s fields as Skyforge shows them: each with its path (for '
          'edit_record), kind and value, for the types Skyforge edits in plain fields; otherwise what it is.',
          {'key': S}, ['key']),
    _tool('new_record', 'New record', WRITE, 'A copy of an existing record (key) under a new editor ID, with fields '
          'changed at once (set: {path: value}, the paths get_record shows). Returns its key (\'+R...\').',
          {'from': S, 'edid': S, 'set': {'type': 'object'}}, ['from', 'edid']),
    _tool('edit_record', 'Edit a record', WRITE, 'Change fields of a record ({path: value}, the paths and value shapes '
          'get_record shows; a form field takes a record key, [key, name] as get_record shows it works too; lists are given '
          'whole). A record of the load order is overridden in the user\'s plugin. Answers with the changed fields only.',
          {'key': S, 'set': {'type': 'object'},
           'full': dict(B, description='Answer with the whole record (big); otherwise only the fields changed.')},
          ['key', 'set']),
    _tool('place_objects', 'Place objects', WRITE, 'Place things in a place: base record keys with a position '
          '(z is required: look_around shows floor heights), rotation in degrees and scale. place is required: the '
          'interior or outdoor cell to put them in (interiors and the outside world have separate coordinates, so a '
          'spot in a house put outside lands somewhere in the world). Returns their keys and the place they went in.',
          {'place': PLACE, 'items': {'type': 'array', 'items': {'type': 'object', 'properties': {
              'base': S, 'x': N, 'y': N, 'z': N, 'rx': N, 'ry': N, 'rz': N, 'scale': N},
              'required': ['base', 'x', 'y', 'z'], 'additionalProperties': False}}}, ['place', 'items']),
    _tool('move_objects', 'Move objects', WRITE, 'Move, turn or rescale placed things ([{ref, x, y, z, rx, ry, rz, '
          'scale}], each value optional: what is left out stays).',
          {'moves': {'type': 'array', 'items': {'type': 'object', 'properties': dict(SPOT['properties'], ref=S),
                                                'required': ['ref'], 'additionalProperties': False}}}, ['moves']),
    _tool('delete_objects', 'Delete objects', DESTROY, 'Take placed things away (a thing of the game\'s own is '
          'disabled and sunk, as the Creation Kit does).', {'refs': {'type': 'array', 'items': S}}, ['refs']),
    _tool('new_interior', 'New interior', WRITE, 'An EMPTY interior of the plugin\'s own: no walls, floor or ceiling, '
          'only its light and sound like a kind of place (style: house, inn, cave, nordic, dwemer, fort... or a place\'s '
          'key to copy). For a house with walls, floors and a front door use build_house; for a cave or tomb, '
          'build_dungeon; to fill a room the way the game furnishes its rooms, furnish_room. Returns its key.',
          {'name': S, 'edid': S, 'style': S}, ['name']),
    _tool('link_doors', 'Link doors', WRITE, 'Two placed doors lead to each other (anywhere: inside or out); you arrive a '
          'step in front of each.', {'a': S, 'b': S}, ['a', 'b']),
    _tool('generate_navmesh', 'Generate navmesh', WRITE, 'Make the navmesh (where people can walk) for a place of the '
          'plugin\'s own or a cell without one; outside, around = true does the 3 x 3 cells round it, joined at their '
          'edges. Cells that already have the game\'s navmesh are left to the user (Skyforge asks before replacing it).',
          {'place': PLACE, 'around': B}),
    _tool('list_scripts', 'List scripts', READ, 'Papyrus scripts by name (the game\'s sources once unpacked, the '
          'plugin\'s own, SKSE\'s).', {'query': S}),
    _tool('read_script', 'Read a script', READ, 'A Papyrus script\'s source.', {'name': S}, ['name']),
    _tool('write_script', 'Write a script', WRITE, 'Save a Papyrus script\'s source (Data\\Source\\Scripts) and compile '
          'it with the Creation Kit\'s compiler; its errors are returned (file(line,col): text) and nothing is compiled '
          'over the old .pex until it compiles.', {'name': S, 'text': S}, ['name', 'text']),
    _tool('get_attached_scripts', 'Scripts on a thing', READ, 'The scripts on a record or a placed thing, with their '
          'properties (the shape set_attached_scripts takes), and whether they can be changed here.', {'key': S}, ['key']),
    _tool('set_attached_scripts', 'Set scripts on a thing', WRITE, 'Set the scripts and their properties on a record or '
          'a placed thing (vmad: the whole shape get_attached_scripts returns, changed).',
          {'key': S, 'vmad': {'type': 'object'}}, ['key', 'vmad']),
    _tool('list_changes', 'Unsaved changes', READ, 'Everything changed since the last Save, by kind.'),
    _tool('undo_last_change', 'Undo your last change', DESTROY, 'Take back your own last change (not the user\'s).'),
    _tool('show_user', 'Show the user', READ, 'Point the user\'s window at a place and things in it.',
          {'place': PLACE, 'refs': {'type': 'array', 'items': S}}),
]
import agenttools                                       # noqa: E402  (the tools for making a whole mod)
TOOLS += [_tool(n, t, a, d, p, r) for n, t, a, d, p, r in agenttools.TOOLS]
TOOL_NAMES = {t['name'] for t in TOOLS}
READ_TOOLS = {t['name'] for t in TOOLS if (t.get('annotations') or {}).get('readOnlyHint')}


def _deg(v):
    return round(math.radians(float(v or 0)), 6)


class Agent:
    def __init__(self, srv, name):
        self.srv, self.name, self.cell, self.shown = srv, name, None, []

    def call(self, tool, args):
        if tool in agenttools.FUNCS:
            return agenttools.FUNCS[tool](self, **args)
        return getattr(self, 'x_' + tool)(**args)

    def _place(self, place):
        place = place or self.cell
        if not place:
            raise ValueError('Open a place first (find_places, then open_place).')
        return place

    def x_skyforge_status(self):
        s = self.srv
        st = s.state()
        return {'plugin': st.get('active') or st.get('new_name') or None, 'new_plugin': bool(st.get('new_name')),
                'loaded': (st.get('loaded') or [])[:60], 'unsaved': s.ED.summary(),
                'open_place': self.cell, 'skyforge': st.get('version'),
                'user_allows': MODES[settings()['mode']], 'user_notes': settings()['notes'] or None,
                # (long jobs running (distant land…): don't restart or quit Skyforge while one runs, it stops it
                # (Black Marsh, 11 Dec 2026: a restart stopped Generate LOD before it wrote the far buildings))
                'jobs_running': __import__('jobs').running()}

    def x_find_places(self, query, limit=25):
        s, q = self.srv, query.lower()
        out = []
        mine = (s.ACTIVE or '').lower() + ':'
        for c in s.cells():
            if q in (c['edid'] + ' ' + c['name']).lower():
                # (yours: made since Save, or saved in the active plugin: its key names that plugin)
                out.append({'key': c['id'], 'edid': c['edid'], 'name': c['name'], 'kind': 'interior',
                            'yours': bool(c.get('own')) or (mine != ':' and c['id'].lower().startswith(mine))})
        gd = s.GD
        for c, w in gd.ext_cells.items():
            e, n = gd.edid(c), gd.name(c)
            if (e or n) and q in (e + ' ' + n).lower():
                xy = gd.cell_grid(c)
                out.append({'key': gd.key(c), 'edid': e, 'name': n, 'kind': 'exterior', 'world': gd.edid(w),
                            'grid': list(xy) if xy else None})
        out.sort(key=lambda r: (not r['name'].lower().startswith(q) and not r['edid'].lower().startswith(q), len(r['edid'])))
        return {'found': len(out), 'places': out[:max(1, min(200, int(limit)))]}

    def x_open_place(self, place):
        s = self.srv
        info = s.cell(place)
        self.cell = place
        _show(self, place, [])
        things = info['things']
        kinds = {}
        for t in things:
            kinds[t['type']] = kinds.get(t['type'], 0) + 1
        out = {'key': place, 'name': info.get('name'), 'edid': info.get('edid'), 'things': len(things), 'by_type': kinds}
        # (outside: the world coordinates this cell covers. A local model read Riverwood's ground as if the cell ran
        # 0..4096 and got another cell's ground back: the agent bench, 9 Dec 2026)
        try:
            gd = s.GD
            fid = gd.from_key(place)
            xy = gd.cell_grid(fid) if fid in gd.ext_cells else None
        except Exception:
            xy = None
        if xy:
            zs = sorted(t['p'][2] for t in things if t.get('p'))
            out['outside'] = {'grid': list(xy), 'world': gd.edid(gd.ext_cells[fid]),
                              'x_from_to': [xy[0] * 4096, xy[0] * 4096 + 4096], 'y_from_to': [xy[1] * 4096, xy[1] * 4096 + 4096],
                              'things_z_middle': round(zs[len(zs) // 2]) if zs else None,
                              'note': 'Positions in this cell are world coordinates inside x_from_to and y_from_to (not 0..4096). '
                                      'ground_at gives the ground height at a point.'}
        return out

    LOOK_SUMMARY = 80           # (more things than this and no filter: counts and doors, not every row)

    def x_look_around(self, place=None, x=None, y=None, radius=None, type=None, limit=60, removed=False):
        # (a local model's whole working memory went on two look_arounds of Riverwood, 5 Dec 2026: answers are bounded)
        place = self._place(place)
        out = []
        for t in self.srv.cell(place)['things']:
            if type and t['type'] != type:
                continue
            if t.get('state') == 'removed' and not removed:     # (taken away: drawn where it stood, but it's gone)
                continue
            if radius is not None and x is not None and y is not None and math.hypot(t['p'][0] - x, t['p'][1] - y) > radius:
                continue
            p = t['p']
            row = {'ref': t['key'], 'base': t.get('bkey'), 'edid': t.get('base'), 'type': t['type'], 'name': t.get('name') or '',
                   'x': round(p[0], 1), 'y': round(p[1], 1), 'z': round(p[2], 1),
                   'rx': round(math.degrees(p[3]), 1), 'ry': round(math.degrees(p[4]), 1), 'rz': round(math.degrees(p[5]), 1),
                   'scale': t.get('s', 1)}
            if t.get('door'):
                row['leads'] = True
            if t.get('state'):
                row['state'] = t['state']
            out.append(row)
        if not type and radius is None and len(out) > self.LOOK_SUMMARY:
            kinds = {}
            for r in out:
                kinds[r['type']] = kinds.get(r['type'], 0) + 1
            doors = [{k: r[k] for k in ('ref', 'edid', 'name', 'x', 'y', 'z', 'rz')} for r in out if r.get('leads')]
            return {'place': place, 'count': len(out), 'by_type': dict(sorted(kinds.items(), key=lambda kv: -kv[1])),
                    'doors_that_lead_somewhere': doors[:40],
                    'note': 'A crowded place: only counts and doors are listed. Ask again with type (e.g. FURN, CONT, DOOR) '
                            'or with x, y and radius to see the things themselves.'}
        n = max(1, min(2000, int(limit)))
        got = {'place': place, 'count': len(out), 'things': out[:n]}
        if len(out) > n:
            got['more'] = len(out) - n
            got['note'] = '%d more not listed: narrow with type, or x, y and radius, or raise limit.' % (len(out) - n)
        return got

    USE = {'FURN': 'furniture people use (sit, sleep, lean, work)', 'STAT': 'scenery only: nobody can use it',
           'MSTT': 'scenery that moves: nobody can use it', 'CONT': 'container: holds items, can be opened',
           'DOOR': 'door: can lead somewhere (link_doors)', 'LIGH': 'light', 'ACTI': 'something to activate',
           'FLOR': 'something to harvest or pick', 'NPC_': 'a character', 'MISC': 'an item', 'WEAP': 'a weapon',
           'ARMO': 'armour or clothing', 'BOOK': 'a book or note', 'KEYM': 'a key', 'ALCH': 'a potion or food',
           'INGR': 'an ingredient', 'SCOL': 'a group of statics', 'TREE': 'a tree or plant'}
    SEATS = ('bed', 'chair', 'bench', 'stool', 'throne', 'seat', 'sit', 'sleep', 'bedroll', 'hammock', 'workbench',
             'anvil', 'forge', 'tanning', 'grindstone', 'cooking', 'spit', 'alchemy', 'enchant')

    def x_search_records(self, query, type=None, limit=40):
        # (a local model picked CommonBedStatic and CommonChair01Static, scenery nobody can use, 5 Dec 2026: each result
        # says what it's for, and furniture people use comes first for words like bed or chair)
        got = self._search_records(query, type, limit)
        seat = any(w in query.lower() for w in self.SEATS)
        for r in got['records']:
            r['use'] = self.USE.get(r.get('type'), r.get('type'))
        if seat:
            got['records'].sort(key=lambda r: r.get('type') != 'FURN')
            if type in ('STAT', 'MSTT', 'SCOL'):
                got['note'] = ('These are scenery: nobody can sit or sleep on them. Beds, chairs and benches people use are '
                               'type FURN: search_records with type FURN.')
        return got

    def _search_records(self, query, type=None, limit=40):
        s, q = self.srv, query.lower()
        gd = s.GD
        out = []
        if type:
            got = s.records(type, query, limit=limit)['records']
            out = [dict(r, type=type) for r in got]
        else:
            for fid, (i, rec) in gd.forms.items():
                if rec.tag in ('REFR', 'ACHR', 'NAVM', 'LAND', 'CELL', 'PGRE', 'PHZD', 'INFO'):
                    continue
                e = gd.edid(fid)
                if q in e.lower() or q in (gd.name(fid) or '').lower():
                    out.append({'key': gd.key(fid), 'edid': e, 'name': gd.name(fid), 'type': rec.tag})
                    if len(out) >= limit * 4:
                        break
            out.sort(key=lambda r: (not r['edid'].lower().startswith(q), len(r['edid'])))
        return {'records': out[:max(1, min(300, int(limit)))]}

    def _npc_summary(self, fields):
        """A character in words first: sex (ACBS flag 1), race, class, voice, outfit by editor ID, level. (A local model
        read three game characters three times each, trying to tell which were women from ACBS.flags = 2621489 and
        bare form IDs: the agent bench, 9 Dec 2026.)"""
        gd = self.srv.GD
        by = {f['path']: f.get('value') for f in fields}

        def name(v):
            k = v[0] if isinstance(v, list) and v else v
            if not k:
                return None
            try:
                fid = gd.from_key(k)
                return gd.edid(fid) or gd.name(fid) or k
            except Exception:
                return k
        flags = int(by.get('ACBS.flags') or 0)
        return {'sex': 'female' if flags & 1 else 'male', 'race': name(by.get('RNAM')), 'class': name(by.get('CNAM')),
                'voice': name(by.get('VTCK')), 'outfit': name(by.get('DOFT')), 'level': by.get('ACBS.level'),
                'unique': bool(flags & 0x20), 'essential': bool(flags & 0x2)}

    def x_get_record(self, key):
        s = self.srv
        r = s.record(key)
        keep = {k: r[k] for k in ('key', 'type', 'edid', 'name', 'plugin', 'model', 'versions', 'placeable') if k in r}
        if r.get('plain'):
            keep['editable'] = True
            keep['fields'] = [{'path': f['path'], 'label': f.get('label'), 'kind': f['kind'], 'value': f.get('value')}
                              for f in r['plain']]
            if r.get('type') == 'NPC_':
                keep['summary'] = self._npc_summary(keep['fields'])
        else:
            keep['editable'] = False
            keep['raw_fields'] = [{'tag': f['tag'], 'value': f['value']} for f in r.get('fields', [])][:80]
        return keep

    def x_new_record(self, edid, set=None, **kw):
        s = self.srv
        frm = kw['from']
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,199}', edid or ''):
            raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
        if s._edid_taken(edid):
            raise ValueError('%s is taken: editor IDs are one a record.' % edid)
        got = s.record_new({'from': frm, 'set': dict(set or {}, EDID=edid)})
        out = {'key': got['key'], 'unsaved': got.get('edits')}
        note = self._same_name(got['key'], (set or {}).get('FULL'))
        if note:
            out['note'] = note
        return out

    def x_edit_record(self, key, set, full=False):
        # (only what changed comes back, as the record now shows it: a whole NPC_ was ~20k tokens an edit)
        got = self.srv.record_edit({'key': key, 'set': set})
        plain = got.get('plain') or []
        if full:
            return got
        heads = {p.split('.')[0] for p in set}
        out = {'key': key, 'changed': {f['path']: f.get('value') for f in plain
                                       if f['path'] in set or f['path'].split('.')[0] in heads},
               'unsaved': got.get('edits')}
        note = self._same_name(key, set.get('FULL'))
        if note:
            out['note'] = note
        return out

    def _same_name(self, key, name):
        """A note when other records of the kind already have this name (Riverwood has a Hilde of its own)."""
        if not name or not isinstance(name, str):
            return None
        s = self.srv
        try:
            rtype = s.record(key).get('type')
        except Exception:
            return None
        want = name.strip().lower()
        same = []
        for fid in s._types()[0].get(rtype, ()):
            if (s.GD.name(fid) or '').strip().lower() == want and s.GD.key(fid) != key:
                same.append(s.GD.edid(fid) or s.GD.key(fid))
                if len(same) >= 5:
                    break
        if not same:
            return None
        return 'Already named "%s" in the load order: %s. Players may mix them up; a different name is clearer.' % (
            name, ', '.join(same))

    def _base_key(self, base):
        """A base as given: a record key, or an editor ID (the game's or a new record's), as models name them from
        the brief ('ImpExtTower01' had failed as 'not enough values to unpack', 10 Dec 2026)."""
        b = str(base).strip()
        if ':' in b or b.startswith('+'):
            return b
        srv = self.srv
        for k, e in srv.ED.records.items():
            if '_from' in e and (e.get('EDID') or '').lower() == b.lower():
                return k[1:]
        fids = [f for f in srv._edid_all().get(b.lower(), []) if srv.GD.forms[f][1].tag not in ('REFR', 'ACHR', 'PHZD', 'PGRE')]
        if not fids:
            raise ValueError('No record has the editor ID %r: give its key (search_records finds it).' % b)
        return srv.GD.key(fids[-1])

    def x_place_objects(self, items, place=None):
        place = self._place(place)
        items = [dict(it, base=self._base_key(it['base'])) for it in items]
        got = self.srv.place({'label': 'Place %d' % len(items) if len(items) > 1 else 'Place', 'cell': place, 'items': [
            {'base': it['base'], 'p': [float(it['x']), float(it['y']), float(it['z']), _deg(it.get('rx')), _deg(it.get('ry')),
                                       _deg(it.get('rz'))], 's': float(it.get('scale') or 1)} for it in items]})
        self.shown = got.get('keys', [])
        # (said where they went: a local model placed a chest "by the table" into the outdoor cell it had opened last
        # and reported it inside the house, 5 Dec 2026)
        info = self.srv.cell(place)
        out = {'placed': got.get('keys', []), 'in': {'place': place, 'name': info.get('name') or info.get('edid') or place},
               'unsaved': got.get('edits')}
        clash = agenttools.overlaps(self.srv, place, got.get('keys', []))
        if clash:
            out['overlaps'] = clash[:12]
            out['note'] = ('Some of what you placed stands inside something already there (overlaps: furniture, or '
                           'trees and rocks outside): move it clear with move_objects, or delete_objects the trees and '
                           'rocks in the way (their ref), or delete yours if the room already has one.')
        return out

    def x_move_objects(self, moves):
        s = self.srv
        changes = []
        for m in moves:
            cur = s.ED.get(m['ref']) or (s._game_state(m['ref']) if not m['ref'].startswith('+') else None)
            if cur is None:
                raise ValueError('%s isn\'t a placed thing.' % m['ref'])
            p = list(cur['p'])
            for n, k in enumerate(('x', 'y', 'z')):
                if m.get(k) is not None:
                    p[n] = float(m[k])
            for n, k in enumerate(('rx', 'ry', 'rz')):
                if m.get(k) is not None:
                    p[3 + n] = _deg(m[k])
            changes.append({'key': m['ref'], 'p': p, 's': float(m['scale']) if m.get('scale') is not None else cur.get('s', 1)})
        out = s.edit({'label': 'Move %d' % len(changes) if len(changes) > 1 else 'Move', 'changes': changes})
        self.shown = [m['ref'] for m in moves]
        return {'moved': len(changes), 'unsaved': out['edits']}

    def x_delete_objects(self, refs):
        out = self.srv.edit({'label': 'Delete %d' % len(refs) if len(refs) > 1 else 'Delete',
                             'changes': [{'key': k, 'removed': True} for k in refs]})
        return {'deleted': len(refs), 'unsaved': out['edits']}

    def x_new_interior(self, name, edid=None, style=None):
        s = self.srv
        body = {'name': name, 'edid': edid}
        if style and ':' in style:
            body['like'] = style
        elif style:
            body['style'] = style
        r = s.new_place(body)
        self.cell = r['key']
        _show(self, r['key'], [])
        got = {'key': r['key'], 'unsaved': r['edits'],
               'note': 'This interior is empty: no walls or floor yet. Build its shell from architecture pieces, or use '
                       'build_house instead for a whole house; furnish_room fills a room once it has walls.'}
        import agenttools
        agenttools._water_note(self, got)
        return got

    def x_link_doors(self, a, b):
        s = self.srv

        def arrive(k):
            st = s.ED.get(k) or s._game_state(k)
            base = st.get('base') if k.startswith('+') else s.GD.key(s._base_of(k))
            p = st['p']
            h = p[5] + s.door_front(base)
            return [p[0] + 100 * math.sin(h), p[1] + 100 * math.cos(h), p[2], 0.0, 0.0, round(h % (2 * math.pi), 4)]
        return s.link_doors({'a': {'key': a, 'arrive': arrive(a)}, 'b': {'key': b, 'arrive': arrive(b)}})

    def x_generate_navmesh(self, place=None, around=False):
        r = self.srv.navmesh_generate({'cell': self._place(place), 'around': bool(around)})
        if r.get('preview'):
            raise ValueError((r.get('why') or 'Those cells have the game\'s own navmesh.') +
                             ' Replacing it is the user\'s call: NavMesh > Generate navmesh in Skyforge asks them.')
        # (a cell whose navmesh was cut into separate pieces has a view a piece: each cell once)
        return {'cells': list(dict.fromkeys(v['cell'] for v in r['navmeshes'])), 'stats': r['stats'],
                'unsaved': r.get('edits')}

    def x_list_scripts(self, query=''):
        import scripts
        got = scripts.listing(query or '', limit=300)
        return got

    def x_read_script(self, name):
        import scripts
        return scripts.read(name)

    def x_write_script(self, name, text):
        import scripts
        try:
            got = self.srv.script_post('/api/script/compile', {'name': name, 'text': text})
        except scripts.ScriptError as e:
            raise ValueError(str(e))
        if got.get('ok') is False or (got.get('errors') and not got.get('pex')):
            raise ValueError(script_errors(name, text, got.get('errors') or [], got.get('log') or ''))
        got.pop('log', None)                    # (the compiler's whole log: long, and nothing in it the agent needs)
        return got

    def x_get_attached_scripts(self, key):
        return self.srv.vmad_get(key)

    def x_set_attached_scripts(self, key, vmad):
        return self.srv.vmad_set({'key': key, 'vmad': vmad})

    def x_list_changes(self):
        return self.srv.changes_list()

    def x_undo_last_change(self):
        s = self.srv
        if not s.ED.undo:
            raise ValueError('Nothing to undo.')
        label = s.ED.undo[-1][0]
        if not label.startswith(MARK + self.name + ':'):
            raise ValueError('The last change is the user\'s or another agent\'s (%s): it is theirs to undo.' % label)
        return s.undo_redo('undo')

    def x_show_user(self, place=None, refs=None):
        _show(self, self._place(place), refs or [])
        return {'shown': True}


def _show(agent, place, refs):
    _note({'agent': agent.name, 'tool': 'show_user', 'title': 'Show', 'text': '', 'cell': place, 'refs': list(refs)[:60],
           'changed': False})


# ------------------------------------------------------------------ JSON-RPC
def _result(mid, result):
    return {'jsonrpc': '2.0', 'id': mid, 'result': result}


def _error(mid, code, message):
    return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': code, 'message': message}}


# (Papyrus compiler messages a model reads as noise, said plainly: small models went round in circles on a script that
# wouldn't compile, the terse message their only help. 5 Dec 2026)
SCRIPT_HINTS = [
    (r"mismatched input|missing EOF|extraneous input", 'A block is closed wrongly or not at all: every If needs EndIf, '
     'Function EndFunction, Event EndEvent, While EndWhile, State EndState.'),
    (r"variable (\w+) is undefined", 'Declare it first (Int n = 0, Actor a = ...) or, for a record you set in Skyforge, '
     'make it a Property (Actor Property MyNPC Auto).'),
    (r"(\w+) is not a function or does not exist", 'That function isn\'t on this type. Cast first (akRef as Actor), or '
     'call a global one through its script: Debug.Notification, Game.GetPlayer, Utility.Wait.'),
    (r"type mismatch|cannot cast|cannot convert", 'The types don\'t match: cast with "as" (akActionRef as Actor), or use '
     'a variable of the right type.'),
    (r"unknown type (\w+)|script (\w+) does not exist|cannot find", 'That type or script isn\'t known: check its '
     'spelling, and that its source is unpacked (list_scripts finds it).'),
    (r"no viable alternative|required \(\.\.\.\)\+ loop", 'Papyrus syntax: no ; at line ends (; starts a comment), '
     'no { } blocks, and every statement inside a Function or Event.'),
    (r"already (been )?defined", 'The same name is declared twice: rename one.'),
    (r"Scriptname|script name", 'The first line must be "Scriptname <the script\'s own name> extends <type>".'),
]


def script_errors(name, text, errors, log):
    """A failed compile as the agent should read it: each error with its line of the source and a hint."""
    lines = (text or '').splitlines()
    out = ['%s did not compile (%d error%s). Fix these and call write_script again:' % (
        name, len(errors), '' if len(errors) == 1 else 's')]
    for e in errors[:12]:
        n = int(e.get('line') or 0)
        src = lines[n - 1].strip() if 0 < n <= len(lines) and e.get('file', '').lower() in ('', name.lower() + '.psc') else ''
        out.append('- line %s, column %s: %s' % (n, e.get('col'), e.get('text')))
        if src:
            out.append('    the line: %s' % src[:160])
        hint = next((h for pat, h in SCRIPT_HINTS if re.search(pat, e.get('text') or '', re.I)), None)
        if hint:
            out.append('    hint: %s' % hint)
    if len(errors) > 12:
        out.append('(%d more errors: often caused by the first ones)' % (len(errors) - 12))
    if not errors:
        out.append('The compiler gave no line numbers; its last words: ' + ' '.join(log.split())[-600:])
    return '\n'.join(out)


# ---- every answer bounded (small models' working memory): lists cut with a count, big parts named, how to ask for less
ANSWER_MOST = 24000         # (characters, about 6,000 tokens)


def _keys_plain(v):
    """An answer with dictionaries keyed by tuples (cells as (x, y)) made sayable: JSON takes only plain keys, and the
    whole call had been answered 'Wrong arguments' (shape_land's lake report, 10 Dec 2026)."""
    if isinstance(v, dict):
        return {(','.join(str(x) for x in k) if isinstance(k, tuple) else k): _keys_plain(w) for k, w in v.items()}
    if isinstance(v, (list, tuple)):
        return [_keys_plain(w) for w in v]
    return v


def bounded(out, tool, most=ANSWER_MOST):
    try:
        text = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    except (TypeError, ValueError):
        return out
    if len(text) <= most or not isinstance(out, (dict, list)):
        return out
    budget = most // 2

    def cut(v):
        if isinstance(v, list):
            kept, used = [], 0
            for x in v:
                n = len(json.dumps(x, ensure_ascii=False, default=str))
                if used + n > budget and kept:
                    break
                kept.append(x)
                used += n
            return kept, len(v) - len(kept)
        return v, 0
    if isinstance(out, list):
        kept, more = cut(out)
        return {'items': kept, 'more': more, 'note': '%s listed %d; %d more not shown: ask with a filter or limit.'
                % (tool, len(out), more)}
    got, notes = {}, []
    for k, v in out.items():
        n = len(json.dumps(v, ensure_ascii=False, default=str))
        if n <= budget // 2:
            got[k] = v
        elif isinstance(v, list):
            got[k], more = cut(v)
            if more:
                notes.append('%s: %d more not shown' % (k, more))
        else:
            got[k] = {'left_out': '%d characters' % n}
            notes.append('%s left out (too big)' % k)
    got['note'] = ('The answer was too long (%d characters): %s. Ask for less: a filter, a smaller area or radius, a '
                   'limit, or one record at a time.' % (len(text), '; '.join(notes)))
    return got


def example_call(tool):
    """A correct call of a tool, made from its own schema: what a refusal shows."""
    t = next((t for t in TOOLS if t['name'] == tool), None)
    if not t:
        return ''
    sch = t.get('inputSchema') or {}
    props, req = sch.get('properties') or {}, sch.get('required') or []
    sample = {'string': '"..."', 'number': '0', 'integer': '10', 'boolean': 'true', 'array': '[...]', 'object': '{...}'}
    parts = ['%s: %s' % (k, sample.get((props.get(k) or {}).get('type'), '...')) for k in req]
    opt = [k for k in props if k not in req]
    return '%s(%s)%s' % (tool, ', '.join(parts), ('  optional: ' + ', '.join(opt)) if opt else '')


def handle(srv, msg, session):
    """One JSON-RPC message -> its answer (None for a notification), or (answer, session id) for initialize."""
    if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0':
        return _error(None, -32600, 'Not a JSON-RPC 2.0 message.')
    mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
    if method is None or mid is None:
        return None
    sess = STATE['sessions'].get(session) if session else None
    if method == 'initialize':
        want = params.get('protocolVersion')
        info = params.get('clientInfo') or {}
        name = re.sub(r'[^\w .()-]', '', str(info.get('name') or 'agent'))[:40] or 'agent'
        sid = session or uuid.uuid4().hex
        with STATE['lock']:
            STATE['sessions'][sid] = {'agent': Agent(srv, name), 'name': name}
            c = STATE['clients'].setdefault(name, {'calls': 0, 'last': 0})
            c['last'] = time.time()
        return _result(mid, {'protocolVersion': want if want in PROTOCOLS else PROTOCOLS[0],
                             'capabilities': {'tools': {'listChanged': False}},
                             'serverInfo': {'name': SERVER_NAME, 'title': 'Skyforge', 'version': srv.VERSION},
                             'instructions': INSTRUCTIONS + rules_text()}), sid
    if method == 'ping':
        return _result(mid, {})
    if method == 'tools/list':
        # (which agent has which list, for Edit > Coding agents: the owner, 4 Dec 2026, after a session that "was
        # connected" had only an older Skyforge's tools. The stdio bridge asks with id 'bridge-tools'.)
        with STATE['lock']:
            c = STATE['clients'].setdefault(sess['name'] if sess else 'agent', {'calls': 0, 'last': 0})
            c.update(last=time.time(), tools=len(TOOLS), bridge=mid == 'bridge-tools')
        if settings()['mode'] == 'look':                # (look only: the tools that change nothing)
            return _result(mid, {'tools': [t for t in TOOLS if t['name'] in READ_TOOLS or
                                           t['name'] in ('tell_user', 'show_user')]})
        return _result(mid, {'tools': TOOLS})
    if method in ('prompts/list',):
        return _result(mid, {'prompts': []})
    if method in ('resources/list', 'resources/templates/list'):
        return _result(mid, {'resources': [], 'resourceTemplates': []})
    if method == 'tools/call':
        if sess is None:
            with STATE['lock']:
                sess = STATE['sessions'].setdefault(session or 'default', {'agent': Agent(srv, 'agent'), 'name': 'agent'})
        agent = sess['agent']
        tool, args = params.get('name'), params.get('arguments') or {}
        # (a stand-in key saved since the agent was given it: read as its saved key, and the answer says so
        # (savedkeys.py; Black Marsh, 11 Dec 2026: cells pointed at regions by their old stand-ins stopped a Save))
        import savedkeys
        args, moved = savedkeys.translate(args, getattr(srv, 'keys_live', lambda k: False))
        if tool not in TOOL_NAMES:
            return _error(mid, -32602, 'There is no tool called %s.' % tool)
        no = refused(tool, args)
        if no:
            return _result(mid, {'content': [{'type': 'text', 'text': no}], 'isError': True})
        want = next((t.get('inputSchema') or {} for t in TOOLS if t['name'] == tool), {})
        missing = [k for k in want.get('required') or [] if k not in args]
        unknown = [k for k in args if want.get('properties') is not None and k not in want['properties']]
        if missing or unknown:
            # (said before anything runs, with a correct call to copy: small models learn from an example)
            return _result(mid, {'content': [{'type': 'text', 'text': '%s%s. A correct call: %s' % (
                'Missing: %s' % ', '.join(missing) if missing else '',
                ('%sNot arguments of %s: %s' % ('. ' if missing else '', tool, ', '.join(unknown))) if unknown else '',
                example_call(tool))}], 'isError': True})
        if srv.GD is None or srv.STATE.get('loading'):
            return _result(mid, {'content': [{'type': 'text', 'text': 'Skyforge is still loading the game: try again in a '
                                                                      'few seconds.'}], 'isError': True})
        with STATE['lock']:
            c = STATE['clients'].setdefault(agent.name, {'calls': 0, 'last': 0})
            c['calls'] += 1
            c['last'] = time.time()
            c['tool'] = tool
            STATE['busy'] = {'agent': agent.name, 'tool': tool, 'title': _title(tool), 'since': time.time(),
                             'what': _what(tool, args)}
        entry = _log_start(agent.name, tool, args)
        ok, said = False, ''
        import edits
        edits.who_is(agent.name)                        # (every step this call makes is marked as this agent's)
        try:
            if tool in agenttools.NOLOCK:
                # (these take the lock themselves, or go through Skyforge's own routes, or wait on a thread: holding it
                # here would stop them, and the user's window, for as long as they take)
                with srv._lock:
                    before = len(srv.ED.undo)
                agent.shown = []
                out = agent.call(tool, args)
            with srv._lock:
                if tool not in agenttools.NOLOCK:
                    before = len(srv.ED.undo)
                    agent.shown = []
                    out = agent.call(tool, args)
                # (each new Undo step is marked as this agent's as it is made (edits.who_is: in this thread, and in
                # Skyforge's own routes through the X-Skyforge-Agent header). Inside the lock nothing else made steps
                # meanwhile, so any left unmarked (made in a thread of a job) are this call's too; outside it (NOLOCK)
                # they may be the user's or another agent's: left as they are)
                own = MARK + agent.name + ':'
                for n in range(before, len(srv.ED.undo)):
                    label, states = srv.ED.undo[n]
                    if not label.startswith(MARK) and tool not in agenttools.NOLOCK:
                        srv.ED.undo[n] = ('%s%s: %s' % (MARK, agent.name, label), states)
                mine = [n for n in range(before, len(srv.ED.undo)) if srv.ED.undo[n][0].startswith(own)]
                changed = bool(mine)
                if changed:
                    srv.keep_recovery()
                    label = srv.ED.undo[mine[-1]][0][len(own) + 1:]                  # (the window adds the name)
                    _note({'agent': agent.name, 'tool': tool, 'title': _title(tool), 'text': label, 'cell': agent.cell,
                           'refs': list(agent.shown)[:60], 'changed': True})
                    said = label
            ok = True
            agent.__dict__.setdefault('fails', {}).pop(tool + ('|' + str(args.get('route')) if tool == 'skyforge_api' else ''), None)
            img = out.pop('_image', None) if isinstance(out, dict) else None
            out = bounded(_keys_plain(out), tool)
            if moved and isinstance(out, dict):
                out = dict(out, keys_moved=dict(moved, note='These keys were saved since you were given them: use '
                                                           'the saved keys from now on.'))
            content = [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False, indent=1, default=str)}]
            if img:                                     # (a picture: plan_picture)
                content.append({'type': 'image', 'data': img, 'mimeType': 'image/png'})
            return _result(mid, {'content': content, 'isError': False})
        except Exception as e:                          # (a refusal, a wrong argument: said to the agent, not raised)
            if isinstance(e, TypeError):
                import traceback                        # (a TypeError inside a tool looks like a wrong call: keep where)
                traceback.print_exc()
                text = 'Wrong arguments for %s: %s. A correct call: %s' % (tool, e, example_call(tool))
            elif isinstance(e, KeyError):
                text = 'Not found: %s' % e
            else:
                text = str(e) or e.__class__.__name__
            if moved:
                text += ' (Keys saved since you were given them, read as their saved keys: %s. Use the saved keys from ' \
                        'now on.)' % ', '.join('%s is now %s' % kv for kv in moved.items())
            # (the same tool failing again and again: run 5 called two routes 20 times, 5 Dec 2026, and used up its
            # working memory; from the third failure in a row of one tool (one route), a stop sign)
            what = tool + ('|' + str(args.get('route')) if tool == 'skyforge_api' else '')
            fails = agent.__dict__.setdefault('fails', {})
            fails[what] = fails.get(what, 0) + 1
            if fails[what] >= 3:
                text += ('  STOP: %s has failed %d times in a row. Do not try it again with other arguments: use a '
                         'dedicated tool instead (the tool list; skyforge_api_routes says which route a tool covers), '
                         'or tell_user what you could not do and move on to the rest of the task.' % (
                             tool if tool != 'skyforge_api' else args.get('route'), fails[what]))
            said = text
            return _result(mid, {'content': [{'type': 'text', 'text': text}], 'isError': True})
        finally:
            edits.who_is(None)
            with STATE['lock']:
                STATE['busy'] = None
            _log_end(entry, ok, said)
    return _error(mid, -32601, 'Method not found: %s' % method)


def _title(tool):
    return next((t['title'] for t in TOOLS if t['name'] == tool), tool)


# ------------------------------------------------------------------ what agents did, for the user's window
def _note(a):
    a['t'] = time.time()
    with STATE['lock']:
        STATE['act_n'] += 1
        a['n'] = STATE['act_n']
        STATE['acts'] = (STATE['acts'] + [a])[-40:]


def activity(since, log_since=None):
    """What agents did since n (the window follows it), and with log_since the activity log's entries started or
    finished since that version (the Agent activity panel)."""
    with STATE['lock']:
        b = STATE['busy']
        out = {'n': STATE['act_n'], 'acts': [a for a in STATE['acts'] if a['n'] > since],
               'busy': dict(b, secs=round(time.time() - b['since'])) if b else None}
        if log_since is not None:
            out['log_v'] = STATE['log_v']
            out['log'] = [dict(e) for e in STATE['log'] if e['v'] > log_since]
        return out


# ------------------------------------------------------------------ the activity log (the Agent activity panel)
# (the owner, 4 Dec 2026: "is there a way to actually see what claude code is doing?": every call, in words, with
# how it went; the agent's own sentences come through tell_user)
STATE.update(log=[], log_v=0, log_n=0)


def _short(v, n=80):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
    s = ' '.join(s.split())
    return s if len(s) <= n else s[:n - 1] + '…'


def _what(tool, args):
    """A call's arguments in a few words."""
    a = args or {}
    if tool == 'tell_user':
        return _short(a.get('text') or '', 400)
    if tool == 'skyforge_api':
        return '%s %s' % ((a.get('method') or 'GET').upper(), a.get('route') or '')
    if tool in ('place_objects',):
        return '%d thing%s' % (len(a.get('items') or []), '' if len(a.get('items') or []) == 1 else 's')
    if tool in ('move_objects',):
        return '%d thing%s' % (len(a.get('moves') or []), '' if len(a.get('moves') or []) == 1 else 's')
    for k in ('name', 'new_title', 'title', 'query', 'edid', 'says', 'route', 'place', 'quest', 'key', 'npc', 'info',
              'ref', 'file', 'nif', 'game_model', 'why'):
        if a.get(k):
            out = _short(a[k])
            if a.get('x') is not None and a.get('y') is not None:      # (where it was put: audits need it)
                out += ' at %s, %s' % (a['x'], a['y'])
            return out
    if isinstance(a.get('points'), list):
        p = a['points']
        return '%d point%s%s' % (len(p), '' if len(p) == 1 else 's', (' from ' + _short(p[0], 30)) if p else '')
    if a.get('x') is not None and a.get('y') is not None:
        return 'at %s, %s' % (a['x'], a['y'])
    return ''


def _log_start(agent, tool, args):
    with STATE['lock']:
        STATE['log_v'] += 1
        STATE['log_n'] += 1
        e = {'n': STATE['log_n'], 'v': STATE['log_v'], 'agent': agent, 'tool': tool, 'title': _title(tool),
             'what': _what(tool, args), 't': time.time(), 'state': 'say' if tool == 'tell_user' else 'running',
             'secs': None, 'text': ''}
        STATE['log'] = (STATE['log'] + [e])[-300:]
        return e


def note_wait(text):
    """What a running tool waits on ('waiting for Learn from the game 175/759 · ~30 min left'), or None when it stops
    waiting: shown on its Agent activity row and in Agent chat (busy['wait'])."""
    with STATE['lock']:
        if STATE['busy'] is not None:
            STATE['busy']['wait'] = text
        e = next((e for e in reversed(STATE['log']) if e['state'] == 'running'), None)
        if e is not None and e.get('wait') != text:
            STATE['log_v'] += 1
            e['v'] = STATE['log_v']
            e['wait'] = text


def busy_wait():
    with STATE['lock']:
        return (STATE['busy'] or {}).get('wait')


def _log_end(e, ok, text):
    with STATE['lock']:
        STATE['log_v'] += 1
        e['v'] = STATE['log_v']
        e['secs'] = round(time.time() - e['t'], 1)
        e.pop('wait', None)
        if e['state'] != 'say':
            e['state'] = 'done' if ok else 'failed'
        e['text'] = _short(text or '', 300)


# ------------------------------------------------------------------ HTTP (Streamable HTTP, answered as JSON)
def http(handler, srv, method):
    """Answer GET/POST/DELETE /mcp for Skyforge's request handler."""
    from urllib.parse import parse_qs, urlparse
    st = settings()

    def send(code, obj=None, extra=None):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8') if obj is not None else b''
        handler.send_response(code)
        if obj is not None:
            handler.send_header('Content-Type', 'application/json; charset=utf-8')
        handler.send_header('Content-Length', str(len(body)))
        handler.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            handler.send_header(k, v)
        handler.end_headers()
        if body:
            handler.wfile.write(body)

    agenttools.PORT['port'] = handler.server.server_address[1]
    origin = handler.headers.get('Origin')
    if origin and not re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', origin):
        return send(403, _error(None, -32000, 'Requests from web pages are refused.'))
    if not st['on']:
        return send(403, _error(None, -32000, 'Coding agents are switched off: in Skyforge, Edit > Coding agents.'))
    q = parse_qs(urlparse(handler.path).query)
    given = (q.get('key') or [''])[0] or re.sub(r'^Bearer\s+', '', handler.headers.get('Authorization') or '')
    if not st['key'] or not secrets.compare_digest(given, st['key']):
        return send(401, _error(None, -32000, 'Wrong or missing key: copy the address from Edit > Coding agents.'))
    if method == 'GET':
        return send(405, None, {'Allow': 'POST, DELETE'})
    session = handler.headers.get('Mcp-Session-Id')
    if method == 'DELETE':
        with STATE['lock']:
            STATE['sessions'].pop(session, None)
        return send(200, None)
    n = int(handler.headers.get('Content-Length') or 0)
    try:
        msg = json.loads(handler.rfile.read(n).decode('utf-8') or 'null')
    except ValueError:
        return send(400, _error(None, -32700, 'Parse error.'))
    if isinstance(msg, list):
        out = [r for r in (handle(srv, m, session) for m in msg) if r is not None]
        out = [r[0] if isinstance(r, tuple) else r for r in out]
        return send(200, out) if out else send(202, None)
    r = handle(srv, msg, session)
    if r is None:
        return send(202, None)
    if isinstance(r, tuple):
        r, sid = r
        return send(200, r, {'Mcp-Session-Id': sid})
    return send(200, r)


# ------------------------------------------------------------------ Claude Code, connected with one button
# (MWWS's user, 2026-11-22: a command to paste in a terminal "NEVER WORKS FOR ME": Claude Code keeps the servers it
# uses in ~/.claude.json, mcpServers; its own command writes them, and without it the file is written here, whole.)
def _claude_json():
    import os
    return os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~'), '.claude.json')


def claude_cli():
    import os
    import shutil
    found = shutil.which('claude')
    if found:
        return found
    h = os.path.expanduser('~')
    for p in (os.path.join(os.environ.get('APPDATA') or '', 'npm', 'claude.cmd'), os.path.join(h, '.local', 'bin', 'claude.exe'),
              os.path.join(h, '.local', 'bin', 'claude')):
        if os.path.isabs(p) and os.path.isfile(p):
            return p
    return None


def stdio_entry():
    """What Claude Code keeps for Skyforge: the stdio bridge in this copy, run by this copy's Python (the owner, 4 Dec
    2026: with the address, an agent session started before an update kept the old tools and one started while
    Skyforge was closed had none; the bridge gives every tool and starts Skyforge when a tool is used)."""
    import os
    import sys
    py = sys.executable
    if os.name == 'nt' and py.lower().endswith('pythonw.exe') and os.path.isfile(py[:-11] + 'python.exe'):
        py = py[:-11] + 'python.exe'
    return {'type': 'stdio', 'command': py,
            'args': [os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mcp_stdio.py')], 'env': {}}


def _same_entry(e):
    import os
    want = stdio_entry()
    if not isinstance(e, dict) or e.get('url') or not e.get('command'):
        return False

    def norm(p):
        return os.path.normcase(os.path.abspath(str(p)))
    return norm(e['command']) == norm(want['command']) and \
        [norm(a) for a in (e.get('args') or [])] == [norm(a) for a in want['args']]


def claude_code(addr):
    """{'here': Claude Code on this PC, 'connected': 'yes' | 'old' (an address, or another copy's bridge) | 'no'}."""
    import os
    entry = None
    try:
        with open(_claude_json(), encoding='utf-8') as f:
            d = json.load(f)
        entry = (d.get('mcpServers') or {}).get(SERVER_NAME)
    except (OSError, ValueError, AttributeError):
        pass
    here = bool(claude_cli() or os.path.isfile(_claude_json()))
    return {'here': here, 'connected': 'no' if not entry else 'yes' if _same_entry(entry) else 'old'}


def connect_claude_code(addr):
    """Give Claude Code Skyforge's stdio bridge, for every folder (agents must be let in: the bridge talks to the
    address)."""
    import os
    import subprocess
    if not addr:
        raise ValueError('Tick "Let agents connect" first.')
    entry = stdio_entry()
    cli = claude_cli()
    if cli:
        def run(*a):
            return subprocess.run([cli] + list(a), capture_output=True, text=True, encoding='utf-8', errors='replace',
                                  timeout=120, stdin=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        run('mcp', 'remove', '--scope', 'user', SERVER_NAME)
        r = run('mcp', 'add-json', '--scope', 'user', SERVER_NAME, json.dumps(entry))
        if r.returncode != 0:
            raise ValueError('Claude Code said: ' + ((r.stderr or '') + (r.stdout or '')).strip()[:300])
    elif os.path.isfile(_claude_json()):
        p = _claude_json()
        try:
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError('Claude Code\'s settings file couldn\'t be read (%s): nothing was changed.' % e)
        if not isinstance(d, dict):
            raise ValueError('Claude Code\'s settings file isn\'t as expected: nothing was changed.')
        import shutil
        os.makedirs(home.BACKUPS, exist_ok=True)
        shutil.copy2(p, os.path.join(home.BACKUPS, time.strftime('claude.json-%Y%m%d-%H%M%S')))
        servers = d.get('mcpServers') if isinstance(d.get('mcpServers'), dict) else {}
        servers[SERVER_NAME] = entry
        d['mcpServers'] = servers
        tmp = p + '.skyforge-new'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
        home.replace(tmp, p)
    else:
        raise ValueError('Claude Code isn\'t on this PC yet.')
    st = claude_code(addr)
    if st['connected'] != 'yes':
        raise ValueError('Claude Code took it, but its settings don\'t show Skyforge. Nothing else was changed.')
    return st


# ------------------------------------------------------------------ OpenCode (the owner, 8 Dec 2026: "make it easy to connect")
# OpenCode keeps its settings in <config>/opencode/opencode.jsonc or .json (~/.config, or XDG_CONFIG_HOME). Skyforge
# gives it the same stdio bridge as Claude Code (a 'local' server: the key and port can change without touching the
# file) and an instructions file of its own (BRIEF_FILE: use Skyforge's tools, never search the disk), written only
# where it isn't there or is Skyforge's own.
OPENCODE_MARK = '<!-- made by Skyforge: Edit > Coding agents > Set up OpenCode -->'
OPENCODE_BRIEF = OPENCODE_MARK + """
# Skyforge

When the user asks for something in Skyrim or Skyforge (a plugin, a place, a quest, a character), work through the
skyforge tools only: start with skyforge_status, then find_places / open_place / look_around. Everything about the
plugin is there: never search the disk for Skyforge or the game's files. Keep each answer short. Skyforge must be
open; the user saves.

Which tool does the job (each is one call; don't build these from searched pieces or explore routes first):
- house or home: build_house (name, size, kit; home: true for a player home), then find_spot (near water or road)
  and build_outside there. Outdoor navmesh: leave the game's own unless the user asks.
- dungeon, cave, tomb, ruin: build_dungeon (style nordic / dwemer / cave / imperial / mine, size, options
  {loot, danger} 0..1), then build_outside.
- furnish a room: furnish_room; dress a table or shelf: dress_thing.
- town or hamlet: copy_layout (a game town's layout put down elsewhere), then place_map_marker.
- character: new_character (name, race, sex, job: one call), then place_objects; their lines: add_dialogue.
- follower or merchant: skyforge_api_routes with "companion" or "merchant", then skyforge_api.
- quest: quest_flow (new_title) then set_quest_flow (steps: talk, give, pick up, kill, read, use). who = the
  character's NPC_ record (search_records type NPC_); an item to fetch = its record in a give step (place the item
  anywhere; things placed since Save can't be named in a flow).
- script: write_script (compiles), then set_attached_scripts on the record or placed thing.
- hill, mountain, plateau, lake, valley, river: shape_land (kind, x, y, size small / medium / large). If it says
  made: false, call it again at one of its try_instead spots; on a hill it returns top {x, y, z, place} for
  place_objects. A level yard: flatten_ground; a slope or path up: ramp_ground / shape_path; a road: lay_road.
- a stone tower: STAT ImpExtTower01 (the game's watchtowers; ImpExtTowerShort01 smaller), a ruined Nordic one
  NorTowerRuins01.
- a named place's layout ("across the river from X", "north of X", "X's inn"): where_is (name) first, one call.
- where to build outside: find_spot (one call: flat, dry, clear, by water or a road). A point's height: ground_at. open_place on an outdoor cell gives its world x and y range.
- enemies NPC_ 'Lvl...' (LvlDraugrMelee1HMale, LvlDwarvenSphere, LvlBanditMelee1H); boss chests CONT
  'Treas...ChestBoss'; levers ACTI (NorLever01, DweLever01).
Make a change within a few calls; at the end check_plugin, then ask_user_to_save.
"""


def _opencode_dir():
    import os
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')
    return os.path.join(base, 'opencode')


def _opencode_file():
    import os
    d = _opencode_dir()
    for n in ('opencode.jsonc', 'opencode.json'):
        if os.path.isfile(os.path.join(d, n)):
            return os.path.join(d, n)
    return os.path.join(d, 'opencode.json')


def jsonc_load(text):
    """JSON with // and /* */ comments and trailing commas (OpenCode's .jsonc), read as JSON."""
    out, i, n, s = [], 0, len(text), False
    while i < n:
        c = text[i]
        if s:
            out.append(c)
            if c == chr(92) and i + 1 < n:          # (a backslash: the next character is part of the string)
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                s = False
        elif c == '"':
            s = True
            out.append(c)
        elif text.startswith('//', i):
            j = text.find('\n', i)
            i = n if j < 0 else j
            continue
        elif text.startswith('/*', i):
            j = text.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return json.loads(re.sub(r',(\s*[}\]])', r'\1', ''.join(out)))


def opencode_entry():
    e = stdio_entry()
    return {'type': 'local', 'command': [e['command']] + e['args'], 'enabled': True}


def opencode():
    """{'here': OpenCode on this PC, 'connected': 'yes' | 'old' (an address, or another copy's bridge) | 'no'}."""
    import os
    import shutil
    entry = None
    try:
        with open(_opencode_file(), encoding='utf-8', errors='replace') as f:
            entry = ((jsonc_load(f.read()).get('mcp') or {}).get(SERVER_NAME))
    except (OSError, ValueError, AttributeError):
        pass
    here = bool(shutil.which('opencode') or os.path.isdir(_opencode_dir()))
    ok = isinstance(entry, dict) and entry.get('type') == 'local' and \
        _same_entry({'command': (entry.get('command') or [''])[0], 'args': (entry.get('command') or [])[1:]})
    return {'here': here, 'connected': 'no' if not entry else 'yes' if ok and entry.get('enabled', True) else 'old',
            'file': _opencode_file()}


def connect_opencode(addr):
    """Give OpenCode Skyforge's stdio bridge and the brief, keeping the rest of its settings (the old file backed up)."""
    import os
    import shutil
    if not addr:
        raise ValueError('Tick "Let agents connect" first.')
    p = _opencode_file()
    d = {}
    if os.path.isfile(p):
        try:
            with open(p, encoding='utf-8') as f:
                d = jsonc_load(f.read())
        except (OSError, ValueError) as e:
            raise ValueError('OpenCode\'s settings file couldn\'t be read (%s): nothing was changed.' % e)
        if not isinstance(d, dict):
            raise ValueError('OpenCode\'s settings file isn\'t as expected: nothing was changed.')
        os.makedirs(home.BACKUPS, exist_ok=True)
        shutil.copy2(p, os.path.join(home.BACKUPS, time.strftime('opencode-%Y%m%d-%H%M%S') + os.path.splitext(p)[1]))
    else:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        d = {'$schema': 'https://opencode.ai/config.json'}
    brief = os.path.join(_opencode_dir(), 'skyforge.md')
    mine = True
    if os.path.isfile(brief):
        with open(brief, encoding='utf-8', errors='replace') as f:
            mine = f.read().startswith(OPENCODE_MARK)
    if mine:
        home.write_text(brief, OPENCODE_BRIEF)
    servers = d.get('mcp') if isinstance(d.get('mcp'), dict) else {}
    servers[SERVER_NAME] = opencode_entry()
    d['mcp'] = servers
    ins = d.get('instructions') if isinstance(d.get('instructions'), list) else []
    want = brief.replace(os.sep, '/')
    if not any(str(x).replace(chr(92), '/').lower() == want.lower() for x in ins):
        ins.append(want)
    d['instructions'] = ins
    home.write_text(p, json.dumps(d, indent=2, ensure_ascii=False) + '\n')
    st = opencode()
    if st['connected'] != 'yes':
        raise ValueError('OpenCode\'s settings were written, but don\'t show Skyforge when read back.')
    return st

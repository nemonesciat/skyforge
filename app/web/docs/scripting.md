# Scripting and automation

For jobs too tedious to do by hand: renaming a hundred items, raising every weapon's damage, laying out rows of
things. There are three ways in:

- **The command line** (`cli.py`): Skyforge with no window. Runs your Python job, saves a plugin.
- **The HTTP API**: the JSON calls the window itself makes, for driving a Skyforge that's open.
- **Coding agents**: **Edit › Coding agents** lets Claude Code (or another MCP client) work in the open window.

This guide is about Skyrim records and placed things, not Papyrus: for in-game scripts see the **Scripts** guide.

## The command line

In an installed Skyforge, from its folder:

```
"python\python.exe" "app\cli.py" find "iron sword" --type WEAP
```

From a copy of the source, `py -3 app\cli.py ...` does the same. The game loads with no window and no browser,
the same way **File › Data** loads it (the game and its DLC, plus what `--load` adds), which takes a few seconds.

**It won't run while Skyforge is open on the same folder**: that window holds unsaved edits and its own recovery
copy, and a plugin written behind its back would be overwritten by its next Save. Close Skyforge first, or use the
HTTP API below to work through the open window instead.

## Commands

Looking (nothing saved):

- `find "iron sword" --type WEAP`: records by words (without a type, by editor ID).
- `get IronSword`: a record's plain fields; `--raw` for everything the Record panel has.
- `places breezehome`: cells by words. `things WhiterunBreezehome`: what's placed in one (`--type CONT`).

Changing (saved into `--plugin` when done):

- `set IronSword DATA.damage=9 "FULL=Old Iron Sword"`
- `copy IronSword MyIronSword "FULL=My Sword"`: a new record.
- `place WhiterunBreezehome BarrelEmpty01 100,0,0 --turn 90`
- `navmesh MyHouse`: an interior's navmesh.
- `--run job.py`: a job script (below).

```
cli.py --plugin MyMod.esp set IronSword DATA.damage=9
```

- A record can be named by its key (`Skyrim.esm:012EB7`) or its editor ID (`IronSword`).
- `path=value`: the value is read as JSON when it can be (`12`, `1.5`, `true`, `["Skyrim.esm:01E718"]`), else as text.
- The field paths are the ones `get` prints, the same fields the Record panel shows.
- Add `--json` for output another program can read, `--quiet` to drop the progress lines.

## Where it saves

- Commands that change something (`set`, `copy`, `place`, `navmesh`, `--run`) save into `--plugin` when they're done.
- **By default into an output folder**, `output` inside Skyforge's own folder, never the game's. `--out <folder>`
  picks another one. Copy the plugin into Data yourself when you're happy with it.
- **`--to-data`** saves straight into the game's Data folder (or the MO2 mod, if File › Data loads from MO2), with
  the old copy kept in `backups` first, exactly as Save does.
- If the plugin is already in Data, or in the output folder from an earlier run, it's loaded as the active file and
  the job adds to it. A plugin of the game's own is refused.
- `--dry-run` runs everything and saves nothing. `--light` makes a new plugin light (ESL-flagged).
- `--load Other.esp` loads more plugins (their masters come along). `--only` leaves out the DLC and Creation Club
  files that aren't needed, which loads faster.

## Job scripts

A job is a plain Python file. It's given `sf`, and whatever it changes is saved into `--plugin` when it ends
without an error (an error saves nothing). `sf.save()` saves sooner.

- `sf.find(text, type=None, limit=200)`: `[{key, edid, name, type, plugin}]`. With a type and no text: every
  record of that type (`limit=None` for all of them).
- `sf.get(ref)`: plain fields as `{path: value}`. Form IDs come back as keys, ready to hand back to `set`.
- `sf.set(ref, {path: value})`, or `sf.set(ref, FULL='...')`: a value the field can't hold is refused there.
- `sf.copy(ref, 'NewEditorID', {changes})`: a new record; returns its key.
- `sf.record(ref)`: everything the Record panel has, raw fields too.
- `sf.places(text)`, `sf.cell(editor ID)`, `sf.things(cell, type=None)`.
- `sf.new_interior(name, style='house')`: a new empty interior; returns its key.
- `sf.place(cell, base, x, y, z, rz=0, scale=1)`: turns are in degrees. `sf.place_many(cell, items)` for many.
- `sf.move(ref, x=…, rz=…)`, `sf.remove(ref, ...)`.
- `sf.navmesh(cell)`: generates an interior's navmesh.
- `sf.changes()`, `sf.undo()`, `sf.save()`.
- `sf.args`: values from `--arg name=value`. `sf.gd` is the loaded game, for anything else.

## Example: rename items in bulk

```
# Every leather armour piece gets "Worn" in front of its name.
for r in sf.find('Leather', type='ARMO'):
    name = sf.get(r['key']).get('FULL')
    if name and not name.startswith('Worn '):
        sf.set(r['key'], FULL='Worn ' + name)
```

## Example: iron weapons 10% stronger

```
for r in sf.find('Iron', type='WEAP'):
    damage = sf.get(r['key']).get('DATA.damage')
    if damage:
        sf.set(r['key'], {'DATA.damage': round(damage * 1.1)})
```

Run it with `cli.py --plugin StrongerIron.esp --run iron.py`.

## Example: a row of things in a cell

```
room = sf.new_interior('Barrel Store')
for i in range(6):
    sf.place(room, 'BarrelEmpty01', x=i * 90, y=0, z=0, rz=90)
print(len(sf.things(room)), 'things placed')
```

To place in an existing cell, name it by its editor ID instead: `sf.place('WhiterunBreezehome', ...)`.

## The HTTP API

While Skyforge is open it serves its page from `http://127.0.0.1:8781/` (the next free port when that's taken;
`skyforge_running.json` in Skyforge's folder has the address). The page does everything through these JSON calls,
so a script can make them too. Changes made this way show up in the window, are undone with its Undo, and are
saved by its Save. Only programs on the same computer can reach it.

Reading (GET):

- `/api/state`: version, what's loaded, the active file, unsaved changes.
- `/api/find?q=iron&types=WEAP,ARMO&limit=60`: records by words.
- `/api/records?type=WEAP&q=iron`: every record of a type.
- `/api/record?key=Skyrim.esm:012EB7`: one record; `plain` holds the fields you can change.
- `/api/worlds`, `/api/cells` (interiors) or `/api/cells?world=<key>`, `/api/cell?id=<cell key>` (what's in it).
- `/api/changes`: everything unsaved, as the Changes panel lists it.

Changing (POST, a JSON body; each call is one Undo):

- `/api/record/edit` `{"key": "...", "set": {"DATA.damage": 9}}`
- `/api/record/new` `{"from": "<key>", "set": {"EDID": "MyNewSword"}}` gives the new record's `key`.
- `/api/place` `{"cell": "<cell key>", "items": [{"base": "<key>", "p": [x, y, z, rx, ry, rz], "s": 1}]}`:
  turns in radians here. Gives the new things' `keys`.
- `/api/edit` `{"changes": [{"key": "<thing>", "p": [...], "s": 1}]}` moves things; `"removed": true` deletes one.
- `/api/place/new` `{"name": "My House", "style": "house"}`: a new interior.
- `/api/navmesh/generate` `{"cell": "<cell key>"}`
- `/api/undo`, `/api/redo` `{}`
- `/api/save` `{}`: the window's Save, into the active file in Data (`{"name": "MyMod.esp"}` for a new plugin).

A refusal comes back as `{"error": "..."}` with a 400 or 500 status. A short Python example:

```
import json, urllib.request
running = r'C:\Skyforge\skyforge_running.json'
base = json.load(open(running))['url']

def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path.lstrip('/'), data,
                                 {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req))

sword = call('/api/find?q=IronSword&types=WEAP')[0]['key']
call('/api/record/edit', {'key': sword, 'set': {'DATA.damage': 9}})
```

## Coding agents

**Edit › Coding agents** switches on Skyforge's MCP server, so Claude Code or another agent can build a whole mod in
the open window while you watch: places, characters, quests, dialogue, voices and models. Its changes are marked
with the agent's name in Undo, and it never saves or starts the game: you decide. The guide **Making a mod with a
coding agent** says how to connect one and what it can do.

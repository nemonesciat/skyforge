# Making a mod with a coding agent

A coding agent (Claude Code, Codex, Cursor, or any other that speaks MCP) can work inside Skyforge for you. You
describe the mod, and it builds it while you watch: places, characters, quests, dialogue, voices, models. Each step
it takes is one Undo, marked 🤖 with its name (one agent at a time per Skyforge: see **More than one agent** below). It never saves, never starts the game, and never touches your mouse,
keyboard or screen: Skyforge's window follows what it does, and you decide when to save.

## Connecting

1. Start a plugin of your own (**File › New plugin…**), or open one in **File › Data**.
2. **Edit › Coding agents…**, tick **Let agents connect**.
3. Under **Agents on this PC**, click **Connect** beside your agent, then start a new session of it. The list shows
   only the programs found on this PC: Claude Code, OpenCode, Hermes Agent, Codex CLI, Claude Desktop, Cursor, Gemini
   CLI, VS Code (Copilot agent mode), Cline, Windsurf and LM Studio. **Disconnect** takes Skyforge out again. A gold
   dot means it's set up for another copy of Skyforge (or an older one): **Connect** points it at this one. Hover over
   a row for what its dot means and which file it uses.
4. Any other program: **Other program…** at the foot has the **Command** (for programs that start Skyforge's bridge),
   the settings lines in JSON, YAML or TOML, and the **Address** (for programs that connect by address), each with Copy.

**Rules…** at the foot of the window: what agents may do, **Look only** (read, search and look, change nothing),
**Build** (add and change, but not delete what was there before) or **Everything**, and **Notes for agents**: a few
lines every agent is given when it starts, Agent chat too ("Prefix editor IDs with MyMod_.", "Keep to the Nordic
style."). What agents may do holds at once, for every agent; the notes reach each agent as it starts a session.

Connect adds only Skyforge's own entry ('skyforge') to the program's settings file and keeps everything else; the old
file goes to Skyforge's backups first. A settings file with comments in it is left alone (rewriting it would lose them):
add Skyforge by hand from Other program….

For OpenCode, Connect adds Skyforge to its own settings file (`opencode.jsonc` or `opencode.json` in
`.config\opencode` in your user folder). The rest of the file is kept, and the old copy goes to Skyforge's backups.
Comments in a `.jsonc` file aren't kept. It also adds a short brief, `skyforge.md` in the same folder, telling the
model to use Skyforge's tools and not to search your disk. It connects through Skyforge's own bridge, so a new key or
port doesn't need setting up again.

## A model on your own PC

The quickest way is **Tools › Agent chat** (Alt+A): Skyforge talks to Ollama itself, with no other program (Help ›
Agent chat).

A model you run yourself also works through another app that speaks **MCP** (the way agents use tools): LM Studio
has MCP built in, and several coding assistants can use a local model and MCP tools. Then, in **Edit › Coding agents…**, use **Other program…** at the foot and give that app one of these:

- **Address (agents that connect by address)**: the whole line, key included.
- **Command (agents that start a program)**: two parts in quotes, the program (Skyforge's own `python.exe`) and its
  argument (`mcp_stdio.py`). This one starts Skyforge when a tool is first used and finds it again after a restart.

In an app's settings file it usually looks like one of these:

```
"mcpServers": {
  "skyforge": { "url": "<the Address>" }
}
```

```
"mcpServers": {
  "skyforge": {
    "command": "<the Command's first part>",
    "args": ["<its second part>"]
  }
}
```

Only programs on this PC can connect. **New key** stops every agent using the old address.

### Context: the model's working memory

The **context** is everything the model holds in mind for one job: Skyforge's tool list (about 7,500 tokens), your
request, everything it has said, and every answer Skyforge gave it. When it is full the model stops, often in the
middle of a sentence. A token is about three quarters of a word.

A bigger context does **not** make the model smarter or its choices better: it only lets it keep going longer.

- **Give it about twice what a job usually needs.** A small house with a door outside used 32,000 to 53,000 tokens
  in our runs, depending on how much the model wandered. At 32k it ran out after 11 steps; at 64k, runs that wandered
  ran out too; at **128k** every run had room to finish. Start with 128k for jobs like that.
- **More context costs memory and speed.** The context's memory comes first on the graphics card, pushing more of the
  model onto the slower processor. Measured with one 36 GB model on a 12 GB card: 24% of the model on the card at
  32k, 16% at 128k, 9% at 256k. 64k was barely faster than 128k.
- **Memory**: the model, plus its context (about 1 GB per 50,000 tokens for that model), plus Skyforge (2 to 3 GB).
  Unload the model between long sessions: some model servers keep growing while it stays loaded.

### What to expect

Measured on a home PC (Ryzen 9 3900X, RTX 4070 12 GB, 48 GB RAM) with a 56-billion-parameter model of the kind that
uses only a few billion at a time (mixture of experts), asked for "a small Nordic house with a bed, a table and two
chairs, a chest and light, a door outside near Riverwood, its navmesh, then check the plugin":

- **The best run took 14 minutes** (15 steps); others 20 and 52 minutes. A step takes 10 seconds to 4 minutes; the
  first one waits for the model to load (several minutes for a model that size).
- **Runs differ.** The same request can go well once and wander the next time. One run went round a pair of routes
  for 20 steps until its context was full.
- **It uses the big tools well when it finds them**: build_house made a whole furnished house in one call.
- **Where it still struggles**: doors to the outside (a new interior's door belongs on a building of its own
  outside: say "build_outside" or "a new building" in your request, or it may put the door on a house already there),
  knowing where a town is in the world, and noticing what a room already has before adding more. Check its work in the window, and Undo what's wrong.

A model that fits entirely on your graphics card runs many times faster per step, but small models make more mistakes
with tools. Models of the same ability are getting smaller every year.

### Bigger jobs: ask in parts

How much context a job needs depends on how many steps it takes, not how grand it sounds:

- **A furnished room with a door outside**: 15 to 25 steps, 30,000 to 60,000 tokens.
- **A small furnished house with a navmesh** (build_house): 10 to 20 steps, 30,000 to 50,000 tokens.
- **A quest with dialogue and a reward**: 20 to 40 steps, 50,000 to 100,000 tokens.
- **A new island, its distant view and navmesh, and a boat ride to it**: 100 to 200 steps, far more than one
  conversation holds.

Long before the context is full a model starts losing track of early details: work done twice, things referred to that
don't exist, the job drifting. For a big mod:

1. **Ask for results, not steps** ("a furnished Nordic house"), so the agent can use the tools that do a lot at once
   (build_house, build_dungeon, furnish_room, dress_thing, the land maker).
2. **One part per conversation.** "Shape the island", then in a new conversation "a dock and a boat on each shore",
   then "a ferryman who takes you across for 50 gold". Your plugin keeps the work between them; start each part with
   "look at what's in the plugin first".
3. **Ask it to write its plan down** and reread it before each part.
4. **Know whether your app trims the conversation.** Claude Code summarises older parts on its own as a session grows;
   many local setups keep everything until the context is full, then stop.
5. **Check between parts** in Skyforge's window, and Undo what's wrong before the next part builds on it.

Everything else is the same as for any agent: it works in your unsaved edits, and you save.

## What it can do

Every tool, with what it takes: **Agent tools: everything an agent can do** (in Help, and on GitHub as
`app/web/docs/agent-tools.md`).

- **Places**: find and open places, look at what's in them, place, move and delete things, link doors, new
  interiors, houses rebuilt from the game's own, dungeons from the game's own pieces, furnishing, navmesh; the
  ground's height at any point outside, and level ground for a yard or a house (it warns when a road moves). A house
  or dungeon of its own gets its outside too: the game's own building for it, put where it chooses, its door leading in.
  Roads between places: the game's own road pieces along a line, the ground bedded under them, boardwalks over
  shallow water, paths cut into a slope at an even grade (benches, ramps, switchbacks). Whole towns, temples and
  forts: a game place laid out again where you want it (copy_layout), turned, with the ground shaped as the game's
  there and your own repainted pieces swapped in for the game's. Land shapes keep the ground under buildings and
  roads, as the Land card does.
- **Dungeons of your own style**: your mod's pieces, each a twin of a game dungeon piece (same footprint, doorways
  and floor), listed in a style file; build_dungeon then builds with it like the game's styles, and
  `GET /api/dungeon/style_check?style=own:<name>` says which twins don't fit and which game piece to twin next
  (**Making a dungeon style of your own**).
- **Whole worlds**: a worldspace of your own from a height map (a greyscale picture; north up), its ground painted by
  bands of height like the game's regions; a navmesh for the whole world as a background job; distant land (LOD)
  after you save.
- **Records**: find, read, copy and change any record Skyforge edits in plain fields (weapons, armour, characters,
  races, spells, packages…).
- **Quests**: the quest flow (talk, give, pick up, kill, read, use; journal entries, objectives, dialogue trees with
  choices), without writing scripts. Papyrus scripts too: it writes them, and Skyforge compiles them with the
  Creation Kit's compiler.
- **Dialogue and voices**: a character's own lines and greetings; voices from Windows' own voice, or from a
  recording it made with a speech tool of its own.
- **Your own assets**: a .nif model, a .png or .dds texture, a game mesh copied with pictures of its own (any of its
  textures, normal maps too; one can glow where a glow map is bright, like the game's glowing mushrooms; one can be made bigger, or taller and no wider, as reeds from the beach grass; and varied: vary_model makes a family of a plant or tree, each bent, twisted, swayed and lumped its own way from a seed, so a forest isn't one tree copied (rocks are varied by their turn and scale where placed: their collision can't be reshaped)), sounds.
  The agent can take any game texture out as a .png (kept in Skyforge's `pictures\textures` folder) to repaint.
- **Models from an AI tool or Blender** (`import_model` with `glb`): a .glb or .gltf (or a .nif) made game-ready the
  way **Tools › Import a model…** does it: the thin frame or sheet a picture-to-3D model often has round it taken off,
  stood on the ground at the height asked (a person is 128 units), reduced to a triangle budget (an AI model's
  150,000 to 1,500 for a small prop, 4,000 for a prop, 10,000 for a big piece), its own pictures kept, or a game
  texture or a picture of yours laid on round it with the full model's carving baked into a normal map and its
  grooves painted darker (a plain stone texture shows carving best; with bricks, lower `texture_strength`), convex
  collision, and a Static record. So one request can go picture → 3D → placed prop:

  ```
  Make a swamp totem: I made G:\AI\tests\totem_test_00001_.glb with Hunyuan3D. Import it 180 units tall as a
  4,000-triangle prop textured with G:\AI\tests\texture_swamp_stone.png, named MarshTotem01, and place two by the
  village gate.
  ```

  `try_only` gives the counts and timings first. `import_texture` can make a picture seamless and give it a normal
  map made from it (`seamless`, `normal_map`).
- **Everything else in the window**: the agent can list every route Skyforge's window uses (ground, land shapes,
  water flow, companions, merchants, scenes, changes over time…) with what each takes, and call it.
- **Seeing and checking**: a plan of any place from above as a picture (an agent that reads images looks at what it
  built; the picture is kept in Skyforge's `pictures` folder for you too), things it left floating or buried outside,
  Skyforge's checks over the plugin; then it asks you to save.

## Making a whole mod: work the way it worked before

Skyforge's agent tools come from a mod built mostly by an agent (a whole island city, its people, quests and own
assets, in Skyforge's sister editor for New Vegas). What made that work:

1. **Agree the plan in words first, and keep it in a file.** Ask the agent to write the plan (places, people, quests,
   what you get) and to build only what's in it; where it's silent, it asks you, with its pick first. Keep your answers
   in a decisions file as you give them.
2. **Pictures before and after.** Ask for a plan picture of a place before it's furnished or a town before it's built,
   and again after; choose from pictures, not descriptions.
3. **One part at a time, one Undo each.** A house, a tomb, a quest, a road: each its own step you can take back.
4. **Check after every part.** Plan picture, floating things, the plugin's checks; then look in the window yourself.
5. **Keep your own reports.** What you see wrong in the game, in your words, in a file the agent reads before the next
   session; an item is done when you've seen it fixed in the game, not when a check passes.
6. **Save points.** Quest steps that name things placed since the last Save need a Save first: the agent asks.

What a whole world built by an agent in Skyforge added:

7. **Say where things meet.** Tell the agent where a town meets its road (the road's end, the bridge, the shore). A
   town placed by the shape of the land alone can end up on the mountainside above its road.
8. **Look from eye level, not only from above.** Plan pictures show the layout; flat or broken ground, cliffs and
   steps only show when you stand in it. Ask for views from the ground, and fly round it yourself.
9. **Whole buildings or none.** A door or a flight of steps standing alone means its building didn't come in. Ask
   the agent to check each building came in whole, and look for lone doors when you walk through.
10. **The game is the last check.** Skyforge's checks and pictures catch a lot, but the agent can't see the game:
   walk it yourself, and put what you saw in your reports file.

What building a whole province (Black Marsh, 10-11 Dec 2026) added:

11. **Checks for the inside too.** "Nothing floats" is only outside. After an interior, ask for find_holes (openings
   into the void), whether the navmesh reaches the far rooms and not only the first, and whether the doors sit in
   their walls and face where you arrive.
12. **A copied place brings its water.** A new interior, house or dungeon takes its look from a game cell, its water
   level too: one came out with its lower room under water. The agent is told the height (new_interior, build_house
   and build_dungeon say "water"); have it switch water off where the floors are lower.
13. **Leveled enemies stand on a character, never on the list.** A leveled list placed as a person crashed the game as
   its cell loaded. Skyforge refuses it now, and check_plugin names any left from before: the game's way is a
   character whose Template is the list.
14. **Greetings are Hello topics.** After the agent adds a greeting, open the person's Dialogue card: it should be
   under Hello, or it never plays.
15. **Stairs must climb.** A step taller than a person steps (about 18 units) stops the player. Skyforge now gives a
   stair flight in a model it makes (Model Maker, make_model, nifmake) one smooth slope as its collision in place of
   its step blocks; stairs drawn some other way (sloped or gappy treads) aren't found, so still walk every stair.
16. **Made models: closed, and saved before Play.** A rock or wall open at the back shows the void behind it (bury its
   open side or close it); a model imported since the last Save is only in Skyforge's own folder, so the game can't
   see it until you Save. check_plugin says both.

## Long jobs

Distant land (Generate LOD) and other long jobs run inside Skyforge; quitting or restarting Skyforge stops them, and
what they hadn't written yet is lost (Black Marsh: a restart stopped a two-hour run before it wrote the distant
buildings). skyforge_status lists `jobs_running` with the time left, measured from how fast the job is going: don't
restart Skyforge while one runs. File › Quit asks first too.

## Keys after a Save

Things, records and places made since the last Save have stand-in keys (`+R000801`, `+C000802`). Save gives them keys
of the plugin's own; Skyforge remembers which became which, and any later call that still uses an old stand-in reaches
the saved one, with `keys_moved` (or a line in the refusal) saying the new key. Stand-in numbers are never given out
twice, so an old one can't name something new. Agents should still switch to the saved keys once told.

## More than one agent

Run one agent at a time in a Skyforge. Two at once each find the other's steps among theirs: one Undo can hold both
agents' work, and an agent's "take back my last step" can take the other's. For work in parallel, give each its own
copy of Skyforge with a home of its own (the SKYFORGE_HOME setting), each on its own plugin, and bring the plugins
together afterwards.

## What it can't do

It can't save, play, change the load order, Skyrim's settings or Skyforge's own settings, or take back your own
changes (only its own). When it's done, Skyforge asks you **Save the plugin?**: you choose.

## A first prompt to try

> In Skyforge, make a small house outside Riverwood for a hunter called Hilde, with her in it. She asks the player
> to find her brother in a new Nordic tomb nearby; his note and sword are inside. Give the quest a journal, a
> dialogue with a few choices, and voice her lines.

Watch the window as it works. Undo takes back any step; **Changes** lists everything it made.

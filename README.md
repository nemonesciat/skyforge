# Skyforge

An editor for Skyrim Special Edition that works the way the Creation Kit does, with a 3D view, cards for what you
select and tools beyond the CK. Choose your plugins and active file in File › Data (or start a **New plugin**), build
places, people, items, quests and dialogue, **Save** your plugin into Data, and try it in the game with **Play here**.

**Status: test builds.** Please report what goes wrong, and keep backups of plugins you care about.

## Download

Get the latest from [Releases](https://github.com/nemonesciat/skyforge/releases): **Skyforge Setup.exe** (an
installer, no administrator rights) or the **portable** zip (unzip and start Skyforge.exe). Python comes with it.

You need Windows 10 or 11 (64-bit) and Skyrim Special Edition or Anniversary Edition (Linux: see LINUX.md, less
tried). Compiling Papyrus scripts also
needs the Creation Kit (free, from Steam). Windows may say "Windows protected your PC" because the installer isn't
signed: **More info › Run anyway**.

## What's in it

- **Like the Creation Kit:** File › Data picks masters and one active file; Save writes the real `.esp` / `.esl`
  into Data, keeping the previous copy in `backups` and checking the new file before it replaces the old one.
- **Mod Organizer 2:** File › Data can load from an MO2 profile instead of the Data folder: its mods laid over Data
  as MO2 does (plugins, meshes, textures, archives), without MO2 running. A new plugin is saved as a mod of its own,
  switched on in the profile.
- **Extra data folders:** or from Data with folders of your own laid over it in order, as OpenMW's `data=` lines
  (File › Data folders…), to keep mods apart: plugins, loose files and archives read from them, a later folder
  winning. A plugin is saved in the folder it came from, a new one in Data (or in a folder you mark, to keep Data as
  it is). Play here lays the folders into Data for that game and takes them away when it closes.
- **Render Window:** interiors and the open world, people with outfits and faces, snapping, grab, nudge, groups.
- **Cards:** doors, locks, owners, containers, people, lights, scripts and their properties.
- **Records in plain fields** for 110 record types, from weapons to races, perks, quests, dialogue, AI packages
  and scenes; new records, Duplicate, Delete; scripts attached with their properties.
- **Quests and dialogue:** stages, objectives, aliases, fragments compiled with the CK's compiler, the quest flow
  (quests without writing scripts), a person's lines from their card, voices (Windows' speech, a recording, the
  microphone) with lip sync.
- **Places and ground:** new interiors and worldspaces, linked doors, terrain tools, height maps, distant land
  (LOD), navmesh (generated, hand tools, checks), the world's border opened for land beyond it.
- **Play here:** Skyrim starts where you're looking, with your unsaved edits; everything is put back after.
- **Beyond the CK:** Changes panel, Health check, conflicts side by side, load order, cleaning, ESL, Get ready to
  share, and generators (houses, dungeons, towns, furnishing, land).
- **Coding agents:** Claude Code or any agent that speaks MCP (a local model too) can build a mod inside Skyforge
  while you watch, one Undo a step; it never saves or starts the game (Help › Guides).

## Scripting

Tedious jobs can be scripted. `app\cli.py` loads the game with no window and runs one-off commands or a Python job
file, then saves the result into a plugin, in an output folder unless you say `--to-data`:

```
"python\python.exe" "app\cli.py" --plugin StrongerIron.esp --run iron.py
"python\python.exe" "app\cli.py" --plugin MyMod.esp set IronSword DATA.damage=9 "FULL=Old Iron Sword"
```

(`py -3 app\cli.py ...` from source.) It won't run while Skyforge is open on the same folder. To drive the open
window instead, use its HTTP JSON API, or let a coding agent in through Edit › Coding agents (MCP). All three are
explained, with example jobs, in **Help › Guides › Scripting and automation** ([app/web/docs/scripting.md](app/web/docs/scripting.md)).

## Your game is safe

Skyforge never changes the game's own files (Skyrim.esm, the DLC, Creation Club content, the game's archives). It
writes your plugin, and what you ask for (File › Load order and File › Skyrim settings keep a backup of the file they
change; Play here puts back what it changed when the game closes).

## Running from source

With Python 3.10 or newer for Windows: double-click **Start Skyforge.bat**, or `py -3 app\server.py`. It finds Skyrim
in your Steam libraries (or asks), reads it, and opens at http://127.0.0.1:8781/. Standard library only.

Tests: `py -3 tests\run.py` (they read the game's files and never write to them). Building the installer:
[BUILDING.md](BUILDING.md).

Made in the spirit of [Morrowind Workshop](https://github.com/nemonesciat/morrowind-workshop) and
[FOLab](https://github.com/nemonesciat/folab).

## Licence

© 2026 Nemo. Skyforge's own code and documentation are licensed under
[Creative Commons Attribution-NonCommercial 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (CC BY-NC 4.0):
share and change them, with credit, but not for commercial purposes. Mods you make with Skyforge are yours. See
[LICENSE](LICENSE) for the details and the third-party parts (three.js, the Cinzel and Inter fonts) with their own
licences. Not made by or affiliated with Bethesda Softworks; Skyrim is a trademark of Bethesda Softworks / ZeniMax
Media.

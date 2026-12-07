# Trying it in the game

- **Play here** (F5, or right-click): Skyrim starts at the spot you're looking at. Your unsaved edits come too, in a
  test copy (`Skyforge Play.esp`), so you needn't save first. Your plugin isn't touched.
- **Play** (Shift+F5): Skyrim as usual, with your plugin and your unsaved edits on, to load one of your saves.
- **Play here options** › **Start with**: your **Mod Organizer 2** profile, or the game as installed.
  - With a profile, Skyforge lays that profile's mods over the game the way MO2 does (with MO2's own usvfs), so
    MO2 needn't be open. **Program** picks which of the profile's programs starts it: SKSE, the game, or another
    you set up in MO2. Nothing of yours is written: your lists, INIs and Data stay as they are, and what the game
    writes goes to MO2's overwrite folder, as when MO2 starts it.
  - What Skyforge loads for editing (File › Data) is separate: you can work on a plugin with only its masters
    loaded and still play it with your whole mod list.
  - The Play button's tooltip says how it will start, and why not through SKSE when it can't.
- Also in Play here options: a new character or one of your saves. God mode, unseen, no clipping and the hour are
  console lines the card shows you, to type once the game is in (the game runs none by itself at the start).
- **Give it to me**: right-click a record; it lies in front of you when you arrive.
- Without a profile, when Skyrim closes Skyforge puts back Skyrim.ini and plugins.txt and takes the test copy away.
- Skyforge never starts the game by itself.

## When the game crashes

Skyforge watches every game it starts. When the game closes it looks for a crash log, and if the game crashed, a
window says why in plain words:

- **The mesh it crashed on**, when it crashed while loading one: which records use that mesh, from which plugin, and
  how often they're placed. When it's your own plugin's mesh, it says so: look at that mesh first.
- **The plugins named near the crash** (the ones whose records were in use when it happened), the game's own files
  left out.
- **A crash inside an SKSE plugin** (a .dll): it says so, since then the cause isn't in any plugin's records.
- **The whole log**, to read or copy.

The crash log comes from **Crash Logger SSE**, an SKSE plugin (github.com/alandtse/CrashLoggerSSE). Without it a
crashed game leaves no word of why: if Skyrim closes within a minute or so of starting, Skyforge says it most likely
crashed and how to get the logger. A game you closed yourself says nothing.

**World › Play history…** lists the last 30 games started from Skyforge: when, how long each ran and how it ended.
Click a crashed one for its report.

## Find what crashes

When the game crashes with your unsaved changes in and you can't tell which part does it, **World › Find what
crashes…** (or the button in the crash window) narrows it down for you, from where the view looks:

- Your unsaved placed things are split into **kinds** by their base record (MossRock01 to MossRock05 are one kind),
  plus Ground and Navmesh. New records and places always stay in.
- Skyforge starts the game with everything in (it must crash), then with none (it must load), then with half the
  kinds, and halves again, until one kind is left. That kind is loaded alone a second time to be sure.
- A round still running after 90 seconds counts as loading: Skyforge closes the game and goes on. With Crash Logger
  installed, the mesh a crash names is tried first, which saves rounds.
- It asks before it starts, takes about 6 to 12 starts of 2 to 3 minutes, and **Stop** ends it between rounds. Leave
  the game alone while it runs. Nothing is changed: you get the kind's name, then take it out or fix its mesh.
- If two kinds crash only together, or a crash comes and goes, it says so instead of guessing.

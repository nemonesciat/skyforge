# Skyforge (working name)

A Skyrim Special Edition editor in the spirit of
[Morrowind Workshop](https://github.com/nemonesciat/morrowind-workshop) and
[FOLab](https://github.com/nemonesciat/folab): it reads the game's plugins, archives and meshes, lets you change
places, land, items, people and quests in 3D and on a map, and saves your work as a plugin (.esp / .esl) the game
loads like any other mod.

**Status: first draft.** It reads the game and shows it the way the Creation Kit lays it out: File → Data
(choose plugins and the active file), the Object Window, the Cell View, a 3D Render Window and each record's fields.
In the Render Window you can move, rotate, scale, duplicate (Ctrl+D) and delete things, place new ones (drag a
record from the Object Window), undo and redo, and **Save** (Ctrl+S) into the active file in Data, or a new plugin
when there's none. The previous copy of a plugin is kept in `backups/` first. The plan is in `docs/skyforge-plan.md`.

Saving writes into the game's Data folder as the Creation Kit does, but doesn't switch the plugin on: tick it in
your mod manager or the game's launcher.

## Starting it

You need Skyrim Special Edition (Steam; Skyforge finds it in your Steam libraries, or set `SKYFORGE_DATA` to its
Data folder) and Python 3.10 or newer for Windows. Nothing else to install.

Double-click **Start Skyforge.bat**. Skyforge reads the game (about ten seconds) and opens in your browser at
http://127.0.0.1:8781/. Keep the black window open while you work.

Tests: `py -3 tests/run.py` (they read the game's files and never write to them).

## Your game is safe

Skyforge never changes the game's own files (Skyrim.esm, the DLC, Creation Club content, the game's archives). Like
the Creation Kit, it saves your plugin into Data when you press Save, and keeps the previous copy in `backups` first.

## Licence

© 2026 Nemo. Skyforge's own code and documentation are licensed under
[Creative Commons Attribution-NonCommercial 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (CC BY-NC 4.0):
share and change them, with credit, but not for commercial purposes. Mods you make with Skyforge are yours. See
[LICENSE](LICENSE) for the details and the third-party parts (three.js, the Cinzel and Inter fonts) with their own
licences.

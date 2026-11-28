# Skyforge (working name)

A Skyrim Special Edition editor in the spirit of
[Morrowind Workshop](https://github.com/nemonesciat/morrowind-workshop) and
[FOLab](https://github.com/nemonesciat/folab): it reads the game's plugins, archives and meshes, lets you change
places, land, items, people and quests in 3D and on a map, and saves your work as a plugin (.esp / .esl) the game
loads like any other mod.

**Status: first draft, read-only.** It reads the game and shows it the way the Creation Kit lays it out: File → Data
(choose plugins and the active file), the Object Window, the Cell View, a 3D Render Window and each record's fields.
Editing and Save come next. The plan is in `docs/skyforge-plan.md`.

## Starting it

You need Skyrim Special Edition (Steam; Skyforge finds it in your Steam libraries, or set `SKYFORGE_DATA` to its
Data folder) and Python 3.10 or newer for Windows. Nothing else to install.

Double-click **Start Skyforge.bat**. Skyforge reads the game (about ten seconds) and opens in your browser at
http://127.0.0.1:8781/. Keep the black window open while you work.

Tests: `py -3 tests/run.py` (they read the game's files and never write to them).

## Your game is safe

Skyforge never changes the game's own files. Plugins it makes are written to its own `build` folder and only copied
into the game's Data folder when you choose to.

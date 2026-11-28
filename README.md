# Skyforge (working name)

A Skyrim Special Edition editor in the spirit of
[Morrowind Workshop](https://github.com/nemonesciat/morrowind-workshop) and
[FOLab](https://github.com/nemonesciat/folab): it reads the game's plugins, archives and meshes, lets you change
places, land, items, people and quests in 3D and on a map, and saves your work as a plugin (.esp / .esl) the game
loads like any other mod.

**Status: not started.** The plan is in `docs/`.

## Your game is safe

Skyforge never changes the game's own files. Plugins it makes are written to its own `build` folder and only copied
into the game's Data folder when you choose to.

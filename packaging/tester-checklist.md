# Skyforge: what to try on your PC

Skyforge has been tested on one PC: Steam, English game, Windows 11, MO2 without mods. Faked in tests, but not
yet seen on a real PC: the setups below. If yours is one of them, please try its few steps and send back what
you see (a screenshot is best). The log (Skyforge's tray icon › Show log) has the details we need when something goes wrong.

First, every PC: tell us your **Windows version**, **screen size and scaling** (Settings › Display), and the
**game version** (right-click SkyrimSE.exe › Properties › Details).

## Your Documents folder is in OneDrive (or on another drive)

Check: File Explorer › Documents › right-click › Properties: does the location say OneDrive or another drive?
1. File › Skyrim settings: are your own settings there (your resolution, not blanks)?
2. Play here once: does the game start where you chose?

## GOG, Epic or Game Pass copy

1. Does Skyforge find the game by itself, or ask where it is?
2. File › Load order…: is it your real order?
3. Play here (GOG and Epic): does the game start? (Game Pass should say it can't start that copy.)

## A game in another language (German, French, Russian, Polish, Japanese, Chinese…)

1. Object Window: are the names in your language?
2. Russian, Polish, Czech, Japanese or Chinese: rename a sword in your language, Save, and look at it in the
   game. Does the name show correctly?

## A user name with letters outside English (é, ü, ø, Cyrillic…) or spaces

1. Does Skyforge start and load the game?
2. Save a small test plugin. Does it work?

## Mod Organizer 2 with mods installed

1. File › Data › Load from: your MO2 profile. Do your mods' plugins show?
2. Open a place one of your mods changed. Do its changes show?
3. Save a new plugin. Does it appear as its own mod in MO2 (after MO2 refreshes)?

## Vortex

1. Open and Save a plugin that Vortex manages. On Vortex's next deploy, does it ask about an outside change?
   (That's expected. Tell us what it says.)

## No Creation Kit installed

1. Gameplay › Scripts, open a script, Compile: does it say the Creation Kit is needed (not an error)?
2. A line's voice in the Dialogue card: does it say lip sync needs the Creation Kit?

## A small or very large screen (1366x768 laptop, 4K at 200%)

1. Open each menu at the top. Can you reach the last entry?
2. Right-click in a place, then open Tools and Markers. Does everything fit?
3. Open a character sheet and Preferences. Does anything run off the window or get cut off?

## An antivirus other than Windows Security, or Controlled folder access on

1. Does Skyforge start? (Some antiviruses stop a new program the first time.)
2. Save, File › Load order… › Save, File › Skyrim settings › Save: any "wouldn't let Skyforge write" message?

## Portable copy unzipped into Program Files

1. On first start, does it say where it keeps its settings instead?

## New in this build: please try

1. **Distant land no longer crashes the game**: outside, raise or paint some ground (or make land with the Land card),
   Save, **World › Generate LOD**, then Play there: does the game load, and does the land show from far off? If you
   made LOD with an earlier build, generate it again first.
2. **Land past the map's edge**: make land out at sea beyond the world's edge with the Land card; when it says cells
   are out of bounds, click **Let the player go there**, Save, Play: can you walk on it and swim to and from it?
3. **A big dungeon's navmesh**: New dungeon (large), then NavMesh › Generate navmesh: does it make one (several
   pieces), and do followers walk through the whole dungeon in the game?
4. **Painted ground on open sea floor** (Land card or Ground › Paint out at sea, then raise it): Save, Play: does it
   show your textures, not grey dirt?
5. **Scatter** with a brush of 8–32: single plants and tight clumps.
6. **Help › Guides**: three new ones. Anything you looked for and didn't find?
7. **Coding agents with a model on your own PC** (Help › Guides › Making a mod with a coding agent): did it connect?
8. From earlier builds, still untried in the game: Default objects, Duplicate an interior, furniture markers,
   reference flags, Move to another cell, distant buildings and trees.

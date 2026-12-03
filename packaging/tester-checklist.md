# Skyforge: what to try on your PC

Skyforge has been tested on one PC: Steam, English game, Windows 11, MO2 without mods. Faked in tests, but not
yet seen on a real PC: the setups below. If yours is one of them, please try its few steps and send back what
you see (a screenshot is best). The log (Skyforge's tray icon › Show log) has the details we need when something goes wrong.

First, every PC: tell us your **Windows version**, **screen size and scaling** (Settings › Display), and the
**game version** (right-click SkyrimSE.exe › Properties › Details).

## Your Documents folder is in OneDrive (or on another drive)

Check: File Explorer › Documents › right-click › Properties: does the location say OneDrive or another drive?
1. Edit › Skyrim settings: are your own settings there (your resolution, not blanks)?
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

1. View › Scripts, open a script, Compile: does it say the Creation Kit is needed (not an error)?
2. A line's voice in the Dialogue card: does it say lip sync needs the Creation Kit?

## A small or very large screen (1366x768 laptop, 4K at 200%)

1. Open each menu at the top. Can you reach the last entry?
2. Right-click in a place, then open Tools and Markers. Does everything fit?
3. Open a character sheet and Preferences. Does anything run off the window or get cut off?

## An antivirus other than Windows Security, or Controlled folder access on

1. Does Skyforge start? (Some antiviruses stop a new program the first time.)
2. Save, File › Load order… › Save, Edit › Skyrim settings › Save: any "wouldn't let Skyforge write" message?

## Portable copy unzipped into Program Files

1. On first start, does it say where it keeps its settings instead?

## New in this build: please try in the game

These are checked in Skyforge but not yet in Skyrim. Use a test plugin and a save you don't mind.

1. **Reference flags**: select a few things, press - (Batch Action), tick a flag such as "Hidden from local map" or a
   light's "Casts shadows"; Save, Play: does the game do what it says? Untick **Open by default** on a door: closed?
2. **Move to another cell** (Edit menu): move a chest from one interior into another; Save, Play: is it in the new
   place, with what was in it?
3. **A weapon's window**: change a sword's reach, speed or stagger, or its crit effect; Save, Play: does it feel it?
4. **Destructible**: on a misc item or a container, Make it destructible; Save, Play: hit it until it breaks.
5. **Renamed editor IDs**: rename one of the game's records in your plugin (answer "rename it in the plugin");
   Save, Play: does everything that used it still work?
6. **Branching dialogue** from the last build, if you haven't yet: see the Help guides.

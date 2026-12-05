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

1. **Saving after Play through Mod Organizer**: Play (with your MO2 profile chosen), quit the game, then Save in
   Skyforge. Does it save? Does Mod Organizer close by itself shortly after the game? If Save still refuses, the
   message now names the program holding your plugin: send us that message.
2. **Your settings after updating**: install this build over the last one. Are your mouse style, "Up and down the other
   way", theme and panels as you left them?
3. **The loading bar**: does the bottom-left show what it's reading, with a bar (and a thin bar along the top of the 3D
   view) while the game loads?
4. **Find and replace**: Ctrl+F is the small find bar again; Find Text is Ctrl+Alt+F. Replace with "Dialogue lines"
   chosen in Find Text: does it change only dialogue?
5. **Voice an added line**: add a line to one of the game's responses (+ Line), then its ▶: can you give it a voice,
   Save, and hear it in the game?
6. **Scatter inside**: in a cave or ruin, the Ground card's Scatter with What lies here.
7. From earlier builds, still untried in the game: distant land and land past the map's edge, a big dungeon's
   navmesh, Default objects, Duplicate an interior, furniture markers, reference flags, Move to another cell.

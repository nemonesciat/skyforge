# Skyforge

An editor for Skyrim Special Edition that works the way the Creation Kit does: choose your plugin in File › Data,
build places, people, items, quests and dialogue in a 3D view, Save into Data, and try it in the game with Play here.
This is a **test build**: please report what goes wrong, and keep backups of plugins you care about.

## What you need

- Windows 10 or 11 (64-bit)
- Skyrim Special Edition or Anniversary Edition (for example from Steam)
- For compiling Papyrus scripts only: the Creation Kit (free, from Steam)

Everything else comes with Skyforge: no Python or other downloads, and no administrator rights.

## Installing

1. Run **Skyforge Setup.exe**. Windows may say "Windows protected your PC", because the installer isn't signed by a
   company: click **More info**, then **Run anyway**.
2. Choose where to install (the suggested folder is fine) and press **Install**.
3. Start it from the Start menu or the desktop. It opens in a window of its own and reads your game, which takes a
   little while the first time. If it can't find Skyrim by itself, it asks where the game is.

Running the setup again later updates Skyforge and keeps its backups and settings. To remove it, use Windows'
**Installed apps** list; it asks whether to keep the backups.

**Rather not run an installer?** Download the **portable** zip instead, unzip it somewhere you can save files
(Documents or the desktop, not Program Files and not Skyrim's folder), and start **Skyforge.exe** in the unzipped
folder.

## First steps

1. **File › Data**: tick the plugins to load and choose your **active file** (or none, to start a new plugin).
2. Open a place: **Ctrl+K**, the Cell View, or the **World map** (Ctrl+M). Drag records from the Object Window into
   the Render Window; right-click anything for everything you can do with it.
3. **File › Save** (Ctrl+S) writes your plugin into Skyrim's Data folder; the previous copy is kept in Skyforge's
   `backups` folder first. **Play here** (F5) starts Skyrim where you're looking.

The guides on the start card, and **F1** for every key, show the rest.

## Your game is safe

Skyforge never changes the game's own files (Skyrim.esm, the DLC, Creation Club content, the game's archives). It
writes only your plugin, and what you ask for: File › Load order and File › Skyrim settings keep a backup of the
file they change, and Play here puts back everything it changed when the game closes.

## Licence

© 2026 Nemo. Skyforge is licensed under Creative Commons Attribution-NonCommercial 4.0 (CC BY-NC 4.0): share and
change it, with credit, but not for commercial purposes. Mods you make with Skyforge are yours. See LICENSE.txt.
Not made by or affiliated with Bethesda Softworks; Skyrim is a trademark of Bethesda Softworks / ZeniMax Media.

# Your plugin and its files

Everything here is in the **File** menu. Skyforge writes nothing until you save, and never writes the game's own
files (Skyrim.esm, the DLC, Creation Club).

## Loading and saving

- **File › Data…** (Ctrl+O): tick the plugins to load and pick the **active file**, the one your changes go into.
  **Load from** chooses Skyrim's Data folder or a Mod Organizer 2 profile (its mods laid over Data, without MO2
  running). **Data folders…** adds folders of your own read as if they were in Data (another mod's files, a work
  folder), a later folder winning. Give it Mod Organizer 2's folder (or its mods folder) and it offers to load that
  MO2 profile instead: each mod in MO2 is a folder of its own, and only the profile puts them together.
- **New plugin…**: a new, empty plugin (regular .esp or light .esl) with what's loaded as its masters. It's written
  only when you save.
- **Save** (Ctrl+S) writes the active file into Data (or its mod folder through MO2). The previous copy goes to
  Skyforge's **backups** first, and the new file is read back and checked before it replaces the old one. **Save As…**
  (Ctrl+Shift+S) writes it under another name, which becomes the active file.
- **Open recent** loads a plugin you worked on lately, with the masters it had. **Close** goes back to the game and its
  DLC alone (it asks first about unsaved changes).
- **Earlier versions…**: the plugin as it was at each earlier Save. Put one back; the current file is kept too.

## Not losing work

- Unsaved changes are kept in a recovery copy after every change. If Skyforge closes without saving, it offers them
  back when it starts; **Unsaved work…** lists every copy from earlier sessions, to bring back or throw away (thrown
  ones stay in backups for 14 days).
- **Show backups folder** (File menu) opens Skyforge's backups: the earlier copy of a plugin from each Save, and
  earlier settings, load orders, scripts and voices. **Earlier versions…** puts a plugin back from them.
- **Work in progress › Save work in progress…** (Ctrl+Alt+S) keeps the unsaved changes under a name, the plugin left
  as it is; **Open work in progress…** brings them back, here or after a restart, with their last Undo steps (a
  Group stays one step) on top of one that takes the rest away. Unsaved work brought back after a crash does the same.
- **Preferences › Auto-save** saves every few minutes while you work (off unless you switch it on).

## Checking and sharing

- **Check my mod** (F7) looks over your plugin for what would go wrong in the game: missing masters, records left
  identical to the master, links to nothing, names. A row goes to the record.
- **Health check** looks over every loaded plugin: missing or late masters, too many plugins, light plugin ranges,
  deleted navmeshes and references, and records pointing at the wrong thing: placed things whose base is gone or
  isn't something that can be placed, and ground painted with something that isn't a ground texture. Those last
  happen when a master (your own data file, say) is rebuilt and numbers its records differently: put the old master
  back, or its records back at their numbers.
- **Plugin details…**: the author and description the game and mod managers show.
- **Get ready to share…** packs the plugin with its scripts, voices, models and textures into a zip laid out like Data
  (optionally with an archive), with a readme and text for your Nexus page, in Skyforge's own releases folder.
  Save first: it packs what's saved.

## Plugin tools

- **Light plugin (ESL)…** checks whether the plugin can be light (it then takes no full load-order slot) and
  renumbers its forms if it must.
- **Clean plugin…** takes out records identical to their master (ITMs) and undeletes deleted references, as xEdit's
  cleaning does. The old file goes to backups.
- **Update an old mod…** brings a Legendary Edition mod up to Special Edition: its header, meshes and what the new
  game needs.
- **Make patch…** lays every plugin's changes to leveled lists, containers, characters, outfits and form lists
  together, as a bashed patch, into this plugin or a new one.
- **Merge another plugin in…** makes another plugin's records and placed things this plugin's own at the next Save
  (new form IDs, links re-pointed). The other file is never changed.
- **Split plugin…** writes the saved plugin as `<name> - Core.esm` and module plugins, for a FOMOD installer where
  people choose modules to install together. **Suggest** makes a module for each hold your plugin changes (Whiterun,
  Solitude…) and puts each place in its hold's; an interior goes with the place its door opens into. Each group is one
  row (open it with ▸ to change single places); **+ Module** adds one, a click renames it. What more than one module
  needs goes to Core, and you're told.
- **Save a part as its own plugin…** saves some of your plugin as a plugin that stands alone, for a FOMOD option people
  pick one of: tick the places, topics and records, and only what they need comes along (a new chair a house uses, the
  worldspace a cell sits in). No Core: it needs only your plugin's own masters. Two parts that need the same record
  each carry their own copy, so for options installed together use Split. Both write to Skyforge's releases folder;
  your plugin is never changed.
- **Localization**: **Localize…** moves the plugin's texts into STRINGS files beside it, as the game's own plugins
  keep them; **Delocalize…** puts them back inside. **Export translation…** writes the texts to a file a translator
  fills in; **Import translation…** reads it back.

## Files of your own

- **Import › New sound from a file…** makes a sound record from a .wav or .xwm; **New music track from a file…** a
  music track. Save copies the file where the game finds it.
- Models and textures: a record's **Model** field has **Import…** (a .nif and its textures), copied beside the plugin
  at Save.
- **Show in folder** opens the folder holding the active file; **Show Data folder path** says where Skyforge reads
  and writes.

## The rest of the File menu

- **Load order** (Ctrl+Shift+L): the game's plugins.txt, with masters checked as you go and a Sort by masters. The
  old file is backed up before Save. Through a Mod Organizer 2 profile it's that profile's own lists (plugins.txt and
  loadorder.txt, in MO2's format), backed up the same way; close MO2 and the game first. MO2 shows the new order the
  next time it opens. Put back returns the last copy.
- **Load mine after …**: when Save or Play says a plugin loading after yours changes the same ground (the last one to
  change a cell's ground wins in the game), the message's button moves your plugin to just after it, if its masters
  allow, and shows the change before writing it.
- **Skyrim settings…**: Skyrim.ini and SkyrimPrefs.ini in plain words (see its own guide).
- **Export text…** / **Import text…**: the Creation Kit's text round trip (its Export, and the Import it keeps hidden,
  which CKPE shows). Export writes one kind of your plugin's text as a tab-separated table for a spreadsheet:
  dialogue lines, names, descriptions, quest stages' log entries or quest objectives. Change it there, or have it
  translated, and Import reads it back. Its columns are found by name, Skyforge's or the Creation Kit's (FORMID,
  RESPONSE INDEX, RESPONSE TEXT), so a table written by either works. Import shows every change first, the old text
  struck through beside the new, and how many rows it couldn't place; then it changes them all as one Undo.
- **Preferences…**: text size, theme, mouse, camera, auto-save, what the view draws.
- **Quit Skyforge** (Ctrl+Q) closes Skyforge itself, asking first about unsaved changes (the tray icon's Quit does
  the same).

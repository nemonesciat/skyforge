**Skyforge: everything the Creation Kit does, now in Skyforge** 🛠️ (1/4)
Over the last few test builds I went through the CK window by window, menu by menu and hotkey by hotkey, and filled every gap. Latest build: https://github.com/nemonesciat/skyforge/releases/tag/v0.11.0-test34

**Object Window**
- Sortable columns: Count (times placed), Users (records pointing at it), and columns for each kind (value, weight, damage…) with a column chooser
- Wildcard filter (`NorRmSm*Ex`), rename in place (F2), Insert / Delete / F1 keys
- Select several and drag them in at once; drag a record into another record's list (inventory, factions, leveled lists…)
- Delete a master's record; a second Object Window

**Cell View**
- The open cell's objects list: filter, sort, double-click to go to one
- Sortable columns, Loaded at top, follows the Render Window; Duplicate a cell

**Selecting and moving**
- Cut, Paste in place, Move to another cell, Create refs at drop target
- Snap to reference, Raise by 3, Resnap to grid, Reset rotation
- Ghosting, Picking preferences (which kinds a click can pick), select enable children / parent
- Ctrl+L load the selection's cell, Show only the selection (Alt+I)

---

**(2/4) Seeing the world**
- Collision geometry (F4), light radius, wireframe, fog, land, water, trees, grass (coloured as the game does), shadows, current cell only, Show by kind (Alt+V)
- Sky and time of day with the region's real weathers, bright light, Refresh (Alt+F5)
- Top, front, left, isometric and orthographic views; Cycle camera view (Alt+Shift+T)
- Minimap panel, texture use (Alt+U), scene graph, Update lighting and effects (flickering lights, scrolling effects)
- Drag a light's radius, intensity and FOV right in the view

**Placed things (Reference window)**
- Every reference flag in one list (Starts dead, Hidden from local map, Inaccessible, Open by default, Respawns, Don't Havok settle…)
- Edit Base, editor IDs, patrol data, emittance, multibound, attach ref
- Batch Action (the - key): set many references at once, Replace editor IDs
- Make a multibound round the selection

**Physics**
- Run Havok Sim (Alt+H) on the game's own collision
- Starts dead characters fall as ragdolls; Alt+drag a body part; the pose is saved with the character

---

**(3/4) Worlds and navmesh**
- World properties for any worldspace (parent, climate, water, map data, flags…)
- Object Palette (Shift+O): random turn, tilt, scale and sink; Ctrl+Alt+click places
- Region Obliterate; Check models (missing meshes and textures); Update bounds
- Distant trees and objects (LOD), not just terrain
- Water flow maps: paint which way rivers run, how fast, and the pattern size
- NavMesh: make triangles, merge points, swap edges, drop to ground, find / clear cover edges, remove, select by number, hide one, Finalize, Check navmesh, Move selection to separate navmesh
- Pathing tests: Normal, Close point, Safe straight line, Line of sight, Flee / Hide / Cover / Dodge

**Edit, File, Preferences**
- Find Text (Ctrl+Alt+F): every line, book, message and name in the game
- Default Objects, Keys… (your own shortcuts), Group changes into one Undo
- Preferences: look speed, invert, wheel speed, handle size, outdoor range, what loads at start

---

**(4/4) Characters, dialogue and quests**
- Dialogue library: every line by speaker, voice type or quest; Edit player dialogue; play or export the game's voice files
- Export dialogue, scene scripts, relationships; quest voice asset totals; neutral emotion lines
- Record a voice line from the microphone
- Quest aliases table; quest event topics; dialogue and event conditions; Event; text display globals
- Animations window, Camera Paths, Validate forms, Compile Papyrus scripts, Update NPC body tint colours

**Record fields**
- Model, Choose… and Import… (your own .nif and textures) on every kind that has one, alternate textures
- Editor IDs of any record renamed; record header flags
- Weapons (all of DNAM, crits, sounds, templates), destruction data, pick up / put down sounds, entry owners in lists
- Furniture markers, magic effect sounds and counter effects, message buttons, races (skeletons, body data, attacks, biped names, equipment slots), character attacks and packages, projectiles, explosions, hazards, water types

**Not done, on purpose:** deleting the game's own cells, and Upload to Bethesda.net.
Still a test: tell me what breaks, and keep backups of plugins you care about. 🙏

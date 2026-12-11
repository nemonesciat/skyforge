# Large references: detail far away

Skyrim draws things in full detail only in the **5 × 5 cells round you**. Past that, everything turns into its
far-off model (its LOD), and from the next hill a cliff you just climbed can look like a smooth lump.

**Large references** are the game's answer: big things it keeps in full detail out to **11 × 11 cells** (the setting
`uLargeRefLODGridSize`). Skyrim marks its mountains, cliffs, big rocks and tall buildings this way, about three of them
a cell.

## Marking your things

- **World › Large references…** marks your plugin's own things by their size as placed: the largest side of their
  bounds times their scale. Type a size, and **at most** how many a cell (the biggest kept), and it counts what that
  would mark before anything changes.
  - **Mark these** adds them to what's marked.
  - **Only these** marks exactly them (your things under the size are unmarked).
  - **None of mine** unmarks all of your plugin's things.
- **Right-click a placed thing › Large reference** switches it on or off (every selected thing with it).

Each change is one Undo. **Save** writes the list into the world record (its `RNAM` fields), as the Creation Kit does.

## What to mark

- Cliffs, mountain walls, big rocks, giant trees, towers, anything that shapes the skyline: things roughly
  **1,500 units across or more** (Skyrim marked about three quarters of its things that size).
- Not small things: each large reference is drawn in full detail across 121 cells, so marking everything costs frame
  rate. Skyrim keeps it to about 3 a cell; a few more is fine on a fast machine, dozens a cell is not.

## Good to know

- Each plugin lists only its own large references (the things it adds or changes); the game puts every file's list
  together. Skyrim's and the DLC's stay as they are.
- Marking a master's thing (with the right-click) makes your plugin carry it unchanged, as Dawnguard does with the
  Skyrim things it marks. World › Large references… only marks your own things.
- **Only a master's are used.** The game reads large references only from plugins flagged as masters (ESM). A plain
  .esp's list is ignored, so its big things switch to their far versions as close as any others. Save the plugin as a
  master to use them.
- How far they reach is the player's setting, **File › Skyrim settings › Large things drawn in full**
  (`uLargeRefLODGridSize`): 11 cells across by default, up to 15.
- Interiors have no large references: they're a world's.
- The cells each one is listed under come from its bounds, a little generously (checked against Skyrim's own list: the
  same or a cell more for 97 in 100).

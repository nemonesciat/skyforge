# Making a dungeon style of your own

New dungeon builds dungeons from sections of the game's own: rooms and passages it learnt from the game's cells,
with which piece stood across each opening. A **style of your own** is your pieces dropped into those same sections:
each of your pieces stands in for one of the game's, its **twin**. New dungeon lays out a dungeon from the game's
sections (every joint one the game has, checked for gaps) and puts your pieces in where the game's stood. Your style
then shows in New dungeon's **Style** list, marked *(yours)*, and coding agents can build with it (`build_dungeon`).

## The twin rule

A twin must fit exactly where the game piece fits:

- **The same footprint**: its outer edges where the game piece's are (within about 24 units).
- **Its openings in the same places**: a doorway or open side exactly where the game piece has one, the same width,
  and closed where the game piece is closed. An opening the game piece doesn't have leads into nothing.
- **The floor at the same height**: where a person walks on the game piece, they walk at the same height on yours
  (within about 12). Ceilings, vaults and walls in between can be any shape you like: that's where your style is.
- **Collision**: plain collision that people and arrows stop at. Keep it to simple solid shapes; leave tree, plant and
  vine meshes out of a piece (put them in as separate things).

The shape inside those lines is yours: square corbelled vaults instead of barrel vaults, carvings, roots, water.

## The style file

A JSON file in `Data\Skyforge\DungeonStyles\` (ship it with your mod, beside its meshes) or in Skyforge's home folder
under `dungeon-styles\`. Its file name is its id.

```json
{
  "label": "MyMod ruin",
  "from": "nordic",
  "twins": {
    "NorRmSmFloorRaised01": "MyMod_RmSmFloor01",
    "NorRmSmMid01": "MyMod_RmSmCeiling01",
    "NorRmSmWallFront01": "MyMod_RmSmWall01",
    "NorRmSmCorIn01": "MyMod_RmSmCorner01"
  },
  "details": "drop",
  "contents": {
    "swap": {"NorRubblePile04": "MyMod_RubbleMoss01"},
    "drop": ["NorSculptureHead01"]
  },
  "kinds": ["chamber", "passage", "dead end", "boss", "treasure", "burial", "flooded"],
  "skip": [],
  "like": ""
}
```

- **from**: the game's style your pieces twin, as New dungeon names it: `nordic`, `imperial`, `dwemer`,
  `caves\green`, `caves\ice`, `mines`, `riften`, and the DLC's.
- **twins**: game piece → your piece, each by editor ID or record key (`Skyrim.esm:013F81`). Your pieces are records of
  your own (statics), in a plugin or data master loaded with your mod.
- **details**: what to do with a section's other architecture that has no twin (the game's rubble, vines, boulders,
  statues): `drop` (the default), `keep` (the game's own stays), or `need` (a section is used only when each of those
  is twinned, or swapped or dropped by name in **contents**). Some game rooms are built partly from another kit's
  walls (a cave's, a fort's): with `drop` those walls go and leave holes, so `need` is the safe choice once your
  contents list names the rubble and vines. A rock that closed a joint in the game is kept unless you swap or drop it, so the joint can't open.
- **contents**: lights, furniture, containers, doors, people and details swapped for yours or dropped. People are
  swapped by their placed record: `"LvlDraugrMelee1H": "MyMod_LvlCultist"` puts your leveled actor where the game had
  a draugr. What lay on something dropped (a plate on a table, loot on a shelf) goes with it. The rest of the game's
  stays, as New dungeon's Contents says.
- **dress**: decor of your own scattered over the floor a person walks, rule by rule:

  ```json
  "dress": [
    {"base": ["MyMod_Moss01", "MyMod_Moss02"], "where": "wall", "every": 45000, "apart": 150, "scale": [0.8, 1.3]},
    {"base": "MyMod_GlowShrooms01", "where": "corner", "every": 120000,
     "with": [{"base": "MyMod_GlowLight01", "z": 60}]},
    {"base": "MyMod_HangingVines01", "where": "ceiling", "every": 90000, "hang": 0},
    {"base": "critterSpawnFirefly24x7", "where": "open", "every": 450000, "most": 6},
    {"base": "MyMod_LvlCultist", "where": "open", "every": 420000, "apart": 1400, "most": 5}
  ]
  ```

  **where**: `wall` (backed onto one, facing into the room), `corner`, `open` (clear all round), `floor` (anywhere
  dry), `ceiling` (hung from what's overhead, `hang` lower), `water` (standing in the dungeon's water). **every**: one
  per so many square units of such floor (160000, about one a 4 x 4 m room, if left out). **apart**: none of the
  rule's own nearer. **back**: against a wall or in a corner, how far the thing's origin stands from the wall,
  measured (16 if left out; 0 for a panel or plaque whose back is its origin, so it sits flat on the wall). **most**:
  at most so many in the whole place. **with**: things that come along with each, in its
  own frame (a light over a glowing mushroom). Anything placeable goes: statics, lights, critter spawners, leveled
  actors.

## Holes into the void

New dungeon walks every joint with the game's own pieces before it swaps yours in. Your style can still open a hole
the game's rooms didn't have: a cave stretch walled partly by rubble or a root tangle your style drops. So a dungeon
of your own style is walked again once it's built, with your pieces: where it shows the void (a look from where a
person stands that meets nothing, or meets a wall from behind), the game pieces your style left out near it go back.
The result says how many went back (`put_back`) and how many looks still went out (`holes`).

**Find holes** works on any interior, built by hand or not: the agents' `find_holes`, or `GET
/api/dungeon/holes?cell=<key>` (each hole: where the look went out, where it was seen from, the things nearest it).

To make a dungeon again in the same cell (its name, its marker outside and the door that leads to it kept), New
dungeon takes `into`: the interior's key. Everything in it is taken out first; link its door to the one outside
again. `POST /api/dungeon/restyle {cell, style}` lays a style's contents and dress over a dungeon made before you
wrote them. `POST /api/dungeon/against_walls {cell, bases: [editor IDs], back: 0}` sets things already placed right
against the wall behind them (their front is +y): a tablet or banner that stands off the wall moves straight back
until it touches (`apply: false` only says where each would go).
- **kinds**: only sections of these kinds (entrance, boss, treasure, burial, trap, flooded, shaft, passage, dead end,
  chamber). Leave it out for all.
- **skip**: section ids never to use (a layout's rooms name theirs).
- **like**: a cell whose lighting and sound the new place copies; left out, the game style's own.

## Its own way in: the outside

Without more, **Build the outside** (and the agents' `build_outside`) rebuilds the outside of the game cell your
dungeon's entrance came from: for a Nordic twin style, a Nordic barrow front. Give your style its own entrances and it
uses those instead:

```json
"outside": [
  {"name": "ruined",
   "door": {"base": "MyMod_DoorSlab01", "x": 0, "y": 120, "z": 480, "rz": 0},
   "pieces": [{"base": "MyMod_Front01", "x": 0, "y": 0, "z": 480},
              {"base": "MyMod_Terrace01", "x": 0, "y": 0, "z": 320},
              {"base": "MyMod_Stair01", "x": 0, "y": 0, "z": 320}]},
  {"name": "kept", "door": {"base": "MyMod_DoorSlab01", "x": 0, "y": 120, "z": 480}, "pieces": [...]}
]
```

Each entrance is laid out in its own frame: its front facing **south** (-y), z 0 the ground at its foot, turns `rz` in
degrees. The door is a load door (a DOOR record); it is linked to the dungeon's own way in. Build the outside puts the
whole entrance where you say, turned to face where you say, levels the ground under it, clears trees and rocks there,
and links the door, as one Undo. Pick one by name with **entrance** (default: the first); **like** still copies a game
interior's outside instead.



A section is used only when every structure piece in it has a twin, and a dungeon needs enough sections to close up
(every opening ending in a room, a passage or a cap). The game's styles are built from many pieces: Nordic tombs from
about 320, most often 256-unit room tiles (floor, wall, inside and outside corners), halls, stairs and platforms.
Twins of the 15 most used make only about 15 of its 850 sections whole; 40 make about 320. **Check twins** (below)
tells you, for your twins so far, how many sections they make whole and which game piece to twin next to make the
most more whole. Start with a small room set (floor, wall, both corners, ceiling), a hall, a hall end and a doorway,
then follow its list.

## Checking it

In **New dungeon**, pick your style and press **Check twins**. For each twin it compares your piece with the game piece
it stands in for, in their own frames:

- footprint edges,
- the floor's height across the piece,
- each side's openings (where a person could walk out, at knee and chest height),
- collision,

and names what's off and where ("the game piece is open on its north side from -95 to 87; yours is not"). It also
lists names it couldn't find in the files loaded, and the game pieces to twin next.

Agents: `GET /api/dungeon/style_check?style=own:<file name>` (with `piece=` for one twin) through `skyforge_api`.

## Testing it

1. Load your mod's plugin or data master (its pieces' records) in Skyforge.
2. **Check twins** until every twin is ✓.
3. **New dungeon** › your style › **Lay it out**: the preview shows the rooms; **Make**.
4. Walk it in the Render Window: look at every joint, the floor, the ceilings.
5. Link the entrance to the world, **Generate navmesh**, save, and **Play** to walk it in the game.

A test copy of your mod is a good place for the first dungeons: the joints are the game's, but your pieces are new.

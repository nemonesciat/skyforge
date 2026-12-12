# New places and doors

- **New interior…**: an empty room, or styled like one of the game's (a house, an inn, a cave…). Right-click a
  door: **New interior behind this door…** makes the room and links the door both ways.
- **Link to another door…** joins two doors; the card shows where you arrive. **Go to destination** goes through.
- **New worldspace…**: a square of flat land with water, sized and styled as you choose; shape it with the Ground
  card.
- **New world from a picture…** (World menu): a whole land from a greyscale height picture (light is high; a 16-bit
  PNG keeps the most detail). Set its **Size** in cells across (Skyrim's own land is about 119 × 94), a small **Turn**
  to set its north, the **Sea level** (the sea shows blue on the picture as you slide), how high its **Highest** point
  stands and how deep the **Sea floor** goes. **Regions by height** paint each band as a region of Skyrim has it
  (Marsh by the water, Tundra inland, Mountains on the peaks…), and with **Plants and trees** ticked its trees, plants
  and rocks grow there too, in the background. **Click the picture** to pin a town: give it a name and a kind, and it
  gets a map marker there. **Make** is one Undo and opens the world at your first town. Then World › Generate LOD for
  its distant land and map, NavMesh › Navmesh the whole world, and a way in from Skyrim (Door to…). The first time,
  Skyforge offers to fetch **numpy** (a free maths library, from pypi.org, once): with it a big world is made and
  painted in minutes; **Without it** works too, much slower, with one ground texture.
- **Rename…** and **Delete** a place of your own; deleting puts back where its doors led.
- **Furnish this room…** (right-click the floor › Tools, the Tools menu, or Ctrl+Shift+F): fills the room you
  clicked in with what the game puts in that kind of place (an inn, a house, a store…), where the game puts it:
  furniture against the walls or out in the room, chairs at tables, plates and bottles on tables and shelves,
  pelts and candles on the walls. Pick the kind and how full; it's one Undo. **Furnish again** tries another.
  The first time, Skyforge learns from the game's own interiors (**Tools › Learn from the game**, in the background
  at low priority). It runs once per load order and is kept; with a big load order it can take half an hour. The
  bar at the bottom says how far it is and about how long is left.
- **Make it a player home…** (right-click in an interior › Tools, or the Tools menu): as the game's houses are.
  It never resets, so what the player leaves stays; it gets a location of its own marked a player house (spouses can
  move there); it's public with no owner; the biggest bed is the player's (a second for a housecarl if you like) and
  the doors out are the player's. One Undo.
- **New dungeon…** (Tools menu, right-click › Tools, or Ctrl+Shift+U): a new interior joined together from sections
  of the game's own dungeons, only where the game joins those same pieces, each joint checked for gaps. Pick the
  **Style** (Nordic tomb, Imperial fort, Dwemer ruin, cave, ice cave, mine, and the DLC's: the list is what Skyforge
  learnt), the size, and how it should feel: **Sprawl** (one way through, or branching), **Complexity** (big halls or
  many small rooms), **Climb**, **Loot**, **Danger** (a boss chamber at the far end) and **Water**. **Contents**: as
  the game had it, each room furnished, or empty. The preview numbers the rooms by kind; **Make** builds it as one
  Undo and opens it at the entrance, and **Make another dungeon** tries another layout. The first time, Skyforge
  learns the game's dungeons (a minute or two). Then link the entrance door to the world with **Door to…** or
  **Lead to…**, and **Generate navmesh** (a big dungeon's navmesh is cut into several, as the game needs).
  Your own pieces can make a style too, each twinned to a game piece: **Making a dungeon style of your own**.
- **New town…** (Tools menu, right-click › Tools, or Ctrl+Shift+T): a settlement outside laid out as the game's own,
  a street with buildings of one kit facing it and an interior behind each, furnished. **Street › Draw it**: click
  points on the map to draw your own streets (double-click or right-click ends one; draw several for side streets),
  **Sides** puts buildings on both sides or one. A street drawn along the game's own road (brown on the map; a click
  near it goes onto it) builds beside that road and leaves it as it is. After **Preview**, click a building on the map
  to take it out, move it to the other side of the street, or swap it for another. **Make another town** tries
  again; **Populate…** (Ctrl+Shift+X) gives it people. Your own buildings make a kit too: **Town kits of your own**.
- **New house…** (Tools menu, right-click › Tools, or search): one of the game's own houses rebuilt as a new interior
  of your own, with its stairs and floors. Pick the **Style** (the town's kit: Whiterun, Riften, Windhelm, Solitude,
  Markarth…), the **Size** and the **Kind** (home, a noble's house…), then **Choose a house**: the preview shows it
  from above, coloured by floor. **Another house** picks the next one of that size. Tick **Furniture** (the house's own
  things, nothing a quest or a person uses), **Player home** and **Navmesh**; **Make** builds it as one Undo, lit like
  the house it came from, and opens it at the front door. Link that door outside with **Door to…**.

## Cell and world properties

- **Cell properties** (World menu, right-click on empty space, or a cell's right-click in the Cell View): the open
  cell's lighting, water, sound, music, owner, location and flags, as the Creation Kit's Cell window.
- **World properties** (World menu, right-click on the ground outside, or right-click the worldspace list at the top
  of the Cell View): a worldspace's name, its **parent** and what it takes from it (land, LOD, map, water, climate,
  sky), location, encounter zone and flags (small world, can't fast travel, no grass…); on **Climate and water**
  its climate, water, LOD water, music and default heights; on **Map and LOD** the world map's area and camera, its
  place on the parent's map, its bounds and LOD. As the Creation Kit's World Spaces window. Each change is one
  Undo; Save writes the worldspace into your plugin (only the world, none of its cells unless you changed them).
  Works on your own worldspaces too.
- **A worldspace of your own, finished**: the game's map draws your world from its distant land, so give it both.
  World properties › Map and LOD › **Fit to the land** sets the world map's area and camera from your land, and
  **World › Generate LOD** makes its distant land, trees (with Skyrim's own tree pictures) and far-off buildings,
  beside the plugin (trees need the world saved first). Right-click the ground › **Map marker here…** places a map
  marker: its name, its kind (city, cave, fort…), and whether it's on the map from the start or found by coming near.
- **Dragons in a world of your own**: World properties › Map and LOD › **Make max height data** works out how high the
  ground and everything solid on it reach. Dragons fly by it; without it they fly through your mountains. Make it once
  the land and buildings are in, and again after big changes (agents: POST /api/world/flyheight {id: world}).

- **Regions** (Ctrl+Shift+Y): the world's regions (areas with their own weather, sounds and scattered things), their
  outlines on the map and the ground, and Generate objects inside one.
- **Check models…**: your plugin's records whose mesh or texture isn't there, or whose bounds aren't the mesh's, with
  **Update bounds**.
  It also warns about a mesh of your own whose collision is built in a way none of the game's meshes are (its
  compressed collision mesh pointing at a side node instead of the model's root): one such mesh made Skyrim close
  while loading a cell.
- **Update lighting and effects**: the view moves as the game does (smoke, foam and waterfalls scroll, lights flicker).
- **Cell borders**: lines between outside cells.

## Changes over time

A place that changes in stages, the way the game rebuilds and wrecks its own: Tools › Changes over time… (or
right-click › Tools). **New** names a change. Stage 0 is the place as your plugin leaves it; each later stage has what
brings it:
- **When the player comes near** a thing (select it in the Render Window, press **Selected**, say how near), or
  **uses** one (a lever, a chest, a door): the quickest to try.
- **When a quest reaches a stage** (pick the quest, give the stage number).
- **Days after the stage before**: with **Only while away** (on by default) it waits until the player isn't near, so
  nothing pops in before their eyes.

Select things in the Render Window and **Add the selected**, then say for each when it's **here from** and **until**:
scaffolding from stage 1 until stage 2, the new walls from 2 for good, the old rubble from 0 until 1. **See it**
shows the place as it will be at a stage; the bin button **removes** a change. Save writes it as the game does: a
marker for each span of stages, each thing switched by its marker, and small Skyforge scripts that move the stages on
(no Creation Kit needed). Things the game already switches on and off can't join a change; add their own marker
instead.

## Town kits of your own

New town builds from the game's town kits, and from a kit file of your own: put
`Data\Skyforge\TownKits\<name>.json` beside your meshes (or in Skyforge's home folder, `town-kits`). It lists your
buildings with the door each one has. New town lists it at once, with no learning, and lays it out by the same rules
as the game's kits: doors to the street, pads levelled, nothing floating or buried.

```json
{"label": "Swamp village", "spacing": 1400, "gap": 300, "setback": 120, "width": 320,
 "buildings": [
   {"base": "MyHut01", "door": "MyHutDoor01", "door_at": [0, -220, 0, 0], "role": "house", "weight": 2},
   {"base": "MyStiltHut01", "door": "MyHutDoor01", "door_at": [0, -260, 110, 0], "stand": "water",
    "depth": 60, "water_dz": 0},
   {"base": "MyShrine01", "door": "MyDoor02", "door_at": [0, -192, 0, 0], "role": "shrine",
    "inside": {"like": "WhiterunBreezehome", "pieces": [["MyWall01", 0, 128, 0, 0, 0, 0, 1]],
               "door": ["MyDoor02", 0, -120, 0, 180], "arrive": [0, -40, 0, 0]}}],
 "street": [{"base": "MyTotem01", "rate": 0.5, "road": 200}, {"base": "MyBoat01", "water": "float"}],
 "walkway": {"base": "MyWalkway01", "length": 256, "deck": 60}}
```

- **door_at**: where the door stands in the building's own frame (x, y, z, then its turn in degrees). The building's
  front faces -y.
- **role**: house, hall, inn, store, smith or shrine. The first inn and smithy stand nearest the middle.
- **stand**: "water" puts stilt houses in water at least `depth` deep, their origin `water_dz` over the water, with
  no ground levelled. "either" stands on land or water.
- **yards**: things round a building, in its frame.
- **walkway**: a walkway piece laid end to end, at deck height over the water, along every stretch of street that
  runs over water and from each stilt house's door to its street.
- **street** things marked **water** go only where there's water: "float" sits on it (boats), "in" stands in it
  (mooring posts). Everything else stays on dry ground.
- **inside**: an interior of the building's own, with the look of its `like` cell. Without one, the door leads nowhere.

A name your load order hasn't got is listed under the kit, and the rest of the kit still works.

**Stepped temple** (for agents: the `build_temple` tool; the route is `POST /api/temple`) builds a pyramid of
terraces from four of your pieces, each one tile square and one tier tall: an edge block, an outer corner, a stair
block and a top. Every tier is a ring one tile in, so there's a walk round each one. One flight of stairs climbs the
front to the top.

## Copying a place

Right-click an interior in the **Cell View** › **Duplicate…**: a new interior of your own that looks like it, with
everything placed in it as it is now (your unsaved changes too). People stay behind unless you tick **People too**; load
doors come without their links, so right-click one › **Lead to…**. The game's own interiors can be **renamed** the
same way.

## Navmesh

Where people can walk. **View › Show › Navmesh** (N) shows it: green to walk on, gold through doors, blue water.
**NavMesh › Generate navmesh** makes one for the open interior, or the cells round the camera outside (**Generate
navmesh, this cell**: only the one under the camera) (more than
the game's 32,767 triangles: cut into separate navmeshes of the cell, joined at Save); **Edit navmesh**
(Shift+N) picks triangles and corners to move, delete, or mark as door, cover or water. **NavMesh › Check navmesh** lists
what could make people walk wrong: triangles with no area or pointing at nothing, neighbours that don't point back,
links and door triangles that lead nowhere, little islands joined to nothing, corners on top of each other. A click
goes there with the triangles marked (seen through walls). The game's own interiors have a few of these too, so take
them as warnings.

While editing, with **Points** (V), a click picks a corner, **Shift+click** adds one, **Ctrl+click** takes one away (a
drag still moves a corner). Then, as the Creation Kit's navmesh keys (on other letters, since A, Q and S fly here):

- **M** makes a triangle on three picked points (the CK's A).
- **J** joins the picked points into one where they are on average (the CK's Q).
- **X** swaps the edge between two picked triangles (the CK's S).
- **End** drops the picked points, or the corners of the picked triangles, onto what's under them (the CK's F).

The NavMesh menu also has:

- **Find cover edges**: cover along open edges at the foot of walls, as generation does it.
- **Clear cover edges**: takes cover off. Both work on the picked triangles, else the whole navmesh.
- **Select triangle by number…**
- **Pathing test**: click (or right-click, as in the CK) where a walk starts, then where it ends, and the way people
  would take is drawn in gold (red when there's none). **Large** on the card walks it as a large creature, never over
  triangles marked No large creatures. **Ctrl+right-click** with the navmesh shown does it from the picked triangle.
- **Select joined triangles** / **Select the other triangles**: from the picked triangles, all those joined to them,
  or everything not joined (islands and stray pieces), as the Creation Kit's flood fills.
- **Pathing test kind…**: Normal, Close point, Safe straight line, Line of sight, and Flee / Hide / Cover / Dodge.
- **Hide this navmesh** / **Show every navmesh**: in Skyforge's view only, to reach the ones round it.
- **Finalize cell navmeshes**: ties each door that leads somewhere to the triangle under its teleport marker, as the
  Creation Kit's Finalize; Save does it too.
- **Move selection to separate navmesh**: the picked triangles become a navmesh of their own in the cell.
- **Remove cell navmesh…**: an unsaved navmesh is dropped. The game's is replaced by one sunk out of the way, since
  deleting it would break what points at it.

Each change is one Undo.

**Generate navmesh** follows each object's navmesh import option, as the Creation Kit does. You set it on the base
record (Record panel › Record flags) or on one placed thing (its Reference card):

- **Navmesh filter**: the navmesh is made as if the object weren't there.
- **Navmesh bounding box**: its bounds stand in for its shape (the game does this for rubble and many chests).
- **Navmesh ground**: it's walked on, whatever kind of thing it is.

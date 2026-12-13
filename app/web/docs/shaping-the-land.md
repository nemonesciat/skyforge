# Shaping the land

Open an outside cell, then the **Ground** card (**F6**, the toolbar, or **World › Ground brush**).

**Terrain view** (**F8**, View menu) shows the ground as a map from above with slope colours, contour lines, height
bands and the cell grid, and every tool on this page works in it. **Perspective** splits it: the map and the same
spot at an angle side by side. See *The view and its panels › Terrain view*.

- **Raise / Lower** (Ctrl: the other way), **Smooth**, **Flatten** (to where the stroke began).
- **Ramp**: click where it starts, click where it ends: an even slope between, as wide as the brush. (Agents:
  `ramp_ground`, or POST /api/ground/ramp.)
- **Paint** with Skyrim's landscape textures (the eyedropper beside the texture, or Shift+click, takes the one under the brush; right-click › Take the texture here too). **Tint** colours the
  ground.
- **Scatter** places records along the stroke. **What grows here** fills the list with the trees, plants and rocks
  round you, as often as they grow there. Or set **Like** to a region (see below; **This region** is the one the
  ground is in) to scatter as the game does there: see **Scatter like a region**. Its options: **Pattern** (how the
  darts fall), **Size** (from-to: each thing a size at random between the two, 1 = as made; empty = the
  pattern's own), **How thick**, **On meshes** (stand on rocks and cliffs, not only the landscape), **Same level** (see
  below), **Not on each other**, **Steep faces too** (roofs' slopes and cliff sides, up to near upright; off, nothing
  steeper than 55°), and **Group what's scattered**: every stroke's things join one group in the Groups tab, to select,
  hide or take out together; switching it off and on starts a new group.
- **Fill** (Scatter, beside + Picked record; or right-click a thing › Fill it with the scatter list): select a planter,
  a ledge, a table or a stone ring and its whole top gets what's in the list, laid as the brush lays it (Pattern, How
  thick, Not on each other), only on its own faces. One Undo. **Fill: keep off edges** leaves out anything whose base
  would hang over an edge or a step; **Fill: not under the ground** leaves out the parts of the thing that are buried
  (both on; the toast says how many were left out). **Fill: not on** takes words from texture names: type `slab` and
  a road piece's paving stays clear while the dirt beside it is filled (several words with spaces between).
- **Grass records** (GRAS, such as FieldGrass02) aren't placed things in Skyrim: the game grows grass from the
  ground's texture. Skyforge scatters them if you ask, but they may not show in the game: **Paint** a grassy texture,
  or scatter plants (trees, flora, statics) instead.
- **Erosion**: steep ground slumps and hollows deepen, as weather would wear it. **Terrace**: steps of the height
  you set.
- **Noise**: roughs the ground up in three sizes of bump (Ctrl: smooths instead). **Smudge**: drag, and the ground's
  shape goes along with the brush (push a ridge over, drag a valley longer).
- **Copy** and **Stamp**: Copy takes the ground under the brush (any world: a mountain or a gorge of the game's own);
  Stamp lays it down where you click, round that spot's height, turned (**Turn °**) and scaled (**Height %**: 50 half
  as tall, -100 upside down) as you set, blended out over its outer third. Copy in Tamriel, stamp in a world of your own.
  The copy lasts until Skyforge closes.
- **Cliffs**: a click puts the game's cliff pieces on every face under the brush steeper than scree lies (35°), as
  its own mountainsides have them: upright, their face down the slope, sunk about half their height, spaced by their
  length, steepest faces first. They're the cliff pieces already used nearby (snowy ones in snow), else RockCliff03 and
  06. Rock, buildings and roads already there keep their room, so the game's own mountains are left as they are. One
  Undo a click.
- **[ ]** size the brush. Each stroke is one Undo; things standing on the ground move with it (untick "Things on the
  ground move with it" to keep them where they are). A group (Ctrl+G) moves as one piece, so a house and what's on it
  stay together.

## Inside: scatter on the floors

Skyrim's interiors have no ground: a cave or a room's floor is made of meshes, so there is nothing to raise, lower or
paint. Opened inside, the **Ground** card keeps **Scatter** only (the other tools are greyed, saying why), and what
you scatter lands on the room's own floor pieces (cave, dungeon and house meshes), not on walls, shelves or tables.
**What lies here** fills the list with the rubble, stones, bones, mushrooms, hay or scrap that lie on the floors of
the game's interiors built of the same pieces: rock piles and dirt mounds in a cave, rubble in a Nordic ruin, scrap in
a Dwemer one, hay in a house. Patterns, Not on each other, Erase and presets work as outside. Each stroke is one Undo.

## Scatter: Same level

Scatter puts things on the highest surface under the brush, a porch or a balcony too. Tick **Same level** to keep to
the height where you click: click the ground and a balcony above it stays empty; click the balcony and only the balcony
fills. Outside, the height counts from the ground under each spot, so it follows a slope.

## Ground the game hides

The walled cities switch their ground off where street and floor meshes stand in for it (in Whiterun's middle
cells). Skyforge draws that ground **see-through**. You can still walk on it in game, but you won't see it.

To show it: hover over it and press **U**, right-click it (**Show the ground here in game**), or use the
**In game** row on the Ground card. Each quarter of a cell is switched on its own. The street meshes stay, so move
or delete any that sit in the way.

## Height maps

**World › Export height map** saves the 9 x 9 cells round you as a 16-bit greyscale PNG.
**Import height map** puts one back: Skyforge's own go back where they came from; another tool's cover the cells
round you between the heights you give.

## Your first land, step by step

The **Land** card makes ground that looks like a part of Skyrim (the Reach, the pine forest, the tundra…): hills
as rough as the game's, the right textures on the right slopes, the trees and rocks that grow there. It doesn't
sculpt by hand: for that, use the **Ground** card's brushes (the section above).

1. **Go outside.** Open an outdoor place: one of the game's worlds or a worldspace of your own
   (World › New worldspace). The card works on the cells round the camera.
2. **Open the card:** World › Land (Shift+T).
3. **Let it learn, once.** The first time, the **Like** row says *Learning… 43%*: Skyforge measures the game's own land
   region by region. It takes a few minutes, runs in the background, and only happens once for your load order. Keep
   working meanwhile.
4. **Pick a region** in **Like**: the look you want (Reach, Pine forest, Tundra, Snow, Rift, Coast…).
5. **Pick the area.** **Area** sets how many cells a side (start small: 3 x 3 or 5 x 5); the two buttons beside it
   centre it on the camera or let you click a spot on the world map. The little map on the card shows that area from
   above.
6. **Choose what to do** with the three buttons at the top. **Fit** is the safest start: the ground keeps its shape and
   gets the region's roughness, textures and things. **New ground** makes fresh ground in the region's style round
   **Level** (worldspaces of your own only). **Shapes** does nothing but what you draw on the map.
7. **Draw shapes if you want them** on the card's map: pick **Hill**, **Mountain**, **Plateau** or **Lake**, then click
   its middle (drag for its size); pick **Valley**, **River** or **Road**, then click along it and double-click to end.
   A shape's × takes it away.
8. **Tune it:** **Roughness** (1 is the region as the game has it; less is smoother), **Things** (how thick the trees
   and rocks grow; 0 for none), **Seed** (the dice button gives another version of the same idea). **Make** ticks say
   what changes: the **Ground**'s heights, its **Textures**, and the **Things** that grow on it.
9. **Preview** lays it on the view to look at. Fly round it. Nothing is changed yet.
10. **Make** when you like it. It's one Undo (Ctrl+Z) if you don't. Then **Save**.

Tips: start with **Fit** on a small area to see what a region does; things already standing there ride up or down with
the ground, so nothing floats or is buried; bigger areas take longer (the card says how long before it starts).

## Land like a region of Skyrim's

**World › Land** (Shift+T, or right-click › Tools) opens the **Land** card.

- **Like**: a region of the game: Reach, Pine forest, Tundra, Rift, Snow, Coast… The first time, **Learn the game's
  land** measures the game's own ground region by region (a few minutes, in the background, once for your load
  order): how high and steep it is, how rough at every scale, which textures lie on which slopes, and what grows
  there.
- **Area**: the cells round the camera, or pick the middle on the world map. Up to 12 x 12.
- **New ground** (worldspaces of your own) makes fresh ground with the region's look round **Level**. **Fit**
  keeps the ground's shape and gives it the region's roughness, textures and things (the game's worlds too).
  **Shapes** does only what you draw.
- Draw on the card's map: **Hill**, **Mountain**, **Plateau**, **Lake** (click, or drag out the size), **Valley**,
  **River**, **Road** (click along it, double-click to end). Heights come out as you ask: a 1,000 hill stands
  1,000 over the ground round its foot. Low down, rivers and lakes lie under the world's water; up in the hills (well
  above the sea) a lake sits at its shore's lowest point and gives its cell that water, and a river carries water of
  its own: the game's river water laid in squares along its course, stepping down with the ground, so nothing beside
  it floods. Where the ground is kept for what's built on it (a road, a ruin) the river stays dry, and the card says
  for how much of it. Both show as soon as you press **Make**.
- **Erode** (click, or drag out the size): rain over a circle. Drops run downhill, wear gullies where they speed up
  and lay sediment where they slow; ground steeper than scree lies (35°) slumps. **Strength** 1 is a heavy storm
  (the worst gully about 800 deep on a mountainside, most ground well under 150); 0.3 a light one. The gullies are
  painted with the area's own steep-ground texture and the sediment with its flat-ground texture. Detail finer than
  the ground's 128-unit points can't be in the ground itself: rock and cliff pieces give that (see Dress steep slopes).
- **Keep: Ground under buildings and roads** (on by default): houses, walls, streets, roads and ruins keep the ground
  they stand on and the new land is blended in round them; buildings don't move with the ground, so without it a town
  sinks or is buried. A shape drawn right on a town shows less than asked ("hill 400 → 46"): untick Keep to shape
  under the buildings anyway.
- **Walled cities** (Whiterun, Solitude, Windhelm, Markarth, Riften) have worldspaces of their own that only show
  inside their walls; outside them the game shows **Tamriel**. Shape the land round a city from Tamriel: the card
  says when you're in a city's worldspace.
- **Preview** shows it in the view first; **Make** is one Undo. The card says how many things there are before
  and after, and that none float or are buried. Small things already there (plants, rocks, clutter) go up or down
  with the ground under them.
- **Shapes** with **Things** ticked also scatters the region's things on the ground the shapes changed.
- **Land past the map's edge**: the game keeps the player inside a border ("You cannot go that way"). When land you
  make lies beyond it, the card says how many cells are out of bounds and offers **Let the player go there**: a
  border region of your plugin's own round them, with two cells of sea all round and reaching back over the old
  border so the water between can be crossed, as Dawnguard did for Castle Volkihar. One Undo.

## Roads (World › Road along a line…)

**World › Road along a line…** (Shift+U, or right-click › Tools) lays a road the way the game lays its own. Click
**Points**, then points on the ground in the Render Window (Backspace takes the last one back, Esc stops);
**Preview** draws where each piece goes without changing anything; **Lay** lays it, one Undo.

- **Road**: the game's own road pieces, straights where it bends and long ones where it runs straight, overlapping
  and turned a little at a time as the game's are, pitched with the slope, an end piece at each end. The ground is
  brought up or down to just under them, with the cut or fill eased back on each side, so no piece shows its side
  or floats; plants and trees on the stone are taken up, and things standing on ground that moved go with it.
- **Path**: the ground graded and painted as a dirt path (as most of Skyrim's paths are), with stones along it.
- **Stones (old paved road)**: an old Imperial road worn into the ground, made for this road out of single stones:
  uneven flagstones packed close with narrow mud joints, darker and mossy at the joints, a few sunk, cracked or
  chipped, more of them missing towards the edges where the mud and grass take over. There are no pieces, no kerbs
  and no repeating pattern. **Stones kept %** sets how worn it is: 100 as near a town, lower for a road gone to ruin
  (fewer stones, more sunk and mossy). The stones go into one model a cell, made with the road and saved with your
  plugin, each with far versions (a strip of the road's own colour) so the road still shows from a distance. The
  ground is bedded level across under them and painted with dirt that fades out past their edge. Up a slope too steep
  for **Steepest %** the road zigzags on a narrow shelf cut into the face, its faces left steep with rock on them, not
  the whole hillside laid back. Agents give `kind: 'stones'` and `stones: {keep, texture, normal, name}`.
- **Look**: Auto takes what the game's roads near the line are made of: stone, snow, the Reach's dirt or the Rift's.
- **Follow the ground** finds a way between your points round steep slopes, deep water and buildings; off, the road
  goes along the points as you clicked them. **Steepest %** keeps it walkable (20 is about the game's steepest).
  It goes round a ridge rather than gently over it, and finds ways between places a province apart (40 cells and
  more, round long inlets); a road longer than ~30 cells is laid in stretches, and the refusal gives the points of
  the way it found to lay them by.
- **Water**: water no deeper than **Boardwalk depth** is crossed on level boardwalks on posts, as Morthal's are;
  deeper water is gone round. Things in the way that aren't plants (rocks, walls, houses) are named, not moved.
- **Floating kit**: a causeway that floats instead of boardwalks (lashed log bundles, rafts, pontoons). Give the
  start of your pieces' editor IDs (MyMod_Float for MyMod_FloatStraight01, MyMod_FloatBendR10, MyMod_FloatBendL05,
  MyMod_FloatRamp01). Water of any depth is crossed: the pieces go end to end along the line, a bend chosen where it
  bends, each riding the water's own level with a little roll and pitch of its own, so the line looks afloat, and
  the ramp where it meets land. Make your pieces with their middle at the origin, running along +Y, entered at -Y and
  turning the number of degrees in their name to the right (BendR) or left (BendL) over their length; the length is
  read from the piece's bounds. A ...Landing, ...Post or ...Stake piece is left for you to place. Agents give
  `kit.float` as that name or as a list `[{key, length, turn}]`, with `float_roll` and `float_bob`.
- **Paint the verges** (on): the ground beside the road is painted as the game's roads are (measured over 1,008 of
  them): the road's dirt full under it, fading out past its sides unevenly, in tongues and bays that come and go
  along it, thin in places, with gravel in patches where the dirt gives out; further out the ground stays its own.
  The dirt is the ground of the road's look (Reach, Rift or snow dirt where the road is); agents may give
  `verge: {texture, patch}` (landscape texture keys) for a world's own ground, and `seed` for another pattern.
- **Ground kit**: short pieces laid end to end on the ground instead of the game's road pieces: a log (corduroy)
  road, a stone causeway, planks. Give the start of your pieces' editor IDs (MyMod_Logs for MyMod_Logs256,
  MyMod_Logs256b, MyMod_LogsLong, MyMod_LogsEnd01). Each piece runs along the line over its own length, pitched with
  the ground, turned a degree or so at random, and the ground is bedded under it. The longest piece goes where the
  line runs straight; pieces of the same length take turns. The ...End piece goes at each end of the road, facing out.
  Make your pieces with their middle at the origin, running along +Y, their underside on the ground at z 0; length
  and width are read from the bounds. Over water the boardwalks or the floating kit take over. Agents give
  `kit.chain` as that name or as a list `[{key, length, half_width, sink}]`, and `kit.chain_end` (`flip: true` for an
  end that faces in, such as steps up onto a causeway).
- Roads work in Skyrim's own worlds and in worldspaces of your own. People walk them once the cells have a navmesh
  (NavMesh › Generate navmesh).
- **Switchbacks**: a way steeper than **Steepest %** even when gone round zigzags up the hill as it is: each leg
  runs across the hillside where it rises at about that slope (as a road is set out on a real hill), turning back at
  level turns ~640 round (the game turns its roads on level stone pads, RoadCurve90R01, and lays them nearly flat)
  when it strays too far to one side; on gentle ground it heads straight on. Each leg is cut into the hill and banked
  below. A cliff with no way over it at the slope is climbed in switchbacks too, not refused. A hill too steep for
  that (the road would fall far under it) is refused in words. Off: the road goes straight up, cut and filled to the
  slope.
- **Rock on steep faces**: where a cut or bank comes out steeper than ~35 degrees and 160 or more high, the game's
  cliff rocks go on it as on its own road banks: the RockCliff pieces placed near (in their look: snow, pine forest,
  the Reach), else RockCliff03 and 06, upright, their face down the slope, sunk well into it, one row for each
  ~0.7 of a rock's height. The game has no retaining walls by its roads: past 35 degrees its banks are under rock,
  cliff and mountain pieces (88% at 35-40 degrees, 93-98% steeper), and so are these. Along switchbacks always;
  along a whole road with walls (agents: `walls: true`).

## A sloped path (Road along a line › Kind: Bench)

**Bench (ground only)** in the same card shapes the ground and lays nothing: a bench along your points, level
across, as wide as **Bench width** (972, a road piece's), at an even slope from the first point's height to the
last's, cut into the uphill side and banked up on the downhill side, its rims eased back into the ground as wide as
need be to keep the faces gentle. Faces still steeper than the game leaves bare get its cliff rocks (above). Things
standing on ground that moved go with it; road pieces on it are named, since they now go up and down. One Undo.

Agents use `shape_path` (or POST /api/ground/path): `grade` sets the slope from the first point (rise over run, +
up, - down) instead of ending at the last point's height; `from_z` / `to_z` set the heights; `walls: false` for no
rock, `wall` to name the rock piece. A road up a mountainside: shape the bench, then `lay_road` along it with
`follow: false`.

## A river (Road along a line › Kind: River)

**River** carves a riverbed along your points: **River depth** under its banks, **River width** across, the banks
brought down to it, and each cell it crosses given its water (stepping down cell by cell, never uphill, as the game's
highland rivers). It works over the cells the line crosses and one round them, at most 12 x 12: draw a long river in
parts. One Undo.

## Lines you can change later

Every road, path, bench and river you lay is kept as a **line**, listed under **Lines** in the same card:

- **Edit** puts its points back in the view: drag a point, click to add one, Backspace takes the last back; the
  button says **Re-lay**. Re-lay takes the old line back and lays the new one as one Undo (Undo brings the old one
  back).
- **Take back** puts the ground as it was before the line and removes what it placed. One Undo.
- **×** stops keeping it; what it made stays.
- If something else changed what the line made since (a Ground brush stroke over it, a piece moved), Re-lay and Take
  back say so and ask first, since they would undo that too.

Lines are kept per plugin in Skyforge's own folder (lines\<plugin>.json), so they stay editable after Save.

## Scatter like a region

On the Ground card, **Scatter** with **Like** set to a region fills ground with that region's trees, rocks and
plants, the way the game has them there:

- as many a cell as the region has, on each slope (pines thin out on steep ground, what grows on slopes doesn't),
- sized and spaced as there, gathered in groves as there, each standing on its foot: none float, none are buried,
- never under the water, on a road, or inside what already stands there (houses, rocks, ruins, mountain rock).
  What of the region already grows there counts, so the game's own ground is only topped up.

**Area**: **Brush** (drag over the ground), or click for the **Cell**, the **3 x 3** or the **5 x 5** cells round
the click. **How thick**: 1 is as thick as the game has it. Each is one Undo, and what it placed is left selected.

## Dress the whole world (World › Dress the whole world…)

A world made from a height map can be dressed all at once: trees, plants and rocks over every cell, as Scatter does
them, by **bands of height** over the sea. Each band is **Like** a region of the game (Marsh by the water, the Reach on
the hills…), from one height **To** another, thinning out over **Fade** past its ends.

- **Thick**: 1 is as thick as the game's region (Skyrim's hold 25 to 45 things a cell).
- **Wade**: how deep in the water things of that band may stand (0: never in water; 150: reeds in the shallows).
- **Your own**: things of yours instead of a family of the region's, editor IDs with a weight, e.g.
  `MyMod_Tree01 2, MyMod_Tree02 1`: the region's trees give way to these, two of the first for each of the second,
  as many a cell as the region's were, growing where its trees grow. A range names a family of look-alikes, `MyMod_Cypress01-12 3`:
  one choice, each placed one of the twelve at random. Rocks and plants stay the region's unless you
  name some of yours too. (Agents and the route can also give each one a size range, e.g. giants at 2.5 to 3.2, a
  family, and palette_mode "all": the palette stands in for all the region's things, weights being shares of
  everything placed; and `with`: one thing placed at the foot of each of another, a giant tree's roots; `hang`: a
  few hung in each of another's crown, for moss whose model hangs from its origin; `span`: from a tree to the nearest
  other, turned and scaled to reach it, for vines drawn along +x; `place: "water"`: on the water's face where it is as
  deep as said, for lily pads.)
- **Keep clear**: rectangles (x0 y0 x1 y1 in game units) where towns will go. Roads (their textures and road pieces)
  and what you have already placed are kept clear anyway.
- **In water**: a thing never stands deeper than its band wades; when the dressing is done Skyforge counts what
  stands in water and checks none is deeper (GET /api/world/dress/check checks again after hand changes). What floats
  on the water or hangs in the air isn't standing in it, so it isn't counted.
- **Preview** works out a sample of the land and says what the whole world would get, band by band, how long it takes
  and how much the plugin grows. **Dress** then runs (a bar says how far: a few minutes for a large world) and is one
  Undo.

Each thing is a placed thing like any other: select it, move it, delete it, give it properties. A world's dressing is
kept in a file of its own beside your work, not in the unsaved edits, so a world of 300,000 things keeps Undo and the
recovery copy small; what you change by hand is kept in the edits over it. Dressing again replaces the earlier
dressing, your changes to it included (Undo brings it back). Save writes them all into the plugin (about 73 bytes each: 300,000 things add ~21 MB and ~4 s),
and **Generate LOD** after Save gives the trees their distant billboards.

## Distant land, trees and buildings (World › Generate LOD)

Outside, **World › Generate LOD** makes what the game shows far off, for the world you're in:

- **Land**: for a world of your own, all of it; for one of the game's, only the tiles over ground you changed.
- **Trees**: for one of the game's worlds, the distant-tree tiles over trees you added, moved or removed. Each tile
  starts from the game's own, so its other trees stay exactly as they were.
  - Trees placed since your last Save show far off once you've saved (they get their form IDs then).
  - Only kinds of tree the game has a far-off picture for can be drawn.
  - Your plugin must be switched on in **File › Load order** (or, through Mod Organizer 2, in the profile), so its
    trees are numbered as the game will. Generate again if you change your load order.
- **Buildings and rocks**: for one of the game's worlds, the distant-object tiles over things with a far-off model
  (walls, towers, big rocks: statics the game gives a LOD model) that you added, moved or removed. Each tile starts
  from the game's own: what you moved or removed is taken out of it, and what stands there now is put in.
  - Things placed since your last Save count too.
  - Parts of a far-off model that are see-through (leaves, trims) are left out: the game's own distant tiles have none.
  - Close to the player the game hides a cell's distant buildings once the cell itself is loaded, as it does for its own.

The files go beside your plugin as loose files. Files Skyforge didn't make are never written over. Distant trees and
buildings for a world of your own aren't made yet.

## Another texture for your own ground (World › Swap ground texture…)

Ground of your own painted with one of Skyrim's landscape textures can take another at Save, without repainting:
a copy of a texture with its own grass, footsteps or look (a swamp's dirt that grows swamp grass, where Skyrim's own
dirt would grow none). Pick the texture your ground has and the one it should be; it applies to the open world's
ground of your plugin only, and Skyrim's own ground keeps its textures. One Undo; Changes lists each swap under Ground.

## Cracks at cell edges

Skyforge joins your ground's edges to the cells beside it as Skyforge has them loaded. If another mod reshapes a cell
next to yours and Skyforge didn't load that mod, the edges won't meet in the game and you can see through the crack.
Save and Play check every edge of your ground against the neighbour that wins in the load order and name the ones that
don't meet; **Join the edges** in that message moves your edge onto theirs, eased a few points inward (one Undo). Load
the other mod too (File › Data, or your MO2 profile) so Skyforge can see its ground.

Outside a walled city's walls the game shows Tamriel's ground and Tamriel's own road, rocks and walls, not the city
world's. Most of Whiterun's cells use Tamriel's ground: shaping them in the city world changes Tamriel's ground too
when you Save, and Tamriel's own things standing on it are moved with it in the same Undo (the brush moves the
city's copies it draws). Shaping it in Tamriel itself works the same way and shows what the game shows there.

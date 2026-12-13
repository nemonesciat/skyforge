# Placing and changing things

- **Click** selects; **Shift**-click adds, **Ctrl**-click takes away; drag on empty space for a box. The status bar
  names what's selected ("+N more" for the rest).
- **/** (View › Picking…): which kinds of thing a click or a box can pick: switch off buildings to reach the clutter
  on a shelf, or everything but lights. Remembered.
- **Ctrl+Shift+H** ghosts the selection: drawn see-through, clicks go through it to what's behind. **H** hides it;
  **Shift+H** brings back everything hidden or ghosted.
- **Enable parents**: right-click a thing that turns on and off with another › **Select enable parent**; on the parent
  (often a marker: **M** shows markers) **Select enable children** (**Ctrl+1**), or right-click › **Hide enable children**.
- **Alt+R** (Edit › Reset rotation) sets the selection straight.
- **A light's radius**: select one light and a gold ring shows how far it reaches; drag the dot on the ring to change
  it (Shift for single units), one Undo a drag. Right-click › **Light radius…** types it; **Back to the base's radius**
  takes the light's own away. Like the Creation Kit's, this is the placed light's own radius: the base light, and
  every other light made from it, stays as it is. The view now lights each light by its own radius, as the game does.
  **Ctrl+drag** the dot for its **intensity** (up brighter) and **Alt+drag** for its **FOV** (a spotlight's cone), or
  right-click › Light intensity… / Light FOV…; they're kept as the light's own offsets over its base, as the Creation
  Kit keeps them, and the view shows each light as bright as its fade.
- **1 2 3**: move, rotate and scale handles. **G** / **R** grab: move or turn with the mouse; **X Y Z** locks an
  axis, type a number for an exact amount.
- **Arrows** and **PgUp / PgDn** nudge (Shift for bigger steps). **End** drops things onto what's below.
- **Ctrl+D** duplicates, **Del** deletes, **Ctrl+C / Ctrl+V** copies and pastes at the mouse.
- **Place something new**: double-click a record in the **Object Window**, then click where it goes.
- **Object Palette** (**Shift+O**, View › Object Palette), as the Creation Kit's: a list of things to place by hand
  with some variety, such as rocks, plants or clutter. Mark records in the Object Window and click **+** (or drag them on, or
  right-click › Add to Object Palette). Each entry has its own **Turn ±°**, **Tilt ±°**, **Scale** and **Sink** ranges
  and **Lean with slope**; tick the ones to use. **Ctrl+Alt+click** in the view places one of the ticked at random
  under the mouse, one Undo a click; **Place** keeps every click placing until Esc. Palettes are Skyforge's own files,
  not part of your plugin: **New**, and **⋯** to rename, copy or delete one.
- **The shelf** (**I**, View › Shelf): pictures of things to place along the bottom of the view. **Here** shows what
  places like this one hold, by what it's for (furniture, wall hangings, rugs, lights, food…; outside, trees, rocks
  and plants), learnt from the game's own places; **Build** is one kit's building pieces (the pieces made to fit
  together: Nordic tombs, caves, Whiterun interiors…) by what they are: floors, walls, corners, doorways, stairs,
  ceilings. It starts on the kit the open place is built from; the picker beside the tabs changes it. A piece put down
  lines up with the pieces beside it (Line up with pieces in the toolbar), so floors and walls join edge to edge.
  **Everything** is one kind at a time, the most placed first, with a search. Click a picture to have it in hand, or
  drag it into the view; **+3** shows the other records that share its look. Drag the shelf's top edge to make it
  taller.
- **Building a room by hand** (**Alt+B**, Tools › Building brushes, right-click › Tools): the shelf opens on its Build
  tab with the Floor brush on. Every piece is turned and placed as the game's own rooms built with that floor have it,
  and each stroke, with the walls it brings, is one Undo. A see-through square or edge under the mouse shows where the
  brush will land. It works for kits whose walls stand on their floor tiles' edges (Whiterun, Riften and Windhelm
  houses); kits built of whole tiles (Nordic tombs) or without such walls (caves) say so, and their pieces are placed
  by hand. Esc stops a brush.
- **Floor**: drag in the view and squares of the floor piece go down edge to edge, side by side along the way you
  drag; **Shift+drag** fills a rectangle; Ctrl+drag rubs them out. It starts on the floor the game builds the kit's
  rooms with (a Whiterun house's, not Dragonsreach's stone); click another floor in the shelf to paint with it. With
  **Auto walls** ticked the walls and corners follow the outline as you paint or rub out: painting past a wall takes
  it away, the room grows through it.
- **Wall**: drag along the floor's edges to draw walls, inside a room too (those stay when the outline changes);
  Ctrl+drag rubs walls out. **Doorway**: click a wall and it becomes the kit's doorway; click again for the wall.
- **Stairs**: click a square to put the kit's stairs there (R turns them first; a see-through box shows where they go).
  The floor above opens over them.
- **▲ / ▼** (PgUp / PgDn while drawing): the storey you draw on. Upstairs floors are the kit's upstairs floor (in a
  Whiterun house the loft floor, 248 above), and what stands above the storey you're on is hidden while you draw.
- **Walls** puts every missing wall and corner round this storey; **Roof** the kit's roof edges, corners and a
  ceiling over the top storey. Right-click a piece in the shelf › Use for walls / corners / doorways / stairs to use
  your own.
- **Right-click** anything for everything that applies to it: doors (go through, link), people (character
  sheet), containers (contents), and more. **Shift+F** shows your favourite right-click entries.
- **Quick changes** on a placed thing's right-click (Transform and Select): **Turn 90°**, **Turn a random amount** (so
  repeats don't all face alike), **Stand upright** (no tilt, same facing), **Reset scale**, **Settle each onto what's
  below**; **Select all like this** / **Hide all like this** (everything here with the same base), **Select it and
  what's on it** (a table and its plates, to move together), **Place another like it**, **Open its base**, and
  **Copy base editor ID** / **Copy reference form ID** for the console or a script. **Swap with the next like it**
  (**]**, or **Alt+wheel** over the view as in the Creation Kit) gives the selected thing the next record of its
  family in place, drawn at once (RockCliff01, 02…; a wall front through the other wall fronts); **[** goes back. A
  run of swaps is one Undo and **Esc** puts the first one back. **Edit › Swap through the Object Palette** makes them
  step through the current palette's ticked entries instead, as Starfield's Creation Kit can. **Land each piece on its own** and
  **Lean with the ground** are switches for landing after a move: each piece onto what's under it, and tilted to the
  slope. A thing lands by its own foot (a table's feet, a log's underside, a leaned thing's downhill edge; a plant by
  the foot of its stem), however wide it is.
- **Dress it** (right-click a table, shelf, counter or dresser, **Alt+D**, or Tools › Dress it): lays a whole set of
  things the game itself put on the same model in one of its own places (food and tankards, books, wares), then lets
  Havok settle them so nothing floats or springs when the cell loads. One Undo. **Dress again** takes that set off and
  lays another of the game's. A piece already holding things is left alone.
- **Decal brush** (**Shift+B**, Tools menu, right-click › Tools): paints the game's decals (blood, scorch marks, glow,
  painted symbols, shadowmarks) onto walls, floors and the ground, square to the surface. Tick the decals to use in
  its panel (one is picked at random for each), set **Size %**, **Spacing** and **Random turn**, then **Paint**: click
  or drag in the view, one Undo a stroke; **Ctrl+drag** rubs decals out; Esc stops.
- Snapping to the grid, to angles and to scale steps: the toolbar and **View › View settings…**; each can be switched off.
- Several selected turn round their middle (the toolbar's pivot), with the handles, R, or Ctrl+← / Ctrl+→.
- **Groups** (Ctrl+G, the Groups tab): a click on one piece selects the whole group. In the tab each group can be
  renamed, folded open to its pieces (a piece's × takes it out), ungrouped, or **hidden with its eye**: its own hiding,
  apart from H and Shift+H, so showing everything hidden leaves it hidden until its eye is clicked again.
- **Snap to reference** (right-click a thing › **Snap to this one**, or **Shift+Q** then a click): the grid is laid out from that thing, turned as
  it is, so new pieces line up with something standing at an angle (pick a grid size on the toolbar). **Turn like it**
  gives the selection its turn; the status bar says what you're snapping to, its × stops.
- **A placed thing's flags** (its **Reference** card in the Record panel): Persistent and Initially disabled, and the
  ones for its kind, as the Creation Kit lists them: Hidden from local map, Is Full LOD, No respawn, Don't Havok
  Settle, Multibound, a door's Inaccessible and **Open by default**, a light's Casts shadows and Never fades, a
  person's Starts dead…
- **Batch** (**-**, or right-click › Batch): with several things selected, the Reference card changes all of them at
  once. A flag goes only to the selected things that have it (bit for bit, a light's flags aren't a static's).
- **Move to another cell** (Edit menu, right-click): the selection goes into the interior you choose, keeping how its
  pieces stand to each other and their form IDs, so scripts and links still find them. The cell opens with them
  selected, in its middle, ready to place.
- **While moving** (handles or **G**), hold **Shift** to stick to the surface under the mouse (ground, rocks, cliffs,
  walls, tables): it rests on it, turned to match (**T**: kept upright). Hold **V** to snap its nearest corner to a
  vertex near the mouse, **E** to an edge (**O**: its origin instead). The toolbar keeps any of them on
  (**Shift+Tab** for surfaces); View › Snapping and right-click have them too.

## More of the Edit menu

- **Undo / Redo** (Ctrl+Z / Ctrl+Y): one change each. **Group changes** (toolbar, Edit menu): while it's on, what you
  do becomes one Undo when you switch it off.
- **Select all / Select none** (Ctrl+A / Esc); **Cut** (Ctrl+X), **Paste in place** (Ctrl+Shift+V) puts copies where
  the originals stood.
- **Raise by 3** (Alt+G) lifts the selection 3 units (to stop it sinking into the ground); **Resnap to grid** (Alt+K)
  puts it back on the grid and its angles on the angle step.
- **Make a multibound round these**: a room bound round the selection, the things in it drawn as a group by the game.
- **Search and replace…**: one base for another across the place or the plugin (every rock of one kind for another),
  or text in names and descriptions.
- **Keys…**: give menu commands keys of your own. **Coding agents…** and **Agent activity**: see the coding agent
  guide.
- **Prefabs** (B, Tools menu): sets of things to place again in one go, your own (**Save as a prefab…**, Shift+B) and
  ones learnt from the game. **Buildings** lists the game's buildings by style: click one to place it with its
  door, or right-click › **With its inside** to make its interior too, doors linked. **New** (Tools › **New
  building…**) makes one of your own in a style learnt from the game's (the shack so far): drag on the grid for its
  size, pick the door's side and Snow, and it's built and checked closed (walls all round, roof over every part).
  **Again** and the four small pictures give others of the same size, **Random** any size; **Place** puts it in hand
  (one Undo). Sizes the game has no closed example of turn red and aren't built. For an **L**, drag up from just
  above the shape: one column wide gives a narrow wing, two a full one, at the end you start nearest; its corner is one
  of the game's own (right-click › **Take the wing off**). Each wall has a mark on the grid's edge: click it for a
  plain wall, a window or a doorway (a doorway you place replaces the Door setting's). **Homestead** is Hearthfire's
  house, put together by the game's own building rules: the small house, the two-storey main hall, and on each side a
  porch, a longhouse or a tower (click a side to change it; with porches side by side the game's bridge joins their
  decks). **With its inside** (outdoors) also makes its interior as the game has it with those rooms, every outside
  door leading in, **Furnished** with each room's furniture, and the **Cellar** under the main hall (its own interior,
  a trapdoor in the hall leading down); one Undo for all of it. The chips under the plan add Hearthfire's outside
  extras (stables, garden, animal pen, smelter, workbench, grindstone, grain mill), each piece set as high over the
  ground where it lands as it stood in the game. With **Level the ground** ticked (beside Game's / New), a building put
  down outdoors gets the ground levelled under it to its foot and the trees and rocks inside it taken away, one Undo
  with it. **Make a static collection** joins the selected statics into one (fewer draw calls in
  the game); **Merge into one mesh** makes them a mesh of your own; **Take apart** (Ctrl+Shift+B) splits either back.
- **Model Maker…** (Tools menu): a new model made in Skyforge. **Start from** a kind (round hut, lily pads, post,
  plank platform, long house, market stall, drying rack, counter, hatchery) or a kind of your own; its sliders shape
  it (a platform's Rise makes a ramp) and each texture slot takes any texture the game or your plugin has, drawn bigger
  or smaller. It's drawn beside a person for size. **Parts**: several kinds in one model, each moved, turned and
  scaled (a hut on a platform, posts round it); **Dirt at its foot** shades its foot with dirt and damp. The brushes work on the
  finished shape: **Push**, **Pull**, **Smooth**, **Noise**, **Droop** (eaves that sag), **Flatten**, **Grab** (a
  corner, or a soft patch with a radius). **Make it** writes a Skyrim SE mesh with its collision, reads it back to
  check it, and makes a Static record for it, ready to place (one Undo); Save copies the mesh beside your plugin.
  **Keep as a kind of your own** names the parts to start from again in any plugin. To make a made model look less
  alike where it's placed many times, **Vary** it.
- **Spots and lights** (Model Maker and Import a model): choose **Sit**, **Sleep** or **Lean**, then click on the
  model where a person sits, lies or leans; the gold arrow is the way they face (Facing turns it) and the ticks are the
  sides they get on from. **Light** puts the point a light shines from (one a model; its colour and radius are the
  Light record's), and the view lights the model with it. **Glow** marks parts that shine by themselves, such as eyes,
  runes or embers: the surface within Size of the point is painted into a glow map in that colour, at Bright. Each is a
  row with its numbers and **×**. **Record** says what Make it makes: Furniture when there are spots (copied from the
  game's chair, bed or lean marker), a Light when there's a light point (copied from the game's light-spell light), a
  Static otherwise; you can choose another. Esc stops placing.
- **Vary…** (Tools menu, or right-click a thing): variants of a plant, tree or other model, so a forest isn't one tree
  copied. Choose the record; its variants show as tiles, each beside a person for size, turning together. The
  sliders (Bend, Twist, Sway, Taper, Lean, Lumps) are the most of each change: each tile's seed picks how much and
  which way. **Reroll** gives the unlocked tiles new seeds; the lock keeps one; the magnifier opens a tile big so the
  sliders change only that one; **Show the original over each** outlines what it was. Ticked tiles are kept with
  **Keep**: a mesh each in your plugin's Vary folder and a copy of the record using it (named after the family:
  SwampCypress01, 02…), one Undo. Collision: a model's convex solids bend with it; Havok's compressed mesh (most trees,
  every rock) can't be reshaped, so the parts touching it hold still and the rest varies (a rock, solid all over, is
  best varied by turning and scaling it where it's placed). A tile says when it moved a lot, and the foot always stays
  on the ground. **Families** lists what you kept: how often each is placed, **Remake** when the original changed,
  and **×** takes one out (where it's placed, you choose a sibling to stand there instead). The recipes go with your
  plugin beside the meshes, so the families are there next time too.
- **A longer, wider or taller piece**: the game keeps one size per placed thing, so scaling is always even. To
  stretch a piece one way, open it in **Vary** (a building piece gets the **Building piece (stretch)** preset) and set
  **Stretch X / Y / Z** (exact, not seeded), then **Keep**: a new model and record. Its collision is made again as
  boxes fitted to the stretched shape (within a few units; floor tops exact).

## Changing records

- Open a record (an item, a leveled list, a recipe, a container, a character, a potion, a spell, an
  enchantment, a magic effect, an outfit, a form list, a global, a class, a light, a door, furniture…) and the **Record** panel shows its
  fields in words. Each change is one Undo; Save writes it into your plugin.
- To fill a link (a race, an enchantment, a list entry), pick the record in the **Object Window**, then click the
  pin or **Add**.
- **Only when**: conditions on a recipe or a magic effect; click an effect's **if 2** (or **+ if**) for its own.
  Each is a function (the game's own list), what it's given, what it runs on, and a comparison; **or** joins it
  with the next one. Pin a record picked in the Object Window, or a thing selected in the Render Window.
- **Duplicate** (right-click in the Object Window, or the Record panel's button) makes a new record of your own, a
  copy: give it an editor ID and change it. Lists can use it, and you can place it or Give it to me, straight away.
- **New** (the **+** beside the Object Window's filter, right-click in its list, or Edit › New record…) makes a
  record of the kind shown from scratch: it starts as a typical one of the game's (a plain sword, a chair), named
  "New …", so it's one the game reads; change what you like. Quests come from Tools › New quest…; topics and
  responses from a person's Dialogue.
- **Editor ID**: every record's can be changed. For one from the game or another plugin, you're asked whether you
  mean a **new record** with that name or to **rename** it in your plugin (some mods look things up by editor ID).
  In the Object Window, **F2** (or right-click › Rename) renames the record marked in the list, the same way.
- In the Object Window, **Ctrl+click** marks several records and **Shift+click** the ones between; drag one of them
  into the view and they're all placed there, side by side, as one Undo.
- **Lists** (a container's contents, an inventory, a leveled list, keywords, factions, form lists): drag a record from
  the Object Window onto the list to add it; only kinds the list takes are let in.
- **Flags** at the top of a record (Is marker, Obstacle, Has distant LOD, Not playable, Can hold NPC soul…): the
  record's own flags, the ones its kind has.
- **Weapons** have the Creation Kit's whole window: animation type, skill, speed, reach, stagger, range, flags, the
  critical effect, every sound, impact sets, block material and more. **Destruction** (weapons, armour, items,
  activators, furniture, people…): its health and the stages it goes through as it's damaged, each with an explosion,
  debris and a damaged model. **Make it destructible** starts one. Fields marked *unused in Skyrim* (VATS) are left
  over from the engine Fallout shared and change nothing in the game.
- **Furniture markers**: each of the mesh's furniture markers, in order: what it's for (sit, lie down, lean), the
  sides it's entered from, the sides switched off, and a keyword. Which markers are on is the Flags' *Marker N* ticks.
- **Gameplay › Default objects…** (the Creation Kit's Gameplay › Default Objects): the game's default slots (gold,
  lockpick, the player's faction, music, the werewolf spell…), merged over your load order as the game merges them,
  each saying which file set it. Change one and only that slot is yours; a filter at the top finds a slot.
- **Magic effects' sounds**: one row a moment (sheathe / draw, charge, ready, release, concentration loop, on hit)
  with the sound played then.
- **Alternate textures** (under a record's Model, the Creation Kit's Model Data): **Alternate texture** gives one
  shape of the model another texture set, so one mesh can be drawn as several (a banner of each hold, a tinted
  variant); × takes one out. Only that record looks different: the mesh file is untouched.
- **Model** (in the Record panel of statics, items, weapons, armour, doors, furniture, lights…): **Choose…** searches
  every mesh the game and Data have, with a picture; **Import…** takes a .nif from anywhere on your PC: choose it
  together with its .dds textures (Ctrl+click them). Skyforge keeps them and draws them at once, and Save copies them
  into your plugin's folder (meshes under meshes\<plugin>\, textures where the mesh names them). The record's
  bounds are worked out from the new mesh, as the Creation Kit does.
  **Click the path** to type one: a mesh you just imported moves to the path you type (meshes\mymod\books\page.nif),
  any other path must be a mesh the game or Data already has. Enter keeps it, Esc goes back.
- **Cut** (Ctrl+X) and **Paste in place** (Ctrl+Shift+V), as the Creation Kit's: Paste in place puts copies exactly
  where the copied things stood (in another interior, the same spot there).
- The **Object Window**'s list sorts by any column (click its header): **Count** is how many are placed, **Users**
  how many records use it. The filter takes * for anything (NorRmSm*Ex). Over the list: Insert = New, Delete =
  delete (your own records), F1 = Use info.
- The **Preview** under the Object Window shows the picked record turning. Its full-view button (or a double-click on
  it, or View › Bigger preview) opens it in a window of its own, as big as you make it: drag to turn the model, the
  wheel to come closer, double-click to start again. It follows what you pick, and docks like any card; the button
  beside Dock puts it in a window of its own, for another screen.
- The **Cell View** lists the open cell's objects under its cells (outside: the cell under the camera): filter,
  sort, click to select (Ctrl / Shift for more), double-click to go to one, right-click for its menu.
- **Run Havok Sim** (Alt+H, the toolbar, World menu or right-click › Transform), as the Creation Kit's: loose things
  fall and settle on the game's own collision, so they don't spring when the cell loads in the game. With something
  selected only that moves; otherwise everything loose near where you look. What counts as loose is the game's say:
  items whose mesh is a physics object (not statics, furniture or things hung on hooks). **Keep where they lie** saves
  what moved as one Undo, **Put back** (Esc) changes nothing; drag a loose thing to push the others.
- **Revert to the game** (Edit menu, right-click, or the Record panel's button) takes your changes away.
- Changing a character's race or sex: Save makes their face again for the game, as the Creation Kit's Export
  FaceGen does.
- **Companion…** (right-click a person, or the character sheet's **Companion** tab): **Follower** and **Can marry**
  make them one the way the game makes its own: its follower and marriage factions, the player's friendship (the
  game's lines ask for it), the game's followers' behaviour, and a voice those lines take (offered when theirs
  isn't: their own recorded lines then play silent). One Undo. **Relationships** beside it: lovers, family, rivals.
- **Scenes**: open one (a SCEN) and its **Scene** field lists the actors (the quest's aliases), then each phase
  with what happens in it: who **says** which line, who **does** a package, a **timer**. **+ Line** searches for
  the topic, **+ Package** for the package; the arrow opens the rest (phases it runs over, mood, who they look at,
  looping). **+ if** / **+ ends** on a phase: when it starts, when it ends. A scene with scripts keeps its phases.

## Quests without code

Tools › New quest… makes a quest as steps: each one says what moves it on (talk to someone, give them something,
pick up, kill, read, use) and what happens then (journal, objective, give, take, gold, make appear…). Untick **In the
journal** for a quest the player never sees, as the game's own dialogue quests are: a home for a person's own lines.

A Talk or Give step's answer can **branch**: **+ Choice** under it gives the player a choice with its own answer,
and that answer can have choices too. Each answer that ends a branch says what happens: **Moves the quest on**,
**Back to the choices** (the player picks again), or **Ends the talk**. The ▾ beside a choice folds away what follows
it. At least one choice has to move the quest on.

A quest's sheet has an **Event topics** tab, as the Creation Kit's quest window has Misc, Combat, Favors and
Detection: the topics the game raises by itself that this quest answers (Hello, Goodbye, Attack, Normal to alert…),
with how many responses each has. A row opens the topic.


## Finding text and dialogue

**Edit › Find Text…** (Ctrl+Alt+F), as the Creation Kit's: every text the player sees, in one search: names,
descriptions, books, what people say and what the player says, journal entries, objectives, message buttons. Type the
words as they appear (case doesn't matter); join parts with **+** when each must be there in any order
(`bleak + falls`). Narrow it to one kind, click a row to open its record, right-click it for its topic, quest and who
says it. Unsaved changes count: a renamed sword is found by its new name.

**Replace…** in it (or Ctrl+H) replaces what you typed with other text: names, descriptions, a book's text, dialogue
lines, prompts, short names. With a kind chosen in Find Text (Dialogue lines, Books…) only that kind is changed: the
dialog says "Only …", × widens it again. Match case and Whole words are there; it lists every change first, untick
what should stay, and the whole replace is one Undo. Journal text isn't replaced this way: open the stage.

**Ctrl+F** is the browser's own find, for the words on the page or in any window.

**Character › Dialogue library…** is the same window's **Dialogue** tab: only lines, with who says them, what the player
said before, and the quest. Narrow it by **who says it** (the lines kept for them by name, or everything their voice
type says too: most of a person's lines come from their voice type), by **voice** and by **quest**. A line's ▶ plays
the game's own recording; **⋯** exports its voice file (.fuz), plays it in another voice type, gives it a voice of
your own (a recording or Windows' voice, saved at the game's own path), or shows its file names. Switch **They say** to
**The player says** for every topic and prompt the player speaks (the Creation Kit's Edit Player Dialogue). **Export**
writes every line the filters find as a table for voice actors (voice type, file, quest, topic, what the player said,
the line, emotion, notes), as the Creation Kit's Export Dialogue does; it opens in a spreadsheet.
**Many voice files at once**: tick spoken lines (their box, or Ctrl / Shift+click a row; **Tick all**), then **Export
voice files**: one zip laid out as the game's Sound\Voice folders. Nothing ticked exports every line found.

## How dialogue fits together

Dialogue is four kinds of record, one inside the other, as in the Creation Kit:

- **Quest** (QUST): every topic belongs to one. The game's everyday talk lives in quests the player never sees in the
  journal (Whiterun City Dialogue, Generic dialogue…).
- **Branch** (DLBR): a conversation the player can follow, starting at its **Starting topic**. A *top-level* branch
  shows its first line in the list when you talk to someone; the rest are reached from a response that leads there.
- **Topic** (DIAL): one line the player can say (**Player says**) and everything that may be said back. Its
  **Category** tells which kind it is. *Topic* is the player's own choices, always in a branch. *Scene* topics are said
  by a scene. The others (Misc, Combat, Detection, Favors, Service) are the game's **shared topics**: Hello, Idle,
  Goodbye, Attack, Lost track of the player… They have **no branch and no player line**: when the moment comes, the
  game looks through every response of every such topic and says one whose conditions fit (who speaks, where, which
  quest stage). So a Hello topic with 291 responses is normal: one line for each person and place.
- **Response** (INFO): what is said, with its conditions, and the topics it lets the player say next (**Then the player can choose**).

Open any response, topic or branch and the Record panel's **Where it sits** line shows its chain, quest › branch ›
topic › this response, each part a link. A topic opened from one of its responses has that response marked in its
**Responses** list.

Which window does what:
- **Find Text** (Edit) and the **Dialogue library** (Character): find a line by its words, by who says it or by
  quest. A row opens the response.
- **Record panel**: one record's fields, to read and change, with Where it sits at the top.
- **Dialogue views** (World, Ctrl+Shift+D, or **Open the dialogue view** in the Record panel): a quest's branches and
  topics as boxes, with lines from a response to the topics it leads to; add topics and links there. It opens on the
  record you came from. Shared topics are drawn loose, outside any branch, in the view called *Other* (or *All*).

## Seeing more

View › Show, and right-click › View:
- **Collision geometry** (**F4**): every thing's Havok shapes as the game has them, pink where it never moves, orange
  where it can be knocked about. What the player bumps into, and what Run Havok Sim uses.
- **Light radius**: three rings round each light, as far as it reaches (lights with no lamp too).
- **Wireframe**, and **Fog**, **Land**, **Water** and **Placed things** on and off, to see past what's in the way.

## What's in your plugin

The **Changes** tab lists every unsaved change (a click goes to it, its × takes it back). **In the plugin** lists what
the saved file holds: worldspaces, cells with what each places or changes, then records kind by kind. Right-click a
record there › **Take out of the plugin…** to drop it from the file, as the Creation Kit's File Details › Ignore does:
the file is written again (the old one kept in backups, so File › Earlier versions brings it back) and the game is
loaded again. Save your changes first. A record of your own that something still uses can't be taken out until that
something is changed; cells, worlds and topics hold other records and aren't taken out this way.

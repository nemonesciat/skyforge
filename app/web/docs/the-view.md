# The view and its panels

The **View** menu. Most of it is also on right-click (View) and on keys; F1 lists every key.

## Panels

- **Object Window** (every record by kind: find, drag into the view to place, open, duplicate), **Second Object Window**
  (another one with its own kind and filter, to drag between them), **Cell View** (every interior and each world's
  cells, the open cell's things below, with **Visible only** and **Selected only**), **Changes** (every unsaved change, each with a way back) are at the top.
- **Panels** opens any other panel: Record, Scripts, Groups, Health, Find Text, Prefabs, Object Palette, Sky and time,
  Minimap, Agent activity, and the Character and Gameplay windows (Story Manager, Animations, Camera Paths, Dialogue
  views, Skills and perks, Magic, Arms and armour, Check my mod).
- A panel docks left or right, shares a dock as a tab, folds, floats, pops out into a window of its own, or closes:
  its title bar's **⋯** has all of it; drag its title to move it. **Layout › Left dock / Right dock** fold a dock away,
  **Reset layout** puts every panel back where it starts.
- **Shelf** (I): pictures of what suits the open place along the bottom of the view; click one to place it. Its **Build** tab has a kit's floors, walls, corners, doorways and stairs, and brushes to build rooms with them: Floor, Wall, Doorway, Stairs, storeys, Roof (see Placing and changing things).
  **Minimap** (Alt+M): a small map that follows the camera; click to go there.

## Terrain view (F8)

**View › Terrain view** (F8, or right-click › View, outside only) turns the Render Window into a map of the ground
for shaping it: straight down, north up, no perspective, ground drawn 7 cells round the middle. Placed things are
hidden so the ground is all you see. Water is drawn blue, darker where deeper.

The bar over the view switches what's drawn over the ground:

- **Shading**: hills shaded as lit from the north-west.
- **Contours**: a line every 128, 256, 512 or 1,024 units of height (the box beside it); every fourth line darker.
- **Slope**: green flat, yellow walkable, coral steep, red past 35° (where the Ground card's Cliffs puts rock).
- **Heights**: low blue-green to high red-brown, spread over what's on screen, every other step a little lighter.
  Slope and Heights are one or the other.
- **Cells**: the cell grid.
- **Things**: placed things shown, and clickable. Off, nothing can be clicked or boxed by mistake.
- **Perspective**: the view split in two: the map on the left, the same spot at an angle on the right.
- **×** (or F8, or Esc with nothing selected): back to the usual view, over the spot the map was looking at.

Moving round:

- Map: right or middle drag pans, the wheel zooms round the mouse, W A S D pan, Q / E zoom out and in.
- Perspective pane: right drag turns round the spot, the wheel comes closer or goes further.

Working in it: the Ground card's brushes, the Land card, Road along a line (its points can be dragged in the map),
clicks and box select all work in both panes. **Round the camera** on the Land card means round the map's middle.
The move handles show in the Perspective pane only. Every brush stroke and Undo redraws the overlays where the ground
changed. The status bar shows the height, slope and cell under the mouse.

## View settings

**View › View settings…** (also right-click › View):
- **Grid**: on or off (key '), spacing, size, colour, strength, through walls, cell lines. **At the selection**,
  **Turned to it**, or right-click › **Put the grid here** on a floor or wall; **Back to the floor** follows the camera again.
- **Snapping**: move, turn and scale steps (None = off).
- **Distance**: fog on or off, **Fog distance** pushes it further away, **Outside** = how many cells round you are drawn.
- **Camera**: field of view, move, look and wheel speeds.
- **Measure** (Shift+M) and **Axes** are at the top of the View menu.

## What's drawn (View › Show)

- **Markers** (M) shows every kind of marker; its own list switches them by kind: light bulbs, idle and furniture
  markers, patrol and travel, dragon, COC, map and door markers, critter spawns, sounds, trigger and collision boxes,
  water currents, activators, black planes. **Select all / Deselect all** switch them all.
- **Room bounds** (rooms, portals, occlusion planes), **The game's lights** (the place's own lighting instead of an even
  work light: inside, the cell's ambient and directional light, with the parts its lighting template gives, and the
  12 placed lights nearest the camera with their colour, radius and fade; off, the flat editor light for editing),
  **Deleted references** (what your plugin took out, to select and put back), **Effects** (smoke, mist,
  fire), **Navmesh** (N).
- **Draw calls** (in the status bar: how many shapes the game draws where you look), **Collision geometry** (F4: what
  the game collides with, pink fixed, orange movable), **Light radius** (rings), **Wireframe**, **Shadows** (5: the
  sun's, outdoors), **FPS** (beside the draw calls: frames the view drew in the last second, on this PC).
- Every model is drawn with its normal map (the `_n.dds` beside its texture), so carving, cracks and stone edges take
  the light as in the game rather than looking painted on.
- **Placed things**, **Land**, **Water**, **Trees**, **Grass** (grown from the ground's textures as the game does),
  **Fog** each on or off; **Current cell only** draws only the cell under the camera outside.
- **Ghost** (Ctrl+Shift+H) makes the selection see-through and lets clicks pass through it; **Show hidden things**
  (Shift+H) brings back what you hid with H and ghosted things; **Show only the selection** (Alt+I) hides everything
  else until pressed again (it lets go when you open another place); **Show by kind…** (Alt+V) chooses which kinds the
  view draws.

## The camera (View › Camera)

- **Top view** (T), **Front view**, **Left view**, **Isometric view** (Alt+T) look at the selection, or the whole place;
  **Cycle camera view** (Alt+Shift+T) steps through them. **Orthographic** (0) flattens the view.
- **Drop the camera** (Alt+Z) brings it down to just above what's under it; **Load the selection's cell** (Ctrl+L)
  opens the selected thing's cell and centres on it; **Back to the start of this place** (Home). **Close place**
  empties the view and shows the start card (nothing is unloaded or undone; open a place again from Cell View or
  Ctrl+K). **Render Window** switches the 3D view off altogether, for a slow or troubled graphics card.
- **Free camera** (C): the mouse looks round with no button held, W A S D Q E fly, the wheel sets the speed; **Free
  camera through walls** (V while flying) or stop at walls and slide along them.
- **Mouse**: **Skyforge** (right-drag looks, a drag moves the selection), **Creation Kit** (drag slides on the ground,
  Z+drag raises, X+drag / Y+drag move along X / Y (the Creation Kit's C is the free camera here), right-drag turns, Shift + mouse move circles round the selection,
  Space + mouse move slides the camera, Ctrl+click adds to the selection, as the Creation Kit's Render Window),
  **Blender** (middle button circles, Shift+middle slides). The Creation Kit's S + drag (scale) isn't copied: S flies
  the camera here; use the scale handles (3). In every style **Shift+Q** then a click sets the snap reference.
- **Sky and light**: **Sky** (K) the sky, sun and fog of a weather the region has, at the hour set in **Sky and time…**
  (Shift+K, a panel with the hour and the weather); **Bright light** (J) lights everything evenly.

## Weather (World › Weather…)

A window for the game's weathers, with their sky to see them by.

- **Pick** a weather by typing its editor ID (SkyrimClear, SkyrimStormRain…). **Copy** makes a new weather of your own
  from it; change the copy and leave the game's alone.
- **The strip** is that weather's sky through the day: upper sky over the horizon, midnight at both ends. Click it, or
  move the slider, to set the hour.
- **Show it** draws the weather in the Render Window outside: sky, sun, ambient light and fog at that hour, with your
  unsaved changes. It works even where the weather can't come up in the game.
- **Tabs:** Sky colours (each colour for dawn, day, dusk and night), Light (ambient light, image spaces, god rays, sun
  glare), Fog (near and far, day and night), Wind and rain (kind, wind, thunder, lightning colour, rain or snow,
  sounds), Clouds (cloud layer textures). Every change is one Undo.
- **Used in** lists the climates and weather regions that can bring it, with their chances. Click one to open it in
  the Record panel; to use a new weather, add it to a climate's or region's Weathers with a chance.
- The Render Window draws the sky's colours, light and fog; clouds, rain, snow and wind show only in the game.
- The Record panel on a weather has **Open in the Weather window**; so does Sky and time (**Edit this weather…**).

## Snapping (View › Snapping)

**Snap to surfaces** (hold Shift while moving; Shift+Tab keeps it on) rests a moved thing on what's under the mouse;
**Turn to the surface** (T while moving) lets its up follow the slope. **Snap to vertices** (hold V) and **Snap to
edges** (hold E) put its nearest corner on another mesh's; **Snap the origin, not a corner** (O) uses its origin.
**Line up with pieces** joins walls, floors and halls to their neighbours' edges. Grid and angle snapping are on the
toolbar; every kind of snapping can be switched off. Hold **Ctrl** while turning (the handles, R, or the
Creation Kit mouse's right-drag) to turn in the toolbar's angle steps; with angle snapping on, Ctrl turns freely.

## Picking and looking closer

- **Select only markers** (Shift+P): clicks and box select pick only markers, which are shown with it.
- **Select only my plugin's things** (P): clicks and box select pick only what your plugin placed or changed.
- **Selection tint** (View › Show): what's selected glows green over its own look as well as its outline, so it
  stands out in a crowded room (CKPE's Tint Selected Objects). On until switched off.
- **Picking…** (/): which kinds of thing a click or a box can pick (buildings, rocks and plants, lights, markers…).
- **Texture use…** (Alt+U): the textures the open place draws, how many things and triangles use each; a row selects
  the things that use it.
- **Scene graph…**: the selected thing's model block by block (nodes, shapes, shaders and textures, collision).
- **Object Palette** (Shift+O): lists of things to place with some variety (turn, tilt, size, sink, lean with the
  slope); Ctrl+Alt+click in the view places one.
- **Texture report** (right-click a thing): for each of its parts, the texture it uses, where that comes from (a mod
  or an archive), its format and size, what Skyforge sends and what your graphics card made of it. **Copy** it to send
  with a report of something drawn wrong.
- **Decode textures in Skyforge** (View menu): when textures draw solid black (some graphics drivers, often on Linux,
  refuse large or oddly sized compressed textures), Skyforge turns every texture into a plain picture before the
  graphics card sees it. Places open more slowly; remembered.
- **Refresh** (Alt+F5) reads meshes and textures again, for files changed on disk while Skyforge runs. **Full view**
  (F11) folds the docks away.

## Theme

**View › Theme**: Frost (the first), Ember, Nord Stone, Parchment, High Contrast (the easiest to read), or **Your
own…** colours. Text size is in **File › Preferences**.

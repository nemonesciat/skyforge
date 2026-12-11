# Far versions: the switch you don't see

Past the cells round you, Skyrim draws each static as its **far version** (its distant model, or LOD) inside the world's
distant-view tiles. When a far version is a rough lump, you see it change as you walk up to it.

**Make far versions** builds all three far versions (levels 4, 8 and 16) from the static's **own model**, so they keep
what you notice from afar:

- **Its outline**: edges, ledges and overhangs stay where they are. The mesh is simplified so that each point it keeps
  sits where the surfaces round it meet, not on an average that rounds things off.
- **Its look**: the same texture and normal map, at the same scale, and the model's own shading. Every far face takes
  them from the part of the model under it.
- **Its plants**: cut-out leaves can't be drawn far off, so their masses become a few small solid clumps where they grow.
- **Closed**: no far version is left open on a side; any hole the simplifying makes is closed again.

## Making them

- **Record panel**, a static's **Distant models**: **Make from the model**, with how much shape to keep:
  - **Normal**: about 900, 300 and 90 triangles.
  - **High**: twice that, looks most like the model up close.
  - **Light**: fastest to draw.
- **Object Window**, right-click a static (or every marked one) › **Make far versions**.

It's one Undo. The record gets its three distant models and **Has distant LOD**, and **Save** writes the files beside your
plugin (`meshes\<plugin>\far\`). Then **World › Generate LOD** puts them in the distant view.

## Only the big things far off

The game gives far versions only to what shapes the skyline: mountains, big cliffs, buildings. Its ordinary rocks and
boulders fade out near you and are never drawn far off; the crags you see on distant mountains are the ground and a
few big pieces. Do the same: **World › Generate LOD** asks, for a world of your own, how big a thing must be (as placed:
its bounds times its scale) to be drawn at each far level, for example 2,500 at level 4, 4,000 at 8 and 8,000 at 16.
Drawing every small rock far off makes the distant view gigabytes big and slow, for specks in the haze.

## Seeing near versions further out

- Mark your big things as **large references** (World › Large references…): they stay in full detail far beyond the
  cells round you.
- **File › Skyrim settings › Large things drawn in full** sets how far: 11 cells across is the game's own, up to 15.
- Small things still switch where the loaded cells end (5 × 5 round you): that's what their far versions are for.

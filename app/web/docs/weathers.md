# Weathers of your own

A world's weather comes from its **climate** (a list of weathers, each with a chance) or, cell by cell, from its
**regions**. A new world that borrows Skyrim's climate gets just one weather, Skyrim's cloudy haze, every day.

## Make a variant

Open any weather in the Record panel (or right-click one in the Object Window) › **Make a variant…**:

- **Name**: the new weather's editor ID.
- **Tint**: the colour its sky, fog, light, clouds and water turn toward. Each colour keeps its own brightness, so
  mornings still brighten and nights still darken.
- **Amount**: how far they turn.
- **Brightness**: below 100% darker, above lighter.
- **Fog distance**: below 100% the fog comes nearer and thicker.

The sun, stars and glare keep theirs; its rain, clouds, sounds and image spaces come with the copy. One Undo.

## Giving them to a world

1. Make a climate: duplicate one (Object Window › Climate › right-click › Duplicate) and set its **Weathers** list:
   your weathers, each with a chance (the chances add up to 100).
2. **World › World properties** › **Climate**: your climate.
3. **Sky and time** (Shift+K) shows any weather at any hour in the Render Window, to compare.

Regions can give parts of a world weathers of their own (a region's weather list wins over the climate there).

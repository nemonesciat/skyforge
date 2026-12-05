# Skyforge: what to check in the game

Skyforge's tests prove it reads the game's files correctly. They don't prove the game accepts what Skyforge writes.
This list is everything Skyforge writes that nobody has seen working in Skyrim yet. Each line says what to do in
Skyforge and what to look for in the game.

Before 1.0, every line needs a ✅ or a bug report. Use a new plugin of its own (File › New plugin…), and start the
game with **Play** or **Play here** unless the line says otherwise. A screenshot from the game is the best report.

Already seen working in the game, no need to repeat: a new interior with a door, a generated navmesh a follower
walks and uses the door through; Play here through Steam, an MO2 profile's own layers, and MO2 itself; Changes over
time (a days cue, walking up, using a lever); hidden ground in Whiterun.

**★ = check first**: most used, or most likely to be wrong.

## 1. Places and things

- [ ] ★ **Things placed in a game cell** (Riverwood, inside a house): move one, delete one, add one, Save. In the
      game: the moved one is where you left it, the deleted one is gone, the new one stands where you put it.
- [ ] **Reference flags** (the Reference card): set Open by default on a door, Initially disabled on a chair,
      Hidden from local map on a building. In the game: the door is open, the chair isn't there, the local map
      leaves the building out.
- [ ] **Run Havok Sim, Keep**: settle plates and bowls on a table, Keep, Save. In the game: they don't jump or
      roll when the cell loads.
- [ ] ★ **Ragdoll pose**: put a character (e.g. a bandit) in a room, tick Starts dead, Run Havok Sim, Keep, Save.
      In the game: the body lies as it did in Skyforge, not standing and not stretched.
- [ ] **A light's radius, intensity and FOV** (drag the gold handle; Ctrl+drag, Alt+drag): make one small and dim.
      In the game: that light is smaller and dimmer than its neighbours.
- [ ] **Move to another cell** (Edit menu): move a barrel from Riverwood into the Sleeping Giant Inn. In the
      game: it's in the inn and gone from outside.
- [ ] **Patrol data, multibound, emittance**: if you use these in your own work, check they behave as in the CK.

## 2. New places

- [ ] ★ **New house** (Tools › New house…): build one, furnished, with its navmesh, a door from Whiterun. In the
      game: walk in, upstairs, sleep in the bed; a follower follows you round it.
- [ ] ★ **New dungeon** (World › New dungeon…): a Nordic tomb with loot. In the game: no gaps in walls or floors
      you can fall through, the doors work, the containers open, enemies (if added) find their way to you.
- [ ] **Furnish this room**: furnish a new interior. In the game: nothing floats or sinks, nothing stands inside
      another thing, the beds and chairs can be used.
- [ ] **Player home** (right-click in an interior › Tools): make it a home. In the game: things you leave there
      stay; the bed gives the Well Rested bonus.
- [ ] **Duplicate a cell** (Cell View): duplicate an inn. In the game (coc to the copy): it's all there, lit.
- [ ] **New worldspace**: make a small one with a door into it, Save. In the game: you arrive on the ground, the
      ground is drawn (not invisible), water where you set it.

## 3. Ground, water and distance

- [ ] ★ **Ground edits outside** (Ground card): raise a hill and paint a path near Riverwood. In the game: the hill
      and path are there, walkable, no holes at cell edges, nothing nearby floats.
- [ ] **Land card** (World › Land…): make a mountain or a valley in a new worldspace. In the game: as drawn.
- [ ] **Height map import**: export, change in an image program, import. In the game: the new shape.
- [ ] **Scatter**: scatter shrubs and rocks round Riverwood. In the game: none floating, none buried.
- [ ] ★ **Water flow** (World › Water flow…): turn a stretch of the river by Riverwood backwards. In the game: the
      water's ripples run the way you painted.
- [ ] **Generate LOD** (World › Generate LOD): after a hill, a moved tree and a new building, generate terrain, tree
      and object LOD. In the game: seen from far away, the distant hill, trees and building match the close-up ones,
      with no holes or doubles.

## 4. Navmesh

- [ ] ★ **Navmesh outside**: generate round a new building outside Riverwood. In the game: a follower walks round
      it and in through the door; guards walk past it.
- [ ] **Replace a game cell's navmesh**: after adding a building in a game cell, regenerate there. In the game:
      people walk round the building and still reach the next cells.
- [ ] **Separate navmesh** (NavMesh › Move selection to separate navmesh): split one room's navmesh in two. In the
      game: a follower crosses from one part to the other.
- [ ] **Finalize** (NavMesh › Finalize cell navmeshes) after moving a door. In the game: people use the door.

## 5. People

- [ ] ★ **New character** (Duplicate an NPC, change name, race, outfit, face): place them. In the game: their face
      matches the race (no dark face, matching eyes and teeth), the outfit is right.
- [ ] **Face sliders and sculpt**: change a face. In the game: the face looks as it did in Skyforge.
- [ ] **Companion** (Character › Companion…): make one who can follow and marry. In the game: "Follow me, I need
      your help." works; they fight with you; marriage works with the amulet.
- [ ] **Merchant** (Character › Merchant…): make a shopkeeper. In the game: you can trade, they have gold, their
      stock comes back.
- [ ] **AI packages**: give someone a sandbox or sleep package with a schedule. In the game: they follow it.
- [ ] **Attacks and races**: change a race's or character's attack data. In the game: they attack as set.

## 6. Dialogue and voices

- [ ] ★ **A character's own line** (Dialogue card › Add): a line they say. In the game: the line appears, the
      subtitle shows, the conversation ends normally.
- [ ] ★ **Voices**: give a line Windows' voice, then a recording (.wav or the microphone). In the game: you hear
      it, the lips move.
- [ ] **Greeting** (the Dialogue card's Hello): in the game, they greet you with it as you walk by.
- [ ] **Response fragments** (a line's script): give a line a fragment that gives the player gold. In the game:
      choosing the line gives the gold.
- [ ] **Scenes**: edit a scene of your own with two people talking. In the game: they talk in order.

## 7. Quests

- [ ] ★ **Quest flow, a straight quest** (Tools › New quest…): talk to someone, pick up an item, give it back,
      done. In the game: the journal entries, the objective markers, the stage changes, the quest finishing.
- [ ] ★ **Quest flow, a dialogue tree**: a Talk step with choices (one going back, one ending the talk, one moving
      on). In the game: the choices appear, each does what it says.
- [ ] **Stage fragments** (a quest's Stages tab): a stage that adds an item. In the game: setstage gives it.
- [ ] **Quest flow: kill, read, use** steps. In the game: each moves the quest on.
- [ ] **Story Manager** event (a quest started by an event, e.g. changing location). In the game: it starts.

## 8. Records

- [ ] ★ **Your own model** (a record's Model › Import…: a .nif with its textures): put it on a new misc item and a
      new static. In the game: it shows, textured, and its collision lets you walk on or round it.
- [ ] **Alternate textures**: give a placed thing another texture set. In the game: as set.
- [ ] **Weapon fields**: a new sword with its own damage, speed, critical damage and sounds. In the game: it hits
      as set, sounds right, is crafted where its recipe says.
- [ ] **Destruction data**: a breakable object of your own. In the game: it breaks in its stages.
- [ ] **Message buttons**: a message with three buttons from a script. In the game: the buttons show, each does
      its own thing.
- [ ] **Default objects** (Edit › Default objects…): change one (e.g. a default sound). In the game: it changes.
- [ ] **Sound import**: a new sound on an activator. In the game: you hear it.
- [ ] **Deleted record** (a master's record, Delete): in the game, nothing that used it crashes.

## 9. Packaging the mod

- [ ] ★ **Get ready to share** with Archive ticked: install the zip through MO2 (or Vortex) on a clean profile. In
      the game: everything from sections 1 to 8 that the plugin holds works the same from the archive (voices,
      scripts, models, flow maps).
- [ ] **Light plugin (ESL)** (File › Light plugin…): convert the mod (compact it if asked). In the game: everything
      still works, and the load order shows it as FE.
- [ ] **Cleaning** (File › Clean plugin…): clean a plugin with ITMs. In the game: nothing changes.
- [ ] **Translation**: export the strings, translate a few, import, Save localized. In the game (in that
      language): the new names show.

## 10. Play options never seen

- [ ] **Play here with a saved character**: the console lines Skyforge shows (load, coc, the toggles and the hour).
      In the game: you arrive with your character, at that hour, with the toggles on.

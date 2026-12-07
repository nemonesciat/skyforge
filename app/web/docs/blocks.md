# Blocks: scripts without typing

Say what should happen, in blocks: **When** something happens to a thing, **who** did it, **how often**, then what
follows. No Papyrus to write and no Creation Kit needed. Open it from a thing's **Scripts** card (**Blocks**), by
right-clicking a placed thing or person › **Blocks**, or from **Gameplay › Blocks**, which lists everything in your
plugin that has blocks.

## The plainest way the game would

Skyrim does most of this without new scripts, so Blocks does too. What you build becomes one of three things, and the
badge at the top says which:

- **Link · no script.** "When this is used, use that" is how the game's levers, chains, buttons and pressure plates
  work their gates, traps and secret doors: the lever is the gate's **Activate Parent**. The gate (or trap, or
  ambush) already has the game's own script on its base. Blocks sets the link; you'll see it in the Reference card too.
- **Game's own script.** When Bethesda's ready-made script does exactly what you built (set a stage when the player
  walks in, toggle the linked thing, add map markers when a note is read, wake what a trigger box is linked to, set a
  stage when an alias dies), Blocks puts that script on with every property filled in. The Creation Kit shows exactly
  what Bethesda would have used.
- **Skyforge blocks.** Everything else runs on Skyforge's own small scripts, which Save copies beside your plugin. No
  Creation Kit is needed. With the Creation Kit installed you can pick **Engine › Papyrus** instead: the same blocks
  are written as an ordinary script and compiled.

**Problems** says what's missing, and gives advice where the game needs no script at all. For example, a locked door
that opens with a key needs only its **Lock** set to that key: the game opens it for anyone carrying the key.

## Cards inside cards

- A **When** card holds everything that follows it. **If** cards hold what happens when their check passes, and
  their **Else** what happens when it fails. A **Message box** card holds one **Choice** card for each of the message's
  buttons. Cards go as deep as you need.
- Drop a block into a card's body to put it there; the gold line shows where it will land. Drag a card by its head to
  move it with everything inside. **Ctrl+C** / **Ctrl+V** copy a card with everything inside it.
- **▾** folds a card to its head line. The **Path** line names every card down to the one you selected.
- Each change is one Undo.

## Who and how often

- **Who:** the player (the default), anyone, the player and followers, anyone but the player, a person, a faction.
  On a trigger box, "anyone" means a living person, never an arrow or a dead body.
- **How often:** every time, once, or at most a number of times; afterwards nothing, switch the thing off, or delete
  it. **One at a time** ignores the thing while its blocks are still running, so quick clicks can't count twice.

## Things you can say

- **Checks** for an If: stage done, current stage, quest running or completed, dead, item count, global, enabled,
  in a location, location cleared, distance, faction, in combat, keyword, objective shown or done, spell, effect,
  locked, open, level, equipped, time of day, follower, friendship, chance, sneaking, weapon drawn, is the player.
  Each can be turned round ("not").
- **Actions:** stage, objectives, enable, disable, toggle, delete, use, open, close, lock, unlock, give, take, gold,
  move to, sound, message, message box, wait, quest start or stop, scene, factions, friendship, re-think, spells,
  copy here, kill, attack, map marker, block use, globals.

## Make reusable

Ten levers that each open their own gate? Build one, then **Make reusable**: its placed things become gold
**blanks** that each thing fills with its own. Put the reusable blocks on the others from the Scripts card. Changing
the shared blocks on one changes them on all, and each keeps its own fills.

## Examples

- **A lever that raises a portcullis.** On the lever: When used by anyone, Use the portcullis, ticking "only by this
  lever". It becomes a link; no script.
- **Walking in moves the quest on.** On a trigger box: When walked into by the player, once, then switch off; If stage
  10 is done, Stage 15. It becomes the game's own defaultSetStageTrigSCRIPT.
- **A shrine that asks for an offering.** When used by the player: Message box (Offer 100 gold / Leave). Under the
  first choice: If item count of gold is at least 100, Take 100 gold, cast the blessing on the player, show its
  message; Else a message saying there isn't enough.

## Limits

- One thing holds at most 128 rows of blocks, and 16 stacks.
- A thing placed since the last Save has no form ID yet: Save, then point blocks at it.
- Not yet: animations, filling aliases by script, variables of your own, loops.

# Blocks: scripts without typing

Say what should happen, in blocks: **When** something happens to a thing, **who** did it, **how often**, then what
follows. No Papyrus to write and no Creation Kit needed.

## Opening it

- **Right-click** a placed thing or person › **Blocks**.
- A record's or a placed thing's **Scripts** card › **Blocks** (top line of the card).
- A quest's **Aliases**: the **Blocks** button on a reference alias's line. Blocks on an alias belong to the quest:
  they act on whatever fills the alias (its death, being used, being picked up…). This is where the game puts most of a
  quest's own scripts.
- **Where blocks can't go:** a dialogue response, a quest stage, a scene or a package runs its script as *fragments*,
  short pieces of Papyrus at a moment (the line starts or ends, the stage is set). Those are written in the Record
  panel's **Papyrus** card on that record (a response's: *When the line starts* / *When the line ends*), not in
  Blocks, so the Scripts card offers no Blocks button there. Records that don't take scripts at all say so.
- **Gameplay › Blocks**: every thing in your plugin that has blocks (a click goes to it and opens its blocks), then
  your reusable blocks.
- The panel floats over the Render Window, so you can pick things in the world while it's open. **?** opens this guide.

## The plainest way the game would

Skyrim does most of this without new scripts, so Blocks does too. What you build becomes one of three things, and the
badge at the top of the panel says which:

- **Link · no script.** "When this is used, use that" is how the game's levers, chains, buttons and pressure plates
  work their gates, traps and secret doors: the lever is the gate's **Activate Parent**. The gate (or trap, or ambush)
  already carries the game's own script on its base, so nothing more is needed. A **Use** block has **after N s** (a
  delay) and **only by this** (the gate can't be used by hand). Blocks writes the link; the Reference card shows it
  under Activate parents. The game's own levers open in Blocks as such links.
- **Game's own script.** When one of Bethesda's ready-made scripts does exactly what you built, Blocks puts that
  script on with every property filled in, the way the game itself does:
  - **set a stage when the player walks in** (defaultSetStageTrigSCRIPT, on a trigger box);
  - **toggle the linked thing when used** (defaultActivateToggleLinkedRef: a light switch);
  - **map markers when a note is read** (defaultAddMapMarkerOnCloseBookNotAlias);
  - **wake what a trigger box is linked to when the player walks in** (defaultActivateSelf: ambushes);
  - **set a stage when an alias dies** (defaultSetStageOnDeathRefAlias).
  The game's own uses of these scripts open in Blocks too.
- **Skyforge blocks.** Everything else runs on Skyforge's own small scripts, which Save copies beside your plugin.
  **Engine › Skyforge** needs no Creation Kit. With the Creation Kit installed you can pick **Engine › Papyrus**: the
  same blocks are written as an ordinary script (named SF_<your plugin>_<the thing>) and compiled with the Creation
  Kit's compiler. Papyrus is greyed out when the compiler isn't there. **Code** shows the blocks as Papyrus, read only,
  for either engine: a way to learn.

## Problems and advice

**Problems** lists what's missing ("Pick the quest.", "Type the message."); a click goes to the card. While anything
is missing the blocks are kept as Skyforge blocks, so nothing is lost.

**Advice** says where the game needs no script at all, for example:
- a locked door that opens with a key needs only its **Lock** set to that key: the game opens it for anyone carrying
  the key;
- a reward found the first time a chest is opened can simply be put in the chest (not respawning).

A **Message box** is checked against its message's buttons: the game shows the message record's buttons, so the box
needs one choice for each.

## The panel

- **Header:** the thing's name, the badge (Link · no script / Game's own script / Skyforge blocks), **Engine**,
  **Code**, **Problems**, **Take the blocks off** (asks first; one Undo), **Every thing with blocks**, **?**.
- **Path:** the cards from the When down to the one selected; a click selects that card.
- **Palette** (left): **Links**, **Events**, **Actions**, **Checks**, **Flow** (if, message box), with **Search**. Drag
  one into a card, or double-click it to add it to the selected card.
- **Footer:** how many Whens and blocks, how deep the deepest card sits, **Make reusable…**, and how the blocks reach
  the game.

## Cards inside cards

- A **When** card holds everything that follows it. **If** cards hold what happens when their checks pass (**all of
  these** or **any of these**, each check can be turned round with **not**), and **+ Else** adds what happens when they
  fail. A **Message box** card holds one **Choice** card for each button, named by the button's words. Cards go as deep
  as you need; an empty choice reads "empty: does nothing".
- Drop a block into a card's body to put it there; the gold line shows where it will land.
- Drag a card by its **⠿** grip to move it with everything inside it. **Ctrl+C** / **Ctrl+V** copy and paste a card with
  everything inside, **Ctrl+↑** / **Ctrl+↓** move it, **Del** takes it out, **✕** too.
- **▾** folds a card to its head line with a count of what's inside; folding is only how it's shown.
- Each change is one Undo; typing in a field is one Undo when you leave the field. Undo and Redo show in the panel.

## When, who and how often

- **When:** used, walked into, walked out of (trigger boxes), loaded, unloaded, cell attached, hit, opened, closed,
  read, picked up, item put in, item taken out, equipped, reset, a timer in seconds or game hours; for a person also
  death, dying, combat start and end, bleedout, location change; for a magic effect, effect start and end. Only what
  can happen to the thing is offered.
- **By:** the player (the default), anyone, the player and followers, anyone but the player, a person, a faction. On a
  trigger box, "anyone" means a living person, never an arrow or a dead body.
- **How often:** every time, once, or at most N times. **Afterwards:** stays, switched off, or deleted. **One at a
  time:** while its blocks are still running (a wait, a message box) the thing ignores being used again, so quick clicks
  can't count twice.

## Fields

- A **thing**: this thing, the player, who did it, linked thing, linked thing by keyword…, or the thing selected in
  the Render Window (📍).
- A **record** (a quest, an item, a sound, a message…): picked from a search of that kind.
- Numbers, text, ticks and comparisons (= ≠ > ≥ < ≤).

## Checks and actions

- **Checks** for an If: stage done, current stage, quest running, quest completed, dead, item count, global, enabled,
  in location, location cleared, distance, in faction, in combat, keyword, objective shown, objective done, has spell,
  has effect, locked, open, level, equipped, time of day, follower, friendship, chance (%), sneaking, weapon drawn, is
  the player.
- **Actions:** stage, objective shown / done / failed, enable, disable, toggle, delete, use, open, close, lock, unlock,
  give, take, gold, move to, sound, message (a corner notice), message box, wait, quest start, quest stop, scene,
  faction join / leave, friendship, re-think (the person looks again at what to do), spell cast / add / remove, copy
  here, kill, attack, map marker, block use, global set / add.

## Make reusable

Ten levers that each open their own gate? Build the blocks once, then **Make reusable…** and give them a name: their
placed things become gold dashed **blanks**, and each thing fills its own. The line under the Path shows the reusable
blocks' name, how many things have them and this thing's fills.

- Put them on another thing from its Scripts card (**Blocks: <name>**) or from **Gameplay › Blocks**; its blanks start
  with the first thing's fills, to change.
- Right-click any field › **Blank: each thing fills it** turns it into a blank; **Not a blank** turns it back.
- Changing the shared blocks on one thing changes them on all, each keeping its own fills: one Undo.
- With Engine › Papyrus, reusable blocks are one script with the blanks as its properties, as the Creation Kit does it.

## What Save writes

- The blocks themselves go into your plugin with the thing: as its Activate Parent links, as the game's script with
  its properties, or as Skyforge's script with the blocks laid out in its properties. The blocks always ride along, so
  they open again exactly as you left them.
- Skyforge's scripts (SkyforgeBlocksRef1, …Actor1, …Alias1, …Effect1) are copied into **Scripts** beside your plugin.
  Every mod made with Skyforge ships the same files, byte for byte, so two such mods never clash. **Get ready to
  share** packs them.
- Engine › Papyrus: the script's source goes into **Source\Scripts** and its compiled .pex into **Scripts**, as the
  Creation Kit does (older copies to backups\scripts first).

## Examples

- **A lever that raises a portcullis.** On the lever: When used by anyone, **Use** the portcullis, **only by this**.
  It becomes a link; no script.
- **Walking in moves the quest on.** On a trigger box: When walked into by the player, once, Afterwards switched off;
  If stage 10 is done, Stage 15. It becomes the game's own defaultSetStageTrigSCRIPT.
- **A shrine that asks for an offering.** When used by the player, one at a time: Message box (its message has two
  buttons: Offer 100 gold / Leave). Under the first Choice: If item count of gold is at least 100, Take 100 gold, cast
  the blessing on the player, Message box with the blessing's message; Else a Message saying there isn't enough.

## Not done yet

- Animations (each model has its own animation names), filling aliases by script, variables of your own, loops other
  than "at most N times", SKSE functions, and blocks on a quest itself (the quest flow covers quests).
- One thing holds at most 128 rows of blocks and 16 Whens; one timer of each kind.
- A thing placed since the last Save has no form ID yet: Save, then point blocks at it.
- Not yet tried in the game: Skyforge's own block scripts are tested by compiling them and saving plugins, not by
  playing.

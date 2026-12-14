# Characters, quests and the game's rules

The **Character** and **Gameplay** menus. A person's own tools are also on their right-click (Character sheet, then
Face, Dialogue, Companion, Merchant).

## A person

- **Character sheet** (right-click a person, or an NPC in the Object Window): a window of tabs for everything about
  them: details, looks, stats, gear, factions, magic, behaviour, talk, keywords, companion, merchant. Each change is one
  Undo. Races and perks have sheets too.
- **Face…**: sliders, head parts and tints, made into the game's FaceGen head at Save, so the face in the game matches.
- **Dialogue**: their lines by topic; add a line or a greeting, give it a voice (Windows' speech, a recording, the
  microphone), with lip sync made at Save.
- **Companion…**: makes them a follower (or someone to marry) as the game's own are: the factions, voice, behaviour
  and friendship the game checks.
- **Merchant…**: what they sell, their chest and their hours.
- **Update NPC body tint colours**: gives every character in your plugin the body colour its face's skin tone makes, so
  body and face match (one Undo).
- **Populate…** (Ctrl+Shift+X): people for a town of your own, a house, an inn or a dungeon, as the game has them
  (households with jobs, homes and beds; a dungeon's enemies and boss). **Race**: as the game's villagers, one race,
  or a mix (`Argonian 85, Dark Elf 10, Imperial 5`): each household is one race; a job with no villager of that race
  is a copy of its villager given the race, with the head, face and voice of one of the game's characters of that race
  (FaceGen made at Save). Races without children (Argonian, Khajiit) get no children. **Outfits**: an outfit for a job
  (`*` for every grown-up), so guards, warriors and hunters wear what you give them. Agents can populate interiors
  Skyforge can't tell the kind of (your own houses) through `POST /api/populate` with `cells`, each `kind` (house,
  inn, store, smith) and the town's `name`.

## Quests and dialogue

- **Tools › New quest…** makes a quest as a flow of steps (talk to someone, give, pick up, kill, read, use) with its
  journal, objectives and dialogue trees with choices, without writing scripts. The quest's sheet shows the flow first,
  then its stages, objectives, aliases, conditions and event topics.
- **Dialogue library…**: every line of the load order by who says it, their voice type and the quest; play the game's
  recording, export it, or voice it yourself. **Export** writes it all as a table.
- **Dialogue views**: a quest's branches and topics, as the Creation Kit draws them.
- **Story Manager**: what starts quests on events (a crime, a change of location, a script).
- **Quest aliases…**: a quest's aliases as one table, sorted by any column.
- **Skills and perks…**: the skill trees and their perks, as the game shows them.
- The Creation Kit's reports: **List neutral emotion dialogue…** (lines nobody gave a feeling), **Quest voice asset
  totals…** (topics, responses and voice files a quest needs), **Export relationship data…** (every relationship, as a
  spreadsheet table), **Export scene scripts…** (scenes written out phase by phase), **Export quest dialogue…** and
  **Quest voice assets…** for the quest shown.

## The game's rules (Gameplay)

- **Game settings…**: the game's settings records (prices, carry weight, timings…) a plugin can change.
- **Default objects…**: gold, lockpicks, the keyword for each kind of thing…, and which plugin set each.
- **Scripts** (Ctrl+Shift+P): read, write and compile Papyrus scripts (see the Scripts guide). **Compile Papyrus
  scripts…**: many at once, each saying how it went.
- **Animations**: the idle animations as the game picks them, a tree of parents and children in order; **Camera Paths**
  the same for kill moves and the like. Right-click moves one.
- **Magic…** (spells, effects and enchantments side by side) and **Arms and armour…** (weapons and armour as tables, to
  compare and change many at once).
- **Validate forms**: the Health check over everything loaded.

### Showing a dialogue choice only when a condition is met

In a Talk or Give step, add a choice and expand **Show only if…** under the answer. Use **Player has item** to check possession without removing anything. Use **Quest flag** to choose an attached script's conditional Boolean, then click True or False to switch the required state. When both are present, both tests must pass. Keep an unconditional fallback answer so the player can leave the conversation.

For example, show “Here is the letter” when the player has the letter and the existing Delivered flag is false. Checking a flag does not set it. Use a Give step for handing over an item and advancing the quest. The flag picker needs readable Papyrus source. The regular condition editor also allows an exact VM name for GetVMQuestVariable when the source is missing.

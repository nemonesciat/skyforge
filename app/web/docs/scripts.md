# Scripts

Papyrus scripts, kept where the Creation Kit keeps them. **Gameplay › Scripts** or **Ctrl+Shift+P**.

## The list

- **Yours** first, then SKSE's and the game's. Filter by name; click one to open it.
- The game's own scripts are read straight out of `Data\Scripts.zip`, so you can read any of them at once.
- **Mods' scripts packed in their archives** are read too: a mod that keeps its sources (`.psc`) inside its BSA, under
  `Source\Scripts` or `Scripts\Source`, shows them in the list marked *archive*, and its fragments open with their
  code. Nothing needs unpacking: saving one writes a loose copy into `Data\Source\Scripts`, which the game and the
  compiler then use instead, and compiling finds the archived sources a script needs.
- **No source anywhere**: many mods ship only the compiled script (`.pex`). Skyforge says where that is (for example
  *in Rigmor.bsa*) and that without the `.psc` it can't show or change the code: ask the mod's author for it, or make
  one from the `.pex` with a Papyrus decompiler and put it in `Data\Source\Scripts`.
- To **compile**, the Creation Kit has to be installed (Steam › Library › Tools), and the game's sources unpacked
  once: the panel offers **Unpack the game's sources** (into `Data\Source\Scripts`; scripts already there are left
  alone).

## Writing one

- **New**: a name and what it extends (ObjectReference for a thing in the world, Actor for a person, Quest…).
- **Ctrl+S** saves the source into `Data\Source\Scripts`. **F7** saves and compiles into `Data\Scripts`.
- An error shows its line: click it to go there.
- Saving over a script, or compiling over a `.pex`, keeps the old one in `backups\scripts` first.

## Attaching one

- Open a record (an item, a person, an activator…) or select a thing in the Render Window: the **Record** panel
  has a **Scripts** card.
- **Add a script by name**; its properties are listed from its source (dimmed until set). Type a number or text,
  tick a box, or pin a record picked in the Object Window (or the thing selected in the Render Window).
- **Auto-fill** (on the card while a property isn't set): each one gets the record whose editor ID is its name,
  when its type takes that kind, as the Creation Kit's Auto-Fill All. Name your properties like the records they
  hold (`MQ101`, `Gold001`) and one click fills them.
- Each change is one Undo; clearing a value leaves the script's own default. Save writes it into your plugin.
- Fragments (the code a stage, a response, a package, a scene or a perk runs) are edited where they belong: below for
  quests, a response's line in the Dialogue card, a package's or a perk's card in the Record panel.

## Stage fragments

- In a quest's **Stages**, each log entry has **Papyrus** (bold when it already runs some): the code that runs
  when the stage is set. **Compile** (or F7) writes the quest's `QF_` script the Creation Kit's way and compiles
  it; only when it compiles does the quest change (one Undo). Empty code and Compile takes the fragment away.
- The quest's aliases are there as `Alias_<name>` (e.g. `Alias_Lydia.GetActorRef()`).

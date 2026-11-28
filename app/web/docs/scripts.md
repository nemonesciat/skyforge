# Scripts

Papyrus scripts, kept where the Creation Kit keeps them. **World › Scripts** or **Ctrl+Shift+P**.

## The list

- **Yours** first, then SKSE's and the game's. Filter by name; click one to open it.
- The game's own scripts are read straight out of `Data\Scripts.zip`, so you can read any of them at once.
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
- Each change is one Undo; clearing a value leaves the script's own default. Save writes it into your plugin.
- Scripts with quest or dialogue fragments are shown but can't be changed yet.

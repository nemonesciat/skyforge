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

Attaching a script to a record or a reference, with its properties, comes next.

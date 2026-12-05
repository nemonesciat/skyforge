# Trying it in the game

- **Play here** (F5, or right-click): Skyrim starts at the spot you're looking at. Your unsaved edits come too, in a
  test copy (`Skyforge Play.esp`), so you needn't save first. Your plugin isn't touched.
- **Play** (Shift+F5): Skyrim as usual, with your plugin and your unsaved edits on, to load one of your saves.
- **Play here options** › **Start with**: your **Mod Organizer 2** profile, or the game as installed.
  - With a profile, Skyforge lays that profile's mods over the game the way MO2 does (with MO2's own usvfs), so
    MO2 needn't be open. **Program** picks which of the profile's programs starts it: SKSE, the game, or another
    you set up in MO2. Nothing of yours is written: your lists, INIs and Data stay as they are, and what the game
    writes goes to MO2's overwrite folder, as when MO2 starts it.
  - What Skyforge loads for editing (File › Data) is separate: you can work on a plugin with only its masters
    loaded and still play it with your whole mod list.
  - The Play button's tooltip says how it will start, and why not through SKSE when it can't.
- Also in Play here options: a new character or one of your saves. God mode, unseen, no clipping and the hour are
  console lines the card shows you, to type once the game is in (the game runs none by itself at the start).
- **Give it to me**: right-click a record; it lies in front of you when you arrive.
- Without a profile, when Skyrim closes Skyforge puts back Skyrim.ini and plugins.txt and takes the test copy away.
- Skyforge never starts the game by itself.

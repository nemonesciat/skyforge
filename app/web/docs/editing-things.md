# Placing and changing things

- **Click** selects; **Shift**-click adds, **Ctrl**-click takes away; drag on empty space for a box.
- **1 2 3**: move, rotate and scale handles. **G** / **R** grab: move or turn with the mouse; **X Y Z** locks an
  axis, type a number for an exact amount.
- **Arrows** and **PgUp / PgDn** nudge (Shift for bigger steps). **End** drops things onto what's below.
- **Ctrl+D** duplicates, **Del** deletes, **Ctrl+C / Ctrl+V** copies and pastes at the mouse.
- **Place something new**: double-click a record in the **Object Window**, then click where it goes.
- **The shelf** (**I**, View › Shelf): pictures of things to place along the bottom of the view. **Here** shows what
  places like this one hold, by what it's for (furniture, wall hangings, rugs, lights, food…; outside, trees, rocks
  and plants), learnt from the game's own places; **Everything** is one kind at a time, the most placed first, with
  a search. Click a picture to have it in hand, or drag it into the view; **+3** shows the other records that share
  its look. Drag the shelf's top edge to make it taller.
- **Right-click** anything for everything that applies to it: doors (go through, link), people (character
  sheet), containers (contents), and more. **Shift+F** shows your favourite right-click entries.
- Snapping to the grid and to angles is on the toolbar; it can be switched off.
- **While moving** (handles or **G**), hold **Shift** to stick to the surface under the mouse (ground, rocks, cliffs,
  walls, tables): it rests on it, turned to match (**T**: kept upright). Hold **V** to snap its nearest corner to a
  vertex near the mouse, **E** to an edge (**O**: its origin instead). The toolbar keeps any of them on
  (**Shift+Tab** for surfaces); View › Snapping and right-click have them too.

## Changing records

- Open a record (an item, a leveled list, a recipe, a container, a character, a potion, a spell, an
  enchantment, a magic effect, an outfit, a form list, a global, a class, a light, a door, furniture…) and the **Record** panel shows its
  fields in words. Each change is one Undo; Save writes it into your plugin.
- To fill a link (a race, an enchantment, a list entry), pick the record in the **Object Window**, then click the
  pin or **Add**.
- **Only when**: conditions on a recipe or a magic effect; click an effect's **if 2** (or **+ if**) for its own.
  Each is a function (the game's own list), what it's given, what it runs on, and a comparison; **or** joins it
  with the next one. Pin a record picked in the Object Window, or a thing selected in the Render Window.
- **Duplicate** (right-click in the Object Window, or the Record panel's button) makes a new record of your own, a
  copy: give it an editor ID and change it. Lists can use it, and you can place it or Give it to me, straight away.
- **New** (the **+** beside the Object Window's filter, right-click in its list, or Edit › New record…) makes a
  record of the kind shown from scratch: it starts as a typical one of the game's (a plain sword, a chair), named
  "New …", so it's one the game reads; change what you like. Quests come from Tools › New quest…; topics and
  responses from a person's Dialogue.
- **Back to the game's own** takes a record's changes away.
- Changing a character's race or sex: Save makes their face again for the game, as the Creation Kit's Export
  FaceGen does.
- **Companion…** (right-click a person, or the character sheet's **Companion** tab): **Follower** and **Can marry**
  make them one the way the game makes its own: its follower and marriage factions, the player's friendship (the
  game's lines ask for it), the game's followers' behaviour, and a voice those lines take (offered when theirs
  isn't: their own recorded lines then play silent). One Undo. **Relationships** beside it: lovers, family, rivals.
- **Scenes**: open one (a SCEN) and its **Scene** field lists the actors (the quest's aliases), then each phase
  with what happens in it: who **says** which line, who **does** a package, a **timer**. **+ Line** searches for
  the topic, **+ Package** for the package; the arrow opens the rest (phases it runs over, mood, who they look at,
  looping). **+ if** / **+ ends** on a phase: when it starts, when it ends. A scene with scripts keeps its phases.

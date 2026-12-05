# Making a mod with a coding agent

A coding agent (Claude Code, Codex, Cursor, or any other that speaks MCP) can work inside Skyforge for you. You
describe the mod, and it builds it while you watch: places, characters, quests, dialogue, voices, models. Each step
it takes is one Undo, marked 🤖 with its name. It never saves, never starts the game, and never touches your mouse,
keyboard or screen: Skyforge's window follows what it does, and you decide when to save.

## Connecting

1. Start a plugin of your own (**File › New plugin…**), or open one in **File › Data**.
2. **Edit › Coding agents…**, tick **Let coding agents connect**.
3. **Set up Claude Code** (one click), then start a new Claude Code session. Other agents: copy the **Address**
   (for agents that connect by address) or the **Command** (for agents that start a program) into their settings.

## A model on your own PC

A model you run yourself works too, through an app that speaks **MCP** (the way agents use tools). A model server on
its own doesn't: put an MCP app in front of it (LM Studio has MCP built in; several coding assistants can use a local
model and MCP tools). Then, in **Edit › Coding agents…**, open **Other agents** and give that app one of these:

- **Address (agents that connect by address)**: the whole line, key included.
- **Command (agents that start a program)**: two parts in quotes, the program (Skyforge's own `python.exe`) and its
  argument (`mcp_stdio.py`). This one starts Skyforge when a tool is first used and finds it again after a restart.

In an app's settings file it usually looks like one of these:

```
"mcpServers": {
  "skyforge": { "url": "<the Address>" }
}
```

```
"mcpServers": {
  "skyforge": {
    "command": "<the Command's first part>",
    "args": ["<its second part>"]
  }
}
```

Only programs on this PC can connect. **New key** stops every agent using the old address.

What the model needs:

- **Room**: Skyforge's 43 tools and their instructions take about 7,000 tokens before any work, and some answers are
  big (everything in a large room: about 12,000). Below a 32,000-token context it runs out of room.
- **Good tool use**: a mod is dozens of calls in a row with exact arguments. Small models often send wrong arguments
  or lose track; a bigger model, or one made for tool calling, does better.
- Everything else is the same as for any agent: it works in your unsaved edits, and you save.

## What it can do

- **Places**: find and open places, look at what's in them, place, move and delete things, link doors, new
  interiors, houses rebuilt from the game's own, dungeons from the game's own pieces, furnishing, navmesh; the
  ground's height at any point outside, and level ground for a yard or a house (it warns when a road moves).
- **Records**: find, read, copy and change any record Skyforge edits in plain fields (weapons, armour, characters,
  races, spells, packages…).
- **Quests**: the quest flow (talk, give, pick up, kill, read, use; journal entries, objectives, dialogue trees with
  choices), without writing scripts. Papyrus scripts too: it writes them, and Skyforge compiles them with the
  Creation Kit's compiler.
- **Dialogue and voices**: a character's own lines and greetings; voices from Windows' own voice, or from a
  recording it made with a speech tool of its own.
- **Your own assets**: a .nif model, a .png or .dds texture, a game mesh copied with pictures of its own, sounds.
- **Everything else in the window**: the agent can list every route Skyforge's window uses (ground, land shapes,
  water flow, companions, merchants, scenes, changes over time…) with what each takes, and call it.
- **Checking**: Skyforge's checks over the plugin, then it asks you to save.

## What it can't do

It can't save, play, change the load order, Skyrim's settings or Skyforge's own settings, or take back your own
changes (only its own). When it's done, Skyforge asks you **Save the plugin?**: you choose.

## A first prompt to try

> In Skyforge, make a small house outside Riverwood for a hunter called Hilde, with her in it. She asks the player
> to find her brother in a new Nordic tomb nearby; his note and sword are inside. Give the quest a journal, a
> dialogue with a few choices, and voice her lines.

Watch the window as it works. Undo takes back any step; **Changes** lists everything it made.

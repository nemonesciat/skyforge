# Agent chat: a model on your own PC

**Tools › Agent chat** (Alt+A) opens a chat with a model running on this PC in
[Ollama](https://ollama.com). You type what you want made, and the model does it in Skyforge with the same tools a
coding agent gets. You don't need any other program, and nothing is sent outside your PC.

## Getting started

1. Install [Ollama](https://ollama.com/download) (free) and start it.
2. Open a plugin of your own (**File › New plugin…**, or **File › Data**).
3. **Tools › Agent chat**. Skyforge finds Ollama by itself and says what's still missing, with a button for it:
   - **Ollama isn't running**: start it, then **Try again**.
   - **Ollama needs a model**: **Download** fetches one through Ollama (a few GB; the name is filled in, change it
     for another from [ollama.com/library](https://ollama.com/library) marked *tools*). You can keep working while
     it downloads.
   - **Choose the model to use**: when Ollama has several, click one. With only one, it's chosen for you.

   Skyforge remembers the choice.
4. Type a request and press Enter, for example: *Make a new interior called Test Room and put a chair in it.*

Every change the model makes is one Undo, marked 🤖 with its name, like a coding agent's. It never saves and never
starts the game: when it's done, look at what it made and save it yourself. **Stop** ends a reply; a step that's
already running finishes first.

## What you see

- Your messages on the right, the model's answers under them.
- Each tool the model uses is one line (✓ done, ✕ failed). Click a line to see what the tool answered.
- At the foot: **Context**, how much the model had to keep in mind at its last step, out of what it can hold, and how
  many tools it was offered. If it gets near the limit, start a **New chat** (+ on the panel's head): the model
  forgets the conversation, and your changes stay.

Skyforge's window follows the model: it opens the place the model works in and selects what it places, while the
chat stays in front.

## Settings (⚙ on the panel's head)

- **Ollama**: leave it empty and Skyforge finds Ollama on this PC (or where `OLLAMA_HOST` says). Give an address
  only when Ollama runs on another computer.
- **Model**: the models Ollama has. The ones that can't use tools are greyed out.
- **Context**: how much the model keeps in mind. **As Ollama has it** leaves Ollama's own setting alone. Picking
  another size makes Ollama load the model again, which takes a while with a big model.
- **Thinking**: whether the model thinks before it answers. On is slower and often better on a hard task. Off is
  quicker for simple steps.
- **Tool groups**: the model always gets the basic tools (find places, look around, search records, place, move and
  delete things, undo). The other groups are added when your words call for them: "quest" or "dialogue" adds the
  quest tools, "house" or "dungeon" the building tools, "ground" or "road" the outdoor ones. The model can also ask for
  a group itself. Tick a group to give it every time.

## Why it's quicker than an outside agent

An outside coding agent first has to learn what Skyforge is, often by searching your disk, and gets all 62 tools at
once. Here the model starts with a short brief that names your plugin and the place you have open. It gets only the
tools the request needs, and each answer is cut short. A small task (a new room with a chair in it) takes about
6,000 tokens of context, where an outside agent had used 47,000 before it started.

## When it goes wrong

- **Ollama isn't running**: start Ollama (it sits in the tray once started), then Try again.
- **The model loops or gives up**: say what to do differently, or start a New chat. Smaller models do best with
  one clear task at a time.
- **Something it made isn't right**: Ctrl+Z takes back its last step. The Changes panel lists everything it made.

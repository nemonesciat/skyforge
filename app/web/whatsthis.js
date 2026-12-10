// What's this? (the ? in the menu bar, or Shift+F1; after Morrowind Workshop's helpmode.js, the owner, 2 Dec 2026):
// while it's on, pointing at a control shows its entry, a longer card than the usual tip, and pointing at a thing in
// the Render Window shows what it is, where it comes from and what can be done with it. Clicks, drags and keys work
// as ever, so nobody has to stop working to read. A control with no entry shows its own short tip, so nothing is blank.
//
// An entry: [selector, {t: title, c: kind, b: body, k: keys}] or a function of the control giving one. In the body,
// *word* is a term and a line starting "• " is a point.
const WT = {on: false, at: null, card: null, pick: 0};

const WT_CARDS = [
  ['#mmk [data-mm=import]', {t: 'Import a model', c: 'Button', b: 'Brings in a model made elsewhere: a *.glb* or *.gltf* from an AI tool (Hunyuan3D, Meshy, Tripo) or Blender, or a *.nif*.\nIt is cleaned up, stood on the ground at the size you choose, reduced to a triangle budget, given a texture and collision, and checked, like Model Maker\'s own.\nA *.gltf* comes with its *.bin* and pictures: choose them together.'}],
  ['#mmk [data-mi=budget]', {t: 'Triangles', c: 'Slider', b: 'How many triangles the model keeps. An AI model has about 150,000: far too many for one prop.\nThe least noticed go first; its outline and texture seams are kept.\n• Small prop 1,500 · Prop 4,000 · Big piece 10,000'}],
  ['#mmk [data-mi=thin]', {t: 'Stray bits', c: 'Slider', b: 'Takes off loose crumbs and parts thinner than this share of the model\'s size, such as the thin frame a picture-to-3D model often has round it.\n0 keeps everything (a model from Blender).'}],
  ['#mmk [data-mi=choose],#mmk [data-mi=picture]', {t: 'Texture', c: 'Button', b: 'A model with no pictures of its own gets one painted for it: the texture is laid on round it in the world, and the full model\'s carving is baked into a *normal map*, so the reduced model still shows it in light and shade.\n*Choose…* a texture the game or your plugin has, or a *Picture…* of your own (.png or .jpg).'}],
  ['#mmk [data-mi=tex_strength]', {t: 'Texture strength', c: 'Slider', b: 'How strongly the laid-on texture\'s own pattern shows. Lower, it fades toward the texture\'s average colour, keeping its tone.\nLower it when a busy texture (bricks, cobbles) hides the model\'s carving; 1 is the picture as it is.'}],
  ['#mmk [data-mi=crevices]', {t: 'Crevices', c: 'Slider', b: 'How much darker the grooves and hollows of the carving are painted into the model\'s own picture, so the carving shows under any light.\nA busy texture (bricks, cobbles) can still hide carving: a plainer stone shows it best.'}],
  ['#mmk [data-mi=hulls]', {t: 'Collision solids', c: 'Slider', b: 'Convex solids round the model, what the player and things bump into. One fits most props; more follow a long or bent shape closer.\n0: walked through.'}],
  ['.mm-tdlg [data-x=pic]', {t: 'From a picture', c: 'Button', b: 'Keeps a .png or .jpg of yours as a texture of your plugin\'s, with a normal map made from it (its brightness taken as height).\n*Make seamless* blends its edges so it repeats with no visible join.'}],
  ['#t-help', {t: 'What\'s this?', c: 'Switch', k: 'Shift+F1', b: 'While on, pointing at a control shows its entry, and pointing at a thing in the Render Window shows what it is and where it comes from.\nClicks, drags and keys work as usual. *Esc* or the button again ends it.'}],
  ['#t-undo', {t: 'Undo', c: 'Button', k: 'Ctrl+Z', b: 'Takes back the last change. One press is one change: a drag, a stroke of the ground brush, a whole Make.\nThe tooltip names the change it will take back.'}],
  ['#t-redo', {t: 'Redo', c: 'Button', k: 'Ctrl+Y', b: 'Puts back what Undo took back, until something new is changed.'}],
  ['#t-group', {t: 'Group', c: 'Switch', b: 'Starts a *group*: every change made until it is switched off is undone as a single step.\nWhile it is on, each change is still its own step, so Undo works inside it.\nFor a run of small edits that belong together: a room furnished by hand, a row of lamps.'}],
  ['#tvbar > b', {t: 'Terrain view', c: 'Bar', k: 'F8', b: 'The ground as a map from above, for shaping it. Each button switches one overlay: *Shading*, *Contours* (the box beside it sets how far apart), *Slope* or *Heights*, *Cells*, *Things*.\n*Perspective* splits the view: the map on the left, the same spot at an angle on the right.\nRight-drag pans the map, the wheel zooms; the Ground card, Land card and Road along a line work in both halves. *×* or F8 goes back.'}],
  ['#t-local', {t: 'Local axes', c: 'Switch', k: 'L', b: 'The move and scale handles follow the selected thing\'s own turn instead of the world\'s north, east and up.\nWith several selected, the world\'s axes are used.'}],
  ['#st-snapref', {t: 'Snapping to a reference', c: 'Status', b: 'Moves and placing snap to a grid laid out from this thing, turned as it is (the Creation Kit’s Snap to reference).\nRight-click another thing › *Snap to this one* to change it; × stops.'}],
  ['#tcwin', {t: 'Changes over time', c: 'Window', b: 'A place that changes in stages: each stage comes when the player comes near or uses something, a quest reaches a stage, or days pass.\nEach thing is *here from* one stage *until* another. *See it* shows a stage; Save writes it the game’s way.'}],
  ['.ft', {t: 'Find Text', c: 'Window', b: 'Every text the player sees, searched as you type it: names, books, lines, journal, objectives.\n*Dialogue*: only lines, by who says them, voice and quest; ▶ plays the game’s recording, ⋯ exports it or gives it your own voice.'}],
  ['.dst', {t: 'Destruction', c: 'Record field', b: 'How the thing is damaged and destroyed: its health, then stages, each at a health %, with what happens (disable, destroy), an explosion, debris and a damaged model.'}],
  ['#t-grid', {t: 'Grid snap', c: 'Switch', b: 'Moves go in steps of the grid size beside it, and the arrow keys nudge by it too.\nSwitched off, things go exactly where they are put.'}],
  ['#t-grid-step', {t: 'Grid step', c: 'Choice', b: 'How far one grid step is, in game units (a Skyrim unit is about 1.4 cm; a door is about 128 wide).'}],
  ['#t-angle', {t: 'Turn snap', c: 'Switch', b: 'Turning goes in steps of the angle beside it.'}],
  ['#t-angle-step', {t: 'Turn step', c: 'Choice', b: 'Degrees per step of turning while Turn snap is on.'}],
  ['#t-pieces', {t: 'Line up with pieces', c: 'Switch', b: 'Building pieces (walls, floors, halls) join the edges of their neighbours as they are moved, as the Creation Kit\'s snapping does.'}],
  ['#t-land', {t: 'Land after a move', c: 'Switch', b: 'What was moved comes to rest on what\'s below it when the move ends.\nSeveral selected come down together, keeping their shape, unless *Land each piece on its own* is ticked (right-click › Transform): then each piece lands under itself, moved or placed, a prefab\'s pieces too, and one resting on another rides with it. *Lean with the ground* tilts each to the slope under it.'}],
  ['#t-pivot', {t: 'Pivot', c: 'Choice', b: 'What several selected things turn about: the middle of them, each its own middle, or the active one (the last clicked).'}],
  ['#t-havok', {t: 'Run Havok Sim', c: 'Switch', k: 'Alt+H', b: "Loose things fall and settle on the game's own collision shapes, as the Creation Kit's Run Havok Sim does, so they don't spring when the cell loads in the game.\nWith something selected only that moves; otherwise everything loose near where you look. What moves is the game's own say: items whose mesh is a physics object. A reference marked Don't Havok Settle stays put.\n*Keep where they lie* saves what moved as one Undo; *Put back* changes nothing. Drag a loose thing to push the others."}],
  ['#t-drop', {t: 'Drop to what\'s below', c: 'Button', k: 'End', b: 'Brings the selection straight down onto the first thing under it: a floor, a table, the ground.'}],
  ['#t-dup', {t: 'Duplicate', c: 'Button', k: 'Ctrl+D', b: 'A copy of the selection in the same spot, selected, ready to move. It is a new reference in your plugin.'}],
  ['#t-del', {t: 'Delete', c: 'Button', k: 'Del', b: 'Takes the selection out of the place.\nA thing from the game or another plugin is not removed from its file: your plugin marks it disabled and sinks it out of sight, as the Creation Kit does. Undo brings it back.'}],
  ['#t-markers', {t: 'Markers', c: 'Switch', b: 'Shows the game\'s markers: where people sit, sleep and stand, where you arrive through doors (*COC markers*), map markers, lights without a lamp. They are invisible in the game.'}],
  ['#t-light', {t: 'The game\'s lights', c: 'Switch', b: 'Lights the view with the place\'s own lights and its lighting template instead of an even work light.'}],
  ['#t-removed', {t: 'Deleted references', c: 'Switch', b: 'Shows the things your plugin has taken out, so one can be selected and reverted.'}],
  ['#t-map', {t: 'World map', c: 'Button', k: 'Ctrl+M', b: 'The worldspace from above, with its map markers. Click to go there.'}],
  ['#t-borders', {t: 'Cell borders', c: 'Switch', b: 'Draws the lines between outside cells (4096 units a side). Each cell is loaded and saved on its own.'}],
  ['#t-full', {t: 'Full view', c: 'Button', k: 'F11', b: 'The Render Window alone, the docks folded away. Again to bring them back.'}],
  ['#t-ground', {t: 'Ground', c: 'Button', b: 'Shapes, paints and dresses the land outside: raise, lower, smooth, flatten, ramp, erosion, terrace, paint, tint, scatter. Inside, where Skyrim has no ground (floors are meshes), Scatter alone, on the floor pieces, with What lies here. Each stroke is one Undo.'}],
  ['#t-play', {t: 'Play here', c: 'Button', k: 'F5', b: 'Starts Skyrim where the view looks, with your plugin as it is now (unsaved changes too, from a test copy).\nYour plugin in Data is not changed. Skyforge asks before it starts the game.'}],
  ['#t-playgame', {t: 'Play', c: 'Button', k: 'Shift+F5', b: 'Starts Skyrim at its main menu, to load a save or begin a new game, with your plugin as it is now (unsaved changes too, from a test copy).\nYour plugin in Data is not changed.'}],
  ['#t-playopt', {t: 'Play options', c: 'Button', b: 'What Play starts with (Skyrim, SKSE, an MO2 profile), which character, and switches such as invulnerable and unseen.'}],
  ['#active', {t: 'Active file', c: 'Button', b: 'The plugin Save writes into. Every change goes into it, as in the Creation Kit.\nFile › Data picks the masters and the active file.'}],
  ['#unsaved', {t: 'Unsaved', c: 'Note', k: 'Ctrl+S', b: 'There are changes not yet saved into the plugin. A recovery copy is kept after every change, so a crash loses nothing.'}],
  ['.nstep-b', {t: 'Step up or down', c: 'Arrows', b: 'Adds or takes a step: 1 unit, 1 degree or 0.01 of scale. Held, it repeats.\n*Shift* ten steps, *Ctrl* a tenth. ↑ and ↓ in the field do the same. A run of steps is one Undo.'}],
  ['#st-load', {t: 'Loaded', c: 'Status', b: 'What Skyforge read: how many plugins and forms, and how long it took. While loading, what it is waiting for.'}],
  ['#st-edits', {t: 'Changes', c: 'Status', b: 'Unsaved changes: things changed and things new. A click opens the Changes panel, where each one can be taken back.'}],
  ['#st-forms', {t: 'Load order', c: 'Status', b: 'How many plugins are loaded and how many forms (records) they hold together.'}],
  ['#st-sel', {t: 'Selection', c: 'Status', b: 'What is selected in the Render Window.'}],
  ['#st-cam', {t: 'Where you are', c: 'Status', b: 'The camera\'s position in game units, and the cell under it.'}],
  ['#st-calls', {t: 'Draw calls', c: 'Status', b: 'How many shapes the game draws where you look. More is slower; the tooltip compares with the game\'s own places.'}],
  ['#welcome .wbtn', {t: 'A recent place', c: 'Button', b: 'A place you opened lately (its editor ID under the name): a click opens it again.'}],
  ['#welcome [data-guide]', e => ({t: e.textContent.trim(), c: 'Guide', b: 'A step-by-step guide: a click opens it. Help › Guides has them all.'})],
  ['#welcome .keys', {t: 'Keys', c: 'Section', b: 'The keys used most. F1 lists all of them; Shift+F1 is this What\'s this?.'}],
  ['#welcome .wtip', {t: 'Tip of the day', c: 'Note', b: 'One of Skyforge\'s tips, a new one each day.'}],
  ['#welcome .wsub', {t: 'What you\'re working on', c: 'Note', b: 'The active file (the plugin Save writes into) and how many unsaved changes there are.'}],
  ['#welcome h4, #welcome h1, #welcome .wt', {t: 'Start card', c: 'Card', b: 'Open a place, start or choose a plugin, recent places, guides and keys. The logo (top left) brings it back any time; × or Esc closes it.'}],
  ['.cs-h', {t: 'Window title', c: 'Title bar', b: 'What the window shows. Drag the title to move the window; its buttons dock it into a panel or close it (Esc). Its corner resizes it.'}],
  ['.cs-sub', e => ({t: e.textContent.trim(), c: 'Section', b: 'A group of the fields below. Point at a field\'s name for what it does.'})],
  ['.rc-head, #rec-body h5', {t: 'The record shown', c: 'Heading', b: 'Its kind, editor ID and form ID, and the files that have it (the last one wins in the game). Back and Forward go through the records shown before.'}],
  ['#ot-pick', {t: 'Kinds of record', c: 'Choice', b: 'Every kind of record, in groups: a click lists every record of the kind below. The chips beside it are kinds used lately.'}],
  ['#obj-list', {t: 'Records', c: 'List', b: 'The records of the chosen kind. Drag one into the Render Window to place it; double-click opens it; right-click for more (Duplicate, Rename (F2), New record, Use info). Ctrl/Shift+click marks several.'}],
  ['.objwin .prev, #p-objwin .preview, #p-objwin [class*=prev]', {t: 'Preview', c: 'Picture', b: 'The record picked in the list, drawn turning. Drag it into the view to place one.'}],
  ['#cell-world', {t: 'Interiors or a worldspace', c: 'Choice', b: 'What the Cell View lists: every interior, or the cells of one worldspace (the number is how many it has). Right-click: World properties.'}],
  ['#co-list', {t: 'In this cell', c: 'List', b: 'Every thing in the open cell: click selects it, double-click flies to it, right-click for more. The columns sort.'}],
  ['.wun-row, .wun-what', {t: 'Unsaved work', c: 'Recovery copy', b: 'Changes that were never saved, kept from an earlier session: bring them back into their plugin, or throw them away (kept in Skyforge\'s backups).'}],
  ['.wun-gone, .wun-more, .wun-clear', {t: 'Thrown away lately', c: 'List', b: 'Unsaved work you threw away in the last two weeks: it can still be brought back. × takes one off the list; the copies stay in backups.'}],
  ['[data-mode=translate]', {t: 'Move', c: 'Tool', k: '1', b: 'Drag the arrows to move what is selected along one axis, a square for two. G moves with the mouse, X/Y/Z to keep to one axis, typed numbers for an exact distance.'}],
  ['[data-mode=rotate]', {t: 'Turn', c: 'Tool', k: '2', b: 'Drag a ring to turn what is selected about that axis. R turns with the mouse; typed numbers for exact degrees.'}],
  ['[data-mode=scale]', {t: 'Scale', c: 'Tool', k: '3', b: 'Drag to make what is selected bigger or smaller. The game keeps one size for all three directions.'}],
  ['#w-goto', {t: 'Open a place', c: 'Button', k: 'Ctrl+K', b: 'Any interior or outside cell by name, editor ID or grid (4, -2).'}],
  ['#w-new', {t: 'New plugin', c: 'Button', b: 'Starts a new plugin of your own over what is loaded. Nothing is written until Save.'}],
  ['#w-data', {t: 'Choose files', c: 'Button', b: 'File › Data: the masters to load and the active file your changes go into.'}],
  ['#w-map', {t: 'World map', c: 'Button', k: 'Ctrl+M', b: 'The worldspace from above with its map markers: click to go there.'}],
  ['#rc-place', {t: 'Place', c: 'Button', b: 'Puts one of this record in your hand: click in the Render Window to set it down.'}],
  ['.ach-go', {t: 'Send / Stop', c: 'Button', k: 'Enter', b: 'Sends your words to the model. While it works the button is *Stop*: the reply ends there; a tool already running finishes first.'}],
  ['.ach-in', {t: 'Your request', c: 'Text', k: 'Enter / Shift+Enter', b: 'What the model should do, in plain words. Enter sends, Shift+Enter starts a new line.\nThe model is told your plugin and the place open in the Render Window, so you needn\'t name them.'}],
  ['.ach-ctxt', {t: 'Context', c: 'Status', b: 'How much the model had in mind at its last step (tokens), out of what it can hold, and how many tools it was offered.\nNear the limit it starts forgetting: start a New chat (+ on the panel\'s head). Your changes stay.'}],
  ['.ach-t', {t: 'A tool the model used', c: 'Line', b: '✓ done, ✕ failed, a spinner while it runs. Click it for what the tool answered.\nEach change it made is one Undo, marked 🤖 with the model\'s name.'}],
  ['.ach-groups', {t: 'Tool groups', c: 'Switches', b: 'The model always has the basic tools (places, records, placing, Undo). Groups are added by the words of a request, or by the model asking; a ticked group is given every time.\nFewer tools keep more of the model\'s context for the work.'}],
  ['.ach-model', {t: 'Model', c: 'List', b: 'The models Ollama has on this PC. Greyed ones can\'t use tools. Bigger models do better and run slower.'}],
  ['.ach-ctx', {t: 'Context length', c: 'List', b: 'How much the model keeps in mind. *As Ollama has it* leaves Ollama\'s own setting alone; another size makes Ollama load the model again (slow for a big one).'}],
  ['.ach-think', {t: 'Thinking', c: 'List', b: 'Whether the model thinks before answering: slower, often better on a hard task. Off is quicker for simple steps.'}],
  ['.ach-addr', {t: 'Ollama\'s address', c: 'Text', b: 'Empty: Skyforge finds Ollama by itself (this PC, or OLLAMA_HOST). Give an address only when Ollama runs somewhere else.'}],
  ['.ach-start', {t: 'Starters', c: 'Buttons', b: 'A few choices for a dungeon, house, town, character, quest or piece of landscape, turned into a list of steps the model runs one at a time.\n"Where" is the spot the Render Window looks at.'}],
  ['.ach-sbox .ach-step', {t: 'A step', c: 'Checklist row', b: 'One job for the model, run as a request of its own. Untick it to skip it; edit the words; ↑ ↓ reorder; × removes it.\n✓ done (its changes said under it), ✕ failed (why, under it).'}],
  ['.ach-sbtn', {t: 'Next / Run all', c: 'Buttons', b: '*Next* runs the next ticked step that isn\'t done. *Run all* runs them in order and stops at the first that fails, so nothing wanders on after a mistake.'}],
  ['.ach-catch', {t: 'Split into steps?', c: 'Offer', b: 'A request with several jobs works better as a checklist: one job at a time, each one you can check before the next. *Send as is* sends it whole.'}],
  ['.ach-next', {t: 'What next', c: 'Chips', b: 'Likely next steps after what the model just made (a navmesh, an entrance outside, a check). A click sends it.'}],
  ['.ach-card', {t: 'Connecting', c: 'Card', b: 'What the chat still needs before it can start: Ollama running, and a model that can use tools. Its buttons do it without typing.'}],
  ['.pv-side, .pv-n, .pv-h', {t: 'Preview', c: 'Picture', b: 'The record picked in the Object Window, drawn so it can be seen before placing. The eye hides it.'}],
  ['.rh-nav', {t: 'Back and Forward', c: 'Buttons', k: 'Alt+← Alt+→', b: 'The records shown here before and after this one, as a browser\'s Back and Forward. The keys work while the mouse is over the panel.'}],
];

function wtCss(){
  if (document.getElementById('wt-css')) return;
  const c = document.createElement('style'); c.id = 'wt-css';
  c.textContent = `
  .wtcard{position:fixed;z-index:90;width:330px;max-width:calc(100vw - 16px);pointer-events:none;background:var(--panel2);border:1px solid var(--line2);
    border-radius:6px;box-shadow:0 10px 32px #000c;color:var(--text);font-size:12.5px;line-height:1.45;display:none}
  .wtcard.on{display:block}
  .wtcard .wt-hd{display:flex;align-items:baseline;gap:8px;padding:7px 11px 6px;border-bottom:1px solid var(--line)}
  .wtcard .wt-t{color:var(--gold);font-weight:600;font-size:13.5px;flex:1}
  .wtcard .wt-c{color:var(--muted);font-size:10.5px;letter-spacing:.08em;text-transform:uppercase}
  .wtcard .wt-b{padding:7px 11px 8px}
  .wtcard .wt-b p{margin:0 0 5px}.wtcard .wt-b p:last-child{margin:0}
  .wtcard .wt-b ul{margin:0 0 5px;padding-left:16px}
  .wtcard em{font-style:normal;color:var(--gold)}
  .wtcard .wt-f{display:flex;flex-wrap:wrap;gap:4px 10px;padding:5px 11px 7px;border-top:1px solid var(--line);color:var(--muted);font-size:11.5px}
  .wtcard kbd{font:11px var(--mono);color:var(--text);background:var(--bg);border:1px solid var(--line2);border-radius:4px;padding:0 5px}
  .wtcard .wt-row{display:flex;gap:8px}.wtcard .wt-row span:first-child{color:var(--muted);min-width:72px;flex:none}.wtcard .wt-row span+span{min-width:0;overflow-wrap:anywhere}
  .wtcard .wt-own{color:var(--muted)}
  #t-help{box-sizing:border-box;width:28px;height:28px;padding:0;margin-left:2px;display:inline-flex;align-items:center;justify-content:center;
    line-height:1;border-radius:5px;font-size:13px;font-weight:600;color:var(--text);background:none;border:1px solid transparent;cursor:pointer}
  #t-help:hover{background:var(--hover);border-color:var(--line)}
  #t-help.on{color:var(--gold);border-color:var(--gold);background:color-mix(in srgb,var(--gold) 18%,transparent)}`;
  document.head.appendChild(c);
}

function wtText(s){
  const lines = String(s || '').split('\n');
  let out = '', list = [];
  const flush = () => { if (list.length){ out += '<ul>' + list.map(x => '<li>' + x + '</li>').join('') + '</ul>'; list = []; } };
  for (const l of lines){
    const h = esc(l.replace(/^•\s*/, '')).replace(/\*([^*]+)\*/g, '<em>$1</em>');
    if (/^•/.test(l)) list.push(h); else { flush(); if (l.trim()) out += '<p>' + h + '</p>'; }
  }
  flush();
  return out;
}
function wtShow(html, x, y){
  const c = WT.card; c.innerHTML = html; c.classList.add('on');
  const w = c.offsetWidth, h = c.offsetHeight;
  let l = x + 18, t = y + 20;
  if (l + w > innerWidth - 8) l = Math.max(8, x - w - 14);
  if (t + h > innerHeight - 8) t = Math.max(8, y - h - 14);
  c.style.left = l + 'px'; c.style.top = t + 'px';
}
const WT_PANELS = {cellcard: 'The open cell\'s properties: lighting, water, sound, owner, flags.',
  worldcard: 'The worldspace\'s properties: parent, climate, water, map, bounds, flags.',
  sheet: 'A character, race or perk sheet: the record\'s fields by tab.',
  sky: 'The time of day, the weather (of those the region under the camera can have) and Sky / Bright light on or off. Outside only, but for Bright light.',
  agentchat: 'A chat with a model running on this PC in Ollama: it builds what you ask in Skyforge with the agent tools, one Undo a change. It never saves or starts the game.',
  minimap: 'A small map that follows the camera, north up. Click: go there · Wheel: zoom · Double-click: zoom back.'};
const WT_MENUS = {File: 'The plugin: loading, saving, checking and sharing it, its tools, and Preferences. As the Creation Kit\'s File menu.',
  Edit: 'Undo, cut, copy and paste, searching, new and changed records. As the Creation Kit\'s Edit menu.',
  View: 'Panels, what the Render Window draws, the camera, snapping, layout and colours. As the Creation Kit\'s View menu.',
  World: 'Worldspaces, regions, cells, LOD, the ground, new places and doors, Havok, and playing the game. As the Creation Kit\'s World menu.',
  NavMesh: 'Where people can walk: generate it, edit it by hand, check it. As the Creation Kit\'s NavMesh menu.',
  Character: 'People and what they say: actor values and perks, dialogue, the Story Manager, faces, merchants. As the Creation Kit\'s Character menu.',
  Gameplay: 'The game\'s rules: settings, scripts, magic, arms and armour, default objects. As the Creation Kit\'s Gameplay menu.',
  Tools: 'Skyforge\'s own makers (not in the Creation Kit): quests, dungeons, houses, towns, furnishing, learning from the game, prefabs.',
  Help: 'What\'s this?, keys, guides and About.'};

function wtHide(){ if (WT.card) WT.card.classList.remove('on'); WT.at = null; }

// the entry for a control: its own, or its short tip as it stands
function wtEntry(el){
  for (let e = el, depth = 0; e && e !== document.body && depth < 6; e = e.parentElement, depth++){
    for (const [sel, card] of WT_CARDS){
      try { if (e.matches(sel)){ const c = typeof card === 'function' ? card(e) : card; if (c) return {el: e, card: c}; } } catch (x){}
    }
  }
  // (a menu entry: its own name and what it does, never the whole menu's text)
  const mi = el.closest('.mi');
  if (mi){
    const name = mi.dataset.label || (mi.querySelector('span:not(.ck):not(.k)') || mi).textContent.trim();
    return {el: mi, card: {t: name, c: mi.classList.contains('subm') ? 'Submenu' : 'Menu entry', k: mi.dataset.key || '',
      b: mi.getAttribute('title') || (mi.classList.contains('subm') ? 'Point at it to open its entries.' : '')}};
  }
  // (a right-click menu entry: the same card as its menu bar twin)
  const cr = el.closest('.cm-row');
  if (cr && !el.closest('.cm-star')){
    return {el: cr, card: {t: cr.dataset.label || cr.textContent.trim(), c: 'Right-click entry', k: cr.dataset.key || '', b: cr.getAttribute('title') || ''}};
  }
  const bar = el.closest('.mb');
  if (bar){
    const name = (bar.firstChild && bar.firstChild.nodeType === 3 ? bar.firstChild.textContent : bar.childNodes[0].textContent || '').trim();
    return {el: bar, card: {t: name, c: 'Menu', b: WT_MENUS[name] || ''}};
  }
  // (a panel's title bar or its tab in a dock: what the panel is for)
  const head = el.closest('.ph-t, .ph-i, .dtab');
  if (head){
    const pan = head.closest('.panel, .dtab'), id = pan && (pan.dataset.id || pan.dataset.p);
    const title = (head.closest('.ph') ? head.closest('.ph').querySelector('.ph-t') : head).textContent.trim();
    const p = id && typeof DOCK !== 'undefined' && DOCK.panels[id];
    const name = (p && p.title) || title;
    const b = WT_PANELS[id] || (typeof MENU_TIPS !== 'undefined' && MENU_TIPS[name]) || '';
    return {el: head, card: {t: name, c: 'Panel', b: b + (b ? '\n' : '') + 'Its ⋯ docks it left or right, floats it or closes it; drag the title to move it.'}};
  }
  const ctl = el.closest('button, input, select, textarea, label, a, [title], .dtab');
  if (!ctl || ctl === document.body) return null;
  // (a value in a row of label + value: the label's card, which says what the field is)
  if (ctl.matches('input, select, textarea, a, button') && !ctl.getAttribute('title')){
    const lab = (ctl.closest('.rp-row') && ctl.closest('.rp-row').querySelector('.rp-lab')) ||
      (ctl.closest('.kv > span') && ctl.closest('.kv > span').previousElementSibling);
    if (lab && lab.getAttribute('title'))
      return {el: ctl, own: true, card: {t: lab.textContent.trim().slice(0, 60), c: lab.matches('.rp-lab') ? 'Record field' : 'Field', b: lab.getAttribute('title')}};
  }
  const own = ctl.getAttribute('title') || (ctl.matches('input, textarea') ? ctl.getAttribute('placeholder') || '' : '');
  let name = '';
  if (ctl.matches('input, select, textarea')){
    const lab = ctl.closest('label') || (ctl.id && document.querySelector(`label[for="${CSS.escape(ctl.id)}"]`));
    name = lab ? lab.textContent.trim() : (ctl.getAttribute('placeholder') || ctl.getAttribute('aria-label') || '');
  } else name = ctl.textContent.trim();
  name = name.replace(/\s+/g, ' ').slice(0, 60);
  if (!own && !name) return null;
  return {el: ctl, own: true, card: {t: name || own.split(/[.:(]/)[0].slice(0, 60) || 'This',
    c: ctl.matches('.rp-lab') ? 'Record field' : ctl.matches('input, textarea') ? 'Field' : ctl.matches('select') ? 'Choice' : '', b: name ? own : ''}};
}
function wtCardHtml(card, own){
  const keys = card.k ? card.k.split(' ').map(k => `<kbd>${esc(k)}</kbd>`).join(' ') : '';
  return `<div class="wt-hd"><span class="wt-t">${esc(card.t)}</span>${card.c ? `<span class="wt-c">${esc(card.c)}</span>` : ''}</div>` +
    (card.b ? `<div class="wt-b${own ? ' wt-own' : ''}">${wtText(card.b)}</div>` : '') +
    (keys ? `<div class="wt-f"><span>Keys ${keys}</span></div>` : '');
}

// a thing in the Render Window (its kind as one of it: Static, not Statics)
const WT_KIND = {NPC_: 'Person', STAT: 'Static', MSTT: 'Moving static', DOOR: 'Door', CONT: 'Container', LIGH: 'Light', ACTI: 'Activator',
  FURN: 'Furniture', FLOR: 'Flora', TREE: 'Tree', MISC: 'Misc item', WEAP: 'Weapon', ARMO: 'Armour', BOOK: 'Book', SCOL: 'Static collection'};
const WT_WHAT = {NPC_: 'A person. Their sheet (right-click › Character sheet) holds looks, stats, gear, factions and lines.',
  DOOR: 'A door. A load door leads to another place; its card shows where, and Go to destination takes you there.',
  CONT: 'A container: what it holds is on its card.', LIGH: 'A light: lights what is round it in the game.',
  STAT: 'A static: scenery that never moves in the game.', MSTT: 'A moving static: scenery with its own motion (water wheels, banners).',
  ACTI: 'An activator: something the player can use, often with a script.', FURN: 'Furniture: something to sit, sleep or work at.',
  FLOR: 'Flora: picked for an ingredient or an item.', TREE: 'A tree or a bush.', MISC: 'A loose item: it can be picked up.',
  WEAP: 'A weapon lying loose: it can be picked up.', ARMO: 'Armour lying loose: it can be picked up.', BOOK: 'A book or note: it can be read and taken.'};
function wtThingHtml(t){
  const kind = (WT_KIND[t.type] || (typeof otLabel === 'function' ? otLabel(t.type).name : '') || t.type || 'Thing').replace(/s$/, '');
  const rows = [['Reference', t.key], ['Base', t.base || t.bkey || ''], ['Base ID', t.bkey || '']];
  const from = t.key.startsWith('+') ? 'placed since the last Save' : t.key.split(':')[0];
  rows.push(['From', from + (t.state ? ' · ' + t.state : '')]);
  if (t.p) rows.push(['Position', t.p.slice(0, 3).map(v => Math.round(v)).join(', ')]);
  if (t.s && t.s !== 1) rows.push(['Scale', '×' + t.s]);
  if (t.model) rows.push(['Mesh', t.model.replace(/^meshes\\/i, '')]);
  const what = WT_WHAT[t.type] || '';
  const grouped = typeof groupsOf === 'function' && groupsOf([t.key]).length;
  return `<div class="wt-hd"><span class="wt-t">${esc(t.name || t.base || t.key)}</span><span class="wt-c">${esc(kind)}</span></div>` +
    `<div class="wt-b">${what ? `<p>${esc(what)}</p>` : ''}${rows.map(([a, b]) => `<div class="wt-row"><span>${esc(a)}</span><span>${esc(b)}</span></div>`).join('')}` +
    (grouped ? '<p style="margin-top:5px">In a group: a click selects the group; right-click › Select just this piece.</p>' : '') + '</div>' +
    '<div class="wt-f"><span>Click: select</span><span>Drag: move</span><span>Right-click: more</span></div>';
}

function wtMove(e){
  if (!WT.on) return;
  if (e.buttons){ wtHide(); return; }
  if (WT.card && WT.card.contains(e.target)) return;
  if (e.target && e.target.tagName === 'CANVAS' && W.ren && e.target === W.ren.domElement){
    const now = performance.now();
    if (now - WT.pick < 90) return;            // (a ray into the scene is not free: a few times a second)
    WT.pick = now;
    const h = typeof hitThing === 'function' ? hitThing(e) : null;
    const t = h && h.group && h.group.userData.thing;
    if (t){ WT.at = h.group; wtShow(wtThingHtml(t), e.clientX, e.clientY); } else wtHide();
    return;
  }
  const hit = wtEntry(e.target);
  if (!hit){ wtHide(); return; }
  WT.at = hit.el;
  wtShow(wtCardHtml(hit.card, hit.own), e.clientX, e.clientY);
}

function wtSet(on){
  wtCss();
  WT.on = !!on;
  if (!WT.card){ WT.card = document.createElement('div'); WT.card.className = 'wtcard'; document.body.appendChild(WT.card); }
  document.body.classList.toggle('wt-on', WT.on);
  const b = document.getElementById('t-help'); if (b) b.classList.toggle('on', WT.on);
  if (!WT.on) wtHide();
  else toast('What\'s this? is on: point at anything. Esc or Shift+F1 ends it.');
}

(() => {
  wtCss();
  const nav = document.getElementById('menus');
  if (nav && !document.getElementById('t-help')){
    nav.insertAdjacentHTML('afterend', '<button id="t-help" title="What\'s this? Long tips on everything (Shift+F1)" aria-label="What\'s this?">?</button>');
    document.getElementById('t-help').onclick = () => wtSet(!WT.on);
  }
  document.addEventListener('pointermove', wtMove, true);
  document.addEventListener('pointerdown', () => { if (WT.on) wtHide(); }, true);
  document.addEventListener('wheel', () => { if (WT.on) wtHide(); }, {passive: true, capture: true});
  // (on the window, ahead of the page's own keys: Esc ends it, Shift+F1 switches it, before F1's key sheet sees it)
  window.addEventListener('keydown', e => {
    if (e.key === 'F1' && e.shiftKey){ e.preventDefault(); e.stopImmediatePropagation(); wtSet(!WT.on); return; }
    if (WT.on && e.key === 'Escape') wtSet(false);
  }, true);
  if (typeof MENUS !== 'undefined'){
    const help = MENUS.find(m => m[0] === 'Help');
    if (help && !help[1].some(x => x.label === 'What\'s this?')) help[1].unshift({label: 'What\'s this?', key: 'Shift+F1', checked: () => WT.on, run: () => wtSet(!WT.on)});
  }
})();

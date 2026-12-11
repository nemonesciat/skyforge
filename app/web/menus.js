// ---------- the menu bar, laid out as the Creation Kit's (the owner, 3 Dec 2026: "Yes, CK's menus") ----------
// File, Edit, View, World, NavMesh, Character, Gameplay as the CK has them, then Tools (Skyforge's own makers:
// dungeons, houses, towns, furnishing, prefabs) and Help. Every script still adds its entries where it always has
// (mostly World); this file, loaded last and run again on 'load' for late ones, takes every entry by its label and
// lays the menus out from MENU_PLAN. A label the plan doesn't name stays at the end of the menu its script put it in,
// so nothing is ever lost (the page's console lists them: add them to the plan). Entries whose label changes with
// the state (Undo <change>) stay first in their own menu. Submenus made here ({g, items}) keep their entries short:
// the owner, 30 Nov 2026, "you cant let this shit get too long". A null is a line.
const MENU_PLAN = [
  ['File', ['New plugin…', 'Data…', 'Data folders…', 'Open recent', 'Close', null, 'Save', 'Save As…',
    {g: 'Work in progress', items: ['Save work in progress…', 'Open work in progress…', null, 'Unsaved work…', 'Earlier versions…']},
    null, 'Check my mod', 'Health check', 'Load order…', 'Plugin details…', 'Export text…', 'Import text…', 'Get ready to share…',
    {g: 'Plugin tools', items: ['Light plugin (ESL)…', 'Clean plugin…', 'Update an old mod…', 'Make patch…', 'Merge another plugin in…', null, 'Localization']},
    {g: 'Import', items: ['New sound from a file…', 'New music track from a file…']},
    null, 'Preferences…', 'Skyrim settings…', null, 'Split plugin…', 'Save a part as its own plugin…', 'Show in folder', 'Show backups folder', 'Show Data folder path', null, 'Quit Skyforge']],
  ['Edit', ['Group changes', null, 'Cut', 'Copy', 'Paste', 'Paste in place', 'Duplicate', 'Delete', null,
    'Search and replace…', 'Find Text…', null, 'New record…', 'Revert to the game', 'Move to another cell…', 'Invert selection', 'Lock', 'Unlock all', 'Undo history…', 'Swap with the next like it', 'Swap with the one before', 'Swap through the Object Palette', 'Make a multibound round these', 'Reset rotation', 'Raise by 3', 'Resnap to grid', 'Light radius…', 'Light intensity…', 'Light FOV…', null,
    'Select all', 'Select none', 'Select enable children', 'Select enable parent', null, 'Keys…', 'Coding agents…', 'Agent activity']],
  ['View', ['View settings…', 'Grid', 'Axes', 'Measure', 'Terrain view', null, 'Object Window', 'Second Object Window', 'Bigger preview', 'Cell View', 'Changes', 'Panels', 'Shelf', 'Minimap', null,
    {g: 'Show', items: ['Markers', 'Room bounds', 'The game\'s lights', 'Deleted references', 'Effects (smoke, fire, sparks)', 'Navmesh',
      'Draw calls', 'FPS', null, 'Collision geometry', 'Light radius', 'Selection tint', 'Wireframe', 'Shadows', null, 'Placed things', 'Land', 'Water', 'Trees', 'Grass', 'Fog', null,
      'Current cell only', 'Ghost', 'Show hidden things', 'Show only the selection', 'Show by kind…']},
    {g: 'Camera', items: ['Top view', 'Front view', 'Left view', 'Isometric view', 'Cycle camera view', 'Orthographic', 'Drop the camera', "Load the selection's cell", null, 'Free camera', 'Free camera through walls', null, 'Mouse']},
    {g: 'Sky and light', items: ['Sky', 'Sky and time…', 'Bright light']}, 'Snapping', null,
    'Refresh', 'Render Window', 'Full view', 'Back to the start of this place', 'Close place', {g: 'Layout', items: ['Left dock', 'Right dock', 'Reset layout']}, null,
    "Select only my plugin's things", 'Select only markers', 'Picking…', null, 'Texture use…', 'Scene graph…', null, 'Object Palette', null, 'Theme']],
  ['World', ['Open a place by name…', 'World map', null, 'World properties', 'Regions', 'Weather…', 'Cell properties', 'Generate LOD', 'Far versions for my models…', 'Find a spot near here…', 'Ease steep roads here…', 'Swap ground texture…', 'Large references…', 'Check models…', 'Check this interior', null,
    'Run Havok Sim', 'Update lighting and effects', null, 'Ground brush', 'Water flow…', 'Land…', 'New world from a picture…', 'Road along a line…', 'Dress the whole world…', 'Export height map', 'Import height map…', 'Cell borders', null,
    'New interior…', 'New worldspace…', 'Door to…', null, 'Focus on the selection', "Drop to what's below", null,
    'Play here', 'Play', 'Play here options…', 'Play history…', 'Find what crashes…']],
  ['NavMesh', ['Generate navmesh', 'Generate navmesh, this cell', 'Navmesh the whole world…', null, 'Edit navmesh', 'Select triangle by number…', 'Select joined triangles', 'Select the other triangles', null,
    'Find cover edges', 'Clear cover edges', null, 'Pathing test', 'Pathing test kind…', 'Check navmesh', null, 'Hide this navmesh', 'Show every navmesh', null, 'Finalize cell navmeshes', 'Move selection to separate navmesh', 'Remove cell navmesh…']],
  ['Character', ['Skills and perks…', null, 'Dialogue library…', 'Dialogue views', 'Story Manager', 'Quest aliases…', null,
    'List neutral emotion dialogue…', 'Quest voice asset totals…', 'Quest voice assets…', 'Export quest dialogue…', 'Export relationship data…', 'Export scene scripts…', null,
    'Populate…', 'Face…', 'Update NPC body tint colours', 'Merchant…']],
  ['Gameplay', ['Game settings…', null, 'Scripts', 'Blocks', 'Compile Papyrus scripts…', null, 'Animations', 'Camera Paths', null, 'Magic…', 'Arms and armour…', null,
    'Default objects…', 'Validate forms']],
  ['Tools', ['New quest…', null, 'New dungeon…', 'New house…', 'New building…', 'New town…', 'Make another dungeon', 'Make another house', 'Make another town',
    null, 'Furnish this room…', 'Furnish again', 'Dress it', 'Decal brush', 'Building brushes', 'Make it a player home…', 'Changes over time…',
    null, 'Learn from the game', 'Learn the game’s land',
    null, 'Prefabs', 'Save as a prefab…', 'Make a static collection', 'Merge into one mesh', 'Take apart', null, 'Model Maker…', 'Import a model…', 'Vary…', null, 'Agent chat']],
  ['Help', ["What's this?", 'Keys and mouse', 'Guides', 'Welcome', 'About Skyforge']],
];
// (submenus of other scripts whose entries belong in the plan's menus of their own: Tools › Gameplay › … went to
// the Gameplay and Character menus)
const MENU_FLATTEN = ['Gameplay'];
const MENU_SUBS = {};

function menusArrange(){
  const name = x => x && typeof x.label === 'string' ? x.label : null;
  const pool = new Map(), home = new Map(), fixed = {};
  const add = (it, menu) => {
    const l = name(it);
    if (!l){ (fixed[menu] = fixed[menu] || []).push(it); return; }
    if (!pool.has(l)){ pool.set(l, it); home.set(l, menu); }
  };
  for (const [menu, list] of MENUS){
    for (const it of list){
      if (!it || it.sep) continue;
      if (it._grp || (MENU_FLATTEN.includes(name(it)) && it.sub)){ for (const x of it.sub()) if (x && !x.sep) add(x, menu); continue; }
      add(it, menu);
    }
  }
  const used = new Set();
  const take = l => { const it = pool.get(l); if (it && !used.has(l)){ used.add(l); return it; } return null; };
  const lay = labels => {
    const out = [];
    const line = () => { if (out.length && !out[out.length - 1].sep) out.push(sep); };
    for (const l of labels){
      if (l === null){ line(); continue; }
      if (typeof l === 'object'){
        const grp = MENU_SUBS[l.g] || (MENU_SUBS[l.g] = {label: l.g, _grp: true, items: [], sub: () => grp.items});
        grp.items = lay(l.items);
        if (grp.items.length) out.push(grp);
        continue;
      }
      const it = take(l);
      if (it) out.push(it);
    }
    while (out.length && out[out.length - 1].sep) out.pop();
    while (out.length && out[0].sep) out.shift();
    return out;
  };
  const built = {};
  for (const [menu, labels] of MENU_PLAN) built[menu] = (fixed[menu] || []).concat(fixed[menu] && fixed[menu].length && labels.length ? [sep] : [], lay(labels));
  // (what the plan doesn't name: back at the end of the menu it came from)
  const left = [...pool.keys()].filter(l => !used.has(l));
  const lined = new Set();
  for (const l of left){
    const m = home.get(l);
    if (!built[m]) built[m] = (fixed[m] || []).slice();
    const b = built[m];
    if (!lined.has(m)){ lined.add(m); if (b.length && !b[b.length - 1].sep) b.push(sep); }   // (one line before them)
    b.push(pool.get(l));
  }
  if (left.length) console.debug('menus.js: not in MENU_PLAN, left where they were:', left.map(l => home.get(l) + ' › ' + l).join(', '));
  // (each menu's own list kept, changed in place: other scripts hold them and add to them later)
  const order = MENU_PLAN.map(([m]) => m).concat(MENUS.map(([m]) => m).filter(m => !MENU_PLAN.some(([p]) => p === m)));
  const lists = new Map(MENUS.map(([m, l]) => [m, l]));
  const next = [];
  for (const m of order){
    const items = built[m] || [];
    if (!items.length && !lists.has(m)) continue;
    const list = lists.get(m) || [];
    list.splice(0, list.length, ...items.filter(x => x !== undefined));
    next.push([m, list]);
  }
  MENUS.splice(0, MENUS.length, ...next);
  menusRedraw();
}

// (the menu bar's buttons again, for the menus as they now are: index i opens MENUS[i])
function menusRedraw(){
  const bar = document.getElementById('menus');
  if (!bar) return;
  if (bar.children.length === MENUS.length && [...bar.children].every((d, i) => d.textContent === MENUS[i][0])) return;
  if (typeof menuClose === 'function') menuClose();
  bar.innerHTML = '';
  MENUS.forEach(([name], i) => {
    const d = document.createElement('div'); d.className = 'mb';
    const b = document.createElement('button'); b.textContent = name;
    b.onclick = e => { e.stopPropagation(); MB.open === i ? menuClose() : menuOpen(i); };
    b.onmouseenter = () => { if (MB.open !== null && MB.open !== i) menuOpen(i); };
    d.appendChild(b); bar.appendChild(d);
  });
}
// (older names, for scripts that still call them)
function menusSplit(){ menusArrange(); }
function viewGroup(){ menusArrange(); }

menusArrange();
addEventListener('load', () => setTimeout(menusArrange, 0));

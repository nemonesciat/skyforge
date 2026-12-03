// ---------- the menu bar's split (the owner, 30 Nov 2026: "world is getting too long. We need to split this up") ----------
// Every script adds its entries where it always has (MENUS' World); this file, loaded last, sorts them:
//  - World keeps places, the ground, the map, play and navmesh;
//  - Tools (new, before Help; the right-click menu's "Tools" group already holds the same) takes what makes or
//    changes a lot at once: generators, furnishing, learning from the game, LOD, prefabs, collections;
//  - the panels' openers (Cell View, Object Window, Scripts…) go to the top of View, where the panels are.
// Entries not named here stay where their script put them. Run again on 'load' for entries added late.
const MENU_TOOLS = ['Gameplay', null, 'New quest…', 'New dungeon…', 'New house…', 'New town…', 'Populate…', 'Make another dungeon', 'Make another house', 'Make another town',
  null, 'Furnish this room…', 'Furnish again', 'Make it a player home…', 'Changes over time…',
  null, 'Learn from the game', 'Learn the game’s land', 'Generate LOD',
  null, 'Prefabs', 'Save as a prefab…', 'Make a static collection', 'Merge into one mesh', 'Take apart'];
const MENU_TO_VIEW = ['Cell View', 'Object Window', 'Scripts', 'Dialogue views', 'Story Manager', 'Changes', 'Health check'];

function menusSplit(){
  const world = MENUS.find(m => m[0] === 'World'), view = MENUS.find(m => m[0] === 'View');
  if (!world || !view) return;
  let tools = MENUS.find(m => m[0] === 'Tools');
  if (!tools){
    tools = ['Tools', []];
    const help = MENUS.findIndex(m => m[0] === 'Help');
    MENUS.splice(help >= 0 ? help : MENUS.length, 0, tools);
  }
  const take = label => {
    const i = world[1].findIndex(x => x && x.label === label);
    return i >= 0 ? world[1].splice(i, 1)[0] : null;
  };
  // (Tools, in its order, with a line between groups; what's already there stays)
  const have = new Set(tools[1].filter(x => x && x.label).map(x => x.label));
  let sepNext = false;
  for (const label of MENU_TOOLS){
    if (label === null){ sepNext = tools[1].length > 0; continue; }
    const it = take(label);
    if (!it || have.has(label)) continue;
    if (sepNext && tools[1].length && !tools[1][tools[1].length - 1].sep) tools[1].push(sep);
    sepNext = false;
    tools[1].push(it);
  }
  // (the panels' openers at the top of View, then a line)
  const moved = MENU_TO_VIEW.map(take).filter(Boolean);
  if (moved.length) view[1].push(...moved);           // (viewGroup puts them in their place)
  // (no line at the top or bottom of World, nor two in a row, after the moves; in place: other scripts keep this
  // very list and add to it later)
  const w = world[1];
  for (let i = w.length - 1; i >= 0; i--)
    if (w[i] && w[i].sep && (i === 0 || i === w.length - 1 || (w[i - 1] && w[i - 1].sep))) w.splice(i, 1);
  viewGroup();
  menusRedraw();
}

// (Menus short, the owner, 30 Nov 2026: "you cant let this shit get too long". View: the docks under Layout ›, what
// the Render Window draws under Show ›; the panels' openers stay at the top, one click away. File: saving aside and
// ways back under Work in progress ›, the plugin's jobs under Plugin tools ›, sounds and music under Import ›.
// Anything not named here keeps going, after these. Keys are unchanged; a submenu shows them too.)
const MENU_GROUPS = {
  View: {
    groups: {
      'Layout': ['Left dock', 'Right dock', 'Reset layout'],
      'Camera': ['Free camera', 'Free camera through walls', null, 'Mouse'],
      'Show': ['Markers', 'Room bounds', 'The game\'s lights', 'Deleted references', 'Effects (smoke, fire, sparks)', 'Navmesh',
        'Draw calls', null, 'Collision geometry', 'Light radius', 'Wireframe', null, 'Placed things', 'Land', 'Water', 'Fog', null,
        'Show hidden things'],
    },
    order: ['Panels', ...MENU_TO_VIEW, 'Shelf', null, 'Full view', 'Back to the start of this place', 'Layout', null,
      "Select only my plugin's things",
      'Show', 'Camera', 'Snapping', null, 'Theme'],
  },
  File: {
    groups: {
      'Work in progress': ['Save work in progress…', 'Open work in progress…', null, 'Unsaved work…', 'Earlier versions…'],
      'Plugin tools': ['Light plugin (ESL)…', 'Clean plugin…', 'Update an old mod…', 'Make patch…', 'Merge another plugin in…',
        null, 'Localization'],
      'Import': ['New sound from a file…', 'New music track from a file…'],
    },
    order: ['New plugin…', 'Data…', 'Data folders…', 'Open recent', 'Close', null, 'Save', 'Save As…', 'Work in progress', null,
      'Check my mod', 'Load order…', 'Plugin details…', 'Get ready to share…', 'Plugin tools', 'Import', null,
      'Show in folder', 'Show Data folder path'],
  },
};
const MENU_SUBS = {};
function viewGroup(){ for (const m of Object.keys(MENU_GROUPS)) menuGroup(m); }
function menuGroup(menu){
  const found = MENUS.find(m => m[0] === menu), spec = MENU_GROUPS[menu];
  if (!found) return;
  const subs = MENU_SUBS[menu] || (MENU_SUBS[menu] = {});
  const v = found[1], name = x => x && typeof x.label === 'string' ? x.label : null;
  for (const [g, labels] of Object.entries(spec.groups)){
    const grp = subs[g] || (subs[g] = {label: g, items: [], sub: () => grp.items});
    const got = new Map(grp.items.filter(x => !x.sep).map(x => [x.label, x]));
    for (const l of labels){
      if (l === null) continue;
      const i = v.findIndex(x => name(x) === l);
      if (i >= 0 && !got.has(l)) got.set(l, v.splice(i, 1)[0]);
    }
    // (in the order named, a line where one is asked for between items that are there)
    grp.items = [];
    for (const l of labels){
      if (l === null){ if (grp.items.length && !grp.items[grp.items.length - 1].sep) grp.items.push(sep); continue; }
      if (got.has(l)) grp.items.push(got.get(l));
    }
    for (const [l, it] of got) if (!labels.includes(l)) grp.items.push(it);
    if (grp.items.length && grp.items[grp.items.length - 1].sep) grp.items.pop();
  }
  // (the menu again in its order, in place: other scripts hold this very list)
  const rest = v.filter(x => x && !x.sep && !spec.order.includes(name(x)) && !subs[name(x)]);
  const byName = new Map(v.filter(x => name(x)).map(x => [name(x), x]));
  for (const g of Object.keys(subs)) if (subs[g].items.length) byName.set(g, subs[g]);
  const out = [];
  for (const l of spec.order){
    if (l === null){ if (out.length && !out[out.length - 1].sep) out.push(sep); continue; }
    if (byName.has(l)) out.push(byName.get(l));
  }
  if (rest.length){ if (out.length && !out[out.length - 1].sep) out.push(sep); out.push(...rest); }
  while (out.length && out[out.length - 1].sep) out.pop();
  v.splice(0, v.length, ...out);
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

menusSplit();
addEventListener('load', () => setTimeout(menusSplit, 0));

// ---------- the menu bar's split (the owner, 30 Nov 2026: "world is getting too long. We need to split this up") ----------
// Every script adds its entries where it always has (MENUS' World); this file, loaded last, sorts them:
//  - World keeps places, the ground, the map, play and navmesh;
//  - Tools (new, before Help; the right-click menu's "Tools" group already holds the same) takes what makes or
//    changes a lot at once: generators, furnishing, learning from the game, LOD, prefabs, collections;
//  - the panels' openers (Cell View, Object Window, Scripts…) go to the top of View, where the panels are.
// Entries not named here stay where their script put them. Run again on 'load' for entries added late.
const MENU_TOOLS = ['New dungeon…', 'New town…', 'Populate…', 'Make another dungeon', 'Make another town',
  null, 'Furnish this room…', 'Furnish again',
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
  if (moved.length){
    const at = view[1].findIndex(x => x && x.label === 'Panels');
    view[1].splice(at >= 0 ? at + 1 : 0, 0, ...moved, sep);
  }
  // (no line at the top or bottom of World, nor two in a row, after the moves; in place: other scripts keep this
  // very list and add to it later)
  const w = world[1];
  for (let i = w.length - 1; i >= 0; i--)
    if (w[i] && w[i].sep && (i === 0 || i === w.length - 1 || (w[i - 1] && w[i - 1].sep))) w.splice(i, 1);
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

menusSplit();
addEventListener('load', () => setTimeout(menusSplit, 0));

// ---------- help: the guides (web/docs/*.md), read in a window with the list beside them ----------
const GUIDES = [
  ['getting-started', 'Getting started', 'folder'],
  ['plugin-and-files', 'Your plugin and its files', 'file'],
  ['getting-around', 'Getting around', 'map'],
  ['the-view', 'The view and its panels', 'eye'],
  ['editing-things', 'Placing and changing things', 'move'],
  ['shaping-the-land', 'Shaping the land', 'terrain'],
  ['large-references', 'Large references: detail far away', 'eye'],
  ['far-versions', 'Far versions: the switch you don\'t see', 'layers'],
  ['weathers', 'Weathers of your own', 'sun'],
  ['new-places', 'New places and doors', 'door'],
  ['dungeon-styles', 'Making a dungeon style of your own', 'door'],
  ['characters-and-quests', 'Characters, quests and the game\'s rules', 'person'],
  ['playing-it', 'Trying it in the game', 'play'],
  ['skyrim-settings', 'Skyrim\'s settings', 'gear'],
  ['scripts', 'Scripts', 'file'],
  ['blocks', 'Blocks: scripts without typing', 'list'],
  ['scripting', 'Scripting and automation', 'keyboard'],
  ['coding-agents', 'Making a mod with a coding agent', 'person'],
  ['agent-chat', 'Agent chat: a model on your own PC', 'person'],
  ['agent-tools', 'Agent tools: everything an agent can do', 'list'],
];
const TIPS = [
  'Ground card › Scatter › Fill covers a selected planter, ledge or table with what\'s in the scatter list, laid as the brush lays it.',
  'Hold the right button and turn the wheel to set how fast the camera flies.',
  'The Object Window\'s preview opens bigger in a window of its own: its full-view button, or double-click it. Drag turns the model.',
  'Model Maker and Import a model have Spots and lights: click where a person sits or sleeps to make Furniture, add a light point for a Light, or Glow to make eyes and runes shine.',
  'World › Weather… edits a weather with its sky shown: change a colour or the fog and the Render Window follows at once. Copy makes a weather of your own.',
  'View › Terrain view (F8) shows the ground from above with slope colours, contour lines and the cell grid. The Ground card works in it; Perspective splits it with an angled view.',
  'Learn from the game (Tools) measures the game’s interiors once per load order and keeps it: furnishing and new dungeons wait for it the first time. The bar at the bottom says how long is left.',
  'Tools › Agent chat (Alt+A) lets a model running on your own PC in Ollama build things in Skyforge while you watch: every step is one Undo.',
  'World › Large references… keeps your big cliffs, rocks and giant trees in full detail far beyond the 5 × 5 cells round you, as Skyrim does with its mountains.',
  'A static\'s Distant models › Make from the model builds its far versions from its own mesh, so walking up to it doesn\'t show the switch.',
  'Select a rock and press ] (or Alt+wheel, as in the Creation Kit): it becomes the next rock of its family, in place. [ goes back, Esc undoes the run.',
  'File › Export text writes your plugin’s dialogue, names or quest journal as a spreadsheet table; Import text reads it back, translated or fixed, as one Undo.',
  'Cell View’s Visible only and Selected only cut the object list down to what you can see, or what you picked.',
  'Used to the Creation Kit? Preferences › Mouse › Creation Kit: Shift+move circles the selection, Space+move slides, Z X Y held while dragging pick the axis.',
  'Shift+Q, then click a thing: new pieces snap to its grid, turned as it is. Click empty space to stop.',
  'A mod’s scripts packed in its BSA open in the Scripts panel as they are: no unpacking needed.',
  'Tools › Model Maker… makes a new model in Skyforge: a hut, a jetty, a market stall, shaped with sliders and sculpted, with its collision and a record ready to place.',
  'Tools › Import a model… brings in a .glb or .gltf from an AI tool or Blender (or a .nif): reduced to a triangle budget, textured with its carving kept in a normal map, given collision and a record.',
  'Tools › Vary… turns one tree or plant into a family of variants, so a forest isn’t one tree copied.',
  'Right-click a table or shelf › Dress it: a whole set of things the game itself put on that piece, settled by Havok.',
  'Shift+B is the Decal brush: blood, scorch marks and painted symbols onto walls and floors; Ctrl+drag rubs them out.',
  'Something drawn black or wrong? Right-click it › Texture report, and Copy it into your bug report.',
  'Building a room by hand? The shelf’s Build tab: Floor paints the floor and its walls follow, Wall and Doorway draw inside, Stairs and ▲ go up a storey, Roof tops it off.',
  'Gameplay › Blocks: scripts without typing. When this is used, do that: Skyforge makes it a link, the game’s own script or its own blocks.',
  'Pieces of your own can build dungeons: twin each to a game piece in a style file (Help › Making a dungeon style of your own).',
  'Ctrl+K finds more than names: type a grid cell like 0, -2, a town, a map marker or a worldspace and go straight there.',
  'Help › Agent tools lists everything a coding agent can do in Skyforge, tool by tool.',
  'New town › Street › Draw it: draw your own streets on the map and the houses line up along them, along the game’s roads too.',
  'The Land card keeps the ground under buildings and roads, so a town never sinks: untick Keep to shape under them anyway.',
  'Shaping land round Whiterun or another walled city? Do it from Tamriel: the city’s own worldspace only shows inside its walls.',
  'Character › Dialogue library: every line in the game, by who says it, with its voice to hear or export.',
  'Right-click anything: everything that applies to it is there, with a search box.',
  'F4 shows every thing’s collision: what the player actually bumps into.',
  'Building at an angle? Right-click a piece › Snap to this one, and the grid turns to match it.',
  'With several things selected, press - and the Reference card changes all of them at once.',
  'Tools › Changes over time: make a place change when the player walks up, pulls a lever or comes back days later.',
  'Any record’s editor ID can be changed: Skyforge asks whether you mean a new record or a rename.',
  'Unsaved edits survive a closed window: Skyforge offers them back when it starts.',
  'Play here takes your unsaved edits with it in a test copy: no need to save first.',
  'In Whiterun\'s middle the game hides its ground under street meshes: press U over it to show it.',
  'Shift+F opens your favourite right-click entries; star one in any right-click menu to add it.',
  'Alt+← goes back to the last place you were.',
  'G and R grab what\'s selected: move or turn with the mouse, X Y Z to lock an axis.',
  'What grows here (Ground card, Scatter) copies the trees and rocks round you.',
  'Export height map, shape it in another tool, import it back: it lands where it came from.',
  'View › Camera › Mouse switches to Creation Kit or Blender style controls.',
];

// (just enough Markdown for the guides: headings, lists, paragraphs, bold, emphasis, code)
function mdHtml(md){
  const inline = t => esc(t).replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/\*([^*]+)\*/g, '<i>$1</i>');
  const out = [];
  let list = null, para = [], code = null;
  const flush = () => {
    if (para.length){ out.push('<p>' + inline(para.join(' ')) + '</p>'); para = []; }
    if (list){ out.push(`<${list.tag}${list.start > 1 ? ` start="${list.start}"` : ''}>` + list.items.map(i => '<li>' + inline(i) + '</li>').join('') + `</${list.tag}>`); list = null; }
  };
  for (const raw of md.split(/\r?\n/)){
    const ln = raw.trimEnd();
    let m;
    if (/^```/.test(ln.trim())){           // (a fenced block: shown as it is, for commands and example code)
      if (code){ out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>'); code = null; }
      else { flush(); code = []; }
      continue;
    }
    if (code){ code.push(raw); continue; }
    if (!ln.trim()){ flush(); continue; }
    if ((m = ln.match(/^(#{1,3}) (.*)/))){ flush(); out.push(`<h${m[1].length + 1}>${inline(m[2])}</h${m[1].length + 1}>`); continue; }
    if ((m = ln.match(/^(\s*)([-*]|\d+\.) (.*)/))){
      if (para.length) flush();
      const tag = /\d/.test(m[2]) ? 'ol' : 'ul';
      if (!list || list.tag !== tag){ flush(); list = {tag, items: [], start: tag === 'ol' ? parseInt(m[2], 10) : 1}; }   // (a numbered list goes on from its own first number)
      list.items.push(m[3]);
      continue;
    }
    if (list && /^\s+\S/.test(raw)){ list.items[list.items.length - 1] += ' ' + ln.trim(); continue; }
    para.push(ln.trim());
  }
  flush();
  return out.join('');
}

async function guides(which, heading){
  const box = document.createElement('div');
  box.className = 'guides';
  box.innerHTML = `<div class="g-list">${GUIDES.map(([k, t, ic]) => `<button data-g="${k}">${icon(ic)}<span>${esc(t)}</span></button>`).join('')}</div><div class="g-page"></div>`;
  const show = async k => {
    for (const b of box.querySelectorAll('[data-g]')) b.classList.toggle('on', b.dataset.g === k);
    const page = box.querySelector('.g-page');
    try {
      const r = await fetch('/web/docs/' + k + '.md');
      page.innerHTML = r.ok ? mdHtml(await r.text()) : '<div class="empty-note">That guide is missing</div>';
    } catch (e){ page.innerHTML = '<div class="empty-note">Couldn\'t read the guide</div>'; }
    page.scrollTop = 0;
    // (opened at a section: a card's ? button goes straight to its own steps)
    const h = heading && [...page.querySelectorAll('h1, h2, h3')].find(x => x.textContent.trim().toLowerCase().startsWith(heading.toLowerCase()));
    if (h) setTimeout(() => { page.scrollTop = h.offsetTop - page.offsetTop - 6; }, 0);
    heading = null;
    localStorage.setItem('skyforge-guide', k);
  };
  for (const b of box.querySelectorAll('[data-g]')) b.onclick = () => show(b.dataset.g);
  show(which || localStorage.getItem('skyforge-guide') || GUIDES[0][0]);
  await dialog({title: 'Guides', body: box, width: 820, buttons: [['Close', true, true]]});
}
(() => {
  const help = MENUS.find(m => m[0] === 'Help')[1];
  help.splice(1, 0, {label: 'Guides', run: () => guides()});
})();

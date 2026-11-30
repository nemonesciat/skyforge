// ---------- skill trees (AVIF perk nodes): an actor value's sheet, Skill tree tab ----------
// The tree drawn as the game's constellation, simply: a star a perk at its grid place (XNAM/YNAM, plus the HNAM/VNAM
// offsets), a line from each node to those it leads to (CNAM). Click a star to pick it; drag it to move it (Snap: whole
// grid steps, off: offsets kept); Connect then click another star to link or unlink them; Add a perk puts one in,
// led to from the picked star (or the tree's root); Remove takes the picked one out. One Undo each. The game's perk
// menus only show perks that stand in a tree: the perk sheet says when one doesn't.
const ST = {sel: null, connect: false, snap: localStorage.getItem('skyforge-st-snap') !== '0'};
const ST_CELL = 78, ST_PAD = 46;

// (ctx: the tree's record {key, rec} and what a picked star does (onPick); the sheet's own is CS. gameplay.js's
// Skills and perks window draws trees with its own)
function stNodes(ctx){ ctx = ctx || CS; return ((ctx.rec.plain.find(f => f.path === 'PNAM') || {}).value) || []; }
// (a node as the server takes it back: form keys, the row it came from)
function stPlain(n){
  const k = v => Array.isArray(v) ? v[0] : (v || '');
  const o = {perk: k(n.perk), skill: k(n.skill), flags: n.flags ?? 1, x: n.x ?? 0, y: n.y ?? 0, h: n.h ?? 0, v: n.v ?? 0, id: n.id ?? 0, links: (n.links || []).slice()};
  if (n._n !== undefined) o._n = n._n;
  return o;
}
async function stSend(nodes, label, ctx){
  ctx = ctx || CS;
  const got = await post('/api/record/edit', {key: ctx.key, set: {PNAM: nodes}, label});
  if (got.error){ fail(got.error); return false; }
  ctx.rec.plain = got.plain; ctx.rec.changed = true;
  showEdits(got.edits);
  return true;
}
// (a perk put into a tree's list: led to from the star `from` (or the root), at the free grid spot nearest above it)
function stAddTo(list, k, from, skill){
  const gx = n => n.x + (n.h || 0), gy = n => n.y + (n.v || 0);
  const drawn = list.filter(n => n.perk);
  const id = Math.max(0, ...list.map(n => n.id)) + 1;
  const want = from ? {x: Math.round(gx(from)), y: Math.round(gy(from)) + 1} : {x: 0, y: 0};
  const taken = (x, y) => drawn.some(n => Math.abs(gx(n) - x) < 0.6 && Math.abs(gy(n) - y) < 0.6);
  let spot = null;
  for (let d = 0; d < 40 && !spot; d++)
    for (let dy = -d; dy <= d && !spot; dy++) for (let dx = -d; dx <= d && !spot; dx++){
      const x = want.x + dx, y = want.y + dy;
      if (Math.max(Math.abs(dx), Math.abs(dy)) === d && x >= 0 && y >= 0 && !taken(x, y)) spot = {x, y};
    }
  const fromRow = from ? list.find(n => n.id === from.id) : list.find(n => !n.perk);
  if (fromRow) fromRow.links.push(id);
  // (its skill is this actor value, as every node of the game's trees)
  list.push({perk: k, skill, flags: 1, x: spot.x, y: spot.y, h: 0, v: 0, id, links: []});
  return id;
}

CS_DRAW.tree = (box, ctx) => {
  ctx = ctx || CS;
  const nodes = stNodes(ctx);
  const ok = n => n.perk && n.perk[0] && Math.abs(n.x) < 60 && Math.abs(n.y) < 60;     // (the root has no perk)
  const drawn = nodes.filter(ok);
  const root = nodes.find(n => !(n.perk && n.perk[0]));
  const gx = n => n.x + (n.h || 0), gy = n => n.y + (n.v || 0);
  const maxX = Math.max(4, ...drawn.map(gx)) + 1, maxY = Math.max(3, ...drawn.map(gy)) + 1;
  const px = n => ST_PAD + gx(n) * ST_CELL, py = n => ST_PAD + (maxY - gy(n)) * ST_CELL;
  const W = ST_PAD * 2 + maxX * ST_CELL, H = ST_PAD * 2 + maxY * ST_CELL;
  const byId = new Map(nodes.map(n => [n.id, n]));
  if (ST.sel !== null && !byId.has(ST.sel)) ST.sel = null;
  const sel = ST.sel !== null ? byId.get(ST.sel) : null;
  const lines = [];
  for (const n of drawn) for (const l of n.links || []){
    const t = byId.get(l);
    if (t && ok(t)) lines.push(`<line x1="${px(n)}" y1="${py(n)}" x2="${px(t)}" y2="${py(t)}"/>`);
  }
  const short = s => s.length > 16 ? s.slice(0, 15) + '…' : s;
  const grid = [];
  for (let x = 0; x <= maxX; x++) grid.push(`<line x1="${ST_PAD + x * ST_CELL}" y1="${ST_PAD}" x2="${ST_PAD + x * ST_CELL}" y2="${H - ST_PAD}"/>`);
  for (let y = 0; y <= maxY; y++) grid.push(`<line x1="${ST_PAD}" y1="${ST_PAD + y * ST_CELL}" x2="${W - ST_PAD}" y2="${ST_PAD + y * ST_CELL}"/>`);
  const firsts = new Set(root ? root.links : []);
  box.innerHTML = `<div class="stree">` +
    `<div class="stree-bar"><button data-a="add" title="Add a perk to the tree, led to from the picked star (or the root)">${icon('plus')} Add a perk</button>` +
    `<button data-a="connect" class="${ST.connect ? 'on' : ''}" ${sel ? '' : 'disabled'} title="Link the picked star to another: click it next (again to unlink)">${icon('turn')} Connect</button>` +
    `<button data-a="rm" ${sel ? '' : 'disabled'} title="Take the picked perk out of the tree">${icon('trash')} Remove</button>` +
    `<label title="Moving snaps to whole grid steps"><input type="checkbox" data-a="snap" ${ST.snap ? 'checked' : ''}>Snap</label>` +
    `<span class="stree-n">${drawn.length} perks</span></div>` +
    `<div class="stree-info">${sel ? `${icon('star')}<a data-go="${esc(sel.perk[0])}">${esc(sel.perk[1] || sel.perk[0])}</a>` +
      `<span>place ${+(gx(sel)).toFixed(2)}, ${+(gy(sel)).toFixed(2)} · leads to ${(sel.links || []).length}</span>` +
      (ST.connect ? '<em>Click the star to link to (Esc: stop)</em>' : '') : '<span>Click a star to pick it; drag it to move it</span>'}</div>` +
    `<div class="stree-view"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet"><g class="stree-grid">${grid.join('')}</g><g class="stree-lines">${lines.join('')}</g>` +
    drawn.map(n => `<g class="stree-node${n.id === ST.sel ? ' on' : ''}${firsts.has(n.id) ? ' first' : ''}" data-id="${n.id}" transform="translate(${px(n)},${py(n)})">` +
      `<title>${esc(n.perk[1] || n.perk[0])}${firsts.has(n.id) ? ' (where the tree starts)' : ''}</title><circle r="13" class="halo"/><circle r="7"/>` +
      `<text y="24">${esc(short(n.perk[1] || n.perk[0]))}</text></g>`).join('') +
    `</svg></div>` +
    (nodes.some(n => n.perk && n.perk[0] && !ok(n)) ? `<p class="note">Some nodes stand off the grid (their places are out of range) and aren't drawn.</p>` : '') + `</div>`;

  const svg = box.querySelector('.stree-view svg');
  const redraw = () => CS_DRAW.tree(box, ctx);
  const send = async (list, label) => { if (await stSend(list, label, ctx)) redraw(); };
  const all = () => stNodes(ctx).map(stPlain);
  box.querySelector('[data-a=snap]').onchange = e => { ST.snap = e.target.checked; localStorage.setItem('skyforge-st-snap', ST.snap ? '1' : '0'); };
  box.querySelector('[data-a=connect]').onclick = () => { ST.connect = !ST.connect; redraw(); };
  box.querySelector('[data-a=rm]').onclick = () => {
    if (!sel) return;
    const list = all().filter(n => n.id !== sel.id);
    for (const n of list) n.links = n.links.filter(l => l !== sel.id);
    ST.sel = null; ST.connect = false;
    send(list, 'Take ' + (sel.perk[1] || 'a perk') + ' out of the tree');
  };
  box.querySelector('[data-a=add]').onclick = async e => {
    const k = await pickRecord(e.currentTarget, ['PERK'], 'Add a perk to the tree');
    if (!k) return;
    const list = all();
    if (list.some(n => n.perk === k)) return toast('That perk is in this tree already');
    const id = stAddTo(list, k, sel, ctx.key);
    ST.sel = id;
    send(list, 'Add a perk to the tree');
  };
  // (a star: click picks it (or links to it while connecting); a drag moves it)
  for (const g of svg.querySelectorAll('.stree-node')){
    g.onpointerdown = e => {
      e.preventDefault();
      const id = +g.dataset.id, n = byId.get(id);
      // (the picture is scaled to fit: the mouse's move in the picture's own units)
      const m = svg.getScreenCTM().inverse(), toSvg = (x, y) => new DOMPoint(x, y).matrixTransform(m);
      const s0 = toSvg(e.clientX, e.clientY), x0 = e.clientX, y0 = e.clientY;
      let moved = false, at = null;
      g.setPointerCapture(e.pointerId);
      g.onpointermove = ev => {
        if (!moved && Math.hypot(ev.clientX - x0, ev.clientY - y0) < 4) return;
        moved = true;
        const s1 = toSvg(ev.clientX, ev.clientY), dx = s1.x - s0.x, dy = s1.y - s0.y;
        let fx = (px(n) + dx - ST_PAD) / ST_CELL, fy = maxY - (py(n) + dy - ST_PAD) / ST_CELL;
        if (ST.snap){ fx = Math.round(fx); fy = Math.round(fy); }
        at = {fx, fy};
        g.setAttribute('transform', `translate(${ST_PAD + fx * ST_CELL},${ST_PAD + (maxY - fy) * ST_CELL})`);
        for (const l of svg.querySelectorAll('.stree-lines line')) l.style.opacity = .35;
      };
      g.onpointerup = () => {
        g.onpointermove = g.onpointerup = null;
        if (moved && at){
          const list = all(), row = list.find(m => m.id === id);
          const x = Math.round(at.fx), y = Math.round(at.fy);
          Object.assign(row, {x, y, h: ST.snap ? 0 : +(at.fx - x).toFixed(3), v: ST.snap ? 0 : +(at.fy - y).toFixed(3)});
          ST.sel = id;
          return send(list, 'Move ' + (n.perk[1] || 'a perk') + ' in the tree');
        }
        if (ST.connect && sel && id !== sel.id){
          const list = all(), row = list.find(m => m.id === sel.id);
          const had = row.links.includes(id);
          row.links = had ? row.links.filter(l => l !== id) : row.links.concat([id]);
          ST.connect = false;
          return send(list, (had ? 'Unlink ' : 'Link ') + (sel.perk[1] || '') + ' and ' + (n.perk[1] || ''));
        }
        ST.sel = id;
        redraw();
        if (ctx.onPick) ctx.onPick(n);
      };
    };
  }
  svg.onpointerdown = e => { if (e.target === svg || e.target.closest('.stree-grid')){ ST.sel = null; ST.connect = false; redraw(); } };
  if (ctx.drawn) ctx.drawn(box, sel);
};
addEventListener('keydown', e => {
  if (e.key === 'Escape' && ST.connect && CS.el && CS.el.querySelector('.stree')){
    e.stopPropagation(); ST.connect = false; CS_DRAW.tree(CS.el.querySelector('.cs-b'));
  }
}, true);

// (the Record panel: the tree's node count, and a button to its picture on the sheet)
RP_KINDS.perktree = (el, f, r) => {
  const n = f.value.filter(x => x.perk && x.perk[0]).length;
  el.innerHTML = `<button class="rp-add" title="The tree drawn: add, connect, move and remove perks">${icon('layers')} ${n} perks: open the tree</button>`;
  el.querySelector('button').onclick = () => { CS.tab.AVIF = 'tree'; characterSheet(r.key); };
};

// (a perk's sheet says which skill trees it stands in, or that it's in none: the game's perk menus show only those)
{
  const _csTab = csTab;
  csTab = async (box, ...rest) => {
    const out = await _csTab(box, ...rest);
    if (CS.rec && CS.rec.type === 'PERK' && (CS.tab.PERK || 'details') === 'details'){
      const key = CS.key, t = await get('/api/perk/trees?key=' + encodeURIComponent(key)).catch(() => null);
      if (!t || CS.key !== key || !box.isConnected) return out;
      const note = document.createElement('div');
      note.className = 'stree-perk' + (t.trees.length ? '' : ' none');
      note.innerHTML = t.trees.length
        ? `${icon('layers')}<span>In the skill tree of ${t.trees.map(x => `<a data-go="${esc(x.key)}">${esc(x.name)}</a>`).join(', ')}</span>`
        : `${icon('warn')}<span>Not in any skill tree: the game's perk menus show only perks that stand in one (an actor value's Skill tree tab)</span>`;
      box.prepend(note);
    }
    return out;
  };
}

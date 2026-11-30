// ---------- Merchant: right-click a person › Merchant… (merchants.py) ----------
// The card makes them a vendor the way the game's own are made: a vendor faction (hours, where they sell, what they
// buy), a merchant chest of their own (persistent, under their feet, as the game hides its shops' chests) and their
// job factions, so the game's own "What have you got for sale?" line comes to them. The kinds are the game's
// (general goods, blacksmith, apothecary, inn…), each filled in from one of its vendors, and the one that fits the
// person (their job, class, the place's owners and kind, the workbench near) is picked first. One of the game's
// vendors shows (and changes) their own setup. Make / Apply is one Undo. Also: the Object Window's right-click on a
// character, Tools › Merchant… for the person selected.
ICONS.coin = 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v10 M15 9.5c0-1.4-1.3-2-3-2s-3 .8-3 2 1.3 1.8 3 2.2 3 1 3 2.3-1.3 2-3 2-3-.7-3-2';
const MER = {on: false, key: null, card: null, f: null, busy: false, like: '', box: null};
// (where the card draws: its own window, or the character sheet's Merchant tab (MER.box, set by the tab))
const merBox = () => MER.box && MER.box.isConnected ? MER.box : $('merch');
const MER_WHERE = [['cell', 'In this place', 'Only in the interior they stand in (the game\'s shops: 98 of its vendors)'],
                   ['near', 'Near them', 'Within the radius of where they stand (the game\'s stalls and forges)'],
                   ['self', 'Wherever they are', 'Anywhere, at the hours (the game\'s caravans and travellers)']];

function merchantOf(key){ return merchantOpen(key); }
async function merchantOpen(key, into){
  if (!key){ toast('Select a person first'); return; }
  MER.box = into || null;
  if (!into){
    if (!$('merch')) $('gb').insertAdjacentHTML('afterend', '<div id="merch"></div>');
    if (!CARDWIN.merch) cardWindow($('merch'), 'merch', 'Merchant', 'coin', merchantClose);
  }
  const box = merBox();
  MER.on = true; MER.key = key; MER.card = null; MER.f = null; MER.like = '';
  box.classList.add('on');
  box.innerHTML = `<div class="gb-h">${icon('coin')}<b>Merchant</b><span class="sp"></span>${cardDockBtn('merch')}<button class="ib" data-m="close" title="Close (Esc)">${icon('x')}</button></div><div class="mc-wait">Reading their setup…</div>`;
  box.onclick = merClick; box.onchange = merChange; box.oninput = merInput;
  const at = S.openCell ? `&cell=${encodeURIComponent(S.openCell)}&p=${encodeURIComponent(merCamPoint().join(','))}` : '';
  let c;
  try { c = await get('/api/merchant?key=' + encodeURIComponent(key) + at); }
  catch (e){ fail(e); merchantClose(); return; }
  if (MER.key !== key) return;
  MER.card = c;
  merFill(c.current ? Object.assign({}, c.current) : merFromKind(c.kind));
  merDraw();
}
function merchantClose(){
  MER.on = false; MER.key = null;
  if ($('merch')) $('merch').classList.remove('on');
  MER.box = null;
}
function merCamPoint(){
  try { const t = W.cam.position; return [t.x, t.y, t.z].map(v => Math.round(v)); } catch (e){ return [0, 0, 0]; }
}
function merKind(id){ return (MER.card.kinds || []).find(k => k.id === id); }
function merFromKind(id){
  const k = merKind(id) || MER.card.kinds[0];
  const s = Object.assign({}, k.setup, {kind: k.id});
  const p = MER.card.person;
  // (where: their own place when they stand in an interior; outside near themselves, as the game's stalls; a caravan anywhere)
  if (k.id === 'caravan') s.where = 'self';
  else if (p.interior) s.where = 'cell';
  else { s.where = 'near'; if (!s.radius) s.radius = 512; }
  if (s.where === 'cell') s.radius = 0;
  return s;
}
function merFill(s){
  MER.f = {kind: s.kind || MER.card.kind, open: s.open, close: s.close, radius: s.radius || 0, where: s.where,
           stolen: !!s.stolen, inverted: !!s.inverted, vend: s.vend || '', buys: (s.buys || []).map(x => Object.assign({}, x)),
           gold: s.gold || '', stock: (s.stock || []).map(x => Object.assign({}, x)), respawn: s.respawn !== false,
           target: s.where === 'near' && s.fact && MER.card.current && s.fact === MER.card.current.fact ? s.target : ''};
  if (!MER.card.person.interior && MER.f.where === 'cell') MER.f.where = 'near';
}

function merDraw(){
  const box = merBox(); if (!box || !MER.on || !MER.card) return;
  const c = MER.card, f = MER.f, p = c.person, cur = c.current;
  const kinds = c.kinds.map(k => `<option value="${k.id}" ${k.id === f.kind ? 'selected' : ''} title="${esc(k.why)}">${esc(k.label)}${k.id === c.kind ? ' ★' : ''}</option>`).join('');
  const sug = merKind(c.kind);
  const why = `Fits ${esc(p.name)}: ${(c.why || []).join('; ')}`;
  const likes = `<option value="">${cur ? 'Their own (' + esc(cur.edid) + ')' : 'The kind’s own (' + esc((merKind(f.kind) || {}).from || '') + ')'}</option>` +
    c.vendors.map(v => `<option value="${esc(v.fact)}" ${v.fact === MER.like ? 'selected' : ''} title="${esc(v.edid)}">${esc(v.name)}${v.kind ? ' · ' + esc((merKind(v.kind) || {}).label || v.kind) : ''}</option>`).join('');
  const lists = c.lists.map(l => `<option value="${esc(l.key)}" ${l.key === f.vend ? 'selected' : ''}>${esc(l.edid)}</option>`).join('') +
    (f.vend && !c.lists.some(l => l.key === f.vend) ? `<option value="${esc(f.vend)}" selected>Their own list</option>` : '');
  const gold = `<option value="">None</option>` + c.gold.map(g => `<option value="${esc(g.key)}" ${g.key === f.gold ? 'selected' : ''}>${esc(g.edid.replace(/^VendorGold/, '') || g.edid)}</option>`).join('') +
    (f.gold && !c.gold.some(g => g.key === f.gold) ? `<option value="${esc(f.gold)}" selected>${esc(f.gold)}</option>` : '');
  const where = MER_WHERE.map(([k, l, t]) => `<option value="${k}" ${k === f.where ? 'selected' : ''} ${k === 'cell' && !p.interior ? 'disabled' : ''} title="${esc(t)}">${l}</option>`).join('');
  const notes = [];
  if (p.templated) notes.push('Their factions come from their template: the template must be changed instead');
  if (!p.ref) notes.push(p.cell ? 'Not placed: the chest goes in the open place' : 'Not placed anywhere: place them first');
  if (cur && cur.shared > 1) notes.push(`Their chest is shared by ${cur.shared} vendor factions: its stock changes for all`);
  box.innerHTML = `<div class="gb-h">${icon('coin')}<b>Merchant</b><em class="mc-who" title="${esc(p.npc)}">${esc(p.name)}</em><span class="sp"></span>${cardDockBtn('merch')}<button class="ib" data-m="close" title="Close (Esc)">${icon('x')}</button></div>` +
    `<div class="mc-note" title="${esc(why)}">${cur ? 'A vendor: ' + esc(cur.edid) + ' · ' : ''}${esc(p.cell_name || 'nowhere')}${sug ? ' · suits ' + esc(sug.label.toLowerCase()) : ''}</div>` +
    `<label class="mc-row"><span>Kind</span><select data-m="kind" title="${esc(why)}">${kinds}</select></label>` +
    `<label class="mc-row"><span>Like</span><select data-m="like" title="Use an existing vendor's setup: hours, what they buy, gold and stock">${likes}</select></label>` +
    `<div class="mc-row"><span>Hours</span><input type="number" min="0" max="24" value="${f.open}" data-m="open" title="Opens (hour, 0-24)"><em>to</em><input type="number" min="0" max="24" value="${f.close}" data-m="close" title="Closes (hour, 0-24; 0 to 24 = all day: a shop's door and the person's day still decide)"></div>` +
    `<div class="mc-row"><span>Sells</span><select data-m="where">${where}</select>` +
      (f.where === 'cell' ? '' : `<input type="number" min="0" step="64" value="${f.radius}" data-m="radius" title="Radius (0: right where they are)${f.where === 'near' && f.target ? ' · near ' + esc(MER.card.current.target_name || f.target) : ''}">`) + `</div>` +
    `<label class="mc-row"><span>Gold</span><select data-m="gold" title="The game's vendor gold lists (how much they have to buy with)">${gold}</select></label>` +
    `<div class="mc-row"><span>Buys</span><select data-m="vend" title="The game's buy lists (keywords on what they'll take)">${lists}</select></div>` +
    `<div class="mc-chips">${f.buys.map((b, n) => `<span class="mc-chip" title="${esc(b.key)}">${esc(b.edid || b.name)}<button class="ib" data-bdel="${n}" title="Take it off the list">${icon('x')}</button></span>`).join('')}` +
      `<button class="mc-add" data-m="addkw" title="A keyword items they'll buy have (VendorItem…)">Add</button></div>` +
    `<div class="mc-row mc-checks"><label title="The list is what they WON'T buy (as general stores: VendorNoSale)"><input type="checkbox" data-m="inverted" ${f.inverted ? 'checked' : ''}>All but these</label>` +
      `<label title="Only buys stolen goods (as the game's fences)"><input type="checkbox" data-m="stolen" ${f.stolen ? 'checked' : ''}>Stolen only</label>` +
      `<label title="The chest fills up again every few days (all the game's merchant chests do)"><input type="checkbox" data-m="respawn" ${f.respawn ? 'checked' : ''}>Restocks</label></div>` +
    `<div class="mc-sub"><span>Stock</span><em>${f.stock.length}</em><span class="sp"></span><button class="mc-add" data-m="additem" title="A leveled list or an item for their chest">Add</button></div>` +
    `<div class="mc-stock">${f.stock.map((s, n) => `<div class="mc-it"><b title="${esc(s.edid + ' · ' + s.key)}">${esc(s.name || s.edid)}</b><input type="number" min="1" value="${s.count}" data-scount="${n}" title="How many"><button class="ib" data-sdel="${n}" title="Take it out">${icon('x')}</button></div>`).join('') || '<div class="mc-none">Nothing: add a leveled list</div>'}</div>` +
    (notes.length ? `<div class="mc-warn" title="${esc(notes.join('. '))}">${esc(notes[0])}</div>` : '') +
    `<div class="gb-btns mc-btns"><button class="primary" data-m="make" ${MER.busy || !p.ref && !p.cell && !cur ? 'disabled' : ''} title="${cur ? 'Change their setup' : 'A vendor faction, a chest under their feet, their job factions'}: one Undo">${cur ? 'Apply' : 'Make merchant'}</button>` +
      `<button data-m="close">Close</button></div>`;
}

async function merClick(e){
  const b = e.target.closest('button'); if (!b) return;
  const f = MER.f, m = b.dataset.m;
  if (m === 'close') return merchantClose();
  if (b.dataset.bdel !== undefined){ f.buys.splice(+b.dataset.bdel, 1); return merDraw(); }
  if (b.dataset.sdel !== undefined){ f.stock.splice(+b.dataset.sdel, 1); return merDraw(); }
  if (m === 'addkw'){
    const k = await pickRecord(b, ['KYWD'], 'A keyword they buy');
    if (k && !f.buys.some(x => x.key === k)){
      f.buys.push({key: k, name: '', edid: await merEdid(k)}); merDraw();
      const chips = merBox().querySelector('.mc-chips'); if (chips) chips.scrollTop = chips.scrollHeight;
    }
    return;
  }
  if (m === 'additem'){
    const k = await pickRecord(b, ['LVLI', 'MISC', 'WEAP', 'ARMO', 'AMMO', 'ALCH', 'INGR', 'BOOK', 'SCRL', 'SLGM', 'KEYM'], 'Stock');
    if (k){
      const got = f.stock.find(x => x.key === k);
      if (got) got.count += 1; else f.stock.push({key: k, name: '', edid: await merEdid(k), count: 1});
      merDraw();
      const list = merBox().querySelector('.mc-stock'); if (list) list.scrollTop = list.scrollHeight;
    }
    return;
  }
  if (m === 'make') return merMake();
}
async function merEdid(key){
  try { const x = await get('/api/merchant/item?key=' + encodeURIComponent(key)); return x.edid || x.name || key; }
  catch (e){ return key; }
}
async function merChange(e){
  const t = e.target, m = t.dataset.m, f = MER.f;
  if (!m && t.dataset.scount === undefined) return;
  if (t.dataset.scount !== undefined){ f.stock[+t.dataset.scount].count = Math.max(1, parseInt(t.value) || 1); return; }
  if (m === 'kind'){
    // (another kind: the game's own setup of that kind; hours, place and stock follow it)
    const keep = MER.card.current;
    MER.like = '';
    const s = merFromKind(t.value);
    if (keep && keep.where) s.where = MER.card.person.interior ? keep.where : s.where;
    merFill(s); f.kind = t.value; MER.f.kind = t.value;
    return merDraw();
  }
  if (m === 'like'){
    MER.like = t.value;
    if (!t.value){ merFill(MER.card.current ? Object.assign({}, MER.card.current) : merFromKind(f.kind)); return merDraw(); }
    let s;
    try { s = await get('/api/merchant/setup?fact=' + encodeURIComponent(t.value)); } catch (err){ fail(err); return; }
    const kind = s.kind || f.kind;
    if (!MER.card.person.interior && s.where === 'cell') s.where = 'near';
    if (MER.card.person.interior && s.where === 'near') s.where = 'cell';
    merFill(Object.assign(s, {kind}));
    return merDraw();
  }
  if (m === 'vend'){
    f.vend = t.value;
    const l = MER.card.lists.find(x => x.key === t.value);
    if (l){
      f.buys = l.buys.map(x => Object.assign({}, x));
      f.inverted = !!l.inverted;          // (as the game's vendors with that list have it: VendorItemsMisc names what they WON'T buy)
    }
    return merDraw();
  }
  if (m === 'where'){ f.where = t.value; if (f.where === 'cell') f.radius = 0; else if (!f.radius && f.where === 'near') f.radius = 512; return merDraw(); }
  if (m === 'gold') f.gold = t.value;
  if (m === 'stolen' || m === 'inverted' || m === 'respawn') f[m] = t.checked;
}
function merInput(e){
  const t = e.target, m = t.dataset.m, f = MER.f;
  if (m === 'open' || m === 'close' || m === 'radius') f[m] = parseInt(t.value) || 0;
}
async function merMake(){
  const f = MER.f, c = MER.card;
  if (f.open < 0 || f.open > 24 || f.close < 0 || f.close > 24){ toast('Hours are 0 to 24', 'err'); return; }
  MER.busy = true; merDraw();
  const body = {key: MER.key, kind: f.kind, open: f.open, close: f.close, radius: f.radius, where: f.where, stolen: f.stolen,
                inverted: f.inverted, vend: f.vend, buys: f.buys.map(x => x.key), gold: f.gold, respawn: f.respawn, target: f.target || '',
                stock: f.stock.map(x => ({item: x.key, count: x.count}))};
  if (!c.person.ref && S.openCell){ body.cell = S.openCell; body.p = merCamPoint(); }
  const got = await busy('Making ' + c.person.name + ' a merchant', () => post('/api/merchant', body));
  MER.busy = false;
  if (got.error){ fail(got.error); merDraw(); return; }
  if (got.edits) showEdits(got.edits);
  toast(c.current ? c.person.name + '’s setup changed' : c.person.name + ' is a merchant now: ' + (got.setup ? got.setup.edid : ''));
  if (typeof refresh === 'function' && S.openCell) await refresh();
  if (MER.on) merchantOpen(MER.key, MER.box && MER.box.isConnected ? MER.box : null);
}

{
  // right-click a person › Merchant…
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (one && (one.actor || one.type === 'NPC_')){
      const at = E.findIndex(x => x.label === 'Character sheet');
      E.splice(at >= 0 ? at + 1 : 0, 0, {label: 'Merchant…', icon: 'coin', quick: true, run: () => merchantOpen(one.key)});
    }
    return E;
  };
  // (the Object Window's right-click on a character)
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (S.kind === 'NPC_') E.splice(2, 0, {label: 'Merchant…', icon: 'coin', quick: true, run: () => merchantOpen(key)});
    return E;
  };
  // (Tools › Merchant…: the person selected)
  const run = () => {
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (one && (one.actor || one.type === 'NPC_')) return merchantOpen(one.key);
    const picked = typeof pickedRecord === 'function' ? pickedRecord() : null;
    if (picked && S.kind === 'NPC_') return merchantOpen(picked.key);
    toast('Select a person in the Render Window (or a character in the Object Window) first');
  };
  let tools = MENUS.find(m => m[0] === 'Tools');
  if (!tools){
    tools = ['Tools', []];
    const help = MENUS.findIndex(m => m[0] === 'Help');
    MENUS.splice(help >= 0 ? help : MENUS.length, 0, tools);
  }
  const item = {label: 'Merchant…', run};
  tools[1].push(item);
  // (last in Tools, after a line, once menus.js has sorted the bar on 'load')
  addEventListener('load', () => setTimeout(() => {
    const t = MENUS.find(m => m[0] === 'Tools'); if (!t) return;
    const i = t[1].indexOf(item); if (i < 0) return;
    t[1].splice(i, 1);
    if (t[1].length && !t[1][t[1].length - 1].sep) t[1].push(sep);
    t[1].push(item);
    if (typeof menusRedraw === 'function') menusRedraw();
  }, 0));
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && MER.on && $('merch') && $('merch').contains(document.activeElement) && !document.querySelector('.pick-pop, .dlg-back')) merchantClose();
  });
  // (after Undo or Redo the card reads them again)
  const _undo = undoRedo;
  undoRedo = async which => { await _undo(which); if (MER.on && MER.key) merchantOpen(MER.key); };
}

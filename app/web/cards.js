// ---------- cards: what matters about a thing, by its kind ----------
// The Record panel shows a placed thing's cards above its raw fields: where a door leads (Go there, the other side),
// a person's sheet (race, class, level, factions, outfit, inventory, AI, packages, spells, voice), a container's
// contents, a light's colour and reach, an item's value and weight, locks, owners, enable parents, linked references,
// scripts with their properties and keywords. Every name in a card opens its record (or, for a reference in the
// open place, selects it). The right-click menu gains the entries each kind needs.
const CARDS = {};
async function cardFor(key){
  if (!key || key.startsWith('+C') || key.startsWith('+R')) return null;     // (+R: a new record, never a placed thing)
  if (!CARDS[key]) CARDS[key] = get('/api/card?key=' + encodeURIComponent(key)).catch(() => { delete CARDS[key]; return null; });
  return CARDS[key];
}
function cardsForget(){ for (const k of Object.keys(CARDS)) delete CARDS[k]; }

const fl = f => f ? `<a class="fl" data-key="${esc(f.key)}" title="${esc(f.key)}">${esc(f.name || f.edid || f.key)}</a>` : '<span class="mutedv">none</span>';
const kv = rows => '<div class="kv">' + rows.filter(r => r && r[1] !== undefined && r[1] !== null && r[1] !== '').map(([k, v]) => `<span>${esc(k)}</span><span>${v}</span>`).join('') + '</div>';
const card = (title, body, ico) => `<div class="card"><h5>${ico ? icon(ico) : ''}${esc(title)}</h5><div class="cb">${body}</div></div>`;
const chips = list => list && list.length ? '<div class="chips">' + list.map(x => `<span class="chip2">${esc(x)}</span>`).join('') + '</div>' : '';
const formList = (list, extra) => list && list.length ? '<div class="flist">' + list.map(f => `<div>${extra ? extra(f) : ''}${fl(f)}</div>`).join('') + '</div>' : '<span class="mutedv">none</span>';

function personCards(b){
  let h = card('Character', kv([
    ['Race', fl(b.race)], ['Class', fl(b.class)],
    ['Level', b.level !== undefined ? esc(b.level) + (b.level_range ? ` (${b.level_range[0]}–${b.level_range[1] || '∞'})` : '') : null],
    ['Voice', fl(b.voice)], ['Outfit', b.outfit ? fl(b.outfit) : null], ['Template', b.template ? fl(b.template) : null],
    ['Height', b.height], ['Short name', b.short_name ? esc(b.short_name) : null],
  ]) + chips(b.flags), 'person');
  if (b.factions && b.factions.length) h += card('Factions', formList(b.factions, f => `<span class="cnt">${f.rank}</span>`), 'layers');
  if (b.inventory && b.inventory.length) h += card('Inventory', formList(b.inventory, f => `<span class="cnt">${f.count}×</span>`), 'cube');
  if (b.ai) h += card('Behaviour', kv(Object.entries(b.ai).map(([k, v]) => [k[0].toUpperCase() + k.slice(1), esc(v)])), 'info');
  if (b.packages && b.packages.length) h += card('AI packages', formList(b.packages), 'record');
  if (b.spells && b.spells.length) h += card('Spells', formList(b.spells), 'star');
  return h;
}

function baseCards(b){
  if (!b) return '';
  let h = '';
  if (b.type === 'NPC_') h += personCards(b);
  else if (b.type === 'CONT') h += card('Contents' + (b.respawns ? ' · respawns' : ''), formList(b.inventory, f => `<span class="cnt">${f.count}×</span>`), 'cube');
  else if (b.type === 'LIGH') h += card('Light', kv([
    ['Colour', b.color ? `<span class="swatch" style="background:rgb(${b.color.join(',')})"></span> ${b.color.join(', ')}` : null],
    ['Reach', b.radius], ['Fade', b.fade]]) + chips(b.flags), 'bulb');
  else if (b.type === 'DOOR' && b.flags && b.flags.length) h += card('Door', chips(b.flags), 'door');
  else if ('value' in b || 'weight' in b) h += card('Item', kv([
    ['Value', b.value], ['Weight', b.weight], ['Damage', b.damage], ['Armour', b.armour],
    ['Teaches', b.teaches ? fl(b.teaches) : null], ['Text', b.text_length ? b.text_length + ' characters' : null]]), 'cube');
  if (b.gives) h += card(b.type === 'TREE' ? 'Tree' : 'Flora', kv([['Gives', fl(b.gives)]]), 'plus');
  if (b.bench) h += card('Crafting', kv([['Station', esc(b.bench)]]), 'gear');
  return h;
}

// (own: the shown thing's own scripts, which the editable Scripts card (scripts.js, .sca) shows too: hidden then,
// so there's one card for them; the base's are only read here, under their own name)
function scriptCards(list, title, own){
  if (!list || !list.length) return '';
  return card(title || 'Scripts', list.map(s => `<div class="scr"><b>${esc(s.name)}</b>` +
    (s.props.length ? kv(s.props.map(p => [p.name, esc(Array.isArray(p.value) ? p.value.join(', ') : p.value)])) : '') + '</div>').join(''), 'record')
    .replace('<div class="card">', `<div class="card${own ? ' scr-own' : ''}">`);
}

function refCards(c){
  let h = '';
  if (c.teleport){
    const t = c.teleport;
    h += card('Leads to', `<div class="lead"><span class="ltgt">${esc(t.cell_name || t.cell || '?')}</span>` +
      `<span class="mutedv">${t.interior ? 'inside' : 'outside'}</span></div>` +
      `<div class="rc-acts"><button data-go="${esc(c.key)}">${icon('door')}Go there</button><button data-other="${esc(c.key)}">${icon('focus')}The other side</button></div>`, 'door');
  }
  const links = [
    c.lock ? ['Lock', esc(c.lock.level) + (c.lock.key ? ' · key ' + fl(c.lock.key) : '')] : null,
    c.owner ? ['Owner', fl(c.owner)] : null,
    c.enable_parent ? ['Enable parent', fl(c.enable_parent) + (c.enable_parent.opposite ? ' <span class="mutedv">(opposite)</span>' : '')] : null,
    c.location ? ['Location', fl(c.location)] : null,
    c.encounter_zone ? ['Encounter zone', fl(c.encounter_zone)] : null,
    c.count ? ['Count', c.count] : null,
    c.disabled ? ['Starts', 'disabled'] : null,
  ];
  // (refprops.js draws an editable one in its place)
  if (typeof rfpDraw !== 'function' && (links.some(Boolean) || (c.linked && c.linked.length))){
    h += card('Reference', kv(links.filter(Boolean)) +
      (c.linked && c.linked.length ? '<div class="sub">Linked</div>' + formList(c.linked, f => f.keyword ? `<span class="cnt">${esc(f.keyword)}</span>` : '') : ''), 'hash');
  }
  return h;
}

// the cards go above the raw fields, which fold away
(() => {
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const body = $('rec-body');
    const ref = thing && !thing.key.startsWith('+') ? thing.key : key;
    const c = await cardFor(ref);
    if (!c || !body.isConnected) return;
    const isRef = 'base' in c && c.type !== 'NPC_' && !!c.cell;
    let html = isRef ? refCards(c) + baseCards(c.base) + scriptCards(c.scripts, 'Scripts', true) + scriptCards(c.base && c.base.scripts, 'Scripts on the base')
                     : baseCards(c) + scriptCards(c.scripts, 'Scripts', true);
    const kw = isRef ? c.base && c.base.keywords : c.keywords;
    if (kw && kw.length) html += card('Keywords', chips(kw), 'hash');
    const fields = [...body.querySelectorAll('.card')].find(x => x.querySelector('h5') && x.querySelector('h5').textContent === 'Fields');
    if (!html) return;
    const box = document.createElement('div'); box.innerHTML = html;
    if (fields){
      fields.before(...box.childNodes);
      fields.classList.add('folded');
      fields.querySelector('h5').innerHTML = icon('down') + 'All fields';
      fields.querySelector('h5').onclick = () => fields.classList.toggle('folded');
    } else body.append(...box.childNodes);
    for (const a of body.querySelectorAll('a.fl')) a.onclick = () => openForm(a.dataset.key);
    for (const b of body.querySelectorAll('[data-go]')) b.onclick = () => goThrough(b.dataset.go);
    for (const b of body.querySelectorAll('[data-other]')) b.onclick = () => goThrough(b.dataset.other, true);
  };
})();

// a name clicked in a card: a reference in the open place is selected and looked at; anything else, its record
function openForm(key){
  if (W.byKey.has(key)){ select([key]); focusSel(); return; }
  showRecord(key);
}

// through a door: open where it leads and stand at its arrival point (other: select the door at the far side)
async function goThrough(key, other){
  const c = await cardFor(key);
  if (!c || !c.teleport){ toast('This door doesn\'t lead anywhere'); return; }
  const t = c.teleport;
  if (!t.cell){ toast('Where it leads isn\'t loaded'); return; }
  await openCellView(t.cell, {at: {p: t.p, facing: true}, select: other ? t.door : null});
  toast((other ? 'The other side, in ' : 'Through to ') + (t.cell_name || t.cell) + ' · Alt+← goes back');
}

// keep the selected thing's card ready, so the right-click menu knows its links at once
(() => {
  const _on = W.onSelect;
  W.onSelect = things => { _on(things); if (things.length === 1) cardFor(things[0].key); };
})();

// what each kind of thing gets in the right-click menu
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (W.sel.length !== 1) return E;
    const t = W.sel[0].userData.thing;
    const c = cardNow(t.key);
    if (t.door || (c && c.teleport)){
      E.unshift({label: 'Go to destination', icon: 'door', quick: true, run: () => goThrough(t.key)});
      E.push({label: 'Select the other side', icon: 'focus', group: 'Go', gicon: 'door', run: () => goThrough(t.key, true)});
    }
    if (t.actor || t.type === 'NPC_'){
      E.unshift({label: 'Character sheet', icon: 'person', quick: true, run: () => { openPanel('record'); showRecord(t.key, t); }});
    }
    if (t.type === 'CONT') E.unshift({label: 'Contents', icon: 'cube', quick: true, run: () => { openPanel('record'); showRecord(t.key, t); }});
    if (c){
      if (c.enable_parent) E.push({label: 'Go to the enable parent', icon: 'focus', group: 'Go', gicon: 'door', run: () => openForm(c.enable_parent.key)});
      for (const l of c.linked || []) E.push({label: 'Go to linked ' + (l.keyword || 'reference') + (l.edid ? ': ' + l.edid : ''), icon: 'focus', group: 'Go', run: () => openForm(l.key)});
      if (c.owner) E.push({label: 'Owner: ' + (c.owner.name || c.owner.edid), icon: 'person', group: 'Record', run: () => showRecord(c.owner.key)});
      if (c.lock && c.lock.key) E.push({label: 'Its key: ' + (c.lock.key.name || c.lock.key.edid), icon: 'record', group: 'Record', run: () => showRecord(c.lock.key.key)});
      const b = c.base;
      if (b && b.type === 'NPC_'){
        if (b.race) E.push({label: 'Race: ' + (b.race.name || b.race.edid), icon: 'person', group: 'Record', run: () => showRecord(b.race.key)});
        if (b.class) E.push({label: 'Class: ' + (b.class.name || b.class.edid), icon: 'person', group: 'Record', run: () => showRecord(b.class.key)});
        if (b.outfit) E.push({label: 'Outfit: ' + b.outfit.edid, icon: 'cube', group: 'Record', run: () => showRecord(b.outfit.key)});
      }
      if (b && b.gives) E.push({label: 'What it gives: ' + (b.gives.name || b.gives.edid), icon: 'plus', group: 'Record', run: () => showRecord(b.gives.key)});
    }
    E.push({label: 'Back to the last place', icon: 'undo', group: 'Go', gicon: 'door', key: 'Alt+←', run: goBack, disabled: !(S.history && S.history.length)});
    return E;
  };
})();
// (a card already fetched, without waiting: the menu has to open at once)
const CARD_NOW = {};
function cardNow(key){ return CARD_NOW[key] || null; }
(() => {
  const _for = cardFor;
  cardFor = async key => { const c = await _for(key); if (c) CARD_NOW[key] = c; return c; };
})();

addEventListener('keydown', e => {
  if (typing(e) || document.querySelector('.dlg-back') || CM.el) return;
  if (e.altKey && e.key === 'ArrowLeft'){ e.preventDefault(); goBack(); }
});

// (after loading files again, say after a Save, the cards are read afresh)
(() => { const _after = afterLoad; afterLoad = async () => { cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k]; return _after(); }; })();

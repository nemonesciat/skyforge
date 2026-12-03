// ---------- places: new interiors, renaming, deleting, and doors linked between places ----------
// World › New interior…: a name and a look to start from (a house, an inn, a cave, a Nordic ruin… its lighting and
// sound). Right-click a door: New interior behind this door (a door inside too, the two leading to each other),
// Link to another door (then click the other door, in this place or another one), Unlink. Right-click a place in the
// Cell View: Rename, Delete (your own places only). Arrival points are worked out in front of each door, on the side
// with floor and room (world.js arrivalFor).
const LINK = {from: null};

async function placeDialog(title, opts){
  opts = opts || {};
  const styles = await get('/api/styles').catch(() => []);
  const box = document.createElement('div');
  box.innerHTML = `<div class="prefs">` +
    `<span class="lab">Name</span><input class="dlg-in" id="pd-name" value="${esc(opts.name || '')}" placeholder="What the game calls it">` +
    `<span class="lab">Editor ID</span><input id="pd-edid" placeholder="made from the name" spellcheck="false">` +
    (opts.rename ? '' : `<span class="lab">Looks like</span><select id="pd-style"><option value="">Plain (the game's default light)</option>` +
      styles.map(s => `<option value="${s.id}" ${s.id === (opts.style || 'house') ? 'selected' : ''}>${esc(s.label)}</option>`).join('') +
      (S.openCell && !OUT.world ? `<option value="@here">Like the place open now</option>` : '') + `</select>`) +
    `</div>` + (opts.note ? `<p class="note">${esc(opts.note)}</p>` : '');
  if (opts.edid) box.querySelector('#pd-edid').value = opts.edid;
  const go = await dialog({title, body: box, width: 520, buttons: [['Cancel', null], [opts.rename ? 'Rename' : 'Make it', true, true]]});
  if (!go) return null;
  const style = box.querySelector('#pd-style') ? box.querySelector('#pd-style').value : '';
  return {name: box.querySelector('#pd-name').value.trim(), edid: box.querySelector('#pd-edid').value.trim(),
          style: style.startsWith('@') ? '' : style, like: style === '@here' ? S.openCell : null};
}

async function newInterior(){
  const d = await placeDialog('New interior', {name: 'New Place', note: 'An empty room to build in, with that kind of place\'s light and sound. A door to it: right-click a door and choose New interior behind this door.'});
  if (!d) return;
  const r = await send('/api/place/new', d);
  await loadCells();
  await openCellView(r.key);
  toast('Made ' + d.name + ': place pieces from the Object Window, or link a door to it', 'ok');
}

async function interiorBehind(t){
  const g = W.byKey.get(t.key);
  const d = await placeDialog('New interior behind this door', {name: 'New Place', note: 'A door inside too, leading back out here; this door leads in' +
    (t.door ? ' instead of where it leads now (Undo, or deleting the new place, puts that back).' : '.')});
  if (!d || !g) return;
  const r = await send('/api/place/new', Object.assign(d, {door: t.key, arrive: arrivalFor(g)}));
  await loadCells();
  cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k];
  await openCellView(r.key, {select: r.door});
  toast('Through the door into ' + d.name + ' · Alt+← goes back', 'ok');
}

function linkStart(t){
  const g = W.byKey.get(t.key);
  LINK.from = {key: t.key, arrive: arrivalFor(g), name: t.base, place: S.openName};
  $('placebar').innerHTML = `${icon('door')}<span>Linking <b>${esc(t.base)}</b> (${esc(S.openName)}): click the door it should lead to, here or in another place · Esc stops</span>`;
  $('placebar').classList.add('on');
}
function linkStop(){ LINK.from = null; $('placebar').classList.remove('on'); }
async function linkTo(t){
  const a = LINK.from, g = W.byKey.get(t.key);
  if (!a || !g) return;
  if (t.key === a.key){ toast('That\'s the same door: pick the other one'); return; }
  linkStop();
  await send('/api/doors/link', {a: {key: a.key, arrive: a.arrive}, b: {key: t.key, arrive: arrivalFor(g)}});
  cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k];
  await refresh([t.key]);
  toast('Linked: ' + a.name + ' (' + a.place + ') and ' + t.base + ' (' + S.openName + ') lead to each other', 'ok');
}
async function unlink(t){
  await send('/api/doors/unlink', {key: t.key});
  cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k];
  await refresh([t.key]);
  toast('Unlinked');
}
const isDoor = t => t && (t.door || t.type === 'DOOR');

// clicking a door while linking finishes the link
(() => {
  const _on = W.onSelect;
  W.onSelect = things => {
    _on(things);
    if (LINK.from && things.length === 1 && isDoor(things[0])) linkTo(things[0]);
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && LINK.from){ linkStop(); toast('Linking stopped'); } }, true);
})();

// the right-click menu: doors
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (W.sel.length !== 1) return E;
    const t = W.sel[0].userData.thing;
    if (isDoor(t)){
      E.push({label: 'New interior behind this door…', icon: 'plus', group: 'Place', gicon: 'plus', run: () => interiorBehind(t)});
      E.push({label: 'Link to another door…', icon: 'door', group: 'Go', run: () => linkStart(t)});
      if (t.door) E.push({label: 'Unlink', icon: 'x', group: 'Go', run: () => unlink(t)});
    }
    return E;
  };
})();

// the Cell View: your own places first, and what you can do with a place
(() => {
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(3, 0, {label: 'New interior…', run: newInterior});
  const _draw = drawCells;
  drawCells = () => {
    _draw();
    for (const tr of $('cell-list').querySelectorAll('tr.row')){
      const c = S.cells.find(x => x.id === tr.dataset.id);
      if (c && c.own) tr.cells[0].insertAdjacentHTML('beforeend', '<span class="tag act">yours</span>');
      else if (c && c.renamed) tr.cells[0].insertAdjacentHTML('beforeend', '<span class="tag">renamed</span>');
      const old = tr.oncontextmenu;
      tr.oncontextmenu = e => {
        e.preventDefault();
        mark($('cell-list'), tr);
        const id = tr.dataset.id, cc = S.cells.find(x => x.id === id) || {};
        cmShow(e, [
          {label: 'Open in the Render Window', icon: 'map', quick: true, key: 'Dbl-click', run: () => openCellView(id)},
          {label: 'Rename…', icon: 'record', quick: true, run: () => renamePlace(id, cc)},
          {label: 'Duplicate…', icon: 'dup', quick: true, disabled: !!S.worldKey && !cc.own, hint: S.worldKey && !cc.own ? 'Interiors only' : '', run: () => duplicatePlace(id, cc)},
          {label: 'Delete', icon: 'trash', danger: true, quick: !!cc.own, disabled: !cc.own, hint: cc.own ? '' : 'Only places of your own', run: () => deletePlace(id, cc)},
          {label: 'New interior…', icon: 'plus', group: 'Place', gicon: 'plus', run: newInterior},
          {label: 'Open the record', icon: 'record', group: 'Record', gicon: 'record', run: () => showRecord(id), disabled: !!cc.own},
          {label: 'Copy editor ID', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(cc.edid, cc.edid)},
          {label: 'Copy the console line (coc)', icon: 'copy', group: 'Copy', run: () => copyText('coc ' + cc.edid, 'coc ' + cc.edid), disabled: !cc.edid},
        ]);
      };
    }
  };
})();
// Duplicate… (CK parity, 3 Dec 2026): an interior copied into a new place of your own: its look and its things (people
// only when asked); doors come without their links. One Undo; the copy opens.
async function duplicatePlace(id, c){
  const box = document.createElement('div');
  box.innerHTML = `<label class="dp-r">Name <input class="dlg-in" value="${esc((c.name || c.edid || 'Place') + ' copy')}"></label>` +
    `<label class="dp-r" title="Copy the people standing here too. A person the game has only one of (Lydia, a shopkeeper) would then be in two places"><input type="checkbox" class="dp-people"> People too</label>` +
    `<p class="note">Everything placed is copied as it is now, unsaved changes too; load doors come without their links (right-click one › Lead to…).</p>`;
  const go = await dialog({title: 'Duplicate ' + (c.name || c.edid), body: box, width: 480, buttons: [['Cancel', null], ['Duplicate', true, true]]});
  if (!go) return;
  const r = await busy('Copying ' + (c.name || c.edid), () => post('/api/place/duplicate', {id, name: box.querySelector('input.dlg-in').value, people: box.querySelector('.dp-people').checked}));
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  await loadCells();
  await openCellView(r.key);
  toast(`Copied ${r.placed} things` + (r.people ? ` (${r.people} people left out)` : '') + (r.doors ? `; ${r.doors} door${r.doors === 1 ? '' : 's'} to link` : '') + ': one Undo', 'ok');
}
async function renamePlace(id, c){
  const d = await placeDialog('Rename ' + (c.name || c.edid), {rename: true, name: c.name, edid: c.edid});
  if (!d) return;
  await send('/api/place/rename', {id, name: d.name, edid: d.edid});
  await loadCells();
  if (S.openCell === id){ $('ov-t').textContent = d.name || d.edid; }
  toast('Renamed', 'ok');
}
async function deletePlace(id, c){
  if (!(await ask('Delete ' + (c.name || c.edid) + '?', 'It goes with everything placed in it, and doors that led into it lose their link. Undo brings it back.', 'Delete'))) return;
  await send('/api/place/delete', {id});
  await loadCells();
  const inIt = S.openCell === id || (S.openCell || '').startsWith(id + '|');
  if (!(inIt && await ownPlaceGone())) toast('Deleted (Undo brings it back)');
}

// after Save, a new place is opened again by its saved key
(() => {
  const _save = save;
  save = async () => {
    const was = S.openCell;
    await _save();
    if (was && was.startsWith('+C') && S.lastSave && S.lastSave.places && S.lastSave.places[was]) S.reopenAfterLoad = S.lastSave.places[was];
  };
})();

// ---------- a new worldspace: flat land to shape and build on ----------
async function newWorld(){
  // (the game's test and effects worlds aren't a look anyone wants: left out of Sky and weather)
  const worlds = (await get('/api/worlds').catch(() => [])).filter(w => !w.own && !/test|^FXLight/i.test(w.edid));
  const box = document.createElement('div');
  box.innerHTML = `<div class="prefs">` +
    `<span class="lab">Name</span><input class="dlg-in" id="nw-name" value="New Land">` +
    `<span class="lab">Size</span><select id="nw-size"><option value="4">4 × 4 cells (about 0.7 km across)</option>` +
    `<option value="8" selected>8 × 8 cells (about 1.5 km)</option><option value="16">16 × 16 cells (about 3 km)</option>` +
    `<option value="32">32 × 32 cells (about 6 km)</option></select>` +
    `<span class="lab">Ground height</span><input id="nw-height" type="number" value="0" step="64" title="The flat ground's height, in game units">` +
    `<span class="lab">Water</span><div class="hourrow"><label title="Water over the whole world at this height"><input type="checkbox" id="nw-water"> At height</label><input id="nw-wlevel" type="number" value="-64" step="16" disabled></div>` +
    `<span class="lab">Sky and weather</span><select id="nw-like">${worlds.map(w => `<option value="${esc(w.id)}" ${w.edid === 'Tamriel' ? 'selected' : ''}>Like ${esc(w.name || w.edid)}</option>`).join('')}</select>` +
    `</div><p class="note">Flat ground to begin with, painted grass, centred on cell 0, 0. Shape it with the Ground tools, build on it, and link a door to it from anywhere.</p>`;
  box.querySelector('#nw-water').onchange = e => { box.querySelector('#nw-wlevel').disabled = !e.target.checked; };
  const go = await dialog({title: 'New worldspace', body: box, width: 560, buttons: [['Cancel', null], ['Make it', true, true]]});
  if (!go) return;
  const body = {name: box.querySelector('#nw-name').value.trim() || 'New Land', size: +box.querySelector('#nw-size').value,
                height: +box.querySelector('#nw-height').value || 0, like: box.querySelector('#nw-like').value,
                water: box.querySelector('#nw-water').checked ? +box.querySelector('#nw-wlevel').value : null};
  const r = await send('/api/world/new', body);
  MAP.worlds = [];                                  // (the map's list of worlds gains it)
  await afterLoadWorlds();
  await openCellView(r.cell);
  toast('Made ' + body.name + ': ' + body.size + ' × ' + body.size + ' cells of flat land', 'ok');
}
async function afterLoadWorlds(){
  const worlds = await get('/api/worlds');
  const sel = $('cell-world'), was = sel.value;
  sel.innerHTML = '<option value="">Interiors</option>' + worlds.map(w => `<option value="${esc(w.id)}">${esc(w.name || w.edid)} (${w.cells})${w.own ? ' · yours' : ''}</option>`).join('');
  sel.value = was;
}
(() => {
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'New interior…');
  world.splice(at + 1, 0, {label: 'New worldspace…', run: newWorld});
})();

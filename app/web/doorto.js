// ---------- Door to…: one gesture for a door that leads somewhere (server door_suggest / door_pair) ----------
// Right-click › Door to… (or World › Door to…, or right-click a door › Lead to…): pick the door (the ones the game
// uses in rooms built from the same pieces come first) and where it leads (a place, a new interior, or outside on the
// world map). The door is then in hand: over a wall it stands against it facing out, on a floor it faces you; click
// to set it down. Then the other side: a new interior gets its door made; anywhere else you click where it goes.
// Both doors lead to each other, arriving a step in front of each. Esc stops at any point; Undo takes each step back.
const placeName = () => typeof OUT !== 'undefined' && OUT.world ? 'outside' : (S.openName || 'here');
const DT = {step: null, base: null, front: Math.PI, to: null, a: null, quiet: false, turned: false};

async function doorDialog(existing){
  const cell = S.openCell;
  const [doors, places] = await busy('Finding doors that suit this place', () => Promise.all([
    existing ? Promise.resolve([]) : get('/api/doors/suggest?cell=' + encodeURIComponent(cell)).catch(() => []),
    get('/api/cells').catch(() => [])]));
  const box = document.createElement('div');
  box.className = 'dto';
  const rowsFixed = [{kind: 'new', label: 'A new interior', sub: 'made now, with a door back here', icon: 'plus'},
                     {kind: 'outside', label: 'Outside', sub: 'pick the spot on the world map', icon: 'map'}];
  box.innerHTML = (existing ? '' : `<div class="dto-lab">Door</div><div class="dto-doors">` + doors.map((d, n) =>
      `<button class="ot-chip${n ? '' : ' on'}" data-n="${n}" title="${esc(d.edid)}${d.name ? ' · ' + esc(d.name) : ''}">${esc(d.edid)}</button>`).join('') +
      `</div>`) +
    `<div class="dto-lab">Leads to</div><input class="dlg-in dto-q" id="dto-q" placeholder="Search places" spellcheck="false">` +
    `<div class="dto-list" id="dto-list"></div>`;
  let door = doors[0] || null, to = null;
  const list = box.querySelector('#dto-list');
  const draw = () => {
    const q = box.querySelector('#dto-q').value.trim().toLowerCase();
    const found = places.filter(c => c.id !== cell && (!q || (c.edid + ' ' + c.name).toLowerCase().includes(q))).slice(0, 80);
    list.innerHTML = rowsFixed.filter(r => !q || r.label.toLowerCase().includes(q)).map(r =>
        `<div class="dto-row${to && to.kind === r.kind ? ' sel' : ''}" data-kind="${r.kind}">${icon(r.icon)}<b>${r.label}</b><span>${r.sub}</span></div>`).join('') +
      found.map(c => `<div class="dto-row${to && to.id === c.id ? ' sel' : ''}" data-id="${esc(c.id)}">${icon('door')}<b>${esc(c.name || c.edid)}</b>` +
        `<span>${esc(c.edid)}${c.own ? ' · yours' : ''}</span></div>`).join('');
  };
  draw();
  box.querySelector('#dto-q').oninput = draw;
  let finish = null;
  const pick = row => {
    if (row.dataset.kind) to = {kind: row.dataset.kind};
    else { const c = places.find(x => x.id === row.dataset.id); to = {kind: 'cell', id: c.id, name: c.name || c.edid}; }
    draw();
  };
  list.onclick = e => { const row = e.target.closest('.dto-row'); if (row) pick(row); };
  list.ondblclick = e => { const row = e.target.closest('.dto-row'); if (row){ pick(row); if (finish) finish(); } };
  for (const b of box.querySelectorAll('.dto-doors .ot-chip')) b.onclick = () => {
    for (const x of box.querySelectorAll('.dto-doors .ot-chip')) x.classList.toggle('on', x === b);
    door = doors[+b.dataset.n];
  };
  setTimeout(() => box.querySelector('#dto-q').focus(), 30);
  const go = await dialog({title: existing ? 'Lead this door to…' : 'Door to…', body: box, width: 560,
    buttons: [['Cancel', null], [existing ? 'Lead it there' : 'Place the door', true, true]],
    onOpen: close => { finish = () => close(true); }});
  if (!go) return null;
  if (!to){ toast('Pick where it leads'); return null; }
  return {door, to};
}

async function doorTo(existing){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  const got = await doorDialog(existing);
  if (!got) return;
  DT.to = got.to; DT.turned = false;
  if (existing){
    const g = W.byKey.get(existing.key);
    DT.base = existing.bkey; DT.front = Math.PI;
    DT.a = {key: existing.key, arrive: arrivalFor(g), cell: S.openCell, name: placeName()};
    return otherSide();
  }
  if (!got.door){ toast('No door found to suggest: place one from the Object Window, then right-click it › Lead to…'); return; }
  DT.base = got.door.key; DT.front = got.door.front;
  await holdDoor('a');
}

async function holdDoor(step){
  const outside = typeof OUT !== 'undefined' && !!OUT.world;
  if (step === 'b' && !outside){
    // (the other side gets a door that suits its own place: a house's door in a house, a ruin's in a ruin; outside, the
    // same door as inside, as the game's houses have it)
    const here = await get('/api/doors/suggest?cell=' + encodeURIComponent(S.openCell)).catch(() => []);
    if (here.length){ DT.base = here[0].key; DT.front = here[0].front; }
  }
  const r = await get('/api/record?key=' + encodeURIComponent(DT.base));
  DT.step = step;
  W.place.yaw = 0;
  await startPlacing({key: r.key, bkey: r.key, model: r.model, type: 'DOOR', doorTo: true});
  const where = step === 'a' ? 'Door to ' + doorToName() : 'The other side, ' + (outside ? 'outside' : 'in ' + esc(S.openName || 'this place'));
  $('placebar').innerHTML = `${icon('door')}<span><b>${where}</b>: click a wall or the floor where it goes · wheel turns · Esc stops</span>`;
  $('placebar').classList.add('on');
}
const doorToName = () => DT.to.kind === 'new' ? 'a new interior' : DT.to.kind === 'outside' ? 'outside' : esc(DT.to.name);

function doorStop(say){
  const was = DT.step;
  DT.step = null; DT.a = null;
  if (was && say) toast('Door to… stopped' + (was === 'b' ? ': the first door is placed but leads nowhere yet (Undo takes it away)' : ''));
}

// the other side, once this one's down
async function otherSide(){
  const a = DT.a;
  if (DT.to.kind === 'new'){
    DT.step = null;
    const d = await placeDialog('New interior behind this door', {name: 'New Place', note: 'A door inside too, leading back to ' + a.name + '.'});
    if (!d) return toast('The door is placed but leads nowhere yet: right-click it › Lead to…');
    const r = await send('/api/place/new', Object.assign(d, {door: a.key, arrive: a.arrive}));
    await loadCells();
    cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k];
    await openCellView(r.key, {select: r.door});
    return toast('Through the door into ' + d.name + ' · Alt+← goes back', 'ok');
  }
  if (DT.to.kind === 'outside'){
    DT.step = 'map';
    await mapOpen();
    $('placebar').innerHTML = `${icon('map')}<span><b>Door to outside</b>: click the map where it goes, then the spot · Esc stops</span>`;
    $('placebar').classList.add('on');
    return;
  }
  DT.step = 'opening';
  await openCellView(DT.to.id);
  await holdDoor('b');
}

async function doorDown(p, s){
  const item = W.placing;
  DT.quiet = true; stopPlacing(); DT.quiet = false;
  $('placebar').classList.remove('on');
  if (DT.step === 'a'){
    const r = await send('/api/place', {label: 'Place door', cell: S.openCell, items: [{base: DT.base, p, s: s || 1}]});
    await refresh(r.keys);
    const g = W.byKey.get(r.keys[0]);
    DT.a = {key: r.keys[0], arrive: arrivalFor(g), cell: S.openCell, name: placeName()};
    return otherSide();
  }
  if (DT.step === 'b'){
    const a = DT.a;
    const r = await send('/api/doors/pair', {a: a.key, arrive: a.arrive, base: DT.base, cell: S.openCell, p});
    DT.step = null; DT.a = null;
    cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k];
    await refresh([r.key]);
    select([r.key]);
    toast('Linked: ' + a.name + ' and ' + placeName() + ' lead to each other · Alt+← goes back', 'ok', 6000);
  }
}

// the door in hand: against a wall it stands flush, facing out; on a floor it faces you (until the wheel turns it)
function doorGhost(e){
  const g = W.ghost;
  if (!g || !g.visible || !W.placing || W.placing.type !== 'DOOR') return;
  const hit = hitThing(e);
  if (!hit || !hit.normal) return;
  const n = hit.normal, T3 = THREE;
  let h;
  if (Math.abs(n.z) < 0.6){
    const flat = new T3.Vector3(n.x, n.y, 0).normalize();
    h = Math.atan2(flat.x, flat.y);
    // stand it on the floor in front of the wall
    const from = new T3.Vector3(hit.point.x + flat.x * 40, hit.point.y + flat.y * 40, hit.point.z + 20);
    const down = new T3.Raycaster(from, new T3.Vector3(0, 0, -1), 0, 3000).intersectObjects(pickable(), true)[0];
    const z = down ? down.point.z : (W.floorZ || 0);
    g.position.set(hit.point.x + flat.x * 2, hit.point.y + flat.y * 2, z + W.ghostLift * W.place.scale + W.place.raise);
  } else if (!DT.turned){
    h = Math.atan2(W.cam.position.x - g.position.x, W.cam.position.y - g.position.y);
  }
  if (h === undefined) return;
  const yaw = (((h - (W.placing.doorTo ? DT.front : Math.PI)) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
  W.place.yaw = yaw;
  g.rotation.set(0, 0, -yaw);
}

(() => {
  const _ghost = placeGhost;
  placeGhost = e => { _ghost(e); doorGhost(e); };
  const _turn = placeTurn;
  placeTurn = deg => { DT.turned = true; _turn(deg); };
  const _place = W.onPlace;
  W.onPlace = (item, p, s) => {
    if (item && item.doorTo && (DT.step === 'a' || DT.step === 'b')) return doorDown(p, s);
    if (!item && DT.step && !DT.quiet && DT.step !== 'opening' && DT.step !== 'map') doorStop(true);
    return _place(item, p, s);
  };
  // outside: the map's click goes there, then the door is in hand
  const _go = mapGo;
  mapGo = async (...a) => {
    DT.going = true;
    try {
      const r = await _go(...a);
      if (DT.step === 'map'){ await new Promise(ok => setTimeout(ok, 600)); await holdDoor('b'); }
      return r;
    } finally { DT.going = false; }
  };
  // (the map closed without going anywhere: Door to… stops)
  const _close = mapClose;
  mapClose = () => {
    _close();
    if (DT.step === 'map' && !DT.going){ doorStop(true); $('placebar').classList.remove('on'); }
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && DT.step && !W.placing && !MAP.on){ doorStop(true); $('placebar').classList.remove('on'); } }, true);

  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'New interior…');
  world.splice(at, 0, {label: 'Door to…', run: () => doorTo()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (one && isDoor(one)) E.push({label: 'Lead to…', icon: 'door', group: 'Go', run: () => doorTo(one)});
    E.push({label: 'Door to…', icon: 'door', group: 'Place', gicon: 'plus', quick: !one, run: () => doorTo()});
    return E;
  };
})();

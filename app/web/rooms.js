// ---------- room bounds, portals and occlusion planes (rooms.py) ----------
// References of the editor-only RoomMarker, PortalMarker and PlaneMarker, which have no mesh: drawn as see-through
// boxes the size their XPRM gives (rooms blue, portals gold, occlusion planes white), hidden until View › Room bounds
// (like markers). Placed from the right-click (Place › Room bounds / Portal / Occlusion plane) or the Object Window
// like anything else; moved and turned like anything else; sized in their card (Record panel), which also links a
// room to the rooms next to it (XLRM), gives it a lighting template or image space of its own, and says which two
// rooms a portal joins (XPOD). Every change is one Undo.
const ROOMS = {
  on: localStorage.getItem('skyforge-rooms') === '1',
  bases: {room: 'Skyrim.esm:00001F', portal: 'Skyrim.esm:000020', plane: 'Skyrim.esm:000017'},
  colour: {room: 0x3f8fff, portal: 0xe8b04a, plane: 0xe8e8e8},
  size: {room: [256, 256, 192], portal: [128, 1, 128], plane: [256, 1, 256]},
  names: {room: 'Room bounds', portal: 'Portal', plane: 'Occlusion plane'},
};
W.show.rooms = ROOMS.on;
const primKind = t => t && (t.prim ? t.prim.kind : Object.keys(ROOMS.bases).find(k => ROOMS.bases[k] === t.bkey));
const primHalves = t => t.prim ? t.prim.b : ROOMS.size[primKind(t)];

function roomParts(t){
  const T = THREE, k = primKind(t), b = primHalves(t);
  const geo = new T.BoxGeometry(Math.max(2, b[0] * 2), Math.max(2, b[1] * 2), Math.max(2, b[2] * 2));
  geo.computeBoundingBox();
  // (front faces only: from inside a room the view and clicks go straight through it)
  const mat = new T.MeshBasicMaterial({color: ROOMS.colour[k], transparent: true, opacity: k === 'room' ? 0.08 : 0.22,
    depthWrite: false, side: k === 'room' ? T.FrontSide : T.DoubleSide});
  mat.userData.roomBox = true;
  return [[geo, mat, true]];
}
function roomEdges(g){
  for (const c of [...g.children]) if (c.userData.roomEdges) g.remove(c);
  const m = g.children.find(c => c.isMesh);
  if (!m) return;
  const t = g.userData.thing;
  const lines = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry),
    new THREE.LineBasicMaterial({color: ROOMS.colour[primKind(t)], transparent: true, opacity: 0.75, depthWrite: false}));
  lines.userData.roomEdges = true; lines.raycast = () => {}; lines.renderOrder = 2;
  g.add(lines);
}
// (drawn in place of a mesh; the thing in hand while placing too)
(() => {
  const _parts = thingParts;
  thingParts = async (t, urgent) => primKind(t) ? {parts: roomParts(t), scale: 1} : _parts(t, urgent);
  const _lift = modelLift;
  modelLift = async (path, item) => (!path && primKind(item)) ? primHalves(item)[2] : _lift(path, item);
  const _vis = thingVisible;
  thingVisible = t => t.prim ? !!W.show.rooms && (t.state !== 'removed' || !!W.show.removed) && !W.hidden.has(t.key) : _vis(t);
  const _add = addThing;
  addThing = async (t, token, urgent) => { const g = await _add(t, token, urgent); if (t.prim && g) roomEdges(g); return g; };
  const _upd = updateThing;
  updateThing = t => {
    const g = W.byKey.get(t.key);
    const was = g && g.userData.thing.prim;
    if (g && t.prim && was && was.b.join() !== t.prim.b.join()){
      // (sized: the box made again, the same group so it stays selected)
      for (const c of [...g.children]) g.remove(c);
      for (const [geo, mat] of roomParts(t)) g.add(new THREE.Mesh(geo, mat));
      g.userData.thing = t; roomEdges(g);
    }
    return _upd(t);
  };
})();

function roomsToggle(){
  ROOMS.on = !ROOMS.on; localStorage.setItem('skyforge-rooms', ROOMS.on ? '1' : '0');
  setShow('rooms', ROOMS.on);
  toast(ROOMS.on ? 'Room bounds, portals and occlusion planes shown' : 'Room bounds hidden');
}

// the rooms in the open place, for a link's choice: [{key, label}] nearest the given point first
function roomsHere(near){
  const out = [];
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t.prim || t.prim.kind !== 'room' || t.state === 'removed') continue;
    const d = near ? Math.hypot(t.p[0] - near[0], t.p[1] - near[1], t.p[2] - near[2]) : 0;
    out.push({key: t.key, d, label: roomLabel(t)});
  }
  return out.sort((a, b) => a.d - b.d);
}
function roomLabel(t){
  if (!t) return 'none';
  const id = t.key.startsWith('+') ? 'new ' + t.key.slice(1) : t.key.split(':')[1];
  return (t.base === 'RoomMarker' ? 'Room ' : '') + id + ` (${Math.round(t.p[0])}, ${Math.round(t.p[1])}, ${Math.round(t.p[2])})`;
}
const roomThing = k => { const g = k && W.byKey.get(k); return g ? g.userData.thing : null; };

async function roomSend(changes, label, keys){
  await send('/api/room', {label, changes});
  await refresh(keys || changes.map(c => c.key));
}

// the card in the Record panel: size, and a room's links and look, or the rooms a portal joins
function roomCard(t){
  const k = t.prim.kind, b = t.prim.b;
  const opt = (sel, none) => `<option value="">${none}</option>` + roomsHere(t.p).filter(r => r.key !== t.key)
    .map(r => `<option value="${esc(r.key)}"${r.key === sel ? ' selected' : ''}>${esc(r.label)}</option>`).join('');
  let h = `<div class="card rm-card"><h5>${icon(k === 'room' ? 'cube' : 'layers')}${ROOMS.names[k]}</h5><div class="cb">` +
    `<div class="xform"><span></span><span>X</span><span>Y</span><span>Z</span><span title="The whole width, depth and height (XPRM holds half of each)">Size</span>` +
    [0, 1, 2].map(i => `<input data-b="${i}" value="${Math.round(b[i] * 200) / 100}">`).join('') + '</div>';
  if (k === 'room'){
    const linked = t.prim.rooms || [];
    h += `<div class="rm-sub">Linked rooms</div><div class="flist">` + (linked.length ? linked.map(r =>
      `<div><a class="fl" data-room="${esc(r)}">${esc(roomLabel(roomThing(r)) === 'none' ? r : roomLabel(roomThing(r)))}</a>` +
      `<button class="ib" data-unlink="${esc(r)}" title="Unlink">${icon('x')}</button></div>`).join('') : '<span class="mutedv">none</span>') + '</div>' +
      `<select class="rm-add">${opt('', 'Link a room…')}</select>` +
      `<div class="kv"><span>Lighting template</span><span class="rm-v"><a class="fl rm-pick" data-what="rlight" data-types="LGTM">${esc(t.prim.rlight ? (t.prim.names || {})[t.prim.rlight] || t.prim.rlight : 'none')}</a>${t.prim.rlight ? `<button class="ib" data-unset="rlight" title="None">${icon('x')}</button>` : ''}</span>` +
      `<span>Image space</span><span class="rm-v"><a class="fl rm-pick" data-what="rims" data-types="IMGS">${esc(t.prim.rims ? (t.prim.names || {})[t.prim.rims] || t.prim.rims : 'none')}</a>${t.prim.rims ? `<button class="ib" data-unset="rims" title="None">${icon('x')}</button>` : ''}</span></div>`;
  } else if (k === 'portal'){
    const pod = t.prim.pod || [null, null];
    h += `<div class="kv"><span>From room</span><span><select data-pod="0">${opt(pod[0], 'none')}</select></span>` +
      `<span>To room</span><span><select data-pod="1">${opt(pod[1], 'none (outside)')}</select></span></div>`;
  }
  return h + '</div></div>';
}
function roomCardWire(box, t){
  for (const inp of box.querySelectorAll('[data-b]')){
    inp.onkeydown = e => { if (e.key === 'Enter') inp.blur(); if (e.key === 'Escape'){ inp.value = inp.defaultValue; inp.blur(); } };
    inp.onchange = () => {
      const v = parseFloat(inp.value); if (!(v > 0)){ inp.value = inp.defaultValue; return; }
      // (every size changed on the card, so steps on two fields in a row don't undo each other)
      const b = t.prim.b.slice();
      for (const el of inp.closest('.xform').querySelectorAll('[data-b]')){
        const w = parseFloat(el.value); if (w > 0 && el.value !== el.defaultValue) b[+el.dataset.b] = w / 2;
      }
      roomSend([{key: t.key, b}], 'Size ' + ROOMS.names[t.prim.kind].toLowerCase()).catch(() => {});
    };
    stepper(inp, {step: 1, digits: 2, min: 1});
  }
  for (const a of box.querySelectorAll('[data-room]')) a.onclick = () => { if (W.byKey.has(a.dataset.room)){ select([a.dataset.room]); focusSel(); } };
  for (const x of box.querySelectorAll('[data-unlink]')) x.onclick = () =>
    roomSend([{key: t.key, rooms: (t.prim.rooms || []).filter(r => r !== x.dataset.unlink)}], 'Unlink room').catch(() => {});
  const add = box.querySelector('.rm-add');
  if (add) add.onchange = () => { if (add.value) roomSend([{key: t.key, rooms: (t.prim.rooms || []).concat([add.value])}], 'Link room').catch(() => {}); };
  for (const s of box.querySelectorAll('[data-pod]')) s.onchange = () => {
    const pod = (t.prim.pod || [null, null]).slice(); pod[+s.dataset.pod] = s.value || null;
    roomSend([{key: t.key, pod}], 'Portal rooms').catch(() => {});
  };
  for (const x of box.querySelectorAll('[data-unset]')) x.onclick = () =>
    roomSend([{key: t.key, [x.dataset.unset]: null}], x.dataset.unset === 'rlight' ? 'Room lighting' : 'Room image space').catch(() => {});
  for (const a of box.querySelectorAll('.rm-pick')) a.onclick = async e => {
    e.preventDefault(); e.stopPropagation();
    const k = await pickRecord(a, a.dataset.types.split(','), a.dataset.what === 'rlight' ? 'Lighting template' : 'Image space');
    if (k) roomSend([{key: t.key, [a.dataset.what]: k}], a.dataset.what === 'rlight' ? 'Room lighting' : 'Room image space').catch(() => {});
  };
}
(() => {
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const g = W.byKey.get(key), t = (g && g.userData.thing) || thing;
    const body = $('rec-body');
    if (!t || !t.prim || !body || body.querySelector('.rm-card')) return;
    const box = document.createElement('div'); box.innerHTML = roomCard(t);
    const at = body.querySelector('.rc-acts');
    if (at) at.after(...box.childNodes); else body.prepend(...box.childNodes);
    roomCardWire(body.querySelector('.rm-card'), t);
  };
})();

// right-click: show or hide them; place one; link two rooms; join two rooms with a portal
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Room bounds', icon: 'cube', group: 'View', checked: !!W.show.rooms, run: roomsToggle});
    if (S.openCell) for (const k of ['room', 'portal', 'plane'])
      E.push({label: k === 'room' ? 'Room bound' : ROOMS.names[k], icon: 'plus', group: 'Place', gicon: 'plus', run: () => { if (!W.show.rooms) roomsToggle(); startPlace(ROOMS.bases[k]); }});
    const ts = W.sel.map(g => g.userData.thing).filter(t => t.prim);
    const rs = ts.filter(t => t.prim.kind === 'room'), ps = ts.filter(t => t.prim.kind === 'portal');
    if (rs.length === 2 && ts.length === 2){
      const [a, b] = rs;
      E.unshift({label: 'Link the two rooms', icon: 'layers', quick: true, run: () => roomSend([
        {key: a.key, rooms: [...new Set((a.prim.rooms || []).concat([b.key]))]},
        {key: b.key, rooms: [...new Set((b.prim.rooms || []).concat([a.key]))]}], 'Link rooms')});
    }
    if (rs.length === 2 && ps.length === 1 && ts.length === 3)
      E.unshift({label: 'Join the rooms with the portal', icon: 'door', quick: true, run: () => roomSend([{key: ps[0].key, pod: [rs[0].key, rs[1].key]}], 'Portal rooms')});
    return E;
  };
  const view = MENUS.find(m => m[0] === 'View')[1];
  const at = view.findIndex(it => it.label === 'Markers');
  view.splice(at + 1, 0, {label: 'Room bounds', checked: () => !!W.show.rooms, run: roomsToggle});
})();

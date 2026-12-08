// ---------- Decals and the Decal brush (6 Dec 2026, a tester's idea: "paint brush but specially for decals, so we could
// add like dirt decals or damage decals to building or walls or floor"; decalserve.py) ----------
// The game's decals are placed Texture Sets with decal data (blood, scorch marks, Falmer glow, giant paint, shadowmarks:
// 3,179 placements of 46 kinds), projecting along the reference's own +Y. Placed ones are drawn as their picture where
// they land (a quarter of it when the texture is a 2 x 2 sheet, as the game picks one). The brush paints them onto
// whatever is under the mouse, square to its face, one Undo a stroke: Tools › Decal brush (Shift+B), right-click › Tools.
const DEC = {list: [], picked: new Set(), on: false, size: 100, spacing: 80, spin: true, q: '', stroke: null};
const decBox = document.createElement('div');
decBox.className = 'dec';
panel('decals', 'Decal brush', 'brush', decBox, []);
{
  const st = document.createElement('style');
  st.textContent = `
.dec{display:flex;flex-direction:column;gap:7px;padding:8px;min-height:0}
.dec-list{border:1px solid var(--line);border-radius:5px;min-height:90px;max-height:300px;overflow:auto;background:var(--bg)}
.dec-row{display:flex;align-items:center;gap:6px;padding:3px 6px;cursor:pointer;border-bottom:1px solid var(--line)}
.dec-row:last-child{border-bottom:none}
.dec-row.on{background:var(--sel, rgba(200,160,80,.18))}
.dec-row span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dec-row em{color:var(--muted);font-style:normal;font-size:11.5px}
.dec-set{display:grid;grid-template-columns:104px 1fr;gap:5px 8px;align-items:center}
.dec-set label{color:var(--muted)}
.dec-set input[type=number]{width:72px}
.dec-acts{display:flex;gap:6px}
.dec-acts .on{border-color:var(--accent);color:var(--accent)}
`;
  document.head.appendChild(st);
}

// ---------- drawing placed decals ----------
const DEC_GEO = {};
function decalParts(t){
  const d = t.decal;
  let h = 0; for (const c of String(t.key)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const quarter = d.sub ? h % 4 : -1;
  const k = d.w + 'x' + d.h + '|' + quarter;
  if (!DEC_GEO[k]){
    const g = new T.PlaneGeometry(d.w, d.h);
    g.rotateX(Math.PI / 2);                   // (its face toward -Y: it projects along its own +Y, into what it lies on)
    if (quarter >= 0){
      const uv = g.getAttribute('uv'), ox = (quarter % 2) * 0.5, oy = Math.floor(quarter / 2) * 0.5;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, ox + uv.getX(i) * 0.5, oy + uv.getY(i) * 0.5);
    }
    g.computeBoundingBox();
    DEC_GEO[k] = g;
  }
  return [[DEC_GEO[k], material(d.tex, 'blend', true, false, null, null, true, true), true]];
}
{
  const _parts = thingParts;
  thingParts = async (t, urgent) => t.decal ? {parts: decalParts(t), scale: 1} : _parts(t, urgent);
}

// ---------- the brush ----------
async function decLoad(){
  const r = await get('/api/decals');
  DEC.list = r.decals || [];
  if (!DEC.picked.size && DEC.list.length) DEC.picked.add(DEC.list[0].key);
  decDraw();
  // (most placed first once Skyforge has counted what stands where: until then by name, asked again shortly)
  if (DEC.list.length && DEC.list.every(d => !d.uses) && !DEC.again){ DEC.again = true; setTimeout(() => decLoad().catch(() => {}), 10000); }
}
function decShown(){
  const q = DEC.q.trim().toLowerCase();
  return DEC.list.filter(d => !q || d.edid.toLowerCase().includes(q) || d.tex.toLowerCase().includes(q));
}
function decDraw(){
  // (the list keeps where it was scrolled: ticking a decal far down had jumped back to the top; a tester, 8 Dec 2026)
  const was = decBox.querySelector('.dec-list'), keep = was ? was.scrollTop : 0;
  decBox.innerHTML =`<input class="dec-q" placeholder="Filter: blood, burn, glow, symbol…" value="${esc(DEC.q)}">` +
    '<div class="dec-list"></div><div class="dec-set">' +
    `<label title="As the decal's own size (100%) or bigger or smaller: the reference's scale">Size %</label><input type="number" class="dec-size" min="10" max="500" step="10" value="${DEC.size}">` +
    `<label title="How far apart decals go down while you drag">Spacing</label><input type="number" class="dec-spacing" min="10" max="2000" step="10" value="${DEC.spacing}">` +
    `<label title="Each turned a random amount on the surface">Random turn</label><input type="checkbox" class="dec-spin"${DEC.spin ? ' checked' : ''}></div>` +
    `<div class="dec-acts"><button class="dec-paint${DEC.on ? ' on' : ''}" title="Click or drag in the Render Window to paint the ticked decals (Esc stops). One Undo a stroke.">${icon('brush')} Paint</button></div>` +
    '<p class="note">Ticked decals are used at random. Click or drag on walls, floors or the ground; with Ctrl, rub decals out.</p>';
  const list = decBox.querySelector('.dec-list');
  const rows = decShown();
  list.innerHTML = rows.length ? rows.map(d => `<div class="dec-row${DEC.picked.has(d.key) ? ' on' : ''}" data-k="${esc(d.key)}" title="${esc(d.tex)} · ${d.w} x ${d.h}${d.uses ? ' · placed ' + d.uses + ' times in the game' : ''}">` +
    `<input type="checkbox"${DEC.picked.has(d.key) ? ' checked' : ''}><span>${esc(d.edid || d.key)}</span><em>${Math.round(d.w)}×${Math.round(d.h)}</em></div>`).join('')
    : '<div class="pal-empty">No decals match.</div>';
  list.scrollTop = keep;
  list.onclick = e => {
    const row = e.target.closest('.dec-row'); if (!row) return;
    const k = row.dataset.k;
    if (e.target.type !== 'checkbox' && !e.ctrlKey && !e.shiftKey) DEC.picked.clear();
    if (DEC.picked.has(k) && (e.target.type === 'checkbox' || e.ctrlKey)) DEC.picked.delete(k); else DEC.picked.add(k);
    decDraw();
  };
  const q = decBox.querySelector('.dec-q');
  q.oninput = () => { DEC.q = q.value; const at = q.selectionStart; decDraw(); const n = decBox.querySelector('.dec-q'); n.focus(); n.setSelectionRange(at, at); };
  decBox.querySelector('.dec-size').onchange = e => { DEC.size = Math.max(10, Math.min(500, +e.target.value || 100)); };
  decBox.querySelector('.dec-spacing').onchange = e => { DEC.spacing = Math.max(10, Math.min(2000, +e.target.value || 80)); };
  decBox.querySelector('.dec-spin').onchange = e => { DEC.spin = e.target.checked; };
  decBox.querySelector('.dec-paint').onclick = () => decPainting(!DEC.on);
}
function decPainting(on){
  DEC.on = !!on;
  const b = decBox.querySelector('.dec-paint'); if (b) b.classList.toggle('on', DEC.on);
  if (DEC.on){
    if (!DEC.picked.size){ DEC.on = false; toast('Tick a decal in the Decal brush first'); return; }
    toast('Decal brush: click or drag on a surface to paint (Esc stops)');
  }
}
// (a decal's pose on a face: its +Y into the surface, square to it, turned on it; just off it, so it lies on it)
function decPose(h){
  let n = h.normal ? h.normal.clone().normalize() : new T.Vector3(0, 0, 1);
  const toCam = W.cam.position.clone().sub(h.point);
  if (n.dot(toCam) < 0) n.negate();
  const q = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), n.clone().negate());
  if (DEC.spin) q.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), Math.random() * Math.PI * 2));
  else if (Math.abs(n.z) < 0.7){              // (upright on a wall: the picture's top kept up)
    const up = new T.Vector3(0, 0, 1).applyQuaternion(q);
    const want = new T.Vector3(0, 0, 1).projectOnPlane(n).normalize();
    const a = Math.atan2(up.clone().cross(want).dot(n.clone().negate()), up.dot(want));
    q.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), a));
  }
  const e = new T.Euler().setFromQuaternion(q, 'XYZ');
  const at = h.point.clone().addScaledVector(n, 1.5);
  return [at.x, at.y, at.z, -e.x, -e.y, -e.z].map(v => Math.round(v * 10000) / 10000);
}
// (what's under the mouse to paint on: anything drawn, ground included, whatever Picking or "only my plugin's things"
// allow clicks to select; decals already there are seen through. A tester, 6 Dec 2026: outside it only painted on the
// landscape, not on meshes: hitThing goes by what can be picked)
function decHit(e){
  const r = ray(e);
  const hits = r.intersectObjects(visibleGroups().concat(W.lands ? [...W.lands] : []), true);
  for (const h of hits){
    let o = h.object; while (o && !o.userData.thing && !o.userData.land) o = o.parent;
    if (o && o.userData.thing && o.userData.thing.decal) continue;
    if (h.object.material && (h.object.material.userData || {}).fx) continue;     // (mist, glows: not surfaces)
    return {point: h.point, normal: h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new T.Vector3(0, 0, 1)};
  }
  return null;
}
function decDab(e){
  const h = decHit(e);
  if (!h) return;
  const st = DEC.stroke;
  if (st.last && st.last.distanceTo(h.point) < DEC.spacing * DEC.size / 100) return;
  st.last = h.point.clone();
  const keys = [...DEC.picked], k = keys[Math.floor(Math.random() * keys.length)];
  const d = DEC.list.find(x => x.key === k); if (!d) return;
  const p = decPose(h), s = Math.round(DEC.size) / 100;
  st.items.push({base: k, p, s});
  // (seen at once: drawn as it will be, until the stroke is placed)
  const t = {key: 'dec-ghost-' + st.items.length, decal: d, p, s};
  const g = new T.Group(); setTransform(g, t);
  for (const [geo, mat] of decalParts(t)) g.add(new T.Mesh(geo, mat));
  W.scene.add(g); st.ghosts.push(g);
}
// (rubbing out: every decal whose middle is within the brush of the surface under the mouse goes, as one Undo)
function decRub(e){
  const h = decHit(e); if (!h) return;
  const r = Math.max(40, DEC.spacing * DEC.size / 100 * 0.75), p = new T.Vector3();
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || !t.decal || !g.visible || DEC.stroke.gone.has(t.key)) continue;
    if (g.getWorldPosition(p).distanceTo(h.point) <= r){ DEC.stroke.gone.add(t.key); g.visible = false; DEC.stroke.ghosts.push(g); }
  }
}
async function decEnd(){
  const st = DEC.stroke; DEC.stroke = null;
  if (!st) return;
  if (st.rub){
    for (const g of st.ghosts) g.visible = thingVisible(g.userData.thing);
    if (!st.gone.size) return;
    try {
      const keys = [...st.gone];
      await send('/api/edit', {label: 'Decal brush: ' + keys.length + (keys.length === 1 ? ' decal' : ' decals') + ' rubbed out',
        changes: keys.map(key => ({key, removed: true}))});
      await refresh(keys);
    } catch (e){ fail(e); }
    return;
  }
  for (const g of st.ghosts) W.scene.remove(g);
  if (!st.items.length) return;
  try {
    const r = await send('/api/place', {cell: S.openCell, items: st.items,
      label: 'Decal brush: ' + st.items.length + (st.items.length === 1 ? ' decal' : ' decals')});
    if (typeof FR_DOWN !== 'undefined') FR_DOWN = {el: decBox, t: performance.now(), pan: 'decals'};
    await refresh(r.keys);
  } catch (e){ fail(e); }
}
function decOpen(){ openPanel('decals'); if (!DEC.list.length) decLoad().catch(fail); }

(() => {
  if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('decals')) && !DOCK.layout.float.decals &&
      !DOCK.layout.closed.includes('decals')) DOCK.layout.closed.push('decals');
  addEventListener('pointerdown', e => {
    if (!DEC.on || e.button !== 0 || !W.ren || e.target !== W.ren.domElement || e.altKey || e.shiftKey || W.placing) return;
    if (!S.openCell){ toast('Open a place first'); return; }
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    // (Ctrl: rub out instead, as Scatter's Ctrl takes things away; a tester, 6 Dec 2026)
    DEC.stroke = {items: [], ghosts: [], last: null, rub: e.ctrlKey || e.metaKey, gone: new Set()};
    if (DEC.stroke.rub) decRub(e); else decDab(e);
  }, true);
  addEventListener('pointermove', e => { if (DEC.stroke && e.buttons & 1) (DEC.stroke.rub ? decRub : decDab)(e); }, true);
  addEventListener('pointerup', e => { if (DEC.stroke){ e.stopPropagation(); decEnd(); } }, true);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === 'Escape' && DEC.on){ decPainting(false); return; }
    if (e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key || '').toLowerCase() === 'b'){ e.preventDefault(); e.stopPropagation(); decOpen(); }
  }, true);
  const tools = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (tools) tools.push({label: 'Decal brush', key: 'Shift+B', run: decOpen});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Decal brush', icon: 'brush', group: 'Tools', key: 'Shift+B', run: decOpen});
    return E;
  };
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['Shift+B', 'Decal brush: paint blood, burns, glow, paint marks onto walls and floors']);
})();

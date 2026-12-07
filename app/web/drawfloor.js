// ---------- Draw floor (the owner, 7 Dec 2026: "'draw' or 'paint' ground when you have it selected, so instead of
// lining up your floor tiles individually, you just draw it on the map") ----------
// The shelf's Build tab: Draw, then a floor piece (the kit's first floor until another is clicked). Dragging in the
// Render Window paints squares of the piece's own size, edge to edge, level with the surface first pressed on (the
// empty floor plane of a new interior, or a floor already there); the squares show see-through while dragging and are
// placed when the mouse is let go, one Undo. Ctrl+drag rubs out tiles of that piece. Squares line up with tiles of the
// same piece already there. Esc or Draw again stops.
const DF = {on: false, it: null, stroke: null, ghosts: null};

function dfStep(it){
  const s = it && it.size;
  return s && s[0] >= 32 && s[1] >= 32 ? [s[0], s[1]] : null;
}
function dfToggle(on){
  DF.on = on === undefined ? !DF.on : !!on;
  if (DF.on){
    if (!S.openCell){ DF.on = false; return toast('Open a place first'); }
    if (!DF.it){
      const B = SHF.build, g = B && (B.groups || []).find(x => x.name === 'Floors');
      DF.it = g && g.items.find(dfStep) || null;
    }
    if (!DF.it){ DF.on = false; return toast('Pick a floor piece in the shelf\'s Build tab first'); }
    if (typeof stopPlacing === 'function' && W.placing) stopPlacing();
  }
  dfHint();
  if (typeof shfDraw === 'function') shfDraw();
}
function dfHint(){
  const h = $('hint'); if (!h) return;
  if (DF.on){
    h.textContent = 'Draw floor: drag to paint · Ctrl+drag rubs out · Esc stops';
    h.title = 'Painting ' + (DF.it.name || DF.it.base) + ': click another floor in the shelf to paint with it';
    h.classList.add('on');
  } else h.classList.remove('on');
}
// the squares' grid: lined up with a tile of this piece already in the place, else with the place's origin
function dfOrigin(it, step){
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (t.bkey !== it.key || t.state === 'removed') continue;
    const c = dfCentre(it, t.p);
    return [((c[0] % step[0]) + step[0]) % step[0] - step[0] / 2, ((c[1] % step[1]) + step[1]) % step[1] - step[1] / 2];
  }
  return [0, 0];
}
// a tile's middle (x, y) and top from where it stands (turned in quarters only: the box is the record's own, unturned)
function dfCentre(it, p){
  const lo = it.lo || [-it.size[0] / 2, -it.size[1] / 2, -it.size[2]];
  return [p[0] + lo[0] + it.size[0] / 2, p[1] + lo[1] + it.size[1] / 2, p[2] + lo[2] + it.size[2]];
}
function dfCell(x, y, st){
  st = st || DF.stroke;
  return [Math.floor((x - st.o[0]) / st.step[0]), Math.floor((y - st.o[1]) / st.step[1])];
}
function dfGhost(i, j){
  const st = DF.stroke, k = i + ',' + j;
  if (st.cells.has(k)) return;
  st.cells.add(k);
  const m = new T.Mesh(new T.PlaneGeometry(st.step[0] - 4, st.step[1] - 4),
    new T.MeshBasicMaterial({color: st.erase ? 0xd05040 : 0xd8b060, transparent: true, opacity: 0.35, depthWrite: false, side: T.DoubleSide}));
  m.position.set(st.o[0] + (i + 0.5) * st.step[0], st.o[1] + (j + 0.5) * st.step[1], st.z + 2);
  m.renderOrder = 999;
  DF.ghosts.add(m);
}
function dfAt(e){
  const st = DF.stroke, r = ray(e), at = new T.Vector3();
  if (!r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -st.z), at)) return;
  const [i, j] = dfCell(at.x, at.y);
  // (fast drags: every square on the way from the last one)
  const [li, lj] = st.last || [i, j], n = Math.max(Math.abs(i - li), Math.abs(j - lj), 1);
  for (let s = 1; s <= n; s++) dfGhost(Math.round(li + (i - li) * s / n), Math.round(lj + (j - lj) * s / n));
  st.last = [i, j];
}
function dfStart(e){
  const it = DF.it, step = dfStep(it), h = hitThing(e);
  if (!h) return;
  DF.stroke = {step, o: dfOrigin(it, step), z: Math.round(h.point.z), cells: new Set(), erase: e.ctrlKey || e.metaKey, last: null};
  DF.ghosts = new T.Group(); W.scene.add(DF.ghosts);
  dfAt(e);
  const mv = ev => dfAt(ev);
  const up = () => { removeEventListener('pointermove', mv, true); removeEventListener('pointerup', up, true); dfEnd().catch(fail); };
  addEventListener('pointermove', mv, true); addEventListener('pointerup', up, true);
}
async function dfEnd(){
  const st = DF.stroke, it = DF.it; DF.stroke = null;
  if (DF.ghosts){ W.scene.remove(DF.ghosts); DF.ghosts.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); DF.ghosts = null; }
  if (!st || !st.cells.size) return;
  // tiles of this piece already there, by square (any height within a step: a floor painted over is left alone)
  const have = new Map();
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (t.bkey !== it.key || t.state === 'removed') continue;
    const c = dfCentre(it, t.p);
    if (Math.abs(c[2] - st.z) > 64) continue;
    have.set(dfCell(c[0], c[1], st).join(','), t.key);
  }
  if (st.erase){
    const keys = [...st.cells].map(k => have.get(k)).filter(Boolean);
    if (!keys.length) return;
    await send('/api/edit', {label: 'Rub out floor', changes: keys.map(key => ({key, removed: true}))});
    await refresh([]);
    return;
  }
  const lo = it.lo || [-it.size[0] / 2, -it.size[1] / 2, -it.size[2]];
  const items = [...st.cells].filter(k => !have.has(k)).map(k => {
    const [i, j] = k.split(',').map(Number);
    const cx = st.o[0] + (i + 0.5) * st.step[0], cy = st.o[1] + (j + 0.5) * st.step[1];
    const p = [cx - lo[0] - it.size[0] / 2, cy - lo[1] - it.size[1] / 2, st.z - lo[2] - it.size[2], 0, 0, 0];
    return {base: it.key, p: p.map(v => Math.round(v * 100) / 100), s: 1};
  });
  if (!items.length) return;
  const r = await send('/api/place', {label: 'Draw floor', cell: S.openCell, items});
  await refresh(r.keys || []);
  toast('Drew ' + items.length + ' floor tile' + (items.length === 1 ? '' : 's'), 'ok');
}

(() => {
  addEventListener('pointerdown', e => {
    if (!DF.on || e.button !== 0 || e.altKey || !W.ren || e.target !== W.ren.domElement) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    dfStart(e);
  }, true);
  addEventListener('keydown', e => {
    if (DF.on && e.key === 'Escape' && !typing(e)){ e.preventDefault(); e.stopPropagation(); dfToggle(false); }
  }, true);
  // (the shelf: a Draw button in the Build tab; clicking a floor tile while drawing picks it instead of taking it in hand)
  if (typeof shfDraw === 'function'){
    const _draw = shfDraw;
    shfDraw = function(){
      _draw();
      const el = SHF.el, chips = el && el.querySelector('.shf-chips');
      if (!chips || SHF.mode !== 'build' || !SHF.build || !SHF.build.groups) return;
      const b = document.createElement('button');
      b.className = 'shf-drawbtn' + (DF.on ? ' on' : '');
      b.innerHTML = icon('brush') + 'Draw';
      b.title = DF.on ? 'Drawing with ' + (DF.it.name || DF.it.base) + ': click to stop (Esc)' : 'Draw floor: drag in the view to paint floor tiles of the kit, edge to edge (Ctrl+drag rubs out)';
      b.onclick = () => dfToggle();
      chips.prepend(b);
      if (DF.on) for (const t of el.querySelectorAll('.shf-t')) if (t.dataset.k === (DF.it && DF.it.key)) t.classList.add('on');
    };
    const _place = shfPlace;
    shfPlace = function(it){
      if (DF.on && dfStep(it)){ DF.it = it; dfHint(); shfDraw(); return; }
      return _place(it);
    };
    const _entries = shfEntries;
    shfEntries = function(it){
      const E = _entries(it);
      if (dfStep(it) && it.type === 'STAT') E.splice(1, 0, {label: 'Draw floor with it', icon: 'brush', run: () => { DF.it = it; dfToggle(true); }});
      return E;
    };
  }
  const st = document.createElement('style');
  st.textContent = '#shelf .shf-drawbtn{flex:none;display:inline-flex;gap:4px;align-items:center}#shelf .shf-drawbtn.on{border-color:var(--accent);color:var(--accent2)}';
  document.head.appendChild(st);
  // (after an Undo or another place, nothing to do: the brush keeps its piece; a place closed stops it)
  setInterval(() => { if (DF.on && !S.openCell) dfToggle(false); }, 1000);
})();

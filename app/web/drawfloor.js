// ---------- Draw floor and the building brushes (the owner, 7 Dec 2026: "'draw' or 'paint' ground when you have it
// selected, so instead of lining up your floor tiles individually, you just draw it on the map", then "draw in interior
// walls, automatically draw them around perimeter outside, but also be able to place stairs and migrate up and down") --
// The shelf's Build tab has a bar of brushes over its pieces:
//   Floor     drag in the Render Window paints squares of the floor piece's own size, edge to edge (Ctrl rubs out)
//   Wall      drag along the floor's edges draws walls (inside a room too); Ctrl rubs them out
//   Doorway   a click on an edge swaps its wall for the kit's doorway, or back
//   Stairs    a click on a square puts the kit's stairs there (R turns them first); the floor above opens over them
//   ▲ ▼       the storey drawn on (PgUp / PgDn while drawing); storeys above it are hidden while drawing
//   Auto walls  walls and corners follow the floor's outline as it's painted or rubbed out
//   Walls     puts every missing wall and corner of this storey; Roof: the kit's roof over the top storey
// Every piece is turned and placed as the game's own rooms built with that floor have it (shelfserve.kit_fit: measured,
// not guessed), and a stroke with the walls it brings is one Undo.
const DF = {on: false, mode: 'floor', it: null, itUp: null, stroke: null, ghosts: null, k: 0, z0: null, fit: null,
            fits: {}, turn: 0, above: null, auto: localStorage.getItem('skyforge-df-auto') !== '0'};
const DF_MODES = [['floor', 'Floor', 'brush', 'Drag in the view to paint floor squares of the piece, edge to edge; Shift+drag fills a rectangle; Ctrl+drag rubs them out'],
  ['wall', 'Wall', 'cube', 'Drag along the floor\'s edges to draw walls, inside a room too; Ctrl+drag rubs walls out'],
  ['door', 'Doorway', 'door', 'Click an edge: its wall becomes the kit\'s doorway, a doorway a wall again'],
  ['stair', 'Stairs', 'order', 'Click a square to put the kit\'s stairs there, up to the next storey (R turns them first); the floor above opens over them']];

function dfStep(it){
  const s = it && it.size;
  return s && s[0] >= 32 && s[1] >= 32 ? [s[0], s[1]] : null;
}
function dfFirstFloor(){
  const B = SHF.build, g = B && (B.groups || []).find(x => x.name === 'Floors');
  return g && g.items.find(dfStep) || null;
}
// (a floor of the kit the shelf shows: one picked from another kit is let go)
function dfInKit(it){
  const B = SHF.build, g = B && (B.groups || []).find(x => x.name === 'Floors');
  return !!(it && g && g.items.some(x => x.key === it.key || (x.variants || []).some(v => v.key === it.key)));
}
// the floor to start with: the one whose rooms in the game give the fullest set to build with (shelfserve.best_floor)
async function dfStartFloor(){
  const B = SHF.build, step = dfStep(dfFirstFloor());
  if (!B || !B.kit || !step) return dfFirstFloor();
  const r = await busy('Finding the floor the game builds rooms with', () => get('/api/shelf/bestfloor?kit=' + encodeURIComponent(B.kit) + '&step=' + step[0]));
  if (r && r.item){ toast('Floor: ' + (r.item.name || r.item.base) + ', the floor the game builds this kit\'s rooms with (click another in the shelf to use it)', 'ok', 4000); return r.item; }
  return dfFirstFloor();
}
function dfToggle(on, mode){
  if (mode) DF.mode = mode;
  DF.on = on === undefined ? !DF.on : !!on;
  if (DF.on){
    if (!S.openCell){ DF.on = false; return toast('Open a place first'); }
    if (DF.it && !DF.picked && !dfInKit(DF.it)){ DF.it = null; DF.itUp = null; DF.fit = null; DF.wall = DF.corner = DF.door = DF.stair = null; }
    if (!DF.it){
      if (!dfFirstFloor()){ DF.on = false; return toast('This kit has no floor pieces to draw with: pick another kit in the shelf'); }
      DF.on = false;
      return dfStartFloor().then(it => { DF.it = it; DF.fit = null; dfToggle(true, mode); }).catch(fail);
    }
    if (typeof stopPlacing === 'function' && W.placing) stopPlacing();
    dfFitGet().then(() => { dfLevelShow(); dfHint(); }).catch(fail);
  }
  if (!DF.on){ dfGhostsAway(); dfLevelShow(); }
  dfHint();
  if (typeof shfDraw === 'function') shfDraw();
}
function dfHint(){
  const h = $('hint'); if (!h) return;
  if (DF.on){
    const m = DF_MODES.find(x => x[0] === DF.mode), lvl = DF.k ? ' · storey ' + (DF.k + 1) : '';
    h.textContent = m[1] + lvl + ': ' + {floor: 'drag to paint · Shift+drag a rectangle · Ctrl+drag rubs out', wall: 'drag along edges · Ctrl+drag rubs out',
      door: 'click a wall', stair: 'click a square · R turns'}[DF.mode] + ' · PgUp/PgDn storey · Esc stops';
    h.title = m[3];
    h.classList.add('on');
  } else h.classList.remove('on');
}
// (how the game builds round this floor: storey height, the floor upstairs, walls, corners, doorway, roof, stairs)
async function dfFitGet(){
  const kit = (SHF.build && SHF.build.kit) || '', step = dfStep(DF.it);
  if (!step) return null;
  const ck = kit + '|' + DF.it.key;
  if (!DF.fits[ck] || DF.fits[ck].building){
    const f = await get('/api/shelf/fit?kit=' + encodeURIComponent(kit) + '&step=' + step[0] + '&floor=' + encodeURIComponent(DF.it.key));
    DF.fits[ck] = f;
  }
  DF.fit = DF.fits[ck].building ? null : DF.fits[ck];
  return DF.fit;
}
function dfStorey(){ return (DF.fit && DF.fit.storey) || 256; }
// the floor pieces that count as this floor: the kit's floors of the same size, and the one upstairs
function dfFloorItems(){
  const m = new Map(), step = dfStep(DF.it), B = SHF.build, g = B && (B.groups || []).find(x => x.name === 'Floors');
  if (!step) return m;
  const same = it => { const s = dfStep(it); return s && Math.abs(s[0] - step[0]) <= 8 && Math.abs(s[1] - step[1]) <= 8; };
  for (const it of (g ? g.items : [])) if (same(it)) m.set(it.key, it);
  const up = DF.fit && DF.fit.upper && DF.fit.items[DF.fit.upper];
  for (const it of [DF.it, DF.itUp, up]) if (it && same(it)) m.set(it.key, it);
  return m;
}
function dfUpItem(){ return DF.itUp || (DF.fit && DF.fit.upper && DF.fit.items[DF.fit.upper]) || DF.it; }
function dfItemFor(k){ return k ? dfUpItem() : DF.it; }
// a tile's middle (x, y) and top from where it stands (turned in quarters only: the box is the record's own, unturned)
function dfCentre(it, p){
  const lo = it.lo || [-it.size[0] / 2, -it.size[1] / 2, -it.size[2]];
  return [p[0] + lo[0] + it.size[0] / 2, p[1] + lo[1] + it.size[1] / 2, p[2] + lo[2] + dfWalk(it)];
}
// where one walks on a piece, over its box's bottom: a slab's top; a room module (floor and ceiling in one, as the
// Nordic tombs' are) its bottom
function dfWalk(it){ return it.size[2] <= 64 ? it.size[2] : 0; }
// the drawn floor: every tile of these pieces in the place, by square and storey; the squares' grid lines up with them
function dfTiles(){
  const fl = dfFloorItems(), step = dfStep(DF.it), got = [];
  for (const g of W.byKey.values()){
    const t = g.userData.thing, it = fl.get(t.bkey);
    if (!it || t.state === 'removed') continue;
    got.push({key: t.key, bkey: t.bkey, c: dfCentre(it, t.p)});
  }
  let o = [0, 0];
  if (got.length){ const c = got[0].c; o = [((c[0] % step[0]) + step[0]) % step[0] - step[0] / 2, ((c[1] % step[1]) + step[1]) % step[1] - step[1] / 2]; }
  const z0 = got.length ? Math.min(...got.map(x => x.c[2])) : DF.z0;
  const grid = {o, step}, tiles = new Map(), sto = dfStorey();
  for (const x of got){
    const [i, j] = dfCell(x.c[0], x.c[1], grid), k = Math.round((x.c[2] - z0) / sto);
    tiles.set(i + ',' + j + ',' + k, {i, j, k, top: x.c[2], key: x.key, bkey: x.bkey});
  }
  return {tiles, grid, z0};
}
function dfCell(x, y, st){
  st = st || DF.stroke;
  return [Math.floor((x - st.o[0]) / st.step[0]), Math.floor((y - st.o[1]) / st.step[1])];
}
function dfMid(grid, i, j){ return [grid.o[0] + (i + 0.5) * grid.step[0], grid.o[1] + (j + 0.5) * grid.step[1]]; }
// the game's turn: local -> world
function dfL2W(lx, ly, rz){ const c = Math.cos(rz), s = Math.sin(rz); return [lx * c + ly * s, -lx * s + ly * c]; }
function dfW2L(dx, dy, rz){ const c = Math.cos(rz), s = Math.sin(rz); return [dx * c - dy * s, dx * s + dy * c]; }
// an edge between two squares, the same whichever side names it
function dfEdge(i, j, di, dj){ return di ? 'v' + (di > 0 ? i + 1 : i) + ',' + j : 'h' + i + ',' + (dj > 0 ? j + 1 : j); }
function dfEdgeSides(e){
  const [a, b] = e.slice(1).split(',').map(Number);
  return e[0] === 'v' ? [[a - 1, b, 1, 0], [a, b, -1, 0]] : [[a, b - 1, 0, 1], [a, b, 0, -1]];
}

// ---------- the building pieces standing round the floor, read back from where they stand ----------
function dfChosen(){
  const F = DF.fit || {};
  return {wall: DF.wall || F.wall, corner: DF.corner || F.corner, door: DF.door || F.doorway, stair: DF.stair || F.stair,
          roof: F.roof, roofcorner: F.roofcorner, ceiling: F.ceiling};
}
function dfPieces(k, T_){
  const F = DF.fit, ch = dfChosen(), sto = dfStorey(), edges = new Map(), corners = new Map(), stairs = [];
  if (!F) return {edges, corners, stairs};
  const z0 = T_.z0;
  for (const g of W.byKey.values()){
    const t = g.userData.thing, e = F.pieces[t.bkey];
    if (!e || t.state === 'removed') continue;
    const rz = t.p[5] || 0, v = dfL2W(e.v[0], e.v[1], rz), c = [t.p[0] + v[0], t.p[1] + v[1]];
    const kk = Math.round((t.p[2] - e.v[2] - z0) / sto);
    const [i, j] = dfCell(c[0], c[1], T_.grid);
    if (t.bkey === ch.stair){ stairs.push({key: t.key, i, j, k: kk, p: t.p, e}); continue; }
    if (kk !== k) continue;
    const isWall = t.bkey === ch.wall || t.bkey === ch.door || e.slot === 'wall' || e.slot === 'doorway';
    const isCorner = t.bkey === ch.corner || e.slot === 'corner';
    if (!isWall && !isCorner) continue;
    const sides = e.open.map(([x, y]) => dfL2W(x, y, rz).map(Math.round));
    const door = t.bkey === ch.door || e.slot === 'doorway';
    if (isWall && sides.length === 1){
      const ek = dfEdge(i, j, sides[0][0], sides[0][1]);
      if (!edges.has(ek)) edges.set(ek, []);
      edges.get(ek).push({key: t.key, owner: [i, j], side: sides[0], door});
    } else if (isCorner && sides.length === 2){
      const ax = sides.find(s => s[0])[0], ay = sides.find(s => s[1])[1], ck = i + ',' + j + ',' + ax + ',' + ay;
      if (!corners.has(ck)) corners.set(ck, []);
      corners.get(ck).push({key: t.key});
    }
  }
  return {edges, corners, stairs};
}
// a piece of the kit put for square (i, j), turned so the sides it stands on (as the game has them: e.open, in its own
// frame) are `sides`; null when no turn fits
function dfPut(key, e, grid, i, j, top, sides){
  for (let q = 0; q < 4; q++){
    const rz = q * Math.PI / 2;
    const got = e.open.map(([x, y]) => dfL2W(x, y, rz).map(Math.round));
    if (!got.every(([x, y]) => sides.some(([a, b]) => a === x && b === y))) continue;
    const [cx, cy] = dfMid(grid, i, j), v = dfL2W(e.v[0], e.v[1], rz);
    return {base: key, p: [cx - v[0], cy - v[1], top + e.v[2], 0, 0, rz].map(x => Math.round(x * 100) / 100), s: 1};
  }
  return null;
}
// the outline's walls and corners for storey k: what's missing is put, what no longer stands on the outline is taken
// away. `closed`: edges a stroke just painted floor across (a wall there goes: the room grew through it). Walls drawn
// inside a room (floor on both sides) stay.
function dfOutline(k, closed){
  const F = DF.fit, ch = dfChosen();
  const W_ = ch.wall && F && F.pieces[ch.wall], C_ = ch.corner && F && F.pieces[ch.corner];
  if (!W_) return {items: [], gone: [], why: 'nowall'};
  // (the opening over stairs from below is part of the room, not its edge: no walls round it)
  const T_ = dfTiles(), gaps = dfGaps(k, T_), P = dfPieces(k, T_);
  const has = (i, j) => T_.tiles.has(i + ',' + j + ',' + k) || gaps.has(i + ',' + j);
  const gone = new Set(), items = [];
  for (const [ek, list] of P.edges){
    const sides = dfEdgeSides(ek), fa = has(sides[0][0], sides[0][1]), fb = has(sides[1][0], sides[1][1]);
    for (const w of list){
      if (!fa && !fb) gone.add(w.key);
      else if (fa && fb){ if (closed && closed.has(ek)) gone.add(w.key); }
      else if (!has(w.owner[0], w.owner[1])) gone.add(w.key);         // (its square went: put again for the other side)
    }
  }
  const coverC = C_ && Math.min(C_.size[0], C_.size[1]) >= 0.75 * T_.grid.step[0];   // (a corner that fills both edges)
  const want = new Set();
  for (const t of dfSquares(k, T_, gaps)){
    const open = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([di, dj]) => !has(t.i + di, t.j + dj));
    const corners = [];
    if (C_) for (const ax of [1, -1]) for (const ay of [1, -1])
      if (open.some(([a, b]) => a === ax && !b) && open.some(([a, b]) => !a && b === ay)) corners.push([ax, ay]);
    // (a plain wall on an edge a corner piece now fills: it goes, they'd stand in each other)
    if (coverC) for (const [di, dj] of open) if (corners.some(([ax, ay]) => ax === di || ay === dj))
      for (const w of P.edges.get(dfEdge(t.i, t.j, di, dj)) || []) if (!w.door) gone.add(w.key);
    for (const [ax, ay] of corners){
      const ck = t.i + ',' + t.j + ',' + ax + ',' + ay;
      want.add(ck);
      if ((P.corners.get(ck) || []).some(c => !gone.has(c.key))) continue;
      const it = dfPut(ch.corner, C_, T_.grid, t.i, t.j, t.top, [[ax, 0], [0, ay]]);
      if (it) items.push(it);
    }
    for (const [di, dj] of open){
      if (coverC && corners.some(([ax, ay]) => ax === di || ay === dj)) continue;
      const ek = dfEdge(t.i, t.j, di, dj);
      if ((P.edges.get(ek) || []).some(w => !gone.has(w.key))) continue;
      const it = dfPut(ch.wall, W_, T_.grid, t.i, t.j, t.top, [[di, dj]]);
      if (it) items.push(it);
    }
  }
  for (const [ck, list] of P.corners) if (!want.has(ck)) for (const c of list) gone.add(c.key);
  return {items, gone: [...gone]};
}
// the squares of storey k: its tiles and the openings over stairs from below (walled and roofed like the rest)
function dfSquares(k, T_, gaps){
  const out = [...T_.tiles.values()].filter(t => t.k === k), top = out.length ? out[0].top : T_.z0 + k * dfStorey();
  for (const g of gaps || []){ const [i, j] = g.split(',').map(Number); if (!T_.tiles.has(i + ',' + j + ',' + k)) out.push({i, j, k, top}); }
  return out;
}
// several changes as one Undo (one's own Group left as it is when it's open)
async function dfInGroup(label, fn){
  const mine = !(S.edits && S.edits.group);
  if (mine) await post('/api/group', {on: true, name: label});
  try { return await fn(); }
  finally { if (mine){ const g = await post('/api/group', {on: false}); if (g && g.edits) showEdits(g.edits); } }
}
async function dfApply(label, items, gone, select){
  let keys = [];
  if (items.length){ const r = await send('/api/place', {label, cell: S.openCell, items}); keys = r.keys || []; }
  if (gone.length) await send('/api/edit', {label, changes: gone.map(key => ({key, removed: true}))});
  if (items.length || gone.length) await refresh(select ? keys : []);
  return keys;
}

// ---------- storeys: the one drawn on; those above it hidden while drawing ----------
function dfLevelZ(k){ const T_ = dfTiles(); return T_.z0 == null ? null : T_.z0 + k * dfStorey(); }
function dfLevel(dk){
  const T_ = dfTiles();
  if (T_.z0 == null) return toast('Draw the ground floor first');
  const top = Math.max(0, ...[...T_.tiles.values()].map(t => t.k));
  const k = Math.max(0, Math.min(top + 1, DF.k + dk));
  if (k === DF.k) return toast(dk > 0 ? 'Draw on this storey first: one more storey at a time' : 'This is the ground floor');
  DF.k = k;
  dfLevelShow();
  dfHint();
  if (typeof shfDraw === 'function') shfDraw();
  toast('Storey ' + (k + 1) + (k && !DF.itUp && DF.fit && DF.fit.upper ? ': floors here are ' + (dfUpItem().name || dfUpItem().base) + ', as the game\'s houses have upstairs' : ''), 'ok', 2500);
}
function dfLevelShow(){
  const was = DF.above;
  DF.above = null;
  if (DF.on && S.openCell){
    const z = dfLevelZ(DF.k);
    if (z != null){
      const box = new T.Box3(), cut = z + Math.min(dfStorey() * 0.75, 200);
      DF.above = new Set();
      for (const g of W.byKey.values()){
        const t = g.userData.thing;
        if (t.marker) continue;
        box.setFromObject(g);
        if (!box.isEmpty() && box.min.z > cut) DF.above.add(t.key);
      }
    }
  }
  if (was || DF.above) restyle();
}

// ---------- strokes ----------
function dfPlane(e){
  const st = DF.stroke, r = ray(e), at = new T.Vector3();
  return r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -st.z), at) ? at : null;
}
function dfGhostSquare(i, j){
  const st = DF.stroke, k = i + ',' + j;
  if (st.cells.has(k)) return;
  if (!st.erase && st.gaps && st.gaps.has(k)) return;
  st.cells.add(k);
  const m = new T.Mesh(new T.PlaneGeometry(st.step[0] - 4, st.step[1] - 4),
    new T.MeshBasicMaterial({color: st.erase ? 0xd05040 : 0xd8b060, transparent: true, opacity: 0.35, depthWrite: false, side: T.DoubleSide}));
  const [x, y] = dfMid(st, i, j);
  m.position.set(x, y, st.z + 2);
  m.renderOrder = 999;
  DF.ghosts.add(m);
}
function dfGhostEdge(ek){
  const st = DF.stroke;
  if (st.edges.has(ek)) return;
  const [a, b] = ek.slice(1).split(',').map(Number), vert = ek[0] === 'v';
  st.edges.add(ek);
  const len = vert ? st.step[1] : st.step[0];
  const m = new T.Mesh(new T.BoxGeometry(vert ? 12 : len - 8, vert ? len - 8 : 12, 120),
    new T.MeshBasicMaterial({color: st.erase ? 0xd05040 : 0xd8b060, transparent: true, opacity: 0.45, depthWrite: false}));
  m.position.set(st.o[0] + (vert ? a : a + 0.5) * st.step[0], st.o[1] + (vert ? b + 0.5 : b) * st.step[1], st.z + 60);
  m.renderOrder = 999;
  DF.ghosts.add(m);
}
// the edge nearest a point on the storey's plane
function dfNearEdge(x, y, st){
  const [i, j] = dfCell(x, y, st), fx = (x - st.o[0]) / st.step[0] - i, fy = (y - st.o[1]) / st.step[1] - j;
  const d = [[fx, -1, 0], [1 - fx, 1, 0], [fy, 0, -1], [1 - fy, 0, 1]].sort((a, b) => a[0] - b[0])[0];
  return dfEdge(i, j, d[1], d[2]);
}
function dfAt(e){
  const st = DF.stroke, at = dfPlane(e);
  if (!at) return;
  if (st.mode === 'wall'){ dfGhostEdge(dfNearEdge(at.x, at.y, st)); return; }
  const [i, j] = dfCell(at.x, at.y);
  // (Shift: the rectangle from the square pressed on to the one under the mouse, drawn again as it changes)
  if (st.rect){
    if (st.last && st.last[0] === i && st.last[1] === j) return;
    st.last = [i, j];
    st.cells.clear();
    DF.ghosts.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    DF.ghosts.clear();
    const [a, b] = st.from || (st.from = [i, j]);
    for (let x = Math.min(a, i); x <= Math.max(a, i); x++) for (let y = Math.min(b, j); y <= Math.max(b, j); y++) dfGhostSquare(x, y);
    return;
  }
  // (fast drags: every square on the way from the last one, side by side: a step across and then along, never a
  // diagonal jump, which would leave squares touching only at their corners)
  let [ci, cj] = st.last || [i, j];
  dfGhostSquare(ci, cj);
  while (ci !== i || cj !== j){
    const di = i - ci, dj = j - cj;
    if (Math.abs(di) >= Math.abs(dj)) ci += Math.sign(di); else cj += Math.sign(dj);
    dfGhostSquare(ci, cj);
  }
  st.last = [i, j];
}
// squares of storey k over stairs from the storey below: left open
function dfGaps(k, T_){
  const gaps = new Set(), F = DF.fit, ch = dfChosen();
  if (!k || !F || !ch.stair || !F.pieces[ch.stair] || !F.pieces[ch.stair].box) return gaps;
  const b = F.pieces[ch.stair].box, P = dfPieces(k - 1, T_);
  for (const s of P.stairs){
    if (s.k !== k - 1) continue;
    for (let di = -3; di <= 3; di++) for (let dj = -3; dj <= 3; dj++){
      const i = s.i + di, j = s.j + dj, [x, y] = dfMid(T_.grid, i, j), [lx, ly] = dfW2L(x - s.p[0], y - s.p[1], s.p[5] || 0);
      if (lx > b[0] - 16 && lx < b[3] + 16 && ly > b[1] - 16 && ly < b[4] + 16) gaps.add(i + ',' + j);
    }
  }
  return gaps;
}
function dfStart(e){
  const T_ = dfTiles(), step = dfStep(DF.it);
  let z;
  if (T_.z0 == null){
    if (DF.mode !== 'floor') return toast('Draw a floor first');
    const h = hitThing(e);
    if (!h) return;
    z = Math.round(h.point.z); DF.z0 = z; DF.k = 0;
  } else z = T_.z0 + DF.k * dfStorey();
  DF.stroke = {mode: DF.mode, step, o: T_.grid.o, z, k: DF.k, cells: new Set(), edges: new Set(), erase: e.ctrlKey || e.metaKey,
               rect: e.shiftKey && DF.mode === 'floor',
               last: null, gaps: DF.mode === 'floor' ? dfGaps(DF.k, T_) : null};
  dfGhostsAway();
  DF.ghosts = new T.Group(); W.scene.add(DF.ghosts);
  dfAt(e);
  const mv = ev => dfAt(ev);
  const up = () => { removeEventListener('pointermove', mv, true); removeEventListener('pointerup', up, true); dfEnd().catch(fail); };
  addEventListener('pointermove', mv, true); addEventListener('pointerup', up, true);
}
function dfGhostsAway(){
  if (DF.ghosts){ W.scene.remove(DF.ghosts); DF.ghosts.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); DF.ghosts = null; }
}
async function dfEnd(){
  const st = DF.stroke; DF.stroke = null;
  dfGhostsAway();
  if (!st) return;
  if (st.mode === 'wall') return dfEndWalls(st);
  if (!st.cells.size) return;
  const it = dfItemFor(st.k), T_ = dfTiles(), k = st.k;
  const at = (i, j) => T_.tiles.get(i + ',' + j + ',' + k);
  if (st.erase){
    const keys = [...st.cells].map(c => at(...c.split(',').map(Number))).filter(Boolean).map(t => t.key);
    if (!keys.length) return;
    await dfInGroup('Rub out floor', async () => {
      await dfApply('Rub out floor', [], keys);
      if (DF.auto && DF.fit){ const o = dfOutline(k, null); await dfApply('Rub out floor', o.items, o.gone); }
    });
    dfLevelShow();
    return;
  }
  const lo = it.lo || [-it.size[0] / 2, -it.size[1] / 2, -it.size[2]];
  const fresh = [...st.cells].filter(c => !at(...c.split(',').map(Number)));
  if (!fresh.length) return;
  const items = fresh.map(c => {
    const [i, j] = c.split(',').map(Number), [cx, cy] = dfMid(st, i, j);
    const p = [cx - lo[0] - it.size[0] / 2, cy - lo[1] - it.size[1] / 2, st.z - lo[2] - dfWalk(it), 0, 0, 0];
    return {base: it.key, p: p.map(v => Math.round(v * 100) / 100), s: 1};
  });
  // (the edges the new squares close: a wall standing there goes, the room grew through it)
  const now = new Set([...fresh, ...[...T_.tiles.values()].filter(t => t.k === k).map(t => t.i + ',' + t.j)]), closed = new Set();
  for (const c of fresh){
    const [i, j] = c.split(',').map(Number);
    for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (now.has((i + di) + ',' + (j + dj))) closed.add(dfEdge(i, j, di, dj));
  }
  let walls = 0;
  await dfInGroup('Draw floor', async () => {
    await dfApply('Draw floor', items, []);
    if (DF.auto && DF.fit){ const o = dfOutline(k, closed); walls = o.items.length; await dfApply('Draw floor', o.items, o.gone); }
  });
  dfLevelShow();
  toast('Drew ' + items.length + ' floor tile' + (items.length === 1 ? '' : 's') + (walls ? ', ' + walls + ' wall and corner pieces round them' : ''), 'ok');
}
async function dfEndWalls(st){
  if (!st.edges.size) return;
  const F = DF.fit, ch = dfChosen(), W_ = ch.wall && F && F.pieces[ch.wall];
  if (!W_) return toast(dfNoWall(), 'warn', 9000);
  const T_ = dfTiles(), k = st.k, has = (i, j) => T_.tiles.has(i + ',' + j + ',' + k), P = dfPieces(k, T_);
  const items = [], gone = [];
  for (const ek of st.edges){
    const here = P.edges.get(ek) || [];
    if (st.erase){ for (const w of here) gone.push(w.key); continue; }
    if (here.length) continue;
    const s = dfEdgeSides(ek).find(([i, j]) => has(i, j));
    if (!s) continue;
    const top = T_.tiles.get(s[0] + ',' + s[1] + ',' + k).top, it = dfPut(ch.wall, W_, T_.grid, s[0], s[1], top, [[s[2], s[3]]]);
    if (it) items.push(it);
  }
  if (!items.length && !gone.length) return toast(st.erase ? 'No wall there' : 'Walls go on the floor\'s edges: draw floor first');
  await dfInGroup(st.erase ? 'Rub out walls' : 'Draw walls', () => dfApply(st.erase ? 'Rub out walls' : 'Draw walls', items, gone));
  dfLevelShow();
}
function dfNoWall(){
  return "This kit's walls don't stand on its floor tiles' edges in the game (its rooms are built of whole tiles, walls and corners tiles of their own): place them from the shelf, or right-click a wall › Use for walls";
}
// a click: Doorway and Stairs
async function dfClick(e){
  const T_ = dfTiles();
  if (T_.z0 == null) return toast('Draw a floor first');
  if (!DF.fit) await dfFitGet();
  const F = DF.fit;
  if (!F) return toast('Still learning what stands where: try again in a moment');
  const z = T_.z0 + DF.k * dfStorey(), r = ray(e), at = new T.Vector3();
  if (!r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -z), at)) return;
  const ch = dfChosen(), k = DF.k, has = (i, j) => T_.tiles.has(i + ',' + j + ',' + k);
  if (DF.mode === 'door'){
    const Wd = ch.door && F.pieces[ch.door], Ww = ch.wall && F.pieces[ch.wall];
    if (!Wd) return toast('No doorway of this kit was found standing on its floors\' edges in the game: place one from the shelf');
    const ek = dfNearEdge(at.x, at.y, T_.grid), here = dfPieces(k, T_).edges.get(ek) || [];
    const s = here[0] ? [here[0].owner[0], here[0].owner[1], here[0].side[0], here[0].side[1]] : dfEdgeSides(ek).find(([i, j]) => has(i, j));
    if (!s || !has(s[0], s[1])) return toast('Click an edge of the floor');
    const toWall = here.some(w => w.door);
    if (toWall && !Ww) return;
    const top = T_.tiles.get(s[0] + ',' + s[1] + ',' + k).top;
    const it = dfPut(toWall ? ch.wall : ch.door, toWall ? Ww : Wd, T_.grid, s[0], s[1], top, [[s[2], s[3]]]);
    if (!it) return;
    const label = toWall ? 'Wall again' : 'Doorway';
    await dfInGroup(label, () => dfApply(label, [it], here.map(w => w.key)));
    return dfLevelShow();
  }
  if (DF.mode === 'stair'){
    const Ws = ch.stair && F.pieces[ch.stair];
    if (!Ws) return toast('No stairs of this kit were found climbing a storey in the game\'s rooms built with this floor: place them from the shelf', 'warn', 7000);
    const [i, j] = dfCell(at.x, at.y, T_.grid);
    if (!has(i, j)) return toast('Stairs stand on a floor square');
    const it = dfStairAt(Ws, T_.grid, i, j, T_.tiles.get(i + ',' + j + ',' + k).top);
    // (the floor above opens over them)
    const b = Ws.box, gone = [];
    for (const t of T_.tiles.values()){
      if (t.k !== k + 1) continue;
      const [x, y] = dfMid(T_.grid, t.i, t.j), [lx, ly] = dfW2L(x - it.p[0], y - it.p[1], it.p[5]);
      if (lx > b[0] - 16 && lx < b[3] + 16 && ly > b[1] - 16 && ly < b[4] + 16) gone.push(t.key);
    }
    dfGhostsAway();
    await dfInGroup('Stairs', () => dfApply('Stairs', [it], gone, true));
    dfLevelShow();
    toast('Stairs up to storey ' + (k + 2) + (gone.length ? ', ' + gone.length + ' floor square' + (gone.length === 1 ? '' : 's') + ' above opened' : '') + ': ▲ (PgUp) to draw up there', 'ok');
  }
}
function dfStairAt(e, grid, i, j, top){
  const rz = DF.turn * Math.PI / 2, [cx, cy] = dfMid(grid, i, j), v = dfL2W(e.v[0], e.v[1], rz);
  return {base: dfChosen().stair, p: [cx - v[0], cy - v[1], top + e.v[2], 0, 0, rz].map(x => Math.round(x * 100) / 100), s: 1};
}
// what the brush would touch, under the mouse before pressing: the square (Floor), the edge (Wall, Doorway), the
// stairs' box (Stairs); drawn once a frame at most
let dfHoverAt = null;
function dfHover(e){
  if (dfHoverAt){ dfHoverAt = e; return; }
  dfHoverAt = e;
  requestAnimationFrame(() => {
    const ev = dfHoverAt; dfHoverAt = null;
    if (!DF.on || DF.stroke) return;
    if (DF.mode === 'stair') return dfStairGhost(ev);
    dfGhostsAway();
    const T_ = dfTiles(), step = dfStep(DF.it);
    if (!step) return;
    let z = T_.z0 == null ? null : T_.z0 + DF.k * dfStorey();
    if (z == null){ if (DF.mode !== 'floor') return; const h = hitThing(ev); if (!h) return; z = Math.round(h.point.z); }
    const r = ray(ev), at = new T.Vector3();
    if (!r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -z), at)) return;
    const g = {o: T_.grid.o, step};
    DF.ghosts = new T.Group(); W.scene.add(DF.ghosts);
    const mat = new T.MeshBasicMaterial({color: ev.ctrlKey ? 0xd05040 : 0xd8b060, transparent: true, opacity: 0.22, depthWrite: false, side: T.DoubleSide});
    let m;
    if (DF.mode === 'floor'){
      const [i, j] = dfCell(at.x, at.y, g), [x, y] = dfMid(g, i, j);
      m = new T.Mesh(new T.PlaneGeometry(step[0] - 4, step[1] - 4), mat);
      m.position.set(x, y, z + 2);
    } else {
      const ek = dfNearEdge(at.x, at.y, g), [a, b] = ek.slice(1).split(',').map(Number), vert = ek[0] === 'v';
      m = new T.Mesh(new T.BoxGeometry(vert ? 12 : step[0] - 8, vert ? step[1] - 8 : 12, 120), mat);
      m.position.set(g.o[0] + (vert ? a : a + 0.5) * step[0], g.o[1] + (vert ? b + 0.5 : b) * step[1], z + 60);
    }
    m.renderOrder = 999;
    DF.ghosts.add(m);
  });
}
// the stairs' footprint following the mouse while Stairs is on
function dfStairGhost(e){
  dfGhostsAway();
  if (!DF.on || DF.mode !== 'stair' || DF.stroke || !DF.fit) return;
  const ch = dfChosen(), Ws = ch.stair && DF.fit.pieces[ch.stair];
  if (!Ws || !Ws.box) return;
  const T_ = dfTiles();
  if (T_.z0 == null) return;
  const z = T_.z0 + DF.k * dfStorey(), r = ray(e), at = new T.Vector3();
  if (!r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -z), at)) return;
  const [i, j] = dfCell(at.x, at.y, T_.grid), it = dfStairAt(Ws, T_.grid, i, j, z), b = Ws.box;
  const m = new T.Mesh(new T.BoxGeometry(b[3] - b[0], b[4] - b[1], b[5] - b[2]),
    new T.MeshBasicMaterial({color: 0xd8b060, transparent: true, opacity: 0.3, depthWrite: false}));
  const [ox, oy] = dfL2W((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, it.p[5]);
  m.position.set(it.p[0] + ox, it.p[1] + oy, it.p[2] + (b[2] + b[5]) / 2);
  m.rotation.z = -it.p[5];
  m.renderOrder = 999;
  DF.ghosts = new T.Group(); DF.ghosts.add(m); W.scene.add(DF.ghosts);
}

// ---------- Walls and Roof (buttons) ----------
async function dfWalls(){
  if (DF.it && !DF.picked && !dfInKit(DF.it)){ DF.it = null; DF.fit = null; }
  if (!DF.it){ DF.it = await dfStartFloor(); DF.fit = null; }
  if (!DF.it || !S.openCell) return toast('Draw a floor first (the shelf\'s Build tab › Floor)');
  const F = await busy('Measuring how the game builds round this floor', () => dfFitGet());
  if (!F) return toast('Still learning what stands where: try again in a moment');
  if (!(dfChosen().wall && F.pieces[dfChosen().wall])) return toast(dfNoWall(), 'warn', 9000);
  if (dfTiles().z0 == null) return toast('Draw a floor with ' + (DF.it.name || DF.it.base) + ' first');
  const o = dfOutline(DF.k, null);
  if (!o.items.length && !o.gone.length) return toast('Every edge of this storey has its wall already');
  await dfInGroup('Walls round the floor', () => dfApply('Walls round the floor', o.items, o.gone));
  dfLevelShow();
  toast(o.items.length + ' wall and corner pieces put round the floor (one Undo)', 'ok');
}
async function dfRoof(){
  if (DF.it && !DF.picked && !dfInKit(DF.it)){ DF.it = null; DF.fit = null; }
  if (!DF.it){ DF.it = await dfStartFloor(); DF.fit = null; }
  if (!DF.it || !S.openCell) return toast('Draw a floor first (the shelf\'s Build tab › Floor)');
  const F = await busy('Measuring how the game builds round this floor', () => dfFitGet());
  if (!F) return toast('Still learning what stands where: try again in a moment');
  const ch = dfChosen(), R = ch.roof && F.pieces[ch.roof], RC = ch.roofcorner && F.pieces[ch.roofcorner], C = ch.ceiling && F.pieces[ch.ceiling];
  if (!R && !C) return toast('No roof of this kit was found over its floors in the game: place one from the shelf (Ceilings and roofs)', 'warn', 7000);
  const T_ = dfTiles();
  if (T_.z0 == null) return toast('Draw a floor first');
  const top = Math.max(...[...T_.tiles.values()].map(t => t.k)), gaps = dfGaps(top, T_);
  const has = (i, j) => T_.tiles.has(i + ',' + j + ',' + top) || gaps.has(i + ',' + j);
  const items = [], near = (b, p) => [...W.byKey.values()].some(g => { const t = g.userData.thing; return t.bkey === b && t.state !== 'removed' && Math.hypot(t.p[0] - p[0], t.p[1] - p[1]) < 8 && Math.abs(t.p[2] - p[2]) < 8; });
  const add = it => { if (it && !near(it.base, it.p) && !items.some(x => x.base === it.base && Math.hypot(x.p[0] - it.p[0], x.p[1] - it.p[1]) < 8)) items.push(it); };
  for (const t of dfSquares(top, T_, gaps)){
    const open = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([di, dj]) => !has(t.i + di, t.j + dj));
    if (!open.length){ if (C) add(dfPut(ch.ceiling, C, T_.grid, t.i, t.j, t.top, [])); continue; }
    const corners = [];
    if (RC) for (const ax of [1, -1]) for (const ay of [1, -1])
      if (open.some(([a, b]) => a === ax && !b) && open.some(([a, b]) => !a && b === ay)) corners.push([ax, ay]);
    for (const [ax, ay] of corners) add(dfPut(ch.roofcorner, RC, T_.grid, t.i, t.j, t.top, [[ax, 0], [0, ay]]));
    if (R) for (const [di, dj] of open){
      if (corners.some(([ax, ay]) => ax === di || ay === dj) && RC && Math.min(RC.size[0], RC.size[1]) >= 0.75 * T_.grid.step[0]) continue;
      add(dfPut(ch.roof, R, T_.grid, t.i, t.j, t.top, [[di, dj]]));
    }
  }
  if (!items.length) return toast('The top storey has its roof already');
  await dfInGroup('Roof', () => dfApply('Roof', items, []));
  dfLevelShow();
  toast(items.length + ' roof pieces over storey ' + (top + 1) + ' (one Undo)', 'ok');
}

// the shelf on its Build tab with the Floor brush on
async function dfOpen(){
  if (!S.openCell) return toast('Open an interior first');
  if (typeof OUT !== 'undefined' && OUT.world) return toast('The building brushes build rooms: open an interior');
  if (!SHF.open) shelfToggle(true);
  if (SHF.mode !== 'build'){ SHF.mode = 'build'; shfKeep(); shfDraw(); }
  for (let i = 0; i < 60 && !(SHF.build && SHF.build.groups); i++){ await new Promise(r => setTimeout(r, 250)); shfDraw(); }
  if (!(SHF.build && SHF.build.groups)) return toast("Still sorting the kit's pieces: try again in a moment");
  if (!DF.on) dfToggle(true, 'floor');
}
// ---------- the bar in the shelf's Build tab ----------
function dfBar(el){
  let bar = el.querySelector('.df-bar');
  const body = el.querySelector('.shf-body');
  if (!bar){ bar = document.createElement('div'); bar.className = 'df-bar'; el.insertBefore(bar, body); }
  if (SHF.mode !== 'build' || !SHF.build || !SHF.build.groups){ bar.hidden = true; return; }
  bar.hidden = false;
  const btn = (cls, data, ic, label, title, on) => `<button class="${cls}${on ? ' on' : ''}"${data} title="${esc(title)}">${icon(ic)}${label}</button>`;
  bar.innerHTML = DF_MODES.map(([m, l, ic, t]) => btn('df-m', ` data-m="${m}"`, ic, l, t, DF.on && DF.mode === m)).join('') +
    '<span class="df-sep"></span>' +
    `<button class="df-dn" title="The storey below (PgDn while drawing)">▼</button><span class="df-lvl" title="The storey you draw on; those above it are hidden while drawing">Storey ${DF.k + 1}</span>` +
    `<button class="df-up" title="The storey above (PgUp while drawing): its floor is the one the game's houses have upstairs">▲</button>` +
    '<span class="df-sep"></span>' +
    `<label class="df-auto" title="Walls and corners follow the floor's outline as you paint or rub it out (walls you draw inside a room stay)"><input type="checkbox"${DF.auto ? ' checked' : ''}> Auto walls</label>` +
    btn('df-walls', '', 'cube', 'Walls', 'Every missing wall and corner round this storey\'s floor, turned as the game stands them (one Undo). Right-click a piece in the shelf to use your own', false) +
    btn('df-roof', '', 'layers', 'Roof', 'The kit\'s roof over the top storey: roof edges along its outline, corners, a ceiling over the middle (one Undo)', false);
  bar.querySelectorAll('.df-m').forEach(b => b.onclick = () => DF.on && DF.mode === b.dataset.m ? dfToggle(false) : dfToggle(true, b.dataset.m));
  bar.querySelector('.df-up').onclick = () => dfLevel(1);
  bar.querySelector('.df-dn').onclick = () => dfLevel(-1);
  bar.querySelector('.df-auto input').onchange = e => { DF.auto = e.target.checked; localStorage.setItem('skyforge-df-auto', DF.auto ? '1' : '0'); };
  bar.querySelector('.df-walls').onclick = () => dfWalls().catch(fail);
  bar.querySelector('.df-roof').onclick = () => dfRoof().catch(fail);
}

(() => {
  addEventListener('pointerdown', e => {
    if (!DF.on || e.button !== 0 || e.altKey || !W.ren || e.target !== W.ren.domElement) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    if (DF.mode === 'door' || DF.mode === 'stair') dfClick(e).catch(fail);
    else dfStart(e);
  }, true);
  addEventListener('pointermove', e => { if (DF.on && !DF.stroke && W.ren && e.target === W.ren.domElement) dfHover(e); }, true);
  addEventListener('keydown', e => {
    if (!DF.on || typing(e)) return;
    if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); dfToggle(false); }
    else if (e.key === 'PageUp' || e.key === 'PageDown'){ e.preventDefault(); e.stopPropagation(); dfLevel(e.key === 'PageUp' ? 1 : -1); }
    else if (DF.mode === 'stair' && (e.key === 'r' || e.key === 'R') && !e.ctrlKey && !e.altKey){
      e.preventDefault(); e.stopPropagation(); DF.turn = (DF.turn + 1) % 4; toast('Stairs turned ' + DF.turn * 90 + '°', 'ok', 1000);
    }
  }, true);
  // (storeys above the one drawn on: hidden while drawing)
  const _vis = thingVisible;
  thingVisible = function(t){ return _vis(t) && !(DF.above && DF.above.has(t.key)); };
  // (the shelf: the bar over the Build tab; clicking a floor tile while painting floor picks it instead of taking it in hand)
  if (typeof shfDraw === 'function'){
    const _draw = shfDraw;
    shfDraw = function(){
      _draw();
      const el = SHF.el;
      if (!el) return;
      dfBar(el);
      const cur = DF.k ? dfUpItem() : DF.it;
      if (DF.on && cur) for (const t of el.querySelectorAll('.shf-t')) if (t.dataset.k === cur.key) t.classList.add('on');
    };
    const _place = shfPlace;
    shfPlace = function(it){
      if (DF.on && DF.mode === 'floor' && dfStep(it)){
        if (DF.k) DF.itUp = it; else { DF.it = it; DF.picked = true; DF.fit = null; dfFitGet().catch(fail); }
        dfHint(); shfDraw(); return;
      }
      return _place(it);
    };
    const _entries = shfEntries;
    shfEntries = function(it){
      const E = _entries(it);
      if (dfStep(it) && it.type === 'STAT') E.splice(1, 0, {label: 'Draw floor with it', icon: 'brush', run: () => { DF.it = it; DF.picked = true; DF.k = 0; DF.fit = null; dfToggle(true, 'floor'); }});
      if (SHF.mode === 'build' && ['STAT', 'MSTT'].includes(it.type)){
        const use = (slot, word) => ({label: 'Use for ' + word, icon: 'cube', checked: DF[slot] === it.key, run: () => {
          if (DF[slot] !== it.key && DF.fit && !DF.fit.pieces[it.key]) return toast('The game never stands ' + (it.name || it.base) + ' beside this floor\'s tiles, so Skyforge can\'t tell how it goes: place it from the shelf');
          DF[slot] = DF[slot] === it.key ? null : it.key;
          toast(DF[slot] ? word[0].toUpperCase() + word.slice(1) + ': ' + (it.name || it.base) : word[0].toUpperCase() + word.slice(1) + ': the kit\'s commonest');
        }});
        E.splice(2, 0, use('wall', 'walls'), use('corner', 'corners'), use('door', 'doorways'), use('stair', 'stairs'));
      }
      return E;
    };
  }
  const st = document.createElement('style');
  st.textContent = '#shelf .df-bar{display:flex;align-items:center;gap:3px;padding:0 8px 6px;flex:none;height:26px;min-width:0;overflow-x:auto;white-space:nowrap;scrollbar-width:thin}' +
    '#shelf .df-bar[hidden]{display:none}' +
    '#shelf .df-bar button{flex:none;display:inline-flex;gap:4px;align-items:center;background:none;border:1px solid transparent;color:var(--muted);font:inherit;font-size:12px;padding:2px 7px;border-radius:5px;cursor:pointer}' +
    '#shelf .df-bar button:hover{color:var(--text);background:var(--panel2)}' +
    '#shelf .df-bar button.on{border-color:var(--accent);color:var(--accent2)}' +
    '#shelf .df-bar .df-sep{flex:none;width:1px;height:16px;background:var(--line2);margin:0 4px}' +
    '#shelf .df-bar .df-lvl{flex:none;font-size:12px;color:var(--text);min-width:58px;text-align:center}' +
    '#shelf .df-bar .df-auto{flex:none;display:inline-flex;gap:4px;align-items:center;font-size:12px;color:var(--muted);margin-right:4px;cursor:pointer}';
  document.head.appendChild(st);
  // (reached three ways: Tools › Building brushes, Alt+B, right-click › Tools; the shelf opens on Build, Floor on)
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.altKey && !e.ctrlKey && !e.shiftKey && !e.metaKey && (e.key || '').toLowerCase() === 'b'){ e.preventDefault(); e.stopPropagation(); dfOpen(); }
  }, true);
  const tools = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (tools) tools.push({label: 'Building brushes', key: 'Alt+B', run: dfOpen});
  const _ve = viewEntries;
  viewEntries = (key, point) => {
    const E = _ve(key, point);
    if (S.openCell && !(typeof OUT !== 'undefined' && OUT.world)) E.push({label: 'Building brushes', icon: 'brush', group: 'Tools', key: 'Alt+B', run: dfOpen});
    return E;
  };
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['Alt+B', "Building brushes: floor, walls, doorways, stairs and roof, in the shelf's Build tab"],
    ['PgUp / PgDn', 'While a building brush is on: the storey above or below']);
  // (another place: back to the ground floor; a place closed stops the brush)
  let place = null;
  setInterval(() => {
    if (DF.on && !S.openCell) dfToggle(false);
    if (S.openCell !== place){ place = S.openCell; DF.k = 0; DF.z0 = null; if (DF.above){ DF.above = null; restyle(); } }
  }, 1000);
})();

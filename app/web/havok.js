// Run Havok Sim (as the Creation Kit names it: World › Run Havok Sim, Alt+H; the owner, 2 Dec 2026: physics is an
// expected part of placing things in Skyrim, and placed things must not "spring" when the cell loads in the game).
// What moves and what it collides with are the game's own: each mesh's Havok collision (app/havok.py, /api/collision):
// a body is loose when its mesh says so (motion type and collision layer), and it rests on the other things' game
// collision shapes and the ground, not on the drawn triangles. Rapier (web/vendor/rapier.es.js) does the sum, in game
// units with Skyrim's gravity. Nothing is saved while it runs: Keep where they lie writes every moved thing as one
// Undo; Put back leaves the plugin as it was. A reference marked "Don't Havok Settle" stays where it was put.
// After Morrowind Workshop's physics.js (gentle start, at-rest damping, fallen-through guard).
const HV = {on: false, R: null, world: null, bodies: new Map(), loading: false, paused: false, col: new Map(), drag: null, bar: null, raf: 0};
const HV_G = 686;              // Skyrim's gravity, 9.8 m/s², in game units (Havok: 69.99 units to the metre)
const HV_REACH = 1500;         // loose things round where you look (or the selection's)
const HV_SOLID = 600;          // the solid world a little further out
const HV_MAX = 400;            // at most this many loose things at once (the nearest)
const HV_CALM_S = 2.0;
// what the game's physics moves: items only. A Static (or furniture, flora, a container…) with a clutter mesh stays put
// in the game, as Bethesda's own "static" copies of clutter do (GlazedCandlesStatic moved 16 units when it was let move)
const HV_ITEMS = new Set(['MISC', 'WEAP', 'ARMO', 'ALCH', 'INGR', 'BOOK', 'KEYM', 'SLGM', 'AMMO', 'SCRL']);

function hvCollision(model){
  if (!model) return Promise.resolve(null);
  if (!HV.col.has(model)) HV.col.set(model, get('/api/collision?path=' + encodeURIComponent(model)).catch(() => null));
  return HV.col.get(model);
}
async function hvAll(models){
  const out = new Map(), list = [...new Set(models)];
  let i = 0;
  const one = async () => { while (i < list.length){ const m = list[i++]; out.set(m, await hvCollision(m)); } };
  await Promise.all(Array.from({length: Math.min(6, list.length)}, one));
  return out;
}

const hvQ = R => { const m = new T.Matrix4().set(R[0][0], R[0][1], R[0][2], 0, R[1][0], R[1][1], R[1][2], 0, R[2][0], R[2][1], R[2][2], 0, 0, 0, 0, 1); return new T.Quaternion().setFromRotationMatrix(m); };
const hvV = a => new T.Vector3(a[0], a[1], a[2]);
// a shape as Rapier colliders: in the body's frame (scale s baked in), or, for the fixed world, in the world (M)
function hvColliders(sh, s, M){
  const R = HV.R, out = [], q = hvQ(sh.R), t = hvV(sh.t);
  const place = (cd, at, rot) => {
    if (!cd) return;
    if (M){
      const pos = at.clone().multiplyScalar(1).applyMatrix4(M), mq = new T.Quaternion(), mp = new T.Vector3(), ms = new T.Vector3();
      M.decompose(mp, mq, ms);
      const wq = mq.clone().multiply(rot);
      cd.setTranslation(pos.x, pos.y, pos.z).setRotation({x: wq.x, y: wq.y, z: wq.z, w: wq.w});
    } else {
      cd.setTranslation(at.x * s, at.y * s, at.z * s).setRotation({x: rot.x, y: rot.y, z: rot.z, w: rot.w});
    }
    out.push(cd);
  };
  const k = M ? new T.Vector3().setFromMatrixScale(M).x : s;
  const rad = (sh.radius || 0) * k;
  if (sh.box){
    const h = sh.box.map(v => v * k + rad);
    place(R.ColliderDesc.cuboid(Math.max(0.05, h[0]), Math.max(0.05, h[1]), Math.max(0.05, h[2])), t, q);
  } else if (sh.sphere){
    place(R.ColliderDesc.ball(Math.max(0.05, sh.sphere * k)), t, q);
  } else if (sh.capsule){
    // (Rapier's capsule runs along its own Y: turned from Y onto the line between the two ends, placed at its middle)
    const a = hvV(sh.capsule[0]).applyQuaternion(q).add(t), b = hvV(sh.capsule[1]).applyQuaternion(q).add(t);
    const mid = a.clone().add(b).multiplyScalar(0.5), dir = b.clone().sub(a), len = dir.length();
    const rot = len > 1e-6 ? new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), dir.normalize()) : new T.Quaternion();
    place(R.ColliderDesc.capsule(Math.max(0.01, len * k / 2), Math.max(0.05, sh.capsule[2] * k)), mid, rot);
  } else if (sh.hull){
    // (the points placed in the shape's frame, so the collider sits at the origin of the body or the world)
    const pts = new Float32Array(sh.hull.length * 3), v = new T.Vector3();
    sh.hull.forEach((p, i) => { v.set(p[0], p[1], p[2]).applyQuaternion(q).add(t); if (M) v.applyMatrix4(M); else v.multiplyScalar(s); pts.set([v.x, v.y, v.z], i * 3); });
    let cd = rad > 0.01 && R.ColliderDesc.roundConvexHull ? R.ColliderDesc.roundConvexHull(pts, rad) : R.ColliderDesc.convexHull(pts);
    if (!cd) cd = R.ColliderDesc.convexHull(pts);
    if (cd) out.push(cd);
  } else if (sh.mesh && sh.mesh.t.length >= 3){
    const src = sh.mesh.v, pts = new Float32Array(src.length), v = new T.Vector3();
    for (let i = 0; i < src.length; i += 3){ v.set(src[i], src[i + 1], src[i + 2]).applyQuaternion(q).add(t); if (M) v.applyMatrix4(M); else v.multiplyScalar(s); pts[i] = v.x; pts[i + 1] = v.y; pts[i + 2] = v.z; }
    try { out.push(R.ColliderDesc.trimesh(pts, new Uint32Array(sh.mesh.t))); } catch (e) {}
  }
  return out;
}

// the spot the sim is centred on: the selection's middle, else where the middle of the view looks
function hvCentre(){
  if (W.sel.length) return W.sel.reduce((a, g) => a.add(g.position), new T.Vector3()).multiplyScalar(1 / W.sel.length);
  const r = new T.Raycaster(W.cam.position, dir()), hit = r.intersectObjects(visibleGroups().concat(W.lands ? [...W.lands] : []), true)[0];
  return hit && hit.distance < 3000 ? hit.point.clone() : W.cam.position.clone().addScaledVector(dir(), 400);
}

async function hvStart(){
  if (HV.on || HV.loading) return;
  if (!S.openCell) return toast('Open a place first: Run Havok Sim works on what the Render Window shows');
  HV.loading = true;
  try {
    await busy('Starting the Havok sim', async () => {
      if (!HV.R){
        const m = await import('/web/vendor/rapier.es.js');
        HV.R = m.default && m.default.World ? m.default : m;
        await (m.init || (m.default && m.default.init))();
      }
      const C = hvCentre(), near = (g, r) => Math.hypot(g.position.x - C.x, g.position.y - C.y) <= r && Math.abs(g.position.z - C.z) <= Math.max(r, 600);
      const things = [...W.byKey.values()].filter(g => g.visible && g.userData.thing && g.userData.thing.model && !g.userData.thing.marker && !g.userData.thing.actor);
      const picked = new Set(W.sel);
      const cand = things.filter(g => near(g, HV_REACH + HV_SOLID) || picked.has(g));
      const cols = await hvAll(cand.map(g => g.userData.thing.model));
      hvBuild(C, cand, cols, picked, near);
    });
  } catch (e) { fail(e); hvClear(); }
  HV.loading = false;
  if (!HV.world) return;
  HV.on = true; HV.paused = false; HV.t0 = performance.now();
  hvBar(); hvLoop();
  $('t-havok') && $('t-havok').classList.add('on');
  toast(HV.bodies.size ? `Havok sim: ${HV.bodies.size} loose ${HV.bodies.size === 1 ? 'thing falls' : 'things fall'} and ${HV.bodies.size === 1 ? 'settles' : 'settle'} on the game's collision. Drag one to push the others.`
    : 'Havok sim: nothing loose here (the game\'s meshes say what moves). Select something loose, or look at it, and run again.');
}

function hvBuild(C, cand, cols, picked, near){
  const R = HV.R;
  hvClear();
  HV.world = new R.World({x: 0, y: 0, z: -HV_G});
  HV.world.timestep = 1 / 60;
  const fixed = HV.world.createRigidBody(R.RigidBodyDesc.fixed());
  HV.src = new Map();            // (a fixed collider -> the thing it came from: for What's this? and checking)
  // which take part: loose by the game's data; with loose things selected, those alone
  const looseOf = g => { const c = cols.get(g.userData.thing.model); return c && !c.hung && HV_ITEMS.has(g.userData.thing.type) && (c.bodies || []).find(b => b.dynamic); };
  const anyPicked = [...picked].some(g => looseOf(g));
  let loose = cand.filter(g => looseOf(g) && !g.userData.thing.nosettle && (anyPicked ? picked.has(g) : near(g, HV_REACH)));
  loose.sort((a, b) => a.position.distanceTo(C) - b.position.distanceTo(C));
  loose = loose.slice(0, HV_MAX);
  const looseSet = new Set(loose);
  // the solid world: every other thing's solid game collision where it stands, and the ground
  let solids = 0;
  for (const g of cand){
    if (looseSet.has(g)) continue;
    const c = cols.get(g.userData.thing.model); if (!c) continue;
    g.updateMatrixWorld(true);
    for (const b of c.bodies || []){
      if (!b.solid) continue;
      for (const sh of b.shapes) for (const cd of hvColliders(sh, 1, g.matrixWorld)){
        try { const col = HV.world.createCollider(cd.setFriction(b.friction || 0.5), fixed); HV.src.set(col.handle, g.userData.thing); solids++; } catch (e) {}
      }
    }
  }
  const v = new T.Vector3();
  for (const land of W.lands || []){
    land.updateMatrixWorld(true);
    land.traverse(mesh => {
      if (!mesh.isMesh || !mesh.geometry || !mesh.geometry.attributes.position) return;
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      const gb = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
      if (gb.distanceToPoint(new T.Vector3(C.x, C.y, gb.min.z)) > HV_REACH + HV_SOLID + 4096) return;
      const p = mesh.geometry.attributes.position, pos = new Float32Array(p.count * 3);
      for (let i = 0; i < p.count; i++){ v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld); pos.set([v.x, v.y, v.z], i * 3); }
      const ix = mesh.geometry.index;
      try { HV.world.createCollider(R.ColliderDesc.trimesh(pos, new Uint32Array(ix ? ix.array : [...Array(p.count).keys()])).setFriction(0.8), fixed); solids++; } catch (e) {}
    });
  }
  HV.world.step();
  // the loose ones: a body each, shaped by the game's own collision, its mass, friction and bounce
  for (const g of loose){
    const t = g.userData.thing, c = cols.get(t.model), b = looseOf(g), s = t.s || 1;
    const desc = R.RigidBodyDesc.dynamic().setLinearDamping(0.4).setAngularDamping(0.6).setCcdEnabled(true)
      .setTranslation(g.position.x, g.position.y, g.position.z)
      .setRotation({x: g.quaternion.x, y: g.quaternion.y, z: g.quaternion.z, w: g.quaternion.w});
    const body = HV.world.createRigidBody(desc);
    const shapes = b.shapes.flatMap(sh => hvColliders(sh, s, null));
    if (!shapes.length){ HV.world.removeRigidBody(body); continue; }
    const each = Math.max(0.1, b.mass || 1) / shapes.length;
    for (const cd of shapes){
      cd.setFriction(Math.max(0.5, b.friction || 0.5)).setRestitution(0);
      if (cd.setMass) cd.setMass(each); else cd.setDensity(0.6);
      HV.world.createCollider(cd, body);
    }
    // (how far it may fall before it counts as fallen through: the floor far under it, and 300 more)
    const deep = HV.world.castRay(new R.Ray({x: g.position.x, y: g.position.y, z: g.position.z + 2}, {x: 0, y: 0, z: -1}), 8000, true);
    const drop = deep ? (deep.timeOfImpact ?? deep.toi ?? 0) : 0;
    HV.bodies.set(t.key, {body, g, start: {p: g.position.clone(), q: g.quaternion.clone()}, low: g.position.z - drop - 300});
  }
  HV.solids = solids;
}

function hvClear(){
  if (HV.world){ try { HV.world.free(); } catch (e) {} }
  HV.world = null; HV.bodies.clear(); HV.drag = null; HV.acc = 0;
  cancelAnimationFrame(HV.raf);
}

function hvLoop(){
  let last = performance.now();
  const tick = now => {
    if (!HV.on) return;
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (!HV.paused) hvStep(dt);
    HV.raf = requestAnimationFrame(tick);
  };
  HV.raf = requestAnimationFrame(tick);
}
function hvStep(dt){
  const D = HV.drag;
  if (D) for (const b of D){ b.body.setNextKinematicTranslation({x: b.g.position.x, y: b.g.position.y, z: b.g.position.z}); b.body.setNextKinematicRotation({x: b.g.quaternion.x, y: b.g.quaternion.y, z: b.g.quaternion.z, w: b.g.quaternion.w}); }
  HV.acc = Math.min((HV.acc || 0) + dt, 2 / 60);
  let n = 0; const t0 = performance.now();
  while (HV.acc >= 1 / 60 && n < 2){ HV.world.step(); hvCalm(); HV.acc -= 1 / 60; n++; if (performance.now() - t0 > 12){ HV.acc = 0; break; } }
  if (!n) return;
  let awake = 0;
  for (const b of HV.bodies.values()){
    if (D && D.includes(b)) continue;
    if (b.body.isSleeping()) continue;
    awake++;
    const t = b.body.translation(), q = b.body.rotation();
    if (t.z < b.low){             // (fallen through what should hold it: back where it started, and held)
      b.body.setBodyType(HV.R.RigidBodyType.Fixed, false);
      b.body.setTranslation(b.start.p, false); b.body.setRotation(b.start.q, false);
      b.g.position.copy(b.start.p); b.g.quaternion.copy(b.start.q);
    } else { b.g.position.set(t.x, t.y, t.z); b.g.quaternion.set(q.x, q.y, q.z, q.w); }
    b.g.updateMatrixWorld(true);
  }
  HV.awake = awake;
  if (W.sel.length) refreshSel();
  hvCount();
}
// no springing: what overlaps as laid is pushed apart all at once by any engine. For the first two seconds every body is
// held to a crawl, so leftovers ease apart; after that nothing may shoot upwards faster than a hop. Slow for most of a
// second, a body is held still by heavy damping until a drag lets things go again (the game's own units made the
// engine's sleep too late: a leaning row of books crept for ever). From Workshop's physics, measured there.
function hvCalm(){
  const early = (performance.now() - (HV.t0 || 0)) / 1000 < HV_CALM_S;
  for (const b of HV.bodies.values()){
    const body = b.body;
    if (body.isSleeping() || (HV.drag && HV.drag.includes(b))) continue;
    const v = body.linvel(), w = body.angvel();
    b.moving = !b.calm && Math.hypot(v.x, v.y, v.z) > 2;
    let vx = v.x, vy = v.y, vz = v.z;
    if (early){
      const sp = Math.hypot(vx, vy, Math.max(0, vz)), cap = 30;
      if (sp > cap){ const k = cap / sp; vx *= k; vy *= k; if (vz > 0) vz *= k; }
      const ws = Math.hypot(w.x, w.y, w.z);
      if (ws > 1.5){ const k = 1.5 / ws; body.setAngvel({x: w.x * k, y: w.y * k, z: w.z * k}, false); }
    } else if (vz > 120) vz = 120;
    if (vx !== v.x || vy !== v.y || vz !== v.z) body.setLinvel({x: vx, y: vy, z: vz}, false);
    // (held only once really at rest, past the gentle start: a bowl landed tipped on its rim tips over slowly at first,
    // and was frozen tipped at 34° when this held anything slow for under a second)
    if (!b.calm && !early && Math.hypot(vx, vy, vz) < 2 && Math.hypot(w.x, w.y, w.z) < 0.04){
      b.still = (b.still || 0) + 1;
      if (b.still > 60){ body.setLinearDamping(40); body.setAngularDamping(40); b.calm = true; }
    } else if (!b.calm) b.still = 0;
  }
}
function hvLoosen(){
  for (const b of HV.bodies.values()){ if (b.calm){ b.body.setLinearDamping(0.4); b.body.setAngularDamping(0.6); b.calm = false; b.still = 0; } b.body.wakeUp(); }
}

// what moved, as the game keeps it
function hvMoves(){
  const out = [];
  for (const [key, b] of HV.bodies){
    if (b.g.position.distanceTo(b.start.p) < 0.3 && b.g.quaternion.angleTo(b.start.q) < 0.009) continue;
    out.push({key, p: gameP(b.g)});
  }
  return out;
}
async function hvStop(keep){
  if (!HV.on) return;
  const moves = keep ? hvMoves() : [];
  if (!keep) for (const b of HV.bodies.values()){ b.g.position.copy(b.start.p); b.g.quaternion.copy(b.start.q); b.g.updateMatrixWorld(true); }
  HV.on = false;
  hvClear();
  if (HV.bar){ HV.bar.remove(); HV.bar = null; }
  $('t-havok') && $('t-havok').classList.remove('on');
  if (moves.length){
    await send('/api/edit', {label: 'Havok sim: ' + moves.length + (moves.length === 1 ? ' thing settled' : ' things settled'), changes: moves,
      merge_into: HV.mergeInto || undefined});      // (Dress it's check: part of its own Undo)
    await refresh(moves.map(m => m.key));
    toast('Kept where ' + moves.length + (moves.length === 1 ? ' thing lies' : ' things lie') + ' (one Undo)', 'ok');
  } else {
    if (W.sel.length) refreshSel();
    toast(keep ? 'Havok sim off: nothing moved' : 'Put back where they were');
  }
}
function hvToggle(){ return HV.on ? hvStop(true) : hvStart(); }

function hvBar(){
  if (HV.bar) HV.bar.remove();
  const el = document.createElement('div'); el.id = 'hvbar';
  el.innerHTML = `${icon('havok')}<span class="hv-t">Havok sim</span><span class="hv-n"></span>` +
    `<button data-hv="pause" title="Hold everything where it is (Space)">Pause</button>` +
    `<button data-hv="keep" class="hv-keep" title="Keep where they lie: every moved thing saved as one Undo (Alt+H)">Keep where they lie</button>` +
    `<button data-hv="back" title="Put everything back where it was; nothing is changed (Esc)">Put back</button>`;
  el.onclick = e => {
    const b = e.target.closest('[data-hv]'); if (!b) return;
    if (b.dataset.hv === 'keep') hvStop(true);
    else if (b.dataset.hv === 'back') hvStop(false);
    else { HV.paused = !HV.paused; if (!HV.paused) hvLoosen(); b.textContent = HV.paused ? 'Run' : 'Pause'; }
  };
  $('view').appendChild(el);
  HV.bar = el; hvCount();
}
function hvCount(){
  const n = HV.bar && HV.bar.querySelector('.hv-n'); if (!n) return;
  let m = 0; for (const b of HV.bodies.values()) if (b.moving && !b.body.isSleeping()) m++;
  n.textContent = `${HV.bodies.size} loose · ${m ? m + ' moving' : 'all at rest'}`;
}

(() => {
  const css = document.createElement('style');
  css.textContent = `#hvbar{position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:4;display:flex;align-items:center;gap:8px;
    padding:6px 8px 6px 10px;background:var(--panel2);border:1px solid var(--line2);border-radius:8px;box-shadow:var(--shadow);font-size:12.5px;white-space:nowrap}
  #hvbar .ico{width:15px;height:15px;color:var(--gold)}
  #hvbar .hv-t{color:var(--gold);font-weight:600}
  #hvbar .hv-n{color:var(--muted);min-width:118px;font-variant-numeric:tabular-nums}
  #hvbar button{height:26px;padding:0 10px}
  #hvbar .hv-keep{border-color:var(--gold)}`;
  document.head.appendChild(css);
  // the toolbar: beside Land after a move
  const land = $('t-land');
  if (land) land.insertAdjacentHTML('afterend', `<button class="tb" id="t-havok" title="Run Havok Sim (Alt+H): loose things fall and settle on the game's own collision; Keep where they lie or Put back">${icon('havok')}<i class="dot"></i></button>`);
  if ($('t-havok')) $('t-havok').onclick = hvToggle;
  // keys: Alt+H as the CK; while running Space pauses, Esc puts back
  addEventListener('keydown', e => {
    if (e.altKey && !e.ctrlKey && (e.key === 'h' || e.key === 'H')){ if (typing(e) || document.querySelector('.dlg-back')) return; e.preventDefault(); e.stopPropagation(); hvToggle(); return; }
    if (!HV.on || typing(e)) return;
    if (e.key === 'Escape'){ e.preventDefault(); e.stopImmediatePropagation(); hvStop(false); }
    else if (e.key === ' ' && HV.bar){ e.preventDefault(); HV.bar.querySelector('[data-hv="pause"]').click(); }
  }, true);
  // World menu, right-click
  const world = MENUS.find(m => m[0] === 'World');
  if (world) world[1].push({label: 'Run Havok Sim', key: 'Alt+H', checked: () => HV.on, run: hvToggle});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries.apply(this, arguments);
    E.push({label: HV.on ? 'Havok sim: keep where they lie' : 'Run Havok Sim', icon: 'havok', group: 'Transform', key: 'Alt+H', run: hvToggle,
      hint: 'Loose things fall and settle on the game\'s own collision, so they don\'t spring when the cell loads in the game'});
    if (HV.on) E.push({label: 'Havok sim: put back', icon: 'undo', group: 'Transform', key: 'Esc', run: () => hvStop(false)});
    return E;
  };
  // while it runs: a loose thing being dragged pushes the others (a body moved by the handles); nothing is saved by the
  // drag itself, Keep saves it with the rest. Anything else that redraws the cell (Undo, an edit) ends it first, put back.
  const hook = () => W.gizmo && W.gizmo.addEventListener('dragging-changed', e => {
    if (!HV.on) return;
    if (e.value){
      const bs = W.sel.map(g => HV.bodies.get(g.userData.thing.key)).filter(Boolean);
      if (!bs.length) return;
      hvLoosen();
      for (const b of bs) b.body.setBodyType(HV.R.RigidBodyType.KinematicPositionBased, true);
      HV.drag = bs;
    } else if (HV.drag){
      for (const b of HV.drag){ b.body.setBodyType(HV.R.RigidBodyType.Dynamic, true); b.body.setLinvel({x: 0, y: 0, z: 0}, true); b.body.setAngvel({x: 0, y: 0, z: 0}, true); }
      HV.drag = null; hvLoosen();
    }
  });
  if (W.gizmo) hook(); else addEventListener('load', hook);
  const _commit = commitSelected;
  commitSelected = function(label){
    if (HV.on && W.sel.some(g => HV.bodies.has(g.userData.thing.key))) return;   // (saved by Keep, with the rest)
    return _commit.apply(this, arguments);
  };
  const _refresh = refresh;
  refresh = async function(){
    if (HV.on){ HV.on = false; for (const b of HV.bodies.values()){ b.g.position.copy(b.start.p); b.g.quaternion.copy(b.start.q); } hvClear(); if (HV.bar){ HV.bar.remove(); HV.bar = null; } $('t-havok') && $('t-havok').classList.remove('on'); }
    return _refresh.apply(this, arguments);
  };
})();

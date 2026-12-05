// Ragdolls in Run Havok Sim (CK parity, 4 Dec 2026: the Creation Kit lets a Starts Dead character fall as a ragdoll in
// its Havok sim and keeps the pose). A placed character marked Starts dead (thing.dead) that's selected, or near the
// sim's centre when nothing loose is selected, falls from standing: one body a bone of its race's skeleton's ragdoll
// (GET /api/ragdoll: the skeleton's own capsules and masses), ball joints where the game has ragdoll constraints, hinges
// with the game's limits where it has limited hinges. Bodies start unturned (each collider turned into place), so a
// joint's axis is the same vector in both bodies' frames; the character's parts don't collide with each other, only
// with the world. While it falls, capsules stand in for its meshes. "Keep where they lie" sends each bone's place
// (POST /api/ragdoll: saved as its XRGD, the character moved to where its middle lies), drawn bent to it after.
const RG = {defs: new Map(), dolls: [], shown: null};
const RG_GROUP = (0x0002 << 16) | 0xFFFD;      // (member of group 2, meets everything but group 2: no self-collision)

function rgCandidates(C, picked){
  const dead = [...W.byKey.values()].filter(g => g.visible && g.userData.thing && g.userData.thing.dead);
  const chosen = dead.filter(g => picked.has(g));
  if (chosen.length) return chosen;
  if ([...picked].length) return [];
  return dead.filter(g => Math.hypot(g.position.x - C.x, g.position.y - C.y) <= HV_REACH && Math.abs(g.position.z - C.z) <= 600).slice(0, 4);
}
async function rgFetch(list){
  for (const g of list){
    const k = g.userData.thing.key;
    if (RG.defs.has(k)) continue;
    try { RG.defs.set(k, await get('/api/ragdoll?key=' + encodeURIComponent(k))); } catch (e) { RG.defs.set(k, null); }
  }
}
function rgBuild(list){
  const R = HV.R;
  RG.dolls = [];
  for (const g of list){
    const d = RG.defs.get(g.userData.thing.key);
    if (!d || !d.bodies.length) continue;
    g.updateMatrixWorld(true);
    const s = g.scale.x, parts = [];
    for (const b of d.bodies){
      const m = new T.Matrix4().set(b.R[0][0], b.R[0][1], b.R[0][2], b.t[0], b.R[1][0], b.R[1][1], b.R[1][2], b.t[1],
                                    b.R[2][0], b.R[2][1], b.R[2][2], b.t[2], 0, 0, 0, 1);
      const w = g.matrixWorld.clone().multiply(m);              // (the bone at rest where the character stands)
      const p = new T.Vector3(), q = new T.Quaternion(), sc = new T.Vector3();
      w.decompose(p, q, sc);
      const body = HV.world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(p.x, p.y, p.z)
        .setLinearDamping(0.3).setAngularDamping(1.2).setCcdEnabled(true));
      const turn = new T.Matrix4().makeRotationFromQuaternion(q).scale(new T.Vector3(s, s, s));
      const cds = b.shapes.flatMap(sh => hvColliders(sh, s, turn));
      const each = Math.max(0.5, b.mass || 1) / Math.max(1, cds.length);
      for (const cd of cds){
        cd.setCollisionGroups(RG_GROUP).setFriction(0.9).setRestitution(0);
        if (cd.setMass) cd.setMass(each);
        HV.world.createCollider(cd, body);
      }
      parts.push({body, node: b.node, q0: q.clone(), p0: p.clone()});
    }
    for (const j of d.joints){
      const pa = parts[j.parent], ch = parts[j.child];
      if (!pa || !ch) continue;
      const at = ch.p0, a1 = at.clone().sub(pa.p0);
      let data;
      if (j.kind === 'hinge'){
        const axis = new T.Vector3(...j.axis).applyQuaternion(ch.q0).normalize();
        data = R.JointData.revolute({x: a1.x, y: a1.y, z: a1.z}, {x: 0, y: 0, z: 0}, {x: axis.x, y: axis.y, z: axis.z});
      } else data = R.JointData.spherical({x: a1.x, y: a1.y, z: a1.z}, {x: 0, y: 0, z: 0});
      const joint = HV.world.createImpulseJoint(data, pa.body, ch.body, true);
      if (j.kind === 'hinge' && joint.setLimits && j.min < j.max) joint.setLimits(j.min, j.max);
    }
    RG.dolls.push({g, parts, start: {p: g.position.clone(), q: g.quaternion.clone()}});
    g.visible = false;
  }
  rgShow();
}
// (capsules standing in for a falling character: one a body, following it)
function rgShow(){
  if (RG.shown){ W.scene.remove(RG.shown); RG.shown.traverse(o => { if (o.geometry) o.geometry.dispose(); }); RG.shown = null; }
  if (!RG.dolls.length) return;
  RG.shown = new T.Group();
  const mat = new T.MeshLambertMaterial({color: 0xc9b38a});
  for (const d of RG.dolls) for (const part of d.parts){
    const o = new T.Group();
    for (let i = 0; i < part.body.numColliders(); i++){
      const c = part.body.collider(i), sh = c.shape;
      let mesh;
      if (sh.halfHeight !== undefined && sh.radius !== undefined)
        mesh = new T.Mesh(new T.CylinderGeometry(sh.radius, sh.radius, 2 * sh.halfHeight + 2 * sh.radius, 10), mat);
      else if (sh.radius !== undefined) mesh = new T.Mesh(new T.SphereGeometry(sh.radius, 10, 8), mat);
      else if (sh.halfExtents) mesh = new T.Mesh(new T.BoxGeometry(2 * sh.halfExtents.x, 2 * sh.halfExtents.y, 2 * sh.halfExtents.z), mat);
      if (!mesh) continue;
      const lt = c.translationWrtParent ? c.translationWrtParent() : null, lr = c.rotationWrtParent ? c.rotationWrtParent() : null;
      if (lt) mesh.position.set(lt.x, lt.y, lt.z);
      if (lr) mesh.quaternion.set(lr.x, lr.y, lr.z, lr.w);
      o.add(mesh);
    }
    part.shown = o;
    RG.shown.add(o);
  }
  W.scene.add(RG.shown);
  rgSync();
}
function rgSync(){
  for (const d of RG.dolls) for (const part of d.parts){
    if (!part.shown) continue;
    const t = part.body.translation(), q = part.body.rotation();
    part.shown.position.set(t.x, t.y, t.z); part.shown.quaternion.set(q.x, q.y, q.z, q.w);
  }
}
// (each bone's place in the character's own space, the character moved to where its middle (the first body) lies)
function rgPoses(){
  const out = [];
  for (const d of RG.dolls){
    const g = d.g, s = g.scale.x, mid = d.parts[0].body.translation();
    const place = new T.Matrix4().compose(new T.Vector3(mid.x, mid.y, mid.z), g.quaternion, new T.Vector3(s, s, s));
    const inv = place.clone().invert(), qa = g.quaternion.clone().invert(), nodes = {};
    for (const part of d.parts){
      const t = part.body.translation(), q = part.body.rotation();
      const nodeQ = new T.Quaternion(q.x, q.y, q.z, q.w).multiply(part.q0);          // (started unturned at q0)
      const local = qa.clone().multiply(nodeQ), M = new T.Matrix4().makeRotationFromQuaternion(local).elements;
      const at = new T.Vector3(t.x, t.y, t.z).applyMatrix4(inv);
      nodes[part.node] = [[[M[0], M[4], M[8]], [M[1], M[5], M[9]], [M[2], M[6], M[10]]], [at.x, at.y, at.z]];
    }
    const p = gameP(g);
    out.push({key: g.userData.thing.key, p: [mid.x, mid.y, mid.z, p[3], p[4], p[5]], nodes});
  }
  return out;
}
function rgEnd(){
  for (const d of RG.dolls) d.g.visible = true;
  RG.dolls = [];
  rgShow();
}

// (the CK's Alt+drag on a ragdoll: during the sim, Alt+press on a falling body part grabs it; it follows the mouse in the
// plane facing the camera, the rest of the body hanging from it by its joints; let go, it falls again. Alt+drag
// elsewhere still orbits the camera)
function rgGrab(e){
  if (!HV.on || !e.altKey || e.button !== 0 || !RG.shown || e.target !== W.ren.domElement) return;
  const hit = ray(e).intersectObjects(RG.shown.children, true)[0];
  if (!hit) return;
  let part = null;
  for (const d of RG.dolls) for (const p of d.parts){ let o = hit.object; while (o && o !== p.shown) o = o.parent; if (o) part = p; }
  if (!part) return;
  e.preventDefault(); e.stopPropagation();
  const t = part.body.translation(), n = dir().clone().negate();
  RG.grab = {part, plane: new T.Plane().setFromNormalAndCoplanarPoint(n, hit.point), off: new T.Vector3(t.x, t.y, t.z).sub(hit.point)};
  part.body.setBodyType(HV.R.RigidBodyType.KinematicPositionBased, true);
  for (const d of RG.dolls) for (const p of d.parts) p.body.wakeUp();
}

(() => {
  addEventListener('pointerdown', rgGrab, true);
  addEventListener('pointermove', e => {
    const G = RG.grab; if (!G) return;
    const at = ray(e).ray.intersectPlane(G.plane, new T.Vector3()); if (!at) return;
    at.add(G.off);
    G.part.body.setNextKinematicTranslation({x: at.x, y: at.y, z: at.z});
    for (const d of RG.dolls) for (const p of d.parts) p.body.wakeUp();
  }, true);
  addEventListener('pointerup', () => {
    const G = RG.grab; if (!G) return;
    RG.grab = null;
    G.part.body.setBodyType(HV.R.RigidBodyType.Dynamic, true);
    G.part.body.setLinvel({x: 0, y: 0, z: 0}, true);
  }, true);
  const _start = hvStart;
  hvStart = async function(){
    if (HV.on || HV.loading) return _start.apply(this, arguments);
    const C = hvCentre(), picked = new Set(W.sel);
    RG.want = rgCandidates(C, picked);
    if (RG.want.length) await busy('Reading the ragdolls', () => rgFetch(RG.want));
    const r = await _start.apply(this, arguments);
    if (HV.on && RG.dolls.length) toast(RG.dolls.length + (RG.dolls.length === 1 ? ' character falls' : ' characters fall') + ' as a ragdoll (Starts dead): Alt+drag a body part to move it', 'ok', 6000);
    return r;
  };
  const _build = hvBuild;
  hvBuild = function(){
    const r = _build.apply(this, arguments);
    if (HV.world && RG.want && RG.want.length){ try { rgBuild(RG.want); } catch (e) { fail(e); } }
    return r;
  };
  const _step = hvStep;
  hvStep = function(){ const r = _step.apply(this, arguments); if (RG.dolls.length) rgSync(); return r; };
  const _stop = hvStop;
  hvStop = async function(keep){
    if (!HV.on || !RG.dolls.length) return _stop.apply(this, arguments);
    const poses = keep ? rgPoses() : [];
    if (poses.length) await post('/api/group', {on: true, name: 'Havok sim'});
    try {
      await _stop.apply(this, arguments);
      for (const p of poses) await send('/api/ragdoll', Object.assign({label: 'Havok sim: fell as a ragdoll'}, p));
    } finally {
      if (poses.length){ const r = await post('/api/group', {on: false}); if (r && r.edits) showEdits(r.edits); }
      rgEnd();
    }
    if (poses.length){ await refresh(poses.map(p => p.key)); toast('Kept: ' + poses.length + (poses.length === 1 ? ' character lies' : ' characters lie') + ' where they fell (one Undo)', 'ok'); }
  };
})();

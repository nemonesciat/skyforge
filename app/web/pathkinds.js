// The pathing test's kinds (CK parity, 4 Dec 2026: the Creation Kit's NavMesh menu has Normal Pathing Test, Cover,
// Dodge, Flee, Hide, LOS, ClosePoint and Safe Straight Line tests). Same two clicks as the plain test; the second is
// the end, or for Flee / Hide / Cover / Dodge the threat:
//   Close point: the way to the end, or as close to it as the navmesh reaches when it can't get there.
//   Safe straight line: whether the straight line from start to end stays on the navmesh (red from where it leaves).
//   Line of sight: whether someone standing at the start sees the end (eyes 120 up; red to what's in the way).
//   Flee: away from the threat, the farthest reachable spot within FLEE_REACH of walking, preferring far over long walks.
//   Hide: the nearest spot (by walking) the threat can't see someone standing.
//   Cover: the nearest triangle with cover edges where the threat can't see someone crouching (60 up).
//   Dodge: a step of about 200 to one side of the threat's line, the nearer side that's walkable.
// What it measures is the navmesh and what's drawn here; the game's own tests weigh more (actors, their sizes, combat
// state), so these say whether the navmesh gives people somewhere to go, not exactly where the game sends them.
const PATHK = {kind: localStorage.getItem('skyforge-path-kind') || 'normal'};
const PK_KINDS = [['normal', 'Normal'], ['closepoint', 'Close point'], ['straight', 'Safe straight line'], ['los', 'Line of sight'],
  ['flee', 'Flee'], ['hide', 'Hide'], ['cover', 'Cover'], ['dodge', 'Dodge']];
const PK_THREAT = new Set(['flee', 'hide', 'cover', 'dodge']);
const FLEE_REACH = 2500, HIDE_REACH = 3000;

// (walking costs from s to every triangle reachable within reach: Dijkstra over ntGraph's joins)
function pkReach(G, s, reach){
  const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const g = new Map([[s, 0]]), from = new Map(), open = [[0, s]], done = new Set();
  while (open.length){
    let bi = 0; for (let i = 1; i < open.length; i++) if (open[i][0] < open[bi][0]) bi = i;
    const [cu, u] = open.splice(bi, 1)[0];
    if (done.has(u)) continue;
    done.add(u);
    if (cu > reach) continue;
    for (const [v, p, q] of G.nodes[u].nb){
      if (NT.large && G.nodes[v].nolarge) continue;
      const m = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2];
      const c = cu + d(G.nodes[u].c, m) + d(m, G.nodes[v].c);
      if (!g.has(v) || c < g.get(v)){ g.set(v, c); from.set(v, [u, p, q]); open.push([c, v]); }
    }
  }
  return {g, from};
}
function pkPortals(from, s, t){
  const out = [];
  for (let v = t; v !== s; ){ const st = from.get(v); if (!st) return null; out.unshift([st[0], v, st[1], st[2]]); v = st[0]; }
  return out;
}
// (is b seen from a: nothing drawn (things, ground) between them)
function pkSees(a, b){
  const A = new T.Vector3(...a), B = new T.Vector3(...b), dirv = B.clone().sub(A), L = dirv.length();
  if (L < 1) return {seen: true};
  const r = new T.Raycaster(A, dirv.normalize(), 1, L - 1);
  const groups = visibleGroups().concat(W.lands ? [...W.lands] : []);
  const h = r.intersectObjects(groups, true)[0];
  return h ? {seen: false, at: [h.point.x, h.point.y, h.point.z]} : {seen: true};
}
function pkWalk(G, a, s, t, from){
  const portals = pkPortals(from, s, t);
  if (!portals) return null;
  const end = G.nodes[t].c;
  return ntFunnel(a.p, end, G, portals);
}
function pkLen(pts){ let n = 0; for (let i = 1; i < pts.length; i++) n += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1], pts[i][2] - pts[i - 1][2]); return n; }
function pkRed(pts, msg){ ntPathDraw(pts); NT.path.children[0].material.color.set(0xff5050); toast(msg, 'warn', 6000); }
function pkGreen(pts, msg){ ntPathDraw(pts); NT.path.children[0].material.color.set(0x60e080); toast(msg, 'ok', 6000); }

// (the straight line from a to b across the triangles: through each edge it crosses, into the triangle on the other
// side; it fails where an edge it crosses joins nothing)
function pkStraight(G, s, t, a, b){
  const cross = (o, d, p, q) => {      // (where segment o->o+d meets p-q in plan, as [t along o->d, u along p->q])
    const ex = q[0] - p[0], ey = q[1] - p[1], den = d[0] * ey - d[1] * ex;
    if (Math.abs(den) < 1e-9) return null;
    const tt = ((p[0] - o[0]) * ey - (p[1] - o[1]) * ex) / den, uu = ((p[0] - o[0]) * d[1] - (p[1] - o[1]) * d[0]) / den;
    return tt > 1e-6 && tt <= 1 + 1e-6 && uu >= -1e-6 && uu <= 1 + 1e-6 ? [tt, uu] : null;
  };
  const d = [b.p[0] - a.p[0], b.p[1] - a.p[1]];
  let u = s, last = 0, seen = new Set([s]);
  for (let step = 0; step < 4000 && u !== t; step++){
    const ps = G.nodes[u].ps;
    let best = null;
    for (let k = 0; k < 3; k++){
      const p = ps[k], q = ps[(k + 1) % 3], c = cross(a.p, d, p, q);
      if (c && c[0] > last - 1e-6 && (!best || c[0] > best.t)) best = {t: c[0], p, q};
    }
    if (!best) return {ok: true};
    if (best.t >= 1 - 1e-6) return {ok: true};
    const nb = G.nodes[u].nb.find(([v, p, q]) => !seen.has(v) &&
      (Math.hypot(p[0] - best.p[0], p[1] - best.p[1]) + Math.hypot(q[0] - best.q[0], q[1] - best.q[1]) < 8 ||
       Math.hypot(p[0] - best.q[0], p[1] - best.q[1]) + Math.hypot(q[0] - best.p[0], q[1] - best.p[1]) < 8));
    if (!nb || (NT.large && G.nodes[nb[0]].nolarge)) return {ok: false, at: [a.p[0] + d[0] * best.t, a.p[1] + d[1] * best.t, a.p[2] + (b.p[2] - a.p[2]) * best.t]};
    u = nb[0]; seen.add(u); last = best.t;
  }
  return {ok: u === t};
}

function pkFind(a, b){
  const G = ntGraph();
  const s = G.at.get(a.cell + '|' + a.tri), t = G.at.get(b.cell + '|' + b.tri);
  if (s === undefined) return toast('Start on the navmesh (green)', 'warn');
  const k = PATHK.kind;
  if (k === 'los'){
    const eye = [a.p[0], a.p[1], a.p[2] + 120], to = [b.p[0], b.p[1], b.p[2] + 60];
    const r = pkSees(eye, to);
    return r.seen ? pkGreen([eye, to], 'Line of sight: seen from the start') : pkRed([eye, r.at], 'Line of sight: blocked (red: to what\'s in the way)');
  }
  if (t === undefined && !PK_THREAT.has(k) && k !== 'closepoint') return toast('End on the navmesh (green)', 'warn');
  if (k === 'straight'){
    const r = pkStraight(G, s, t, a, b);
    return r.ok ? pkGreen([a.p, b.p], 'Safe straight line: it stays on the navmesh all the way')
      : pkRed([a.p, r.at], 'Not a safe straight line: it leaves the navmesh where the red line ends');
  }
  if (k === 'closepoint'){
    const {g, from} = pkReach(G, s, 1e9);
    let best = s, bd = Infinity;
    for (const v of g.keys()){ const c = G.nodes[v].c, dd = Math.hypot(c[0] - b.p[0], c[1] - b.p[1], c[2] - b.p[2]); if (dd < bd){ bd = dd; best = v; } }
    if (t !== undefined && g.has(t)){ const pts = ntFunnel(a.p, b.p, G, pkPortals(from, s, t)); return pkGreen(pts, 'Close point: it gets all the way there (' + Math.round(pkLen(pts)) + ' units)'); }
    const pts = pkWalk(G, a, s, best, from) || [a.p];
    ntPathDraw(pts.concat([b.p])); NT.path.children[0].material.color.set(0xffc04a);
    return toast('Close point: it can\'t reach the end; the nearest it gets is ' + Math.round(bd) + ' units short', 'warn', 6000);
  }
  const threat = b.p, eyeT = [threat[0], threat[1], threat[2] + 120];
  if (k === 'flee'){
    const {g, from} = pkReach(G, s, FLEE_REACH);
    let best = s, bs = -Infinity;
    for (const [v, cost] of g){ const c = G.nodes[v].c, away = Math.hypot(c[0] - threat[0], c[1] - threat[1]); const sc = away - cost * 0.35; if (sc > bs){ bs = sc; best = v; } }
    const pts = pkWalk(G, a, s, best, from);
    if (!pts || best === s) return pkRed([a.p, a.p], 'Flee: nowhere farther from the threat to go');
    const c = G.nodes[best].c;
    return pkGreen(pts, 'Flee: to ' + Math.round(Math.hypot(c[0] - threat[0], c[1] - threat[1])) + ' units from the threat (' + Math.round(pkLen(pts)) + ' walked)');
  }
  if (k === 'hide' || k === 'cover'){
    const {g, from} = pkReach(G, s, HIDE_REACH);
    const order = [...g.entries()].sort((x, y) => x[1] - y[1]).slice(0, 600);
    for (const [v] of order){
      const n = G.nodes[v];
      if (k === 'cover' && !n.cover) continue;
      const up = k === 'cover' ? 60 : 120;
      if (!pkSees(eyeT, [n.c[0], n.c[1], n.c[2] + up]).seen){
        const pts = pkWalk(G, a, s, v, from) || [a.p, n.c];
        return pkGreen(pts, (k === 'cover' ? 'Cover: behind the cover edge here, ' : 'Hide: out of the threat\'s sight here, ') + Math.round(pkLen(pts)) + ' units away');
      }
    }
    return pkRed([a.p, a.p], k === 'cover' ? 'Cover: no cover edge out of the threat\'s sight within reach (Find cover edges first?)' : 'Hide: nowhere out of the threat\'s sight within reach');
  }
  if (k === 'dodge'){
    const dx = a.p[0] - threat[0], dy = a.p[1] - threat[1], L = Math.hypot(dx, dy) || 1;
    const sides = [[-dy / L, dx / L], [dy / L, -dx / L]];
    const {g, from} = pkReach(G, s, 600);
    let best = null, bd = Infinity;
    for (const [px, py] of sides){
      const want = [a.p[0] + px * 200, a.p[1] + py * 200];
      for (const v of g.keys()){ const c = G.nodes[v].c, dd = Math.hypot(c[0] - want[0], c[1] - want[1]); if (dd < bd){ bd = dd; best = v; } }
    }
    if (best === null || best === s || bd > 120) return pkRed([a.p, a.p], 'Dodge: no room to step aside here');
    const pts = pkWalk(G, a, s, best, from);
    return pkGreen(pts, 'Dodge: a step of ' + Math.round(pkLen(pts)) + ' units aside');
  }
  return null;
}

(() => {
  // (ntGraph's triangles know their cover: the view's fifth number is the cover data)
  const _graph = ntGraph;
  ntGraph = function(){
    const G = _graph.apply(this, arguments);
    let i = 0;
    for (const [, list] of NAV.views) for (const nm of list) nm.tris.forEach(t => {
      const P = k => nm.verts[k * 3 + 2];
      if (t[3] & 0x0008 || P(t[0]) < -20000) return;
      if (G.nodes[i]) G.nodes[i].cover = !!(t[4] & 0x0FFF);
      i++;
    });
    return G;
  };
  const _find = ntPathFind;
  ntPathFind = function(a, b){ return PATHK.kind === 'normal' ? _find.apply(this, arguments) : pkFind(a, b); };
  const _toggle = ntPathToggle;
  ntPathToggle = function(on){
    const r = _toggle.apply(this, arguments);
    if (NT.pathOn && PATHK.kind !== 'normal')
      toast('Pathing test (' + PK_KINDS.find(x => x[0] === PATHK.kind)[1] + '): click the start, then ' + (PK_THREAT.has(PATHK.kind) ? 'the threat' : 'the end'), 'info', 6000);
    return r;
  };
  // (the kind picker, beside Path test on the navmesh card)
  const _card = navCard;
  navCard = function(){
    const r = _card.apply(this, arguments);
    const btn = NAV.card && NAV.card.querySelector('[data-nt=path]');
    if (btn && !NAV.card.querySelector('.pk-kind')){
      const sel = document.createElement('select');
      sel.className = 'pk-kind';
      sel.title = 'What the pathing test tries (the Creation Kit\'s pathing tests). Flee, Hide, Cover and Dodge: the second click is the threat';
      sel.innerHTML = PK_KINDS.map(([k, l]) => `<option value="${k}" ${PATHK.kind === k ? 'selected' : ''}>${l}</option>`).join('');
      sel.onchange = () => { PATHK.kind = sel.value; localStorage.setItem('skyforge-path-kind', PATHK.kind); NT.from = null; ntPathDraw(null); if (!NT.pathOn) ntPathToggle(true); else ntPathToggle(true); };
      btn.after(sel);
    }
    return r;
  };
  const nav = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (nav) nav.push({label: 'Pathing test kind…', run: async () => {
    const box = document.createElement('div');
    box.innerHTML = PK_KINDS.map(([k, l]) => `<label class="fld" style="display:flex;gap:6px;align-items:center"><input type="radio" name="pk" value="${k}" ${PATHK.kind === k ? 'checked' : ''}>${esc(l)}</label>`).join('');
    const got = await dialog({title: 'Pathing test kind', body: box, buttons: [['Cancel', null], ['Test', b => (b.querySelector('input[name=pk]:checked') || {}).value, true]]});
    if (!got) return;
    PATHK.kind = got; localStorage.setItem('skyforge-path-kind', got);
    ntPathToggle(true);
  }});
  const css = document.createElement('style');
  css.textContent = '.pk-kind{max-width:118px;font-size:12px}';
  document.head.appendChild(css);
})();

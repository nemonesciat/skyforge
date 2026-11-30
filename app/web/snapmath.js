// ---------- the arithmetic of snapping while moving (snap.js), apart so tests can run it without a page ----------
// Points are [x, y, z] arrays; lists of points are flat Float32Arrays (x, y, z, x, y, z, ...). Screen lists are flat
// triples (x, y, depth) with depth <= 0 for a point behind the camera.
const SNAPMATH = {
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  scale: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  norm(a){ const l = Math.hypot(a[0], a[1], a[2]); return l > 1e-12 ? [a[0] / l, a[1] / l, a[2] / l] : [0, 0, 1]; },

  // A move kept to an axis or a plane keeps to it when it snaps too: d is the jump, con {kind: 'free' | 'line' (a) |
  // 'plane' (n, its normal)}.
  keep(d, con){
    const M = SNAPMATH;
    if (!con || con.kind === 'free') return d.slice();
    if (con.kind === 'line') return M.scale(con.a, M.dot(d, con.a));
    return M.sub(d, M.scale(con.n, M.dot(d, con.n)));
  },

  // The box round points (flat list), as {min, max}.
  box(pts){
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < pts.length; i += 3) for (let k = 0; k < 3; k++){
      const v = pts[i + k]; if (v < min[k]) min[k] = v; if (v > max[k]) max[k] = v;
    }
    return {min, max};
  },

  // Where a thing touches a surface whose outward side is `up` (unit): the point on the line through the middle of
  // its box, along up, level with its lowest point that way. pts are its points from its origin.
  contact(pts, up){
    const M = SNAPMATH, b = M.box(pts);
    if (!isFinite(b.min[0])) return [0, 0, 0];
    const c = M.scale(M.add(b.min, b.max), 0.5);
    let low = Infinity;
    for (let i = 0; i < pts.length; i += 3){ const d = pts[i] * up[0] + pts[i + 1] * up[1] + pts[i + 2] * up[2]; if (d < low) low = d; }
    return M.add(c, M.scale(up, low - M.dot(c, up)));
  },

  // The point of segment a-b nearest the ray (origin o, unit direction d): for snapping onto an edge.
  raySegment(o, d, a, b){
    const M = SNAPMATH, u = M.sub(b, a), w = M.sub(a, o);
    const uu = M.dot(u, u), ud = M.dot(u, d), uw = M.dot(u, w), dw = M.dot(d, w);
    if (uu < 1e-12) return a.slice();
    const den = uu - ud * ud;                           // (d is unit length)
    let t = den > 1e-9 ? (ud * dw - uw) / den : -uw / uu;
    t = Math.max(0, Math.min(1, t));
    return M.add(a, M.scale(u, t));
  },

  // The nearest screen point to (mx, my) within r pixels, none deeper than maxDepth: its index, else -1.
  nearestPoint(scr, n, mx, my, r, maxDepth){
    let best = -1, bd = r * r;
    for (let i = 0; i < n; i++){
      const j = i * 3, z = scr[j + 2];
      if (z <= 0 || z > maxDepth) continue;
      const dx = scr[j] - mx; if (dx > r || dx < -r) continue;
      const dy = scr[j + 1] - my; if (dy > r || dy < -r) continue;
      const d = dx * dx + dy * dy;
      if (d < bd || (d === bd && best >= 0 && z < scr[best * 3 + 2])){ bd = d; best = i; }
    }
    return best;
  },

  // The nearest edge of triangles (index: three point numbers a triangle, or null for points taken in threes) to
  // (mx, my) within r pixels: {a, b, d} (the two point numbers, the distance in pixels), else null.
  nearestEdge(scr, index, n, mx, my, r, maxDepth){
    let best = null, bd = r * r;
    const tris = index ? index.length / 3 : Math.floor(n / 3);
    const pt = k => index ? index[k] : k;
    const one = (a, b) => {
      const ja = a * 3, jb = b * 3, za = scr[ja + 2], zb = scr[jb + 2];
      if (za <= 0 || zb <= 0) return;
      const ax = scr[ja], ay = scr[ja + 1], bx = scr[jb], by = scr[jb + 1];
      if ((ax < mx - r && bx < mx - r) || (ax > mx + r && bx > mx + r) || (ay < my - r && by < my - r) || (ay > my + r && by > my + r)) return;
      const ux = bx - ax, uy = by - ay, uu = ux * ux + uy * uy;
      let t = uu > 1e-9 ? ((mx - ax) * ux + (my - ay) * uy) / uu : 0;
      t = Math.max(0, Math.min(1, t));
      if (za + (zb - za) * t > maxDepth) return;
      const dx = ax + ux * t - mx, dy = ay + uy * t - my, d = dx * dx + dy * dy;
      if (d < bd){ bd = d; best = {a, b, d: Math.sqrt(d)}; }
    };
    for (let k = 0; k < tris; k++){
      const a = pt(k * 3), b = pt(k * 3 + 1), c = pt(k * 3 + 2);
      one(a, b); one(b, c); one(c, a);
    }
    return best;
  },

  // The surface's lie under a thing: a plane through points found round where it stands (p0..p3, across from each
  // other in pairs), turned to the side n0 faces; n0 itself when they don't make a plane or it's far off n0.
  fitNormal(n0, pts){
    const M = SNAPMATH;
    if (!pts || pts.length < 4 || pts.some(p => !p)) return n0.slice();
    let n = M.cross(M.sub(pts[0], pts[2]), M.sub(pts[1], pts[3]));
    if (Math.hypot(n[0], n[1], n[2]) < 1e-9) return n0.slice();
    n = M.norm(n);
    if (M.dot(n, n0) < 0) n = M.scale(n, -1);
    return M.dot(n, n0) < Math.cos(50 * Math.PI / 180) ? n0.slice() : n;
  },

  // How far along n the highest of the points stands: a thing set there rests on them all, none poking through.
  restLevel(n, pts){
    let hi = -Infinity;
    for (const p of pts) if (p){ const d = SNAPMATH.dot(n, p); if (d > hi) hi = d; }
    return hi;
  },

  // The eight corners of the box round points seen in a frame turned by rotate/unrotate (functions of a point): the
  // thing's own box when it's turned. Returned turned back, from its origin.
  corners(pts, unrotate, rotate){
    const local = new Float32Array(pts.length);
    for (let i = 0; i < pts.length; i += 3){ const p = unrotate([pts[i], pts[i + 1], pts[i + 2]]); local[i] = p[0]; local[i + 1] = p[1]; local[i + 2] = p[2]; }
    const b = SNAPMATH.box(local), out = [];
    if (!isFinite(b.min[0])) return [[0, 0, 0]];
    for (let k = 0; k < 8; k++) out.push(rotate([k & 1 ? b.max[0] : b.min[0], k & 2 ? b.max[1] : b.min[1], k & 4 ? b.max[2] : b.min[2]]));
    return out;
  },
};
if (typeof module !== 'undefined') module.exports = SNAPMATH;

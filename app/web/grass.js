// ---------- Grass (View › Show › Grass; 3 Dec 2026, CK parity: the CK's Grass toggle) ----------
// The game places no grass: it grows at run time from the ground's textures (each LTEX names up to three GRAS in
// GNAM). So here too: outside, the cells within one of the camera get it. Spots every GRASS_STEP units; at each the
// texture on top (the quarter's base, each painted layer over it by its strength, as the ground draws them) picks one
// of its grasses, which grows there by its density (% of spots), between its least and most slope, moved off its
// spot by up to its position range, sized by its height range, leaning with the ground when it fits to slope (every
// GRAS in the game does: flags 6). Hidden quarters (the walled cities' streets) grow none. The same spots each time
// (seeded by the cell). Each grows tinted by the ground's vertex colours under it (VCLR, as the game tints grass to
// match painted ground; 4 Dec 2026). Not as the game: no wind, no fading out.
const GRASS = {lists: {}, busy: false, token: 0};
const GRASS_STEP = 64, GRASS_R = 1;

// (a small seeded random: the same grass on the same cell every time)
function grassRand(seed){ let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

async function grassLists(keys){
  const want = keys.filter(k => k && !(k in GRASS.lists));
  if (!want.length) return;
  for (let i = 0; i < want.length; i += 40){
    const part = want.slice(i, i + 40);
    let got = {};
    try { got = await get('/api/grass?ltex=' + encodeURIComponent(part.join(';'))); } catch (e) {}
    for (const k of part) GRASS.lists[k] = got[k] || [];
  }
}

// (the ground's height and slope at a point of the cell: lx, ly from its south-west corner)
function grassGround(h, lx, ly){
  const fx = Math.min(31.999, Math.max(0, lx / 128)), fy = Math.min(31.999, Math.max(0, ly / 128));
  const c = Math.floor(fx), r = Math.floor(fy), u = fx - c, v = fy - r;
  const z00 = h[r * 33 + c], z10 = h[r * 33 + c + 1], z01 = h[(r + 1) * 33 + c], z11 = h[(r + 1) * 33 + c + 1];
  const z = z00 * (1 - u) * (1 - v) + z10 * u * (1 - v) + z01 * (1 - u) * v + z11 * u * v;
  const dx = ((z10 - z00) * (1 - v) + (z11 - z01) * v) / 128, dy = ((z01 - z00) * (1 - u) + (z11 - z10) * u) / 128;
  return {z, dx, dy};
}
// (the ground's vertex colour at a point of the cell, 0..1 each: the 33 x 33 VCLR grid, rows from the south;
// white where the cell has none)
function grassTint(rgb, lx, ly, out){
  if (!rgb) return out.setRGB(1, 1, 1);
  const fx = Math.min(31.999, Math.max(0, lx / 128)), fy = Math.min(31.999, Math.max(0, ly / 128));
  const c = Math.floor(fx), r = Math.floor(fy), u = fx - c, v = fy - r;
  const at = (rr, cc, k) => rgb[(rr * 33 + cc) * 3 + k];
  const ch = k => (at(r, c, k) * (1 - u) * (1 - v) + at(r, c + 1, k) * u * (1 - v) + at(r + 1, c, k) * (1 - u) * v + at(r + 1, c + 1, k) * u * v) / 255;
  return out.setRGB(ch(0), ch(1), ch(2));
}
// (the texture on top at a point of a quarter: qx, qy from the quarter's corner, 0..2048)
function grassTexture(quarter, qx, qy){
  const fx = Math.min(15.999, Math.max(0, qx / 128)), fy = Math.min(15.999, Math.max(0, qy / 128));
  const c = Math.floor(fx), r = Math.floor(fy), u = fx - c, v = fy - r;
  let best = quarter.bkey, bw = 1;
  const ws = [];
  for (const l of quarter.layers){
    const a = l.a, s = a[r * 17 + c] * (1 - u) * (1 - v) + a[r * 17 + c + 1] * u * (1 - v) + a[(r + 1) * 17 + c] * (1 - u) * v + a[(r + 1) * 17 + c + 1] * u * v;
    bw *= 1 - s;
    for (const w of ws) w[1] *= 1 - s;
    ws.push([l.key, s]);
  }
  for (const [k, w] of ws) if (w > bw){ bw = w; best = k; }
  return best;
}

async function grassCell(c){
  const d = c.data.land, token = GRASS.token;
  const keys = new Set();
  for (const q of d.q){ keys.add(q.bkey); for (const l of q.layers) keys.add(l.key); }
  await grassLists([...keys].filter(Boolean));
  if (token !== GRASS.token || !OUT.cells.has(c.x + ',' + c.y)) return null;
  const rnd = grassRand(c.x * 73856093 ^ c.y * 19349663);
  let rgb = null;
  if (d.c && d.c.length >= 33 * 33 * 6){
    rgb = new Uint8Array(33 * 33 * 3);
    for (let i = 0; i < rgb.length; i++) rgb[i] = parseInt(d.c.substr(i * 2, 2), 16);
  }
  const by = new Map();
  const n = CELL / GRASS_STEP, m = new T.Matrix4(), q4 = new T.Quaternion(), up = new T.Vector3(0, 0, 1), turn = new T.Quaternion();
  for (let gy = 0; gy < n; gy++) for (let gx = 0; gx < n; gx++){
    let lx = (gx + 0.5) * GRASS_STEP, ly = (gy + 0.5) * GRASS_STEP;
    const qi = (lx >= 2048 ? 1 : 0) | (ly >= 2048 ? 2 : 0);
    if ((d.hide >> qi) & 1) continue;
    const key = grassTexture(d.q[qi], lx - (qi & 1) * 2048, ly - (qi >> 1) * 2048);
    const list = key && GRASS.lists[key];
    const pick = rnd(), grow = rnd(), j1 = rnd(), j2 = rnd(), sz = rnd(), rz = rnd();
    if (!list || !list.length) continue;
    const g = list[Math.floor(pick * list.length)];
    if (grow * 100 >= g.density) continue;
    lx = Math.min(CELL - 1, Math.max(0, lx + (j1 * 2 - 1) * g.pos)); ly = Math.min(CELL - 1, Math.max(0, ly + (j2 * 2 - 1) * g.pos));
    const at = grassGround(d.h, lx, ly);
    const slope = Math.atan(Math.hypot(at.dx, at.dy)) * 180 / Math.PI;
    if (slope < g.min || slope > g.max) continue;
    const s = 1 + (sz * 2 - 1) * g.height;
    turn.setFromAxisAngle(up, rz * Math.PI * 2);
    if (g.flags & 4) q4.setFromUnitVectors(up, new T.Vector3(-at.dx, -at.dy, 1).normalize()).multiply(turn); else q4.copy(turn);
    m.compose(new T.Vector3(c.x * CELL + lx, c.y * CELL + ly, at.z), q4, new T.Vector3(s, s, s));
    if (!by.has(g.model)) by.set(g.model, []);
    by.get(g.model).push([m.clone(), grassTint(rgb, lx, ly, new T.Color())]);
  }
  const grp = new T.Group(); grp.userData.grass = true;
  let count = 0;
  for (const [path, mats] of by){
    const parts = await model(path);
    if (token !== GRASS.token) return null;
    for (const [geo, mat] of parts){
      const im = new T.InstancedMesh(geo, mat, mats.length);
      mats.forEach(([x, tint], i) => { im.setMatrixAt(i, x); im.setColorAt(i, tint); });
      im.instanceMatrix.needsUpdate = true;
      if (im.instanceColor) im.instanceColor.needsUpdate = true;
      im.frustumCulled = false;            // (the shape's own bounds don't cover the instances)
      grp.add(im);
    }
    count += mats.length;
  }
  grp.userData.count = count;
  return grp;
}

function grassDrop(c){ if (c.grass){ W.scene.remove(c.grass); c.grass = null; } }
function grassClear(){ GRASS.token++; GRASS.busy = false; for (const c of OUT.cells.values()) grassDrop(c); }

async function grassTick(){
  if (!VT.grass || !W.outdoors || !OUT.world){ if ([...OUT.cells.values()].some(c => c.grass)) grassClear(); return; }
  const [cx, cy] = camCell();
  for (const c of OUT.cells.values()) if (c.grass && Math.max(Math.abs(c.x - cx), Math.abs(c.y - cy)) > GRASS_R + 1) grassDrop(c);
  if (GRASS.busy) return;
  const todo = [...OUT.cells.values()].filter(c => !c.grass && c.data && c.data.land && Math.max(Math.abs(c.x - cx), Math.abs(c.y - cy)) <= GRASS_R)
    .sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy));
  if (!todo.length) return;
  const c = todo[0];
  GRASS.busy = true;
  try {
    const grp = await grassCell(c);
    if (grp && VT.grass && OUT.cells.get(c.x + ',' + c.y) === c && !c.grass){ c.grass = grp; W.scene.add(grp); }
  } finally { GRASS.busy = false; }
}
setInterval(grassTick, 400);
{
  // (a cell let go takes its grass; ground changed grows it again; another world or an interior: none)
  const _drop = cellDrop;
  cellDrop = function(c){ grassDrop(c); return _drop.apply(this, arguments); };
  const _rebuild = landRebuild;
  landRebuild = function(c){ grassDrop(c); return _rebuild.apply(this, arguments); };
  const _leave = leaveOutside;
  leaveOutside = function(){ grassClear(); return _leave.apply(this, arguments); };
}
